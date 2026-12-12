# 데이터 검증 스키마 작성

from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, computed_field


# --- 지출 항목 스키마 ---
class ExpenseItemCreate(BaseModel):
    expense_type: str  # TICKET, TRANSPORT, GOODS, CAFE_FOOD, ETC
    amount: int
    description: Optional[str] = None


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


# --- 공연 기록 요청/응답 스키마 ---
class PerformanceCreate(BaseModel):
    category: str  # CONCERT, FESTIVAL, MUSICAL, EVENT
    title: str
    artist_or_work: Optional[str] = None
    visited_date: date
    seat_info: Optional[str] = None
    memo: Optional[str] = None
    image_url: Optional[str] = None
    venue_name: Optional[str] = None
    venue_region: Optional[str] = "서울"
    expenses: List[ExpenseItemCreate] = []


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

class PerformanceUpdate(BaseModel):
    category: Optional[str] = None
    title: Optional[str] = None
    artist_or_work: Optional[str] = None
    visited_date: Optional[date] = None
    seat_info: Optional[str] = None
    memo: Optional[str] = None
    image_url: Optional[str] = None
    venue_name: Optional[str] = None
    venue_region: Optional[str] = None
    expenses: Optional[List[ExpenseItemCreate]] = None

# --- 티켓 OCR 텍스트 파싱 요청/응답 스키마 ---
class TicketParseRequest(BaseModel):
    raw_text: str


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