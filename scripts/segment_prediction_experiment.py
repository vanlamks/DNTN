"""
THÍ NGHIỆM "DỰ BÁO THEO PHÂN KHÚC" — trả lời trực tiếp câu hỏi cốt lõi của đề tài:
phân khúc khách hàng bằng PCA + phân cụm có giúp đánh giá và dự báo rủi ro tốt hơn một mô hình chung hay không?

Giao thức (giống scripts/train_v4.py, để số liệu so sánh được và KHÔNG dùng nhân khẩu học nên triển khai được):
  - 35 đặc trưng v4; chia 80/20 theo lớp; trong 80% train chia tiếp fit 80% / hiệu chỉnh 20%.
  - Chuẩn hoá, PCA (giữ >= 90% phương sai) và K-Means (k = N_CLUSTERS) CHỈ fit trên phần fit. Khách ở tập hiệu chỉnh/kiểm tra
    được xếp vào phân khúc bằng chính các bộ biến đổi đó (đúng như khi triển khai cho khách mới).
  - 5 hạt giống. Thuật toán: HistGradientBoosting (cùng họ cây tăng cường với XGBoost); tự dùng XGBoost nếu đã cài và --xgboost.

Các chiến lược (S = phân khúc):
  G    Mô hình chung + hiệu chỉnh isotonic chung                      (baseline, giống mô hình đang phục vụ)
  S    MỖI phân khúc một mô hình riêng + hiệu chỉnh riêng             ("dự báo theo phân khúc" đúng nghĩa)
  F    Mô hình chung có thêm nhãn phân khúc (one-hot) làm đặc trưng
  C    Mô hình chung, nhưng hiệu chỉnh isotonic RIÊNG từng phân khúc  (PD khớp tần suất của từng nhóm)
  R    Chỉ dùng tỷ lệ vỡ nợ lịch sử của phân khúc làm PD              (phân khúc "thuần tuý", không mô hình)
Mỗi chiến lược chạy với phân khúc từ PCA và từ dữ liệu gốc chuẩn hoá (đối chứng).

Chạy:  python scripts/segment_prediction_experiment.py [--seeds 42 7 123 2024 99]
Kết quả: outputs/segment_prediction/results.json, summary.csv. Không có kết luận định sẵn.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.isotonic import IsotonicRegression  # noqa: E402
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, silhouette_score  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from src.config import N_CLUSTERS, OUTPUTS_DIR, PCA_VARIANCE_THRESHOLD  # noqa: E402
from src.data.load_data import load_raw_data  # noqa: E402
from src.features.feature_engineering import add_derived_features  # noqa: E402
from src.validation.calibration import expected_calibration_error  # noqa: E402

COLS = (['LIMIT_BAL'] + [f'PAY_{i}' for i in range(1, 7)] + [f'BILL_AMT{i}' for i in range(1, 7)]
        + [f'PAY_AMT{i}' for i in range(1, 7)] + [f'UTIL_RATIO_{i}' for i in range(1, 7)] + ['AVG_UTIL_RATIO']
        + [f'PAY_RATIO_{i}' for i in range(1, 6)] + ['DELAY_MONTHS', 'MAX_DELAY', 'BILL_TREND', 'PAY_AMT_TREND'])
OUT = OUTPUTS_DIR / "segment_prediction"
MIN_SEG_CAL = 60   # phân khúc có ít hơn số mẫu hiệu chỉnh này thì dùng hiệu chỉnh chung


def make_model(seed: int, use_xgb: bool):
    if use_xgb:
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=130, max_depth=4, learning_rate=.07, subsample=.85, colsample_bytree=.85,
                             n_jobs=2, random_state=seed, eval_metric='logloss')
    return HistGradientBoostingClassifier(max_depth=4, learning_rate=0.07, max_iter=130, random_state=seed)


def iso(raw, y):
    return IsotonicRegression(out_of_bounds='clip', y_min=1e-4, y_max=1 - 1e-4).fit(raw, y)


def metrics(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return {'auc': float(roc_auc_score(y, p)), 'pr_auc': float(average_precision_score(y, p)),
            'brier': float(brier_score_loss(y, p)), 'ece': float(expected_calibration_error(y, p))}


def per_segment(y, p, seg, k):
    rows = []
    for s in range(k):
        m = seg == s
        ok = m.sum() >= 30 and len(np.unique(y[m])) == 2
        rows.append({'segment': s, 'n': int(m.sum()), 'observed': float(y[m].mean()) if m.any() else None,
                     'mean_pd': float(p[m].mean()) if m.any() else None,
                     'auc': float(roc_auc_score(y[m], p[m])) if ok else None})
    return rows


def boot_diff(y, pa, pb, seed, n=300):
    rng = np.random.default_rng(seed)
    d = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if len(np.unique(y[i])) > 1:
            d.append(roc_auc_score(y[i], pa[i]) - roc_auc_score(y[i], pb[i]))
    return [float(np.quantile(d, .025)), float(np.quantile(d, .975))]


def run_seed(seed: int, use_xgb: bool) -> dict:
    df = load_raw_data().dropna(subset=['DEFAULT']).copy()
    y = df['DEFAULT'].astype(int).to_numpy()
    raw = df.drop(columns=['DEFAULT'])
    tr, te = train_test_split(np.arange(len(y)), test_size=.2, stratify=y, random_state=seed)
    fit, cal = train_test_split(tr, test_size=.2, stratify=y[tr], random_state=seed + 11)
    fe_fit, med = add_derived_features(raw.iloc[fit], medians=None)
    fe_cal = add_derived_features(raw.iloc[cal], medians=med)
    fe_te = add_derived_features(raw.iloc[te], medians=med)
    fe_cal = fe_cal[0] if isinstance(fe_cal, tuple) else fe_cal
    fe_te = fe_te[0] if isinstance(fe_te, tuple) else fe_te
    sc = StandardScaler().fit(fe_fit[COLS])
    Xf, Xc, Xt = (sc.transform(d[COLS]) for d in (fe_fit, fe_cal, fe_te))
    yf, yc, yt = y[fit], y[cal], y[te]

    # ---- mô hình chung (G)
    g = make_model(seed, use_xgb).fit(Xf, yf)
    gc, gt = g.predict_proba(Xc)[:, 1], g.predict_proba(Xt)[:, 1]
    G = iso(gc, yc).predict(gt)
    res = {'seed': seed, 'n_test': int(len(yt)), 'observed_rate': float(yt.mean()), 'global': metrics(yt, G), 'spaces': {}}

    pca = PCA(n_components=PCA_VARIANCE_THRESHOLD, random_state=seed).fit(Xf)
    for space in ('pca', 'raw'):
        Zf, Zc, Zt = ((pca.transform(a) for a in (Xf, Xc, Xt)) if space == 'pca' else (Xf, Xc, Xt))
        Zf, Zc, Zt = np.asarray(Zf), np.asarray(Zc), np.asarray(Zt)
        km = KMeans(N_CLUSTERS, n_init=10, random_state=seed).fit(Zf)
        sf, sc_, st = km.labels_, km.predict(Zc), km.predict(Zt)
        k = N_CLUSTERS
        sil = float(silhouette_score(Zf, sf, sample_size=8000, random_state=seed))
        out = {'dims': int(Zf.shape[1]), 'silhouette': sil,
               'segments': [{'segment': s, 'n_fit': int((sf == s).sum()), 'default_rate_fit': float(yf[sf == s].mean()),
                             'share_test': float((st == s).mean()), 'observed_test': float(yt[st == s].mean())} for s in range(k)]}
        # R: tỷ lệ vỡ nợ của phân khúc (ước từ fit+cal) làm PD
        rate = {s: float(np.concatenate([yf[sf == s], yc[sc_ == s]]).mean()) for s in range(k)}
        R = np.array([rate[s] for s in st])
        # C: mô hình chung, hiệu chỉnh riêng từng phân khúc
        C = np.empty(len(yt))
        glob_iso = iso(gc, yc)
        for s in range(k):
            m_c, m_t = sc_ == s, st == s
            if m_c.sum() >= MIN_SEG_CAL and len(np.unique(yc[m_c])) == 2:
                C[m_t] = iso(gc[m_c], yc[m_c]).predict(gt[m_t])
            else:
                C[m_t] = glob_iso.predict(gt[m_t])
        # S: mô hình riêng + hiệu chỉnh riêng
        S = np.empty(len(yt))
        for s in range(k):
            m_f, m_c, m_t = sf == s, sc_ == s, st == s
            if m_t.sum() == 0:
                continue
            if m_f.sum() >= 200 and len(np.unique(yf[m_f])) == 2 and m_c.sum() >= MIN_SEG_CAL and len(np.unique(yc[m_c])) == 2:
                ms = make_model(seed, use_xgb).fit(Xf[m_f], yf[m_f])
                S[m_t] = iso(ms.predict_proba(Xc[m_c])[:, 1], yc[m_c]).predict(ms.predict_proba(Xt[m_t])[:, 1])
            else:
                S[m_t] = G[m_t]
        # F: mô hình chung có nhãn phân khúc làm đặc trưng
        oh = lambda lab: np.eye(k)[lab]
        mf = make_model(seed, use_xgb).fit(np.hstack([Xf, oh(sf)]), yf)
        Fc = mf.predict_proba(np.hstack([Xc, oh(sc_)]))[:, 1]
        F = iso(Fc, yc).predict(mf.predict_proba(np.hstack([Xt, oh(st)]))[:, 1])
        out['strategies'] = {name: {**metrics(yt, p), 'per_segment': per_segment(yt, p, st, k),
                                    'auc_diff_vs_global_ci95': boot_diff(yt, p, G, seed) if name != 'R' else None}
                             for name, p in (('S', S), ('F', F), ('C', C), ('R', R))}
        # chia nhỏ theo phân khúc của mô hình chung (để so sánh từng nhóm)
        out['global_per_segment'] = per_segment(yt, G, st, k)
        res['spaces'][space] = out
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seeds', nargs='+', type=int, default=[42, 7, 123, 2024, 99])
    ap.add_argument('--xgboost', action='store_true')
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    allres = []
    for sd in a.seeds:
        r = run_seed(sd, a.xgboost)
        allres.append(r)
        print(f"seed {sd}: G auc={r['global']['auc']:.4f}", {sp: {n: round(v['auc'], 4) for n, v in r['spaces'][sp]['strategies'].items()} for sp in r['spaces']}, flush=True)
    rows = []
    for r in allres:
        rows.append({'seed': r['seed'], 'space': '-', 'strategy': 'G', **r['global']})
        for sp, o in r['spaces'].items():
            for n, v in o['strategies'].items():
                rows.append({'seed': r['seed'], 'space': sp, 'strategy': n, **{k: v[k] for k in ('auc', 'pr_auc', 'brier', 'ece')}})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / 'summary.csv', index=False)
    agg = df.groupby(['space', 'strategy'])[['auc', 'pr_auc', 'brier', 'ece']].agg(['mean', 'std']).round(4)
    print(agg.to_string())
    (OUT / 'results.json').write_text(json.dumps({'algorithm': 'xgboost' if a.xgboost else 'hist_gb', 'n_clusters': N_CLUSTERS,
                                                  'runs': allres}, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
