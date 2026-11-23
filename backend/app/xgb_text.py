"""XGBoostText, copied from the training notebook (Section 3).

The saved model was pickled from a notebook, so pickle looks for this class as __main__.XGBoostText;
model.py registers it there before loading. Keep in sync with training.
"""

from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.preprocessing import LabelEncoder
from sklearn.utils.class_weight import compute_sample_weight


class XGBoostText(ClassifierMixin, BaseEstimator):
    """XGBoost that accepts the text labels (normal / suspicious / malicious) like the other models."""

    def __init__(self, n_estimators=300, max_depth=6, learning_rate=0.1, subsample=0.8,
                 colsample_bytree=0.5, random_state=42, n_jobs=1):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.learning_rate = learning_rate
        self.subsample = subsample
        self.colsample_bytree = colsample_bytree
        self.random_state = random_state
        self.n_jobs = n_jobs

    def fit(self, X, y):
        from xgboost import XGBClassifier

        self.encoder_ = LabelEncoder().fit(y)
        self.classes_ = self.encoder_.classes_
        self.model_ = XGBClassifier(n_estimators=self.n_estimators, max_depth=self.max_depth,
                                    learning_rate=self.learning_rate, subsample=self.subsample,
                                    colsample_bytree=self.colsample_bytree, random_state=self.random_state,
                                    n_jobs=self.n_jobs, tree_method="hist", missing=0.0, eval_metric="mlogloss")
        self.model_.fit(X, self.encoder_.transform(y), sample_weight=compute_sample_weight("balanced", y))
        return self

    def predict(self, X):
        return self.encoder_.inverse_transform(self.model_.predict(X))

    def predict_proba(self, X):
        return self.model_.predict_proba(X)

    @property
    def feature_importances_(self):
        return self.model_.feature_importances_
