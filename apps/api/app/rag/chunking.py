"""TTJ026 — 관광정보 청킹 (`functional-spec.md` F-R1). 순수 함수만 담는다 — DB 세션도,
`PlaceChunk` ORM 모델도 모른다(`app/metrics/derive.py`·`app/opportunities/scoring.py`와
같은 원칙 — 계산과 저장을 분리해야 단위 테스트가 DB 없이 된다).

배치 진입점은 `app/rag/collect_chunks.py`.

**판단 1 — 청킹 입력이 실제로 뭔지 (실측, 2026-09-01).**

`PLACE`(A1 `areaBasedList2`)엔 소개문이 없다. `Place` 모델 docstring이 이미 그렇게
적어 뒀다 — "개요·이용시간 같은 상세는 `detailCommon2`/`detailIntro2` 몫"이고,
`collect_places.py`는 `areaBasedList2`만 부른다(`detailCommon2`는 `API_REGISTRY`에
등록만 돼 있고 한 번도 호출된 적이 없다 — `API_FETCH_LOG`에 `A1:detailCommon2` 행이
이 세션 이전엔 0건). 그래서 **TTJ026이 `detailCommon2`를 실제로 처음 호출한다**
(`collect_chunks.py`). 실측 결과(춘천·곡성 표본 16곳): `overview`는 대부분
121~596자의 단일 블록이고, 문단 구분(`\n\n`)이 있는 항목은 소수(예: 남이섬)다 —
`chunk_text()`의 분기 우선순위(문단 없으면 그대로 1청크)가 이 분포에 맞춘 것이다.

**판단 2 — "테마 상세정보"에 실제로 서술형 텍스트가 있는지 (실측).**

`PLACE_THEME.detail`을 출처별로 까 보면 절반만 서술형이다:

| 출처 | 서술형 필드 | 비고 |
|---|---|---|
| A7 캠핑 | `lineIntro`(소개문)·`sbrsCl`(편의시설)·`animalCmgCl`·`themaEnvrnCl` 등 | 가장 풍부하다 |
| A16 반려동물 | `acmpyPsblCpam`·`acmpyNeedMtr`·`etcAcmpyInfo` | 동반 조건 실질 정보 |
| A8 걷기 | `crsSummary`(코스 설명)·`crsDstnc`·`crsLevel` | 대상 지역(춘천·곡성) 실측 0건이라 이번엔 안 쓰임 |
| A6 무장애 | 없음 — 주소·이미지URL·분류코드뿐 | |
| A11 웰니스 | 없음 — 주소·이미지URL·분류코드뿐 | `sub_theme_name`(예: "힐링 명상")만 유일한 텍스트 |

A6·A11은 억지로 코드를 문장으로 풀어 쓰면(`lclsSystm3=VE030500` 같은 값을 "이 장소는
VE030500이다"로 바꾸는 식) 원본에 없는 서술을 지어내는 것과 다르지 않다 — 그래서 이
둘은 테마·하위테마 사실만 담은 최소 문장 하나로 그친다(`build_theme_detail_text`).

**추가 실측 — 실제 이 세션의 대상 지역(춘천·곡성) 데이터에서 A16·A7이 최소 문장으로
더 자주 떨어진다.** A16의 `acmpyPsblCpam`·`acmpyNeedMtr`·`etcAcmpyInfo`는 API 자체엔
있지만, `collect_themes.py::_attach_pet_detail`(장소당 1콜 추가 호출)이 **설계 결정 6에
따라 기본 비활성**이라 이 DB의 A16 75행은 전량 `sub_theme_name`이 `NULL`이다(실측
확인) — 즉 A16 청크도 지금은 항상 최소 문장이다. A7은 반대 이유다: 서술형 필드
자체는 풍부하지만 `place_id` 매칭이 이 DB엔 **0건**(춘천·곡성 A7 캠핑장 전체 중)이라
"청크를 만들 장소"가 없다(`collect_chunks.py`가 `place_id IS NOT NULL`인 테마 행만
쓴다). 그래서 이번 실행에서 실제로 만들어지는 테마 청크는 A6·A11·A16 셋 다 사실상
최소 문장이다 — 함수 자체는 A7·A8의 풍부한 필드를 지원하도록 그대로 두되(매칭이
개선되면 재실행만으로 반영된다, TTJ013과 같은 원칙), 지금 이 실행 결과를 보고
"테마 청크가 다 비슷비슷하다"고 판단하면 안 된다는 걸 여기 남긴다.
"""

