"""
Báo cáo PHÂN KHÚC: so sánh phân cụm trong không gian PCA và không gian gốc (không PCA).

Tái hiện đúng Stage 0 -> 2 của main.py (cùng split, cùng đặc trưng phái sinh, cùng
tiền xử lý, PCA giữ >= 90% phương sai, K-Means k=4), rồi so sánh với K-Means chạy thẳng
trên không gian đã chuẩn hoá nhưng CHƯA giảm chiều. Kết quả ghi ra
outputs/segmentation/pca_vs_raw.json để API và trang Phân khúc đọc.

Chạy từ thư mục gốc:  python scripts/build_segmentation_report.py [--seed 42]
Chỉ cần numpy/pandas/scikit-learn/scipy/openpyxl (không cần xgboost/shap).

Quy tắc chọn không gian (Pipeline_v2, mục 2.3): 2 chỉ số cùng chỉ về một phía -> chọn phía đó;
mâu thuẫn -> ưu tiên Silhouette. Quyết định khoa học vẫn do con người xác nhận.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import linear_sum_assignment  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score,
)

from src.clustering.pca import fit_pca, fit_pca_full, select_n_components  # noqa: E402
from src.config import CATEGORICAL_COLS, N_CLUSTERS, OUTPUTS_DIR, PCA_VARIANCE_THRESHOLD  # noqa: E402
from src.data.cleaning import clean_categorical_codes  # noqa: E402
from src.data.load_data import load_raw_data  # noqa: E402
from src.data.split import split_train_test  # noqa: E402
from src.features.feature_engineering import add_derived_features  # noqa: E402
from src.features.preprocessing import build_preprocessor, fit_transform_preprocessor  # noqa: E402

SIL_SAMPLE = 10000
PROFILE_COLS = ["LIMIT_BAL", "AGE", "PAY_1", "BILL_AMT1", "PAY_AMT1", "UTIL_RATIO_1", "DELAY_MONTHS"]
OUT_PATH = OUTPUTS_DIR / "segmentation" / "pca_vs_raw.json"


def space_metrics(X: np.ndarray, labels: np.ndarray, seed: int) -> dict:
    return {
        "silhouette": float(silhouette_score(X, labels, sample_size=min(SIL_SAMPLE, len(X)), random_state=seed)),
        "davies_bouldin": float(davies_bouldin_score(X, labels)),
        "calinski_harabasz": float(calinski_harabasz_score(X, labels)),
    }


def choose_space(raw: dict, pca: dict) -> dict:
    """Silhouette cao hơn = tốt; Davies-Bouldin thấp hơn = tốt. Đồng thuận -> chọn; mâu thuẫn -> Silhouette."""
    sil_pick = "pca" if pca["silhouette"] > raw["silhouette"] else "raw"
    db_pick = "pca" if pca["davies_bouldin"] < raw["davies_bouldin"] else "raw"
    if sil_pick == db_pick:
        return {"chosen": sil_pick, "agree": True, "rule": "consensus"}
    return {"chosen": sil_pick, "agree": False, "rule": "silhouette_priority"}


def align_labels(ref: np.ndarray, other: np.ndarray, k: int) -> tuple[np.ndarray, list[int]]:
    """Đổi nhãn `other` sao cho trùng tối đa với `ref` (Hungarian) — để so sánh cùng id phân khúc."""
    cont = np.zeros((k, k), dtype=int)
    for a, b in zip(ref, other):
        cont[a, b] += 1
    rows, cols = linear_sum_assignment(-cont)
    mapping = {int(c): int(r) for r, c in zip(rows, cols)}
    return np.array([mapping[int(x)] for x in other]), [mapping[i] for i in range(k)]


def cluster_table(labels: np.ndarray, y: pd.Series, prof: pd.DataFrame) -> list[dict]:
    out = []
    for c in sorted(set(labels)):
        m = labels == c
        row = {
            "id": int(c), "n": int(m.sum()), "share": float(m.mean()),
            "default_rate": float(y[m].mean()),
            "profile": {k: float(prof.loc[m, k].mean()) for k in PROFILE_COLS if k in prof},
        }
        out.append(row)
    return out


MONTHS = ["Tháng 4", "Tháng 5", "Tháng 6", "Tháng 7", "Tháng 8", "Tháng 9"]   # UCI 2005: chỉ số 6 = tháng 4 ... chỉ số 1 = tháng 9
CRITERIA = [  # (cột, nhãn hiển thị, giải thích ngắn dành cho người đọc)
    ("LIMIT_BAL", "Hạn mức tín dụng", "Hạn mức cấp cho khách"),
    ("UTIL_RATIO_1", "Mức sử dụng hạn mức", "Dư nợ tháng gần nhất / hạn mức"),
    ("DELAY_MONTHS", "Số tháng trễ hạn (trong 6 tháng)", "Tổng số tháng có trễ hạn"),
    ("PAY_1", "Trạng thái trả nợ gần nhất", "-1 trả đủ; 1 trở lên: trễ từ 1 tháng"),
    ("BILL_AMT1", "Dư nợ sao kê gần nhất", "Số dư thẻ tháng 9"),
    ("PAY_AMT1", "Số tiền đã trả gần nhất", "Thanh toán tháng 9"),
]


def timeline_payload(lab: np.ndarray, raw: pd.DataFrame, fe: pd.DataFrame, y: pd.Series) -> dict:
    """Diễn biến 6 tháng của từng cụm (trễ hạn, mức sử dụng hạn mức, dư nợ, số tiền trả) và các tiêu chí phân chia cụm."""
    raw = raw.reset_index(drop=True)
    lim = raw["LIMIT_BAL"].replace(0, np.nan)
    clusters = []
    for c in sorted(set(lab)):
        m = lab == c
        delay, util, bill, paid = [], [], [], []
        for i in range(6, 0, -1):   # tháng 4 -> tháng 9
            delay.append(float(raw.loc[m, f"PAY_{i}"].mean()))
            util.append(float((raw.loc[m, f"BILL_AMT{i}"] / lim[m]).clip(0, 1.5).mean()))
            bill.append(float(raw.loc[m, f"BILL_AMT{i}"].mean()))
            paid.append(float(raw.loc[m, f"PAY_AMT{i}"].mean()))
        clusters.append({"id": int(c), "n": int(m.sum()), "default_rate": float(y[m].mean()),
                         "delay": delay, "utilization": util, "bill": bill, "paid": paid})
    criteria = []
    for col, label, hint in CRITERIA:
        if col not in fe:
            continue
        mu, sd = float(fe[col].mean()), float(fe[col].std()) or 1.0
        criteria.append({"feature": col, "label": label, "hint": hint, "overall_mean": mu,
                         "by_cluster": [{"id": int(c), "mean": float(fe.loc[lab == c, col].mean()),
                                         "z": float((fe.loc[lab == c, col].mean() - mu) / sd)} for c in sorted(set(lab))]})
    return {"months": MONTHS, "clusters": clusters, "criteria": criteria,
            "note": "Dữ liệu UCI Đài Loan 4-9/2005. Nhãn vỡ nợ là của tháng kế tiếp, nên không có tỷ lệ vỡ nợ theo từng tháng."}


def build(seed: int) -> dict:
    df = clean_categorical_codes(load_raw_data())
    X_train, _X_test, y_train, _y_test = split_train_test(df, random_state=seed)
    X_fe, _med = add_derived_features(X_train)
    num_cols = [c for c in X_fe.columns if c not in CATEGORICAL_COLS]
    pre = build_preprocessor(num_cols)
    X_proc, names = fit_transform_preprocessor(pre, X_fe)
    y = y_train.reset_index(drop=True)
    X_fe = X_fe.reset_index(drop=True)

    pca_full = fit_pca_full(X_proc, random_state=seed)
    n_comp = select_n_components(pca_full)
    pca = fit_pca(X_proc, n_components=n_comp, random_state=seed)
    Z = pca.transform(X_proc)
    Xr = X_proc.to_numpy()

    km_pca = KMeans(n_clusters=N_CLUSTERS, random_state=seed, n_init=10).fit(Z)
    km_raw = KMeans(n_clusters=N_CLUSTERS, random_state=seed, n_init=10).fit(Xr)
    lab_pca = km_pca.labels_
    lab_raw, mapping = align_labels(lab_pca, km_raw.labels_, N_CLUSTERS)

    m_pca = space_metrics(Z, lab_pca, seed)
    m_raw = space_metrics(Xr, km_raw.labels_, seed)

    # Độ bền theo seed (chỉ Silhouette, mẫu con) — cho thấy chênh lệch không phải do may rủi
    seeds = [seed, 7, 123]
    robust = []
    for s in seeds:
        lp = KMeans(n_clusters=N_CLUSTERS, random_state=s, n_init=10).fit_predict(Z)
        lr = KMeans(n_clusters=N_CLUSTERS, random_state=s, n_init=10).fit_predict(Xr)
        robust.append({
            "seed": s,
            "raw": float(silhouette_score(Xr, lr, sample_size=SIL_SAMPLE, random_state=s)),
            "pca": float(silhouette_score(Z, lp, sample_size=SIL_SAMPLE, random_state=s)),
        })

    cont = np.zeros((N_CLUSTERS, N_CLUSTERS), dtype=int)
    for a, b in zip(lab_pca, lab_raw):
        cont[a, b] += 1

    ev = pca_full.explained_variance_ratio_
    cum = np.cumsum(ev)
    comps = pca.components_
    loadings = []
    for i in range(min(3, n_comp)):
        idx = np.argsort(-np.abs(comps[i]))[:6]
        loadings.append({
            "pc": i + 1, "variance": float(ev[i]),
            "top": [{"feature": str(names[j]).split("__", 1)[-1], "weight": float(comps[i][j])} for j in idx],
        })

    rng = np.random.default_rng(seed)
    pick = rng.choice(len(Z), size=min(800, len(Z)), replace=False)
    scatter = [{"x": round(float(Z[i, 0]), 3), "y": round(float(Z[i, 1]), 3),
                "pca": int(lab_pca[i]), "raw": int(lab_raw[i]), "default": int(y.iloc[i])} for i in pick]

    return {
        "meta": {
            "seed": seed, "n_train": int(len(Z)), "n_clusters": N_CLUSTERS,
            "n_features": int(Xr.shape[1]), "n_components": int(n_comp),
            "variance_threshold": PCA_VARIANCE_THRESHOLD,
            "variance_kept": float(cum[n_comp - 1]), "silhouette_sample": SIL_SAMPLE,
            "default_rate": float(y.mean()),
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": "data/raw/dt.xlsx (UCI Taiwan 2005), tập train 80%",
        },
        "pca": {
            "explained_variance_ratio": [round(float(v), 5) for v in ev[:20]],
            "cumulative": [round(float(v), 5) for v in cum[:20]],
            "loadings": loadings,
        },
        "spaces": {
            "pca": {"label": "PCA", "dims": int(n_comp), "metrics": m_pca, "clusters": cluster_table(lab_pca, y, X_fe)},
            "raw": {"label": "Không PCA", "dims": int(Xr.shape[1]), "metrics": m_raw, "clusters": cluster_table(lab_raw, y, X_fe)},
        },
        "decision": choose_space(m_raw, m_pca),
        "agreement": {
            "ari": float(adjusted_rand_score(lab_pca, lab_raw)),
            "same_cluster_share": float((lab_pca == lab_raw).mean()),
            "contingency": cont.tolist(),
            "raw_to_pca_mapping": mapping,
        },
        "robustness": robust,
        "timeline": timeline_payload(lab_pca, X_train, X_fe, y),
        "scatter": scatter,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--save-db", action="store_true", help="Lưu thêm vào PostgreSQL (bảng segmentation_reports)")
    args = ap.parse_args()
    report = build(args.seed)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Đã ghi", OUT_PATH.relative_to(ROOT))
    if args.save_db:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        from src.persistence.writer import save_segmentation_report
        print("Đã lưu vào PostgreSQL, segmentation_reports.id =", save_segmentation_report(report))
    for k in ("raw", "pca"):
        s = report["spaces"][k]
        print(k, s["dims"], {m: round(v, 4) for m, v in s["metrics"].items()},
              [(c["id"], c["n"], round(c["default_rate"], 3)) for c in s["clusters"]])
    print("quyết định:", report["decision"], "ARI:", round(report["agreement"]["ari"], 3))


if __name__ == "__main__":
    main()
