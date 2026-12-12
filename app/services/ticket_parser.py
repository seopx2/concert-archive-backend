from abc import ABC, abstractmethod
from datetime import date
import re
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from app.core.venue_catalog import find_known_venue, normalize_ocr_venue_text
from app.models.venue import Venue
from app.schemas.performance import TicketParseResponse


class BaseTicketParser(ABC):
    @abstractmethod
    def parse(self, raw_text: str, db: Optional[Session] = None) -> TicketParseResponse:
        raise NotImplementedError


class RegexTicketParser(BaseTicketParser):
    """인터파크(NOL), 예스24, 멜론티켓, 티켓링크 OCR 텍스트 패턴 기반 파서"""

    NOISE_KEYWORDS = (
        "상세 예매 내역",
        "상세내역",
        "관람을 완료했어요",
        "MY티켓",
        "지난 관람상세내역",
        "관람내역",
        "예매내역",
        "예매정보",
        "결제내역",
        "구매 내역",
        "티켓수령 방법",
        "티켓 수령방법",
    )

    def parse(self, raw_text: str, db: Optional[Session] = None) -> TicketParseResponse:
        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
        notes: List[str] = []

        db_venues: List[Tuple[str, str]] = []
        if db is not None:
            db_venues = [(v.name, v.region) for v in db.query(Venue.name, Venue.region).all()]

        known_venue, known_region = find_known_venue(raw_text, db_venues)

        category = self._extract_category(raw_text)
        title = self._extract_title(lines)
        artist_or_work = self._extract_artist(title)
        visited_date = self._extract_visited_date(raw_text)
        venue_name = known_venue or self._extract_venue(lines, raw_text)
        venue_region = self._extract_region(raw_text, known_region)
        seat_info = self._extract_seat(lines)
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
            artist_or_work=artist_or_work,
            visited_date=visited_date,
            venue_name=venue_name,
            venue_region=venue_region,
            seat_info=seat_info,
            ticket_amount=ticket_amount,
            confidence_notes=notes,
        )

    def _is_noise_line(self, line: str) -> bool:
        compact = re.sub(r"\s+", " ", line).strip()
        if compact == "단독":
            return True
        return any(keyword in compact for keyword in self.NOISE_KEYWORDS)

    def _extract_category(self, text: str) -> str:
        upper = text.upper()
        if (
            "페스티벌" in text
            or "FESTIVAL" in upper
            or any(k in text for k in ("민트 라이프", "펜타포트", "워터밤", "러브썸", "1일권", "2일권", "양일권"))
        ):
            return "FESTIVAL"
        if "뮤지컬" in text or "연극" in text or "MUSICAL" in upper:
            return "MUSICAL"
        if "생일카페" in text or "팝업" in text:
            return "EVENT"
        return "CONCERT"

    def _extract_title(self, lines: List[str]) -> Optional[str]:
        meta_pattern = r"(?:콘서트|페스티벌|뮤지컬|연극|팬미팅)\s*(?:[^\w가-힣\s<>〈〉\[\]\(\)]|ㆍ)\s*[가-힣A-Za-z0-9]"

        # 0순위: 놀티켓 '콘서트 · 공연장' 줄 바로 위 1~2줄 결합
        for idx, line in enumerate(lines):
            if idx > 0 and re.search(meta_pattern, line):
                above_lines: List[str] = []
                for back in range(1, min(3, idx + 1)):
                    prev = lines[idx - back].strip()
                    if self._is_noise_line(prev) or re.match(r"^(?:<|\d{1,2}:\d{2})", prev):
                        break
                    above_lines.insert(0, prev)

                if above_lines:
                    return self._clean_title_noise(" ".join(above_lines))

        # 1순위: <공연명> 꺾쇠나 CONCERT/TOUR 키워드가 포함된 라인
        for idx, line in enumerate(lines):
            if self._is_noise_line(line) or re.search(meta_pattern, line):
                continue
            if re.match(r"^<\s+", line):
                continue

            if re.search(
                r"([<〈][^>〉\n]+|CONCERT|TOUR|FESTIVAL|콘서트|페스티벌|뮤지컬|팬미팅|ENCORE)",
                line,
                re.I,
            ):
                cleaned = self._clean_title_noise(line)

                if not ("<" in cleaned or "〈" in cleaned):
                    cleaned = re.sub(r"\s*[>▶]+$", "", cleaned).strip()

                if idx + 1 < len(lines):
                    next_line = lines[idx + 1].strip()
                    if (
                        ("<" in cleaned or "〈" in cleaned)
                        and not (">" in cleaned or "〉" in cleaned)
                        and len(next_line) <= 10
                        and (">" in next_line or "〉" in next_line)
                    ):
                        cleaned = f"{cleaned}{next_line}"
                    elif re.match(r"^[<〈].+[>〉]$", next_line) and len(next_line) <= 30:
                        cleaned = f"{cleaned} {next_line}"

                return re.sub(r"\s{2,}", " ", cleaned).strip()

        # 2순위: 상단 영역에서 라벨이 아닌 첫 번째 유의미한 제목 후보
        for line in lines[:8]:
            if self._is_noise_line(line) or re.search(meta_pattern, line):
                continue
            if re.match(r"^(예매|관람|좌석|취소|티켓|결제|구매|\d{1,2}:\d{2}|<)", line):
                continue
            if len(line) >= 4:
                return self._clean_title_noise(re.sub(r"\s*[>▶]+$", "", line).strip())
        return None

    def _clean_title_noise(self, raw_title: str) -> str:
        cleaned = re.sub(r"^\[단독\]\s*", "", raw_title).strip()
        cleaned = re.sub(
            r"^.+?(?=\[(?:서울|경기|인천|부산|대구|대전|광주|울산|세종|강원|충북|충남|전북|전남|경북|경남|제주)\])",
            "",
            cleaned,
        ).strip()
        cleaned = re.sub(
            r"^[^가-힣\n]{1,15}\|\s*(?:[A-Za-z0-9\W]{1,12}\s+)?(?=[가-힣]{2,})",
            "",
            cleaned,
        ).strip()
        cleaned = re.sub(r"^[A-Za-z0-9]{1,3}\s+(?=20\d{2})", "", cleaned).strip()
        return re.sub(r"\s{2,}", " ", cleaned).strip()

    def _extract_artist(self, title: Optional[str]) -> Optional[str]:
        if not title:
            return None
        candidate = re.sub(r"^\[[^\]]+\]\s*", "", title).strip()
        candidate = re.sub(r"^20\d{2}\s*", "", candidate).strip()
        match = re.match(
            r"^(.+?)\s+(?:\d+(?:st|nd|rd|th)|단독|콘서트|CONCERT|TOUR|FANMEETING|팬미팅|ENCORE|[<〈])",
            candidate,
            re.I,
        )
        if match:
            artist = match.group(1).strip()
            if 1 <= len(artist) <= 30:
                return artist
        return None

    def _extract_visited_date(self, text: str) -> Optional[date]:
        labeled = re.search(
            r"(?:관람일시|관람일|공연일시)\s*[:\-]?\s*(20\d{2})[.\-/년\s]+(\d{1,2})[.\-/월\s]+(\d{1,2})",
            text,
        )
        if labeled:
            return self._safe_date(labeled.group(1), labeled.group(2), labeled.group(3))

        all_dates: List[date] = []
        for m in re.finditer(r"(20\d{2})[.\-/](\d{1,2})[.\-/](\d{1,2})", text):
            parsed = self._safe_date(m.group(1), m.group(2), m.group(3))
            if parsed:
                all_dates.append(parsed)
        return max(all_dates) if all_dates else None

    def _extract_venue(self, lines: List[str], text: str) -> Optional[str]:
        """사전/DB에 없는 신규 공연장을 위한 폴백 추출"""
        for idx, line in enumerate(lines):
            if re.search(r"(?:다\.|요\.|합니다|됩니다)", line):
                continue
            m = re.search(
                r"(?:관람장소|공연장소|공연장|장소)(?![의에로을를이가은는])\s*[:\-\|]?\s*(.*)$",
                line,
            )
            if m:
                rest = m.group(1).strip()
                if rest:
                    return self._clean_venue(rest)
                if idx + 1 < len(lines):
                    next_line = lines[idx + 1].strip()
                    if next_line and not re.match(r"^(?:관람|예매|좌석|티켓|결제|매수|상태)", next_line):
                        return self._clean_venue(next_line)

        dot_venue = re.search(
            r"(?:콘서트|페스티벌|뮤지컬|연극|팬미팅)\s*(?:[^\w가-힣\s<>〈〉\[\]\(\)]|ㆍ)\s*([^\n]+)",
            text,
        )
        if dot_venue:
            return self._clean_venue(dot_venue.group(1))

        for line in lines:
            if len(line) > 45 or re.search(r"(?:다\.|요\.|합니다|됩니다)", line):
                continue
            if re.match(r"^(관람|공연|예매|좌석|티켓|결제|구매|취소|유의|안내|수령)", line):
                continue
            venue_match = re.search(
                r"([가-힣A-Za-z0-9\s]+?(?:홀|흘|체육관|경기장|아트센터|아트센타|극장|DOME|돔|아레나|스타디움|시어터|문화회관)(?:\s+[가-힣A-Za-z0-9]+){0,2})",
                line,
                re.I,
            )
            if venue_match:
                return self._clean_venue(venue_match.group(1))
        return None

    def _clean_venue(self, raw_venue: str) -> str:
        cleaned = re.sub(r"\s*[>▶»▷►]+$", "", raw_venue).strip()
        cleaned = re.sub(r"(?<=[가-힣])\s+[^가-힣0-9\s]{1,3}$", "", cleaned).strip()
        cleaned = re.sub(r"(?<=[가-힣])\s+[A-Za-z]{1,2}$", "", cleaned).strip()
        cleaned = re.sub(r"^[a-z0-9\W][A-Za-z0-9\W]{0,11}\s+(?=[가-힣]{2,})", "", cleaned).strip()
        cleaned = re.sub(r"^[A-Za-z0-9|!]{1,3}\s{2,}", "", cleaned).strip()
        return normalize_ocr_venue_text(re.sub(r"\s{2,}", " ", cleaned))

    def _extract_region(self, text: str, known_region: Optional[str]) -> Optional[str]:
        bracket = re.search(
            r"\[(서울|경기|인천|부산|대구|대전|광주|울산|세종|강원|충북|충남|전북|전남|경북|경남|제주)\]",
            text,
        )
        if bracket:
            return bracket.group(1)
        return known_region

    def _extract_seat(self, lines: List[str]) -> Optional[str]:
        raw_seat: Optional[str] = None

        for idx, line in enumerate(lines):
            m = re.match(r"^(?:좌석정보|좌석위치|좌석(?:\(\d+\))?)\s*[:\-]?\s*(.*)$", line)
            if m:
                rest = m.group(1).strip()
                if rest and rest != "좌석위치":
                    raw_seat = rest
                    break
                for next_idx in range(idx + 1, min(idx + 3, len(lines))):
                    candidate = lines[next_idx].strip()
                    if candidate and candidate != "좌석위치":
                        raw_seat = candidate
                        break
                if raw_seat:
                    break

        if not raw_seat:
            for line in lines:
                if re.match(r"^(예매|입금|계좌|취소|티켓)", line):
                    continue
                if re.search(
                    r"(스탠딩|FLOOR|6000|플로어|[A-Z0-9]+구역|\d+층\s*[A-Z0-9]+구역|\d+열\s*\d+번)",
                    line,
                    re.I,
                ):
                    raw_seat = line
                    break

        return self._normalize_seat(raw_seat) if raw_seat else None

    def _normalize_seat(self, seat: str) -> str:
        fixed = re.sub(r"^[\-\|\[\]_=\s]+", "", seat)
        fixed = re.sub(r"^RM(?=\s*\d+층)", "R석", fixed)
        fixed = re.sub(r"\b(?:6000|FL00R)\b", "FLOOR", fixed, flags=re.I)
        fixed = re.sub(r"(FLOOR\s+[A-Z])T\b", r"\1구역", fixed)
        return fixed.strip()

    def _extract_amount(self, text: str) -> Optional[int]:
        total_match = re.search(
            r"(?:총\s*결제금액|총결제금액|결제금액|구매금액|최종결제금액|제금액)\s*[:\-]?\s*([0-9,]+)\s*원",
            text,
        )
        if total_match:
            return int(total_match.group(1).replace(",", ""))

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