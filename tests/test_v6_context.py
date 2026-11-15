"""Targeted V6 schema and access-route smoke tests (no DB required)."""
import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from backend.main import app
from backend.api.schemas.customer import ApplicantContext, PredictRequest
from backend.api.schemas.prediction import PredictionResult, RiskLevel


def test_optional_context_validation():
    v = ApplicantContext(monthly_income=30_000_000, employment_status="Lương cố định", income_currency="VND")
    assert v.monthly_income == 30_000_000
    with pytest.raises(ValidationError):
        ApplicantContext(monthly_income=-1)
    with pytest.raises(ValidationError):
        ApplicantContext(income_currency="RUB")
    with pytest.raises(ValidationError):
        ApplicantContext(occupation="x"*101)


def test_claim_token_response_field():
    result = PredictionResult(probability_default=0.2, credit_score=530, segment=-1,
                              risk_level=RiskLevel(level=3,label="Trung bình"),
                              algorithm="xgboost",model_strategy="baseline")
    result.claim_token="opaque-test-value"
    assert result.claim_token == "opaque-test-value"


def test_ops_permissions_without_token():
    client = TestClient(app)
    assert client.get('/api/v1/operations/portfolio').status_code == 401
    assert client.get('/api/v1/operations/audit').status_code == 401
