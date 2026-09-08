import { fetchJson, USE_MOCK } from "../fetchJson";
import { mockOpportunities } from "../mocks/opportunities";
import type {
  OpportunitiesResponse,
  OpportunityQuery,
} from "@/types/opportunities";
import type { Conditions } from "@/types/proposalDetail";
import { DEFAULT_CONDITIONS } from "../mocks/proposalDetail";

/** 백엔드 app/opportunities/ 와 1:1 대응 */

function toQuery(q: OpportunityQuery): string {
  const params = new URLSearchParams();
  if (q.regionCode) params.set("regionCode", q.regionCode);
  if (q.theme) params.set("theme", q.theme);
  if (q.format) params.set("format", q.format);
  if (q.minScore !== undefined) params.set("minScore", String(q.minScore));
  if (q.unreadOnly) params.set("unreadOnly", "true");
  const s = params.toString();
  return s ? `?${s}` : "";
}

export async function getOpportunities(
  query: OpportunityQuery = {},
): Promise<OpportunitiesResponse> {
  if (USE_MOCK) {
    await delay(400);
    let cards = mockOpportunities.cards;
    if (query.unreadOnly) cards = cards.filter((c) => !c.read);
    if (query.minScore !== undefined)
      cards = cards.filter((c) => c.score >= query.minScore!);
    return { cards };
  }
  return fetchJson<OpportunitiesResponse>(`/api/opportunities${toQuery(query)}`);
}

/** 읽음 처리. 204 No Content */
export async function markOpportunityRead(id: string): Promise<void> {
  if (USE_MOCK) {
    await delay(200);
    const card = mockOpportunities.cards.find((c) => c.id === id);
    if (card) card.read = true;
    return;
  }
  await fetchJson<void>(`/api/opportunities/${id}/read`, { method: "POST" });
}

function delay(ms: number) {
  return new Promise((r) => setTimeout(r, ms));
}

/**
 * "이 아이디어로 상품 만들기" — 기회 카드 근거를 요청형 생성 입력값으로 변환 (TTJ024).
 * 사용자가 조건을 수정해도 원래 근거는 최종 상품까지 유지된다.
 */
export async function opportunityToProposal(
  id: string,
): Promise<{
  sourceCardId: string;
  conditions: Conditions;
  evidenceCount: number;
  regionName: string;
  theme: string;
}> {
  if (USE_MOCK) {
    await delay(500);
    const card = mockOpportunities.cards.find((c) => c.id === id);
    return {
      sourceCardId: id,
      conditions: {
        ...DEFAULT_CONDITIONS,
        regionLabel: card?.regionName ?? DEFAULT_CONDITIONS.regionLabel,
        themes: card ? [card.theme] : DEFAULT_CONDITIONS.themes,
      },
      evidenceCount: card?.evidencePlaces.length ?? 0,
      regionName: card?.regionName ?? "",
      theme: card?.theme ?? "",
    };
  }
  const result = await fetchJson<{
    sourceCardId: string;
    conditions: Conditions;
    sourceCard: {
      regionName: string;
      theme: string | null;
      evidencePlaceCount: number;
    };
  }>(`/api/opportunities/${id}/to-proposal`, { method: "POST" });
  return {
    sourceCardId: result.sourceCardId,
    conditions: result.conditions,
    evidenceCount: result.sourceCard.evidencePlaceCount,
    regionName: result.sourceCard.regionName,
    theme: result.sourceCard.theme ?? "방문 분산",
  };
}