from __future__ import annotations

import hashlib
import re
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

    규칙(F-R1 원문 + 실측 근거는 모듈 docstring "판단 1"):

    1. `target_min`(300자) 미만 — 분할 없이 1청크 (F-R1 "짧은 소개문은 분할 없이 1청크")
    2. 문단(`\\n\\n`)이 하나뿐이고 `hard_max`(800자) 이하 — 그대로 1청크.
       **강제로 300~600에 맞추려고 자르지 않는다** — 실측 표본 전부가 이 경우였고,
       문장 중간을 억지로 끊는 것보다 문단 하나를 통째로 두는 쪽이 "의미 단위"에 더 가깝다.
    3. 문단이 여럿 — 문단을 최소 단위로 목표(`target_max`)까지 병합
    4. 어느 단위든 `hard_max` 초과 — 문장 경계로 추가 분할(문단을 자르지 않을 수 없을 때만)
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
        # 실측 표본엔 이 분기를 타는 텍스트가 없었다(전부 마침표로 끝나는 문장들).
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


# 테마 상세정보의 서술형 필드 — `PLACE_THEME.detail` 실측(TTJ010, 이 모듈 docstring
# "판단 2") 근거로 고른 것만 담는다. 값이 순수 코드·주소·이미지URL 뿐인 필드는 넣지
# 않는다 — 그건 이미 구조화 데이터(`PLACE_THEME`의 다른 컬럼)로 남아 있어서, 텍스트로
# 다시 풀어써도 검색(F-R4)에 새 정보를 주지 않고 "복원 가능한 원문"이라는 원칙만 흐린다.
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
    "A16": [
        ("acmpyPsblCpam", "동반 가능 범위"),
        ("acmpyNeedMtr", "필요 준비물"),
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


def build_theme_detail_text(
    *,
    source_api: str,
    theme: str,
    sub_theme_name: str | None,
    detail: dict[str, Any] | None,
) -> str:
    """`PLACE_THEME` 1행 → 자연어 문장.

    **A6·A11은 서술형 필드가 없다** (모듈 docstring "판단 2") — 억지로 분류코드를
    문장으로 바꿔 쓰지 않고, 테마·하위테마 사실만 담은 최소 문장 하나로 그친다.
    A7·A8·A16은 원문 필드를 그대로 옮긴다(재작성·요약 없음 — 원문 그대로가 F-R1
    "원본 복원"의 전제이자, LLM이 아닌 템플릿이 문장을 만들 때 지켜야 할 최소 원칙).
    """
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
        value = detail.get(key)
        if not value:
            continue
        parts.append(f"{label}: {value}." if label else f"{value}.")

    if not parts:
        subtheme = f" ({sub_theme_name})" if sub_theme_name else ""
        parts.append(f"이 장소는 '{theme}' 테마{subtheme}로 소개된 장소다.")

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
    """테마 상세정보 1행(`PLACE_THEME`) → 청크 목록. 실측상 결과 텍스트가 짧아
    (A7이 가장 길어도 300자 미만) 거의 항상 1건이지만, `chunk_text()`를 그대로 통과시켜
    소개문과 같은 규칙을 쓴다 — 특수 케이스를 만들지 않는다.

    Args:
        api_operation: `ApiFetchLog.source_api` 표기(`f"{ApiCode}:{operation}"`)를
            맞추기 위한 값. 이 함수는 어느 오퍼레이션으로 받았는지 모르므로 호출부
            (`collect_chunks.py`)가 넘긴다 — 예: `"A7:basedList"`.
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
