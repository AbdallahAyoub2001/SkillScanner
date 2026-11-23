# Skill Scanner

React frontend + FastAPI backend for classifying an agent skill as **Normal**, **Suspicious**, or **Malicious**. The interface supports file/folder selection, folder drops, server validation, cancellation, classification, available probabilities, the security flags behind each result, and JSON report downloads.

## Run locally

Requires Python 3.12+, [uv](https://docs.astral.sh/uv/), and Node.js 22.12+.

Terminal 1:

```sh
cd backend
uv sync --locked
uv run uvicorn app.main:app --reload --port 8001
```

Terminal 2:

```sh
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to FastAPI on port 8001. The services use the same origin in development and Docker; no broad CORS configuration is needed.

The API and upload validation work without a model. Predictions return a clear 503 until a compatible artifact is mounted. No demo predictions are substituted.

## Connect your notebook's model

1. Run the export cell in `skill_vulnerability_classifier.ipynb`.
2. Copy its `models/skill_classifier.joblib` to `backend/models/skill_classifier.joblib`.
3. The backend pins scikit-learn 1.6.1 and XGBoost 2.1.4, the versions that trained the model; if you retrain with other versions, update them (see [integration guide](docs/model-integration.md)).
4. Restart FastAPI. `/api/ready` returns 200 once the artifact loads.

Only use a trusted model: joblib deserialization can execute Python. Model installation is an administrator filesystem action, not a public upload endpoint. User-uploaded scripts are never executed.

Try selecting `examples/hello-skill` with **Choose folder**. Choose files also works, but folder selection preserves the relative paths used during training. ZIP archives are deliberately unsupported.

## Docker

```sh
docker compose up --build
```

Open http://localhost:8080. Nginx serves React and proxies the API. Model files mount read-only; the backend runs as a non-root user. Liveness is separate from model readiness so the UI can explain a missing model. The model is mounted at runtime, not copied into the Docker image.

## Project map

| Change | File |
|---|---|
| Page layout, workflow, wording | `frontend/src/App.jsx` |
| Result presentation | `frontend/src/Result.jsx` |
| Colors, spacing, responsive design | `frontend/src/styles.css` |
| HTTP requests and directory drops | `frontend/src/api.js` |
| API routes and request size limit | `backend/app/main.py` |
| File validation and skill assembly | `backend/app/uploads.py` |
| Training normalization | `backend/app/preprocessing.py` |
| Loading, inference, explanations | `backend/app/model.py` |
| Model contract and limitations | `docs/model-integration.md` |
| Release infrastructure | `.github/workflows/`, `docs/deployment.md` |

## Tests

```sh
cd backend
uv run pytest -q
```

```sh
cd frontend
npm test
npm run build
```

Backend tests train tiny models in temporary directories solely to verify serialization, all notebook classifier types, inference, validation, and preprocessing. They are not deployed models and do not establish detection accuracy.

## API

- `GET /api/health`: process liveness and model state (`missing`, `invalid`, `ready`).
- `GET /api/ready`: 200 if the model is loaded; otherwise 503.
- `POST /api/validate`: multipart fields named `files`; returns validated skill name and file inventory.
- `POST /api/analyze`: the same multipart payload; returns classification, optional probabilities, feature contributions, model name, file count, and inference duration.

```sh
curl -F 'files=@examples/hello-skill/SKILL.md;filename=SKILL.md' \
     -F 'files=@examples/hello-skill/scripts/hello.py;filename=scripts/hello.py' \
     http://localhost:8001/api/analyze
```

OpenAPI is available at `/docs` on the backend. Multipart fields are parsed manually to enforce file/field limits, so use the curl example for uploads.

## Scope

One SKILL.md per request, UTF-8 source files, up to 100 files / 10 MB total. SKILL.md must have YAML `name` and `description`. Supporting files must sit within the skill root. No archives, binary assets, model uploads, accounts, database, or persistent scan history. Multipart handling can use temporary spool files, which are closed after each request; the application does not retain uploads. Inference uses the notebook's first 100,000 characters per file. The UI calls out this limit.

A model result is an aid to review, not a safety certification. SVM margins are not shown as probabilities. Unsupported explanations are labeled unavailable.
