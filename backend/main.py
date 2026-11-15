"""
FastAPI entrypoint.
Chạy TỪ THƯ MỤC GỐC của project (không cd backend), vì backend import trực tiếp
một số hàm từ src/ (scoring, explainability):
    uvicorn backend.main:app --reload --port 8000
Swagger UI: http://localhost:8000/docs
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import CORS_ORIGINS
from backend.services.model_loader import registry
from backend.api.routes import dashboard, segmentation, prediction, explainability, results, customers, auth, predictions_protected, admin_models, operations, user_admin, scenario

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load model 1 lần duy nhất lúc khởi động, không load lại mỗi request.
    registry.load_all()
    yield
    # (chỗ này để cleanup nếu cần, hiện chưa cần)


app = FastAPI(
    title="Credit Risk PCA — API",
    description="API dự báo rủi ro tín dụng theo tiếp cận phân khúc dựa trên PCA.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

app.include_router(dashboard.router)
app.include_router(segmentation.router)
app.include_router(prediction.router)
app.include_router(explainability.router)
app.include_router(results.router)
app.include_router(customers.router)
app.include_router(auth.router)
app.include_router(predictions_protected.router)
app.include_router(admin_models.router)
app.include_router(operations.router)
app.include_router(user_admin.router)
app.include_router(scenario.router)


@app.get("/")
def root():
    return {"status": "ok", "message": "Credit Risk PCA API đang chạy.", "docs": "/docs"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "models_loaded": registry.loaded,
    }