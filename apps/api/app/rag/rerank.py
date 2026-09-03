"""F-R5 리랭킹 — 4항목 가중합. **DB 를 모르는 순수 함수만.**

    rerank_score = 0.40×조건적합도 + 0.25×theme_fit + 0.20×연결성 + 0.15×data_completeness

DB 를 만지는 진입점은 `app/rag/search.py::rerank()` 다(`metrics/derive.py`↔
`derive_metrics.py`, `opportunities/scoring.py`↔`service.py` 와 같은 분리).
`SearchMatch.final_score`(F-R4 RRF)는 여기 입력이 아니다 — 검색 순위를 재사용하지
않고 후보 집합을 처음부터 다시 채점한다.

각 항목의 정의:

- **조건적합도** — 요청 테마 1개 = 조건 1개, 요청 카테고리 목록 전체 = 조건 1개
- **theme_fit** — 그 장소의 검증된 테마 태그 종류 수 ÷ 전체 테마 수(5). 요청 테마와
  무관하다(요청 일치는 조건적합도가 이미 잰다)
- **연결성** — 후보 집합 안 장소별 평균 직선거리의 역수를 백분위 정규화한 상대값
- **data_completeness** — `PLACE.data_completeness`(`places/completeness.py`)

계산 불가 성분은 0 으로 채우지 않고 `None` 으로 두어 가중합에서 빼고 나머지 가중치를
재정규화한다 — 사유는 `RerankComponents.excluded` 에 남는다. 판단 근거와 실측은
`docs/spec/functional-spec.md` F-R5 절.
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

# 팀원2 계약 어휘 → `PLACE.category` 실측 어휘. 두 어휘가 달라 문자열 비교로는 절대
# 안 맞는다. 빈 튜플 = 우리가 적재하지 않는 관광타입이라 어떤 장소도 충족할 수 없다.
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
    1.0 으로 재정규화하기 때문이다. 로그에는 **설정 원본값**이 남는다.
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

    `key` 는 청크 식별자, `place_key` 는 장소 식별자다 — 거리를 장소 단위로 계산해야
    해서 나눠 둔다(청크 단위로 세면 같은 장소 쌍이 거리 0 으로 여러 번 들어간다).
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

    조건 하나의 단위:

    - **요청 테마 1개 = 조건 1개.** 그 테마의 검증 태그를 가지면 충족.
    - **요청 카테고리 목록 전체 = 조건 1개.** 장소의 `category` 는 하나뿐이라 "요청한
      목록 안에 드는가"가 곧 조건 하나다 — 3개 요청했다고 조건이 3개가 되면 카테고리
      쪽 비중이 요청 개수에 따라 멋대로 커진다.

    조건이 하나도 없으면 1.0(공허참). 요청 유형이 전부 우리가 적재하지 않는 것뿐이면
    (`쇼핑`·`축제공연행사`) «미충족»이 아니라 «평가 불가»라 그 조건을 `total` 에서
    빼고, 셀 조건이 안 남으면 `None` 을 돌려준다(호출부가 성분째 빼고 재정규화한다).

    `request.query` 문자열은 보지 않는다 — 구조화된 조건만 본다.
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
    """장소 단위 테마 적합도 = 검증 테마 태그 종류 수 ÷ 전체 테마 수."""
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
    """장소별 연결성 0~1 과 장소별 평균 직선거리(m).

    Returns:
        `(place_key -> 0~1 또는 None, place_key -> 평균거리 m)`.
        순위가 정의되지 않으면 전원 `None` 이고 거리 표도 비어 있다.

    `inverse` 가 전부 동률이면 전원 `None` 이다 — 장소가 정확히 2곳이면 평균거리가
    같은 쌍 하나로 계산돼 100 m 든 40 km 든 백분위가 똑같이 나온다. 그건 «중간 수준»이
    아니라 «비교할 게 없다»라서, 중간값으로 위장하지 않는다.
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

    # F-R5 원문의 "역수". +1 은 0 나눗셈 방지용이다(좌표가 완전히 같은 장소 쌍이
    # 실제로 있다). 백분위는 단조변환에 불변이라 이 상수가 순위를 바꾸지 않는다.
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

    후보 **집합 전체**를 한 번에 받는 이유는 연결성이 집합 상대값이기 때문이다 —
    후보 하나만 떼어내 채점할 수 있는 함수가 아니다.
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
