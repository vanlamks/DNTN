"""V30: bộ xếp khách mới vào phân khúc (hàm thuần, không cần FastAPI/DB)."""
import hashlib
from pathlib import Path

import joblib
import numpy as np
import pytest

from src.clustering.serving import assign_segments, segment_info

V4 = Path(__file__).resolve().parents[1] / "models" / "v4"


@pytest.fixture(scope="module")
def seg():
    p = V4 / "segmenter.joblib"
    if not p.exists():
        pytest.skip("chưa chạy scripts/train_segmenter.py")
    return joblib.load(p)


def test_sidecar_hash_matches_segmenter(seg):
    sha = (V4 / "segmenter.sha256").read_text(encoding="utf-8").strip()
    assert hashlib.sha256((V4 / "segmenter.joblib").read_bytes()).hexdigest() == sha


def test_profiles_ordered_by_default_rate(seg):
    rates = [p["default_rate"] for p in sorted(seg["profiles"], key=lambda p: p["id"])]
    assert rates == sorted(rates)                      # id 0 = vỡ nợ thấp nhất ... id cuối = cao nhất
    assert abs(sum(p["share"] for p in seg["profiles"]) - 1) < 1e-9
    assert len(seg["profiles"]) == 4


def test_assign_shape_and_range(seg):
    rng = np.random.default_rng(0)
    X = rng.normal(size=(50, len(seg["feature_columns"])))
    ids = assign_segments(seg, X)
    assert ids.shape == (50,) and set(ids) <= {0, 1, 2, 3}


def test_extreme_values_are_clipped_not_crashing(seg):
    X = np.zeros((1, len(seg["feature_columns"])))
    X[0, 26] = 1330.0                                  # PAY_RATIO cực đoan như trong dữ liệu thật
    assert assign_segments(seg, X)[0] in {0, 1, 2, 3}
    assert np.array_equal(assign_segments(seg, X), assign_segments(seg, np.clip(X, -5, 5)))


def test_known_centroids_map_to_own_segment(seg):
    """Tâm cụm của chính K-Means (trong không gian PCA) phải được gán về đúng phân khúc tương ứng."""
    pca, km, idm = seg["pca"], seg["kmeans"], seg["id_map"]
    X = pca.inverse_transform(km.cluster_centers_)
    got = assign_segments(seg, X)
    assert list(got) == [idm[i] for i in range(len(idm))]


def test_highest_risk_segment_is_the_delinquent_one(seg):
    top = max(seg["profiles"], key=lambda p: p["default_rate"])
    others = [p for p in seg["profiles"] if p is not top]
    assert top["default_rate"] > 2 * max(p["default_rate"] for p in others)   # nhóm trễ hạn kéo dài tách hẳn
    assert top["profile"]["DELAY_MONTHS"] > max(p["profile"]["DELAY_MONTHS"] for p in others)
    assert segment_info(seg, top["id"]) is top
    assert segment_info(seg, 99) is None
