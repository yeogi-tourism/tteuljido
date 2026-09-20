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
  A9: "관광사진",
  A10: "영문 관광정보",
  A11: "웰니스 관광정보",
  A12: "관광공모전 수상작",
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
        ? "일부 근거 장소는 공공 관광데이터의 장소 정보에서 같은 이름을 찾지 못해, 주소·분류 같은 상세 정보를 함께 보여 드리지 못했습니다."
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

const ROLE_CENTER = "중심 관광지";
const ROLE_RELATED = "연관 관광지";

/** "A·B·C 외 N곳" — 이름은 최대 `max`개만 보이고 나머지는 곳 수로 줄인다 */
function namesWithRest(names: string[], max: number): string {
  const shown = names.slice(0, max).join("·");
  return names.length > max ? `${shown} 외 ${names.length - max}곳` : shown;
}

/**
 * 방문 분산형 카드의 "분산 제안 요약" 문장 — 근거 장소(중심 관광지·연관 관광지)의 이름만으로 조립한다.
 * LLM 설명(`pitch`)이 없는 분산형 카드(F-O3 는 규칙 기반이라 LLM 을 쓰지 않는다)에서 테마 카드의
 * "AI 참고 설명" 자리를 메운다. AI 가 쓴 글이 아니므로 화면에서도 "AI"라고 적지 않는다.
 * 근거 장소에 없는 이름은 쓰지 않는다. 분산형이 아니거나 중심·연관 장소가 모두 없으면 null.
 */
export function dispersionSummary(card: OpportunityCard): string | null {
  if (card.productFormat !== "방문 분산형") return null;
  const uniq = (role: string) =>
    Array.from(new Set(card.evidencePlaces.filter((p) => p.role === role).map((p) => p.name)));
  const centers = uniq(ROLE_CENTER);
  const related = uniq(ROLE_RELATED);
  if (centers.length === 0 || related.length === 0) return null;
  return `방문이 몰리는 중심 관광지(${namesWithRest(centers, 3)})와 함께 연관 관광지(${namesWithRest(related, 3)})를 안내해 방문을 분산합니다.`;
}
