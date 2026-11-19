# Model integration

The adapter matches the supplied `skill_vulnerability_classifier.ipynb`, specifically file assembly (cell 9), normalization (cell 15), and artifact export (cell 43). The original notebook is not modified or executed.

## Accepted artifact

```python
artifact = {
    "pipeline": final_models[export_name],  # fitted TF-IDF + fitted classifier
    "model_name": export_name,
    "labels": ["normal", "suspicious", "malicious"],
    "text_input": "full_clean",
    # other notebook metadata is allowed
}
joblib.dump(artifact, "skill_classifier.joblib")
```

The model must predict the three string labels. The API title-cases them for display. The loader rejects missing/invalid artifacts and unsupported `text_input` settings rather than silently applying the wrong preprocessing. Set `MODEL_PATH` to override `models/model.joblib` (relative to the backend working directory).

## Input parity

1. Require one SKILL.md and normalize uploaded paths relative to its containing directory.
2. Keep the first 100,000 characters of each accepted file.
3. Place SKILL.md first, then other files sorted by relative path.
4. Prefix each supporting file with `\n### FILE: {relative_path}\n` and join pieces with `\n`.
5. Apply the notebook's `normalize_text`: strip generator comments; normalize URLs, IP addresses, hexadecimal strings, and base64-like strings.
6. Pass the normalized text in a one-item list to the exported pipeline. Its fitted TF-IDF transformer supplies the exact training vocabulary.

The web upload boundary is intentionally stricter than the dataset loader: UTF-8 text only, no null bytes, no binary assets, a source-file extension allowlist, valid YAML metadata, and at most 100 files / 10 MB. The notebook replaces invalid UTF-8 and skips binary files; the app rejects them with a message. UTF-8 BOM is stripped for web validation. Valid accepted UTF-8 text follows the same assembly and normalization. Prefer **Choose folder** because flat file selection loses script directory names, which are included in the model text.

## Predictions and reasons

- All four notebook classifier types can predict through the fitted pipeline.
- Decision Tree, ComplementNB, and KNN expose `predict_proba`; the API reports its distribution and the probability for the predicted label. These are not guaranteed calibrated probabilities.
- LinearSVC has no `predict_proba`; confidence and probabilities are null. No sigmoid/softmax conversion is used to invent confidence. If you require SVM probabilities, calibrate on training-only folds and export the calibrated model, then adjust explanation support as needed.
- For a two-stage TF-IDF + linear coefficient classifier, explanations rank positive `TF-IDF × coefficient` contributions to the predicted class score. This matches the notebook's SVM explanation approach, restricted to positive evidence. File references are found using the same vectorizer on normalized file sections; a feature formed across a section boundary is labeled combined text.
- Other classifier types currently report feature explanations as unavailable. Global tree importance is not falsely presented as a per-request explanation. Add model-specific local explanations in `ModelService.explain` if needed.

## Reproducibility

Use the same Python and dependency versions as training. The notebook does not record installed package versions, so the repository lockfile is a tested application environment, not proof of compatibility with an existing export. Record versions in the training environment:

```python
import sys, sklearn, numpy, scipy, joblib
print(sys.version)
print({"scikit-learn": sklearn.__version__, "numpy": numpy.__version__,
       "scipy": scipy.__version__, "joblib": joblib.__version__})
```

Pin corresponding versions in `backend/pyproject.toml`, run `uv lock`, then rerun tests. The loader treats sklearn version mismatch warnings as incompatibility. Never refit the vectorizer on uploads.

Joblib artifacts are executable serialized Python: install only artifacts you trust. See [scikit-learn persistence guidance](https://scikit-learn.org/stable/model_persistence.html).
