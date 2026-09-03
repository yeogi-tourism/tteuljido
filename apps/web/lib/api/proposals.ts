import { fetchJson, USE_MOCK } from "../fetchJson";
import { mockProposals } from "../mocks/proposals";
import { buildTitle, mockProposal } from "../mocks/proposalDetail";
import {
  addCreated,
  createdAsListItems,
  isConfirmed,
  resetStore,
  setStatus,
} from "../mocks/store";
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

/**
 * 사용자의 자연어 요청을 실제 백엔드와 Gemini 파이프라인으로 구조화한다.
 *
 * 이슈 #15부터 이 기능만 먼저 실제 API로 전환한다. 다른 기획 기능은 후속
 * 엔드포인트가 완성될 때까지 `USE_MOCK` 분기를 유지해야 하므로 여기에서는
 * 전역 데이터 소스 설정을 확인하지 않는다. 세션은 HttpOnly 쿠키로 인증하므로
 * 로컬의 교차 출처 요청에도 쿠키가 전달되도록 credentials를 명시한다.
 */
export async function parseRequest(text: string): Promise<ParseResponse> {
  return fetchJson<ParseResponse>("/api/proposals/parse", {
    method: "POST",
    credentials: "include",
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

/**
 * 상품 확정 (TTJ047). `PATCH /api/proposals/{id}` 의 status 만 보내는 형태
 * (api-contract.md 3장 — 세 필드 모두 선택, 보낸 것만 반영).
 *
 * 프론트의 버튼 비활성은 실수 방지일 뿐이고, 확정 가능 여부의 최종 판단은 서버에 있다.
 * 미확인 경고가 남아 있으면 서버가 `400 VALIDATION_FAILED` 로 거부하므로
 * 호출부는 반드시 await 하고 실패를 화면에 드러내야 한다 — 던지고 바로 이동하면
 * 확정되지 않은 기획을 확정된 것처럼 보여주게 된다.
 */
export async function confirmProposal(id: string): Promise<void> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 400));
    setStatus(id, "confirmed");
    return;
  }
  await fetchJson<unknown>(`/api/proposals/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ status: "confirmed" }),
  });
}

/* ── 데모 전용 ─────────────────────────────────────────
 * 아래 둘은 mock 저장소(localStorage)가 있을 때만 의미가 있다.
 * API 모드에서는 서버가 저장의 주인이므로 "초기화"라는 개념 자체가 없다.
 * mocks 폴더를 지울 때 이 블록과 ResetDemoData 컴포넌트도 함께 지운다. */

/** 데모 데이터 초기화 버튼을 띄울지. API 모드면 false */
export const CAN_RESET_DEMO = USE_MOCK;

export function resetDemoData() {
  if (USE_MOCK) resetStore();
}
