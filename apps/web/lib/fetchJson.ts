/**
 * 공용 fetch 유틸 — frontend-structure.md "타입 안전 fetch 패턴".
 *
 * 브라우저에서 직접 /api/* 를 호출한다. Next.js 서버는 화면만 서빙한다
 * (deployment-spec.md). 그래서 API_BASE 는 demo 에서 빈 문자열 = 상대경로.
 */

/** api-contract.md 0장 공통 에러 코드 */
export type ApiErrorCode =
  | "VALIDATION_FAILED"
  | "UPSTREAM_API_ERROR"
  | "LLM_GENERATION_FAILED"
  | "NOT_FOUND";

export interface ApiErrorBody {
  error: { code: ApiErrorCode | string; message: string; field?: string };
}

/** 에러 코드 → 화면 문구 (screen-design.md 2장). 화면마다 다시 쓰지 말 것 */
export const API_ERROR_MESSAGE: Record<ApiErrorCode, string> = {
  VALIDATION_FAILED: "입력값을 다시 확인해 주세요.",
  UPSTREAM_API_ERROR:
    "관광공사 데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.",
  LLM_GENERATION_FAILED:
    "생성에 실패했습니다. 조건을 조금 바꿔 다시 시도해 주세요.",
  NOT_FOUND: "찾을 수 없는 기획입니다.",
};

export class ApiError extends Error {
  readonly code: string;
  readonly field?: string;
  readonly status: number;

  constructor(status: number, body?: ApiErrorBody) {
    const code = body?.error?.code ?? "UPSTREAM_API_ERROR";
    super(
      API_ERROR_MESSAGE[code as ApiErrorCode] ??
        body?.error?.message ??
        API_ERROR_MESSAGE.UPSTREAM_API_ERROR,
    );
    this.name = "ApiError";
    this.code = code;
    this.field = body?.error?.field;
    this.status = status;
  }
}

// ?? "" 필수 — demo 는 상대경로로 호출한다 (deployment-spec.md 5-2)
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

export async function fetchJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });

  if (!res.ok) {
    let body: ApiErrorBody | undefined;
    try {
      body = (await res.json()) as ApiErrorBody;
    } catch {
      /* 본문이 JSON 이 아닌 경우도 있다 (502, 프록시 에러 등) */
    }
    throw new ApiError(res.status, body);
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** 백엔드 미완성 구간은 mock 으로 개발한다 (memory: 프론트 선행) */
export const USE_MOCK = process.env.NEXT_PUBLIC_DATA_SOURCE !== "api";
