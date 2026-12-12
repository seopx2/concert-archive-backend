import re
from typing import Dict, Iterable, Optional, Tuple

# 전국 주요 공연장 -> 시/도 행정구역 마스터 사전
VENUE_REGION_MAP: Dict[str, str] = {
    # 서울
    "KSPO DOME": "서울",
    "올림픽공원 올림픽홀": "서울",
    "SK올림픽핸드볼경기장": "서울",
    "고려대학교 화정체육관": "서울",
    "경희대학교 평화의전당": "서울",
    "고척스카이돔": "서울",
    "잠실실내체육관": "서울",
    "잠실종합운동장 주경기장": "서울",
    "블루스퀘어 신한카드홀": "서울",
    "블루스퀘어": "서울",
    "샤롯데씨어터": "서울",
    "충무아트센터": "서울",
    "예술의전당": "서울",
    "세종문화회관": "서울",
    "장충체육관": "서울",
    "예스24라이브홀": "서울",
    "문화비축기지": "서울",
    "난지한강공원": "서울",
    "88잔디마당": "서울",
    "코엑스 신한카드 아티움": "서울",
    "명화라이브홀": "서울",
    "무신사 개러지": "서울",

    # 경기 / 인천
    "인스파이어 아레나": "인천",
    "송도컨벤시아": "인천",
    "인천문학경기장": "인천",
    "고양종합운동장": "경기",
    "킨텍스": "경기",
    "수원실내체육관": "경기",
    "성남아트센터": "경기",

    # 대구 / 경북
    "영남대학교 천마아트센터 그랜드홀": "경북",
    "영남대학교 천마아트센터": "경북",
    "엑스코": "대구",
    "EXCO": "대구",
    "수성아트피아": "대구",
    "대구콘서트하우스": "대구",
    "계명아트센터": "대구",

    # 부산 / 울산 / 경남
    "벡스코": "부산",
    "BEXCO": "부산",
    "사직실내체육관": "부산",
    "KBS부산홀": "부산",
    "부산시민회관": "부산",
    "드림씨어터": "부산",
    "울산KBS홀": "울산",
    "창원컨벤션센터": "경남",

    # 대전 / 충청
    "대전컨벤션센터": "대전",
    "충남대학교 정심화홀": "대전",
    "청주예술의전당": "충북",

    # 광주 / 전라
    "김대중컨벤션센터": "광주",
    "광주여자대학교 유니버시아드체육관": "광주",
    "전북대학교 삼성문화회관": "전북",
    
    # 강원 / 제주
    "강릉아트센터": "강원",
    "제주국제컨벤션센터": "제주",
}

# Tesseract OCR에서 자주 깨지는 공연장 오타 보정
OCR_VENUE_REPLACEMENTS: Tuple[Tuple[str, str], ...] = (
    ("아트센타", "아트센터"),
    ("화정체욱관", "화정체육관"),
    ("그랜드흘", "그랜드홀"),
    ("올림픽흘", "올림픽홀"),
    ("라이브흘", "라이브홀"),
)


def normalize_ocr_venue_text(text: str) -> str:
    normalized = text
    for wrong, right in OCR_VENUE_REPLACEMENTS:
        normalized = normalized.replace(wrong, right)
    return normalized


def find_known_venue(
    raw_text: str,
    db_venues: Optional[Iterable[Tuple[str, str]]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """
    마스터 사전 + DB에 저장된 공연장 목록을 길이순으로 대조해
    (정규화된 공연장명, 지역)을 반환.
    """
    merged: Dict[str, str] = dict(VENUE_REGION_MAP)
    if db_venues:
        for name, region in db_venues:
            if name and name not in merged:
                merged[name] = region

    normalized_text = normalize_ocr_venue_text(raw_text)
    compact_text = re.sub(r"\s+", " ", normalized_text)

    # 긴 이름('영남대학교 천마아트센터 그랜드홀')이 짧은 이름('영남대학교 천마아트센터')보다 먼저 매칭되도록 정렬
    for venue_name, region in sorted(merged.items(), key=lambda x: len(x[0]), reverse=True):
        if venue_name.lower() in compact_text.lower():
            return venue_name, region

    return None, None