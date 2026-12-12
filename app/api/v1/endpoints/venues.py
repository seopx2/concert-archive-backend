from typing import Dict, List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.venue_catalog import VENUE_REGION_MAP
from app.db.database import get_db
from app.models.venue import Venue

router = APIRouter()

REGION_PRIORITY = {
    "서울": 0,
    "경기": 1,
    "인천": 2,
    "부산": 3,
    "대구": 4,
    "경북": 5,
    "대전": 6,
    "광주": 7,
    "울산": 8,
    "세종": 9,
    "강원": 10,
    "충북": 11,
    "충남": 12,
    "전북": 13,
    "전남": 14,
    "경남": 15,
    "제주": 16,
}

INVALID_VENUE_NAMES = {"string", "none", "null", "미지정", "test"}


class VenueOption(BaseModel):
    name: str
    region: str


@router.get("/", response_model=List[VenueOption])
def list_venues(
    q: Optional[str] = None,
    db: Session = Depends(get_db),
):
    merged: Dict[str, str] = dict(VENUE_REGION_MAP)

    # DB에 저장된 공연장 병합 (Swagger 테스트 더미 'string' 등은 제외)
    for v in db.query(Venue.name, Venue.region).all():
        clean_name = (v.name or "").strip()
        if not clean_name or clean_name.lower() in INVALID_VENUE_NAMES:
            continue
        if clean_name not in merged:
            merged[clean_name] = v.region if v.region and v.region != "string" else "기타"

    items = [VenueOption(name=name, region=region) for name, region in merged.items()]

    if q and q.strip():
        keyword = q.strip().lower().replace(" ", "")
        items = [
            item
            for item in items
            if keyword in item.name.lower().replace(" ", "")
        ]

    # 1순위: 서울 -> 수도권 -> 광역시/도 순, 2순위: 공연장 이름순
    return sorted(
        items,
        key=lambda x: (REGION_PRIORITY.get(x.region, 99), x.name),
    )