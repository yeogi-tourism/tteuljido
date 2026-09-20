"""TTJ019 — 기회 시그널 점수 (F-O1). **DB 를 모르는 순수 함수만 둔다.**

`app/metrics/derive.py`(F-D4)와 같은 분리 원칙이다 — 배치/조회 진입점은
`app/opportunities/service.py`. 완료 기준이 "같은 입력에는 항상 같은 점수와 설명"
(재현성)이라, 이 모듈은 DB 세션 없이 입력값만으로 그대로 검산할 수 있어야 한다.

## F-O1 원문

    score = 100 × ( w1·norm(visitor_change_rate)
                  + w2·norm(demand_score)
                  + w3·norm(diversity_gap)
                  + w4·norm(concentration_risk) )

    초기 가중치: w1=0.30, w2=0.30, w3=0.25, w4=0.15   (합 1.0)
    카드 생성 임계치: score ≥ 55   (초기 60 → 2026-09-20 조정, `config.py` 주석 참고)

`norm()`이 무엇인지는 F-O1 원문에 정의가 없다. **`app/metrics/derive.py::
percentile_rank()`를 그대로 쓴다** — `app/trends/service.py::compare_regions()`
(TTJ018)가 화면 비교에 이미 같은 함수로 `demand_score`·`diversity_gap`·
`concentration_risk`(이미 자체가 정규화된 합성치인 `demand_score`까지 포함해)를
재정규화하는 게 검증된 선례이고, "화면마다 다른 정규화를 쓰면 안 된다"는 F-D4 원칙을
따르면 F-O1도 다른 공식을 새로 만들 이유가 없다. `percentile_rank()`는 0~100을
반환하므로 `norm(x) = percentile_rank(x, population) / 100`이고, 가중치 합이 1.0이면
`100 × Σ wᵢ·norm(metricᵢ) == Σ wᵢ·percentile_rankᵢ` — 이 모듈은 후자 형태로 곧장
계산한다(수학적으로 동일, ×100 나눗셈을 왕복하지 않는다).

## 결정 1 — `concentration_risk`는 계산 가능할 때만 포함, 아니면 제외 후 재정규화

TTJ018 실측 결론: A3가 `COLLECT_TARGET_REGIONS`(춘천 1곳만 `ok`)만 수집해서
`concentration_risk`의 전국 표본이 항상 1곳뿐이고, `percentile_rank()`는 표본 2곳
미만이면 `None`을 돌려준다(2026-08-27 확정) — 즉 **지금 이 지표는 F-O1에 넣어도
값이 항상 계산 불가**다("가중치를 주더라도 지금은 사실상 상수/거의 무의미", TTJ018).

세 가지 선택지를 검토했다:

1. **그대로 반영** — `percentile_rank`가 `None`이면 그 성분을 0으로 채운다. 기각:
   "비교 기준 없음"을 "최하위"로 위장하는 것이라 F-D4가 이미 금지한 오류(구 `minmax_norm`
   의 50.0 고정 문제와 같은 종류 — 존재하지 않는 정보를 만들어 낸다)를 반복한다.
2. **완전 제외(코드에서 지표 자체를 뺀다)** — 지금 상황에 대해서는 결과가 같지만,
   A3 수집 대상이 넓어져 표본이 늘어도 코드를 다시 고쳐야 계산이 살아난다. 기각.
3. **조건부 제외(선택)** — `percentile_rank`가 계산 가능하면(표본 ≥2) 그대로
   가중합에 넣고, 아니면 **그 성분만 빼고 나머지 가중치를 합이 1.0이 되도록
   재정규화**한다 — `derive.demand_score()`가 이미 하위 그룹(수요·수요강도·다양성)에
   대해 쓰는 것과 정확히 같은 패턴이다(그 함수 docstring 참고). A3 수집 범위가
   넓어지면(표본 ≥2) 코드 변경 없이 자동으로 다시 반영된다 — **자기 치유(self-healing)
   설계**.

**필수 3개(`visitor_change_rate`·`demand_score`·`diversity_gap`)에는 이 조건부 제외를
적용하지 않는다** — F-O1 원문 "구성 지표가 결측이면 카드를 만들지 않는다"를 그대로
지킨다. A2·A13~15는 A3와 달리 전국 커버(수집 대상 제한이 없다)라 결측이 나오면
"이 지역이 구조적으로 늘 결측"이 아니라 "이 지역에 실제 데이터 공백이 있다"는
뜻이고, 그런 지역까지 남은 지표만으로 점수를 만들면 실제로는 근거가 옅은데도
숫자가 나와 버린다 — F-O1이 "0점 처리 아님"이라고 명시한 이유(데이터 없음을
"기회 없음"으로 오독하면 안 된다)가 여기 그대로 적용된다.

## 결정 2 — "결측"의 판정 기준: `status`, `fetch_failed`가 아니다

F-O1 원문은 "구성 지표가 `fetch_failed`면 카드를 만들지 않는다"고 적었지만, 실측
결과 이 네 파생지표는 **`fetch_failed`가 될 수 없다** — `MetricSnapshot.status`는
`ok`/`no_data`/`unavailable`/`fetch_failed` 네 값이 가능하지만, `fetch_failed`는
"공공API 호출 자체가 실패했다"는 뜻이라 원본 수집(`collect_*.py`)에만 나오고,
파생 계산(`derive.py`)은 원본이 없거나(no_data) 계산이 불가능하면(unavailable)
그 자체를 상태로 남긴다(`derive.py` `STATUS_NO_DATA`/`STATUS_UNAVAILABLE`) — 원본
수집이 `fetch_failed`였던 행은 애초에 `status == "ok"`가 아니라 파생 계산의 입력
후보에서 자연히 빠진다. 즉 F-O1이 예로 든 `fetch_failed`는 파생 계층에서 결코
관측되지 않는 값이다.

`app/metrics/service.py::to_api_metric()`이 이미 세운 원칙 — "`no_data`/
`unavailable`/`fetch_failed` 셋 다 `value`가 `None`이고 `status`로만 구분된다,
호출부가 대체값을 채우면 안 된다" — 을 그대로 따라, 이 모듈은 **`status != "ok"`
(세 결측 상태 전부)를 "결측"으로 취급**한다. `fetch_failed`라는 글자 그대로를
찾는 대신 "그 상태에서는 값을 못 믿는다"는 의도를 살렸다.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.metrics import derive

# F-O1 이 쓰는 4개 파생지표. `app.metrics.derive`의 `MT_*` 상수를 그대로 쓴다 — 문자열을
# 새로 만들면 나중에 오타로 조용히 어긋난다.
MT_VISITOR_CHANGE_RATE = derive.MT_VISITOR_CHANGE_RATE
MT_DEMAND_SCORE = derive.MT_DEMAND_SCORE
MT_DIVERSITY_GAP = derive.MT_DIVERSITY_GAP
MT_CONCENTRATION_RISK = derive.MT_CONCENTRATION_RISK

METRIC_TYPES: tuple[str, ...] = (
    MT_VISITOR_CHANGE_RATE,
    MT_DEMAND_SCORE,
    MT_DIVERSITY_GAP,
    MT_CONCENTRATION_RISK,
)

# 결측이면 점수 자체를 만들지 않는 필수 3개 (F-O1 "구성 지표 없으면 카드 생성 안 함").
_REQUIRED: tuple[str, ...] = (MT_VISITOR_CHANGE_RATE, MT_DEMAND_SCORE, MT_DIVERSITY_GAP)

# 계산 가능할 때만 포함, 아니면 제외 후 재정규화 (위 모듈 docstring "결정 1").
_CONDITIONAL: tuple[str, ...] = (MT_CONCENTRATION_RISK,)

STATUS_OK = "ok"
STATUS_NO_DATA = "no_data"


@dataclass(frozen=True)
class MetricInput:
    """F-O1 입력 지표 1건 — `MetricSnapshot` 1행을 DB 비의존 형태로 옮긴 것.

    `status`는 `MetricSnapshot.status`(`ok`/`no_data`/`unavailable`) 그대로다.
    스냅샷 자체가 없는 경우(그 지역·지표 조합이 아예 계산된 적 없음)도 호출부가
    `status="no_data", value=None`으로 채워 넘긴다 — `metrics/service.py::
    to_api_metric()`이 이미 세운 원칙과 같다(결측을 0으로 대체하지 않는다).
    """

    value: float | None
    status: str
    as_of: str | None  # target_date.isoformat() — score_inputs 재현성 근거


@dataclass(frozen=True)
class OpportunityScore:
    """F-O1 산출 결과 1건.

    `score`는 `status == "ok"`일 때만 값이 있다(0~100). `score_inputs`는 그대로
    jsonb 저장 가능한 dict — 원지표값·상태·백분위(정규화)값·사용 가중치(원본 +
    재정규화본)·전국 표본 크기·임계치까지 전부 담아 "같은 입력에는 항상 같은 점수"
    (TTJ019 완료 기준)를 사후에도 그대로 검증할 수 있게 한다. `TTJ022`(카드 생성)가
    이 dict를 그대로 `OPPORTUNITY_CARD.score_inputs`에 저장하면 된다.
    """

    score: float | None
    status: str  # "ok" | "no_data"
    reason: str
    score_inputs: dict
    above_threshold: bool


def _fmt(x: float, digits: int = 2) -> str:
    return f"{x:,.{digits}f}"


def _metric_dict(m: MetricInput | None) -> dict:
    if m is None:
        return {"value": None, "status": STATUS_NO_DATA, "asOf": None}
    return {"value": m.value, "status": m.status, "asOf": m.as_of}


def _is_missing(m: MetricInput | None) -> bool:
    return m is None or m.status != STATUS_OK or m.value is None


def compute_opportunity_score(
    metrics: dict[str, MetricInput],
    populations: dict[str, list[float]],
    weights: dict[str, float],
    threshold: float,
) -> OpportunityScore:
    """F-O1: `score = Σ weight_i × percentile_rank(metric_i)` → 0~100.

    - `metrics`: `MT_*` → `MetricInput`. 네 키 전부 없어도 안전하게 결측으로 취급한다.
    - `populations`: `MT_*` → 전국 최신값 리스트(자기 자신 포함, `app/metrics/service.py::
      national_values()`가 만드는 그 리스트 그대로).
    - `weights`: `MT_*` → 가중치. `app.config.settings.opportunity_weights`.
    - `threshold`: 카드 생성 임계치. `app.config.settings.OPPORTUNITY_SCORE_THRESHOLD`.

    같은 네 인자를 다시 넣으면(같은 DB 상태에서 뽑은 같은 값이면) 항상 같은
    `OpportunityScore`가 나온다 — 무작위성·현재 시각 의존이 전혀 없다(TTJ019 완료 기준).
    """
    missing_required = [mt for mt in _REQUIRED if _is_missing(metrics.get(mt))]

    def _blocked(reason: str) -> OpportunityScore:
        return OpportunityScore(
            score=None,
            status=STATUS_NO_DATA,
            reason=reason,
            score_inputs={
                "metrics": {mt: _metric_dict(metrics.get(mt)) for mt in METRIC_TYPES},
                "weights": dict(weights),
                "threshold": threshold,
            },
            above_threshold=False,
        )

    if missing_required:
        return _blocked(f"필수 지표 결측으로 점수 산출 불가: {'·'.join(missing_required)}")

    # 필수 3개는 백분위 계산 — population 부족(2곳 미만)도 결측과 동일 취급한다.
    # (A2·A13~15는 전국 커버라 실무상 거의 발생하지 않지만, 발생하면 "값은 있는데
    # 비교 기준이 없다"는 뜻이라 역시 점수를 만들면 안 된다 — 필수 지표는 조건부
    # 제외 대상이 아니다, 모듈 docstring "결정 1" 참고.)
    percentiles: dict[str, float] = {}
    for mt in _REQUIRED:
        p = derive.percentile_rank(metrics[mt].value, populations.get(mt, []))
        if p is None:
            n = len(populations.get(mt, []))
            return _blocked(f"필수 지표 '{mt}' 전국 표본 {n}곳 — 백분위 정의 불가(2곳 미만)")
        percentiles[mt] = p

    # concentration_risk — 계산 가능하면 포함, 아니면 제외하고 사유를 남긴다.
    excluded: dict[str, str] = {}
    for mt in _CONDITIONAL:
        m = metrics.get(mt)
        if _is_missing(m):
            excluded[mt] = "지표 결측(해당 지역 미수집 또는 계산 불가)"
            continue
        p = derive.percentile_rank(m.value, populations.get(mt, []))
        if p is None:
            n = len(populations.get(mt, []))
            excluded[mt] = f"전국 표본 {n}곳 — 백분위 정의 불가(2곳 미만)"
            continue
        percentiles[mt] = p

    weight_sum = sum(weights.get(mt, 0.0) for mt in percentiles)
    if weight_sum <= 0:
        # 필수 3개가 항상 available 이므로 이론상 도달 불가 — 설정값(가중치 0 오입력)
        # 방어용으로만 남긴다.
        return _blocked("가중치 합이 0 이하 — 설정값(가중치)을 확인해야 한다")

    score = 0.0
    parts: list[str] = []
    effective_weights: dict[str, float] = {}
    for mt in METRIC_TYPES:  # 항상 같은 순서 — 근거 문자열의 재현성
        if mt not in percentiles:
            continue
        w = weights.get(mt, 0.0) / weight_sum
        effective_weights[mt] = w
        score += w * percentiles[mt]
        parts.append(f"{w:.3f}×percentile({mt})={w:.3f}×{_fmt(percentiles[mt])}")

    reason = " + ".join(parts) + f" = {_fmt(score)} (0~100)"
    if excluded:
        detail = "; ".join(f"{mt} 제외({why})" for mt, why in excluded.items())
        reason += f"  ※ {detail} — 가중치 재정규화(제외 전 가중치 합 {weight_sum:.3f})"

    rounded = round(score, 2)
    score_inputs = {
        "metrics": {mt: _metric_dict(metrics.get(mt)) for mt in METRIC_TYPES},
        "percentiles": {mt: round(p, 4) for mt, p in percentiles.items()},
        "populationSizes": {mt: len(populations.get(mt, [])) for mt in METRIC_TYPES},
        "weights": dict(weights),
        "effectiveWeights": {mt: round(w, 4) for mt, w in effective_weights.items()},
        "excluded": excluded,
        "threshold": threshold,
    }
    return OpportunityScore(
        score=rounded,
        status=STATUS_OK,
        reason=reason,
        score_inputs=score_inputs,
        above_threshold=rounded >= threshold,
    )
