"""
Dựng models/v4/explain_reference.json — dữ liệu tham chiếu cho giải thích SHAP theo nhóm và
phân tích what-if (xem src/explainability/factor_analysis.py và counterfactual.py).

KHÔNG cần model: chỉ dùng dữ liệu gốc + preprocessor/feature_medians đã có. Chạy lại khi đổi
dữ liệu hoặc đổi feature_version:
    python -m scripts.build_explain_reference            # ghi file
    python -m scripts.build_explain_reference --update-manifest   # ghi + thêm SHA-256 vào manifest

Có --update-manifest thì backend (V4_ACTIVE=1) tự kiểm tra SHA-256 của file này khi khởi động,
giống 4 artifact còn lại; file bị sửa -> backend từ chối nạp.
"""
import argparse
import hashlib
import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib
import numpy as np
import pandas as pd

from src.data.cleaning import clean_categorical_codes
from src.data.load_data import load_raw_data
from src.explainability.counterfactual import BILL_COLS, PAY_COLS, PAYAMT_COLS, RAW_INPUTS
from src.explainability.factor_analysis import build_groups
from src.features.feature_engineering import add_derived_features

V4 = ROOT / "models" / "v4"
OUT = V4 / "explain_reference.json"
N_REFERENCE = 1000
SEED = 42


def _q(series: pd.Series, qs: dict[str, float]) -> dict[str, float]:
    return {name: float(round(series.quantile(q), 4)) for name, q in qs.items()}


def build() -> dict:
    manifest = json.loads((V4 / "manifest.json").read_text(encoding="utf-8"))
    cols = manifest["feature_columns"]
    df = clean_categorical_codes(load_raw_data()).dropna(subset=["DEFAULT"]).reset_index(drop=True)
    y = df["DEFAULT"].astype(int)
    medians = joblib.load(V4 / "feature_medians.joblib")
    fe = add_derived_features(df.drop(columns=["DEFAULT"]), medians=medians)[cols]

    # --- nhóm đặc trưng + độ gắn kết (tương quan tuyệt đối trung bình trong nhóm)
    groups = build_groups(cols, corr=fe.corr().abs())

    # --- lưới phân vị 0..100 của từng đặc trưng (không chuẩn hoá) để tính phân vị của khách
    grid_q = np.linspace(0, 1, 101)
    grids = {c: [float(round(v, 6)) for v in fe[c].quantile(grid_q).to_numpy()] for c in cols}

    # --- tỷ lệ vỡ nợ theo từng mức trạng thái PAY_k (dữ liệu quyết định đâu là mức "tốt hơn")
    rates = {}
    for c in PAY_COLS:
        g = pd.DataFrame({"s": df[c].astype(int), "y": y}).groupby("s")["y"].agg(["size", "mean"])
        rates[c] = {str(int(s)): {"n": int(r["size"]), "rate": float(round(r["mean"], 4))} for s, r in g.iterrows()}

    # --- phân vị của nhóm khách KHÔNG vỡ nợ cho các đòn bẩy số tiền
    ok = df[y == 0]
    lowrisk = {c: _q(ok[c], {"p25": .25, "p50": .50, "p75": .75}) for c in ["LIMIT_BAL"] + BILL_COLS + PAYAMT_COLS}
    overall = {c: _q(df[c], {"p10": .10, "p50": .50, "p90": .90}) for c in BILL_COLS + PAYAMT_COLS}
    util_ok = (ok[BILL_COLS].div(ok["LIMIT_BAL"].replace(0, np.nan), axis=0)).mean(axis=1)

    # --- mẫu tham chiếu (phân tầng theo nhãn) để tính SHAP toàn cục và phân vị PD lúc chạy
    rng = np.random.RandomState(SEED)
    n1 = int(round(N_REFERENCE * y.mean()))
    idx = np.concatenate([
        rng.choice(np.flatnonzero(y == 1), n1, replace=False),
        rng.choice(np.flatnonzero(y == 0), N_REFERENCE - n1, replace=False),
    ])
    rng.shuffle(idx)
    sample = df.loc[idx, RAW_INPUTS]
    ref_rows = [{c: (int(r[c]) if float(r[c]).is_integer() else float(r[c])) for c in RAW_INPUTS}
                for _, r in sample.iterrows()]

    return {
        "schema": 1,
        "feature_version": manifest["feature_version"],
        "dataset_sha256": manifest.get("dataset_sha256"),
        "n_rows": int(len(df)),
        "default_rate": float(round(y.mean(), 4)),
        "raw_inputs": RAW_INPUTS,
        "groups": groups,
        "feature_grids": grids,
        "pay_status_rates": rates,
        "lowrisk": lowrisk,
        "overall": overall,
        "lowrisk_avg_util_median": float(round(util_ok.median(), 4)),
        "reference_rows": ref_rows,
        "note": "Dữ liệu tham chiếu để ĐỐI CHIẾU/mô tả, không phải ngưỡng chính sách tín dụng.",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--update-manifest", action="store_true")
    args = ap.parse_args()
    warnings.filterwarnings("ignore")
    ref = build()
    OUT.write_text(json.dumps(ref, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    print(f"Đã ghi {OUT.relative_to(ROOT)} ({OUT.stat().st_size/1024:.0f} KB), sha256={digest}")
    if args.update_manifest:
        mpath = V4 / "manifest.json"
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        manifest["files"]["explain_reference.json"] = digest
        mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        print("Đã cập nhật models/v4/manifest.json")


if __name__ == "__main__":
    main()
