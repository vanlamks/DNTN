"""
CLI entrypoint chạy pipeline ML (Stage 0 -> Stage 5) và lưu artifacts vào models/.

Cách dùng (chạy từ thư mục gốc project):
    python main.py                      # chạy 1 lần với seed mặc định (42)
    python main.py --seed 42 7 123      # chạy nhiều seed (Stability validation, Tầng 3)
    python main.py --algorithms xgboost lightgbm   # chỉ huấn luyện 1 vài thuật toán (nhanh hơn)

Phiên bản này chạy đủ:
    Stage 0: load + clean + split + feature engineering + preprocessing
    Stage 1: PCA (giữ >=90% phương sai) + [diagnostics] VIF, so sánh Raw vs PCA space
    Stage 2: K-Means (k=4) + [diagnostics] GMM đối chứng, ARI stability
    Stage 3: Model 1 (Baseline) / Model 2 (Baseline+Segment) / Model 3 (Segmented)
             cho từng thuật toán trong --algorithms
    Stage 4: Đánh giá AUC/F1/KS trên tập test + Bootstrap CI (Baseline vs Segmented)
    Stage 5: SHAP importance (thuật toán chính) + lưu mọi artifact vào models/

LƯU Ý QUAN TRỌNG: Stage 1/2 diagnostics (VIF, Raw-vs-PCA, GMM, ARI) là các THÍ
NGHIỆM ĐỐI CHỨNG ĐỘC LẬP — chỉ xuất bảng so sánh ra outputs/ để đưa vào báo cáo,
KHÔNG tự động đổi lựa chọn "PCA space + K-Means" đang dùng cho Stage 3 trở đi.
Nếu bảng so sánh cho thấy nên đổi (vd. GMM tốt hơn K-Means), cần tự sửa lại
Stage 2 trong hàm run_pipeline() để dùng lựa chọn mới — đây là quyết định khoa
học cần con người xác nhận, không nên tự động hoá (đúng nguyên tắc "quyết định
tiêu chí trước khi nhìn số liệu" của Pipeline_v2).

Dùng --skip-diagnostics để bỏ qua Stage 1/2 diagnostics (chạy nhanh hơn khi chỉ
cần huấn luyện lại model, không cần thí nghiệm lại).
"""
import argparse
import logging
from typing import cast

import joblib
import numpy as np
import pandas as pd

