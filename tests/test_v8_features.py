import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError
from backend.api.schemas.customer import ApplicantContext
from src.features.temporal_challenger import add_temporal_features, EXTRA_TEMPORAL_COLS
from scripts.train_v8_recency_ablation import EXPERIMENTAL_FEATURES

def test_income_history_six_months_valid():
    p=ApplicantContext(income_history_6m=[20_000_000,19_000_000,21_000_000,20_000_000,None,23_000_000])
    assert len(p.income_history_6m)==6

def test_income_history_rejects_invalid():
    for history in ([100,200],[100]*5+[-1],[100]*5+[float('nan')]):
        with pytest.raises(ValidationError): ApplicantContext(income_history_6m=history)

def test_recent_pay_not_reversed():
    data={f'PAY_{i}':[i] for i in range(1,7)}
    data.update({f'UTIL_RATIO_{i}':[i/10] for i in range(1,7)})
    data.update({f'PAY_AMT{i}':[i*100] for i in range(1,7)})
    out=add_temporal_features(pd.DataFrame(data))
    assert out.loc[0,'PAY_RECENT_3_AVG']==2
    assert out.loc[0,'PAY_OLD_3_AVG']==5
    assert out.loc[0,'PAY_RECENCY_GAP']==-3
    assert out.loc[0,'RECENT_PAYMENT_TOTAL']==600
    assert out.loc[0,'RECENT_DELAY_COUNT']==3

def test_identity_excluded_from_challenger():
    assert not set(EXPERIMENTAL_FEATURES) & {'SEX','AGE','EDUCATION','MARRIAGE','full_name','phone','email','hometown','birth_year'}
    assert len(EXTRA_TEMPORAL_COLS)==6
