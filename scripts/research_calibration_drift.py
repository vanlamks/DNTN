"""V10 research: out-of-sample calibration and *simulated* distribution shift.
Run from repository root: python -m scripts.research_calibration_drift --algorithm logistic_regression
Does not modify production artifacts, database, or deployed models.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import jensenshannon
from scipy.stats import ks_2samp
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from scripts.train_v4 import COLS, model_for
from src.data.load_data import load_raw_data
from src.features.feature_engineering import add_derived_features
from src.validation.calibration import expected_calibration_error

ROOT = Path(__file__).resolve().parents[1]
EPS = 1e-8


def platt_fit(raw_prob, labels):
    """Sigmoid of logit scores; fit solely on independent calibration data."""
    logits = np.log(np.clip(raw_prob, EPS, 1-EPS) / (1-np.clip(raw_prob, EPS, 1-EPS)))
    return LogisticRegression(C=1e6, max_iter=1000).fit(logits.reshape(-1, 1), labels)


def calibrate(method, calibrator, raw_prob):
    p = np.asarray(raw_prob, dtype=float)
    if method == 'raw':
        return p
    if method == 'platt':
        z = np.log(np.clip(p, EPS, 1-EPS) / (1-np.clip(p, EPS, 1-EPS)))
        return calibrator.predict_proba(z.reshape(-1,1))[:,1]
    return calibrator.predict(p)


def score(y, p):
    y = np.asarray(y, dtype=int)
    p = np.asarray(p, dtype=float)
    if len(y) == 0:
        return {'n':0, 'event_rate':None,'mean_pd':None,'roc_auc':None,'pr_auc':None,'brier':None,'ece':None}
    return {'n':len(y), 'event_rate':float(y.mean()), 'mean_pd':float(p.mean()),
            'roc_auc':float(roc_auc_score(y,p)) if np.unique(y).size==2 else None,
            'pr_auc':float(average_precision_score(y,p)) if np.unique(y).size==2 else None,
            'brier':float(brier_score_loss(y,p)), 'ece':float(expected_calibration_error(y,p))}


def reliability_bins(y, p, n_bins=10):
    """Fixed-width, left-closed bins; output empty bins with n=0 for exact reproducibility."""
    y=np.asarray(y);p=np.asarray(p)
    edges=np.linspace(0.,1.,n_bins+1)
    ids=np.minimum(np.searchsorted(edges,p,side='right')-1,n_bins-1)
    result=[]
    for i in range(n_bins):
        mask=ids==i
        n=int(mask.sum())
        result.append({'bin':i+1,'low':float(edges[i]),'high':float(edges[i+1]),'n':n,
                       'mean_pd':float(p[mask].mean()) if n else None,
                       'observed_rate':float(y[mask].mean()) if n else None,
                       'abs_calibration_gap':float(abs(p[mask].mean()-y[mask].mean())) if n else None})
    return result


def subgroup_report(y,p,raw,columns=('SEX','EDUCATION','MARRIAGE'),min_n=100,n_bins=10):
    rows=[];bins=[]
    for column in columns:
        if column not in raw.columns: continue
        values=raw[column].to_numpy()
        for value in pd.unique(values):
            if pd.isna(value): continue
            mask=values==value
            if int(mask.sum())<min_n: continue
            base={'subgroup_feature':column,'subgroup_value':str(value)}
            rows.append({**base,**score(y[mask],p[mask])})
            bins.extend({**base,**r} for r in reliability_bins(y[mask],p[mask],n_bins))
    return rows,bins


def probability_bins(reference,current,bins=10):
    """Use reference-derived edges for all drift comparisons."""
    ref=np.asarray(reference,dtype=float);cur=np.asarray(current,dtype=float)
    if len(ref)==0 or len(cur)==0: raise ValueError('Drift inputs must not be empty')
    edges=np.unique(np.quantile(ref,np.linspace(0,1,bins+1)))
    if edges.size<2:
        center=ref[0]; edges=np.array([center-.5,center+.5])
    edges[0]=-np.inf; edges[-1]=np.inf
    a=np.histogram(ref,bins=edges)[0].astype(float)
    b=np.histogram(cur,bins=edges)[0].astype(float)
    return a/a.sum(),b/b.sum(),int(len(edges)-1)


def drift_metrics(reference,current,bins=10):
    a,b,actual_bins=probability_bins(reference,current,bins)
    # Use an epsilon in both populations, renormalized; avoid PSI infinite for empty cells.
    a=(a+EPS)/(1+len(a)*EPS);b=(b+EPS)/(1+len(b)*EPS)
    psi=float(np.sum((b-a)*np.log(b/a)))
    return {'psi':psi,'ks_statistic':float(ks_2samp(reference,current).statistic),
            'js_divergence':float(jensenshannon(a,b,base=2)**2),'effective_bins':actual_bins}


def simulated_indices(X, y, seed, n, kind):
    """Simulation is a resampled *test cohort*, not a temporal/real drift observation."""
    rng=np.random.default_rng(seed)
    if kind=='baseline': return rng.choice(len(y),size=n,replace=False)
    if kind=='covariate_shift':
        # LIMIT_BAL is available in dataset; income is NOT. Prefer high-limit cases.
        z=X['LIMIT_BAL'].to_numpy(dtype=float)
        threshold=float(np.quantile(z,.7))
        weights=np.where(z>=threshold,3.,1.)
    elif kind=='prevalence_shift':
        # Artificial label prior shift through oversampling defaults; not concept drift.
        weights=np.where(y==1,3.,1.)
    else: raise ValueError(kind)
    weights=weights/weights.sum()
    return rng.choice(len(y),size=n,replace=True,p=weights)


def run(args):
    if args.n_bins<2 or args.min_group<1 or args.sim_n<50:raise ValueError('Invalid experiment settings')
    out=ROOT/'outputs'/'calibration_drift_v10'/args.algorithm
    out.mkdir(parents=True,exist_ok=True)
    df=load_raw_data().dropna(subset=['DEFAULT']).copy()
    y=df.DEFAULT.astype(int).to_numpy(); raw=df.drop(columns=['DEFAULT'])
    all_idx=np.arange(len(y))
    dev,test=train_test_split(all_idx,test_size=.2,random_state=20261109,stratify=y)
    fit,cal=train_test_split(dev,test_size=.2,random_state=20261110,stratify=y[dev])
    fit_f,medians=add_derived_features(raw.iloc[fit]);cal_f=add_derived_features(raw.iloc[cal],medians)
    test_f=add_derived_features(raw.iloc[test],medians)
    # Fit transforms solely on fit; no test or calibration leakage.
    Xfit=fit_f[COLS].replace([np.inf,-np.inf],np.nan).fillna(0)
    Xcal=cal_f[COLS].replace([np.inf,-np.inf],np.nan).fillna(0)
    Xtest=test_f[COLS].replace([np.inf,-np.inf],np.nan).fillna(0)
    model=Pipeline([('scaler',StandardScaler()),('model',model_for(args.algorithm,args.seed))])
    model.fit(Xfit,y[fit]);cal_raw=model.predict_proba(Xcal)[:,1]
    test_raw=model.predict_proba(Xtest)[:,1]
    calibrators={'raw':None,'platt':platt_fit(cal_raw,y[cal]),
                 'isotonic':IsotonicRegression(out_of_bounds='clip').fit(cal_raw,y[cal])}
    scores=[];reliability=[];subgroups=[];sub_bins=[];drift=[];stage_scores=[]
    # All comparisons on same untouched holdout; no method selection performed here.
    for method,calibrator in calibrators.items():
        p=calibrate(method,calibrator,test_raw)
        scores.append({'method':method,**score(y[test],p)})
        reliability.extend({'method':method,**row} for row in reliability_bins(y[test],p,args.n_bins))
        sr,sb=subgroup_report(y[test],p,raw.iloc[test],min_n=args.min_group,n_bins=args.n_bins)
        subgroups.extend({'method':method,**r} for r in sr)
        sub_bins.extend({'method':method,**r} for r in sb)
        # Three artificial evaluation cohorts from the SAME holdout pool.
        stage_ix={name:simulated_indices(Xtest,y[test],args.seed+17,args.sim_n,name) for name in
                  ('baseline','covariate_shift','prevalence_shift')}
        reference=stage_ix['baseline']
        for stage,idx in stage_ix.items():
            stage_scores.append({'method':method,'stage':stage,'simulation':True,**score(y[test][idx],p[idx])})
            for col in args.drift_features:
                if col not in Xtest.columns:continue
                dm=drift_metrics(Xtest[col].to_numpy()[reference],Xtest[col].to_numpy()[idx],args.n_bins)
                drift.append({'method':method,'stage':stage,'feature':col,'simulation':True,**dm})
            # PD distribution shift is useful but is NOT itself evidence of concept drift.
            drift.append({'method':method,'stage':stage,'feature':'predicted_PD','simulation':True,
                          **drift_metrics(p[reference],p[idx],args.n_bins)})
    pd.DataFrame(scores).to_csv(out/'calibration_comparison.csv',index=False)
    pd.DataFrame(reliability).to_csv(out/'reliability_bins.csv',index=False)
    pd.DataFrame(subgroups).to_csv(out/'calibration_subgroups.csv',index=False)
    pd.DataFrame(sub_bins).to_csv(out/'reliability_subgroup_bins.csv',index=False)
    pd.DataFrame(drift).to_csv(out/'simulated_drift_features.csv',index=False)
    pd.DataFrame(stage_scores).to_csv(out/'simulated_stage_performance.csv',index=False)
    metadata={'algorithm':args.algorithm,'seed':args.seed,'split_seeds':[20261109,20261110],
              'n_fit':len(fit),'n_cal':len(cal),'n_holdout':len(test),'sim_n':args.sim_n,
              'n_bins':args.n_bins,'min_group':args.min_group,'drift_features':args.drift_features,
              'python':platform.python_version(),
              'data_sha256':hashlib.sha256(pd.util.hash_pandas_object(df,index=True).values.tobytes()).hexdigest(),
              'status':'simulation_only_not_observed_temporal_drift',
              'caveats':['Fixed holdout: cannot assert external or temporal generalization',
                         'Do not choose a calibration method on the final holdout; use nested validation for selection',
                         'All resampling is from static test data, and synthetic stages are not independent',
                         'Stage C is simulated label-prior/case-mix shift, NOT concept drift',
                         'No actual income field is present in the V10 trained predictors',
                         'No ground-truth outcomes over time, hence no real concept/performance drift detection',
                         'Subgroup bins with few events can be unreliable; inspect counts',
                         'PSI has no universal threshold and all divergence metrics are descriptive']}
    (out/'protocol.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Saved research outputs to',out)
    print(pd.DataFrame(scores).to_string(index=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--algorithm',choices=['logistic_regression','random_forest','xgboost','lightgbm'],default='logistic_regression')
    parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--n-bins',type=int,default=10)
    parser.add_argument('--min-group',type=int,default=100)
    parser.add_argument('--sim-n',type=int,default=3000)
    parser.add_argument('--drift-features',nargs='+',default=['LIMIT_BAL','AVG_UTIL_RATIO','MAX_DELAY'])
    run(parser.parse_args())
