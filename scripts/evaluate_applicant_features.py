"""
Đo xem thông tin người vay (thu nhập, nhà ở, hộ gia đình) có THỰC SỰ làm model chính xác hơn không.

Chỉ chạy được khi bạn có bộ dữ liệu THẬT có nhãn vỡ nợ quan sát được (xem docs/V12_APPLICANT_FEATURES.md).
UCI không có các biến này nên không thể dùng UCI để chứng minh.

Đầu vào: CSV, mỗi dòng 1 khoản/khách, gồm
  - 23 cột thẻ như UCI (LIMIT_BAL, SEX, ..., PAY_AMT6)   [cột có sẵn trong model hiện tại]
  - các cột khai báo: monthly_income, other_income_monthly, housing_status, monthly_rent,
    monthly_mortgage_payment, monthly_debt_payment, has_family, household_size, num_dependents,
    household_income_monthly, spouse_income_monthly, employment_months, num_active_loans, income_currency
  - DEFAULT_OBSERVED (0/1: vỡ nợ trong cửa sổ quan sát SAU ngày chốt đặc trưng)
  - cột ngày chốt `snapshot_date` (tuỳ chọn; có thì chia train/test THEO THỜI GIAN, tránh rò rỉ)

So sánh: (A) chỉ đặc trưng thẻ  vs  (B) thẻ + đặc trưng người vay, cùng chia dữ liệu, cùng thuật toán.
Báo AUC, PR-AUC và khoảng tin cậy bootstrap 95% của ΔAUC (B − A). Từ chối chạy nếu quá ít dữ liệu.

  python scripts/evaluate_applicant_features.py --csv data/labelled_applicants.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.metrics import average_precision_score, roc_auc_score  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402

from backend.api.schemas.customer import ApplicantContext  # noqa: E402
from src.features.applicant_features import APPLICANT_FEATURE_COLUMNS, applicant_feature_row  # noqa: E402

MIN_ROWS, MIN_DEFAULTS = 2000, 200
CARD_COLS = (["LIMIT_BAL", "SEX", "EDUCATION", "MARRIAGE", "AGE"] + [f"PAY_{i}" for i in range(1, 7)]
             + [f"BILL_AMT{i}" for i in range(1, 7)] + [f"PAY_AMT{i}" for i in range(1, 7)])
CTX_KEYS = ["monthly_income", "other_income_monthly", "housing_status", "monthly_rent", "monthly_mortgage_payment",
            "monthly_debt_payment", "has_family", "household_size", "num_dependents", "household_income_monthly",
            "spouse_income_monthly", "employment_months", "num_active_loans", "income_currency",
            "owns_car", "car_age_years", "credit_enquiries_12m", "prior_loan_refusals"]


def check_size(y: pd.Series) -> None:
    if len(y) < MIN_ROWS or int(y.sum()) < MIN_DEFAULTS:
        raise SystemExit(f"Quá ít dữ liệu để kết luận (cần >= {MIN_ROWS} dòng và >= {MIN_DEFAULTS} ca vỡ nợ; "
                         f"hiện {len(y)} dòng, {int(y.sum())} ca). Kết quả trên dữ liệu nhỏ dễ là ngẫu nhiên.")


def applicant_frame(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for rec in df.to_dict("records"):
        ctx = {k: (None if pd.isna(rec.get(k)) else rec[k]) for k in CTX_KEYS if k in rec}
        ctx.setdefault("income_currency", "VND")
        if ctx.get("income_currency") is None:
            ctx["income_currency"] = "VND"
        rows.append(applicant_feature_row(ApplicantContext(**ctx)))
    return pd.DataFrame(rows, index=df.index, columns=APPLICANT_FEATURE_COLUMNS)


def split(df: pd.DataFrame, seed: int):
    if "snapshot_date" in df:  # theo thời gian: train = 80% sớm nhất, test = 20% muộn nhất
        order = pd.to_datetime(df["snapshot_date"]).sort_values().index
        cut = int(len(order) * 0.8)
        return order[:cut], order[cut:]
    return train_test_split(df.index, test_size=0.2, random_state=seed, stratify=df["DEFAULT_OBSERVED"])


def fit_predict(Xtr, ytr, Xte, seed):
    # Cột rỗng hoàn toàn trên tập train (khách chưa khai) làm HistGradientBoosting lỗi và cũng không mang thông tin
    keep = [c for c in Xtr.columns if Xtr[c].notna().any()]
    Xtr, Xte = Xtr[keep], Xte[keep]
    m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.06, max_depth=4, random_state=seed)
    return m.fit(Xtr, ytr).predict_proba(Xte)[:, 1]


def bootstrap_delta(y, pa, pb, n=1000, seed=0):
    rng = np.random.default_rng(seed)
    y, pa, pb = np.asarray(y), np.asarray(pa), np.asarray(pb)
    out = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if y[i].min() == y[i].max():
            continue
        out.append(roc_auc_score(y[i], pb[i]) - roc_auc_score(y[i], pa[i]))
    return float(np.mean(out)), float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def evaluate_many(df: pd.DataFrame, baselines: dict[str, list[str]], seed: int = 42) -> dict:
    """Với mỗi baseline A: so A với A + đặc trưng người vay (B), cùng chia dữ liệu, cùng thuật toán.
    Ngoài ra báo AUC của CHỈ đặc trưng người vay để biết bản thân chúng mạnh cỡ nào."""
    y = df["DEFAULT_OBSERVED"].astype(int)
    check_size(y)
    app = applicant_frame(df)
    tr, te = split(df, seed)
    out = {"n_train": len(tr), "n_test": len(te), "default_rate_test": float(y.loc[te].mean()),
           "split": "time" if "snapshot_date" in df else "stratified_random", "baselines": {}}
    p_app = fit_predict(app.loc[tr], y.loc[tr], app.loc[te], seed)
    out["applicant_only_auc"] = roc_auc_score(y.loc[te], p_app)
    for name, cols in baselines.items():
        base = df[cols].astype(float)
        pa = fit_predict(base.loc[tr], y.loc[tr], base.loc[te], seed)
        pb = fit_predict(pd.concat([base, app], axis=1).loc[tr], y.loc[tr], pd.concat([base, app], axis=1).loc[te], seed)
        d, lo, hi = bootstrap_delta(y.loc[te], pa, pb, seed=seed)
        out["baselines"][name] = {
            "A_base": {"auc": roc_auc_score(y.loc[te], pa), "pr_auc": average_precision_score(y.loc[te], pa)},
            "B_base_plus_applicant": {"auc": roc_auc_score(y.loc[te], pb), "pr_auc": average_precision_score(y.loc[te], pb)},
            "delta_auc": {"mean": d, "ci95": [lo, hi], "significant": lo > 0 or hi < 0},
        }
    return out


def evaluate(df: pd.DataFrame, seed: int = 42) -> dict:
    """Dạng cũ cho dữ liệu có 23 cột thẻ kiểu UCI: baseline = đặc trưng thẻ."""
    r = evaluate_many(df, {"card": CARD_COLS}, seed)["baselines"]["card"]
    return {"A_card_only": r["A_base"], "B_card_plus_applicant": r["B_base_plus_applicant"], "delta_auc": r["delta_auc"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--format", choices=["uci_like", "homecredit"], default="uci_like",
                    help="homecredit: --csv là application_train.csv gốc của Kaggle")
    ap.add_argument("--nrows", type=int, default=None, help="chỉ đọc N dòng đầu (chạy thử cho nhanh)")
    args = ap.parse_args()
    if args.format == "homecredit":
        from scripts.prepare_home_credit import BASELINES, load_application_train
        res = evaluate_many(load_application_train(args.csv, args.nrows), BASELINES, args.seed)
    else:
        res = evaluate_many(pd.read_csv(args.csv, nrows=args.nrows), {"card": CARD_COLS}, args.seed)
    print({k: v for k, v in res.items() if k != "baselines"})
    for name, r in res["baselines"].items():
        d = r["delta_auc"]
        verdict = ("có ý nghĩa thống kê, đặc trưng người vay giúp ích" if d["significant"] and d["mean"] > 0
                   else "chưa chứng minh được cải thiện")
        print(f"\n[{name}] A={r['A_base']['auc']:.4f}  B={r['B_base_plus_applicant']['auc']:.4f}  "
              f"ΔAUC={d['mean']:+.4f} (95% CI {d['ci95'][0]:+.4f}…{d['ci95'][1]:+.4f}) -> {verdict}")


if __name__ == "__main__":
    main()
