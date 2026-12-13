# API 엔드포인트 라우터 설정

from fastapi import APIRouter
from app.api.v1.endpoints import auth, performances, stats, venues

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["Auth"])
api_router.include_router(
    performances.router, prefix="/performances", tags=["Performances"]
)
api_router.include_router(stats.router, prefix="/stats", tags=["Stats"])
api_router.include_router(venues.router, prefix="/venues", tags=["Venues"])