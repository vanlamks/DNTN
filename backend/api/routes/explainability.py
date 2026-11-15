from fastapi import APIRouter, HTTPException, Depends
from backend.api.dependencies import require_permission

from backend.api.schemas.customer import CustomerInput
from backend.api.schemas.prediction import ShapExplanation
from backend.services.inference_service import explain_customer

router = APIRouter(prefix="/api/v1/explain", tags=["Explainability"])


@router.post("", response_model=ShapExplanation, dependencies=[Depends(require_permission("ANALYTICS_VIEW"))])
def explain(customer: CustomerInput):
    """Trả SHAP values cho 1 khách hàng — dùng để vẽ waterfall chart ở frontend."""
    try:
        return explain_customer(customer)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
