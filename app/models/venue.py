# 공연장 테이블

from sqlalchemy import Column, Integer, String, Numeric
from sqlalchemy.orm import relationship
from app.db.database import Base


class Venue(Base):
    __tablename__ = "venues"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    region = Column(String(50), nullable=False)  # 예: 서울, 경기, 부산
    address = Column(String(255), nullable=True)
    latitude = Column(Numeric(10, 7), nullable=True)
    longitude = Column(Numeric(10, 7), nullable=True)

    # 하나의 공연장에서 여러 공연 기록이 연결됨 (1:N)
    performances = relationship("PerformanceLog", back_populates="venue")