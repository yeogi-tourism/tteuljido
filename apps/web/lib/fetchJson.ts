/**
 * 공용 fetch 유틸 — frontend-structure.md "타입 안전 fetch 패턴".
 *
 * 브라우저에서 직접 /api/* 를 호출한다. Next.js 서버는 화면만 서빙한다
 * (deployment-spec.md). 그래서 API_BASE 는 demo 에서 빈 문자열 = 상대경로.
 */

/** api-contract.md 0장 공통 에러 코드 */
import type { ProposalValidation } from "@/types/proposalDetail";

export type ApiErrorCode =
  | "NO_MATCH"
  | "VALIDATION_FAILED"
  | "UPSTREAM_API_ERROR"
  | "LLM_GENERATION_FAILED"
  | "LLM_RATE_LIMITED"
  | "NOT_FOUND"
  | "UNAUTHENTICATED"
  | "FORBIDDEN"
  | "PASSWORD_CHANGE_REQUIRED"
  | "REQUEST_TIMEOUT";

export interface ApiErrorBody {
  // 백엔드 `_body()`(app/shared/exceptions.py)가 details 딕셔너리를 error 객체에
  // 바로 병합한다 — 중첩 아님. LLM_RATE_LIMITED 만 retryAfterSec 를 싣는다
  error: {
    code: ApiErrorCode | string;
    message: string;
    field?: string;
    retryAfterSec?: number;
    noMatch?: boolean;
    themeOk?: boolean;
    conflicts?: ProposalValidation["conflicts"];
    warnings?: ProposalValidation["warnings"];
    /** 확정 거부(VALIDATION_FAILED)에는 warnings 대신 이 이름으로 온다 */
    blockingWarnings?: ProposalValidation["warnings"];
    /** 확정 시 확인 표시가 필요한 경고 ID */
    unacknowledgedWarnings?: string[];
  };
}

/** 에러 코드 → 화면 문구 (screen-design.md 2장). 화면마다 다시 쓰지 말 것 */
export const API_ERROR_MESSAGE: Record<ApiErrorCode, string> = {
  NO_MATCH: "조건에 맞는 관광 근거를 찾지 못했습니다.",
  VALIDATION_FAILED: "입력값을 다시 확인해 주세요.",
  UPSTREAM_API_ERROR:
    "공공 관광데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.",
  LLM_GENERATION_FAILED:
    "생성에 실패했습니다. 조건을 조금 바꿔 다시 시도해 주세요.",
  LLM_RATE_LIMITED: "AI 요청이 잠시 많습니다. 1분 후 다시 시도해 주세요.",
  NOT_FOUND: "찾을 수 없는 기획입니다.",
  UNAUTHENTICATED: "로그인이 필요합니다.",
  FORBIDDEN: "권한이 없습니다.",
  PASSWORD_CHANGE_REQUIRED: "비밀번호를 먼저 변경해 주세요.",
  REQUEST_TIMEOUT: "요청 시간이 30초를 넘었습니다. 다시 시도해 주세요.",
};

/** 본문 없는 응답(401 등)에도 코드가 붙게 한다 */
function codeFromStatus(status: number): ApiErrorCode {
  if (status === 401) return "UNAUTHENTICATED";
  if (status === 403) return "FORBIDDEN";
  if (status === 404) return "NOT_FOUND";
  if (status === 400) return "VALIDATION_FAILED";
  return "UPSTREAM_API_ERROR";
}

export class ApiError extends Error {
  readonly code: string;
  readonly field?: string;
  readonly status: number;
  /** LLM_RATE_LIMITED 에만 실린다. 없으면 즉시 재시도 가능한 일반 에러로 다룬다 */
  readonly retryAfterSec?: number;
  readonly noMatch: boolean;
  readonly validation?: ProposalValidation;
  readonly unacknowledgedWarnings?: string[];

  constructor(status: number, body?: ApiErrorBody) {
    const code = body?.error?.code ?? codeFromStatus(status);
    super(
      // 서버가 준 구체적 문구가 있으면 그쪽이 낫다. 없을 때만 공통 문구로 떨어진다
      body?.error?.message ??
        API_ERROR_MESSAGE[code as ApiErrorCode] ??
        API_ERROR_MESSAGE.UPSTREAM_API_ERROR,
    );
    this.name = "ApiError";
    this.code = code;
    this.field = body?.error?.field;
    this.status = status;
    this.retryAfterSec = body?.error?.retryAfterSec as number | undefined;
    this.noMatch = code === "NO_MATCH" || body?.error?.noMatch === true;
    this.unacknowledgedWarnings = body?.error?.unacknowledgedWarnings;
    const detail = body?.error;
    if (detail && typeof detail.themeOk === "boolean") {
      this.validation = {
        themeOk: detail.themeOk,
        conflicts: detail.conflicts ?? [],
        warnings: detail.warnings ?? [],
      };
    } else if (detail && (detail.conflicts?.length || detail.blockingWarnings?.length || detail.unacknowledgedWarnings?.length)) {
      // 확정 거부 응답 — 클라이언트가 모르던 경고(저장 시점 이후 재검증으로 생긴 것)도 같이 돌려준다
      this.validation = {
        themeOk: true,
        conflicts: detail.conflicts ?? [],
        warnings: detail.warnings ?? detail.blockingWarnings ?? [],
      };
    }
  }
}

// ?? "" 필수 — demo 는 상대경로로 호출한다 (deployment-spec.md 5-2)
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

export async function fetchJson<T>(
  path: string,
  init?: RequestInit,
  options?: { timeoutMs?: number | null },
): Promise<T> {
  const controller = new AbortController();
  const timeoutMs = options?.timeoutMs === undefined ? 30_000 : options.timeoutMs;
  const timeout = timeoutMs === null ? undefined : setTimeout(() => controller.abort("timeout"), timeoutMs);
  const externalSignal = init?.signal;
  const abortFromCaller = () => controller.abort(externalSignal?.reason);
  externalSignal?.addEventListener("abort", abortFromCaller, { once: true });
  if (externalSignal?.aborted) abortFromCaller();

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      // 로컬에서는 프론트(3000)와 API(8000)가 교차 출처다. 모든 인증 API가
      // HttpOnly 세션 쿠키를 주고받을 수 있도록 공통 계층에서 항상 포함한다.
      credentials: "include",
      headers: { "Content-Type": "application/json", ...init?.headers },
      ...init,
      signal: controller.signal,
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
  } catch (error) {
    if (controller.signal.aborted && !externalSignal?.aborted) {
      throw new ApiError(408, {
        error: {
          code: "REQUEST_TIMEOUT",
          message: API_ERROR_MESSAGE.REQUEST_TIMEOUT,
        },
      });
    }
    throw error;
  } finally {
    clearTimeout(timeout);
    externalSignal?.removeEventListener("abort", abortFromCaller);
  }
}

/** 백엔드 미완성 구간은 mock 으로 개발한다 (memory: 프론트 선행) */
export const USE_MOCK = process.env.NEXT_PUBLIC_DATA_SOURCE === "mock";
