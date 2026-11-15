import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.api.schemas.customer import CustomerInput
from src.validation.calibration import risk_levels, expected_calibration_error

client = TestClient(app)

def test_routes_have_auth():
    assert client.get('/api/v1/results/predictions').status_code == 401
    assert client.get('/api/v1/customers/lookup',params={'field':'email','value':'x@y.com'}).status_code == 401
    assert client.get('/api/v1/my-predictions').status_code == 401
    assert client.post('/api/v1/explain',json={}).status_code == 401
    assert client.get('/api/v1/customers/me').status_code == 401
    assert client.put('/api/v1/customers/me',json={'phone':'0900000000'}).status_code == 401
    for path in ('/api/v1/segments','/api/v1/segments/analysis','/api/v1/segments/pca-prediction','/api/v1/dashboard/summary'):
        assert client.get(path).status_code == 401, path

def test_input_validation():
    good = {'LIMIT_BAL':120000,'SEX':2,'EDUCATION':2,'MARRIAGE':2,'AGE':26}
    good.update({f'PAY_{i}':0 for i in range(1,7)})
    good.update({f'BILL_AMT{i}':100 for i in range(1,7)})
    good.update({f'PAY_AMT{i}':100 for i in range(1,7)})
    assert CustomerInput.model_validate(good)
    for field,value in [('PAY_1',10),('PAY_3',-3),('PAY_AMT2',-100),('LIMIT_BAL',1100000)]:
        wrong=good.copy();wrong[field]=value
        with pytest.raises(Exception): CustomerInput.model_validate(wrong)
    with pytest.raises(Exception): CustomerInput.model_validate(good | {'is_admin':True})

def test_risk_bands_and_ece():
    assert risk_levels([0, .049, .05, .1, .2, .4, 1]).tolist() == [1,1,2,3,4,5,5]
    assert expected_calibration_error([0,1],[0,1]) == 0
    with pytest.raises(ValueError):risk_levels([1.1])

def test_no_public_customer_overwrite_by_source():
    # Structural guard: separate DB integration test is required for the actual race.
    import inspect
    from src.persistence.customers import find_or_create_customer_ex
    assert 'if existing and not overwrite' in inspect.getsource(find_or_create_customer_ex)
