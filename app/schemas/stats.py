from typing import Dict, List
from pydantic import BaseModel

# 월별 추이
class MonthlyStat(BaseModel):
    month: int
    count: int
    amount: int

# 공연장별 통계
class VenueStat(BaseModel):
    venue_id: int
    name: str
    region: str
    count: int

# 아티스트별 통계
class ArtistStat(BaseModel):
    artist_or_work: str
    count: int

# 연간 공연 기록 통계 응답 스키마
class AnnualSummaryResponse(BaseModel):
    year: int
    total_count: int
    total_amount: int
    by_expense_type: Dict[str, int]
    by_month: List[MonthlyStat]
    top_venues: List[VenueStat]
    top_artists: List[ArtistStat]