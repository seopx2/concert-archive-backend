# API 엔드포인트: 공연 기록 관련

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session
from app.api.v1.deps import get_current_user
from app.core.limiter import limiter
from app.db.database import get_db
from app.models.user import User
from app.schemas.performance import (
    PerformanceCreate,
    PerformanceResponse,
    PerformanceUpdate,
    TicketParseRequest,
    TicketParseResponse,
)
from app.services import performance_service
from app.services.ticket_parser import ticket_parser

router = APIRouter()


@router.post("/", response_model=PerformanceResponse, status_code=status.HTTP_201_CREATED)
def create_performance(
    payload: PerformanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return performance_service.create_performance_log(
        db, user_id=current_user.id, data=payload
    )


@router.post("/parse-ticket", response_model=TicketParseResponse)
@limiter.limit("15/minute")
def parse_ticket_ocr_text(
    request: Request,
    payload: TicketParseRequest,
    db: Session = Depends(get_db),
):
    return ticket_parser.parse(payload.raw_text, db=db)


@router.get("/", response_model=List[PerformanceResponse])
def list_performances(
    year: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return performance_service.get_performance_logs(
        db, user_id=current_user.id, year=year
    )


@router.get("/{performance_id}", response_model=PerformanceResponse)
def get_performance(
    performance_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    log = performance_service.get_performance_log_by_id(
        db, user_id=current_user.id, performance_id=performance_id
    )
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 공연 기록을 찾을 수 없습니다.",
        )
    return log


@router.patch("/{performance_id}", response_model=PerformanceResponse)
def update_performance(
    performance_id: int,
    payload: PerformanceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    log = performance_service.update_performance_log(
        db, user_id=current_user.id, performance_id=performance_id, data=payload
    )
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 공연 기록을 찾을 수 없습니다.",
        )
    return log


@router.delete("/{performance_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_performance(
    performance_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = performance_service.delete_performance_log(
        db, user_id=current_user.id, performance_id=performance_id
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 공연 기록을 찾을 수 없습니다.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)