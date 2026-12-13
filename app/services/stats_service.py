# 통계 관련 서비스 로직
# 지출 내역 테이블을 한 번에 조인해서 관람 횟수까지 같이 세면, 지출 항목이 3개인 공연 1건이 관람 횟수 3회로 뻥튀기되는 문제가 생기는데 이를 막기 위해 관람 횟수 집계/지출 합계 쿼리를 분리함.

from datetime import date
from sqlalchemy import desc, extract, func
from sqlalchemy.orm import Session
from app.models.performance import ExpenseItem, PerformanceLog
from app.models.venue import Venue
from app.schemas.stats import (
    AnnualSummaryResponse,
    ArtistStat,
    MonthlyStat,
    VenueStat,
)


def get_annual_summary(
    db: Session, user_id: int, year: int
) -> AnnualSummaryResponse:
    start_date = date(year, 1, 1)
    end_date = date(year, 12, 31)

    base_log_filter = (
        PerformanceLog.user_id == user_id,
        PerformanceLog.visited_date >= start_date,
        PerformanceLog.visited_date <= end_date,
    )

    # 1. 연간 총 관람/활동 횟수
    total_count = (
        db.query(func.count(PerformanceLog.id))
        .filter(*base_log_filter)
        .scalar()
        or 0
    )

    # 2. 연간 총 지출 금액
    total_amount = (
        db.query(func.coalesce(func.sum(ExpenseItem.amount), 0))
        .join(PerformanceLog, ExpenseItem.log_id == PerformanceLog.id)
        .filter(*base_log_filter)
        .scalar()
        or 0
    )

    # 3. 지출 항목별 합계
    by_expense_type: dict[str, int] = {
        "TICKET": 0,
        "TRANSPORT": 0,
        "GOODS": 0,
        "CAFE_FOOD": 0,
        "ETC": 0,
    }
    expense_rows = (
        db.query(
            ExpenseItem.expense_type,
            func.coalesce(func.sum(ExpenseItem.amount), 0).label("total"),
        )
        .join(PerformanceLog, ExpenseItem.log_id == PerformanceLog.id)
        .filter(*base_log_filter)
        .group_by(ExpenseItem.expense_type)
        .all()
    )
    for row in expense_rows:
        by_expense_type[row.expense_type] = int(row.total)

    # 4. 1월~12월 월별 관람 횟수 및 지출 추이
    monthly_counts = {m: 0 for m in range(1, 13)}
    month_count_rows = (
        db.query(
            extract("month", PerformanceLog.visited_date).label("month"),
            func.count(PerformanceLog.id).label("cnt"),
        )
        .filter(*base_log_filter)
        .group_by("month")
        .all()
    )
    for row in month_count_rows:
        monthly_counts[int(row.month)] = int(row.cnt)

    monthly_amounts = {m: 0 for m in range(1, 13)}
    month_amount_rows = (
        db.query(
            extract("month", PerformanceLog.visited_date).label("month"),
            func.coalesce(func.sum(ExpenseItem.amount), 0).label("total"),
        )
        .join(PerformanceLog, ExpenseItem.log_id == PerformanceLog.id)
        .filter(*base_log_filter)
        .group_by("month")
        .all()
    )
    for row in month_amount_rows:
        monthly_amounts[int(row.month)] = int(row.total)

    by_month = [
        MonthlyStat(
            month=m,
            count=monthly_counts[m],
            amount=monthly_amounts[m],
        )
        for m in range(1, 13)
    ]

    # 5. 최다 방문 공연장 TOP 3
    venue_rows = (
        db.query(
            Venue.id,
            Venue.name,
            Venue.region,
            func.count(PerformanceLog.id).label("visit_count"),
        )
        .join(PerformanceLog, PerformanceLog.venue_id == Venue.id)
        .filter(*base_log_filter)
        .group_by(Venue.id, Venue.name, Venue.region)
        .order_by(desc("visit_count"), Venue.name.asc())
        .limit(3)
        .all()
    )
    top_venues = [
        VenueStat(
            venue_id=row.id,
            name=row.name,
            region=row.region,
            count=int(row.visit_count),
        )
        for row in venue_rows
    ]

    # 6. 최다 관람 아티스트/작품 TOP 3 (미입력 기록 제외)
    artist_rows = (
        db.query(
            PerformanceLog.artist_or_work,
            func.count(PerformanceLog.id).label("watch_count"),
        )
        .filter(
            *base_log_filter,
            PerformanceLog.artist_or_work.isnot(None),
            PerformanceLog.artist_or_work != "",
        )
        .group_by(PerformanceLog.artist_or_work)
        .order_by(desc("watch_count"), PerformanceLog.artist_or_work.asc())
        .limit(3)
        .all()
    )
    top_artists = [
        ArtistStat(
            artist_or_work=row.artist_or_work,
            count=int(row.watch_count),
        )
        for row in artist_rows
    ]

    return AnnualSummaryResponse(
        year=year,
        total_count=int(total_count),
        total_amount=int(total_amount),
        by_expense_type=by_expense_type,
        by_month=by_month,
        top_venues=top_venues,
        top_artists=top_artists,
    )