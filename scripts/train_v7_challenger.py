"""Exploratory 5-seed challenger for XGBoost on historical UCI dataset.

Neither fee rules nor applicant context fields exist with labelled outcomes in UCI.
This script keeps them out of model training. No model is auto-activated.
Output is a research report, not a production approval.
"""
import argparse
import json
import time
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from xgboost import XGBClassifier
from src.data.load_data import load_raw_data
from src.features.feature_engineering import add_derived_features
from src.validation.calibration import expected_calibration_error
from scripts.train_v4 import COLS

SEEDS=[42,7,123,2024,99]
CANDIDATES={
 'baseline':dict(n_estimators=130,max_depth=4,learning_rate=.07,subsample=.85,colsample_bytree=.85,min_child_weight=1,reg_lambda=1),
 'regularized_challenger':dict(n_estimators=180,max_depth=3,learning_rate=.05,subsample=.9,colsample_bytree=.9,min_child_weight=8,reg_lambda=5),
}

def run(seeds):
    df=load_raw_data().dropna(subset=['DEFAULT']).copy()
    if set(COLS).intersection({'SEX','MARRIAGE','EDUCATION','AGE'}):
        raise AssertionError('Demographic features detected')
    y=df['DEFAULT'].astype(int).to_numpy(); raw=df.drop(columns=['DEFAULT'])
    out=[]
    for seed in seeds:
        train_idx,test_idx=train_test_split(np.arange(len(y)),test_size=.2,stratify=y,random_state=seed)
        fit_idx,cal_idx=train_test_split(train_idx,test_size=.2,stratify=y[train_idx],random_state=seed+11)
        xf,medians=add_derived_features(raw.iloc[fit_idx]);xc=add_derived_features(raw.iloc[cal_idx],medians);xt=add_derived_features(raw.iloc[test_idx],medians)
        sc=StandardScaler();xf=sc.fit_transform(xf[COLS]);xc=sc.transform(xc[COLS]);xt=sc.transform(xt[COLS])
        for name,params in CANDIDATES.items():
            start=time.monotonic()
            model=XGBClassifier(**params,random_state=seed,n_jobs=2,eval_metric='logloss',scale_pos_weight=1,tree_method='hist')
            model.fit(xf,y[fit_idx]);pr_cal=model.predict_proba(xc)[:,1]
            calibrator=IsotonicRegression(out_of_bounds='clip').fit(pr_cal,y[cal_idx])
            prob=np.clip(calibrator.predict(model.predict_proba(xt)[:,1]),0,1)
            obs=y[test_idx]
            record={'seed':seed,'candidate':name,'auc':float(roc_auc_score(obs,prob)),
                    'pr_auc':float(average_precision_score(obs,prob)),
                    'brier':float(brier_score_loss(obs,prob)),
                    'ece':float(expected_calibration_error(obs,prob)),
                    'mean_pd':float(prob.mean()),'default_rate':float(obs.mean()),
                    'n_test':len(obs),'fit_seconds':round(time.monotonic()-start,2)}
            print(record,flush=True);out.append(record)
    directory=ROOT/'outputs'/'v7';directory.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(out).to_csv(directory/'challenger_5seed_detail.csv',index=False)
    summary=pd.DataFrame(out).groupby('candidate')[['auc','pr_auc','brier','ece','mean_pd']].agg(['mean','std'])
    summary.to_csv(directory/'challenger_5seed_summary.csv')
    (directory/'challenger_protocol.json').write_text(json.dumps({'seeds':seeds,'features':COLS,'candidates':CANDIDATES,'dataset':'UCI Taiwan 2005','splits':'80/20 train/test, 20% train held out for isotonic calibration','selection_policy':'No automatic selection from test metrics; independent validation and fairness review required','note':'New context features absent from labelled data; fee rule not used as a target or feature.'},indent=2),encoding='utf-8')
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seeds',type=int,nargs='+',default=SEEDS)
    run(p.parse_args().seeds)
