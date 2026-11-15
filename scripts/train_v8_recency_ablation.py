"""Paired 5-seed UCI ablation, no activation. Run: python -m scripts.train_v8_recency_ablation"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from xgboost import XGBClassifier
from scripts.train_v4 import COLS
from src.data.load_data import load_raw_data
from src.features.feature_engineering import add_derived_features
from src.features.temporal_challenger import add_temporal_features, EXTRA_TEMPORAL_COLS
from src.validation.calibration import expected_calibration_error

ROOT=Path(__file__).resolve().parents[1]
SEEDS=[42,7,123,2024,99]
BASE_FEATURES=list(COLS)
EXPERIMENTAL_FEATURES=BASE_FEATURES+EXTRA_TEMPORAL_COLS

def run():
    df=load_raw_data().dropna(subset=['DEFAULT'])
    y=df.DEFAULT.astype(int).to_numpy();raw=df.drop(columns='DEFAULT')
    assert not set(EXPERIMENTAL_FEATURES) & {'SEX','EDUCATION','MARRIAGE','AGE','ID','DEFAULT'}
    rows=[]
    for seed in SEEDS:
        train,test=train_test_split(np.arange(len(y)),stratify=y,test_size=.2,random_state=seed)
        fit,cal=train_test_split(train,stratify=y[train],test_size=.2,random_state=seed+11)
        xfit,med=add_derived_features(raw.iloc[fit]);xcal=add_derived_features(raw.iloc[cal],med);xtest=add_derived_features(raw.iloc[test],med)
        xfit=add_temporal_features(xfit);xcal=add_temporal_features(xcal);xtest=add_temporal_features(xtest)
        for label,features in [('baseline_35',BASE_FEATURES),('recency_41',EXPERIMENTAL_FEATURES)]:
            s=StandardScaler();a=s.fit_transform(xfit[features]);b=s.transform(xcal[features]);c=s.transform(xtest[features])
            m=XGBClassifier(n_estimators=130,max_depth=4,learning_rate=.07,subsample=.85,colsample_bytree=.85,min_child_weight=1,reg_lambda=1,random_state=seed,n_jobs=2,eval_metric='logloss',scale_pos_weight=1,tree_method='hist')
            m.fit(a,y[fit]);raw_cal=m.predict_proba(b)[:,1];raw_test=m.predict_proba(c)[:,1]
            iso=IsotonicRegression(out_of_bounds='clip').fit(raw_cal,y[cal]);p=np.clip(iso.predict(raw_test),0,1)
            row=dict(seed=seed,features=label,n_features=len(features),auc=roc_auc_score(y[test],p),pr_auc=average_precision_score(y[test],p),brier=brier_score_loss(y[test],p),ece=expected_calibration_error(y[test],p),mean_pd=float(p.mean()),actual_default_rate=float(y[test].mean()))
            rows.append(row)
            print(seed,label,round(row['auc'],5),round(row['pr_auc'],5),flush=True)
    out=ROOT/'outputs'/'v8';out.mkdir(exist_ok=True,parents=True)
    data=pd.DataFrame(rows)
    data.to_csv(out/'recency_ablation_5seed.csv',index=False)
    summary=data.groupby('features')[['auc','pr_auc','brier','ece']].agg(['mean','std'])
    summary.to_csv(out/'recency_ablation_summary.csv')
    pivot=data.pivot(index='seed',columns='features',values=['auc','pr_auc','brier','ece'])
    delta={metric:(pivot[(metric,'recency_41')]-pivot[(metric,'baseline_35')]).tolist() for metric in ['auc','pr_auc','brier','ece']}
    (out/'protocol.json').write_text(json.dumps({'seeds':SEEDS,'feature_base':BASE_FEATURES,'extra_features':EXTRA_TEMPORAL_COLS,'dataset':'Taiwan UCI default of credit card clients 2005','protocol':'Paired test split; fit/cal/test disjoint; isotonic fit only on calibration; same algorithm and hyperparameters; no test set used to tune','caution':'Unobserved income/employment/credit score not included; this is retrospective research, not validated deployment','paired_delta_recency_minus_baseline':delta},indent=2),encoding='utf-8')
    return summary
if __name__=='__main__':print(run())
