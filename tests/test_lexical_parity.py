"""The inference-only linear model must match scikit-learn's predict_proba exactly."""

import numpy as np
from scipy.sparse import random as sparse_random
from sklearn.linear_model import LogisticRegression

from injguard.detectors.lexical import _Linear


def test_linear_matches_sklearn():
    rng = np.random.default_rng(0)
    X = sparse_random(300, 50, density=0.2, format="csr", random_state=1)
    y = rng.integers(0, 2, 300)
    clf = LogisticRegression(max_iter=2000).fit(X, y)
    lin = _Linear(clf.coef_.astype(np.float64), clf.intercept_.astype(np.float64))
    np.testing.assert_allclose(lin.predict_proba(X), clf.predict_proba(X), rtol=1e-12, atol=1e-12)
