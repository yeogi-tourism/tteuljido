import { fetchJson, USE_MOCK } from "../fetchJson";

/**
 * 공공API 연결 상태. 사용자가 "데이터가 왜 안 나오지"를 스스로 판단할 수 있게 한다.
 * 백엔드는 캐시 → mock 순으로 폴백하므로(deployment-spec.md), degraded 상태를 구분해 보여준다.
 *
 * 엔드포인트는 아직 계약에 없다 — 백엔드 합의 필요.
 */
export type HealthState = "ok" | "degraded" | "down";

export interface HealthResponse {
  state: HealthState;
  /** 마지막으로 공공API 응답을 받은 시각 */
  checkedAt: string;
}

export const HEALTH_LABEL: Record<HealthState, string> = {
  ok: "관광데이터 정상 연결",
  degraded: "캐시 데이터로 표시 중",
  down: "관광데이터 연결 끊김",
};

export async function getHealth(): Promise<HealthResponse> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 300));
    return { state: "ok", checkedAt: new Date().toISOString() };
  }
  return fetchJson<HealthResponse>("/api/health");
}
