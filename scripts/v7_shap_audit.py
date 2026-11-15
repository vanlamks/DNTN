"""SHAP descriptive audit on a held-out test sample (no enforced feature weights)."""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
import shap
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier
from src.data.load_data import load_raw_data
from src.features.feature_engineering import add_derived_features
from scripts.train_v4 import COLS

seed=42
raw=load_raw_data().dropna(subset=['DEFAULT']); y=raw.DEFAULT.to_numpy();X=raw.drop(columns=['DEFAULT'])
tr,te=train_test_split(np.arange(len(raw)),test_size=.20,stratify=y,random_state=seed)
fit,cal=train_test_split(tr,test_size=.20,stratify=y[tr],random_state=seed+11)
xf,med=add_derived_features(X.iloc[fit]);xt=add_derived_features(X.iloc[te],med)
sc=StandardScaler();xf=sc.fit_transform(xf[COLS]);xt=sc.transform(xt[COLS]);
m=XGBClassifier(n_estimators=130,max_depth=4,learning_rate=.07,subsample=.85,colsample_bytree=.85,n_jobs=2,random_state=seed,eval_metric='logloss',scale_pos_weight=1,tree_method='hist').fit(xf,y[fit]);
explainer=shap.TreeExplainer(m);values=explainer.shap_values(xt[:1000]);arr=np.asarray(values);importance=np.mean(abs(arr),axis=0);results=sorted(({'feature':c,'mean_abs_shap_log_odds':float(s)} for c,s in zip(COLS,importance)),key=lambda z:-z['mean_abs_shap_log_odds'])
out=ROOT/'outputs/v7';out.mkdir(parents=True,exist_ok=True)
(out/'shap_seed42_top_features.json').write_text(json.dumps({'sample_test_n':1000,'seed':seed,'shap_unit':'raw XGBoost log odds, NOT percentage contributions to probability','results':results},indent=2),encoding='utf-8')
print('Top SHAP:');print('\n'.join(f"{item['feature']}: {item['mean_abs_shap_log_odds']:.4f}" for item in results[:12]))
