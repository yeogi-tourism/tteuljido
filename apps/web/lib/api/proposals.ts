import { fetchJson, USE_MOCK } from "../fetchJson";
import { mockProposals } from "../mocks/proposals";
import { buildTitle, mockParse, mockProposal } from "../mocks/proposalDetail";
import { addCreated, createdAsListItems, isConfirmed } from "../mocks/store";
import type { ProposalListResponse, ProposalStatus } from "@/types/proposals";
import type {
  Conditions,
  ParseResponse,
  ProposalDetail,
} from "@/types/proposalDetail";

/** 백엔드 app/proposals/ 와 1:1 대응 */

export async function listProposals(opts: {
  status?: ProposalStatus;
  limit?: number;
  offset?: number;
} = {}): Promise<ProposalListResponse> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 600));

    // 새로 만든 기획이 위에 오고, 확정한 기본 목데이터는 상태를 갱신해 보여준다
    const base = mockProposals.items.map((p) =>
      isConfirmed(p.id) ? { ...p, status: "confirmed" as const } : p,
    );
    const all = [...createdAsListItems(), ...base];
    const items = opts.status
      ? all.filter((p) => p.status === opts.status)
      : all;

    return { items: items.slice(0, opts.limit ?? 20), total: items.length };
  }

  const params = new URLSearchParams();
  if (opts.status) params.set("status", opts.status);
  params.set("limit", String(opts.limit ?? 20));
  params.set("offset", String(opts.offset ?? 0));
  return fetchJson<ProposalListResponse>(`/api/proposals?${params}`);
}

/* ── S4~S6 ─────────────────────────────────────────── */

/** 자연어 → 구조화 조건. unresolvedFields 는 임의로 채우지 않는다 (TTJ035) */
export async function parseRequest(text: string): Promise<ParseResponse> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 900));
    return mockParse(text);
  }
  return fetchJson<ParseResponse>("/api/proposals/parse", {
    method: "POST",
    body: JSON.stringify({ text }),
  });
}

/** 생성은 3~10초 걸린다 → 호출부에서 진행 표시 필수 (TTJ066) */
export async function createProposal(
  conditions: Conditions,
): Promise<{ id: string }> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 2200));
    const created = addCreated(conditions, buildTitle(conditions));
    return { id: created.id };
  }
  return fetchJson<{ id: string }>("/api/proposals", {
    method: "POST",
    body: JSON.stringify({ conditions }),
  });
}

export async function getProposal(id: string): Promise<ProposalDetail> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 500));
    return mockProposal(id);
  }
  return fetchJson<ProposalDetail>(`/api/proposals/${id}`);
}
