"""V10 research extension. Does not change active production models.
Run: python -m scripts.research_v11 --seeds 42 7 123 2024 99
"""
import argparse, hashlib, json, time, platform
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import train_test_split, StratifiedKFold, RandomizedSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.feature_selection import SelectKBest, f_classif, mutual_info_classif
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, f1_score, recall_score
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from scipy.stats import spearmanr
from scripts.train_v4 import COLS, model_for
from src.data.load_data import load_raw_data
from src.features.feature_engineering import add_derived_features
from src.validation.calibration import expected_calibration_error
ROOT=Path(__file__).resolve().parents[1]

def configs():
    return {'A_no_pca':('passthrough','passthrough'), 'B_pca':('passthrough',PCA(n_components=.95,svd_solver='full')),
            'C_select_pca':(SelectKBest(f_classif,k=min(20,len(COLS))),PCA(n_components=.95,svd_solver='full')),
            'D_select_only':(SelectKBest(f_classif,k=min(20,len(COLS))),'passthrough'),
            'E_mutual_info':(SelectKBest(mutual_info_classif,k=min(20,len(COLS))),'passthrough')}

def models(seed, imbalance):
    result={}
    for name in ('logistic_regression','random_forest','xgboost','lightgbm'):
        try: m=model_for(name,seed)
        except ImportError: continue
        if imbalance=='weight':
            if name in ('logistic_regression','random_forest'):m.set_params(class_weight='balanced')
            elif name=='lightgbm':m.set_params(class_weight='balanced')
            else:m.set_params(scale_pos_weight=3.5) # approximate; replaced by training-fold ratio below
        result[name]=m
    return result

def features_for_split(raw,train,other):
    fit,med=add_derived_features(raw.iloc[train]); target=add_derived_features(raw.iloc[other],med)
    return fit[COLS].replace([np.inf,-np.inf],np.nan).fillna(0),target[COLS].replace([np.inf,-np.inf],np.nan).fillna(0)

def pipeline(model,selector,pca,imbalance,seed):
    steps=[('scaler',StandardScaler()),('selection',clone(selector) if selector!='passthrough' else 'passthrough'),('pca',clone(pca) if pca!='passthrough' else 'passthrough')]
    if imbalance=='smote':
        from imblearn.pipeline import Pipeline as ImbPipeline
        from imblearn.over_sampling import SMOTE
        return ImbPipeline(steps+[('sampler',SMOTE(random_state=seed)),('model',clone(model))])
    return Pipeline(steps+[('model',clone(model))])

def explain(pipe, X, names, seed, out, tag):
    """Permutation-independent SHAP for native feature space only; PCA components not relabeled as original features."""
    try:
        import shap
        transformed=pipe[:-1].transform(X)
        m=pipe.named_steps['model']
        if isinstance(m,LogisticRegression):
            exp=shap.LinearExplainer(m,transformed[:min(100,len(transformed))])(transformed)
        else:
            exp=shap.TreeExplainer(m)(transformed)
        values=np.asarray(exp.values)
        if values.ndim==3:values=values[:,:,1]
        cols=[f'PC{i+1}' for i in range(values.shape[1])] if pipe.named_steps['pca']!='passthrough' else (list(np.asarray(names)[pipe.named_steps['selection'].get_support()]) if pipe.named_steps['selection']!='passthrough' else list(names))
        if len(cols)!=values.shape[1]:return
        df=pd.DataFrame({'feature':cols,'mean_abs_shap':np.abs(values).mean(axis=0),'mean_signed_shap':values.mean(axis=0),'seed':seed,'experiment':tag})
        df.to_csv(out/f'shap_{tag}_seed{seed}.csv',index=False)
        return df
    except Exception as exc:
        (out/f'shap_{tag}_seed{seed}.error.txt').write_text(str(exc),encoding='utf-8')

