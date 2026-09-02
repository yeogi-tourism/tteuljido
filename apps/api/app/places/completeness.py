"""`PLACE.data_completeness` 산출 (TTJ030 신설, F-R5 · `test-plan.md` T-U-06).

**이 컬럼은 2026-08-18 부터 존재했지만 값을 쓰는 코드가 한 곳도 없었다** — 435행
전량 `NULL` 이었다(실측 2026-09-02). 주석엔 `# TTJ014` 라고 적혀 있지만 그 세션은
결측 지표(`METRIC_SNAPSHOT`)를 다뤘을 뿐 이 컬럼을 채우지 않았고, T-U-06("필드 절반
누락 응답 → 0.5 근사")이 기대하는 계산식도 정의된 적이 없다. F-R5 가 이 값을 가중합
입력(0.15)으로, F-P5(팀원2 «데이터 충족도» 축)가 `EvidencePlace.dataCompleteness`
로 요구하므로 **이번 세션이 계산식을 처음 정의하고 배치로 채운다**
(`app/places/compute_completeness.py`).

이 파일은 DB 를 모른다 — `metrics/derive.py`·`opportunities/scoring.py`·
`rag/chunking.py` 와 같은 분리 원칙(순수 함수 + 별도 배치 진입점).

## 판단 1 — 필드 목록은 "A1 이 이 장소에 대해 줄 수 있는 것"으로 정의한다

실측(로컬 DB `PLACE` 435행, 춘천 338 · 곡성 97)이 필드를 셋으로 갈랐다:

| 상태 | 필드 | 실측 |
|---|---|---|
| 항상 있음 | `addr1` · `lcls_systm1~3` · `modified_time` | 435 / 435 |
| 갈림 | `first_image`(=`cpyrht_div_cd`) · `addr2` · 소개문 · 좌표 유효성 | 329 / 57 / 432 / 434 |
| 항상 없음 | `tel` | **0 / 435** |

**`tel` 을 필드 목록에서 뺀 게 이 판단의 핵심이다.** 처음엔 "목록 오퍼레이션
(`areaBasedList2`)이 `tel` 을 안 주기 때문"으로 보였지만, TTJ026 이 이미 부르고 있는
`detailCommon2` 원본(`API_FETCH_LOG` 446건)을 열어 보니 **`tel` 키는 응답에 있는데
값이 446건 전량 빈 문자열**이었다. 즉 우리 수집 경로의 문제가 아니라 이 두 지역의
A1 데이터에 전화번호가 아예 없는 것이다. 어느 쪽이든 결론은 같다 — 모든 장소가
똑같이 못 채우는 필드를 분모에 넣으면 그건 "이 장소의 데이터 충족도"가 아니라 전
장소에 균일하게 걸리는 상수 감점이고, **아무도 1.0 에 도달할 수 없는 척도**가 된다
(F-P5 화면에서 완전한 장소가 «충족도 75%» 로 보인다). 대신 이 사실 자체를 여기
문서에 남긴다 — 나중에 다른 지역을 수집해 `tel` 이 실제로 채워지기 시작하면
`_FIELDS` 에 한 줄 추가하는 것으로 반영된다.

같은 이유로 **`first_image` 와 `cpyrht_div_cd` 는 한 항목으로 센다** — 실측상 둘은
완전히 동치다(둘 다 있음 329 / 둘 다 없음 106, 엇갈리는 행 0). 저작권 구분은 대표
이미지에 딸린 속성이라, 따로 세면 "이미지 있음"이라는 사실 하나가 두 번 계산된다.
`lcls_systm1~3` 도 같은 이유로 한 항목이다(A1 이 셋을 함께 준다).

## 판단 2 — 좌표는 "있음"이 아니라 "쓸 수 있음"으로 센다

`lat`/`lng` 는 435 / 435 로 항상 채워져 있지만, 그중 1행(춘천 의암수력발전소)이
남중국해 좌표다(`matching.usable_coords` docstring). 널 검사만 하면 이 행이
«좌표 완비»로 집계되는데, 실제로는 지도에 찍을 수도 코스로 묶을 수도 없다 —
F-R5 연결성이 이 행을 계산에서 빼는 것과 판정 기준을 일치시킨다.

## 판단 3 — 소개문(overview 청크) 존재를 포함한다

`PLACE` 컬럼만 세면 이 척도는 "A1 목록 응답이 얼마나 찼나"에 그친다. 그런데 이
값을 쓰는 쪽(F-R5 리랭킹 · F-P5 «데이터 충족도»)이 실제로 묻는 건 "이 장소를 상품
기획의 근거로 쓸 만한가"이고, 거기서 가장 큰 비중은 **설명 텍스트가 있느냐**다
(RAG 근거 패키지에 실리는 게 그 텍스트다). 그래서 `PLACE_CHUNK` 의 overview 청크
존재 여부를 한 항목으로 넣는다 — 호출부가 `has_overview` 로 넘긴다(이 파일은 DB 를
모른다).

## 판단 4 — 항상 있는 필드를 빼지 않는다

변별력만 보면 상수 필드(주소·분류·수정시각)를 빼는 게 이득이다 — 지금 값이
0.571~1.000 사이에 몰려 있는 원인이 그것이다. 그래도 뺄 수 없다. 이 값은 순위용
정규화 점수가 아니라 **화면에 그대로 나가는 절대 충족도**(F-P5)이고, 상수 필드를
빼면 주소·좌표·분류가 다 있는데 이미지만 없는 장소가 «충족도 0%» 로 표시된다.
변별력이 필요한 자리(F-R5 가중합)에선 이 항목의 가중치가 넷 중 가장 낮은
0.15 이고, 나머지 셋(조건적합도·테마적합도·연결성)이 변별을 맡는다.
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "COMPLETENESS_FIELDS",
    "CompletenessInput",
    "CompletenessResult",
    "data_completeness",
]

# (필드명, 사람이 읽는 설명). 순서가 곧 `present`/`missing` 목록의 순서다.
COMPLETENESS_FIELDS: tuple[tuple[str, str], ...] = (
    ("addr1", "주소"),
    ("coords", "좌표(유효 범위 안)"),
    ("category_system", "분류체계(lclsSystm1~3)"),
    ("modified_time", "수정 시각"),
    ("first_image", "대표 이미지"),
    ("addr2", "상세 주소"),
    ("overview", "소개문"),
)


@dataclass(frozen=True)
class CompletenessInput:
    """`PLACE` 한 행 + 그 장소의 소개문 청크 존재 여부. DB 타입을 그대로 받는다."""

    addr1: str | None = None
    addr2: str | None = None
    first_image: str | None = None
    lcls_systm1: str | None = None
    lcls_systm2: str | None = None
    lcls_systm3: str | None = None
    modified_time: str | None = None
    has_overview: bool = False
    # 좌표가 유효 범위 안인지 (`matching.usable_coords`). 호출부가 판정해 넘긴다 —
    # 이 파일은 설정값(GEO_*)에 의존하지 않는 순수 함수로 둔다.
    #
    # **`lat`/`lng` 원본 값은 일부러 안 받는다** — 둘 다 두면 호출부가 좌표만 넘기고
    # `coords_usable`(기본 False)을 빠뜨렸을 때 오류 없이 7항목 중 하나가 조용히
    # 빠진 점수(−0.143)가 나온다. 판정된 불리언 하나만 받아 그 실수를 불가능하게 한다.
    coords_usable: bool = False


@dataclass(frozen=True)
class CompletenessResult:
    """0~1 충족도 + 근거. `formula` 는 값이 대입된 산출식(`derive.py` 관례)."""

    score: float
    present: tuple[str, ...]
    missing: tuple[str, ...]
    formula: str


def _filled(value: str | None) -> bool:
    """공백만 있는 문자열은 «있음»이 아니다 — A1 은 빈 값을 `""` 로 준다."""
    return bool(value and str(value).strip())


def data_completeness(item: CompletenessInput) -> CompletenessResult:
    """채워진 항목 수 ÷ 전체 항목 수 (`COMPLETENESS_FIELDS`, 7개, 동일 가중).

    동일 가중인 이유는 T-U-06 이 "필드 절반 누락 → 0.5 근사"를 기대하기 때문이다 —
    가중치를 주면 «절반 누락»이 0.5 가 아니게 되어 그 기대가 성립하지 않는다.
    """
    checks: dict[str, bool] = {
        "addr1": _filled(item.addr1),
        "coords": item.coords_usable,
        "category_system": all(
            _filled(v) for v in (item.lcls_systm1, item.lcls_systm2, item.lcls_systm3)
        ),
        "modified_time": _filled(item.modified_time),
        "first_image": _filled(item.first_image),
        "addr2": _filled(item.addr2),
        "overview": item.has_overview,
    }

    present = tuple(label for key, label in COMPLETENESS_FIELDS if checks[key])
    missing = tuple(label for key, label in COMPLETENESS_FIELDS if not checks[key])
    total = len(COMPLETENESS_FIELDS)
    score = len(present) / total

    formula = (
        f"data_completeness = 채움 {len(present)} / 전체 {total} = {score:.3f}"
        + (f" (누락: {', '.join(missing)})" if missing else " (누락 없음)")
    )
    return CompletenessResult(
        score=score, present=present, missing=missing, formula=formula
    )
