"""TTJ019·TTJ020 — 기회 시그널 산출(F-O1) · 테마 후보 추론(F-O2) 조회·배치 진입점.

## TTJ019 (F-O1)

`app/opportunities/scoring.py`(순수 함수, DB 비의존)를 이 모듈이 감싼다 — `app/metrics/
derive.py` ↔ `derive_metrics.py`, `app/places/matching.py` ↔ `dedupe.py`와 같은 분리
원칙이다. 이 모듈이 하는 일은 셋뿐이다:

1. 지역의 파생지표 4종 최신 스냅샷을 모아 `scoring.MetricInput`으로 옮긴다
   (`app/metrics/service.py::latest_snapshot()` 재사용 — `trends/service.py`(TTJ017)와
   "최신"의 기준이 같다, `base_date` 내림차순).
2. 지표별 전국 분포를 모은다(`app/metrics/service.py::national_values()` 재사용 —
   `trends/service.py::compare_regions()`(TTJ018)와 정규화 모집단이 같다).
3. 위 둘을 `scoring.compute_opportunity_score()`에 넘긴다.

~~`OPPORTUNITY_CARD` 테이블은 아직 없다~~ → **2026-08-28 TTJ022가 만들었다**
(`app/opportunities/models.py`). `compute_score()`/`compute_all_scores()`는 여전히
저장하지 않는다 — 맨 아래 `generate_cards()`(TTJ022)가 이 함수들의 반환값
(`scoring.OpportunityScore.score_inputs`)을 그대로 `OPPORTUNITY_CARD.score_inputs`에
넣어 재현성을 이어간다.

## TTJ021 (F-O3)

`app/opportunities/distribution.py`(순수 함수, DB 비의존)를 감싼다 — 같은 분리 원칙.
`get_dispersion_opportunities()`가 하는 일:

1. 지역 게이팅 — `metrics/service.py::latest_snapshot()`으로 그 지역의 최신
   `concentration_risk`를 가져와 `status == "ok"` 이고 값이 `CONCENTRATION_RISK_THRESHOLD`
   (1.3) 이상인지만 본다(절대값 비교, 백분위 아님 — `distribution.py` 결정 1).
   미달이면 계산 자체를 시도하지 않고 사유만 돌려준다(F-O2의 `is_place_collected()`
   게이팅과 같은 패턴).
2. `PLACE_HUB`·`PLACE_RELATION` 각각 지역별 **최신 `base_ym`** 행만 조회
   (`_latest_place_hub_rows()`·`_latest_place_relation_rows()`) — 둘 다 월 1회 갱신이고
   달마다 쌓이므로 최신 한 달만 써야 한다(`data-model.md` 두 테이블 절).
3. `PLACE_HUB`는 **전 지역** 최신값을 한 번 더 모아 `known_hub_codes`(전역 "이미 알려진
   중심" 집합)를 만든다 — 연관 장소가 타 시군구일 수 있어(춘천 118/1,398, 곡성 101/168)
   그 지역 것만 보면 안 된다(`distribution.py` 결정 3).
4. `distribution.select_dispersion_hubs()`(순수, F-O3 1~3단계)로 선정.

~~`OPPORTUNITY_CARD`에 어떻게 담을지는 TTJ022가 정한다~~ → **`cards.py::
build_dispersion_card()`가 이 함수의 반환값(`RegionDispersionResult`)을 카드 1장으로
접는다**(지역당 1장, 결정 4 — 중심을 상한만큼만 담는다). `get_dispersion_opportunities()`
자체는 여전히 저장하지 않는다(순수 조회). HTTP 엔드포인트도 아직 없다(TTJ023 몫,
`router.py`·`schema.py` 계속 빈 파일). 실측 검증은 `scripts/dispersion_opportunity_smoke.py`
(F-O3 자체)·`scripts/opportunity_card_smoke.py`(카드 조립, TTJ022).

## TTJ020 (F-O2)

`app/opportunities/themes.py`(순수 함수 + LLM 프롬프트 조립, DB 비의존)를 감싼다 —
같은 분리 원칙. `infer_theme_candidates()`가 하는 일:

1. 지역 게이팅 — `metrics/service.py::is_place_collected()`로 `PLACE` 미수집 지역이면
   집계 자체를 시도하지 않고 사유만 돌려준다(`themes.py` 모듈 docstring 결정 3).
2. `PLACE_THEME` GROUP BY로 지역·테마별 집계(`_theme_aggregates()`) + 저장된
   `theme_fit:{테마}` 최신 스냅샷(`metrics/service.py::latest_snapshot()` 재사용,
   TTJ019와 "최신"의 기준이 같다) → `themes.ThemeAggregate`.
3. `themes.select_theme_candidates()`(순수, F-O2 2~3단계)로 후보 선정.
4. 후보로 뽑힌 테마에 한해서만 근거 장소를 조회(`_evidence_places()`)하고
   `themes.build_theme_prompt()` → LLM 호출 → `themes.parse_theme_pitch_result()`.

~~`OPPORTUNITY_CARD`에 테마 후보를 넣을지는 TTJ022가 정한다~~ → **`cards.py::
build_theme_card()`가 후보 1건 = 카드 1장으로 조립한다**(`product_format=체류시간
연장형`, 결정 2). `infer_theme_candidates()` 자체는 여전히 저장하지 않는다.

**HTTP 엔드포인트도 아직 없다** — `GET /api/opportunities`(TTJ023 목록/필터)는
`app/opportunities/router.py`·`schema.py`가 계속 빈 파일이라(`main.py` 미등록) 다음
세션 몫이다. 실측 검증은 `scripts/opportunity_score_smoke.py`(TTJ019)·
`scripts/theme_candidate_smoke.py`(TTJ020)·`scripts/dispersion_opportunity_smoke.py`
(TTJ021)·`scripts/opportunity_card_smoke.py`(TTJ022, 카드 생성·재현성·upsert)로 한다.

## TTJ022 (F-O4) — 카드 생성·중복 방지

맨 아래 `generate_cards()`가 이 파일의 나머지 함수(F-O1·F-O2·F-O3)를 조합해 실제
`OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE` 행을 만든다. 새 판단은 두 가지뿐이다(순수 조립
규칙은 전부 `app/opportunities/cards.py`에 있다, DB 비의존):

1. **어느 지역을 카드 생성 대상으로 볼지** — `compute_all_scores()`로 전 지역 F-O1
   점수를 구하고 `status=="ok" and above_threshold`인 지역만 이어서 F-O2·F-O3를
   호출한다(`cards.py` "결정 1" — F-O1이 카드 생성 자체의 게이트).
2. **upsert·정리** — `dedup_key`로 기존 카드를 찾아 있으면 갱신(+ `score_delta` 계산,
   F-O4 재알림 판정), 없으면 생성. 이번 실행에서 재생성되지 않은 기존 카드(게이팅
   조건이 더 이상 안 맞아 사라진 것)는 **삭제**한다 — `data-model.md`가 이 테이블을
   "캐시성"이라고 명시했으므로(4.3 결정), 조건이 바뀐 뒤에도 낡은 카드가 영구히
   남아 있으면 캐시가 아니라 이력이 되어 버린다. 카드별 `OPPORTUNITY_PLACE`는 항상
   전량 교체(관계 재할당, `cascade="all, delete-orphan"`)한다.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.metrics.derive import MT_CONCENTRATION_RISK, theme_fit_metric_type
from app.metrics.models import MetricSnapshot
from app.metrics.service import is_place_collected, latest_snapshot, national_values
from app.opportunities import cards, distribution, notifications, scoring, themes
from app.opportunities.models import (
    Notification,
    OpportunityCard,
    OpportunityCardRead,
    OpportunityPlace,
)
from app.places.models import PlaceHub, PlaceRelation, PlaceTheme
from app.regions.models import Region
from app.shared.exceptions import NotFound, ValidationFailed
from app.shared.llm.factory import get_llm_client


def _to_metric_input(snapshot: MetricSnapshot | None) -> scoring.MetricInput:
    if snapshot is None:
        return scoring.MetricInput(value=None, status="no_data", as_of=None)
    return scoring.MetricInput(
        value=float(snapshot.value) if snapshot.value is not None else None,
        status=snapshot.status,
        as_of=snapshot.target_date.isoformat() if snapshot.target_date else None,
    )


def _latest_by_region(db: Session, metric_type: str) -> dict[uuid.UUID, scoring.MetricInput]:
    """`metric_type`의 지역별 최신 스냅샷(`base_date` 내림차순 1건) — 한 번의 쿼리.

    `national_values()`(`app/metrics/service.py`)와 같은 윈도우함수 패턴이다.
    `compute_all_scores()`가 269개 지역 × 4개 지표를 개별 조회(N+1, 최대 1,076건)하지
    않도록 하기 위해서다 — 단일 지역 조회(`compute_score()`)는 `latest_snapshot()`을
    그대로 쓴다(그쪽은 1지역 × 4지표라 N+1 부담이 없다).
    """
    ranked = (
        select(
            MetricSnapshot.region_id,
            MetricSnapshot.value,
            MetricSnapshot.status,
            MetricSnapshot.target_date,
            func.row_number()
            .over(
                partition_by=MetricSnapshot.region_id,
                order_by=(MetricSnapshot.base_date.desc(), MetricSnapshot.target_date.desc()),
            )
            .label("rn"),
        )
        .where(MetricSnapshot.metric_type == metric_type)
        .subquery()
    )
    rows = db.execute(
        select(ranked.c.region_id, ranked.c.value, ranked.c.status, ranked.c.target_date)
        .select_from(ranked)
        .where(ranked.c.rn == 1)
    ).all()

    result: dict[uuid.UUID, scoring.MetricInput] = {}
    for region_id, value, status, target_date in rows:
        result[region_id] = scoring.MetricInput(
            value=float(value) if value is not None else None,
            status=status,
            as_of=target_date.isoformat() if target_date else None,
        )
    return result


def compute_score(db: Session, ldong_code: str) -> tuple[Region, scoring.OpportunityScore]:
    """지역 1곳의 F-O1 점수. `ldong_code`가 `REGION`에 없으면 404 (`trends/service.py`와 동일 원칙)."""
    region = db.scalar(select(Region).where(Region.ldong_code == ldong_code))
    if region is None:
        raise NotFound(f"지역을 찾을 수 없습니다: {ldong_code}")

    metrics = {
        mt: _to_metric_input(latest_snapshot(db, region.id, mt)) for mt in scoring.METRIC_TYPES
    }
    populations = {mt: national_values(db, mt) for mt in scoring.METRIC_TYPES}
    score = scoring.compute_opportunity_score(
        metrics, populations, settings.opportunity_weights, settings.OPPORTUNITY_SCORE_THRESHOLD
    )
    return region, score


def compute_all_scores(db: Session) -> list[tuple[Region, scoring.OpportunityScore]]:
    """전 지역 F-O1 점수 — TTJ022(카드 생성) 배치가 쓸 진입점.

    지역별 반복 조회(`compute_score()`를 269번) 대신 지표별로 한 번씩만 쿼리해
    메모리에서 조합한다(`_latest_by_region()`).
    """
    regions = db.scalars(select(Region)).all()
    per_metric = {mt: _latest_by_region(db, mt) for mt in scoring.METRIC_TYPES}
    populations = {mt: national_values(db, mt) for mt in scoring.METRIC_TYPES}
    weights = settings.opportunity_weights
    threshold = settings.OPPORTUNITY_SCORE_THRESHOLD

    empty = scoring.MetricInput(value=None, status="no_data", as_of=None)
    results: list[tuple[Region, scoring.OpportunityScore]] = []
    for region in regions:
        metrics = {mt: per_metric[mt].get(region.id, empty) for mt in scoring.METRIC_TYPES}
        score = scoring.compute_opportunity_score(metrics, populations, weights, threshold)
        results.append((region, score))
    return results


# ================================================================== TTJ020 (F-O2)


@dataclass(frozen=True)
class ThemeCandidateResult:
    """후보 테마 1건 — 결정적 부분(테마·순위·근거 장소)과 비결정 부분(`pitch`)이

    한 dataclass에 같이 있지만, 어느 쪽이 재현성 보장 대상인지는 `themes.py` 모듈
    docstring "결정 5"에 명시돼 있다: `evidence_places`까지는 결정적, `pitch`는 아니다.
    """

    theme: str
    rank: int
    verified_count: int
    theme_fit_value: float
    theme_fit_formula: str | None
    evidence_places: list[themes.ThemeEvidencePlace]
    pitch: themes.ThemePitchResult


@dataclass(frozen=True)
class RegionThemeCandidates:
    """`infer_theme_candidates()` 반환값. `gated=True`면 `candidates`·`excluded`가

    둘 다 빈 리스트다 — "테마가 하나도 없다"와 "이 지역은 애초에 계산 대상이 아니다"를
    호출부가 구분할 수 있게 한다(`api-contract.md` `status`/`note` 관례와 같은 취지).
    """

    region: Region
    candidates: list[ThemeCandidateResult]
    excluded: list[themes.ExcludedTheme]
    gated: bool
    gated_reason: str | None


def _theme_aggregates(db: Session, region: Region) -> list[themes.ThemeAggregate]:
    """지역 1곳의 테마별 집계(`PLACE_THEME` GROUP BY) + 저장된 `theme_fit` 스냅샷.

    `theme_fit` 스냅샷이 아예 없는 (지역, 테마) 조합도 있을 수 있다 — `derive_theme_fit`
    (TTJ015)은 `region_id IS NOT NULL`인 검증 행이 있는 조합만 계산하므로, 이 GROUP BY
    자체가 그 전제를 만족한다(둘 다 같은 `PlaceTheme.verified=true, region_id=region.id`
    조건). 그래도 시점 차이(수집은 방금, 파생 배치는 아직 안 돌았다) 대비 `theme_fit_status
    ="missing"`(스냅샷 자체 없음) 분기를 남겨 둔다 — `themes.select_theme_candidates()`가
    `"ok"`가 아닌 모든 상태를 동일하게 자격 미달로 처리한다.
    """
    rows = db.execute(
        select(
            PlaceTheme.theme,
            func.count().label("verified"),
            func.count(PlaceTheme.place_id).label("linked"),
        )
        .where(PlaceTheme.region_id == region.id, PlaceTheme.verified.is_(True))
        .group_by(PlaceTheme.theme)
    ).all()

    aggregates: list[themes.ThemeAggregate] = []
    for theme, verified, linked in rows:
        snapshot = latest_snapshot(db, region.id, theme_fit_metric_type(theme))
        if snapshot is None:
            fit_value, fit_status, fit_formula = None, "missing", None
        else:
            fit_value = float(snapshot.value) if snapshot.value is not None else None
            fit_status = snapshot.status
            fit_formula = snapshot.formula
        aggregates.append(
            themes.ThemeAggregate(
                theme=theme,
                verified_count=verified,
                linked_count=linked,
                theme_fit_value=fit_value,
                theme_fit_status=fit_status,
                theme_fit_formula=fit_formula,
            )
        )
    return aggregates


def _evidence_places(
    db: Session, region: Region, theme: str, limit: int
) -> list[themes.ThemeEvidencePlace]:
    """근거 장소 목록 — `PLACE_THEME.place_id`가 연결됐으면 `Place.name`(정본 명칭),

    안 됐으면(A7·A8은 구조적으로 항상 NULL, `places/models.py::PlaceTheme` 문서화된 대로)
    `source_name`을 쓴다. **이름이 같은 행은 하나로 합친다** — 서로 다른
    `source_content_id`가 같은 이름을 낼 수 있는데(드물지만 가능), 중복 이름이 LLM
    스키마 `enum`에 그대로 들어가면 프롬프트가 불필요하게 헷갈린다.
    """
    rows = db.scalars(
        select(PlaceTheme)
        .where(
            PlaceTheme.region_id == region.id,
            PlaceTheme.theme == theme,
            PlaceTheme.verified.is_(True),
        )
        .order_by(PlaceTheme.source_name)
    ).all()

    seen: set[str] = set()
    result: list[themes.ThemeEvidencePlace] = []
    for row in rows:
        name = row.place.name if row.place is not None else row.source_name
        if name in seen:
            continue
        seen.add(name)
        result.append(
            themes.ThemeEvidencePlace(
                name=name,
                source_api=row.source_api,
                sub_theme_name=row.sub_theme_name,
                linked_to_place=row.place_id is not None,
                place_id=row.place_id,
                evidence_id=f"{row.source_api}:{row.source_content_id}",
            )
        )
        if len(result) >= limit:
            break
    return result


def infer_theme_candidates(
    db: Session, ldong_code: str, *, call_llm: bool = True, org_id=None
) -> RegionThemeCandidates:
    """지역 1곳의 F-O2 테마 후보. `ldong_code`가 `REGION`에 없으면 404 (TTJ017과 동일 원칙).

    `call_llm=False`면 후보 선정·근거 장소 조회까지만 하고 LLM을 부르지 않는다 —
    `themes.py` "결정 5"가 나눈 대로 결정적 부분만 확인하고 싶을 때(재현성 테스트,
    LLM 예산 절약) 쓴다. `pitch`는 `status="skipped"`로 채워진다.
    """
    region = db.scalar(select(Region).where(Region.ldong_code == ldong_code))
    if region is None:
        raise NotFound(f"지역을 찾을 수 없습니다: {ldong_code}")

    if not is_place_collected(ldong_code):
        return RegionThemeCandidates(
            region=region,
            candidates=[],
            excluded=[],
            gated=True,
            gated_reason=(
                "PLACE 미수집 지역 — 테마 화면은 PLACE 수집 대상(춘천·곡성)으로 제한된다"
                " (TTJ014 결정, api-contract.md 트렌드 대시보드 절 · themes.py 결정 3)"
            ),
        )

    aggregates = _theme_aggregates(db, region)
    top, excluded = themes.select_theme_candidates(
        aggregates, settings.THEME_MIN_PLACES, settings.THEME_CANDIDATE_LIMIT
    )

    results: list[ThemeCandidateResult] = []
    for candidate in top:
        evidence = _evidence_places(db, region, candidate.theme, settings.THEME_EVIDENCE_LIMIT)

        if call_llm:
            system, user, schema = themes.build_theme_prompt(
                region.sigungu_name, candidate.theme, evidence
            )
            from app.observability.service import LoggedLLMClient
            from app.proposals import prompt_service
            template = prompt_service.get_active_prompt(db, "generate_theme_pitch")
            client = LoggedLLMClient(
                get_llm_client(), db, org_id=org_id, template=template,
                feature="generate_theme_pitch",
                evidence_ids=[p.evidence_id for p in evidence if p.evidence_id],
            )
            llm_result = client.generate(
                system=system,
                user=user,
                schema=schema,
                profile=themes.THEME_PITCH_PROFILE,
                max_output_tokens=themes.THEME_PITCH_MAX_OUTPUT_TOKENS,
            )
            pitch = themes.parse_theme_pitch_result(llm_result, evidence)
        else:
            pitch = themes.ThemePitchResult(
                status="skipped",
                pitch=None,
                used_place_names=[],
                dropped_place_names=[],
                model="",
                stop_reason="",
                note="call_llm=False — 근거 집합만 계산, LLM 미호출",
            )

        results.append(
            ThemeCandidateResult(
                theme=candidate.theme,
                rank=candidate.rank,
                verified_count=candidate.verified_count,
                theme_fit_value=candidate.theme_fit_value,
                theme_fit_formula=candidate.theme_fit_formula,
                evidence_places=evidence,
                pitch=pitch,
            )
        )

    return RegionThemeCandidates(
        region=region, candidates=results, excluded=excluded, gated=False, gated_reason=None
    )


# ================================================================== TTJ021 (F-O3)


@dataclass(frozen=True)
class RegionDispersionResult:
    """`get_dispersion_opportunities()` 반환값. `gated=True`면 `hubs`·`excluded_hubs`가

    둘 다 빈 리스트다 — "게이팅 미달(집중률 낮음/데이터 없음)"과 "게이팅은 통과했는데
    중심이 하나도 안 남음"을 호출부가 구분할 수 있게 한다(`RegionThemeCandidates`와
    같은 패턴).
    """

    region: Region
    concentration_risk: float | None
    concentration_as_of: str | None
    gated: bool
    gated_reason: str | None
    hub_basis: str | None  # distribution.select_dispersion_hubs()의 basis (결정 2)
    hubs: list[distribution.DispersionHub]
    excluded_hubs: list[distribution.ExcludedHub]


def _latest_place_hub_rows(db: Session, region_id: uuid.UUID | None = None) -> list[PlaceHub]:
    """`PLACE_HUB`의 지역별 **최신 `base_ym`** 행 전체(달마다 쌓이므로 최신 한 달만).

    `region_id`를 주면 그 지역만, 생략하면 전 지역(TTJ021 결정 3의 `known_hub_codes`용).
    """
    latest_ym = (
        select(PlaceHub.region_id, func.max(PlaceHub.base_ym).label("max_ym"))
        .group_by(PlaceHub.region_id)
        .subquery()
    )
    query = select(PlaceHub).join(
        latest_ym,
        (PlaceHub.region_id == latest_ym.c.region_id) & (PlaceHub.base_ym == latest_ym.c.max_ym),
    )
    if region_id is not None:
        query = query.where(PlaceHub.region_id == region_id)
    return list(db.scalars(query).all())


def _latest_place_relation_rows(db: Session, region_id: uuid.UUID) -> list[PlaceRelation]:
    """`PLACE_RELATION`의 그 지역(=중심이 속한 시군구) **최신 `base_ym`** 행 전체."""
    latest_ym = db.scalar(
        select(func.max(PlaceRelation.base_ym)).where(PlaceRelation.region_id == region_id)
    )
    if latest_ym is None:
        return []
    return list(
        db.scalars(
            select(PlaceRelation).where(
                PlaceRelation.region_id == region_id, PlaceRelation.base_ym == latest_ym
            )
        ).all()
    )


def get_dispersion_opportunities(db: Session, ldong_code: str) -> RegionDispersionResult:
    """지역 1곳의 F-O3 방문 분산 기회. `ldong_code`가 `REGION`에 없으면 404(TTJ017과 동일 원칙).

    게이팅은 `concentration_risk`(F-D4) 절대값 임계치다 — `distribution.py` 모듈
    docstring "결정 1" 참고(백분위 재정규화가 필요 없는 이유).
    """
    region = db.scalar(select(Region).where(Region.ldong_code == ldong_code))
    if region is None:
        raise NotFound(f"지역을 찾을 수 없습니다: {ldong_code}")

    snapshot = latest_snapshot(db, region.id, MT_CONCENTRATION_RISK)
    risk_value = float(snapshot.value) if snapshot and snapshot.value is not None else None
    risk_as_of = snapshot.target_date.isoformat() if snapshot and snapshot.target_date else None

    def _gated(reason: str) -> RegionDispersionResult:
        return RegionDispersionResult(
            region=region,
            concentration_risk=risk_value,
            concentration_as_of=risk_as_of,
            gated=True,
            gated_reason=reason,
            hub_basis=None,
            hubs=[],
            excluded_hubs=[],
        )

    if snapshot is None or snapshot.status != "ok" or risk_value is None:
        reason = (
            snapshot.formula
            if snapshot is not None and snapshot.formula
            else "concentration_risk 계산 이력 없음"
        )
        return _gated(f"집중률 데이터 없음(status={snapshot.status if snapshot else 'no_data'}) — {reason}")

    threshold = settings.CONCENTRATION_RISK_THRESHOLD
    if risk_value < threshold:
        return _gated(f"집중률 {risk_value:.4f} < 임계치 {threshold} — 분산 제안 불필요(F-O3 1단계)")

    # 1) 이 지역의 PLACE_HUB(있으면) — 중심 후보 좁히기용
    region_hub_rows = _latest_place_hub_rows(db, region.id)
    region_hub_codes = {r.hub_tats_cd for r in region_hub_rows}
    region_hub_ranks = {r.hub_tats_cd: r.hub_rank for r in region_hub_rows}

    # 2) 전 지역 PLACE_HUB — 연관 장소가 "이미 알려진 중심"인지 판정할 전역 집합(결정 3)
    known_hub_codes = {r.hub_tats_cd for r in _latest_place_hub_rows(db)}

    # 3) 이 지역이 중심인 PLACE_RELATION(최신 base_ym) — center_tats_cd로 그룹
    relation_rows = _latest_place_relation_rows(db, region.id)
    if not relation_rows:
        return _gated("PLACE_RELATION에 이 지역을 중심으로 하는 관계가 없음")

    related_region_ids = {
        r.related_region_id for r in relation_rows if r.related_region_id is not None
    }
    related_region_ids.discard(region.id)
    region_labels: dict[uuid.UUID, str] = {}
    if related_region_ids:
        for other in db.scalars(select(Region).where(Region.id.in_(related_region_ids))).all():
            region_labels[other.id] = other.sigungu_name

    edges_by_center: dict[str, list[distribution.RelationEdge]] = {}
    for row in relation_rows:
        label = None
        if row.related_region_id is not None and row.related_region_id != region.id:
            label = region_labels.get(row.related_region_id, "타 시군구")
        edges_by_center.setdefault(row.center_tats_cd, []).append(
            distribution.RelationEdge(
                center_tats_cd=row.center_tats_cd,
                center_name=row.center_name,
                center_place_id=row.center_place_id,
                related_tats_cd=row.related_tats_cd,
                related_name=row.related_name,
                related_place_id=row.related_place_id,
                related_region_id=row.related_region_id,
                related_region_label=label,
                rank=row.rank,
                relation_type=row.relation_type,
            )
        )

    hubs, excluded_hubs, basis = distribution.select_dispersion_hubs(
        edges_by_center,
        region_hub_codes,
        region_hub_ranks,
        known_hub_codes,
        settings.DISPERSION_CANDIDATES_PER_HUB,
    )

    return RegionDispersionResult(
        region=region,
        concentration_risk=risk_value,
        concentration_as_of=risk_as_of,
        gated=False,
        gated_reason=None,
        hub_basis=basis,
        hubs=hubs,
        excluded_hubs=excluded_hubs,
    )


# ================================================================== TTJ022 (F-O4)


@dataclass(frozen=True)
class CardGenerationSummary:
    """`generate_cards()` 1회 실행 결과 — 사람이 읽는 요약 + 재알림 결과(TTJ025)."""

    regions_evaluated: int  # compute_all_scores() 가 돌려준 전체 지역 수
    regions_gated_in: int  # F-O1 게이트(status=="ok" and above_threshold) 통과 지역 수
    cards_created: int
    cards_updated: int
    cards_deleted_stale: int
    cards_total: int  # 이번 실행 후 남은 카드 총수(= created + updated)
    # --- TTJ025 ---
    notifications_created: int = 0  # 이번 실행에서 실제로 새로 만든 NOTIFICATION 행 수
    notifications_deduped: int = 0  # 알림 대상이었으나 같은 dedup_key 가 이미 있어 건너뛴 수
    cards_marked_unread: int = 0  # 재알림으로 read_at 을 다시 NULL 로 되돌린 카드 수
    results: list[cards.CardUpsertResult] = field(default_factory=list)


def _apply_places(card: OpportunityCard, draft_places: list[cards.CardPlace]) -> None:
    """`OPPORTUNITY_PLACE`를 전량 교체한다 — `cascade="all, delete-orphan"`이 옛 행을 지운다."""
    card.places = [
        OpportunityPlace(
            place_id=p.place_id,
            place_name=p.place_name,
            role=p.role,
            source_api=p.source_api,
            rank=p.rank,
        )
        for p in draft_places
    ]


def generate_cards(
    db: Session, *, call_llm: bool = True, today: date | None = None
) -> CardGenerationSummary:
    """F-O4 — 전 지역을 순회해 `OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE`를 upsert 한다.

    `app/jobs/collect.py`의 `derive_metrics.run()`과 같은 층위의 배치 진입점이다(순수
    계산은 이미 끝난 `compute_all_scores()`/`infer_theme_candidates()`/
    `get_dispersion_opportunities()`를 그대로 재사용, 새 쿼리는 게이트 판정과 upsert
    뿐). 스케줄러(`app.jobs.collect`) 등록은 이번 세션 범위 밖 — 그 모듈 docstring
    "하지 않는 것" 절이 이미 "기회 카드 재계산은 다음 단계"라고 남겨 뒀다.

    `call_llm=False`면 F-O2 LLM `pitch` 생성을 건너뛴다(재현성 테스트·LLM 예산 절약,
    `infer_theme_candidates()`의 같은 파라미터를 그대로 물려받는다) — `reason`은
    `call_llm` 값과 무관하게 항상 채워진다(`cards.py` 결정 5, LLM 텍스트를 인용하지
    않으므로).
    """
    today = today or date.today()
    threshold = settings.OPPORTUNITY_SCORE_THRESHOLD
    hubs_per_card = settings.OPPORTUNITY_DISPERSION_HUBS_PER_CARD
    review_days = settings.OPPORTUNITY_REVIEW_WINDOW_DAYS
    renotify_delta = settings.OPPORTUNITY_RENOTIFY_DELTA

    all_scores = compute_all_scores(db)
    gated = [(region, score) for region, score in all_scores if score.status == "ok" and score.above_threshold]

    drafts: list[cards.CardDraft] = []
    for region, score in gated:
        theme_result = infer_theme_candidates(db, region.ldong_code, call_llm=call_llm)
        if not theme_result.gated and theme_result.candidates:
            hub_place_ids = {
                r.place_id for r in _latest_place_hub_rows(db, region.id) if r.place_id is not None
            }
            for candidate in theme_result.candidates:
                drafts.append(
                    cards.build_theme_card(
                        region_id=region.id,
                        region_label=region.sigungu_name,
                        theme=candidate.theme,
                        verified_count=candidate.verified_count,
                        theme_fit_value=candidate.theme_fit_value,
                        theme_fit_formula=candidate.theme_fit_formula,
                        evidence_places=candidate.evidence_places,
                        pitch_status=candidate.pitch.status,
                        pitch_text=candidate.pitch.pitch,
                        opportunity_score=score.score,
                        opportunity_score_inputs=score.score_inputs,
                        score_threshold=threshold,
                        hub_place_ids=hub_place_ids,
                        today=today,
                        review_window_days=review_days,
                    )
                )

        dispersion_result = get_dispersion_opportunities(db, region.ldong_code)
        if not dispersion_result.gated and dispersion_result.hubs:
            draft = cards.build_dispersion_card(
                region_id=region.id,
                region_label=region.sigungu_name,
                concentration_risk=dispersion_result.concentration_risk,
                concentration_threshold=settings.CONCENTRATION_RISK_THRESHOLD,
                hub_basis=dispersion_result.hub_basis or "",
                hubs=dispersion_result.hubs,
                opportunity_score=score.score,
                opportunity_score_inputs=score.score_inputs,
                score_threshold=threshold,
                hubs_per_card=hubs_per_card,
                today=today,
                review_window_days=review_days,
            )
            if draft is not None:
                drafts.append(draft)

    existing = {c.dedup_key: c for c in db.scalars(select(OpportunityCard)).all()}
    seen_keys: set[str] = set()
    results: list[cards.CardUpsertResult] = []
    # TTJ025 — 알림 행을 붙일 카드 객체와 그 카드에 써 넣은 점수. 신규 카드는 아직
    # `id`가 없어(flush 전) `dedup_key`로만 찾을 수 있다.
    card_by_key: dict[str, OpportunityCard] = {}
    score_by_key: dict[str, float] = {}
    created = updated = 0

    for draft in drafts:
        seen_keys.add(draft.dedup_key)
        score_by_key[draft.dedup_key] = draft.score
        prior = existing.get(draft.dedup_key)
        if prior is None:
            card = OpportunityCard(
                region_id=draft.region_id,
                theme=draft.theme,
                product_format=draft.product_format,
                score=draft.score,
                score_inputs=draft.score_inputs,
                reason=draft.reason,
                pitch=draft.pitch,
                pitch_status=draft.pitch_status,
                review_by=draft.review_by,
                dedup_key=draft.dedup_key,
            )
            _apply_places(card, draft.places)
            db.add(card)
            card_by_key[draft.dedup_key] = card
            created += 1
            results.append(
                cards.CardUpsertResult(
                    dedup_key=draft.dedup_key,
                    region_id=draft.region_id,
                    theme=draft.theme,
                    product_format=draft.product_format,
                    action="created",
                    renotify=True,
                    score_delta=None,
                )
            )
        else:
            old_score = float(prior.score)
            renotify = cards.score_delta_triggers_renotify(old_score, draft.score, renotify_delta)
            prior.theme = draft.theme
            prior.product_format = draft.product_format
            prior.score = draft.score
            prior.score_inputs = draft.score_inputs
            prior.reason = draft.reason
            prior.pitch = draft.pitch
            prior.pitch_status = draft.pitch_status
            prior.review_by = draft.review_by
            _apply_places(prior, draft.places)
            card_by_key[draft.dedup_key] = prior
            updated += 1
            results.append(
                cards.CardUpsertResult(
                    dedup_key=draft.dedup_key,
                    region_id=draft.region_id,
                    theme=draft.theme,
                    product_format=draft.product_format,
                    action="updated",
                    renotify=renotify,
                    score_delta=draft.score - old_score,
                )
            )

    stale = [c for key, c in existing.items() if key not in seen_keys]
    for c in stale:
        db.delete(c)

    notify = _persist_notifications(db, results, card_by_key, score_by_key)

    db.commit()

    return CardGenerationSummary(
        regions_evaluated=len(all_scores),
        regions_gated_in=len(gated),
        cards_created=created,
        cards_updated=updated,
        cards_deleted_stale=len(stale),
        cards_total=created + updated,
        notifications_created=notify.created,
        notifications_deduped=notify.deduped,
        cards_marked_unread=notify.marked_unread,
        results=results,
    )


# ================================================================== TTJ025 (신규 기회 알림)


@dataclass(frozen=True)
class _NotifyOutcome:
    created: int
    deduped: int
    marked_unread: int


def _persist_notifications(
    db: Session,
    results: list[cards.CardUpsertResult],
    card_by_key: dict[str, OpportunityCard],
    score_by_key: dict[str, float],
) -> _NotifyOutcome:
    """TTJ025 — 카드 upsert 결과에서 알림 행을 만든다. **`generate_cards()`와 같은 트랜잭션.**

    ## 왜 호출부가 아니라 `generate_cards()` 안인가 (원래 지시는 "호출부가 읽어 쓰게")

    **알림을 카드 갱신과 다른 트랜잭션에 두면 알림이 영구히 유실될 수 있다.** F-O4 재알림
    판정은 "직전에 저장된 카드 점수"와의 차이로만 결정되는데(`cards.
    score_delta_triggers_renotify()`), 카드 점수는 이미 새 값으로 덮어써진 상태다 — 그
    사이에 알림 쓰기가 실패하면 다음 배치는 Δ=0 을 보고 "변동 없음"으로 판단해 **그
    알림은 다시는 발생하지 않는다.** 카드 갱신과 알림 생성은 원자적이어야 한다.

    같은 이유로 배치 진입점을 하나로 유지한다 — 호출부(스모크 스크립트·향후 스케줄러
    `app.jobs.collect`)마다 "알림도 써야 한다"를 기억해야 하는 구조는 이 프로젝트가
    이미 한 번 겪은 실패 유형이다(TTJ016: 수집기 6종이 각자 예외를 안 잡아 스케줄러가
    통째로 멈추던 문제 — 침습이 가장 적은 한 지점에서 처리했다).

    ## 재알림이면 `card.read_at` 을 다시 `NULL` 로 되돌린다

    화면(S1 알림 영역)은 `GET /api/opportunities?unreadOnly=true`, 즉 `card.read_at IS
    NULL` 만 본다(`api-contract.md` "알림 = 미읽음 기회 카드"). 이미 읽은 카드의 점수가
    ±10 이상 움직여 F-O4 가 "신규 알림"이라고 판정해도 `read_at` 이 남아 있으면 그
    카드는 알림 영역에 **영영 다시 뜨지 않는다** — 알림 행만 늘고 사용자는 모른다.
    TTJ022 의 upsert 는 `read_at` 을 건드리지 않으므로(코드 확인) 여기서 되돌린다.

    ## 알림 이력이 없는 카드는 신규로 본다

    `notifications.py` 결정 4 — TTJ022 가 `NOTIFICATION` 없던 시절에 만든 카드는
    `Δscore=0` 이라 영원히 알림이 안 난다. 살아 있는 카드 중 알림 행이 0건인 것을
    한 번에 찾아(`notified_card_ids`) 그 카드만 신규로 취급한다.
    """
    # 결정 4(`notifications.py`) — "알림 이력이 없는 살아 있는 카드"를 찾으려면 카드별
    # 관계를 건드리지 말고 한 번에 모아야 한다(카드 수백 장이면 lazy load 가 N+1 이 된다)
    notified_card_ids = set(db.scalars(select(Notification.card_id).distinct()).all())
    cards_with_history = {
        key for key, card in card_by_key.items() if card.id in notified_card_ids
    }

    drafts = notifications.plan_notifications(results, score_by_key, cards_with_history)
    if not drafts:
        return _NotifyOutcome(0, 0, 0)

    keys = [d.dedup_key for d in drafts]
    already = set(
        db.scalars(select(Notification.dedup_key).where(Notification.dedup_key.in_(keys))).all()
    )

    created = deduped = marked_unread = 0
    for draft in drafts:
        if draft.dedup_key in already:
            deduped += 1
            continue
        card = card_by_key[draft.card_dedup_key]
        card.notifications.append(
            Notification(
                reason=draft.reason,
                score=draft.score,
                score_delta=draft.score_delta,
                dedup_key=draft.dedup_key,
            )
        )
        # 재알림 — 모든 사용자의 읽음 표시를 걷어 다시 미읽음으로 만든다
        if card.id is not None and db.execute(
            delete(OpportunityCardRead).where(OpportunityCardRead.card_id == card.id)
        ).rowcount:
            marked_unread += 1
        created += 1

    return _NotifyOutcome(created, deduped, marked_unread)


def mark_card_read(db: Session, card_id: uuid.UUID, org_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """`POST /api/opportunities/{id}/read` — 카드와 그 카드의 미읽음 알림을 함께 읽음 처리.

    **경로 파라미터는 알림 id 가 아니라 카드 id 다.** `screen-design.md` S1 이 알림
    목록을 `GET /api/opportunities?unreadOnly=true`(카드 목록)로 그리고 [읽음] 액션을
    `POST /api/opportunities/{id}/read` 로 잡아 뒀다 — 프론트는 알림 id 를 아예 받지
    않으므로 알림 id 를 요구하면 화면이 호출할 수 없다.

    카드와 알림 양쪽을 **같은 시각으로** 채운다. 두 `read_at` 은 같은 사용자 동작의 두
    측면이지 서로 다른 사건이 아니다(`models.py::Notification` 클래스 docstring).

    **이미 읽은 카드는 최초 읽은 시각을 유지한다**(덮어쓰지 않는다) — 재호출이
    "언제 읽었는가"를 갱신해 버리면 읽음 시각이 마지막 클릭 시각으로 흘러간다. 응답은
    그래도 성공(204)이다: 읽음 처리는 멱등해야 프론트가 재시도해도 안전하다.

    없는 카드 id 는 `404 NOT_FOUND` 다 — `GET /api/opportunities`의 `regionCode` 필터
    (TTJ023 판단 1: 없는 코드도 빈 배열)와 다르게 처리한 것이 의도적이다. 여기서 `{id}`
    는 필터가 아니라 **단수 리소스를 지목하는 경로 파라미터**이고, 상태를 바꾸는 요청이
    아무 일도 안 했는데 성공으로 보이면 프론트가 "읽음 처리됐다"고 잘못 표시한다.
    """
    card = db.get(OpportunityCard, card_id)
    if card is None:
        raise NotFound("기회 카드를 찾을 수 없습니다.")

    now = datetime.now(timezone.utc)
    # 읽음은 사용자별이다. 이미 읽은 사용자는 최초 시각을 유지한다(멱등).
    db.execute(
        pg_insert(OpportunityCardRead)
        .values(card_id=card.id, user_id=user_id, org_id=org_id, read_at=now)
        .on_conflict_do_nothing()
    )
    for n in card.notifications:
        if n.read_at is None:
            n.read_at = now
    db.commit()


# ================================================================== TTJ023 (기회 카드 목록/필터)

#: `sortBy` 허용값. `data-model.md` 7장 인덱스 `(region_id, theme, score DESC)`가 기본
#: 정렬 근거 — 그래서 `score`가 기본값이자 내림차순이다. `reviewBy`는 "검토 시기가 임박한
#: 카드부터"가 자연스러워 오름차순(F-O4 `review_by` = 계산 기준일 + 30일, 가까운 날짜=긴급).
SORT_SCORE = "score"
SORT_REVIEW_BY = "reviewBy"
SORT_OPTIONS = (SORT_SCORE, SORT_REVIEW_BY)


def _place_sort_key(place: OpportunityPlace) -> tuple[int, int, str]:
    """`evidencePlaces` 출력 순서 — 중심을 항상 먼저 보여준다(`screen-design.md` S2 목업

    "남이섬(중심) 외 2곳" — 중심이 목록 맨 앞). `OpportunityPlace`엔 정렬 컬럼이 없어
    (관계에 `order_by` 미지정, `models.py`) 조회 순서가 삽입 순서와 다를 수 있으므로 여기서
    명시적으로 정렬한다. 중심 내부는 `rank`(F-O3 A4 순위, 작을수록 상위) 오름차순, `rank`가
    없으면(F-O2 대체 중심 등) 맨 뒤로.
    """
    role_order = 0 if place.role == cards.ROLE_CENTER else 1
    rank_order = place.rank if place.rank is not None else 10**9
    return (role_order, rank_order, place.place_name)


def _latest_notification(card: OpportunityCard) -> dict | None:
    """카드 1장의 가장 최근 알림(TTJ025) — 없으면 `None`.

    `screen-design.md` S1 알림 줄("• 춘천시 · 웰니스 — 수요강도 상승")은 카드 목록에서
    바로 그려진다("알림 = 미읽음 기회 카드", `api-contract.md`). 그 줄이 "새로 생긴
    기회"인지 "점수가 크게 움직인 기존 기회"인지 구분하려면 **알림 사유**가 필요한데,
    카드 컬럼만으로는 알 수 없다 — 그래서 카드 응답에 최신 알림 1건을 얹는다. 알림
    목록 엔드포인트를 따로 만들지 않는다는 정본 결정은 그대로다(리소스가 같다).
    """
    if not card.notifications:
        return None
    latest = max(card.notifications, key=lambda n: n.created_at)
    return {
        "reason": latest.reason,
        "createdAt": latest.created_at.isoformat(),
        "scoreDelta": float(latest.score_delta) if latest.score_delta is not None else None,
    }


def _to_card_out(card: OpportunityCard, region: Region, read_ids: set) -> dict:
    places = sorted(card.places, key=_place_sort_key)
    return {
        "id": str(card.id),
        "regionCode": region.ldong_code,
        "regionName": region.sigungu_name,
        "theme": card.theme,
        "productFormat": card.product_format,
        "score": float(card.score),
        "reason": card.reason,
        "evidencePlaces": [
            {
                "placeId": str(p.place_id) if p.place_id is not None else None,
                "name": p.place_name,
                "role": p.role,
                "sourceApi": p.source_api,
                "rank": p.rank,
            }
            for p in places
        ],
        "reviewBy": card.review_by.isoformat(),
        "read": card.id in read_ids,
        "computedAt": card.computed_at.isoformat(),
        "pitch": card.pitch if card.pitch_status == "ok" else None,
        "pitchStatus": card.pitch_status,
        "notification": _latest_notification(card),
    }


def list_cards(
    db: Session,
    *,
    region_code: str | None = None,
    theme: str | None = None,
    product_format: str | None = None,
    min_score: float | None = None,
    unread_only: bool = False,
    sort_by: str = SORT_SCORE,
    user_id: uuid.UUID | None = None,
) -> dict:
    """`GET /api/opportunities` 응답 조립. **읽기 전용** — 재계산 없음(TTJ022가 이미 채워

    둔 `OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE`를 조회·필터·정렬만 한다, `data-model.md`
    4.3 결정 "캐시성 테이블" 그대로).

    **`regionCode`가 `REGION`에 없거나 필터 조합에 맞는 카드가 0건이면 빈 배열이지 404가
    아니다** — `trends`(TTJ017)의 "지역코드 없으면 404"와 다르게 처리한 것이 의도적이다.
    `trends`는 지역 1곳을 **단수 리소스로 조회**하는 엔드포인트라 잘못된 코드와 "그 지역은
    데이터 없음"을 구분해야 했지만, 여기는 처음부터 **목록을 필터링**하는 엔드포인트라
    `regionCode`는 다른 필터(`theme`/`format`/`minScore`)와 같은 층위다 — 필터 하나가
    아무것도 못 걸러도 나머지 필터는 정상 응답하는 게 목록 API의 통상 동작이고, 존재하지
    않는 지역코드도 "그 조건에 맞는 카드가 없다"와 결과적으로 같다(과제 지시사항 및
    `screen-design.md` S2 "기회 카드 0건 → 빈 상태" 문구와 일치 — 에러가 아니라 정상
    빈 상태). 곡성(`12720`, F-O1 게이트 미달)이 이 경로를 실제로 시연한다.
    """
    if sort_by not in SORT_OPTIONS:
        raise ValidationFailed(
            f"정렬 기준이 올바르지 않습니다(허용값: {', '.join(SORT_OPTIONS)}).", field="sortBy"
        )

    stmt = (
        select(OpportunityCard, Region)
        .join(Region, OpportunityCard.region_id == Region.id)
        .options(
            selectinload(OpportunityCard.places),
            # TTJ025 — 카드마다 알림을 다시 조회하면 N+1 이 된다(`_latest_notification()`)
            selectinload(OpportunityCard.notifications),
        )
    )

    if region_code:
        stmt = stmt.where(Region.ldong_code == region_code)
    if theme:
        stmt = stmt.where(OpportunityCard.theme == theme)
    if product_format:
        stmt = stmt.where(OpportunityCard.product_format == product_format)
    if min_score is not None:
        stmt = stmt.where(OpportunityCard.score >= min_score)
    if unread_only and user_id is not None:
        stmt = stmt.where(
            ~select(OpportunityCardRead.card_id)
            .where(
                OpportunityCardRead.card_id == OpportunityCard.id,
                OpportunityCardRead.user_id == user_id,
            )
            .exists()
        )

    if sort_by == SORT_REVIEW_BY:
        stmt = stmt.order_by(OpportunityCard.review_by.asc(), OpportunityCard.score.desc())
    else:
        stmt = stmt.order_by(OpportunityCard.score.desc(), OpportunityCard.computed_at.desc())

    rows = db.execute(stmt).all()
    read_ids = (
        set(db.scalars(select(OpportunityCardRead.card_id).where(OpportunityCardRead.user_id == user_id)))
        if user_id is not None
        else set()
    )
    return {"cards": [_to_card_out(card, region, read_ids) for card, region in rows]}


# ================================================================== TTJ024 (아이디어로 상품 만들기)

# 카드에는 체류 일수 정보가 없다 — 1박 2일을 가장 흔한 여행상품 기간으로 보고 기본값으로 쓴다.
DEFAULT_NIGHTS = 1
DEFAULT_DAYS = 2


def build_proposal_conditions(db: Session, card_id: uuid.UUID) -> dict:
    """`POST /api/opportunities/{id}/to-proposal` 응답 조립. **팀원1 몫만** — 기회 카드
    근거를 `POST /api/proposals`가 받는 `conditions` 사전 채움 객체로 변환한다.
    `app/proposals/`는 건드리지 않는다(`checklist-team1.md` TTJ024 "과제 범위" 절).

    org 격리는 두지 않는다 — `list_cards()`(TTJ023)가 이미 `OPPORTUNITY_CARD`를 전 회사
    공용 데이터로 확인해 둔 그대로다(`api-contract.md`: "`org_id` 격리 없음 —
    `OPPORTUNITY_CARD`도 전 회사 공용 데이터"). 여기서 새로 판단할 게 없었다.

    없는 카드 id는 `404 NOT_FOUND` — `mark_card_read()`(TTJ025)와 같은 원칙이다.
    이 엔드포인트도 `{id}`가 필터가 아니라 단수 리소스를 지목하는 경로 파라미터이고,
    "이 아이디어로 상품 만들기" 버튼이 성공한 것처럼 보이면서 실제로는 아무 조건도
    못 만들면 프론트가 빈 폼을 사전 채움된 것으로 오인한다(`list_cards()`의
    "필터는 404 아님"과는 반대 방향 — 여기 `{id}`는 카드 목록의 `regionCode` 필터가
    아니라 `read`의 `{id}`와 같은 종류다).

    ## conditions 필드 매핑 판단

    응답의 `conditions`는 `app.proposals.schema.Conditions`(=`POST /api/proposals`가
    그대로 받는 요청 스키마)와 완전히 같은 shape이다 — 프론트가 조건 폼을 거치지 않고
    이 값을 곧장 생성 호출에 실어 보낼 수 있어야 한다는 요구(이슈 "조건 폼 생략하고
    바로 3안 생성")를 만족하려면 필수 필드 전부가 채워진 채로 나가야 한다.

    - `ldongCode`/`regionLabel`: `card.region`에서 그대로 — 카드가 이미 지역 1곳에
      묶여 있어 모호함이 없다.
    - `themes`: F-O2(테마) 카드는 `[card.theme]`. F-O3(분산) 카드는 `card.theme`가
      `NULL`(`data-model.md` OPPORTUNITY_CARD.theme 주석 — "분산형은 테마 개념이 없다")
      이라 `[]`.
    - `nights`/`days`: **카드에 대응 정보가 전혀 없다.** `Conditions`는 이 둘이 필수
      (옵셔널 아님)라 `null`을 돌려주면 프론트가 폼 검증 없이 바로 생성 호출할 때
      그 자리에서 검증 실패한다 — 그래서 `DEFAULT_NIGHTS`/`DEFAULT_DAYS`(1박 2일,
      가장 흔한 여행상품 기간)로 채운다. 카드 근거가 아니라 기본값으로 채웠다는 사실은
      잃지 않도록 `defaultedFields`(응답 최상위, `conditions`와 분리된 필드)에 남긴다.
    - `audience`/`mustPlaces`/`excludePlaces`/`flags`/`extraNote`: `Conditions`가
      이미 기본값을 가진 필드라 빈 값 그대로 둔다. `mustPlaces`에 카드의
      `evidencePlaces`를 옮기지 않는 이유: (1) 근거 장소가 최대
      `THEME_EVIDENCE_LIMIT`(15)곳까지 있는데 전부 "필수 포함"으로 강제하면 실제 코스
      길이(5~8곳, `screen-design.md` S5 비교 표 "장소 수")를 훨씬 넘어선다. (2) 근거
      장소의 최대 75%가 `place_id` 미매칭(TTJ009·013 실측)이라, TTJ028의 완료 기준
      ("필수 조건을 어긴 장소가 결과에 없음 — **SQL 조인 제약으로 보장**")을 만족시킬
      방법이 없다 — 매칭 안 된 이름을 강제 조건에 넣으면 지킬 수도 어긴 걸 검출할 수도
      없다. **근거 유지는 `mustPlaces` 복사가 아니라 `sourceCardId`(FK)로 한다** —
      아래 참고.

    ## 완료 기준("선제형 근거가 최종 상품에도 유지된다")을 이 엔드포인트가 충족시키는 법

    `data-model.md`에 `PROPOSAL.source_card_id`(FK null)가 이미 있다 — "기회카드 경유
    진입 시 선제형 근거를 최종까지 유지"라고 그 절이 직접 설명한다. 이 응답이
    `sourceCardId`를 `conditions`와 **별도 필드**로 노출하고, `ProposalCreateRequest`가
    같은 이름의 최상위 필드(`sourceCardId`)를 이미 받는다(`app/proposals/schema.py`) —
    프론트는 이 응답을 그대로 `POST /api/proposals` 요청 바디로 넘기면 된다. 화면이
    당장 보여줄 배너("춘천시 웰니스 기회 카드에서 시작 — 근거 3건 유지됨",
    `screen-design.md` S4)는 `sourceCard` 블록(카드의 `reason`·`evidencePlaces` 그대로)
    으로 채운다.
    """
    row = db.execute(
        select(OpportunityCard, Region)
        .join(Region, OpportunityCard.region_id == Region.id)
        .where(OpportunityCard.id == card_id)
        .options(selectinload(OpportunityCard.places))
    ).first()
    if row is None:
        raise NotFound("기회 카드를 찾을 수 없습니다.")
    card, region = row

    places = sorted(card.places, key=_place_sort_key)
    evidence_places = [
        {
            "placeId": str(p.place_id) if p.place_id is not None else None,
            "name": p.place_name,
            "role": p.role,
            "sourceApi": p.source_api,
            "rank": p.rank,
        }
        for p in places
    ]

    conditions = {
        "ldongCode": region.ldong_code,
        "regionLabel": f"{region.area_name} {region.sigungu_name}",
        "nights": DEFAULT_NIGHTS,
        "days": DEFAULT_DAYS,
        "themes": [card.theme] if card.theme is not None else [],
        "audience": "",
        "mustPlaces": [],
        "excludePlaces": [],
        "flags": {},
        "extraNote": None,
    }

    return {
        "sourceCardId": str(card.id),
        "conditions": conditions,
        "defaultedFields": ["nights", "days"],
        "sourceCard": {
            "regionName": region.sigungu_name,
            "theme": card.theme,
            "productFormat": card.product_format,
            "reason": card.reason,
            "evidencePlaceCount": len(evidence_places),
            "evidencePlaces": evidence_places,
        },
    }
