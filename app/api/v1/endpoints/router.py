# API 엔드포인트 라우터 설정

from fastapi import APIRouter
from app.api.v1.endpoints import performances

api_router = APIRouter()
api_router.include_router(
    performances.router, prefix="/performances", tags=["Performances"]
)