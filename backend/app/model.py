"""One integration point for a trusted, locally mounted sklearn text pipeline."""

import logging
import warnings
from sklearn.exceptions import InconsistentVersionWarning
from pathlib import Path
import joblib
import numpy as np
from .uploads import model_text, model_parts
from .preprocessing import normalize_text

LABELS = ("Normal", "Suspicious", "Malicious")
logger = logging.getLogger(__name__)


class ModelService:
    def __init__(self, path: str):
        self.pipeline = None
        self.status = "missing"
        self.name = None
        if Path(path).is_file():
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", InconsistentVersionWarning)
                    artifact = joblib.load(path)  # Trusted administrator artifact only.
                if (
                    not isinstance(artifact, dict)
                    or artifact.get("text_input") != "full_clean"
                ):
                    raise ValueError(
                        "Expected notebook artifact with text_input=full_clean."
                    )
                pipeline = artifact["pipeline"]
                self.name = str(artifact.get("model_name", "Classifier"))
                if set(str(label).title() for label in pipeline.classes_) != set(
                    LABELS
                ):
                    raise ValueError(
                        "Expected string classes Normal, Suspicious, Malicious."
                    )
                if not callable(getattr(pipeline, "predict", None)):
                    raise ValueError("Model must expose predict(texts).")
                pipeline.predict(["model compatibility check"])
                self.pipeline = pipeline
                self.status = "ready"
            except Exception:
                logger.exception("Model could not be loaded")
                self.status = "invalid"

    def predict(self, documents: list[dict]) -> dict:
        text = model_text(documents)
        label = str(self.pipeline.predict([text])[0]).title()
        if label not in LABELS:
            raise ValueError("Unexpected model label")
        probabilities = None
        confidence = None
        if callable(getattr(self.pipeline, "predict_proba", None)):
            values = np.asarray(self.pipeline.predict_proba([text])[0], dtype=float)
            if (
                len(values) != 3
                or not np.all(np.isfinite(values))
                or np.any(values < 0)
                or np.any(values > 1)
                or not np.isclose(values.sum(), 1)
            ):
                raise ValueError("Invalid probabilities")
            probabilities = dict(
                zip(
                    (str(c).title() for c in self.pipeline.classes_), map(float, values)
                )
            )
            confidence = probabilities[label]
        features, note = self.explain(documents, label)
        return {
            "model_name": self.name,
            "label": label,
            "confidence": confidence,
            "probabilities": probabilities,
            "features": features,
            "explanation_note": note,
        }

    def explain(self, documents: list[dict], label: str) -> tuple[list, str]:
        """Exact positive term contributions for a two-stage TF-IDF + linear model."""
        unsupported = "Feature contributions are unavailable for this model. No reasons have been inferred."
        try:
            steps = self.pipeline.steps
            if len(steps) != 2:
                return [], unsupported
            vectorizer, classifier = steps[0][1], steps[1][1]
            if not hasattr(classifier, "coef_") or classifier.coef_.shape[0] != 3:
                return [], unsupported
            row = [str(c).title() for c in classifier.classes_].index(label)
            vector = vectorizer.transform([model_text(documents)])
            contributions = vector.toarray()[0] * classifier.coef_[row]
            terms = vectorizer.get_feature_names_out()
            per_file = vectorizer.transform(
                [normalize_text(part) for part in model_parts(documents)]
            )
            features = []
            for index in np.argsort(contributions)[::-1]:
                if contributions[index] <= 0 or len(features) == 6:
                    break
                sources = [
                    d["path"] for i, d in enumerate(documents) if per_file[i, index] > 0
                ]
                features.append(
                    {
                        "term": str(terms[index]),
                        "contribution": float(contributions[index]),
                        "files": sources,
                    }
                )
            return (
                features,
                "Positive TF-IDF × coefficient contributions to the predicted class score; these are associations, not proof of malicious behavior.",
            )
        except Exception:
            logger.info("Feature explanation unavailable", exc_info=True)
            return [], unsupported
