"""F-R5 리랭킹 — 4항목 가중합 (TTJ030). **DB 를 모르는 순수 함수만.**

    rerank_score = 0.40×조건적합도 + 0.25×theme_fit + 0.20×연결성 + 0.15×data_completeness

DB 를 만지는 진입점은 `app/rag/search.py::rerank()` 다(`hybrid_search()` 와 같은
파일에 둬야 `SearchMatch` 를 그대로 받아 이어붙일 수 있다). 이 분리는
`metrics/derive.py`↔`derive_metrics.py`, `opportunities/scoring.py`↔`service.py`,
`rag/chunking.py`↔`collect_chunks.py` 와 같은 관례다.

**`SearchMatch.final_score`(RRF + 관계 가산점)는 여기 입력이 아니다.** 그건 검색
랭커 자체의 점수고, F-R5 의 네 항목 어디에도 해당하지 않는다(`search.py` 모듈
docstring 이 TTJ029 시점에 이미 못박아 둔 제약). 리랭킹은 검색 순위를 재사용하지
않고 후보 집합을 처음부터 다시 채점한다 — 그래야 "검색에서 몇 위였나"가 아니라
"상품 기획 근거로 얼마나 적합한가"로 순서가 바뀐다.

---

## 판단 1 — `theme_fit` 은 지역 지표(F-D4)를 재사용하지 않고 **장소 단위로 새로 정의**한다

`METRIC_SNAPSHOT` 에 이미 `theme_fit:{테마}`(TTJ015, F-D4)가 있지만 **지역 단위
지표**다. 그런데 F-R5 가 채점하는 후보는 장소이고, `EvidenceRequest.regionCode` 가
필수(hard) 필터라 **한 번의 리랭킹에 들어오는 후보는 전원 같은 지역이다.** 지역
지표를 그대로 붙이면 후보 전원이 같은 값을 갖고, 상수를 가중합하면 순서가 전혀
바뀌지 않는다 — **0.25 라는 가중치가 통째로 죽는다.** 실측으로도 재확인했다:
`theme_fit:*` 스냅샷은 지역당 테마별 1행이고, 이 DB 의 데모 2개 지역에서 `ok` 는
6행뿐(나머지는 `unavailable`)이다.

그래서 장소 단위로 다시 정의한다:

    theme_fit = 이 장소가 가진 **검증된**(verified) 테마 태그 종류 수 ÷ 전체 테마 수(5)

**요청 테마(`request.themes`)와 무관하게 계산한다** — 요청 테마와의 일치는 이미
조건적합도(0.40)가 담당하고, 거기에 더해 `theme_fit` 까지 요청 테마로 재면 같은
사실이 0.65 가중치로 두 번 계산된다. 대신 이 항목은 "이 장소가 애초에 테마 관광
데이터에 실려 있는가 = 테마 상품으로 엮기 좋은 정도"라는, 요청과 독립인 장소 자체의
성질을 잰다. 그러면 F-R5 네 항목이 **0.40 요청 적합 + 0.60 상품화 적합
(테마성·코스성·데이터 품질)** 으로 깔끔하게 갈린다.

`verified` 를 요구하는 것은 `search.py::apply_hard_filters` 의 판단 1·2 와 같은
기준이다 — 지금은 `PLACE_THEME.verified` 가 전량 `true` 라 사실상 "태그가 있는가"와
같지만, TTJ038(추론 태깅)이 `false` 행을 만들면 그 즉시 의도대로 갈린다.

## 판단 2 — 조건적합도의 «카테고리»는 **문자열 비교가 아니라 명시적 대응표**로 푼다

`EvidenceRequest.categories` 의 타입(`schema.py::PlaceCategory`)과 `PLACE.category`
에 실제로 저장된 값이 **다른 어휘**다. 실측(로컬 DB):

| `EvidenceRequest.categories` (팀원2 계약) | `PLACE.category` 실측값 |
|---|---|
| 관광지 · 문화시설 · 축제공연행사 · 숙박 · 음식점 · 레포츠 · 쇼핑 | 관광지(186) · 음식(147) · 체험(75) · 숙박(27) |

`collect_places.py::CATEGORY_BY_CONTENT_TYPE` 이 A1 관광타입을 4종으로 접어 넣기
때문이다(12·14→관광지, 28→체험, 32→숙박, 39→음식). **`categories=["음식점"]` 을
`chunk.category == "음식점"` 로 비교했다면 오류 없이 영원히 0건 매칭이었다** — 이
프로젝트가 A7 `contentId`·A10 `contentId` 에서 두 번 겪은 "이름이 같다고 같은
공간이 아니다"의 반대 사례(이름이 다른데 같은 것을 가리킨다)다.

`축제공연행사`·`쇼핑` 은 대응값이 **없다** — A1 관광타입 15·38 을 애초에 적재하지
않기 때문이다(`collect_places.py` 설계 결정 3). 빈 튜플로 두고, 그 조건이 요청되면
"충족 불가"로 명시적으로 미충족 처리한다(있는 척하지 않는다).

## 판단 3 — 선호(soft) 조건이 하나도 없으면 조건적합도는 1.0

«충족해야 할 조건이 0개인데 하나도 어기지 않았다» 이므로 공허참 1.0 이다. 계산
불가(`None` → 가중치 재정규화)와 구분한다 — TTJ019 가 `concentration_risk` 를 조건부
제외한 건 "비교할 전국 표본이 없어 값을 만들 수 없다"였지만, 여기는 값을 만들 수
있고 그 값이 1.0 이다. 전원이 1.0 이라 순서에 영향이 없다는 점은 재정규화와
같지만, 점수의 뜻이 "조건을 안 어겼다"로 남아 로그가 읽힌다.

## 판단 4 — 연결성은 후보 집합 안에서의 **상대** 값이고, 정규화는 `percentile_rank` 를 재사용한다

F-R5 원문: "후보 간 평균 직선거리의 역수 정규화". 후보 집합이 정해져야 정의되는
값이라 본질적으로 상대 지표다(같은 장소라도 어떤 후보들과 함께 뽑혔는지에 따라
달라진다 — 이건 결함이 아니라 «이 결과 묶음으로 코스를 짜기 쉬운가»라는 질문
자체가 그렇게 생겼다).

정규화는 **새로 만들지 않고** `metrics/derive.py::percentile_rank()` 를 재사용한다
— 2026-08-27 에 min-max 를 버리고 백분위로 전환한 결정(이상치 하나가 척도 전체를
정하는 문제)이 여기에 그대로 적용되고, 화면·계층마다 다른 정규화를 쓰면 같은 값이
다르게 보이는 문제를 이 프로젝트가 이미 겪었다. `percentile_rank` 는 0~100 을
돌려주므로 100 으로 나눠 0~1 로 맞춘다.

거리 자체는 `places/matching.py::haversine_m()` 를 쓴다. **좌표는
`usable_coords()` 로 먼저 거른다** — 실측으로 확인된 A1 원본 오류 좌표(춘천
의암수력발전소, 남중국해) 하나가 후보에 끼면 그 행과 이루는 모든 쌍이 1,800 km 가
되어 같은 집합의 나머지 후보 평균거리까지 통째로 밀어 올린다.

좌표를 쓸 수 있는 장소가 **2곳 미만이면 `None`** — 백분위는 표본 2 미만에서 정의
되지 않는다(`percentile_rank` 가 이미 그렇게 동작한다). 이때 이 성분은 가중합에서
빠지고 나머지 가중치가 1.0 으로 재정규화된다(판단 5).

**거리는 장소 단위로 계산한다.** 후보는 청크이고 한 장소가 여러 청크를 가질 수
있어(소개문 + 테마) 청크 단위로 세면 같은 장소 쌍이 거리 0 으로 여러 번 들어가
평균이 인위적으로 낮아진다.

## 판단 5 — 계산 불가 성분은 0 으로 채우지 않고 가중치를 재정규화한다

TTJ019 가 F-O1 에서 `concentration_risk` 에 쓴 것과 같은 패턴이다. `None` 인 성분을
0 으로 넣으면 «데이터가 없다»가 «점수가 나쁘다»로 둔갑하고, 성분을 영구히 빼면
데이터가 채워졌을 때 코드를 다시 고쳐야 한다. 어느 성분이 왜 빠졌는지는
`RerankComponents.excluded` 에 사유와 함께 남고 그대로 `RERANK_LOG` 에 기록된다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import get_args

from app.metrics.derive import percentile_rank
from app.places.matching import haversine_m
from app.rag.schema import PlaceCategory, ThemeName

__all__ = [
    "ALL_THEMES",
    "REQUEST_CATEGORY_TO_PLACE",
    "RerankCandidate",
    "RerankComponents",
    "RerankWeights",
    "condition_fit",
    "connectivity_scores",
    "place_theme_fit",
    "score_candidates",
]

ALL_THEMES: tuple[str, ...] = get_args(ThemeName)

# 판단 2 — 팀원2 계약 어휘 → `PLACE.category` 실측 어휘. 빈 튜플 = 우리가 적재하지
# 않는 관광타입이라 어떤 장소도 충족할 수 없다.
REQUEST_CATEGORY_TO_PLACE: dict[str, tuple[str, ...]] = {
    "관광지": ("관광지",),
    "문화시설": ("관광지",),      # A1 contenttypeid 14 가 '관광지'로 접혀 저장된다
    "축제공연행사": (),           # contenttypeid 15 미적재
    "숙박": ("숙박",),
    "음식점": ("음식",),
    "레포츠": ("체험",),          # contenttypeid 28 → '체험'
    "쇼핑": (),                   # contenttypeid 38 미적재
}


@dataclass(frozen=True)
class RerankWeights:
    """F-R5 가중치 4개. `config.py` 의 `RERANK_WEIGHT_*` 를 담는 값 객체.

    합이 1.0 이 아니어도 된다 — `score_candidates()` 가 실제로 쓰인 성분의 가중치를
    1.0 으로 재정규화하기 때문이다(판단 5). 로그에는 **설정 원본값**이 남는다.
    """

    condition: float
    theme: float
    connectivity: float
    completeness: float

    def as_dict(self) -> dict[str, float]:
        return {
            "condition": self.condition,
            "theme": self.theme,
            "connectivity": self.connectivity,
            "completeness": self.completeness,
        }


@dataclass(frozen=True)
class RerankCandidate:
    """리랭킹 입력 1건. **DB 객체가 아니라 값만** 담는다(이 모듈은 DB 를 모른다).

    `key` 는 청크 식별자, `place_key` 는 장소 식별자다 — 둘을 나눈 이유는 판단 4
    (거리를 장소 단위로 계산해야 한다) 때문이다.
    """

    key: str
    place_key: str
    category: str | None                       # `PLACE.category` 실측 어휘
    verified_themes: frozenset[str]            # `PLACE_THEME.verified=true` 인 테마명
    lat: float | None                          # `usable_coords()` 통과분만. 아니면 None
    lng: float | None
    data_completeness: float | None            # `PLACE.data_completeness`. 미계산이면 None


@dataclass(frozen=True)
class RerankComponents:
    """후보 1건의 4항목 점수 + 가중합 결과. 그대로 `RERANK_LOG.results` 에 실린다."""

    condition_fit: float | None
    theme_fit: float | None
    connectivity: float | None
    data_completeness: float | None
    score: float
    # 실제로 가중합에 쓰인 가중치(재정규화 후). 합은 항상 1.0
    effective_weights: dict[str, float] = field(default_factory=dict)
    # 빠진 성분과 사유. 예: {"connectivity": "좌표 사용 가능 장소 2곳 미만"}
    excluded: dict[str, str] = field(default_factory=dict)
    # 사람이 읽는 근거 문구 (`SearchMatch.match_reasons` 와 같은 역할)
    reasons: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 1. 조건적합도 (0.40)
# ---------------------------------------------------------------------------


def condition_fit(
    candidate: RerankCandidate,
    themes: list[str],
    categories: list[str],
) -> tuple[float | None, list[str]]:
    """사용자 선호(soft) 조건 충족 비율 + 근거 문구.

    조건 하나의 단위는 이렇게 센다:

    - **요청 테마 1개 = 조건 1개.** 이 장소가 그 테마의 검증 태그를 가지면 충족.
    - **요청 카테고리 목록 전체 = 조건 1개.** 장소의 `category` 는 하나뿐이라
      "요청한 목록 안에 드는가"가 곧 하나의 조건이다 — 카테고리를 3개 요청했다고
      조건이 3개가 되면 카테고리 쪽 비중이 요청 개수에 따라 멋대로 커진다.

    조건이 하나도 없으면 1.0 (판단 3). **요청한 유형이 전부 우리가 적재하지 않는
    것뿐이면(`쇼핑`·`축제공연행사`) 그 조건은 «미충족»이 아니라 «평가 불가»다
    [2026-09-02 정정]** — 어떤 후보도 구조적으로 만족시킬 수 없으므로 0.0 으로 세면
    "데이터가 없다"가 "이 장소가 나쁘다"로 둔갑한다(판단 5와 같은 원칙). 그 조건을
    `total` 에서 빼고, 그래서 셀 조건이 하나도 안 남으면 `None` 을 돌려준다 —
    호출부가 조건적합도 성분 자체를 가중합에서 빼고 나머지를 재정규화한다.
    (일부만 적재 대상이면 — 예: `["관광지","쇼핑"]` — 조건은 살아 있고 `관광지` 로
    평가되며, 못 쓰는 유형은 근거 문구에만 남는다.)

    Note:
        키워드 검색(FTS)이 조사 붙은 한국어 질의를 못 맞춘다는 TTJ029 실측
        (`search.py` 판단 2)은 여기 영향이 없다 — 조건적합도는 `request.query`
        문자열을 전혀 보지 않고 **구조화된 조건**(`themes`/`categories`)만 본다.
        질의 텍스트의 부담은 F-R4 채널이 이미 나눠 졌고(키워드 0건이어도 벡터가
        채운다), 리랭킹은 그 위에서 조건을 따로 채점한다.
    """
    met = 0
    total = 0
    reasons: list[str] = []

    for theme in themes:
        total += 1
        if theme in candidate.verified_themes:
            met += 1
            reasons.append(f"선호 테마 '{theme}' 충족")
        else:
            reasons.append(f"선호 테마 '{theme}' 미충족")

    if categories:
        allowed: set[str] = set()
        unknown: list[str] = []
        for requested in categories:
            mapped = REQUEST_CATEGORY_TO_PLACE.get(requested, ())
            if not mapped:
                unknown.append(requested)
            allowed.update(mapped)

        if not allowed:
            # 요청한 유형이 전부 미적재 — 어떤 후보도 만족시킬 수 없으므로 조건으로
            # 세지 않는다(0.0 으로 세면 "우리가 안 담는다"가 "이 장소가 나쁘다"가 된다)
            reasons.append(
                f"※ 요청 유형({', '.join(unknown)})이 전부 수집 대상이 아니라 "
                "유형 조건을 평가할 수 없음 — 조건에서 제외"
            )
        else:
            total += 1
            if candidate.category and candidate.category in allowed:
                met += 1
                reasons.append(f"선호 유형 충족 ('{candidate.category}')")
            else:
                reasons.append(f"선호 유형 미충족 (이 장소는 '{candidate.category}')")
            if unknown:
                # 있는 척하지 않는다 — 적재하지 않는 관광타입이라는 사실을 남긴다
                reasons.append(f"※ 수집 대상 아닌 유형 요청(무시됨): {', '.join(unknown)}")

    if total == 0:
        if reasons:  # 조건은 있었는데 전부 평가 불가였다 — «충족»과 구분한다
            return None, reasons
        return 1.0, ["선호 조건 없음 — 조건적합도 1.0 (판단 3)"]
    return met / total, reasons


# ---------------------------------------------------------------------------
# 2. theme_fit (0.25)
# ---------------------------------------------------------------------------


def place_theme_fit(candidate: RerankCandidate) -> tuple[float, list[str]]:
    """장소 단위 테마 적합도 = 검증 테마 태그 종류 수 ÷ 전체 테마 수 (판단 1)."""
    tags = candidate.verified_themes & set(ALL_THEMES)
    value = len(tags) / len(ALL_THEMES)
    if tags:
        return value, [f"테마 태그 {len(tags)}/{len(ALL_THEMES)}종 ({', '.join(sorted(tags))})"]
    return value, [f"테마 태그 없음 (0/{len(ALL_THEMES)}종)"]


# ---------------------------------------------------------------------------
# 3. 연결성 (0.20)
# ---------------------------------------------------------------------------


def connectivity_scores(
    candidates: list[RerankCandidate],
) -> tuple[dict[str, float | None], dict[str, float]]:
    """장소별 연결성 0~1 과 장소별 평균 직선거리(m) (판단 4).

    Returns:
        `(place_key -> 0~1 또는 None, place_key -> 평균거리 m)`.
        순위가 정의되지 않으면 전원 `None` 이고 거리 표도 비어 있다.

    **표본 2곳도 «계산 불가»다 [2026-09-02 정정].** 처음엔 `percentile_rank` 와 같은
    기준(`n < 2`)만 걸었는데, 장소가 **정확히 2곳**이면 두 장소의 평균거리가 같은
    쌍 하나로 계산돼 **항상 동률**이 되고 백분위가 전원 0.5 로 나온다 — 100 m 떨어져
    있든 40 km 떨어져 있든 똑같다. 그건 «중간 수준의 연결성»이 아니라 «비교할 게
    없다»이고, 0.20 가중치가 정보 없는 상수에 걸리는 것이다. 2026-08-27 에 min-max 의
    `hi<=lo → 50.0` 을 `None` 으로 바꾼 이유(계산 불가를 중간값으로 위장하지 않는다),
    TTJ019 가 `concentration_risk` 를 조건부 제외한 이유와 정확히 같은 상황이다.
    그래서 **`inverse` 값이 전부 동률이면** 전원 `None` 을 돌려준다 — 2곳인 경우가
    자동으로 걸리고, 정삼각형처럼 3곳 이상이 완전 대칭인 경우도 함께 걸린다.
    """
    coords: dict[str, tuple[float, float]] = {}
    for c in candidates:
        if c.lat is not None and c.lng is not None:
            coords.setdefault(c.place_key, (c.lat, c.lng))

    if len(coords) < 2:
        return {c.place_key: None for c in candidates}, {}

    keys = list(coords)
    avg_distance: dict[str, float] = {}
    for key in keys:
        lat, lng = coords[key]
        distances = [
            d
            for other in keys
            if other != key
            and (d := haversine_m(lat, lng, *coords[other])) is not None
        ]
        avg_distance[key] = sum(distances) / len(distances) if distances else 0.0

    # F-R5 원문의 "역수". +1 은 0 나눗셈 방지용이고(좌표가 완전히 같은 장소 쌍이
    # 실제로 있다 — TTJ013 실측 "PLACE 435행 중 18행이 좌표가 완전히 같다"),
    # 백분위는 단조변환에 불변이라 이 상수가 순위를 바꾸지 않는다.
    inverse = {k: 1.0 / (v + 1.0) for k, v in avg_distance.items()}
    pool = list(inverse.values())

    # 전원 동률이면 순위가 정보를 담지 못한다 (docstring "표본 2곳도 계산 불가")
    if len(set(pool)) < 2:
        return {c.place_key: None for c in candidates}, {}

    scores: dict[str, float | None] = {}
    for c in candidates:
        if c.place_key in inverse:
            pct = percentile_rank(inverse[c.place_key], pool)
            scores[c.place_key] = None if pct is None else pct / 100.0
        else:
            scores[c.place_key] = None
    return scores, avg_distance


# ---------------------------------------------------------------------------
# 4. 가중합
# ---------------------------------------------------------------------------


def score_candidates(
    candidates: list[RerankCandidate],
    *,
    themes: list[str],
    categories: list[str],
    weights: RerankWeights,
) -> dict[str, RerankComponents]:
    """후보 전체를 채점해 `key`(청크 id) → `RerankComponents`.

    후보 **집합 전체**를 한 번에 받는 이유는 연결성이 집합 상대값이기 때문이다
    (판단 4) — 후보 하나만 떼어내 채점할 수 있는 함수가 아니다.
    """
    conn, avg_distance = connectivity_scores(candidates)

    out: dict[str, RerankComponents] = {}
    for c in candidates:
        cond, cond_reasons = condition_fit(c, themes, categories)
        theme, theme_reasons = place_theme_fit(c)
        connectivity = conn.get(c.place_key)
        completeness = c.data_completeness

        parts: list[tuple[str, float, float]] = [("theme", theme, weights.theme)]
        excluded: dict[str, str] = {}
        reasons = [*cond_reasons, *theme_reasons]

        if cond is None:
            excluded["condition_fit"] = (
                "요청한 선호 유형이 전부 수집 대상이 아니라 평가할 조건이 남지 않음 "
                "— 어떤 후보도 만족시킬 수 없는 조건이라 미충족(0.0)으로 세지 않는다"
            )
        else:
            parts.insert(0, ("condition", cond, weights.condition))

        if connectivity is None:
            excluded["connectivity"] = (
                "좌표를 쓸 수 있는 후보 장소가 2곳 미만이거나 이 장소의 좌표가 "
                "유효 범위 밖 — 백분위 순위가 정의되지 않는다"
            )
        else:
            parts.append(("connectivity", connectivity, weights.connectivity))
            dist = avg_distance.get(c.place_key)
            reasons.append(
                f"연결성 {connectivity:.3f} (후보 평균거리 {dist / 1000:.1f} km)"
                if dist is not None
                else f"연결성 {connectivity:.3f}"
            )

        if completeness is None:
            excluded["data_completeness"] = (
                "`PLACE.data_completeness` 미계산(NULL) — "
                "`python -m app.places.compute_completeness` 실행 필요"
            )
        else:
            parts.append(("completeness", completeness, weights.completeness))
            reasons.append(f"데이터 충족도 {completeness:.3f}")

        total_weight = sum(w for _, _, w in parts)
        if total_weight <= 0:
            score = 0.0
            effective: dict[str, float] = {}
        else:
            effective = {name: w / total_weight for name, _, w in parts}
            score = sum(value * effective[name] for name, value, _ in parts)

        if excluded:
            reasons.append(
                "가중치 재정규화: " + ", ".join(f"{k}={v:.3f}" for k, v in effective.items())
            )

        out[c.key] = RerankComponents(
            condition_fit=cond,
            theme_fit=theme,
            connectivity=connectivity,
            data_completeness=completeness,
            score=score,
            effective_weights=effective,
            excluded=excluded,
            reasons=reasons,
        )
    return out
