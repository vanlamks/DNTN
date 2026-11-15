"""
Huấn luyện BỘ XẾP KHÁCH MỚI VÀO PHÂN KHÚC cho luồng phục vụ (V4_ACTIVE), để mỗi dự đoán có mã phân khúc thật
(trước đây luôn là -1) và analyst/admin phân tích được theo phân khúc.

  - Dùng đúng bộ chuẩn hoá và trung vị của mô hình đang phục vụ (models/v4/preprocessor.joblib, feature_medians.joblib)
    nên không lệch đặc trưng; 35 đặc trưng, không nhân khẩu học.
  - PCA giữ >= PCA_VARIANCE_THRESHOLD phương sai, K-Means k = N_CLUSTERS, seed 42. Học không giám sát trên toàn bộ dữ liệu
    UCI; nhãn vỡ nợ CHỈ dùng để mô tả hồ sơ phân khúc, không tham gia phân cụm.
  - Mã phân khúc đánh lại theo tỷ lệ vỡ nợ tăng dần (0 = thấp nhất).
  - Ghi models/v4/segmenter.joblib và models/v4/segmenter.sha256 (bộ nạp kiểm tra SHA-256 trước khi nạp). Không sửa manifest.json
    của mô hình dự báo, nên chạy script này không làm hỏng việc xác thực artifact đang có.
Chạy: python scripts/train_segmenter.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.metrics import silhouette_score  # noqa: E402

from backend.services.segment_labels import label_clusters  # noqa: E402
from src.config import N_CLUSTERS, PCA_VARIANCE_THRESHOLD  # noqa: E402
from src.data.load_data import load_raw_data  # noqa: E402
from src.features.feature_engineering import add_derived_features  # noqa: E402

V4 = ROOT / "models" / "v4"
SEED = 42
CLIP = 5.0


def main() -> None:
    manifest = json.loads((V4 / "manifest.json").read_text(encoding="utf-8"))
    cols = manifest["feature_columns"]
    pre = joblib.load(V4 / "preprocessor.joblib")
    med = joblib.load(V4 / "feature_medians.joblib")
    df = load_raw_data().dropna(subset=["DEFAULT"]).copy()
    y = df["DEFAULT"].astype(int).to_numpy()
    fe = add_derived_features(df.drop(columns=["DEFAULT"]), medians=med)
    fe = fe[0] if isinstance(fe, tuple) else fe
    X = np.clip(pre.transform(fe[cols]), -CLIP, CLIP)   # cắt ±5σ: vài hồ sơ tỷ lệ trả nợ cực đoan (hàng trăm σ) làm PCA/K-Means sinh cụm 1 khách

    pca = PCA(n_components=PCA_VARIANCE_THRESHOLD, random_state=SEED).fit(X)
    Z = pca.transform(X)
    km = KMeans(N_CLUSTERS, n_init=10, random_state=SEED).fit(Z)
    lab = km.labels_
    rates = np.array([y[lab == c].mean() for c in range(N_CLUSTERS)])
    order = np.argsort(rates)                      # order[i] = nhãn K-Means của phân khúc xếp hạng i
    id_map = np.empty(N_CLUSTERS, dtype=int)
    id_map[order] = np.arange(N_CLUSTERS)
    new = id_map[lab]

    clusters = []
    for i in range(N_CLUSTERS):
        m = new == i
        sub = fe.loc[fe.index[m]]
        clusters.append({"id": i, "n": int(m.sum()), "share": float(m.mean()), "default_rate": float(y[m].mean()),
                         "profile": {k: float(sub[k].mean()) for k in
                                     ("LIMIT_BAL", "UTIL_RATIO_1", "DELAY_MONTHS", "PAY_1", "BILL_AMT1", "PAY_AMT1")}})
    names = label_clusters(clusters)
    for c in clusters:
        c["name"], c["description"], c["rank"] = names[c["id"]]["name"], names[c["id"]]["description"], names[c["id"]]["rank"]

    seg = {"pca": pca, "kmeans": km, "id_map": id_map.tolist(), "profiles": clusters, "feature_columns": cols,
           "n_components": int(pca.n_components_), "n_rows": int(len(y)), "seed": SEED, "base_rate": float(y.mean()),
           "silhouette": float(silhouette_score(Z, lab, sample_size=8000, random_state=SEED)),
           "feature_version": manifest["feature_version"], "clip": CLIP,
           "note": "Học không giám sát; nhãn vỡ nợ chỉ để mô tả hồ sơ. Tên nhóm tự sinh, cần người nghiệp vụ xác nhận."}
    out = V4 / "segmenter.joblib"
    joblib.dump(seg, out)
    (V4 / "segmenter.sha256").write_text(hashlib.sha256(out.read_bytes()).hexdigest() + "\n", encoding="utf-8")
    print(f"Đã ghi {out}  (PCA {seg['n_components']} chiều, silhouette {seg['silhouette']:.3f})")
    for c in clusters:
        print(f"  {c['id']}: {c['name']:34s} n={c['n']:6d} ({c['share']*100:4.1f}%)  vỡ nợ {c['default_rate']*100:5.1f}%  {c['description'][:70]}")


if __name__ == "__main__":
    main()
