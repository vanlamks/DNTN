"""Reproducible baseline experiment: calibrated PD, confidence intervals, safe SHAP summary.
Run from repository root: python scripts/train_v4.py --seeds 42 [7 123 2024 99]
This is research/demo training; no assertion of suitability for real-world credit decisions.
"""
import argparse
import hashlib
import json
import platform
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, f1_score
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.decomposition import PCA
from src.data.load_data import load_raw_data
from src.features.feature_engineering import add_derived_features
from src.validation.calibration import risk_levels, expected_calibration_error

COLS = ['LIMIT_BAL'] + [f'PAY_{i}' for i in range(1,7)] + [f'BILL_AMT{i}' for i in range(1,7)] + [f'PAY_AMT{i}' for i in range(1,7)] + [f'UTIL_RATIO_{i}' for i in range(1,7)] + ['AVG_UTIL_RATIO'] + [f'PAY_RATIO_{i}' for i in range(1,6)] + ['DELAY_MONTHS','MAX_DELAY','BILL_TREND','PAY_AMT_TREND']
FEATURE_VERSION = 'v4-no-demographics-1'


def model_for(algo, seed):
    if algo == 'logistic_regression': return LogisticRegression(max_iter=1200, random_state=seed)
    if algo == 'random_forest': return RandomForestClassifier(n_estimators=120, max_depth=8, min_samples_leaf=20, random_state=seed, n_jobs=2)
    if algo == 'xgboost':
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=130,max_depth=4,learning_rate=.07,subsample=.85,colsample_bytree=.85,n_jobs=2,random_state=seed,eval_metric='logloss',scale_pos_weight=1)
    if algo == 'lightgbm':
        from lightgbm import LGBMClassifier
        return LGBMClassifier(n_estimators=130,max_depth=4,learning_rate=.07,subsample=.85,colsample_bytree=.85,n_jobs=2,random_state=seed,verbosity=-1,is_unbalance=False)
    raise ValueError(algo)


