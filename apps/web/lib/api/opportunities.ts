import { fetchJson } from "../fetchJson";
import type {
  OpportunitiesResponse,
  OpportunityQuery,
  ToProposalResponse,
} from "@/types/opportunities";
import type { ParseResponse } from "@/types/proposalDetail";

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
 * 서버 응답(`ToProposalResponse`)과 S4 조건 폼(`ParseResponse`)은 필드 이름이 다르다.
 * 서버는 `regionCode`/`period`/`target`/`mustInclude`, 폼은 `ldongCode`/`nights`·`days`/
 * `audience`/`mustPlaces` 를 쓴다. 변환을 화면에 두면 화면마다 규칙이 갈리므로 여기서 한다.
 */
export interface CardPrefill {
  sourceCardId: string;
  parsed: ParseResponse;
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

  const { conditions, sourceCard } = res;

  return {
    sourceCardId: res.sourceCardId,
    regionName: sourceCard.regionName,
    theme: sourceCard.theme,
    reason: sourceCard.reason,
    evidenceCount: sourceCard.evidencePlaceCount,
    parsed: {
      conditions: {
        ldongCode: conditions.regionCode,
        regionLabel: sourceCard.regionName,
        nights: conditions.period?.nights ?? null,
        days: conditions.period?.days ?? null,
        themes: conditions.theme,
        audience: conditions.target,
        mustPlaces: conditions.mustInclude,
        excludePlaces: conditions.mustExclude,
        // 서버는 체크박스형 조건을 주지 않는다. 없는 값을 만들지 않고 비워 둔다
        flags: {},
      },
      // 서버의 `target` 은 폼에서 `audience` 라는 이름으로 표시된다
      unresolvedFields: conditions.unresolvedFields.map((f) =>
        f === "target" ? "audience" : f,
      ),
    },
  };
}
