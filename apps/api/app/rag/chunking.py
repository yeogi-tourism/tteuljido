"""F-R1 관광정보 청킹 — 순수 함수. 소개문(A1 `detailCommon2.overview`)과 테마 상세
(`PLACE_THEME.detail`)를 청크로 만든다. 배치 진입점은 `app/rag/collect_chunks.py`.
서술형 필드 없는 출처(A6·A11)는 코드값을 지어내지 않고 최소 문장 하나로 그친다.
상세: docs/spec/functional-spec.md F-R1.
"""

from __future__ import annotations

import hashlib
import re
from html import unescape
from dataclasses import dataclass
from datetime import datetime
from typing import Any

__all__ = [
    "CHUNK_TARGET_MIN",
    "CHUNK_TARGET_MAX",
    "CHUNK_HARD_MAX",
    "ChunkDraft",
    "content_hash",
    "chunk_text",
    "build_overview_chunks",
    "build_theme_detail_text",
    "build_theme_chunks",
]

# F-R1 목표 크기 (`functional-spec.md` 9장 `CHUNK_SIZE_TARGET`/`MAX`).
# `config.py`에도 같은 값을 노출하지만(배치 스크립트가 오버라이드할 수 있게),
# 이 모듈은 `app.config`를 import하지 않는다 — derive.py·scoring.py와 같은 원칙:
# 순수 함수는 설정도 DB도 몰라야 단위 테스트가 아무 준비 없이 된다.
CHUNK_TARGET_MIN = 300
CHUNK_TARGET_MAX = 600
CHUNK_HARD_MAX = 800

_PARAGRAPH_SPLIT = re.compile(r"\n\s*\n+")
# 국문 문장 종결부호(. ! ? … 」』) 뒤 공백 기준. 완벽한 문장 분리기는 아니지만
# (예: "김 과장님" 같은 약어의 마침표를 오분리할 수 있음) 목적이 "문장을 안 자르는 것"
# 이지 "완벽한 형태소 분석"이 아니라서, 실패해도 결과가 조금 더 잘게 쪼개질 뿐 의미가
# 훼손되지 않는다.
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?…」』])\s+")