from src.config import (
    RANDOM_STATE, ALGORITHMS, PRIMARY_ALGORITHM, N_CLUSTERS,
    MODELS_PREPROCESSING_DIR, MODELS_CLUSTERING_DIR, MODELS_PREDICTION_DIR,
    OUTPUTS_DIR, SHAP_SAMPLE_SIZE, KMEANS_K_RANGE, CLUSTER_BOOTSTRAP_ITER,
    BOOTSTRAP_CI_ITER,
)
from src.config import CATEGORICAL_COLS, BILL_AMT_COLS, PAY_AMT_COLS
from src.data.load_data import load_raw_data
from src.data.cleaning import clean_categorical_codes
from src.data.split import split_train_test
from src.features.feature_engineering import add_derived_features
from src.features.diagnostics import compute_vif
from src.features.preprocessing import (
    build_preprocessor, fit_transform_preprocessor, transform_preprocessor,
)
from src.clustering.pca import fit_pca_full, select_n_components, fit_pca
from src.clustering.kmeans import fit_kmeans
from src.clustering.gmm import scan_gmm_components, fit_gmm
from src.clustering.evaluation import evaluate_clustering
from src.clustering.space_comparison import compare_raw_vs_pca
from src.clustering.stability import bootstrap_cluster_ari
from src.models.baseline import train_baseline
from src.models.factory import build_model
from src.models.baseline_segment import add_segment_feature, train_baseline_segment
from src.models.segmented import train_segmented_models, predict_segmented
from src.validation.metrics import evaluate_model
from src.validation.statistical_tests import bootstrap_auc_diff_ci
from src.explainability.shap_analysis import compute_shap_values, shap_importance_table

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def run_stage1_diagnostics(seed: int, X_train_proc: pd.DataFrame, X_train_pca: np.ndarray):
    """
    Thí nghiệm đối chứng Stage 1: VIF (bằng chứng đa cộng tuyến) + so sánh chất
    lượng phân cụm giữa Raw space (đã chuẩn hoá, chưa giảm chiều) và PCA space,
    tại cùng k=4. Xem Pipeline_v2, mục 1.3 và 2.
    """
    logger.info("[Stage 1 - diagnostics] Tính VIF cho nhóm biến BILL_AMT/PAY_AMT...")
    # Chỉ lấy đúng 12 biến gốc BILL_AMT1..6 / PAY_AMT1..6. KHÔNG dùng lọc theo chuỗi con vì
    # sẽ dính PAY_AMT_TREND (tổ hợp tuyến tính đúng của PAY_AMT1..6 -> VIF vô cùng).
    vif_cols = [f"num__{c}" for c in BILL_AMT_COLS + PAY_AMT_COLS]
    try:
        vif_df = compute_vif(X_train_proc, vif_cols)
        vif_out = OUTPUTS_DIR / "stage0" / f"vif_baseline_seed{seed}.xlsx"
        vif_out.parent.mkdir(parents=True, exist_ok=True)
        vif_df.to_excel(vif_out, index=False)
        logger.info("[Stage 1 - diagnostics] Đã lưu VIF: %s (VIF cao nhất = %.1f)",
                    vif_out, vif_df["VIF"].max())
    except Exception as e:
        logger.warning("[Stage 1 - diagnostics] Bỏ qua VIF (lỗi tính toán): %s", e)

    logger.info("[Stage 1 - diagnostics] So sánh Raw space vs PCA space (k=%d)...", N_CLUSTERS)
    space_comparison = compare_raw_vs_pca(X_train_proc.values, X_train_pca, random_state=seed)
    space_out = OUTPUTS_DIR / "stage1" / f"clustering_space_comparison_seed{seed}.xlsx"
    space_out.parent.mkdir(parents=True, exist_ok=True)
    space_comparison.to_excel(space_out)
    logger.info("[Stage 1 - diagnostics] Đã lưu: %s\n%s", space_out, space_comparison)
    return space_comparison


def run_stage2_diagnostics(seed: int, X_train_pca: np.ndarray, kmeans):
    """
    Thí nghiệm đối chứng Stage 2: K-Means vs GMM (Silhouette/Davies-Bouldin tại
    k=3, BIC/AIC quét k=2..6 cho GMM), và độ ổn định cụm (ARI) bằng bootstrap.
    Xem Pipeline_v2, mục 3.
    """
    logger.info("[Stage 2 - diagnostics] Quét BIC/AIC cho GMM (k=%s)...", list(KMEANS_K_RANGE))
    k_list, bics, aics = scan_gmm_components(X_train_pca, KMEANS_K_RANGE, random_state=seed)
    bic_aic_df = pd.DataFrame({"k": k_list, "BIC": bics, "AIC": aics})
    bic_out = OUTPUTS_DIR / "stage2" / f"gmm_bic_aic_seed{seed}.xlsx"
    bic_out.parent.mkdir(parents=True, exist_ok=True)
    bic_aic_df.to_excel(bic_out, index=False)

    logger.info("[Stage 2 - diagnostics] So sánh K-Means vs GMM tại k=%d...", N_CLUSTERS)
    gmm = fit_gmm(X_train_pca, n_components=N_CLUSTERS, random_state=seed)
    gmm_labels = gmm.predict(X_train_pca)
    algo_comparison = pd.DataFrame({
        "K-Means": evaluate_clustering(X_train_pca, kmeans.labels_),
        "GMM": evaluate_clustering(X_train_pca, gmm_labels),
    }).T
    algo_out = OUTPUTS_DIR / "stage2" / f"clustering_algo_comparison_seed{seed}.xlsx"
    algo_comparison.to_excel(algo_out)
    logger.info("[Stage 2 - diagnostics] Đã lưu: %s\n%s", algo_out, algo_comparison)

    logger.info("[Stage 2 - diagnostics] Bootstrap ARI ổn định cụm (%d lần, có thể mất "
                "vài phút)...", CLUSTER_BOOTSTRAP_ITER)

    def _cluster_fn(X, rs):
        return fit_kmeans(X, n_clusters=N_CLUSTERS, random_state=rs).labels_

    try:
        ari_scores = bootstrap_cluster_ari(
            X_train_pca, _cluster_fn, n_iter=CLUSTER_BOOTSTRAP_ITER, random_state=seed
        )
        ari_df = pd.DataFrame({"iteration": range(1, len(ari_scores) + 1), "ARI": ari_scores})
        ari_out = OUTPUTS_DIR / "stage2" / f"ari_stability_seed{seed}.xlsx"
        ari_df.to_excel(ari_out, index=False)
        logger.info("[Stage 2 - diagnostics] ARI trung bình = %.4f ± %.4f -> %s",
                    np.mean(ari_scores), np.std(ari_scores), ari_out)
    except Exception as e:
        logger.warning("[Stage 2 - diagnostics] Bỏ qua ARI bootstrap (lỗi tính toán): %s", e)

    return algo_comparison


