import { fetchJson, USE_MOCK } from "../fetchJson";

/**
 * 공공API 연결 상태. 사용자가 "데이터가 왜 안 나오지"를 스스로 판단할 수 있게 한다.
 *
 * **지금 `GET /api/health` 는 서버 생존만 알려준다** — 응답이 `{ status, env }` 뿐이라
 * degraded(캐시 표시 중)를 구분할 근거가 없다. 공공API 연결 상태까지 담는 것은 백엔드
 * P9 몫이고, 그때까지 여기서는 ok/down 두 가지만 실제로 나온다.
 */
export type HealthState = "ok" | "degraded" | "down";

/** 백엔드 `app/main.py::health()` 의 실제 응답 */
interface ApiHealthBody {
  status: string;
  env: string;
}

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
  // 응답 필드 이름이 프론트 표시 모델과 다르다. 그대로 받아 쓰면 undefined 가 화면에 남는다
  const body = await fetchJson<ApiHealthBody>("/api/health");
  return {
    state: body.status === "ok" ? "ok" : "down",
    checkedAt: new Date().toISOString(),
  };
}
