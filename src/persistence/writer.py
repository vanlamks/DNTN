"""Ghi dữ liệu vào PostgreSQL: kết quả pipeline và dự đoán từ web."""
import pandas as pd

from src.persistence.db import session_scope
from src.persistence.schema import (
    BootstrapResult, ModelMetric, PipelineRun, Prediction, SegmentProfile, SegmentationReport,
)


def save_run(
    seed: int,
    n_components: int,
    n_clusters: int,
    algorithms: list[str],
    comparison_df: pd.DataFrame,
    bootstrap_df: pd.DataFrame,
    segment_profile: pd.DataFrame,
    dataset_hash: str | None = None,
    code_version: str | None = None,
) -> int:
    """
    Ghi toàn bộ kết quả của 1 lần chạy pipeline. Trả về run_id.
    Lưu ý: ép về float()/int() của Python vì psycopg không nhận kiểu numpy.
    """
    with session_scope() as s:
        run = PipelineRun(
            seed=int(seed), n_pca_components=int(n_components),
            n_clusters=int(n_clusters), algorithms=list(algorithms),
            dataset_hash=dataset_hash, code_version=code_version,
        )
        s.add(run)
        s.flush()  # để có run.id

        for r in comparison_df.to_dict("records"):
            s.add(ModelMetric(
                run_id=run.id, algorithm=str(r["algorithm"]), strategy=str(r["model"]),
                auc_roc=float(r["AUC_ROC"]), pr_auc=float(r["PR_AUC"]),
                precision=float(r["Precision"]), recall=float(r["Recall"]),
                f1=float(r["F1"]), ks_statistic=float(r["KS_statistic"]),
            ))

        for r in bootstrap_df.to_dict("records"):
            s.add(BootstrapResult(
                run_id=run.id, algorithm=str(r["algorithm"]),
                mean_diff=float(r["mean_diff"]), ci_lower=float(r["ci_lower"]),
                ci_upper=float(r["ci_upper"]), significant=bool(r["significant"]),
            ))

        for seg, r in segment_profile.iterrows():
            s.add(SegmentProfile(
                run_id=run.id, segment=int(str(seg)), n_customers=int(r["N"]),
                default_rate=float(r["DEFAULT_RATE"]), avg_limit_bal=float(r["LIMIT_BAL"]),
                avg_age=float(r["AGE"]), avg_pay_1=float(r["PAY_1"]),
                avg_bill_amt1=float(r["BILL_AMT1"]), avg_pay_amt1=float(r["PAY_AMT1"]),
            ))
        return int(run.id)


def save_prediction(
    input_data: dict, result: dict, customer_id: int | None = None, created_by: int | None = None,
    pipeline_run_id: int | None = None, model_version: str | None = None,
    applicant_context: dict | None = None, ensemble: dict | None = None,
) -> int:
    """
    Ghi 1 lần dự đoán. created_by=None nghĩa là dự đoán công khai (không đăng
    nhập, qua /api/v1/predict hoặc /api/v1/public/predictions) — khác với
    audit_logs (audit_logs trả lời "ai thao tác hệ thống", bảng này trả lời
    "hệ thống đã dự đoán gì", xem src/persistence/schema.py).
    """
    with session_scope() as s:
        # models/manifest.json có thể trỏ tới pipeline_run_id không còn tồn tại (vd. đã xoá/
        # reset DB sau khi train). Nếu cứ ghi thẳng sẽ vi phạm khoá ngoại và MỌI dự đoán
        # đều không lưu được. Không tồn tại thì lưu NULL — vẫn còn model_version để truy vết.
        if pipeline_run_id is not None and s.get(PipelineRun, pipeline_run_id) is None:
            pipeline_run_id = None
        row = Prediction(
            customer_id=customer_id,
            created_by=created_by,
            pipeline_run_id=pipeline_run_id,
            model_version=model_version,
            input_data=input_data,
            applicant_context=applicant_context, ensemble=ensemble,
            pd_calibrated=result.get("probability_default_uci"),
            probability_default=float(result["probability_default"]),
            credit_score=float(result["credit_score"]),
            segment=int(result["segment"]),
            risk_level=int(result["risk_level"]["level"]),
            risk_label=str(result["risk_level"]["label"]),
            algorithm=str(result["algorithm"]),
            model_strategy=str(result["model_strategy"]),
        )
        s.add(row)
        s.flush()
        return int(row.id)


def claim_prediction(prediction_id: int, user_id: int) -> bool:
    """
    Gắn 1 dự đoán CÔNG KHAI (chưa có chủ) cho tài khoản vừa tạo. Chỉ thành công nếu dự
    đoán tồn tại và chưa có chủ (created_by và claimed_by đều NULL) — 1 dự đoán chỉ được
    nhận đúng 1 lần, dùng lại token cũ cho tài khoản khác sẽ thất bại.
    """
    with session_scope() as s:
        from sqlalchemy import update
        result = s.execute(update(Prediction).where(
            Prediction.id == prediction_id,
            Prediction.created_by.is_(None),
            Prediction.claimed_by.is_(None),
        ).values(claimed_by=user_id))
        return result.rowcount == 1


def save_segmentation_report(report: dict) -> int:
    """Lưu báo cáo PCA vs không PCA (JSON đã là kiểu Python thuần). Trả về id."""
    m, sp = report["meta"], report["spaces"]
    with session_scope() as s:
        row = SegmentationReport(
            seed=int(m["seed"]), n_train=int(m["n_train"]), n_features=int(m["n_features"]),
            n_components=int(m["n_components"]), chosen_space=str(report["decision"]["chosen"]),
            silhouette_pca=float(sp["pca"]["metrics"]["silhouette"]),
            silhouette_raw=float(sp["raw"]["metrics"]["silhouette"]),
            ari=float(report["agreement"]["ari"]), payload=report,
        )
        s.add(row)
        s.flush()
        return int(row.id)
