"""TTJ021 — 방문 분산 기회 (F-O3). **DB 를 모르는 순수 함수만 둔다.**

`app/metrics/derive.py`(F-D4)·`app/opportunities/scoring.py`(F-O1)·`themes.py`(F-O2)와
같은 분리 원칙이다 — 조회·조합은 `app/opportunities/service.py`.

## F-O3 원문

    1. concentration_risk >= 1.3 인 중심 관광지 추출
    2. PLACE_RELATION 에서 해당 중심의 연관 장소 조회
    3. 연관 장소 중 자체 집중률이 중앙값 이하인 곳 = 분산 후보
    4. 카드에 중심·연관 관계와 rank 를 함께 표시 (완료 조건)

LLM 은 F-O3 어디에도 등장하지 않는다 — F-O2(테마 pitch)와 달리 이 기능은 순수 규칙
기반이다. `select_dispersion_hubs()`가 F-O1·F-O2의 선정 함수(`scoring.
compute_opportunity_score()`·`themes.select_theme_candidates()`)와 같은 재현성을
가진다: 같은 입력(DB 상태)에는 항상 같은 결과.

## 결정 1 — 1단계 "concentration_risk"는 지역 단위로 게이팅한다, 장소 단위가 아니다

F-O3 원문은 "중심 관광지 추출"이라고 적어 장소 단위 집중률을 전제하는 것처럼 읽히지만,
**장소 단위 집중률은 우리 데이터에 존재하지 않는다.** `concentration_risk`(F-D4)는
`METRIC_SNAPSHOT`에 **지역 단위로만** 저장된다 — A3(`collect_concentration.py`)가
관광지별 원본(춘천 60곳×27일)을 지역 하나의 평균으로 이미 축약했기 때문이다(TTJ008
설계결정 2). 그 원본조차 관광지 식별자가 **이름뿐**이라(`tAtsNm`, 코드 없음 —
`external-api-spec.md` A3 절) A4·A5(Tmap 32자리 해시)와 조인할 방법이 없다 — 있다면
A1↔A4/A5처럼 또 한 번 명칭 매칭을 새로 만들어야 하는데, 그건 이 작업의 범위를
넘어선다(과제 지시 "과도하게 새로 만들 필요는 없다").

그래서 **지역의 최신 `concentration_risk`가 `status == "ok"` 이고 값이 임계치
(`CONCENTRATION_RISK_THRESHOLD`, 1.3) 이상이면, 그 지역 전체를 "분산 제안 대상
지역"으로 게이팅**한다 — F-O1이 이미 하는 조회(`metrics/service.py::latest_snapshot()`)
그대로 재사용, 새 계산 없음. **populatioin 비교(percentile)가 전혀 필요 없다** —
F-O3는 절대값 임계치(`>= 1.3`)라 TTJ018·019가 겪은 "전국 표본 1곳" 문제(F-O1의
`norm()`이 표본 부족으로 매번 제외되던 문제)가 애초에 발생하지 않는다. 값 자체가
있으면(=A3가 그 지역을 수집했으면) 바로 비교 가능하다.

## 결정 2 — "중심 관광지"는 `PLACE_RELATION.center`다, `PLACE_HUB`가 아니다(단, 있으면 같이 쓴다)

완료 기준 원문이 "`PLACE_RELATION` 활용"이라고 명시했고, `PLACE_RELATION`은 그 자체가
이미 중심→연관 구조를 담고 있다(`center_tats_cd` 그룹마다 연관 장소 목록). 그래서
"중심 관광지 추출"의 1차 후보군은 **그 지역 `PLACE_RELATION`의 고유 `center_tats_cd`
전체**로 잡는다.

`PLACE_HUB`(A4, "그 시군구 중심 관광지 순위")를 후보군으로 쓰지 않은 이유는 TTJ009가
이미 실측으로 확인해 둔 것과 같다 — **곡성군은 `PLACE_HUB`가 0건이다**(A4가 소규모
군은 100위 집계 대상으로 보지 않는다). `PLACE_HUB` 교집합만 중심으로 인정하면
소규모 지역은 F-O3 결과가 통째로 비어 버린다 — TTJ009가 A4·A5를 합치지 않기로 한
바로 그 이유(`data-model.md` `PLACE_HUB` 절 "A5와 합치지 않는 이유")가 여기서도
그대로 재현된다.

대신 **`PLACE_HUB`가 있으면(비어 있지 않으면) 그 지역의 중심 후보를 `PLACE_HUB`와
교집합으로 좁힌다** — Tmap 자체가 "이 지역의 진짜 중심(top 100)"이라고 판정한 곳들만
남기는 것이 "중심 관광지"라는 단어의 뜻에 더 가깝고(춘천 실측: A5 고유 중심 40곳 중
25곳이 A4 top-100과 겹친다), 소음(중심성이 약한 A5 단독 항목)을 줄인다. **`PLACE_HUB`
가 0건인 지역(곡성 등)만 `PLACE_RELATION` 중심 전체로 폴백**한다 — 이 폴백 조건은
TTJ009 원칙("A4로만 정하면 소규모 지역이 통째로 사라진다")을 F-O3에도 그대로
적용한 것이다.

`hub_tats_cd`(A4)와 `center_tats_cd`(A5)가 **직접 비교 가능한 같은 코드 공간**인지
실측으로 확인했다(2026-08-27, 로컬 DB) — 춘천 `place_hub.hub_tats_cd = place_relation.
center_tats_cd` 로 직접 JOIN한 결과 정확히 25건, `data-model.md`에 이미 적혀 있던
"교집합 25곳"과 일치한다. 즉 **A1↔A4/A5의 25% 매칭 상한과 달리, A4↔A5는 명칭 매칭이
전혀 필요 없다** — 둘 다 티맵 POI 코드라 원본 코드로 바로 교집합을 구한다.

## 결정 3 — 3단계 "자체 집중률이 중앙값 이하"는 계산할 수 없다, 대신 "이미 알려진 중심이 아님"으로 대체한다

연관 장소의 "자체 집중률"도 결정 1과 같은 이유로 존재하지 않는다(장소 단위
`concentration_risk`가 없다) — 그래서 median 자체를 계산할 데이터가 없다. F-O3의
의도("이미 붐비는 곳을 또 추천하지 않는다")는 살리되, 있는 데이터로 대체 신호를
쓴다: **연관 장소가 (어느 지역에서든) `PLACE_HUB`에 이미 올라 있으면 "이미 알려진
중심"으로 보고 분산 후보에서 뺀다.** `PLACE_HUB` 자체가 "얼마나 중심적인가"를 이미
평가해 둔 유일한 장소 단위 신호이므로, 거기 없다는 것을 "상대적으로 덜 붐빔"의
근거로 쓰는 것이 지금 데이터로 만들 수 있는 가장 근거 있는 대체다. 완전한 대체는
아니다 — `PLACE_HUB`에 없다고 반드시 한산하다는 뜻은 아니라서(TTJ022 카드 문구에
"median 이하로 검증됨"이라고 쓰면 근거 없는 문장이 된다), 이 한계를 명시적으로
`basis`/`excluded` 필드에 남긴다.

## 결정 4 — "관계가 없어 보임" 대 "매칭 실패로 못 찾음" 은 이 기능에서 구분할 필요가 없다

`place_id` 계열 FK(`center_place_id`/`related_place_id`)의 25~45% 매칭 상한(TTJ009·013)은
**A1(`PLACE`)과의 연결**에 관한 것이지, 중심→연관 관계 자체의 존재 여부와 무관하다.
이 모듈은 관계를 찾을 때 `place_id`를 전혀 요구하지 않는다 — `center_tats_cd`·
`related_tats_cd`·이름 같은 A5 원본 필드만으로 관계를 그대로 쓴다. 그래서 어떤 중심에
연관 장소가 0건이면 그건 "매칭에 실패해서 못 찾음"이 아니라 **A5 원본에 그 중심의
연관 데이터가 없다는 사실 그대로**다(A5는 시군구 1콜로 그 지역 전체를 주므로 부분
실패가 없다 — `external-api-spec.md` A4·A5 절). `place_id`가 채워지면 카드에 `PLACE`
쪽 부가 정보(카테고리 등, 추후 TTJ022+)를 얹을 수 있다는 뜻일 뿐, 관계의 존재·부재와는
별개다. 이 구분을 `DispersionCandidate.place_id`(nullable, 정보용)로만 노출하고
별도 "매칭 실패" 상태값은 두지 않는다.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RelationEdge:
    """`PLACE_RELATION` 1행을 DB 비의존 형태로 옮긴 것 — 이미 "그 지역의 최신 base_ym,

    center 가 이 지역"으로 필터링된 뒤 넘어온다(`service.py`가 쿼리한다).
    """

    center_tats_cd: str
    center_name: str
    center_place_id: uuid.UUID | None
    related_tats_cd: str
    related_name: str
    related_place_id: uuid.UUID | None
    related_region_id: uuid.UUID | None
    related_region_label: str | None  # 중심과 다른 시군구일 때만 값 (같으면 None)
    rank: int  # 1~50, 중심별 통합 순위 (유형 무관, 실측 확인됨)
    relation_type: str  # 관광지 | 음식 | 숙박


@dataclass(frozen=True)
class DispersionCandidate:
    """분산 후보 1건 — 카드에 그대로 노출되는 "연관 장소" (완료 조건: rank 포함)."""

    name: str
    tats_cd: str
    place_id: uuid.UUID | None
    rank: int
    relation_type: str
    cross_region: bool
    region_label: str | None  # cross_region=True 일 때만 값


@dataclass(frozen=True)
class DispersionHub:
    """"중심 관광지" 1건 + 그 분산 후보 목록. `is_ranked_hub`가 False 면 `PLACE_HUB`에는

    없지만(그 지역이 `PLACE_HUB` 자체가 0건이라 폴백된 경우) `PLACE_RELATION`엔 중심으로
    등장한 곳이다 — 결정 2의 폴백이 실제로 걸렸는지 카드/로그에서 구분할 수 있게 남긴다.
    """

    center_tats_cd: str
    center_name: str
    center_place_id: uuid.UUID | None
    is_ranked_hub: bool
    hub_rank: int | None
    candidates: list[DispersionCandidate] = field(default_factory=list)
    excluded_related_count: int = 0  # 이미 "알려진 중심"이라 후보에서 빠진 연관 장소 수 (결정 3)


@dataclass(frozen=True)
class ExcludedHub:
    """후보 중심에서 최종 제외된 곳 — "조용히 사라짐"을 막는다(F-O2 `ExcludedTheme`와 같은 취지)."""

    center_tats_cd: str
    center_name: str
    reason: str


def select_dispersion_hubs(
    edges_by_center: dict[str, list[RelationEdge]],
    region_hub_codes: set[str],
    region_hub_ranks: dict[str, int],
    known_hub_codes: set[str],
    candidates_per_hub: int,
) -> tuple[list[DispersionHub], list[ExcludedHub], str]:
    """F-O3 1~3단계(선정 로직만, 게이팅은 `service.py`가 미리 하고 넘겨준다).

    입력이 같으면 항상 같은 결과 — DB 세션이 필요 없다(재현성, TTJ019·020과 같은 원칙).

    - `edges_by_center`: 그 지역 `PLACE_RELATION`(최신 `base_ym`)을 `center_tats_cd`로
      묶은 것. 이미 "이 지역이 중심인 관계"로 필터링돼 있다.
    - `region_hub_codes`/`region_hub_ranks`: 그 지역 `PLACE_HUB`(최신 `base_ym`)의
      `hub_tats_cd` 집합·순위. 비어 있으면(소규모 지역) 결정 2의 폴백이 걸린다.
    - `known_hub_codes`: **전 지역** `PLACE_HUB`(지역별 최신 `base_ym`)의 `hub_tats_cd`
      전체 — 연관 장소가 "이미 알려진 중심"인지 판정하는 전역 집합(결정 3). 연관 장소가
      다른 시군구에 속할 수 있어(춘천 118/1,398, 곡성 101/168) 그 지역 것만 보면 안 된다.
    """
    if region_hub_codes:
        chosen = sorted(c for c in edges_by_center if c in region_hub_codes)
        basis = (
            f"PLACE_HUB 교집합 {len(chosen)}곳 (그 지역 PLACE_HUB {len(region_hub_codes)}곳 중"
            f" PLACE_RELATION 중심으로도 등장 — 결정 2)"
        )
    else:
        chosen = sorted(edges_by_center.keys())
        basis = (
            "이 지역은 PLACE_HUB가 0건(소규모 지역, TTJ009 실측 선례와 동일) —"
            f" PLACE_RELATION 중심 {len(chosen)}곳 전체를 폴백으로 사용 (결정 2)"
        )

    hubs: list[DispersionHub] = []
    excluded_hubs: list[ExcludedHub] = []

    for center_cd in chosen:
        edges = sorted(edges_by_center[center_cd], key=lambda e: e.rank)
        if not edges:
            continue
        center_name = edges[0].center_name
        center_place_id = edges[0].center_place_id

        non_hub_edges = [e for e in edges if e.related_tats_cd not in known_hub_codes]
        excluded_count = len(edges) - len(non_hub_edges)

        candidates = [
            DispersionCandidate(
                name=e.related_name,
                tats_cd=e.related_tats_cd,
                place_id=e.related_place_id,
                rank=e.rank,
                relation_type=e.relation_type,
                cross_region=e.related_region_label is not None,
                region_label=e.related_region_label,
            )
            for e in non_hub_edges[:candidates_per_hub]
        ]

        if not candidates:
            excluded_hubs.append(
                ExcludedHub(
                    center_tats_cd=center_cd,
                    center_name=center_name,
                    reason=(
                        f"연관 장소 {len(edges)}곳이 전부 이미 알려진 중심(PLACE_HUB)임"
                        if edges
                        else "PLACE_RELATION에 연관 장소 없음"
                    ),
                )
            )
            continue

        hubs.append(
            DispersionHub(
                center_tats_cd=center_cd,
                center_name=center_name,
                center_place_id=center_place_id,
                is_ranked_hub=center_cd in region_hub_codes,
                hub_rank=region_hub_ranks.get(center_cd),
                candidates=candidates,
                excluded_related_count=excluded_count,
            )
        )

    # hub_rank 오름차순(더 중심적인 곳 먼저) → PLACE_HUB에 없는 곳(폴백)은 뒤로, 이름순 타이브레이크
    hubs.sort(key=lambda h: (h.hub_rank if h.hub_rank is not None else 10_000, h.center_name))
    return hubs, excluded_hubs, basis
