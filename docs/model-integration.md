# Model integration

The adapter matches `skill_vulnerability_classifier_with_flags_v2.ipynb`: file assembly (Section 1.3, `read_case`), the 9 security flags (Section 1.4), v2 cleaning (Section 2.1, `normalize_text`), and the model export (Section 9). The notebook is not modified or executed by the app.

## Accepted artifacts

The default model is the stack of all six classifiers, exported by the notebook:

```python
artifact = {
    "kind": "stack",
    "base_pipelines": {name: pipeline},      # 6 fitted pipelines: TF-IDF(full_clean) + 9 flags -> classifier
    "members": ["Decision Tree", "Naive Bayes", "SVM", "KNN", "Random Forest", "XGBoost"],
    "score_methods": {name: "predict_proba" | "decision_function"},
    "meta": meta_pipeline,                   # StandardScaler + LogisticRegression on the stacked scores
    "model_name": "Stack (all 6)",
    "labels": ["normal", "suspicious", "malicious"],
    "text_input": "full_clean",
    "flag_cols": [...9 flags...],
    "test_metrics": {...}, "created": "...",
}
```

Also accepted: `kind="single"` (one text + flags pipeline in `"pipeline"`) and older text-only artifacts without `kind`. The loader rejects anything else, and any model whose classes are not normal / suspicious / malicious. Set `MODEL_PATH` to override `models/skill_classifier.joblib`.

The notebook pickled `XGBoostText` from `__main__`, so `app/xgb_text.py` holds a copy of that class and `app/model.py` registers it as `__main__.XGBoostText` before loading.

## Input parity (same as the notebook's `predict_skill`)

1. Require one SKILL.md and make uploaded paths relative to its folder.
2. Keep the first 100,000 characters of each accepted file.
3. Place SKILL.md first, then the other files sorted by relative path; prefix each with `\n### FILE: {path}\n` and join with `\n`.
4. Apply v2 `normalize_text` (`app/preprocessing.py`): remove generator notes, the generator's "… Review" headings and "is an optional", the `### FILE:` headers; then URLs → `tok_url host`, script paths → `tok_script`, IPs → `tok_ipaddr`, hex → `tok_hexblob`, base64 → `tok_b64blob`.
5. Compute the 9 flags from the raw files with `flags_from_files` (`app/flags.py`): text flags in the whole skill, code flags in the scripts only, generator notes removed first.
6. Build a one-row DataFrame `{"full_clean": text, **flags}`. For the stack, each base pipeline gives its scores, the scores are joined in `members` order, and the meta-model gives the label and probabilities.

Check: on the 1,100 test skills exported by the notebook (`llm_eval/data/skills_for_llm.jsonl`), the server's model gives exactly the notebook's predictions for all six base models, and the stack scores weighted F1 0.9764 / macro F1 0.9730, as in the notebook.

The web upload boundary is stricter than the dataset loader: UTF-8 text only, no null bytes, no binary assets, an extension allowlist, valid YAML metadata, and at most 100 files / 10 MB. Prefer **Choose folder**: flat file selection loses script folder names.

## Predictions and reasons

- The stack's probabilities come from its logistic-regression meta-model. They are not guaranteed to be calibrated.
- Reasons for the stack (and single flag models): each active flag is switched off and the input is scored again. The weight is how much the log-odds of the predicted label drop; only flags that pushed toward the label are shown, with the files that trigger the flag on their own. Word-level reasons are not shown for the stack yet (future work: SHAP).
- Older text-only linear models keep the `TF-IDF × coefficient` explanation.

## Versions

The model was trained with scikit-learn 1.6.1, XGBoost 2.1.4 and NumPy 2. `backend/pyproject.toml` pins the same scikit-learn and XGBoost versions; the loader treats scikit-learn version warnings as an error. If you retrain with other versions, pin them, run `uv lock`, and rerun the tests. `nvidia-nccl-cu12` (a GPU-only XGBoost dependency, ~200 MB) is excluded with a uv override; XGBoost's Linux wheel bundles its own OpenMP library, so the slim Docker image needs no extra system package.

Joblib artifacts are executable serialized Python: install only artifacts you trust. See [scikit-learn persistence guidance](https://scikit-learn.org/stable/model_persistence.html).