def run_pipeline(seed: int, algorithms: list[str], diagnostics: bool = True, save_db: bool = False):
    # ---------- Stage 0 — Data & Preprocessing ----------
    logger.info("[Stage 0] Đang đọc dữ liệu...")
    df_raw = load_raw_data()
    df = clean_categorical_codes(df_raw)

    logger.info("[Stage 0] Chia train/test (stratified, seed=%s)...", seed)
    X_train, X_test, y_train, y_test = cast(
        tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series],
        split_train_test(df, random_state=seed),
    )

    # --- Feature engineering (Stage 0.2 — Pipeline v2) ---
    # QUAN TRỌNG: fit medians CHỈ trên train, áp dụng lại y hệt cho test và cho
    # inference sau này (medians được lưu vào feature_medians.joblib), để tránh
    # data leakage và để backend dùng ĐÚNG cùng một hàm add_derived_features().
    logger.info("[Stage 0] Đang tạo đặc trưng phái sinh (UTIL_RATIO, DELAY_MONTHS...)...")
    X_train_fe, feature_medians = cast(
        tuple[pd.DataFrame, dict], add_derived_features(X_train)
    )
    X_test_fe = cast(pd.DataFrame, add_derived_features(X_test, medians=feature_medians))

    numerical_cols = [c for c in X_train_fe.columns if c not in CATEGORICAL_COLS]
    preprocessor = build_preprocessor(numerical_cols)
    X_train_proc, feature_names = fit_transform_preprocessor(preprocessor, X_train_fe)
    X_test_proc = transform_preprocessor(preprocessor, X_test_fe, feature_names)
    logger.info("[Stage 0] Số chiều sau tiền xử lý: %d", X_train_proc.shape[1])

    # ---------- Stage 1 — PCA ----------
    logger.info("[Stage 1] Đang chạy PCA...")
    pca_full = fit_pca_full(X_train_proc, random_state=seed)
    n_components = select_n_components(pca_full)
    pca = fit_pca(X_train_proc, n_components=n_components, random_state=seed)
    X_train_pca = pca.transform(X_train_proc)
    X_test_pca = pca.transform(X_test_proc)
    logger.info("[Stage 1] Số thành phần chính được chọn: %d", n_components)

    if diagnostics:
        run_stage1_diagnostics(seed, X_train_proc, X_train_pca)

    # ---------- Stage 2 — K-Means ----------
    logger.info("[Stage 2] Đang phân cụm K-Means (k=%d)...", N_CLUSTERS)
    kmeans = fit_kmeans(X_train_pca, n_clusters=N_CLUSTERS, random_state=seed)
    train_segment = pd.Series(kmeans.labels_, index=X_train_proc.index)
    test_segment = pd.Series(kmeans.predict(X_test_pca), index=X_test_proc.index)
    logger.info("[Stage 2] Phân bố phân khúc (train):\n%s", train_segment.value_counts().sort_index())

    # --- Hồ sơ phân khúc + tỉ lệ vỡ nợ (RISK ANALYSIS) — dùng cho báo cáo & trang Phân khúc ---
    profile = X_train[["LIMIT_BAL", "AGE", "PAY_1", "BILL_AMT1", "PAY_AMT1"]].copy()
    profile["SEGMENT"] = train_segment
    profile["DEFAULT"] = y_train
    segment_profile = profile.groupby("SEGMENT").agg(
        N=("DEFAULT", "size"), DEFAULT_RATE=("DEFAULT", "mean"),
        LIMIT_BAL=("LIMIT_BAL", "mean"), AGE=("AGE", "mean"), PAY_1=("PAY_1", "mean"),
        BILL_AMT1=("BILL_AMT1", "mean"), PAY_AMT1=("PAY_AMT1", "mean"),
    ).round(4)
    profile_out = OUTPUTS_DIR / "stage2" / f"segment_profile_seed{seed}.xlsx"
    profile_out.parent.mkdir(parents=True, exist_ok=True)
    segment_profile.to_excel(profile_out)
    logger.info("[Stage 2] Hồ sơ phân khúc (train) -> %s\n%s", profile_out, segment_profile)

    if diagnostics:
        run_stage2_diagnostics(seed, X_train_pca, kmeans)

    # ---------- Lưu artifact tiền xử lý & phân cụm (dùng chung cho mọi thuật toán) ----------
    joblib.dump(preprocessor, MODELS_PREPROCESSING_DIR / "preprocessor.joblib")
    joblib.dump(pca, MODELS_PREPROCESSING_DIR / "pca.joblib")
    joblib.dump(feature_medians, MODELS_PREPROCESSING_DIR / "feature_medians.joblib")
    joblib.dump(kmeans, MODELS_CLUSTERING_DIR / "clustering.joblib")
    logger.info("[Stage 0-2] Đã lưu preprocessor.joblib, pca.joblib, "
                "feature_medians.joblib, clustering.joblib")

    # ---------- Stage 3 — Model 1 / 2 / 3, lặp qua từng thuật toán ----------
    # Tự bỏ qua thuật toán nào chưa cài được thư viện (vd. lightgbm/xgboost trên
    # môi trường thiếu wheel) — cảnh báo rồi chạy tiếp, không làm sập cả pipeline.
    available_algorithms = []
    for algo in algorithms:
        try:
            build_model(algo)
            available_algorithms.append(algo)
        except ImportError as e:
            logger.warning("BỎ QUA thuật toán '%s' (chưa cài được thư viện): %s", algo, e)
    algorithms = available_algorithms
    if not algorithms:
        raise RuntimeError("Không có thuật toán nào khả dụng để huấn luyện. Kiểm tra lại "
                           "việc cài đặt requirements.txt.")
    logger.info("[Stage 3] Các thuật toán sẽ huấn luyện: %s", algorithms)

    comparison_rows = []
    probs_by_algo = {}  # {algo: {"model1": prob1, "model3": prob3}} — dùng cho Bootstrap CI Stage 4
    for algo in algorithms:
        logger.info("[Stage 3] Huấn luyện thuật toán: %s", algo)
        algo_dir = MODELS_PREDICTION_DIR / algo
        (algo_dir / "segmented").mkdir(parents=True, exist_ok=True)

        # --- Model 1: Baseline ---
        model1 = train_baseline(X_train_proc, y_train, algorithm=algo, random_state=seed)
        joblib.dump(model1, algo_dir / "model1_baseline.joblib")
        prob1 = np.asarray(model1.predict_proba(X_test_proc))[:, 1]
        metrics1 = evaluate_model(y_test, prob1)
        comparison_rows.append({"algorithm": algo, "model": "Model1_Baseline", **metrics1})

        # --- Model 2: Baseline + Segment feature ---
        X_train_seg_feat = add_segment_feature(X_train_proc, train_segment)
        X_test_seg_feat = add_segment_feature(X_test_proc, test_segment)
        model2 = train_baseline_segment(X_train_seg_feat, y_train, algorithm=algo, random_state=seed)
        joblib.dump(model2, algo_dir / "model2_segment.joblib")
        prob2 = np.asarray(model2.predict_proba(X_test_seg_feat))[:, 1]
        metrics2 = evaluate_model(y_test, prob2)
        comparison_rows.append({"algorithm": algo, "model": "Model2_BaselineSegment", **metrics2})

        # --- Model 3: Segmented (1 model / phân khúc) ---
        segmented_models = train_segmented_models(
            X_train_proc, y_train, train_segment, algorithm=algo, random_state=seed
        )
        for seg, model in segmented_models.items():
            joblib.dump(model, algo_dir / "segmented" / f"segment_{seg}.joblib")
        prob3 = predict_segmented(segmented_models, X_test_proc, test_segment)
        metrics3 = evaluate_model(y_test, prob3)
        comparison_rows.append({"algorithm": algo, "model": "Model3_Segmented", **metrics3})

        probs_by_algo[algo] = {"model1": prob1, "model3": prob3}

        logger.info(
            "[Stage 3] %-22s | Baseline AUC=%.4f | +Segment AUC=%.4f | Segmented AUC=%.4f",
            algo, metrics1["AUC_ROC"], metrics2["AUC_ROC"], metrics3["AUC_ROC"],
        )

    # ---------- Stage 4 — Lưu bảng so sánh ----------
    comparison_df = pd.DataFrame(comparison_rows)
    out_path = OUTPUTS_DIR / "stage4" / f"model_comparison_seed{seed}.xlsx"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    comparison_df.to_excel(out_path, index=False)
    logger.info("[Stage 4] Đã lưu bảng so sánh: %s", out_path)

    # ---------- Stage 4, Tầng 2 — Bootstrap CI (Baseline vs Segmented AUC) ----------
    # Trả lời câu hỏi: chênh lệch AUC giữa Model 1 (Baseline) và Model 3 (Segmented)
    # có ý nghĩa thống kê hay chỉ là nhiễu ngẫu nhiên? Xem Pipeline_v2, mục 5.2.
    logger.info("[Stage 4] Đang chạy Bootstrap CI (%d lần) cho từng thuật toán...", BOOTSTRAP_CI_ITER)
    bootstrap_rows = []
    for algo, probs in probs_by_algo.items():
        ci_result = bootstrap_auc_diff_ci(
            y_test, probs["model1"], probs["model3"],
            n_iter=BOOTSTRAP_CI_ITER, random_state=seed,
        )
        bootstrap_rows.append({"algorithm": algo, **ci_result})
        logger.info(
            "[Stage 4] %-22s | ΔAUC(Segmented-Baseline)=%.4f, 95%% CI=[%.4f, %.4f], "
            "có ý nghĩa=%s",
            algo, ci_result["mean_diff"], ci_result["ci_lower"], ci_result["ci_upper"],
            ci_result["significant"],
        )
    bootstrap_df = pd.DataFrame(bootstrap_rows)
    bootstrap_out = OUTPUTS_DIR / "stage4" / f"bootstrap_ci_results_seed{seed}.xlsx"
    bootstrap_df.to_excel(bootstrap_out, index=False)
    logger.info("[Stage 4] Đã lưu Bootstrap CI: %s", bootstrap_out)

    # ---------- Stage 5 — SHAP cho thuật toán chính (Model 1 - Baseline) ----------
    if PRIMARY_ALGORITHM in algorithms:
        logger.info("[Stage 5] Tính SHAP cho mô hình baseline (%s)...", PRIMARY_ALGORITHM)
        primary_model_path = MODELS_PREDICTION_DIR / PRIMARY_ALGORITHM / "model1_baseline.joblib"
        primary_model = joblib.load(primary_model_path)
        sample_n = min(SHAP_SAMPLE_SIZE, len(X_test_proc))
        X_sample = X_test_proc.sample(n=sample_n, random_state=seed)
        try:
            _, shap_values = compute_shap_values(primary_model, X_sample)
            importance = shap_importance_table(shap_values, X_sample.columns)
            shap_out = OUTPUTS_DIR / "stage5" / f"shap_importance_baseline_seed{seed}.xlsx"
            shap_out.parent.mkdir(parents=True, exist_ok=True)
            importance.to_excel(shap_out, index=False)
            logger.info("[Stage 5] Đã lưu SHAP importance: %s", shap_out)
        except Exception as e:
            logger.warning("[Stage 5] Bỏ qua SHAP (thuật toán %s có thể không hỗ trợ "
                            "TreeExplainer): %s", PRIMARY_ALGORITHM, e)

    # ---------- Lưu kết quả vào PostgreSQL (tuỳ chọn, cần --save-db) ----------
    if save_db:
        from src.persistence.writer import save_run  # import muộn: không cần SQLAlchemy nếu không dùng DB
        run_id = save_run(
            seed=seed, n_components=n_components, n_clusters=N_CLUSTERS, algorithms=algorithms,
            comparison_df=comparison_df, bootstrap_df=bootstrap_df, segment_profile=segment_profile,
        )
        logger.info("[DB] Đã lưu kết quả pipeline vào PostgreSQL (pipeline_runs.id=%s)", run_id)

    logger.info("Hoàn tất pipeline cho seed=%s.", seed)
    return comparison_df


