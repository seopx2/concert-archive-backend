# 공연 기록 & 지출 항목 테이블

from datetime import datetime
from sqlalchemy import Column, Integer, String, Date, Text, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.db.database import Base


class PerformanceLog(Base):
    __tablename__ = "performance_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    venue_id = Column(Integer, ForeignKey("venues.id"), nullable=True)

    category = Column(String(30), nullable=False)  # CONCERT, FESTIVAL, MUSICAL, EVENT
    title = Column(String(150), nullable=False)
    artist_or_work = Column(String(100), nullable=False)
    visited_date = Column(Date, nullable=False)
    seat_info = Column(String(100), nullable=True)
    memo = Column(Text, nullable=True)
    image_url = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # 연말결산(특정 유저의 연도별 공연 조회) 속도 향상을 위한 복합 인덱스
    __table_args__ = (
        Index("idx_user_visited_date", "user_id", "visited_date"),
    )

    user = relationship("User", back_populates="performances")
    venue = relationship("Venue", back_populates="performances")
    # 한 공연 기록에 티켓, 교통비, 굿즈 등 여러 지출 내역이 연결됨 (1:N)
    expenses = relationship(
        "ExpenseItem", back_populates="log", cascade="all, delete-orphan"
    )


class ExpenseItem(Base):
    __tablename__ = "expense_items"

    id = Column(Integer, primary_key=True, index=True)
    log_id = Column(
        Integer, ForeignKey("performance_logs.id", ondelete="CASCADE"), nullable=False
    )
    expense_type = Column(String(30), nullable=False)  # TICKET, TRANSPORT, GOODS, CAFE_FOOD, ETC
    amount = Column(Integer, nullable=False)
    description = Column(String(100), nullable=True)

    log = relationship("PerformanceLog", back_populates="expenses")