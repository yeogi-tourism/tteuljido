import { fetchJson } from "../fetchJson";
import type { LlmUsageResponse, ProposalQuality } from "@/types/observability";

export function getLlmUsage(startDate: string, endDate: string) {
  const query = new URLSearchParams({ startDate, endDate });
  return fetchJson<LlmUsageResponse>(`/api/llm/usage?${query}`);
}

export function getProposalQuality(proposalId: string) {
  return fetchJson<ProposalQuality>(`/api/proposals/${proposalId}/quality`);
}
