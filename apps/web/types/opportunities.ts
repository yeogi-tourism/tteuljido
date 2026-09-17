/**
 * GET /api/opportunities · POST /{id}/read · POST /{id}/to-proposal
 * — api-contract.md 1장 (TTJ023·TTJ024·TTJ025).
 * 백엔드 `app/opportunities/schema.py` 와 1:1.
 */

import type { Conditions } from "./proposalDetail";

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

/** S4 "기회 카드에서 시작" 배너용 참고 정보 */
export interface ToProposalSourceCard {
  regionName: string;
  theme: string | null;
  productFormat: string;
  reason: string;
  evidencePlaceCount: number;
  evidencePlaces: OpportunityPlace[];
}

/**
 * `conditions`는 `POST /api/proposals`가 받는 `Conditions`와 완전히 같은 shape이다 —
 * 프론트는 폼을 거치지 않고 이 값을 그대로 생성 요청 바디에 실어 보낼 수 있다.
 * 카드에 없는 `nights`/`days`는 서버가 기본값(1박 2일)으로 채우며, 그렇게 채운
 * 필드 이름만 `defaultedFields`에 담아 알려준다(예: `["nights","days"]`).
 */
export interface ToProposalResponse {
  /** POST /api/proposals 에 그대로 실어 보낼 FK — 선제형 근거를 최종까지 유지한다 */
  sourceCardId: string;
  conditions: Conditions;
  defaultedFields: string[];
  sourceCard: ToProposalSourceCard;
}
