"""
Tạo 10 dự đoán MẪU, chia đều vào 4 cụm PCA (phân khúc đang phục vụ), kèm cụm KHÔNG PCA và so sánh
dự báo vỡ nợ có PCA / không PCA. Dùng để chụp ảnh báo cáo và xem trang Lịch sử, Phân khúc.

Cách chạy (backend đã chạy ở cổng 8000, đã `alembic upgrade head` và `seed_rbac.py`):
    python scripts/seed_demo_predictions.py                # chọn khách + gọi API lưu vào PostgreSQL
    python scripts/seed_demo_predictions.py --dry-run      # chỉ chọn và in bảng, KHÔNG gọi API / không ghi DB
    python scripts/seed_demo_predictions.py --n 40 --spread-days 14   # 40 dự đoán rải trong 14 ngày (biểu đồ xu hướng đẹp hơn)
    python scripts/seed_demo_predictions.py --n 40 --spread-days 14 --start 21   # chạy tiếp từ dòng 21 (20 dòng đầu đã lưu)
    python scripts/seed_demo_predictions.py --base http://localhost:8000 --seed 42

Dữ liệu: lấy 10 dòng THẬT từ TẬP KIỂM TRA (20%) của UCI Taiwan (data/raw/dt.xlsx), nên có nhãn vỡ nợ thực tế để đối chiếu.
  * Cụm PCA: bộ xếp nhóm đang phục vụ (models/v4/segmenter.joblib: PCA >= 90% phương sai + K-Means k = 4, mã 0..3 theo
    tỷ lệ vỡ nợ tăng dần). Phân bổ 3:2:3:2 cho cụm 0/1/2/3; trong mỗi cụm số dòng vỡ nợ thật xấp xỉ tỷ lệ của cụm.
  * Cụm không PCA: K-Means k = 4 trên cùng 35 đặc trưng đã chuẩn hoá, không qua PCA (mã đánh lại theo tỷ lệ vỡ nợ).
  * PD có PCA / không PCA: HistGradientBoosting huấn luyện CHỈ trên tập train, một bản dùng các thành phần PCA, một bản dùng
    35 đặc trưng gốc. Đây là mô hình minh hoạ (khớp thí nghiệm ở báo cáo mục 3.2.3), KHÁC PD của mô hình 1 trên web
    (XGBoost đã hiệu chỉnh), nên con số không trùng nhau.
--n: tổng số dự đoán (mặc định 10), chia theo tỷ lệ 3:2:3:2 cho cụm 0/1/2/3.
--spread-days N: sau khi lưu, GHI LÙI ngày tạo của các dự đoán trong N ngày gần nhất (trực tiếp vào cột created_at của DB)
  để trang Vận hành có biểu đồ xu hướng nhiều ngày. Đây là DỮ LIỆU MẪU để minh hoạ, không phải dữ liệu thật; báo cáo phải ghi rõ.
Kết quả lưu thêm vào outputs/demo_predictions.csv.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sklearn.cluster import KMeans  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402

from src.clustering.serving import assign_segments  # noqa: E402
from src.data.cleaning import clean_categorical_codes  # noqa: E402
from src.data.load_data import load_raw_data  # noqa: E402
from src.data.split import split_train_test  # noqa: E402
from src.features.feature_engineering import add_derived_features  # noqa: E402

V4 = ROOT / "models" / "v4"
PER_SEGMENT = {0: 3, 1: 2, 2: 3, 3: 2}   # tổng 10
FIN_COLS = ["LIMIT_BAL", "SEX", "EDUCATION", "MARRIAGE", "AGE", "PAY_1", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6",
            "BILL_AMT1", "BILL_AMT2", "BILL_AMT3", "BILL_AMT4", "BILL_AMT5", "BILL_AMT6",
            "PAY_AMT1", "PAY_AMT2", "PAY_AMT3", "PAY_AMT4", "PAY_AMT5", "PAY_AMT6"]


def _rank_by_default_rate(labels: np.ndarray, y: np.ndarray, k: int = 4) -> np.ndarray:
    """Đánh lại mã cụm theo tỷ lệ vỡ nợ tăng dần (0 = thấp nhất), cùng quy ước với bộ xếp nhóm phục vụ."""
    rates = [(y[labels == c].mean() if (labels == c).any() else 0.0, c) for c in range(k)]
    order = {c: i for i, (_r, c) in enumerate(sorted(rates))}
    return np.array([order[c] for c in labels])


def allocation(n: int) -> dict[int, int]:
    """Chia n dòng cho 4 cụm theo tỷ lệ 3:2:3:2 (tổng đúng n)."""
    w = {0: 3, 1: 2, 2: 3, 3: 2}
    alloc = {k: int(n * v / 10) for k, v in w.items()}
    for k in sorted(w, key=lambda k: -(n * w[k] / 10 - alloc[k]))[: n - sum(alloc.values())]:
        alloc[k] += 1
    return alloc


def build_table(seed: int = 42, n: int = 10) -> pd.DataFrame:
    seg = joblib.load(V4 / "segmenter.joblib")
    medians = joblib.load(V4 / "feature_medians.joblib")
    pre = joblib.load(V4 / "preprocessor.joblib")
    cols = json.loads((V4 / "manifest.json").read_text(encoding="utf-8"))["feature_columns"]

    df = clean_categorical_codes(load_raw_data())
    X_tr, X_te, y_tr, y_te = split_train_test(df, random_state=seed)

    def proc(X):
        fe = add_derived_features(X, medians=medians)[cols]
        return np.asarray(pre.transform(fe), dtype=float)

    P_tr, P_te = proc(X_tr), proc(X_te)
    ytr, yte = y_tr.to_numpy(), y_te.to_numpy()

    # Cụm PCA (đang phục vụ) cho tập kiểm tra
    seg_te = assign_segments(seg, P_te)

    # Cụm KHÔNG PCA: K-Means k=4 trên 35 đặc trưng gốc, fit trên train, mã theo tỷ lệ vỡ nợ train
    km = KMeans(n_clusters=4, random_state=seed, n_init=10).fit(np.clip(P_tr, -5, 5))
    raw_tr = _rank_by_default_rate(km.labels_, ytr)
    order = {c: i for i, (_r, c) in enumerate(sorted((ytr[km.labels_ == c].mean(), c) for c in range(4)))}
    raw_te = np.array([order[c] for c in km.predict(np.clip(P_te, -5, 5))])

    # Dự báo có PCA / không PCA (chỉ fit trên train)
    pca = PCA(n_components=0.90, svd_solver="full", random_state=seed).fit(P_tr)
    params = dict(max_depth=3, learning_rate=0.05, max_iter=300, l2_regularization=1.0, random_state=seed)
    m_raw = HistGradientBoostingClassifier(**params).fit(P_tr, ytr)
    m_pca = HistGradientBoostingClassifier(**params).fit(pca.transform(P_tr), ytr)
    pd_raw = m_raw.predict_proba(P_te)[:, 1]
    pd_pca = m_pca.predict_proba(pca.transform(P_te))[:, 1]

    rng = np.random.default_rng(seed)
    picks = []
    for sid, n_seg in allocation(n).items():
        idx = np.where(seg_te == sid)[0]
        rate = next(p["default_rate"] for p in seg["profiles"] if p["id"] == sid)
        n_def = int(round(n_seg * rate))
        pos, neg = idx[yte[idx] == 1], idx[yte[idx] == 0]
        chosen = list(rng.choice(pos, min(n_def, len(pos)), replace=False)) + \
                 list(rng.choice(neg, n_seg - min(n_def, len(pos)), replace=False))
        picks += chosen
    out = X_te.iloc[picks][FIN_COLS].reset_index(drop=True)
    out.insert(0, "stt", range(1, len(out) + 1))
    out["cum_pca"] = seg_te[picks]
    out["cum_khong_pca"] = raw_te[picks]
    out["pd_co_pca"] = pd_pca[picks].round(4)
    out["pd_khong_pca"] = pd_raw[picks].round(4)
    out["vo_no_thuc_te"] = yte[picks]
    out.attrs["profiles"] = {p["id"]: p["name"] for p in seg["profiles"]}
    return out


def post(base: str, path: str, body: dict):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()[:300]}
    except Exception as e:  # noqa: BLE001
        return 0, {"error": str(e)}


def _backdate(pred_ids: list[int], days: int, seed: int) -> None:
    """Ghi lùi created_at (dữ liệu mẫu) để biểu đồ xu hướng có nhiều ngày; ngày gần hôm nay nhiều hơn một chút."""
    from datetime import datetime, timedelta, timezone

    from src.persistence.db import session_scope
    from src.persistence.schema import Prediction

    rng = np.random.default_rng(seed + 1)
    now = datetime.now(timezone.utc)
    with session_scope() as s:
        for pid in pred_ids:
            row = s.get(Prediction, pid)
            if row is None:
                continue
            back = int(days * (rng.random() ** 1.5))          # lệch về các ngày gần
            row.created_at = now - timedelta(days=back, hours=int(rng.integers(0, 10)), minutes=int(rng.integers(0, 60)))
    print(f"Đã ghi lùi ngày tạo của {len(pred_ids)} dự đoán trong {days} ngày gần nhất (dữ liệu mẫu).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--n", type=int, default=10, help="tổng số dự đoán (10..200)")
    ap.add_argument("--start", type=int, default=1, help="bắt đầu từ dòng số này (bỏ qua các dòng trước, đã lưu ở lần chạy trước)")
    ap.add_argument("--spread-days", type=int, default=0, help="ghi lùi ngày tạo trong N ngày gần nhất (dữ liệu mẫu)")
    a = ap.parse_args()
    if not 10 <= a.n <= 200:
        sys.exit("--n phải trong khoảng 10..200")

    t = build_table(a.seed, a.n)
    names = t.attrs["profiles"]
    pd1, risk, score, saved, seg_api, ids = [], [], [], [], [], []
    for _, r in t.iterrows():
        if int(r["stt"]) < a.start:   # đã lưu ở lần chạy trước
            pd1.append(None); risk.append(None); score.append(None); saved.append(None); seg_api.append(None); ids.append(None)
            continue
        body = {"financial": {c: (int(r[c]) if c not in ("LIMIT_BAL",) and "BILL" not in c and "PAY_AMT" not in c else float(r[c]))
                              for c in FIN_COLS}}
        if a.dry_run:
            pd1.append(None); risk.append(None); score.append(None); saved.append(False); seg_api.append(None); ids.append(None)
            continue
        code, res = post(a.base, "/api/v1/predict", body)
        tries = 0
        while code == 429 and tries < 3:   # API giới hạn 20 lần/phút/IP: chờ hết cửa sổ rồi gửi lại ĐÚNG dòng này
            tries += 1
            print(f"  Dòng {int(r['stt'])}: bị giới hạn tốc độ (429), chờ 62 giây rồi thử lại ({tries}/3)...", flush=True)
            time.sleep(62)
            code, res = post(a.base, "/api/v1/predict", body)
        if code != 200:
            sys.exit(f"Dòng {int(r['stt'])}: API trả {code}: {res}\nBackend đã chạy ở {a.base} chưa? (uvicorn backend.main:app --port 8000)")
        pd1.append(res.get("probability_default")); risk.append(res["risk_level"]["level"])
        score.append(res.get("credit_score")); saved.append(bool(res.get("saved"))); seg_api.append(res.get("segment")); ids.append(res.get("prediction_id"))
    t["pd_mo_hinh_1_web"] = pd1
    t["muc_rui_ro"] = risk
    t["diem_tin_dung"] = score
    t["da_luu_db"] = saved
    t["cum_pca_tu_api"] = seg_api
    t["prediction_id"] = ids
    if a.spread_days > 0 and not a.dry_run:
        new_ids = [i for i in ids if i]
        earlier = []
        if a.start > 1 and new_ids:   # ghi lùi cả các dòng đã lưu ở lần chạy trước: lấy (start-1) dự đoán gần nhất trước dòng mới đầu tiên
            from src.persistence.db import session_scope
            from src.persistence.schema import Prediction
            from sqlalchemy import select
            with session_scope() as sess:
                earlier = list(sess.execute(select(Prediction.id).where(Prediction.id < min(new_ids))
                                            .order_by(Prediction.id.desc()).limit(a.start - 1)).scalars())
        _backdate(earlier + new_ids, a.spread_days, a.seed)

    show = t[["stt", "cum_pca", "cum_khong_pca", "pd_co_pca", "pd_khong_pca", "pd_mo_hinh_1_web", "muc_rui_ro", "vo_no_thuc_te", "da_luu_db"]].copy()
    show.insert(2, "ten_cum_pca", t["cum_pca"].map(names))
    pd.set_option("display.width", 200, "display.max_columns", 20)
    print(show.to_string(index=False))
    if not a.dry_run:
        todo = t[t["stt"] >= a.start]
        ok = int(sum(bool(x) for x in todo["da_luu_db"])); same = int((todo["cum_pca"] == todo["cum_pca_tu_api"]).sum())
        print(f"\nĐã lưu vào DB (dòng {a.start}-{len(t)}): {ok}/{len(todo)}. Cụm PCA khớp với API: {same}/{len(todo)}.")
        if ok < len(todo):
            print("Một số dự đoán chưa lưu: kiểm tra SAVE_PREDICTIONS=true và DATABASE_URL trong .env")
    else:
        print("\n(dry-run: chưa gọi API, chưa ghi DB)")
    out = ROOT / "outputs" / "demo_predictions.csv"
    out.parent.mkdir(exist_ok=True)
    t.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"Đã lưu bảng: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
