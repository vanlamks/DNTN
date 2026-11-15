"""Render reproducible research figures from exported CSV; never refit models.
Usage: python -m scripts.plot_calibration_drift --algorithm logistic_regression
"""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]

def render(algorithm):
    folder=ROOT/'outputs'/'calibration_drift_v10'/algorithm
    cal=pd.read_csv(folder/'reliability_bins.csv')
    perf=pd.read_csv(folder/'simulated_stage_performance.csv')
    for method,grp in cal.groupby('method'):
        fig,ax=plt.subplots(figsize=(6,5))
        ax.plot([0,1],[0,1],'--',label='Perfect calibration')
        observed=grp[grp.n>0]
        ax.plot(observed.mean_pd,observed.observed_rate,'o-',label=f'{method}: observed')
        for r in observed.itertuples():
            ax.annotate(str(int(r.n)),(r.mean_pd,r.observed_rate),xytext=(3,3),textcoords='offset points',fontsize=7)
        ax.set(xlim=(0,1),ylim=(0,1),xlabel='Mean predicted default probability',ylabel='Observed default frequency',title=f'Reliability diagram - {method}')
        ax.legend();fig.tight_layout();fig.savefig(folder/f'reliability_{method}.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4))
    for method,grp in perf.groupby('method'):
        ax.plot(grp.stage,grp.brier,'o-',label=method)
    ax.set(xlabel='Simulated test cohort (not chronological)',ylabel='Brier score',title='Sensitivity to simulated dataset shift')
    ax.legend();fig.tight_layout();fig.savefig(folder/'simulated_shift_brier.png',dpi=160);plt.close(fig)
    print('Saved diagrams to',folder)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--algorithm',default='logistic_regression');render(p.parse_args().algorithm)