def content_hash(text: str) -> str:
    """F-R2(TTJ027) 증분 갱신 키. 이 세션은 컬럼만 채우고, "같으면 건너뛴다" 비교
    로직 자체는 TTJ027 몫이다 — 여기서는 해시가 결정적으로 나오는 것만 보장한다."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_text(
    text: str,
    *,
    target_min: int = CHUNK_TARGET_MIN,
    target_max: int = CHUNK_TARGET_MAX,
    hard_max: int = CHUNK_HARD_MAX,
) -> list[str]:
    """F-R1 "의미 단락 기준 분할".

    규칙:

    1. `target_min`(300자) 미만 — 분할 없이 1청크
    2. 문단(`\\n\\n`)이 하나뿐이고 `hard_max`(800자) 이하 — 그대로 1청크(강제로
       300~600에 맞추려고 자르지 않는다 — 문장 중간을 끊는 것보다 낫다)
    3. 문단이 여럿 — 문단을 최소 단위로 목표(`target_max`)까지 병합
    4. 어느 단위든 `hard_max` 초과 — 문장 경계로 추가 분할
    """
    normalized = (text or "").strip()
    if not normalized:
        return []
    if len(normalized) < target_min:
        return [normalized]

    paragraphs = [p.strip() for p in _PARAGRAPH_SPLIT.split(normalized) if p.strip()]
    if not paragraphs:
        return [normalized]

    if len(paragraphs) == 1:
        only = paragraphs[0]
        if len(only) <= hard_max:
            return [only]
        return _split_long_unit(only, target_max, hard_max)

    units: list[str] = []
    for para in paragraphs:
        if len(para) > hard_max:
            units.extend(_split_long_unit(para, target_max, hard_max))
        else:
            units.append(para)
    return _merge_units(units, target_max)


def _split_long_unit(unit: str, target_max: int, hard_max: int) -> list[str]:
    """`hard_max`를 넘는 단일 블록을 문장 경계로 쪼갠다."""
    sentences = [s.strip() for s in _SENTENCE_SPLIT.split(unit) if s.strip()]
    if len(sentences) <= 1:
        # 문장 경계를 못 찾은 경우의 최후 수단 — hard_max 단위로 강제 절단.
        # 문장 종결부호가 없어 경계를 못 찾은 경우의 폴백.
        return [unit[i : i + hard_max] for i in range(0, len(unit), hard_max)] or [unit]

    chunks: list[str] = []
    buf = ""
    for sentence in sentences:
        candidate = f"{buf} {sentence}".strip() if buf else sentence
        if len(candidate) <= target_max or not buf:
            buf = candidate
        else:
            chunks.append(buf)
            buf = sentence
    if buf:
        chunks.append(buf)
    return chunks


def _merge_units(units: list[str], target_max: int) -> list[str]:
    """문단 단위 리스트를 `target_max`까지 병합한다. 병합은 `\\n\\n`으로 이어붙여
    원래 문단 경계를 청크 안에서도 알아볼 수 있게 한다."""
    chunks: list[str] = []
    buf = ""
    for unit in units:
        candidate = f"{buf}\n\n{unit}" if buf else unit
        if len(candidate) <= target_max:
            buf = candidate
        else:
            if buf:
                chunks.append(buf)
            buf = unit
    if buf:
        chunks.append(buf)
    return chunks


@dataclass(frozen=True)
class ChunkDraft:
    """DB에 넣기 직전의 청크 1건. `PlaceChunk` ORM 모델을 몰라도 되게 분리했다
    (`derive.py`가 `MetricSnapshot`을 직접 안 만들고 계산값만 돌려주는 것과 같은 패턴 —
    `collect_chunks.py`가 이 dataclass를 받아 upsert 한다)."""

    chunk_type: str  # "overview" | "theme"
    theme: str | None  # chunk_type == "theme" 일 때만 값이 있다 (무장애|캠핑|걷기|웰니스|반려동물)
    chunk_index: int  # 같은 (place, chunk_type, theme, source_api) 안의 순번(0부터)
    content: str
    content_hash: str
    lang: str
    source_api: str  # `ApiFetchLog.source_api` 와 같은 표기 ("A1:detailCommon2")
    fetched_at: datetime


def build_overview_chunks(
    overview: str,
    *,
    fetched_at: datetime,
    lang: str = "ko",
    source_api: str = "A1:detailCommon2",
) -> list[ChunkDraft]:
    """장소 소개문(A1 `detailCommon2.overview`) → 청크 목록. 빈 소개문이면 빈 리스트
    (완료 조건은 "원본 복원 가능"이지 "모든 장소가 청크를 가진다"가 아니다 — 소개문이
    없는 장소를 빈 텍스트로 채우면 지어낸 콘텐츠가 된다)."""
    pieces = chunk_text(overview)
    return [
        ChunkDraft(
            chunk_type="overview",
            theme=None,
            chunk_index=i,
            content=piece,
            content_hash=content_hash(piece),
            lang=lang,
            source_api=source_api,
            fetched_at=fetched_at,
        )
        for i, piece in enumerate(pieces)
    ]


# 테마 상세정보의 서술형 필드. 값이 순수 코드·주소·이미지URL 뿐인 필드는 넣지 않는다
# — 이미 구조화 데이터로 남아 있어 텍스트로 풀어써도 검색에 새 정보를 주지 않는다.
_THEME_NARRATIVE_FIELDS: dict[str, list[tuple[str, str]]] = {
    "A7": [
        ("lineIntro", ""),
        ("induty", "캠핑장 형태"),
        ("sbrsCl", "편의시설"),
        ("animalCmgCl", "반려동물 동반"),
        ("themaEnvrnCl", "추천 시기·테마"),
        ("operPdCl", "운영 기간"),
        ("operDeCl", "운영 요일"),
        ("manageSttus", "운영 상태"),
    ],
    # A6·A16 은 목록 응답에 서술 필드가 없다 — `places/collect_theme_details.py` 가 상세 API
    # (`detailWithTour2`·`detailPetTour2`)로 받아 `PLACE_THEME.detail` 에 채운 값을 쓴다.
    "A6": [
        ("parking", "주차"),
        ("route", "출입 경로"),
        ("wheelchair", "휠체어"),
        ("elevator", "엘리베이터"),
        ("restroom", "화장실"),
        ("exit", "출입구"),
        ("publictransport", "대중교통"),
        ("ticketoffice", "매표소"),
        ("helpdog", "보조견"),
        ("guidehuman", "안내 인력"),
        ("braileblock", "점자블록"),
        ("audioguide", "오디오 안내"),
        ("signguide", "수화 안내"),
        ("stroller", "유모차"),
        ("lactationroom", "수유실"),
        ("handicapetc", "지체장애 기타"),
        ("blindhandicapetc", "시각장애 기타"),
        ("hearinghandicapetc", "청각장애 기타"),
        ("infantsfamilyetc", "영유아 가족 기타"),
    ],
    "A16": [
        ("acmpyPsblCpam", "동반 가능 범위"),
        ("acmpyTypeCd", "동반 구분"),
        ("acmpyNeedMtr", "필요 준비물"),
        ("relaPosesFclty", "반려동물 시설"),
        ("relaFrnshPrdlst", "비치 품목"),
        ("relaRntlPrdlst", "대여 품목"),
        ("relaPurcPrdlst", "구매 품목"),
        ("etcAcmpyInfo", "기타 안내"),
    ],
    "A8": [
        ("crsSummary", ""),
        ("crsDstnc", "코스 거리"),
        ("crsTotlRqrmHour", "소요 시간"),
        ("crsLevel", "난이도"),
    ],
}
# 각 출처에서 "본문 소개글"에 해당하는 필드(있으면 맨 앞에, 라벨 없이 문장 그대로 둔다)
_THEME_LEAD_FIELD: dict[str, str] = {"A7": "lineIntro", "A8": "crsSummary"}


_TAG = re.compile(r"<[^>]+>")
_SPACES = re.compile(r"\s+")


def _clean_value(value: Any) -> str:
    """공공API 상세 값의 `<br />`·HTML 엔티티·겹친 공백을 걷어 읽을 수 있는 한 줄로 만든다."""
    text = _TAG.sub(" ", unescape(str(value)))
    return _SPACES.sub(" ", text).strip()


def build_theme_detail_text(
    *,
    source_api: str,
    theme: str,
    sub_theme_name: str | None,
    detail: dict[str, Any] | None,
) -> str:
    """`PLACE_THEME` 1행 → 자연어 문장. A11 은 서술형 필드가 없어 테마·하위테마 사실만 담은
    최소 문장 하나로 그친다. A6·A16 은 상세 API 로 받은 필드가 있으면 테마 문장 뒤에 이어 붙이고
    (없으면 최소 문장), A7·A8 은 원문 필드를 재작성 없이 그대로 옮긴다(그래야 F-R1 "원본 복원"이 성립한다)."""
    detail = detail or {}
    fields = _THEME_NARRATIVE_FIELDS.get(source_api, [])
    parts: list[str] = []

    lead_key = _THEME_LEAD_FIELD.get(source_api)
    if lead_key:
        lead = str(detail.get(lead_key) or "").strip()
        if lead:
            parts.append(lead if lead.endswith((".", "다")) else f"{lead}.")

    for key, label in fields:
        if key == lead_key:
            continue
        value = _clean_value(detail.get(key) or "")
        if not value:
            continue
        parts.append(f"{label}: {value}." if label else f"{value}.")

    subtheme = f" ({sub_theme_name})" if sub_theme_name else ""
    tag = f"이 장소는 '{theme}' 테마{subtheme}로 소개된 장소다."
    if not parts:
        parts.append(tag)
    elif source_api in ("A6", "A16"):
        parts.insert(0, tag)  # 상세 조건 앞에 테마 이름을 남겨 검색이 테마로도 잡히게 한다

    return " ".join(parts)


def build_theme_chunks(
    *,
    source_api: str,
    api_operation: str,
    theme: str,
    sub_theme_name: str | None,
    detail: dict[str, Any] | None,
    fetched_at: datetime,
    lang: str = "ko",
) -> list[ChunkDraft]:
    """테마 상세정보 1행(`PLACE_THEME`) → 청크 목록. 결과가 짧아 거의 항상 1건이지만
    `chunk_text()`를 그대로 통과시켜 소개문과 같은 규칙을 쓴다.

    Args:
        api_operation: `ApiFetchLog.source_api` 표기(`f"{ApiCode}:{operation}"`).
            호출부(`collect_chunks.py`)가 넘긴다 — 예: `"A7:basedList"`.
    """
    text = build_theme_detail_text(
        source_api=source_api, theme=theme, sub_theme_name=sub_theme_name, detail=detail,
    )
    pieces = chunk_text(text)
    return [
        ChunkDraft(
            chunk_type="theme",
            theme=theme,
            chunk_index=i,
            content=piece,
            content_hash=content_hash(piece),
            lang=lang,
            source_api=api_operation,
            fetched_at=fetched_at,
        )
        for i, piece in enumerate(pieces)
    ]
