import type { Evidence, EvidencePlace } from "./evidence";

/** GET /api/opportunities — api-contract.md 1장 */
export interface OpportunityCard {
  id: string;
  /** "areaCode/sigunguCode" 형식. 예: "32/1" */
  regionCode: string;
  theme: string;
  reason: string;
  /** 검토 시기 (YYYY-MM-DD) */
  reviewBy: string;
  productFormat: string;
  score: number;
  evidencePlaces: EvidencePlace[];
  read: boolean;
  evidence?: Evidence;
  /** 표시용 지역명. 계약에 없으면 regions 로 조인한다 */
  regionName?: string;
}

export interface OpportunitiesResponse {
  cards: OpportunityCard[];
}

export interface OpportunityQuery {
  regionCode?: string;
  theme?: string;
  format?: string;
  minScore?: number;
  unreadOnly?: boolean;
}