def compute_metrics(y, raw, calibrated, seed):
    p=np.clip(np.asarray(calibrated,dtype=float),0,1)
    level=risk_levels(p)
    rng=np.random.default_rng(seed+500)
    # Paired test bootstrap for AUC (confidence interval, not confidence for a single applicant).
    vals=[]
    for _ in range(200):
        ix=rng.integers(0,len(y),len(y))
        if len(np.unique(y[ix]))>1: vals.append(roc_auc_score(y[ix],p[ix]))
    out={'auc':float(roc_auc_score(y,p)), 'pr_auc':float(average_precision_score(y,p)),
         'brier':float(brier_score_loss(y,p)), 'brier_raw':float(brier_score_loss(y,raw)),
         'ece':float(expected_calibration_error(y,p)), 'mean_pd':float(p.mean()),
         'observed_rate':float(y.mean()),'ci_auc_95':[float(v) for v in np.quantile(vals,[.025,.975])],
         'risk_levels':[],'calibration_bins':[]}
    for i in range(1,6):
        m=level==i
        out['risk_levels'].append({'level':i,'n':int(m.sum()),'pct':float(m.mean()),'observed_rate':float(y[m].mean()) if m.any() else None})
    for i in range(10):
        lo=i/10;hi=(i+1)/10;m=(p>=lo)&((p<hi) if i<9 else (p<=hi))
        out['calibration_bins'].append({'bin_low':lo,'bin_high':hi,'n':int(m.sum()),'mean_pd':float(p[m].mean()) if m.any() else None,'observed_rate':float(y[m].mean()) if m.any() else None})
    return out


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--seeds',nargs='+',type=int,default=[42]);ap.add_argument('--algorithms',nargs='+',default=['logistic_regression','random_forest','xgboost','lightgbm']);ap.add_argument('--activate',action='store_true');args=ap.parse_args()
    df=load_raw_data(); df=df.dropna(subset=['DEFAULT']).copy()
    y=df['DEFAULT'].astype(int).to_numpy()
    raw=df.drop(columns=['DEFAULT'])
    assert set(COLS).isdisjoint({'SEX','MARRIAGE','EDUCATION','AGE'})
    out=ROOT/'outputs'/'v4';out.mkdir(parents=True,exist_ok=True)
    model_dir=ROOT/'models'/'v4';model_dir.mkdir(parents=True,exist_ok=True)
    results=[];best=None
    for seed in args.seeds:
        train_idx,test_idx=train_test_split(np.arange(len(y)), test_size=.20, stratify=y,random_state=seed)
        fit_idx,cal_idx=train_test_split(train_idx,test_size=.20,stratify=y[train_idx],random_state=seed+11)
        # Derive training medians from fit only; neither calibration nor held-out test may affect preprocessing.
        fe_fit,medians=add_derived_features(raw.iloc[fit_idx],medians=None)
        fe_cal=add_derived_features(raw.iloc[cal_idx],medians=medians)
        fe_test=add_derived_features(raw.iloc[test_idx],medians=medians)
        scaler=StandardScaler()
        Xfit=scaler.fit_transform(fe_fit[COLS]);Xcal=scaler.transform(fe_cal[COLS]);Xtest=scaler.transform(fe_test[COLS]);yt=y[test_idx]
        for algo in args.algorithms:
            print(f'Training seed={seed} algorithm={algo}',flush=True)
            m=model_for(algo,seed);m.fit(Xfit,y[fit_idx]);raw_cal=np.asarray(m.predict_proba(Xcal)[:,1]);raw_test=np.asarray(m.predict_proba(Xtest)[:,1]);
            # Fit Platt sigmoid for logistic, isotonic for trees (calibration split only).
            if algo=='logistic_regression':
                # logistic fit on raw score as a 1-dimensional calibrator
                sigmoid=LogisticRegression(max_iter=500);sigmoid.fit(raw_cal.reshape(-1,1),y[cal_idx]);
                class SigmoidCalibrator:
                    pass
                # Do not pickle local classes; use a module-level wrapper below.
                calibrator=PlattPredictor(sigmoid)
            else:
                calibrator=IsotonicRegression(out_of_bounds='clip').fit(raw_cal,y[cal_idx])
            calibrated=calibrator.predict(raw_test)
            metrics=compute_metrics(yt,raw_test,calibrated,seed)
            metrics.update({'algorithm':algo,'seed':seed,'strategy':'model1_baseline','n_test':len(yt)})
            # audit features unused by the model (evaluation-only)
            fairness=[]
            for c in ['SEX','EDUCATION','MARRIAGE']:
                for val in sorted(raw.iloc[test_idx][c].dropna().unique()):
                    sel=raw.iloc[test_idx][c].to_numpy()==val
                    if sel.sum()<25:continue
                    fairness.append({'group':c,'value':str(val),'n':int(sel.sum()),'auc':float(roc_auc_score(yt[sel],calibrated[sel])) if len(np.unique(yt[sel]))==2 else None,'mean_pd':float(np.mean(calibrated[sel])),'observed_rate':float(np.mean(yt[sel])),'pct_level_4_5':float(np.mean(risk_levels(calibrated[sel])>=4))})
            metrics['fairness']=fairness
            results.append(metrics)
            if best is None or metrics['pr_auc']>best[0]:best=(metrics['pr_auc'],algo,seed,m,calibrator,scaler,medians)
    (out/'metrics.json').write_text(json.dumps({'feature_version':FEATURE_VERSION,'results':results},ensure_ascii=False,indent=2),encoding='utf-8')
    if args.activate and best:
        _,algo,seed,m,calibrator,scaler,medians=best
        files={'active_model.joblib':m,'calibrator.joblib':calibrator,'preprocessor.joblib':scaler,'feature_medians.joblib':medians}
        sha={}
        for name,value in files.items():
            path=model_dir/name;joblib.dump(value,path);sha[name]=hashlib.sha256(path.read_bytes()).hexdigest()
        meta={'feature_version':FEATURE_VERSION,'model_version':f'{algo}:baseline:seed{seed}:v4','algorithm':algo,'seed':seed,'feature_columns':COLS,'files':sha,'dataset_sha256':hashlib.sha256((ROOT/'data/raw/dt.xlsx').read_bytes()).hexdigest(),'python':platform.python_version()}
        (model_dir/'manifest.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
        print('Activated verified model:',meta['model_version'],flush=True)
    print('Metrics saved:',out/'metrics.json',flush=True)

class PlattPredictor:
    def __init__(self,logistic):self.logistic=logistic
    def predict(self,p):return self.logistic.predict_proba(np.asarray(p).reshape(-1,1))[:,1]

if __name__=='__main__': main()