def run(args):
    out=ROOT/'outputs'/'research_v11';out.mkdir(parents=True,exist_ok=True)
    data=load_raw_data().dropna(subset=['DEFAULT']); y=data.DEFAULT.astype(int).to_numpy();raw=data.drop(columns='DEFAULT')
    # Fixed, untouched final holdout across seeds; selection/tuning never access it.
    dev,test=train_test_split(np.arange(len(y)),test_size=.2,random_state=20261109,stratify=y)
    fit,cal=train_test_split(dev,test_size=.2,random_state=20261110,stratify=y[dev])
    Xfit,Xcal=features_for_split(raw,fit,cal);_,Xtest=features_for_split(raw,fit,test)
    rows=[];shap_rows=[]
    for seed in args.seeds:
        for algo,model in models(seed,args.imbalance).items():
            if algo=='xgboost' and args.imbalance=='weight':model.set_params(scale_pos_weight=float((y[fit]==0).sum()/max(1,(y[fit]==1).sum())))
            for tag,(selector,pca) in configs().items():
                if args.experiments and tag not in args.experiments:continue
                pipe=pipeline(model,selector,pca,args.imbalance,seed)
                if args.tune:
                    grid={'model__n_estimators':[80,130,200],'model__max_depth':[3,5,8]} if algo!='logistic_regression' else {'model__C':[.1,1,10]}
                    pipe=RandomizedSearchCV(pipe,grid,n_iter=min(4,np.prod([len(v) for v in grid.values()])),scoring='average_precision',cv=StratifiedKFold(3,shuffle=True,random_state=seed),random_state=seed,n_jobs=1,refit=True)
                start=time.perf_counter();pipe.fit(Xfit,y[fit]);train_seconds=time.perf_counter()-start
                fitted=pipe.best_estimator_ if args.tune else pipe
                cal_prob=fitted.predict_proba(Xcal)[:,1]
                # Calibration data is disjoint from training and test.
                calibrator=IsotonicRegression(out_of_bounds='clip').fit(cal_prob,y[cal])
                start=time.perf_counter();p=calibrator.predict(fitted.predict_proba(Xtest)[:,1]);predict_seconds=time.perf_counter()-start
                pred=p>=.5
                n_features=fitted[:-1].transform(Xfit.iloc[:1]).shape[1]
                row=dict(seed=seed,algorithm=algo,experiment=tag,imbalance=args.imbalance,tuned=args.tune,roc_auc=roc_auc_score(y[test],p),pr_auc=average_precision_score(y[test],p),brier=brier_score_loss(y[test],p),ece=expected_calibration_error(y[test],p),f1=f1_score(y[test],pred,zero_division=0),recall=recall_score(y[test],pred,zero_division=0),n_features=n_features,train_seconds=train_seconds,predict_seconds=predict_seconds,n_test=len(test))
                rows.append(row);print(seed,algo,tag,round(row['pr_auc'],4),flush=True)
                if args.shap and algo==args.shap_model:
                    frame=explain(fitted,Xtest.iloc[:min(args.shap_sample,len(Xtest))],COLS,seed,out,f'{algo}_{tag}')
                    if frame is not None:shap_rows.append(frame)
                pd.DataFrame(rows).to_csv(out/'detail.csv',index=False)
    df=pd.DataFrame(rows)
    metrics=['roc_auc','pr_auc','brier','ece','f1','recall','n_features','train_seconds','predict_seconds']
    df.groupby(['algorithm','experiment','imbalance','tuned'])[metrics].agg(['mean','std']).to_csv(out/'summary_mean_sd.csv')
    # Paired comparisons share exact test subjects; deltas per seed are not independent holdout evaluations.
    pivot=df.pivot_table(index=['seed','algorithm'],columns='experiment',values=metrics)
    if 'A_no_pca' in df.experiment.values:
        differences=[]
        for tag in ['B_pca','C_select_pca']:
            if tag not in df.experiment.values:continue
            for metric in metrics:
                d=(pivot[(metric,tag)]-pivot[(metric,'A_no_pca')]).dropna()
                for (seed,algo),value in d.items():differences.append(dict(seed=seed,algorithm=algo,comparison=f'{tag}-A_no_pca',metric=metric,delta=value))
        pd.DataFrame(differences).to_csv(out/'paired_deltas.csv',index=False)
    if shap_rows:
        sh=pd.concat(shap_rows,ignore_index=True);sh.to_csv(out/'shap_global_all_seeds.csv',index=False)
        comparisons=[]
        for exp,part in sh.groupby('experiment'):
            seeds=sorted(part.seed.unique())
            for i,a in enumerate(seeds):
                for b in seeds[i+1:]:
                    x=part[part.seed==a].set_index('feature').mean_abs_shap;y2=part[part.seed==b].set_index('feature').mean_abs_shap
                    common=x.index.intersection(y2.index);k=min(10,len(common))
                    topa=set(x.nlargest(k).index);topb=set(y2.nlargest(k).index)
                    comparisons.append(dict(experiment=exp,seed_a=a,seed_b=b,spearman=spearmanr(x.loc[common],y2.loc[common]).statistic,jaccard_top10=len(topa&topb)/len(topa|topb)))
        pd.DataFrame(comparisons).to_csv(out/'shap_stability.csv',index=False)
        sh.groupby(['experiment','feature']).mean_abs_shap.agg(['mean','std']).to_csv(out/'shap_feature_stability.csv')
    metadata={'seeds':args.seeds,'holdout_seed':20261109,'calibration_seed':20261110,'test_fraction':.2,'calibration_fraction_of_development':.2,'dataset':'Taiwan 2005','n_rows':len(y),'n_features_raw':len(COLS),'dataset_sha256':hashlib.sha256(pd.util.hash_pandas_object(data,index=True).values.tobytes()).hexdigest(),'python':platform.python_version(),'notes':['No model activation','Holdout is reused only for reporting; do not choose hyperparameters from holdout','PCA SHAP values refer to principal components, not original features','Feature engineering medians learned on fit only','F1 and recall threshold fixed at 0.5','SMOTE is inside training pipeline; tuning CV uses train-fold only']}
    (out/'protocol.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--seeds',nargs='+',type=int,default=[42,7,123,2024,99]);ap.add_argument('--imbalance',choices=['none','weight','smote'],default='none');ap.add_argument('--tune',action='store_true');ap.add_argument('--shap',action='store_true');ap.add_argument('--shap-model',default='xgboost');ap.add_argument('--shap-sample',type=int,default=300);ap.add_argument('--experiments',nargs='*');run(ap.parse_args())
