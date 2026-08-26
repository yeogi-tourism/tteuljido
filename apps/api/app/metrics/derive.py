"""TTJ015 — 파생지표 계산식 (F-D4). **DB 를 모르는 순수 함수만 둔다.**

배치 진입점은 `app/metrics/derive_metrics.py` 다 (`places/matching.py` ↔ `places/dedupe.py`
와 같은 분리). 여기 있는 함수는 전부 "입력값 → `Derived(value, formula, status)`" 뿐이라
DB 없이 그대로 검산할 수 있다.

**완료 조건이 "화면의 모든 파생지표에 산출 근거가 표시됨"이라, 모든 함수가 값과 함께
`formula` 문자열을 만든다.** 변수명이 아니라 **대입된 실제 값**을 적는다 — 화면에서
`(120-100)/100=0.20` 처럼 그대로 보여줄 수 있어야 하기 때문이다.

---

## 스펙(F-D4)과 실측이 어긋나 고친 곳 — 3건

### 1. `concentration_risk` 의 분모를 바꿨다 (스펙: 과거 90일 평균 → 실제: 같은 예측창 평균)

F-D4 원문은 `max(향후 30일 집중률) / 과거 90일 평균 집중률` 인데, **분모를 만들 데이터가
존재하지 않는다.** A3(`tatsCnctrRatedList`)는 기간 파라미터가 없고 응답이 **호출한 날부터
앞으로 27~30일** 뿐이다 (실측 2026-08-19, `API_FETCH_LOG` 원본 확인 — `baseYmd` 최솟값이
호출일과 같다). 과거 집중률은 이 API 로도, 다른 15종으로도 받을 수 없다.

TTJ016(스케줄링)으로 매일 모으면 `target_date` 가 과거인 행이 쌓이긴 하지만 그건
**과거의 관측치가 아니라 과거에 했던 예측**이고, 90일을 채우는 데 90일이 걸린다.
공모전 일정 안에서는 영원히 `no_data` 가 된다 — F-O1 가중치 0.15 가 통째로 죽는다.

그래서 기준선을 **같은 예측창의 평균**으로 바꿨다. 지표의 의미("특정일에 얼마나
쏠리는가")는 그대로고, 임계값 `1.3`(F-O3 분산 제안 기준)도 그대로 쓸 수 있다.
어느 기준선을 썼는지는 `formula` 문자열에 명시된다.

### 2. `diversity_gap` 의 범위 (스펙 −1~1 ↔ `norm()` 정의 0~100)

F-D4 는 식을 `norm(전국 중앙값) − norm(해당 지역)` 으로 쓰고 범위를 `−1~1` 이라 적었는데,
같은 문서가 `norm(x)` 를 **0~100 스케일**로 정의한다. 그대로 빼면 −100~100 이다.
문서에 적힌 **범위** 쪽을 살려 `/100` 을 넣었다 — 부호(양수=다양성 부족)와 대소 관계가
지표의 의미이고, F-O1 이 이 값을 다시 `norm()` 하므로 스케일 자체는 하위 계산에 영향이 없다.

### 3. `theme_fit` 의 "커버리지 보정" 을 분모 보정으로 정의했다

F-D4 는 `검증된 해당 테마 장소 수 / 지역 총 장소 수 × 커버리지 보정` 이라고만 적고
보정이 뭔지 정의하지 않았다. 실측으로 드러난 문제가 보정이 필요한 이유 그대로다:

- 분자(`PLACE_THEME`)와 분모(`PLACE`)가 **다른 모집단**이다. `PLACE` 는 데모 지역 2곳만
  수집돼 있고(433행), `PLACE_THEME` 는 테마 API 특성상 전국이 들어와 있다(3,626행).
- `PLACE_THEME` 3,626행 중 **3,447행이 `place_id IS NULL`** 이다 (TTJ013 재매칭 후에도).
  ID 공간이 다르거나(A7 고캠핑) `PLACE` 가 안 담는 관광타입이라 못 붙은 행들이다.
  이 장소들은 **실재하지만 우리 `PLACE` 에 없다.**

즉 분모(`지역 총 장소 수`)가 그 지역의 장소를 다 담고 있지 않다. 그래서 **테마 소스에만
있고 `PLACE` 에는 없는 장소를 분모에 더한다** — 그게 여기서 말하는 커버리지 보정이다.
이렇게 하면 분자 ⊆ 분모가 보장돼 **결과가 0~1 을 벗어나지 않는다**. 보정 없이 나누면
춘천 `반려동물` 이 75/336 처럼 보이지만, 그중 53곳은 애초에 분모에 없는 장소다.

`PLACE` 가 한 행도 없는 지역은 `unavailable` 로 남긴다 — 보정으로도 못 메운다
(분모가 미연결 테마장소뿐이면 결과가 항상 1.0 이 되는 무의미한 값이 나온다).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from statistics import median

# F-D4 demand_score 가중치. 키는 그룹명이고, 그룹 → 원본 metric_type 은 GROUP_CODES 참조.
DEMAND_WEIGHTS: dict[str, float] = {"수요": 0.5, "수요강도": 0.3, "다양성": 0.2}

# A13·A14·A15 는 각각 두세 개의 코드값을 내놓는다 (`collect_demand.py` 설계결정 2).
# F-D4 의 `norm(수요)`·`norm(수요강도)`·`norm(다양성)` 은 그 묶음 단위라, 먼저 **단순
# 평균**으로 그룹값을 만든 뒤 정규화한다. 가중평균을 쓰지 않는 이유: API 가 이미 합성치를
# 주므로(하위지표 나열이 아님) 구성비를 우리가 다시 정할 근거가 없다.
GROUP_CODES: dict[str, tuple[str, ...]] = {
    "수요": ("11", "12"),          # A13 관광서비스수요 · 문화자원수요
    "수요강도": ("21", "22"),       # A14 관광체류강도 · 관광소비강도
    "다양성": ("31", "32", "33"),   # A15 관광객 · 관광소비 · 국제 다양성
}

DIVERSITY_GROUP = "다양성"

# `metric_type` 값. 파생은 전부 여기서만 만든다.
MT_VISITOR_CHANGE_RATE = "visitor_change_rate"
MT_DEMAND_SCORE = "demand_score"
MT_DIVERSITY_GAP = "diversity_gap"
MT_CONCENTRATION_RISK = "concentration_risk"
MT_THEME_FIT_PREFIX = "theme_fit:"

# `METRIC_SNAPSHOT.formula` 는 varchar(500) 이다. 넘치면 잘라서라도 값은 저장한다 —
# 근거 문자열 때문에 지표 자체가 안 들어가는 게 더 나쁘다.
FORMULA_MAX_LEN = 500

STATUS_OK = "ok"
STATUS_NO_DATA = "no_data"        # 입력 행 자체가 없다
STATUS_UNAVAILABLE = "unavailable"  # 입력은 있는데 계산이 불가능하다 (0 으로 나눔 등)


@dataclass(frozen=True)
class Derived:
    """파생지표 1건. `value` 는 `status != "ok"` 면 `None` 이다."""

    value: Decimal | None
    formula: str
    status: str

    def __post_init__(self) -> None:
        if len(self.formula) > FORMULA_MAX_LEN:
            object.__setattr__(self, "formula", self.formula[: FORMULA_MAX_LEN - 1] + "…")


def theme_fit_metric_type(theme: str) -> str:
    """`theme_fit:웰니스` 처럼 테마명을 접미사로 붙인다.

    `METRIC_SNAPSHOT` 에는 테마 차원이 없는데 F-O2 가 "`theme_fit` 내림차순 상위 3개"를
    요구하므로 지역당 테마별 값이 필요하다. 테이블에 컬럼을 더하는 대신 `metric_type`
    에 담는 이유: 파생지표는 이미 이 컬럼으로 구분되고, 테마는 `PLACE_THEME.theme`
    varchar(10) 이라 `theme_fit:` 접두어를 붙여도 varchar(32) 안에 들어간다.
    """
    return f"{MT_THEME_FIT_PREFIX}{theme}"


# ---------------------------------------------------------------- 정규화

def minmax_norm(value: float, lo: float, hi: float) -> float:
    """전국 분포 기준 min-max 정규화 → 0~100 (F-D4 각주).

    **비교 화면(S3)도 반드시 이 함수를 쓴다** — 화면마다 다른 정규화를 쓰면 같은 지역의
    같은 지표가 화면에 따라 다른 값으로 보인다.

    `hi == lo`(전 지역이 같은 값)면 순위 정보가 아예 없다. 0 이나 100 으로 몰면 "최하위"·
    "최상위"라는 없는 정보를 만들어 내므로 중앙값 50.0 을 준다.
    """
    if hi <= lo:
        return 50.0
    return (value - lo) / (hi - lo) * 100.0


def _fmt(x: float, digits: int = 2) -> str:
    return f"{x:,.{digits}f}"


# ---------------------------------------------------------------- 1. 증감률

def visitor_change_rate(
    current_total: float,
    previous_total: float,
    current_label: str,
    previous_label: str,
    shared_days: int,
) -> Derived:
    """방문자 증감률 = (당월 − 전년 동월) / 전년 동월 × 100.

    **스펙은 "당월"이라고 쓰지만 `METRIC_SNAPSHOT` 의 `visitor_count` 는 일 단위다**
    (A2 `locgoRegnVisitrDDList`, TTJ006). 그래서 배치가 두 해에 **공통으로 적재된 날짜만**
    골라 합계를 낸 뒤 이 함수에 넘긴다 — 한쪽 달만 일부 적재된 상태에서 월 전체를 비교하면
    적재량 차이가 그대로 증감률로 둔갑한다. 어떤 날짜를 썼는지는 `formula` 에 남는다.
    """
    if previous_total == 0:
        return Derived(
            None,
            f"전년 동월({previous_label}) 방문자 합계가 0 — 증감률 정의 불가 (0%가 아니다)",
            STATUS_UNAVAILABLE,
        )
    rate = (current_total - previous_total) / previous_total * 100.0
    formula = (
        f"({_fmt(current_total)} − {_fmt(previous_total)}) / {_fmt(previous_total)} × 100"
        f" = {_fmt(rate)}%"
        f"  [{current_label} vs {previous_label}, 양쪽 모두 적재된 {shared_days}일 합계]"
    )
    return Derived(Decimal(f"{rate:.4f}"), formula, STATUS_OK)


# ---------------------------------------------------------------- 2. 수요 종합점수

def demand_score(
    group_values: dict[str, float],
    group_ranges: dict[str, tuple[float, float]],
) -> Derived:
    """수요 종합점수 = 0.5×norm(수요) + 0.3×norm(수요강도) + 0.2×norm(다양성) → 0~100.

    `group_values` 에 없는 그룹은 결측이다. F-D4 결측 규칙대로 **가용 지표만으로 가중치를
    재정규화**하고 그 사실을 `formula` 에 적는다 (`METRIC_SNAPSHOT` 에 `note` 컬럼이 없어
    `formula` 가 그 역할까지 겸한다).
    """
    available = {g: v for g, v in group_values.items() if g in DEMAND_WEIGHTS}
    if not available:
        return Derived(None, "구성 지표(수요·수요강도·다양성) 전부 결측", STATUS_NO_DATA)

    weight_sum = sum(DEMAND_WEIGHTS[g] for g in available)
    parts: list[str] = []
    score = 0.0
    for group in DEMAND_WEIGHTS:  # 항상 같은 순서로 — 근거 문자열의 재현성
        if group not in available:
            continue
        lo, hi = group_ranges[group]
        n = minmax_norm(available[group], lo, hi)
        w = DEMAND_WEIGHTS[group] / weight_sum
        score += w * n
        parts.append(f"{w:.3f}×norm({group} {_fmt(available[group])})={w:.3f}×{_fmt(n)}")

    formula = " + ".join(parts) + f" = {_fmt(score)} (0~100)"
    missing = [g for g in DEMAND_WEIGHTS if g not in available]
    if missing:
        formula += (
            f"  ※ 일부 지표 제외({'·'.join(missing)}) — 가용 지표만으로 가중치 재정규화"
            f"(원 가중치 합 {weight_sum:.1f})"
        )
    return Derived(Decimal(f"{score:.4f}"), formula, STATUS_OK)


# ---------------------------------------------------------------- 3. 다양성 보완도

def diversity_gap(
    region_value: float,
    national_values: list[float],
    lo: float,
    hi: float,
) -> Derived:
    """다양성 보완도 = (norm(전국 중앙값) − norm(해당 지역)) / 100 → −1~1.

    양수 = 전국 중앙값보다 다양성이 부족 = 신규 테마 여지 (F-D4).
    `/100` 을 넣은 이유는 이 모듈 상단 "스펙과 실측이 어긋나 고친 곳 2" 참고.
    """
    if not national_values:
        return Derived(None, "전국 다양성 분포가 비어 있어 중앙값을 낼 수 없다", STATUS_NO_DATA)

    med = median(national_values)
    n_med = minmax_norm(med, lo, hi)
    n_region = minmax_norm(region_value, lo, hi)
    gap = (n_med - n_region) / 100.0
    formula = (
        f"(norm(전국 중앙값 {_fmt(med)})={_fmt(n_med)} − norm(해당 지역 {_fmt(region_value)})"
        f"={_fmt(n_region)}) / 100 = {gap:+.3f}"
        f"  [전국 {len(national_values)}개 지역, 정규화 범위 {_fmt(lo)}~{_fmt(hi)}]"
    )
    return Derived(Decimal(f"{gap:.4f}"), formula, STATUS_OK)


# ---------------------------------------------------------------- 4. 집중 위험도

def concentration_risk(
    window_values: list[float],
    base_label: str,
    peak_label: str,
) -> Derived:
    """집중 위험도 = max(예측 30일 집중률) / 예측창 평균 집중률 → 배수. `≥ 1.3` 이면 F-O3 대상.

    분모가 F-D4 원문("과거 90일 평균")과 다른 이유는 이 모듈 상단 "스펙과 실측이 어긋나
    고친 곳 1" 참고 — 그 데이터는 A3 로 받을 수 없다.
    """
    values = [v for v in window_values if v is not None]
    if not values:
        return Derived(None, "예측창에 집중률 값이 없다", STATUS_NO_DATA)

    baseline = sum(values) / len(values)
    if baseline == 0:
        return Derived(None, "예측창 평균 집중률이 0 — 배수 정의 불가", STATUS_UNAVAILABLE)

    peak = max(values)
    risk = peak / baseline
    formula = (
        f"max({_fmt(peak)}, {peak_label}) / 예측창 평균({_fmt(baseline)}, {len(values)}일)"
        f" = {risk:.3f}배"
        f"  [{base_label} 기준 예측창. F-D4 원문의 '과거 90일 평균'은 A3 가 과거를 주지 않아"
        f" 산출 불가 — 같은 예측창 평균을 기준선으로 사용]"
    )
    return Derived(Decimal(f"{risk:.4f}"), formula, STATUS_OK)


# ---------------------------------------------------------------- 5. 테마 적합도

def theme_fit(
    theme: str,
    theme_places: int,
    linked_places: int,
    region_places: int,
) -> Derived:
    """테마 적합도 = 검증 테마장소 수 / (지역 장소 수 + 미연결 테마장소 수) → 0~1.

    분모의 `+ 미연결 테마장소 수` 가 F-D4 가 말한 "커버리지 보정"이다 — 정의 근거는 이
    모듈 상단 "스펙과 실측이 어긋나 고친 곳 3" 참고.

    `theme_places` 는 `PLACE_THEME.verified = true` 인 행만 세서 넘긴다 (F-D4).
    `linked_places` 는 그중 `place_id IS NOT NULL` 인 수다.
    """
    unlinked = theme_places - linked_places
    if theme_places <= 0:
        return Derived(None, f"[{theme}] 검증된 테마 장소가 0곳", STATUS_NO_DATA)
    if region_places <= 0:
        return Derived(
            None,
            f"[{theme}] 이 지역의 `PLACE` 가 0행 — 분모를 만들 수 없다"
            f" (테마 장소 {theme_places}곳은 있으나 지역 장소 목록이 미수집)",
            STATUS_UNAVAILABLE,
        )

    denominator = region_places + unlinked
    fit = theme_places / denominator
    if unlinked > 0:
        formula = (
            f"[{theme}] 검증 테마장소 {theme_places} / (지역 장소 {region_places}"
            f" + 커버리지 보정 {unlinked}) = {theme_places}/{denominator} = {fit:.3f}"
            f"  [테마장소 {unlinked}곳이 PLACE 에 없어 분모에 더함 — 연결 {linked_places}/{theme_places}]"
        )
    else:
        formula = (
            f"[{theme}] 검증 테마장소 {theme_places} / 지역 장소 {region_places} = {fit:.3f}"
            f"  [테마장소 전부 PLACE 에 연결됨 — 커버리지 보정 없음]"
        )
    return Derived(Decimal(f"{fit:.4f}"), formula, STATUS_OK)
