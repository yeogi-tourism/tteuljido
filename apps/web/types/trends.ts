import type { Evidence } from "./evidence";

/** GET /api/trends — api-contract.md 1장, TTJ017 */
export interface Metric {
  value: number;
  unit?: string;
  evidence: Evidence;
}

export interface ConcentrationPoint {
  date: string;
  value: number;
  /**
   * 예측 구간 여부. A3(관광지 집중률 "예측") 응답에는 실측과 예측이 섞여 들어온다.
   * 예측을 실측처럼 그리면 확정 표현 금지 원칙(TTJ048)에 어긋나므로 화면에서 구분한다.
   * 백엔드 합의 필요 — 현재 api-contract.md 에는 이 필드가 없다.
   */
  forecast?: boolean;
}

export interface TrendsResponse {
  region: { areaCode: string; sigunguCode: string; name: string };
  visitorTrend: { changeRate: number; unit: string; evidence: Evidence };
  demandScore: Metric;
  diversityScore: Metric;
  /** 30일, 날짜순 (TTJ008) */
  concentration30d: ConcentrationPoint[];
  /** 기준일 — 모든 지표에 병기 (TTJ017) */
  asOf: string;
}

/** GET /api/trends/compare — 최대 3개 지역, 정규화 점수 (TTJ018) */
export interface CompareRegion {
  areaCode: string;
  sigunguCode: string;
  name: string;
  normalizedScore: number;
  demandScore: number;
  diversityScore: number;
  visitorChangeRate: number;
}

export interface CompareResponse {
  regions: CompareRegion[];
  asOf: string;
}
