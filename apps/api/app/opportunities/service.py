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

**`OPPORTUNITY_CARD` 테이블은 아직 없다(`data-model.md`, TTJ022 몫)** — 이 모듈은
점수를 계산해서 돌려줄 뿐 아무것도 저장하지 않는다. TTJ022가 이 모듈의 반환값
(`scoring.OpportunityScore.score_inputs`)을 그대로 `OPPORTUNITY_CARD.score_inputs`에
넣으면 재현성이 자동으로 이어진다.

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

**`OPPORTUNITY_CARD`에 어떻게 담을지는 TTJ022가 정한다** — 여기서도 아무것도 저장하지
않고 계산해서 돌려주기만 한다. HTTP 엔드포인트도 아직 없다(TTJ023 몫, `router.py`·
`schema.py` 계속 빈 파일). 실측 검증은 `scripts/dispersion_opportunity_smoke.py`.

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

**`OPPORTUNITY_CARD`에 테마 후보를 넣을지는 TTJ022가 정한다** — 이 모듈은 여기서도
아무것도 저장하지 않고 계산해서 돌려주기만 한다.

**HTTP 엔드포인트도 아직 없다** — `GET /api/opportunities`(TTJ023 목록/필터),
테마 후보 노출 방식도 TTJ022~023이 정할 몫이라 `app/opportunities/router.py`·
`schema.py`는 계속 빈 파일로 둔다(`main.py`에도 등록하지 않는다). 실측 검증은
`scripts/opportunity_score_smoke.py`(TTJ019)·`scripts/theme_candidate_smoke.py`
(TTJ020)로 한다.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.metrics.derive import MT_CONCENTRATION_RISK, theme_fit_metric_type
from app.metrics.models import MetricSnapshot
from app.metrics.service import is_place_collected, latest_snapshot, national_values
from app.opportunities import distribution, scoring, themes
from app.places.models import PlaceHub, PlaceRelation, PlaceTheme
from app.regions.models import Region
from app.shared.exceptions import NotFound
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
            )
        )
        if len(result) >= limit:
            break
    return result


def infer_theme_candidates(
    db: Session, ldong_code: str, *, call_llm: bool = True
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
            llm_result = get_llm_client().generate(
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
