# 비즈니스 로직 작성

from typing import List, Optional
from sqlalchemy import extract
from sqlalchemy.orm import Session, joinedload, selectinload
from app.models.performance import ExpenseItem, PerformanceLog
from app.models.venue import Venue
from app.schemas.performance import PerformanceCreate, PerformanceUpdate


def _get_or_create_venue(db: Session, name: str, region: Optional[str]) -> Venue:
    """동일 이름의 공연장이 있으면 재사용하고, 없으면 새로 생성"""
    clean_name = name.strip()
    venue = db.query(Venue).filter(Venue.name == clean_name).first()
    if not venue:
        venue = Venue(name=clean_name, region=(region or "미지정").strip())
        db.add(venue)
        db.flush()
    return venue


def create_performance_log(
    db: Session, user_id: int, data: PerformanceCreate
) -> PerformanceLog:
    venue_id = None
    if data.venue_name and data.venue_name.strip():
        venue = _get_or_create_venue(db, data.venue_name, data.venue_region)
        venue_id = venue.id

    new_log = PerformanceLog(
        user_id=user_id,
        venue_id=venue_id,
        category=data.category,
        title=data.title,
        artist_or_work=data.artist_or_work,
        visited_date=data.visited_date,
        seat_info=data.seat_info,
        memo=data.memo,
        image_url=data.image_url,
    )
    db.add(new_log)
    db.flush()

    for exp in data.expenses:
        expense_item = ExpenseItem(
            log_id=new_log.id,
            expense_type=exp.expense_type,
            amount=exp.amount,
            description=exp.description,
        )
        db.add(expense_item)

    db.commit()
    db.refresh(new_log)
    return new_log


def get_performance_logs(
    db: Session, user_id: int, year: Optional[int] = None
) -> List[PerformanceLog]:
    query = (
        db.query(PerformanceLog)
        .options(
            joinedload(PerformanceLog.venue),
            selectinload(PerformanceLog.expenses),
        )
        .filter(PerformanceLog.user_id == user_id)
    )
    if year:
        query = query.filter(extract("year", PerformanceLog.visited_date) == year)
    return (
        query.order_by(
            PerformanceLog.visited_date.desc(), PerformanceLog.id.desc()
        ).all()
    )


def get_performance_log_by_id(
    db: Session, user_id: int, performance_id: int
) -> Optional[PerformanceLog]:
    return (
    db.query(PerformanceLog)
    .options(
        joinedload(PerformanceLog.venue),
        selectinload(PerformanceLog.expenses),
    )
    .filter(PerformanceLog.id == performance_id, PerformanceLog.user_id == user_id)
    .first()
)


def update_performance_log(
    db: Session, user_id: int, performance_id: int, data: PerformanceUpdate
) -> Optional[PerformanceLog]:
    log = get_performance_log_by_id(
        db, user_id=user_id, performance_id=performance_id
    )
    if not log:
        return None

    update_data = data.model_dump(exclude_unset=True)

    # 1. 공연장 정보 변경 처리
    if "venue_name" in update_data:
        venue_name = update_data.pop("venue_name")
        venue_region = update_data.pop("venue_region", None)
        if venue_name and venue_name.strip():
            venue = _get_or_create_venue(db, venue_name, venue_region)
            log.venue_id = venue.id
        else:
            log.venue_id = None
    else:
        update_data.pop("venue_region", None)

    # 2. 지출 내역 변경 처리 (expenses가 전달된 경우 기존 내역 교체)
    if "expenses" in update_data:
        expenses_data = update_data.pop("expenses")
        if expenses_data is not None:
            log.expenses.clear()
            db.flush()
            for exp in expenses_data:
                log.expenses.append(
                    ExpenseItem(
                        expense_type=exp["expense_type"],
                        amount=exp["amount"],
                        description=exp.get("description"),
                    )
                )

    # 3. 나머지 일반 필드 일괄 반영
    for key, value in update_data.items():
        setattr(log, key, value)

    db.commit()
    db.refresh(log)
    return log


def delete_performance_log(
    db: Session, user_id: int, performance_id: int
) -> bool:
    log = get_performance_log_by_id(
        db, user_id=user_id, performance_id=performance_id
    )
    if not log:
        return False

    db.delete(log)
    db.commit()
    return True