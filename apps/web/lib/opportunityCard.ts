import type { Evidence } from "@/types/evidence";
import type { OpportunityCard } from "@/types/opportunities";

/**
 * 기회 카드 표시 규칙 한 곳 — 홈 알림(S1)과 대시보드 목록(S2)이 같은 문구를 쓴다.
 *
 * `GET /api/opportunities` 응답에는 Evidence 객체가 없다. 대신 근거 장소마다
 * `sourceApi`(공공API 코드)가 오고 카드에는 규칙 기반 `reason` 과 `computedAt` 이
 * 온다 — 근거 뱃지에 필요한 값이 그것들이라 여기서 Evidence 로 감싼다.
 */

/** 공공API 코드 → 사람이 읽는 이름 (`app/shared/tour_api.py` API_REGISTRY) */
const SOURCE_API_LABEL: Record<string, string> = {
  A1: "국문 관광정보",
  A2: "지역별 방문자 수",
  A3: "관광지 집중률 예측",
  A4: "기초지자체 중심 관광지",
  A5: "관광지별 연관 관광지",
  A6: "무장애 여행 정보",
  A7: "고캠핑",
  A8: "두루누비 걷기여행",
  A11: "웰니스 관광정보",
  A13: "지역별 관광 자원 수요",
  A14: "지역별 관광 수요 강도",
  A15: "지역별 관광 다양성",
  A16: "반려동물 동반여행",
};

export function sourceApiLabel(code: string | null): string {
  if (!code) return "공공 관광데이터";
  return SOURCE_API_LABEL[code] ?? code;
}

/** reason 이 지역명 접두("유성구 — ")로 시작하면 떼어 낸다. 카드에 지역명이 따로 있어 중복이다 */
export function reasonWithoutRegion(card: OpportunityCard): string {
  const m = card.reason.match(/^(.+?)\s*[—–-]\s+/);
  if (m && m[1].trim() === card.regionName) {
    return card.reason.slice(m[0].length);
  }
  return card.reason;
}

/** F-O3(분산) 카드는 theme 이 null 이다 — "미분류"로 적지 않고 상품 형식으로 부른다 */
export function cardTitle(card: OpportunityCard): string {
  return card.theme ?? card.productFormat;
}

/** 카드 → 근거 뱃지/모달이 쓰는 Evidence. 없는 값을 지어내지 않는다 */
export function cardEvidence(card: OpportunityCard): Evidence {
  const first = card.evidencePlaces[0];
  const sources = Array.from(
    new Set(card.evidencePlaces.map((p) => p.sourceApi).filter(Boolean)),
  ) as string[];

  return {
    evidenceId: `opportunity:${card.id}`,
    sourceApi: sources.length
      ? sources.map(sourceApiLabel).join(" · ")
      : "공공 관광데이터",
    // 규칙 기반 reason 만 인용한다. LLM 이 만든 pitch 는 근거가 아니다 (TTJ022)
    reason: reasonWithoutRegion(card),
    role: first?.role,
    fetchedAt: card.computedAt,
    note:
      card.evidencePlaces.some((p) => p.placeId === null)
        ? "일부 근거 장소는 국문 관광정보와 이름이 매칭되지 않아 상세 정보를 붙이지 못했습니다."
        : undefined,
  };
}

/** "남이섬(중심 관광지) 외 2곳" — screen-design.md S2 목업 문구 */
export function evidenceSummary(card: OpportunityCard): string {
  const [first, ...rest] = card.evidencePlaces;
  if (!first) return "근거 장소 없음";
  const head = `${first.name}(${first.role})`;
  return rest.length ? `${head} 외 ${rest.length}곳` : head;
}

/** 알림 사유 문구 (TTJ025) */
export function notificationLabel(card: OpportunityCard): string | null {
  const n = card.notification;
  if (!n) return null;
  if (n.reason === "score_changed" && n.scoreDelta !== null) {
    const sign = n.scoreDelta > 0 ? "+" : "";
    return `점수 변동 ${sign}${n.scoreDelta.toFixed(1)}`;
  }
  return n.reason === "new_card" ? "새 기회" : n.reason;
}
