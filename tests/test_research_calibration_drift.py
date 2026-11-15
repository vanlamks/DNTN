import numpy as np
from scripts.research_calibration_drift import reliability_bins,drift_metrics,score,platt_fit,calibrate,subgroup_report
import pandas as pd

def test_reliability_boundary_and_counts():
    y=np.array([0,1,0,1]);p=np.array([0.,.1,.9,1.])
    rows=reliability_bins(y,p,10)
    assert sum(v['n'] for v in rows)==4
    assert rows[0]['n']==1 and rows[1]['n']==1 and rows[9]['n']==2

def test_identical_distribution_has_zero_drift():
    arr=np.array([0.,1.,1.,2.,5.,6.])
    result=drift_metrics(arr,arr)
    assert abs(result['psi'])<1e-12
    assert abs(result['ks_statistic'])<1e-12
    assert abs(result['js_divergence'])<1e-12

def test_calibration_probability_range():
    y=np.array([0,0,0,0,1,1,1,1]);p=np.array([.05,.1,.2,.3,.65,.75,.85,.95])
    cal=platt_fit(p,y)
    predicted=calibrate('platt',cal,p)
    assert np.all((predicted>=0)&(predicted<=1))

def test_one_class_subgroup_does_not_invent_auc():
    y=np.array([0,0,1,1]);p=np.array([.1,.2,.7,.8]);raw=pd.DataFrame({'SEX':[1,1,2,2]})
    rows,_=subgroup_report(y,p,raw,columns=['SEX'],min_n=2)
    assert len(rows)==2
    assert all(r['roc_auc'] is None for r in rows)
    assert score(y,p)['roc_auc'] is not None
