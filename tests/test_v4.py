import json
import math
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from backend.api.schemas.customer import CustomerInput, PredictRequest
from backend.main import app
from src.validation.calibration import risk_levels, expected_calibration_error

ROOT=Path(__file__).resolve().parents[1]
VALID={'LIMIT_BAL':120000,'SEX':2,'EDUCATION':2,'MARRIAGE':2,'AGE':26,
       **{f'PAY_{i}':0 for i in range(1,7)},
       **{f'BILL_AMT{i}':12000 for i in range(1,7)},
       **{f'PAY_AMT{i}':1200 for i in range(1,7)}}

@pytest.mark.parametrize('key,value',[('PAY_1',10),('PAY_2',-3),('PAY_AMT4',-1),
                                      ('BILL_AMT2',float('inf')),('LIMIT_BAL',1000001)])
def test_invalid_financial_inputs(key,value):
    with pytest.raises(ValidationError):CustomerInput.model_validate({**VALID,key:value})

def test_reject_national_id_in_demo():
    with pytest.raises(ValidationError):PredictRequest.model_validate({'financial':VALID,'identity':{'national_id':'123456789012'}})

def test_risk_edges():
    assert risk_levels([0,.05,.10,.20,.40,1]).tolist()==[1,2,3,4,5,5]

def test_ece_sanity():
    assert math.isclose(expected_calibration_error([0,1],[0,1]),0.0)

def test_admin_model_api_rejects_anonymous():
    client=TestClient(app)
    assert client.get('/api/v1/admin/models/compare').status_code==401
    assert client.get('/api/v1/admin/models/lightgbm/fairness').status_code==401

def test_model_manifest_integrity():
    p=ROOT/'models/v4/manifest.json'
    if not p.exists():pytest.skip('No trained artifact')
    import hashlib
    manifest=json.loads(p.read_text())
    assert manifest['feature_version']=='v4-no-demographics-1'
    for name,digest in manifest['files'].items():
        assert hashlib.sha256((p.parent/name).read_bytes()).hexdigest()==digest

def test_one_seed_offline_report():
    p=ROOT/'outputs/v4/metrics.json'
    if not p.exists():pytest.skip('No experiment metrics')
    data=json.loads(p.read_text())
    assert len(data['results'])>=4
    assert all(0<=x['auc']<=1 and 0<=x['ece']<=1 for x in data['results'])
