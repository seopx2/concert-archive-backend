# 데이터 검증 스키마 작성

from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, computed_field


# --- 지출 항목 스키마 ---
class ExpenseItemCreate(BaseModel):
    expense_type: str = Field(..., min_length=1, max_length=30)
    amount: int = Field(..., ge=0, le=100_000_000)  # 0원 ~ 1억 원 제한
    description: Optional[str] = Field(default=None, max_length=100)


class ExpenseItemResponse(BaseModel):
    id: int
    expense_type: str
    amount: int
    description: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# --- 공연장 응답 스키마 ---
class VenueResponse(BaseModel):
    id: int
    name: str
    region: str

    model_config = ConfigDict(from_attributes=True)


# --- 공연 기록 생성 스키마 ---
class PerformanceCreate(BaseModel):
    category: str = Field(..., min_length=1, max_length=30)
    title: str = Field(..., min_length=1, max_length=150)
    artist_or_work: Optional[str] = Field(default=None, max_length=100)
    visited_date: date
    seat_info: Optional[str] = Field(default=None, max_length=100)
    memo: Optional[str] = Field(default=None, max_length=2000)
    image_url: Optional[str] = Field(default=None, max_length=500)
    venue_name: Optional[str] = Field(default=None, max_length=100)
    venue_region: Optional[str] = Field(default="서울", max_length=50)
    expenses: List[ExpenseItemCreate] = Field(default_factory=list, max_length=50)


class PerformanceResponse(BaseModel):
    id: int
    category: str
    title: str
    artist_or_work: Optional[str] = None
    visited_date: date
    seat_info: Optional[str] = None
    memo: Optional[str] = None
    image_url: Optional[str] = None
    created_at: datetime
    venue: Optional[VenueResponse] = None
    expenses: List[ExpenseItemResponse] = []

    @computed_field
    @property
    def total_expense(self) -> int:
        return sum(item.amount for item in self.expenses)

    model_config = ConfigDict(from_attributes=True)

# --- 공연 기록 수정 스키마 ---
class PerformanceUpdate(BaseModel):
    category: Optional[str] = Field(default=None, min_length=1, max_length=30)
    title: Optional[str] = Field(default=None, min_length=1, max_length=150)
    artist_or_work: Optional[str] = Field(default=None, max_length=100)
    visited_date: Optional[date] = None
    seat_info: Optional[str] = Field(default=None, max_length=100)
    memo: Optional[str] = Field(default=None, max_length=2000)
    image_url: Optional[str] = Field(default=None, max_length=500)
    venue_name: Optional[str] = Field(default=None, max_length=100)
    venue_region: Optional[str] = Field(default=None, max_length=50)
    expenses: Optional[List[ExpenseItemCreate]] = Field(default=None, max_length=50)


# --- 티켓 OCR 텍스트 파싱 요청 스키마 ---
class TicketParseRequest(BaseModel):
    raw_text: str = Field(..., min_length=1, max_length=15000)


class TicketParseResponse(BaseModel):
    category: str = "CONCERT"
    title: Optional[str] = None
    artist_or_work: Optional[str] = None
    visited_date: Optional[date] = None
    venue_name: Optional[str] = None
    venue_region: Optional[str] = None
    seat_info: Optional[str] = None
    ticket_amount: Optional[int] = None
    confidence_notes: List[str] = []