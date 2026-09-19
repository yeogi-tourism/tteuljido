/** 기획 상태 — data-model.md 4장 상태 전이 */
export type ProposalStatus = "draft" | "selected" | "editing" | "confirmed";

/** GET /api/proposals 목록 항목 — S1 "최근 기획" 표 (TTJ003) */
export interface ProposalListItem {
  id: string;
  /**
   * 관리번호 (TTJ-2026-0810-01). 행정 실무에서는 문서번호로 부르기 때문에
   * 내부 id 와 별개로 사람이 읽는 번호가 필요하다. 백엔드 발번 필요 — 계약 미반영.
   */
  docNo: string;
  regionName: string;
  theme: string[];
  status: ProposalStatus;
  owner: string;
  createdAt: string;
  updatedAt: string;
}

export interface ProposalListResponse {
  items: ProposalListItem[];
  total: number;
}

export const PROPOSAL_STATUS_LABEL: Record<ProposalStatus, string> = {
  draft: "초안",
  selected: "후보 선택됨",
  editing: "편집중",
  confirmed: "확정",
};
