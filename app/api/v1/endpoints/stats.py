# 통계 엔드포인트 추가 및 라우터 연결

from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.api.v1.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.stats import AnnualSummaryResponse
from app.services import stats_service

router = APIRouter()


@router.get("/summary", response_model=AnnualSummaryResponse)
def get_annual_stats_summary(
    year: int = Query(
        default_factory=lambda: date.today().year,
        ge=2000,
        le=2100,
        description="조회할 결산 연도 (예: 2026)",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return stats_service.get_annual_summary(db, user_id=current_user.id, year=year)