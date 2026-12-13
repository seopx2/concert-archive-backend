#FastAPI 서버 생성 및 CORS 설정

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from app.core.config import settings
from app.core.limiter import limiter
from app.db.database import Base, engine
from app.models import User, Venue, PerformanceLog, ExpenseItem  # 모델 로드
from app.api.v1.router import api_router


# Neon DB에 테이블이 없으면 자동 생성
Base.metadata.create_all(bind=engine)

is_prod = settings.ENV.lower() == "production"

app = FastAPI(
    title=settings.PROJECT_NAME,
    docs_url=None if is_prod else "/docs",
    redoc_url=None if is_prod else "/redoc",
    openapi_url=None if is_prod else "/openapi.json",
)

app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요."},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")  # API 엔드포인트 등록

@app.get("/health")
def health_check():
    return {"status": "ok"}