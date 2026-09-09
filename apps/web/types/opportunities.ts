/**
 * GET /api/opportunities · POST /{id}/read · POST /{id}/to-proposal
 * — api-contract.md 1장 (TTJ023·TTJ024·TTJ025).
 * 백엔드 `app/opportunities/schema.py` 와 1:1.
 */

/**
 * 카드 근거 장소 1건.
 * `placeId` 는 `PLACE`(A1) 매칭에 성공한 경우에만 값이 있다(매칭 상한 최대 75%) —
 * null 이어도 `name` 은 항상 있으므로 화면에는 이름으로 표시한다.
 */
export interface OpportunityPlace {
  placeId: string | null;
  name: string;
  /** "중심 관광지" | "연관 관광지" */
  role: string;
  /** 출처 공공API 코드. 예: "A5", "A16" */
  sourceApi: string | null;
  rank: number | null;
}

/** 그 카드에서 마지막으로 발생한 알림 (TTJ025) */
export interface OpportunityNotification {
  /** new_card(그 조건의 카드가 처음 생김) | score_changed(F-O4 ±10 이상 변동) */
  reason: string;
  createdAt: string;
  /** reason === "new_card" 면 null */
  scoreDelta: number | null;
}

export interface OpportunityCard {
  id: string;
  /** 법정동 시군구 5자리. 예: "51110"(춘천시) */
  regionCode: string;
  regionName: string;
  /** F-O3(방문 분산형) 카드는 테마 개념이 없어 null 이다 */
  theme: string | null;
  /** "체류시간 연장형" | "방문 분산형" */
  productFormat: string;
  score: number;
  /** 규칙 기반 근거 문장. LLM 이 만든 pitch 와 섞지 않는다 */
  reason: string;
  evidencePlaces: OpportunityPlace[];
  /** 검토 시기 (YYYY-MM-DD) */
  reviewBy: string;
  read: boolean;
  computedAt: string;
  /**
   * 참고용 LLM 설명. `pitchStatus !== "ok"` 면 항상 null 이다 —
   * 검증된 `reason` 과 구분해서 쓰라는 뜻이다 (TTJ022·023).
   */
  pitch: string | null;
  /** ok | llm_failed | skipped | null */
  pitchStatus: string | null;
  notification: OpportunityNotification | null;
}

export interface OpportunitiesResponse {
  cards: OpportunityCard[];
}

/** score(기본, 높은 점수순) | reviewBy(검토 임박순). 그 외 값은 서버가 400 */
export type OpportunitySortBy = "score" | "reviewBy";

export interface OpportunityQuery {
  regionCode?: string;
  theme?: string;
  format?: string;
  minScore?: number;
  unreadOnly?: boolean;
  sortBy?: OpportunitySortBy;
}

/* ---------------------------------------------- POST /{id}/to-proposal (TTJ024) */

export interface ToProposalPeriod {
  nights: number;
  days: number;
}

/**
 * 서버가 만들어 준 사전 채움 조건. 카드에 대응 정보가 없는 필드는 임의로 채우지
 * 않고 null + `unresolvedFields` 로 온다 (TTJ035).
 */
export interface ToProposalConditions {
  regionCode: string;
  period: ToProposalPeriod | null;
  theme: string[];
  target: string | null;
  mustInclude: string[];
  mustExclude: string[];
  unresolvedFields: string[];
}

/** S4 "기회 카드에서 시작" 배너용 참고 정보 */
export interface ToProposalSourceCard {
  regionName: string;
  theme: string | null;
  productFormat: string;
  reason: string;
  evidencePlaceCount: number;
  evidencePlaces: OpportunityPlace[];
}

export interface ToProposalResponse {
  /** POST /api/proposals 에 그대로 실어 보낼 FK — 선제형 근거를 최종까지 유지한다 */
  sourceCardId: string;
  conditions: ToProposalConditions;
  sourceCard: ToProposalSourceCard;
}
