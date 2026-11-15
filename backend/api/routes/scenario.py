"""Kịch bản dự báo: đổi đầu vào của một khách hàng và xem PD thay đổi thế nào.

Công khai như /predict (không cần đăng nhập), có giới hạn tần suất. KHÔNG ghi gì vào cơ sở dữ liệu,
KHÔNG trả phân khúc. Mỗi điểm đều chạy lại đúng pipeline dự báo đang phục vụ.
"""
from fastapi import APIRouter, Depends, HTTPException

from backend.api.schemas.scenario import ScenarioRequest
from backend.core.rate_limit import rate_limit
from backend.services.inference_service import predict_customer
from backend.api.schemas.customer import CustomerInput
from src.scenario.scenarios import run_scenarios

router = APIRouter(prefix="/api/v1/scenario", tags=["Scenario"])


def _make_predict(ctx):
    """Hàm dự báo cho kịch bản: CÙNG đường tính với /predict (mô hình 1 → hợp nhất mô hình 2 nếu có thông tin bổ sung)."""
    def _predict(d: dict) -> dict:
        r = predict_customer(CustomerInput(**d))
        pd_v, score, lv = r.probability_default, r.credit_score, r.risk_level.model_dump()
        if ctx is not None:
            from backend.services.affordability import assess_affordability
            from backend.services.model2_service import combine_pd
            from src.scoring.credit_score import pd_to_risk_level, pd_to_score
            ens = combine_pd(r.probability_default, assess_affordability(ctx), ctx)
            if ens["used"]:
                pd_v = ens["pd_final"]; score = round(pd_to_score(pd_v), 1); lv = pd_to_risk_level(pd_v)
        return {"pd": pd_v, "score": score, "level": lv["level"], "label": lv["label"]}
    return _predict


@router.post("", dependencies=[Depends(rate_limit("scenario", 30, 60))])
def scenario(req: ScenarioRequest):
    try:
        return run_scenarios(req.base.model_dump(), [s.model_dump() for s in req.scenarios], _make_predict(req.applicant_context),
                             req.sweep.model_dump() if req.sweep else None)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