def main():
    parser = argparse.ArgumentParser(description="Credit Risk PCA pipeline (MVP)")
    parser.add_argument("--seed", type=int, nargs="+", default=[RANDOM_STATE],
                         help="Một hoặc nhiều seed. Nhiều seed -> chạy lặp lại toàn bộ pipeline.")
    parser.add_argument("--algorithms", type=str, nargs="+", default=ALGORITHMS,
                         choices=ALGORITHMS,
                         help="Danh sách thuật toán cần huấn luyện (mặc định: cả 4).")
    parser.add_argument("--skip-diagnostics", action="store_true",
                         help="Bỏ qua thí nghiệm đối chứng Stage 1/2 (VIF, Raw vs PCA, "
                              "GMM, ARI) để chạy nhanh hơn khi chỉ cần huấn luyện lại model.")
    parser.add_argument("--save-db", action="store_true",
                         help="Lưu kết quả (chỉ số mô hình, Bootstrap CI, hồ sơ phân khúc) vào "
                              "PostgreSQL. Cần DATABASE_URL trong .env và đã chạy `alembic upgrade head`.")
    args = parser.parse_args()

    all_results = []
    for seed in args.seed:
        logger.info("=" * 70)
        logger.info("BẮT ĐẦU PIPELINE VỚI SEED = %s", seed)
        logger.info("=" * 70)
        df = run_pipeline(seed, args.algorithms, diagnostics=not args.skip_diagnostics,
                          save_db=args.save_db)
        df["seed"] = seed
        all_results.append(df)

    if len(all_results) > 1:
        full_df = pd.concat(all_results, ignore_index=True)
        summary = full_df.groupby(["algorithm", "model"])[["AUC_ROC", "F1", "KS_statistic"]].agg(["mean", "std"])
        summary_path = OUTPUTS_DIR / "stage4" / "multiseed_stability.xlsx"
        summary.to_excel(summary_path)
        logger.info("Đã lưu bảng ổn định đa seed: %s", summary_path)

    logger.info("HOÀN TẤT TOÀN BỘ PIPELINE.")


if __name__ == "__main__":
    main()
