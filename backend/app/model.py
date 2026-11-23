"""One integration point for the trusted, locally mounted model exported by the training notebook.

Supported artifacts (Section 9 of the notebook):
- kind="stack":  6 base pipelines (TF-IDF text + 9 flags) -> logistic-regression meta-model
- kind="single": one pipeline (TF-IDF text + 9 flags)
- no kind:       older text-only pipeline (kept for the tests and earlier models)
"""

import __main__
import logging
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.exceptions import InconsistentVersionWarning

from .flags import FLAG_COLS, flag_files, flags_from_files
from .preprocessing import normalize_text
from .uploads import model_parts, model_text
from .xgb_text import XGBoostText

LABELS = ("Normal", "Suspicious", "Malicious")
logger = logging.getLogger(__name__)

# The notebook pickled XGBoostText from __main__, so pickle looks for it there.
__main__.XGBoostText = XGBoostText

UNSUPPORTED = "Feature contributions are unavailable for this model. No reasons have been inferred."
FLAG_NOTE = (
    "Security flags that pushed the model toward this label. Weight = how much the log-odds of the label "
    "drop when the flag is switched off. Word-level reasons are not shown for this model. "
    "These are associations, not proof of malicious behavior."
)
NO_FLAG_NOTE = "No security flag raised this prediction; the result comes from the skill's wording and code."


def _log_odds(p: float) -> float:
    p = min(max(p, 1e-12), 1 - 1e-12)
    return float(np.log(p / (1 - p)))


