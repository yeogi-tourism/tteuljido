"""TTJ022 — 기회 카드 조립 (F-O4). **DB 를 모르는 순수 함수만 둔다.**

`app/opportunities/scoring.py`(F-O1)·`themes.py`(F-O2)·`distribution.py`(F-O3)와 같은 분리
원칙 — 조회·영속화는 `app/opportunities/service.py::generate_cards()`.

## F-O4 원문
    dedup_key = hash(region_id + theme + product_format)
    동일 키 카드 존재 시: score 변동 ±10 미만이면 갱신만(신규 알림 없음), ±10 이상이면 갱신 + 신규 알림
    review_by = 계산 기준일 + 30일 (집중률 예측 지평과 일치)
    reason 문장은 score_inputs 에 있는 지표만 인용. 근거에 없는 수치·지명 등장 시 F-Q1 에서 걸러짐

## 결정 1 — F-O1 점수가 "카드 생성" 자체의 게이트다, 카드마다 새로 계산하지 않는다

F-O1 원문이 "카드 생성 임계치: score ≥ 60"이라고 명시했다(`functional-spec.md` F-O1) —
"임계치"의 대상이 카드 개별 항목이 아니라 **그 지역에 카드를 만들지 말지**다. 그래서
`service.py::generate_cards()`는 `compute_all_scores()`로 전 지역 F-O1 점수를 먼저 구하고,
`status=="ok" and above_threshold` 인 지역에서만 F-O2·F-O3 를 호출해 카드 내용을 채운다.
이 모듈(`cards.py`)이 받는 `opportunity_score`/`opportunity_score_inputs`는 이미 그 게이트를
통과한 지역의 F-O1 결과이고, 그 지역의 카드 전부(테마 최대 3장 + 분산 1장)가 **같은 값을
그대로 공유**한다 — 카드별로 다시 계산하지 않는다(재현성·일관성, 계산 낭비 방지 둘 다).

**실측(2026-08-28, 로컬 DB): 이 설계가 실제로 데모 지역 하나를 가른다.** 춘천(`51110`)은
F-O1 점수 62.43 ≥ 60 (게이트 통과), 곡성(`12720`)은 58.7 < 60 (게이트 탈락) — 곡성은
F-O2 후보(무장애 22곳·캠핑 18곳)가 이미 계산돼 있는데도 **이 설계상 카드가 0장 나온다.**
이건 결함이 아니라 `screen-design.md` S2 가 이미 준비해 둔 화면 상태다 — "기회 카드
0건 → '현재 감지된 기회가 없습니다. 필터를 완화해 보세요.'" 원문 자체가 이 경우를
전제한 문구다. F-O2·F-O3 를 F-O1 과 독립적으로 설계해 둔 TTJ020·021 의 선택(체크리스트
"TTJ022 착수 시 판단할 것")이 여기서 실제로 갈린다 — F-O1 은 문(門), F-O2·F-O3 는 그
문을 연 뒤의 내용물이라는 관계로 정리했다.

## 결정 2 — 카드 종류(product_format)는 F-O2/F-O3 산출물 종류를 그대로 따른다

`PROPOSAL_CANDIDATE.type`(`data-model.md`)이 이미 `대표 관광지형`/`체류시간 연장형`/
`방문 분산형` 세 값을 쓴다 — F-O2(테마 근거로 상품화)는 `체류시간 연장형`, F-O3(분산
제안)는 `방문 분산형`에 그대로 대응한다(`대표 관광지형`은 이 두 F-O 로직 어디에도
해당하는 산출물이 없어 TTJ022 에서는 만들지 않는다). `theme` 컬럼은 F-O2 카드에만
값이 있고 F-O3 카드는 `NULL`이다 — F-O3 는 테마 개념이 없다(F-O3 게이팅은
`concentration_risk` 절대값뿐, 테마와 무관).

## 결정 3 — 카드 1장당 근거 장소 역할(`role`)은 `중심 관광지`/`연관 관광지` 둘뿐, F-O2 도 예외 없음

`data-model.md` 정본 `OPPORTUNITY_PLACE.role` 이 이 두 값만 정의해 뒀고,
`screen-design.md` S2 목업이 **테마 카드**("웰니스 · 체류시간 연장형")에도 "근거 장소:
남이섬(중심) 외 2곳"처럼 중심/연관 구분을 요구한다 — F-O3 전용 값이 아니라는 뜻이다.
F-O2 근거 장소는 원래 "중심/연관" 구조가 없는 평평한 목록이라, `distribution.py`가 이미
검증해 둔 신호(그 지역 `PLACE_HUB`, A4 "중심 관광지 순위"에 실제로 오른 장소인가)를
그대로 재사용해 나눈다 — 새 신호를 만들지 않았다. `PLACE_HUB` 매칭이 하나도 없으면
(그 지역 `PLACE_HUB` 자체가 0건인 경우 등) 목록의 첫 장소를 중심으로 대체 표시한다 —
목업이 요구하는 "N곳 중 1곳은 중심"이라는 카드 형태 자체는 항상 만족시키되, 이 대체가
"검증된 중심성"이 아니라는 점은 `score_inputs.theme.centerBasis`에 남긴다(TTJ021 F-O3
"결정 3"이 남긴 `hub_basis`와 같은 투명성 원칙).

## 결정 4 — F-O3 분산 카드는 지역당 1장, 중심(hub)을 상한만큼만 담는다

`dedup_key` 공식에 "중심" 구분이 없다(`hash(region_id+theme+product_format)`, F-O4 원문
그대로) — 즉 지역 1곳의 F-O3 산출물은 몇 개의 중심을 찾았든 **카드 1장**이어야 한다.
춘천처럼 게이팅을 통과한 지역은 중심이 25곳까지 나올 수 있어(TTJ021 실측) 전부 담으면
`OPPORTUNITY_PLACE` 행수·`reason` 길이가 통제 불능이 된다 — `hub_rank`(A4 순위)가 있는
것부터 `OPPORTUNITY_DISPERSION_HUBS_PER_CARD`(10)개만 카드에 담고, 못 담은 나머지는
`reason`에 **총량 사실**로만 언급한다("25곳 중 10곳 표시" — 개별 이름을 안 쓰므로
F-O4 "근거 범위 밖 서술 금지"에 걸리지 않는다).

## 결정 5 — `reason`은 전부 규칙 기반이다, LLM 텍스트를 인용하지 않는다

F-O4 원문 "reason 문장은 score_inputs 에 있는 지표만 인용. 근거에 없는 수치·지명 등장 시
F-Q1 에서 걸러짐"을 만족하려면 재현 가능하고 검증 가능해야 한다. F-O2 의 LLM `pitch`는
evidence 이름 **배열** 필터링(TTJ020 결정 4)만 거쳤을 뿐 문장 내부 환각 검증(F-Q1)은
TTJ058 몫이라 아직 없다 — 그래서 `reason`에는 절대 섞지 않는다. `pitch`는 카드에
별도 컬럼(`OpportunityCard.pitch`/`pitch_status`)으로만 보존해, 화면(TTJ023+)이 "참고용
LLM 설명"과 "검증된 reason"을 구분해서 쓸 수 있게 한다. F-O3(분산 카드)는애초에 LLM을
쓰지 않으므로(`distribution.py`) 이 구분이 필요 없다 — `pitch`는 항상 `None`.

**실측(2026-08-28, 로컬 DB, 실키 `LLM_PROVIDER=gemini`)이 이 분리의 실효성을 그대로
증명했다.** 무료 티어 분당 한도(`limit: 5`)가 이번엔 단 1건도 못 뚫었다 — 3개 테마
카드 전부 `pitch_status="llm_failed"`(429 quota exceeded·500 high demand 뒤섞임,
TTJ020이 이미 본 것과 같은 실패 유형)로 끝났다. **그런데도 카드 4장(테마 3 + 분산 1)이
전부 정상 생성됐고 `reason`은 여전히 근거 범위 안이었다** — `reason`이 LLM 출력에
의존했다면 이 실행에서 카드가 0장 나왔을 것이다. F-O2(TTJ020)가 "완료 기준은 결정적
부분만으로 충족된다"고 세운 경계(themes.py "결정 5")를 F-O4 도 그대로 물려받아
카드 계층에서도 유지되는 게 실측으로 확인됐다.

## 결정 6 — F-O3 카드의 반복 등장 연관 장소는 병합한다(TTJ021이 남긴 판단)

TTJ021 실측: 연관 장소 "카페감자밭"이 춘천 25개 중심 중 20곳의 후보 목록에 공통
등장한다(`PLACE_HUB`엔 없어 F-O3 "결정 3"의 대체 신호로도 안 걸러짐) — TTJ021은 이
처리를 명시적으로 "카드 생성(TTJ022)이 정할 것"으로 남겼다. 그대로 카드에 넣으면
분산 카드 1장의 근거 장소 목록에 같은 이름이 10번 넘게 나열되어 "근거 장소 N곳"이
사실상 중복 나열이 된다 — `_dedupe_related()`가 같은 장소(`place_id` 있으면 그것,
없으면 이름)를 하나로 합치고 여러 중심 중 가장 좋은(작은) `rank`만 남긴다. 중심
(`ROLE_CENTER`)은 애초에 서로 다른 곳이라 대상이 아니다. 병합되어 사라진 행 수는
버리지 않고 `score_inputs.dispersion.mergedDuplicateRelated`에 남긴다(TTJ021의
`excluded_related_count` 투명성 원칙과 같다) — reason 문장에는 개별 이름을 안 쓰므로
이 정보가 "근거 범위 밖 서술"이 되지 않는다.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import date, timedelta

PRODUCT_FORMAT_THEME = "체류시간 연장형"
PRODUCT_FORMAT_DISPERSION = "방문 분산형"

ROLE_CENTER = "중심 관광지"
ROLE_RELATED = "연관 관광지"


def make_dedup_key(region_id: uuid.UUID, theme: str | None, product_format: str) -> str:
    """F-O4: `dedup_key = hash(region_id + theme + product_format)`.

    sha256 hex(64자)를 그대로 쓴다 — `opportunity_card.dedup_key`가 `varchar(64)`라
    길이가 정확히 맞고, 잘라내면(예: 앞 32자) 충돌 확률이 불필요하게 올라간다.
    """
    raw = f"{region_id}:{theme or ''}:{product_format}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class CardPlace:
    """`OPPORTUNITY_PLACE` 1행으로 그대로 저장될 값."""

    place_id: uuid.UUID | None
    place_name: str
    role: str  # 중심 관광지 | 연관 관광지
    source_api: str | None
    rank: int | None


@dataclass(frozen=True)
class CardDraft:
    """`OpportunityCard` 1행 + 딸린 `OpportunityPlace` 목록. 아직 DB 에 닿지 않은 순수 값."""

    region_id: uuid.UUID
    theme: str | None
    product_format: str
    score: float
    score_inputs: dict
    reason: str
    pitch: str | None
    pitch_status: str | None
    review_by: date
    dedup_key: str
    places: list[CardPlace]


def _assign_theme_roles(evidence_places: list, hub_place_ids: set[uuid.UUID]) -> list[CardPlace]:
    """결정 3 — `PLACE_HUB` 매칭이 있으면 그걸로 중심/연관을 가른다, 없으면 첫 항목이 중심."""
    matched_any = any(e.place_id is not None and e.place_id in hub_place_ids for e in evidence_places)
    result: list[CardPlace] = []
    for i, e in enumerate(evidence_places):
        if matched_any:
            role = ROLE_CENTER if (e.place_id is not None and e.place_id in hub_place_ids) else ROLE_RELATED
        else:
            role = ROLE_CENTER if i == 0 else ROLE_RELATED
        result.append(
            CardPlace(
                place_id=e.place_id,
                place_name=e.name,
                role=role,
                source_api=e.source_api,
                rank=None,
            )
        )
    return result


def build_theme_card(
    *,
    region_id: uuid.UUID,
    region_label: str,
    theme: str,
    verified_count: int,
    theme_fit_value: float,
    theme_fit_formula: str | None,
    evidence_places: list,  # themes.ThemeEvidencePlace
    pitch_status: str,
    pitch_text: str | None,
    opportunity_score: float,
    opportunity_score_inputs: dict,
    score_threshold: float,
    hub_place_ids: set[uuid.UUID],
    today: date,
    review_window_days: int,
) -> CardDraft:
    """F-O2 테마 후보 1건 → 카드 1장(`product_format=체류시간 연장형`)."""
    places = _assign_theme_roles(evidence_places, hub_place_ids)
    center_basis = (
        "PLACE_HUB 매칭"
        if any(p.role == ROLE_CENTER and p.place_id in hub_place_ids for p in places)
        else "PLACE_HUB 매칭 없음 — 목록 순서상 첫 장소로 대체"
    )

    reason = (
        f"{region_label} — 지역 기회 점수 {opportunity_score:.2f}점"
        f"(임계치 {score_threshold:.0f} 이상). "
        f"{theme} 테마 근거 장소 {verified_count}곳 확인(theme_fit={theme_fit_value:.4f})."
    )

    score_inputs = {
        "cardType": "theme",
        "score": opportunity_score,  # reason이 인용하는 카드 점수 자체(F-O1 결과, 재게산 아님)
        "scoreThreshold": score_threshold,
        "opportunityScore": opportunity_score_inputs,
        "theme": {
            "name": theme,
            "verifiedCount": verified_count,
            "themeFitValue": theme_fit_value,
            "themeFitFormula": theme_fit_formula,
            "evidencePlaceCount": len(evidence_places),
            "centerBasis": center_basis,
        },
    }

    return CardDraft(
        region_id=region_id,
        theme=theme,
        product_format=PRODUCT_FORMAT_THEME,
        score=opportunity_score,
        score_inputs=score_inputs,
        reason=reason,
        pitch=pitch_text if pitch_status == "ok" else None,
        pitch_status=pitch_status,
        review_by=today + timedelta(days=review_window_days),
        dedup_key=make_dedup_key(region_id, theme, PRODUCT_FORMAT_THEME),
        places=places,
    )


def _unique_related_key(place_id: uuid.UUID | None, name: str) -> str:
    return str(place_id) if place_id is not None else name


def _dedupe_related(places: list[CardPlace]) -> tuple[list[CardPlace], int]:
    """같은 연관 장소가 여러 중심(hub)에 걸쳐 반복 등장하면 하나로 합친다.

    TTJ021 실측 부수 발견 — 연관 장소 "카페감자밭"이 춘천 25개 중심 중 20곳의 후보
    목록에 공통 등장한다(`PLACE_HUB`엔 없어 대체 신호로도 안 걸러짐, F-O3 "결정 3"
    한계). TTJ021은 이 처리를 "카드 생성(TTJ022)이 정할 것"으로 명시적으로 남겼다 —
    그대로 두면 분산 카드 1장의 근거 장소 목록에 같은 이름이 10번 넘게 나열되어
    "근거 장소 N곳"이 사실상 중복 나열이 된다. 중심(`ROLE_CENTER`)은 서로 다른
    장소라 중복이 없다 — 연관(`ROLE_RELATED`)만 대상. 여러 중심에 걸쳐 나온
    같은 장소는 **가장 좋은(작은) `rank` 하나만** 남긴다. 반환값 두 번째는 병합되어
    사라진 중복 행 수(투명성 기록용, `score_inputs.dispersion.mergedDuplicateRelated`).
    """
    centers = [p for p in places if p.role == ROLE_CENTER]
    related = [p for p in places if p.role == ROLE_RELATED]
    best: dict[str, CardPlace] = {}
    order: list[str] = []
    for p in related:
        key = _unique_related_key(p.place_id, p.place_name)
        if key not in best:
            best[key] = p
            order.append(key)
        elif (p.rank if p.rank is not None else 10**9) < (
            best[key].rank if best[key].rank is not None else 10**9
        ):
            best[key] = p
    deduped_related = [best[k] for k in order]
    return centers + deduped_related, len(related) - len(deduped_related)


def _unique_related_count(hubs: list) -> int:
    """전체 중심(`hubs`, `hubs_per_card` 상한 적용 전) 기준 서로 다른 연관 장소 수."""
    seen: set[str] = set()
    for h in hubs:
        for c in h.candidates:
            seen.add(_unique_related_key(c.place_id, c.name))
    return len(seen)


def build_dispersion_card(
    *,
    region_id: uuid.UUID,
    region_label: str,
    concentration_risk: float,
    concentration_threshold: float,
    hub_basis: str,
    hubs: list,  # distribution.DispersionHub
    opportunity_score: float,
    opportunity_score_inputs: dict,
    score_threshold: float,
    hubs_per_card: int,
    today: date,
    review_window_days: int,
) -> CardDraft | None:
    """F-O3 분산 후보 → 카드 1장(`product_format=방문 분산형`). 중심이 0곳이면 `None`(결정 4)."""
    if not hubs:
        return None

    ranked = sorted((h for h in hubs if h.hub_rank is not None), key=lambda h: h.hub_rank)
    unranked = [h for h in hubs if h.hub_rank is None]
    ordered = ranked + unranked
    shown = ordered[:hubs_per_card]

    total_unique_candidates = _unique_related_count(hubs)  # 상한 적용 전, 서로 다른 연관 장소 수

    places_raw: list[CardPlace] = []
    for h in shown:
        places_raw.append(
            CardPlace(
                place_id=h.center_place_id,
                place_name=h.center_name,
                role=ROLE_CENTER,
                source_api="A5",
                rank=h.hub_rank,
            )
        )
        for c in h.candidates:
            places_raw.append(
                CardPlace(
                    place_id=c.place_id,
                    place_name=c.name,
                    role=ROLE_RELATED,
                    source_api="A5",
                    rank=c.rank,
                )
            )
    places, merged_duplicate_related = _dedupe_related(places_raw)
    shown_unique_candidates = len(places) - len(shown)  # 중심 수만큼 뺀 나머지 = 연관 장소 수

    coverage_note = (
        f"(전체 중심 {len(hubs)}곳 중 {len(shown)}곳 표시, 서로 다른 분산 후보 {shown_unique_candidates}곳"
        + (
            f" — 전체 중심 기준 서로 다른 후보 {total_unique_candidates}곳 중 일부"
            if shown_unique_candidates < total_unique_candidates
            else ""
        )
        + ")"
    )
    reason = (
        f"{region_label} — 집중률 예측 {concentration_risk:.4f}"
        f"(임계치 {concentration_threshold} 이상), 방문 분산 제안. "
        f"근거: {hub_basis} {coverage_note}."
    )

    score_inputs = {
        "cardType": "dispersion",
        "score": opportunity_score,
        "scoreThreshold": score_threshold,
        "opportunityScore": opportunity_score_inputs,
        "dispersion": {
            "concentrationRisk": concentration_risk,
            "concentrationThreshold": concentration_threshold,
            "hubBasis": hub_basis,
            "totalHubs": len(hubs),
            "shownHubs": len(shown),
            "totalUniqueCandidates": total_unique_candidates,
            "shownUniqueCandidates": shown_unique_candidates,
            "mergedDuplicateRelated": merged_duplicate_related,
        },
    }

    return CardDraft(
        region_id=region_id,
        theme=None,
        product_format=PRODUCT_FORMAT_DISPERSION,
        score=opportunity_score,
        score_inputs=score_inputs,
        reason=reason,
        pitch=None,
        pitch_status=None,
        review_by=today + timedelta(days=review_window_days),
        dedup_key=make_dedup_key(region_id, None, PRODUCT_FORMAT_DISPERSION),
        places=places,
    )


@dataclass(frozen=True)
class CardUpsertResult:
    """`service.py::generate_cards()`가 카드 1장 upsert 후 남기는 결과.

    `renotify`는 F-O4 "±10 이상이면 갱신 + 신규 알림" 판정 결과 — `NOTIFICATION`
    테이블(TTJ025)이 아직 없어 여기서 알림 행을 만들지는 않지만, TTJ025 가 이 필드만
    보고 바로 알림을 만들 수 있게 지금 계산해 둔다.
    """

    dedup_key: str
    region_id: uuid.UUID
    theme: str | None
    product_format: str
    action: str  # created | updated
    renotify: bool
    score_delta: float | None  # action=="created" 면 None(비교 대상이 없음)


def score_delta_triggers_renotify(
    old_score: float | None, new_score: float, delta_threshold: float
) -> bool:
    """F-O4: 기존 카드가 없으면(신규) 항상 알림 대상. 있으면 `|Δscore| >= delta_threshold`."""
    if old_score is None:
        return True
    return abs(new_score - old_score) >= delta_threshold
