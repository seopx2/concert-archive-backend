from abc import ABC, abstractmethod
from datetime import date
import re
from typing import List, Optional
from app.schemas.performance import TicketParseResponse

# 나중에 무료 LLM API 파서로 교체하고 싶을 때 여기만 수정하면 됨
class BaseTicketParser(ABC):
    @abstractmethod
    def parse(self, raw_text: str) -> TicketParseResponse:
        raise NotImplementedError


class RegexTicketParser(BaseTicketParser):
    """인터파크(NOL), 예스24, 멜론티켓 OCR 텍스트 패턴 기반 파서"""

    SEOUL_VENUE_KEYWORDS = (
        "KSPO",
        "올림픽공원",
        "화정체육관",
        "고척",
        "잠실",
        "블루스퀘어",
        "샤롯데",
        "충무아트",
        "예술의전당",
        "세종문화회관",
        "장충체육관",
        "핸드볼경기장",
        "올림픽홀",
        "예스24라이브홀",
    )

    NOISE_LINES = {
        "상세 예매 내역",
        "관람을 완료했어요",
        "MY티켓",
        "지난 관람상세내역",
        "관람내역",
        "예매내역",
        "단독",
        "결제내역",
        "구매 내역",
        "티켓수령 방법",
    }

    def parse(self, raw_text: str) -> TicketParseResponse:
        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
        notes: List[str] = []

        category = self._extract_category(raw_text)
        title = self._extract_title(lines)
        visited_date = self._extract_visited_date(raw_text)
        venue_name = self._extract_venue(lines, raw_text)
        venue_region = self._extract_region(raw_text, venue_name)
        seat_info = self._extract_seat(lines, raw_text)
        ticket_amount = self._extract_amount(raw_text)

        if not title:
            notes.append("공연명을 정확히 찾지 못했습니다. 직접 확인해 주세요.")
        if not visited_date:
            notes.append("관람일자를 인식하지 못했습니다. 날짜를 선택해 주세요.")
        if not venue_name:
            notes.append("공연장명을 찾지 못했습니다. 직접 입력해 주세요.")
        if ticket_amount is None:
            notes.append("결제 금액이 화면에 없거나 인식되지 않았습니다. 직접 입력해 주세요.")
        if not notes:
            notes.append("OCR 초안이 채워졌습니다. 오인식된 글자가 없는지 확인 후 저장해 주세요.")

        return TicketParseResponse(
            category=category,
            title=title,
            artist_or_work=None,
            visited_date=visited_date,
            venue_name=venue_name,
            venue_region=venue_region,
            seat_info=seat_info,
            ticket_amount=ticket_amount,
            confidence_notes=notes,
        )

    def _extract_category(self, text: str) -> str:
        upper = text.upper()
        if "페스티벌" in text or "FESTIVAL" in upper:
            return "FESTIVAL"
        if "뮤지컬" in text or "연극" in text or "MUSICAL" in upper:
            return "MUSICAL"
        if "생일카페" in text or "팝업" in text:
            return "EVENT"
        return "CONCERT"

    def _extract_title(self, lines: List[str]) -> Optional[str]:
        # 1순위: <공연명> 꺾쇠나 CONCERT/TOUR 키워드가 포함된 라인
        for idx, line in enumerate(lines):
            if any(noise in line for noise in self.NOISE_LINES) and len(line) < 15:
                continue
            if re.search(r"(<|>|〈|〉|CONCERT|TOUR|FESTIVAL|콘서트|페스티벌|뮤지컬|팬미팅|ENCORE)", line, re.I):
                cleaned = re.sub(r"^\[단독\]\s*", "", line)
                
                if not ("<" in cleaned or "〈" in cleaned):
                    cleaned = re.sub(r"\s*[>…]+$", "", cleaned).strip()
                
                if "<" in cleaned and ">" not in cleaned and idx + 1 < len(lines):
                    next_line = lines[idx + 1].strip()
                    if len(next_line) <= 6 and ">" in next_line:
                        cleaned = f"{cleaned}{next_line}"
                return cleaned

        # 2순위: 상단 영역에서 라벨이 아닌 첫 번째 유의미한 제목 후보
        for line in lines[:8]:
            if any(noise in line for noise in self.NOISE_LINES):
                continue
            if re.match(r"^(예매|관람|좌석|취소|티켓|결제|구매|\d{1,2}:\d{2})", line):
                continue
            if len(line) >= 4:
                return re.sub(r"\s*[>…]+$", "", line).strip()
        return None

    def _extract_visited_date(self, text: str) -> Optional[date]:
        # 1순위: 관람일시 / 관람일 라벨 바로 뒤 날짜 (예매일·취소기한과 구분)
        labeled = re.search(
            r"(?:관람일시|관람일|공연일시)\s*[:\-]?\s*(20\d{2})[.\-/년\s]+(\d{1,2})[.\-/월\s]+(\d{1,2})",
            text,
        )
        if labeled:
            return self._safe_date(labeled.group(1), labeled.group(2), labeled.group(3))

        # 2순위: 라벨 OCR이 깨진 경우 문서 내 모든 날짜 중 가장 늦은 날짜(관람일) 선택
        all_dates: List[date] = []
        for m in re.finditer(r"(20\d{2})[.\-/](\d{1,2})[.\-/](\d{1,2})", text):
            parsed = self._safe_date(m.group(1), m.group(2), m.group(3))
            if parsed:
                all_dates.append(parsed)
        return max(all_dates) if all_dates else None

    def _extract_venue(self, lines: List[str], text: str) -> Optional[str]:
        # 1순위: 관람장소 / 공연장소 라벨 (인터파크, 멜론티켓)
        labeled = re.search(r"(?:관람장소|공연장소|장소)\s*[:\-]?\s*([^\n]+)", text)
        if labeled:
            return re.sub(r"\s*[>▶]+$", "", labeled.group(1)).strip()

        # 2순위: '콘서트 · KSPO DOME' 패턴 (인터파크 상단 카드)
        dot_venue = re.search(r"(?:콘서트|페스티벌|뮤지컬|연극)\s*[·•・\-]\s*([^\n]+)", text)
        if dot_venue:
            return re.sub(r"\s*[>▶]+$", "", dot_venue.group(1)).strip()

        # 3순위: 공연장 접미사로 끝나는 단독 줄 (예스24: 영남대학교 천마아트센터 그랜드홀)
        for line in lines[:10]:
            if re.search(
                r"(홀|체육관|경기장|아트센터|극장|DOME|돔|아레나|스타디움|시어터|문화회관)\s*[>▶]?$",
                line,
                re.I,
            ):
                if not re.match(r"^(관람|공연|예매|좌석)", line):
                    return re.sub(r"\s*[>▶]+$", "", line).strip()
        return None

    def _extract_region(self, text: str, venue_name: Optional[str]) -> Optional[str]:
        # 1순위: 제목 앞 [대구], [부산] 등 지역 말머리
        bracket = re.search(
            r"\[(서울|경기|인천|부산|대구|대전|광주|울산|세종|강원|충북|충남|전북|전남|경북|경남|제주)\]",
            text,
        )
        if bracket:
            return bracket.group(1)

        # 2순위: 공연장명 키워드 기반 추정
        target = f"{venue_name or ''} {text}"
        if any(keyword.lower() in target.lower() for keyword in self.SEOUL_VENUE_KEYWORDS):
            return "서울"
        if "영남대학교" in target:
            return "경북"
        return None

    def _extract_seat(self, lines: List[str], text: str) -> Optional[str]:
        # 1순위: 좌석정보 / 좌석 라벨
        for idx, line in enumerate(lines):
            m = re.match(r"^(?:좌석정보|좌석위치|좌석(?:\(\d+\))?)\s*[:\-]?\s*(.*)$", line)
            if m:
                rest = m.group(1).strip()
                # 예스24처럼 '좌석(1)' 다음 줄에 '좌석위치' 버튼 텍스트가 먼저 오는 경우 건너뛰기
                if rest and rest != "좌석위치":
                    return rest
                for next_idx in range(idx + 1, min(idx + 3, len(lines))):
                    candidate = lines[next_idx].strip()
                    if candidate and candidate != "좌석위치":
                        return candidate

        # 2순위: 좌석 패턴이 직접 포함된 줄 (스탠딩석 FLOOR..., R석 1층 E구역03열 002번)
        for line in lines:
            if re.match(r"^(예매|입금|계좌|취소|티켓)", line):
                continue
            if re.search(
                r"(스탠딩|FLOOR|플로어|[A-Z0-9]+구역|\d+층\s*[A-Z0-9]+구역|\d+열\s*\d+번)",
                line,
                re.I,
            ):
                return line
        return None

    def _extract_amount(self, text: str) -> Optional[int]:
        # 1순위: 실제 결제 총액 (총결제금액, 구매금액 - 아이콘으로 '총결'이 잘린 '제금액'도 대응)
        total_match = re.search(
            r"(?:총\s*결제금액|총결제금액|결제금액|구매금액|최종결제금액|제금액)\s*[:\-]?\s*([0-9,]+)\s*원",
            text,
        )
        if total_match:
            return int(total_match.group(1).replace(",", ""))

        # 2순위: 티켓 기본 금액
        ticket_match = re.search(r"(?:티켓금액|티켓가격)\s*[:\-]?\s*([0-9,]+)\s*원", text)
        if ticket_match:
            return int(ticket_match.group(1).replace(",", ""))

        return None

    def _safe_date(self, y: str, m: str, d: str) -> Optional[date]:
        try:
            return date(int(y), int(m), int(d))
        except ValueError:
            return None


ticket_parser = RegexTicketParser()