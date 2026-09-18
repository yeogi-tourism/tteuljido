import { fetchJson } from "../fetchJson";
import type {
  OpportunitiesResponse,
  OpportunityQuery,
  ToProposalResponse,
} from "@/types/opportunities";
import type { Conditions } from "@/types/proposalDetail";

/** 백엔드 app/opportunities/ 와 1:1 대응 */

function toQuery(q: OpportunityQuery): string {
  const params = new URLSearchParams();
  if (q.regionCode) params.set("regionCode", q.regionCode);
  if (q.theme) params.set("theme", q.theme);
  if (q.format) params.set("format", q.format);
  if (q.minScore !== undefined) params.set("minScore", String(q.minScore));
  if (q.unreadOnly) params.set("unreadOnly", "true");
  // 서버 기본값이 score 라 굳이 실어 보내지 않는다
  if (q.sortBy && q.sortBy !== "score") params.set("sortBy", q.sortBy);
  const s = params.toString();
  return s ? `?${s}` : "";
}

/** 필터는 전부 서버가 건다 — 목록을 통째로 받아 화면에서 거르면 페이지가 커질수록 어긋난다 */
export async function getOpportunities(
  query: OpportunityQuery = {},
): Promise<OpportunitiesResponse> {
  return fetchJson<OpportunitiesResponse>(`/api/opportunities${toQuery(query)}`);
}

/** 읽음 처리. 204 No Content. 이미 읽은 카드도 204(멱등) */
export async function markOpportunityRead(id: string): Promise<void> {
  await fetchJson<void>(`/api/opportunities/${id}/read`, { method: "POST" });
}

/**
 * "이 아이디어로 상품 만들기" — 기회 카드 근거를 요청형 생성 입력값으로 변환 (TTJ024).
 *
 * 서버 응답의 `conditions`는 `POST /api/proposals`가 받는 `Conditions`와 완전히 같은
 * shape이라 필드 매핑 없이 그대로 생성 요청에 실어 보낼 수 있다(round-trip 백엔드가
 * 보장). `defaultedFields`는 카드 근거가 아니라 서버가 기본값(1박 2일 등)으로 채운
 * 필드 이름 — 폼 생략 여부·안내 문구는 호출부(page.tsx)가 이 값으로 판단한다.
 */
export interface CardPrefill {
  sourceCardId: string;
  conditions: Conditions;
  defaultedFields: string[];
  regionName: string;
  theme: string | null;
  reason: string;
  evidenceCount: number;
}

export async function opportunityToProposal(
  id: string,
): Promise<CardPrefill> {
  const res = await fetchJson<ToProposalResponse>(
    `/api/opportunities/${id}/to-proposal`,
    { method: "POST" },
  );

  const { conditions, defaultedFields, sourceCard } = res;

  return {
    sourceCardId: res.sourceCardId,
    conditions,
    defaultedFields,
    regionName: sourceCard.regionName,
    theme: sourceCard.theme,
    reason: sourceCard.reason,
    evidenceCount: sourceCard.evidencePlaceCount,
  };
}
