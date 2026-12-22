# Backend FastAPI. Build từ thư mục gốc project.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    NUMBA_CACHE_DIR=/tmp/numba MPLCONFIGDIR=/tmp/mpl V4_ACTIVE=1
WORKDIR /app

# libgomp1: xgboost/lightgbm cần OpenMP
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-boosting.txt ./
RUN pip install -r requirements.txt -r requirements-boosting.txt

COPY alembic.ini ./
COPY migrations ./migrations
COPY backend ./backend
COPY src ./src
COPY scripts ./scripts
COPY models ./models
COPY outputs ./outputs

RUN useradd --create-home --uid 10001 app && chown -R app:app /app
USER app

EXPOSE 8000
# Tạo/cập nhật bảng rồi chạy API. $PORT do Render cấp (mặc định 8000).
CMD ["sh", "-c", "alembic upgrade head && uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