class ModelService:
    def __init__(self, path: str):
        self.status = "missing"
        self.name = None
        self.kind = None
        self.pipeline = None
        if not Path(path).is_file():
            return
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", InconsistentVersionWarning)
                artifact = joblib.load(path)  # Trusted administrator artifact only.
            if not isinstance(artifact, dict) or artifact.get("text_input") != "full_clean":
                raise ValueError("Expected notebook artifact with text_input=full_clean.")
            self.name = str(artifact.get("model_name", "Classifier"))
            self.kind = artifact.get("kind", "legacy")
            if self.kind == "stack":
                self.members = list(artifact["members"])
                self.base = {m: artifact["base_pipelines"][m] for m in self.members}
                self.methods = {m: artifact["score_methods"][m] for m in self.members}
                self.meta = artifact["meta"]
                classes = self.meta.classes_
            elif self.kind in ("single", "legacy"):
                self.pipeline = artifact["pipeline"]
                if not callable(getattr(self.pipeline, "predict", None)):
                    raise ValueError("Model must expose predict().")
                classes = self.pipeline.classes_
            else:
                raise ValueError(f"Unknown model kind: {self.kind}")
            self.flag_cols = list(artifact.get("flag_cols", FLAG_COLS)) if self.kind != "legacy" else []
            if not set(self.flag_cols) <= set(FLAG_COLS):
                raise ValueError("The model uses flags this server does not compute.")
            self.classes = [str(c).title() for c in classes]
            if set(self.classes) != set(LABELS):
                raise ValueError("Expected classes Normal, Suspicious, Malicious.")
            self._label_and_proba(self._inputs([{"path": "SKILL.md", "content": "model compatibility check"}]))
            self.status = "ready"
        except Exception:
            logger.exception("Model could not be loaded")
            self.status = "invalid"

    # ---------- input, exactly as in the notebook's predict_skill ----------
    def _inputs(self, documents: list[dict], flags: dict | None = None):
        text = model_text(documents)
        if self.kind == "legacy":
            return [text]
        if flags is None:
            flags = flags_from_files({d["path"]: d["content"] for d in documents})
        return pd.DataFrame([{"full_clean": text, **{f: int(flags[f]) for f in self.flag_cols}}])

    def _label_and_proba(self, X):
        """Predicted label (title case) and the probability row (or None)."""
        if self.kind == "stack":
            Z = np.hstack([np.asarray(getattr(self.base[m], self.methods[m])(X), dtype=float)
                           for m in self.members])
            with np.errstate(all="ignore"):
                label = self.meta.predict(Z)[0]
                proba = self.meta.predict_proba(Z)[0]
        else:
            label = self.pipeline.predict(X)[0]
            proba = (self.pipeline.predict_proba(X)[0]
                     if callable(getattr(self.pipeline, "predict_proba", None)) else None)
        label = str(label).title()
        if label not in LABELS:
            raise ValueError("Unexpected model label")
        if proba is not None:
            proba = np.asarray(proba, dtype=float)
            if (len(proba) != 3 or not np.all(np.isfinite(proba)) or np.any(proba < 0)
                    or np.any(proba > 1) or not np.isclose(proba.sum(), 1)):
                raise ValueError("Invalid probabilities")
        return label, proba

    # ---------- public API ----------
    def predict(self, documents: list[dict]) -> dict:
        flags = None
        if self.kind != "legacy":
            flags = flags_from_files({d["path"]: d["content"] for d in documents})
        label, proba = self._label_and_proba(self._inputs(documents, flags))
        probabilities = confidence = None
        if proba is not None:
            probabilities = dict(zip(self.classes, map(float, proba)))
            confidence = probabilities[label]
        if self.kind == "legacy":
            features, note = self._explain_linear(documents, label)
        else:
            features, note = self._explain_flags(documents, flags, label, confidence)
        return {
            "model_name": self.name,
            "label": label,
            "confidence": confidence,
            "probabilities": probabilities,
            "features": features,
            "explanation_note": note,
        }

    # ---------- explanations ----------
    def _explain_flags(self, documents, flags, label, confidence) -> tuple[list, str]:
        """Switch each active flag off and measure how much the predicted label's log-odds drop."""
        try:
            active = [f for f in self.flag_cols if flags[f]]
            if confidence is None:
                return [], UNSUPPORTED
            if not active:
                return [], NO_FLAG_NOTE
            sources = flag_files({d["path"]: d["content"] for d in documents})
            row = self.classes.index(label)
            features = []
            for flag in active:
                _, proba = self._label_and_proba(self._inputs(documents, {**flags, flag: 0}))
                drop = _log_odds(confidence) - _log_odds(float(proba[row]))
                if drop > 0:
                    features.append({"term": f"[flag] {flag}", "contribution": drop, "files": sources[flag]})
            features.sort(key=lambda f: f["contribution"], reverse=True)
            return features, FLAG_NOTE if features else NO_FLAG_NOTE
        except Exception:
            logger.info("Feature explanation unavailable", exc_info=True)
            return [], UNSUPPORTED

    def _explain_linear(self, documents: list[dict], label: str) -> tuple[list, str]:
        """Exact positive term contributions for a two-stage TF-IDF + linear text model."""
        try:
            steps = self.pipeline.steps
            if len(steps) != 2:
                return [], UNSUPPORTED
            vectorizer, classifier = steps[0][1], steps[1][1]
            if not hasattr(classifier, "coef_") or classifier.coef_.shape[0] != 3:
                return [], UNSUPPORTED
            row = [str(c).title() for c in classifier.classes_].index(label)
            vector = vectorizer.transform([model_text(documents)])
            contributions = vector.toarray()[0] * classifier.coef_[row]
            terms = vectorizer.get_feature_names_out()
            per_file = vectorizer.transform([normalize_text(part) for part in model_parts(documents)])
            features = []
            for index in np.argsort(contributions)[::-1]:
                if contributions[index] <= 0 or len(features) == 6:
                    break
                sources = [d["path"] for i, d in enumerate(documents) if per_file[i, index] > 0]
                features.append({"term": str(terms[index]), "contribution": float(contributions[index]),
                                 "files": sources})
            return (features, "Positive TF-IDF × coefficient contributions to the predicted class score; "
                              "these are associations, not proof of malicious behavior.")
        except Exception:
            logger.info("Feature explanation unavailable", exc_info=True)
            return [], UNSUPPORTED
