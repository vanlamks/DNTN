"""
Model 2 (bổ trợ) + gộp với model 1 ở mức log-odds.

  logit(PD_cuối) = logit(PD1) + w * độ_đầy_đủ * (logit(PD2) - logit_trung_bình_model2)
Chỉ cộng phần model 2 cho thấy khách này hơn/kém khách TRUNG BÌNH của Home Credit, nên không làm lệch mặt bằng đã
hiệu chỉnh ở model 1. Giả định độc lập giữa hai model (khác nguồn dữ liệu), w do cấu hình chọn, không tối ưu từ dữ liệu.
Thiếu thu nhập hoặc chưa có artifact -> không chạy, PD_cuối = PD1.
"""
from __future__ import annotations

import json
import logging
import math
import os
from pathlib import Path

import joblib

from backend.api.schemas.customer import ApplicantContext
from backend.services.affordability import assess_affordability
from backend.services.external_debt_summary import to_ntd
from src.features.model2_features import build_features, completeness

logger = logging.getLogger(__name__)
MODEL_DIR = Path(__file__).resolve().parents[2] / "models" / "v20"
MODEL2_WEIGHT = float(os.getenv("MODEL2_WEIGHT", "0.5"))  # có nhập thông tin bổ sung thì tính; không nhập thì PD cuối = PD mô hình 1; 0 = tắt hẳn
MAX_SHIFT = 1.5   # trần |dịch log-odds| để một model phụ không lấn át model 1

_cache: dict = {}


def _load():
    if "m" not in _cache:
        try:
            _cache["m"] = joblib.load(MODEL_DIR / "model2.joblib")
            _cache["meta"] = json.loads((MODEL_DIR / "model2_meta.json").read_text(encoding="utf-8"))
        except Exception:
            logger.warning("Chưa có model 2 (models/v20). Chạy scripts/train_model2.py")
            _cache["m"] = None
    return _cache["m"], _cache.get("meta")


def _logit(p: float) -> float:
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def combine_pd(pd1: float, aff: dict | None, ctx: ApplicantContext | None) -> dict:
    """Trả dict: pd1, pd2, pd_final, used, completeness, weight, shift, reason."""
    base = {"pd1": pd1, "pd2": None, "pd_final": pd1, "used": False, "completeness": 0.0,
            "weight": MODEL2_WEIGHT, "shift_logit": 0.0, "missing": [], "reason": None, "auc_model2": None}
    model, meta = _load()
    if ctx is None or aff is None:
        base["reason"] = "Chưa nhập thông tin bổ sung: kết quả chỉ dựa trên model 1."
        return base
    if model is None:
        base["reason"] = "Chưa có model 2: kết quả chỉ dựa trên model 1."
        return base
    income = aff.get("personal_income")
    if not income or income <= 0:
        base["reason"] = "Thiếu thu nhập: không chạy model 2, kết quả chỉ dựa trên model 1."
        return base
    cur = ctx.income_currency
    debt = aff.get("debt_payment")
    hh = ctx.household_size if ctx.household_size else (1 if ctx.has_family is not True else None)
    dep = ctx.num_dependents if ctx.num_dependents is not None else (0 if hh == 1 else None)
    X = build_features([income], [debt], [ctx.housing_status], [None if ctx.owns_car is None else float(ctx.owns_car)],
                       [hh], [dep], [ctx.employment_months], [ctx.credit_enquiries_12m], [ctx.car_age_years])
    X = X[[c for c in (meta.get("features") or list(X.columns)) if c in X.columns]]   # artifact cũ (8 biến) vẫn chạy
    comp = completeness(X.iloc[0])
    pd2 = float(model.predict_proba(X)[:, 1][0])
    shift = MODEL2_WEIGHT * comp * (_logit(pd2) - meta["mean_logit_train"])
    shift = max(-MAX_SHIFT, min(MAX_SHIFT, shift))
    final = 1 / (1 + math.exp(-(_logit(pd1) + shift)))
    miss = [n for n, c in (("khoản trả nợ", X["debt_ratio"]), ("tình trạng nhà ở", X["housing_owned"]),
                           ("có ô tô hay không", X["owns_car"])) if c.isna().any()]
    base.update(pd2=round(pd2, 4), pd_final=round(final, 4), used=True, completeness=round(comp, 3),
                shift_logit=round(shift, 4), missing=miss, auc_model2=meta.get("auc_holdout"),
                reason=("Gộp log-odds: model 2 học từ Home Credit (vay tiêu dùng), trọng số do cấu hình, không phải xác suất đã kiểm chứng."))
    return base
