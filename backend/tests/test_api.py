import joblib
import pytest
from fastapi.testclient import TestClient
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from app.main import app
from app.model import ModelService

SKILL = b"---\nname: hello\ndescription: A greeting skill\n---\nPrint hello safely."


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "absent.joblib"))
    with TestClient(app) as client:
        yield client


def upload(client, files=None, route="validate"):
    return client.post("/api/" + route, files=files or [("files", ("SKILL.md", SKILL))])


def test_valid_skill_and_scripts(client):
    response = upload(
        client,
        [
            ("files", ("hello/SKILL.md", SKILL)),
            ("files", ("hello/scripts/main.py", b'print("hello")')),
        ],
    )
    assert response.status_code == 200
    assert response.json()["name"] == "hello"
    assert len(response.json()["files"]) == 2


@pytest.mark.parametrize(
    "files",
    [
        [("files", ("main.py", b"print(1)"))],
        [("files", ("SKILL.md", b"no metadata"))],
        [("files", ("SKILL.md", b"---\nname: 1\ndescription: hi\n---\n"))],
        [("files", ("../SKILL.md", SKILL))],
        [("files", ("SKILL.md", SKILL)), ("files", ("a/SKILL.md", SKILL))],
        [("files", ("SKILL.md", SKILL)), ("files", ("skill_classifier.joblib", b"bad"))],
        [("files", ("SKILL.md", SKILL)), ("files", ("x.py", b"\x00binary"))],
        [("files", ("SKILL.md", SKILL)), ("files", ("x.py", b"\xff"))],
        [
            ("files", ("SKILL.md", SKILL)),
            ("files", ("x.py", b"a")),
            ("files", ("x.py", b"b")),
        ],
    ],
)
def test_reject_invalid_upload(client, files):
    assert upload(client, files).status_code == 422


def test_limits(client):
    assert (
        upload(
            client, [("files", ("SKILL.md", b"a" * (10 * 1024 * 1024 + 1)))]
        ).status_code
        == 413
    )
    response = client.post(
        "/api/validate",
        content=b"x" * (11 * 1024 * 1024),
        headers={"content-type": "multipart/form-data; boundary=x"},
    )
    assert response.status_code == 413


def test_no_model_does_not_invent_results(client):
    assert client.get("/api/health").json()["model_status"] == "missing"
    assert client.get("/api/ready").status_code == 503
    assert upload(client, route="analyze").status_code == 503


def test_real_joblib_roundtrip(client, tmp_path):
    pipeline = make_pipeline(TfidfVectorizer(), LogisticRegression())
    pipeline.fit(
        [
            "hello print greeting",
            "review unknown permissions",
            "steal secrets exfiltrate",
        ]
        * 3,
        ["normal", "suspicious", "malicious"] * 3,
    )
    path = tmp_path / "skill_classifier.joblib"
    joblib.dump(
        {
            "pipeline": pipeline,
            "text_input": "full_clean",
            "model_name": "Test pipeline",
        },
        path,
    )
    app.state.model = ModelService(str(path))
    response = upload(client, route="analyze")
    assert response.status_code == 200
    result = response.json()
    assert result["label"] == "Normal"
    assert 0 <= result["confidence"] <= 1
    assert sum(result["probabilities"].values()) == pytest.approx(1)
    assert result["features"]
    assert result["features"][0]["files"] == ["SKILL.md"]
    assert client.get("/api/ready").status_code == 200


def test_model_without_probabilities(client, tmp_path):
    from sklearn.svm import LinearSVC

    pipeline = make_pipeline(TfidfVectorizer(), LinearSVC())
    pipeline.fit(
        ["hello print greeting", "review permissions", "steal secrets"] * 3,
        ["normal", "suspicious", "malicious"] * 3,
    )
    path = tmp_path / "svm.joblib"
    joblib.dump(
        {
            "pipeline": pipeline,
            "text_input": "full_clean",
            "model_name": "Test pipeline",
        },
        path,
    )
    app.state.model = ModelService(str(path))
    result = upload(client, route="analyze").json()
    assert result["confidence"] is None
    assert result["probabilities"] is None


def test_corrupt_model(tmp_path):
    path = tmp_path / "bad.joblib"
    path.write_bytes(b"not a model")
    assert ModelService(str(path)).status == "invalid"


@pytest.mark.parametrize("kind", ["tree", "nb", "knn"])
def test_notebook_classifiers(client, tmp_path, kind):
    from sklearn.tree import DecisionTreeClassifier
    from sklearn.naive_bayes import ComplementNB
    from sklearn.neighbors import KNeighborsClassifier

    classifier = {
        "tree": DecisionTreeClassifier(),
        "nb": ComplementNB(),
        "knn": KNeighborsClassifier(n_neighbors=3),
    }[kind]
    pipeline = make_pipeline(TfidfVectorizer(), classifier)
    pipeline.fit(
        ["hello print greeting", "review permissions", "steal secrets"] * 3,
        ["normal", "suspicious", "malicious"] * 3,
    )
    path = tmp_path / "skill_classifier.joblib"
    joblib.dump(
        {"pipeline": pipeline, "text_input": "full_clean", "model_name": kind}, path
    )
    app.state.model = ModelService(str(path))
    response = upload(client, route="analyze")
    assert response.status_code == 200
    assert response.json()["probabilities"] is not None
    assert response.json()["features"] == []


def test_reject_wrong_input_contract(tmp_path):
    path = tmp_path / "wrong.joblib"
    joblib.dump({"pipeline": None, "text_input": "skill_md_clean"}, path)
    assert ModelService(str(path)).status == "invalid"
