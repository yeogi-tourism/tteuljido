import { ApiError, fetchJson, USE_MOCK } from "../fetchJson";
import { mockAuth } from "../mocks/auth";
import type {
  CreateMemberRequest,
  CreateMemberResponse,
  LoginRequest,
  MembersResponse,
  Member,
  ResetPasswordResponse,
  Session,
} from "@/types/auth";

/**
 * 계정 API (api-contract.md 4장).
 *
 * 세션은 **서버가 발급한 HttpOnly 쿠키**로 다닌다 — 토큰을 본문으로 받아
 * 저장하지 않는다. 그래서 모든 호출에 `credentials: "include"` 가 붙는다.
 *
 * mock 분기는 백엔드가 붙으면 사라진다. 화면은 이 파일만 보므로 그대로 남는다.
 */
const withCredentials: RequestInit = { credentials: "include" };

export async function login(req: LoginRequest): Promise<Session> {
  if (USE_MOCK) {
    const session = mockAuth.login(req);
    // 회사코드·아이디·비밀번호 중 무엇이 틀렸는지 구분하지 않는다 (F-A1)
    if (!session) throw new ApiError(401);
    return session;
  }
  return fetchJson<Session>("/api/auth/login", {
    ...withCredentials,
    method: "POST",
    body: JSON.stringify(req),
  });
}

export async function logout(): Promise<void> {
  if (USE_MOCK) {
    mockAuth.logout();
    return;
  }
  await fetchJson<void>("/api/auth/logout", {
    ...withCredentials,
    method: "POST",
  });
}

/** 새로고침·재진입 시 세션 복원. 미로그인은 401 이므로 null 로 바꿔 돌려준다 */
export async function getMe(): Promise<Session | null> {
  if (USE_MOCK) return mockAuth.me();
  try {
    return await fetchJson<Session>("/api/auth/me", withCredentials);
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return null;
    throw e;
  }
}

export async function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<void> {
  if (USE_MOCK) {
    if (!mockAuth.changePassword(currentPassword, newPassword)) {
      throw new ApiError(400, {
        error: { code: "VALIDATION_FAILED", message: "현재 비밀번호가 올바르지 않습니다." },
      });
    }
    return;
  }
  await fetchJson<void>("/api/auth/password", {
    ...withCredentials,
    method: "POST",
    body: JSON.stringify({ currentPassword, newPassword }),
  });
}

/* ------------------------------------------------------------------ */
/* 조직 관리 — 관리자 전용 (TTJ069)                                     */
/* 화면에서 숨기는 것과 별개로 서버가 403 으로 거부한다                  */
/* ------------------------------------------------------------------ */

export async function getMembers(): Promise<MembersResponse> {
  if (USE_MOCK) return { members: mockAuth.members() };
  return fetchJson<MembersResponse>("/api/org/members", withCredentials);
}

export async function createMember(
  req: CreateMemberRequest,
): Promise<CreateMemberResponse> {
  if (USE_MOCK) {
    const result = mockAuth.createMember(req);
    if (result === "duplicate") {
      throw new ApiError(400, {
        error: {
          code: "VALIDATION_FAILED",
          message: "이미 사용 중인 아이디입니다.",
          field: "loginId",
        },
      });
    }
    return result;
  }
  return fetchJson<CreateMemberResponse>("/api/org/members", {
    ...withCredentials,
    method: "POST",
    body: JSON.stringify(req),
  });
}

export async function updateMember(
  id: string,
  patch: Partial<Pick<Member, "role" | "status">>,
): Promise<void> {
  if (USE_MOCK) {
    mockAuth.updateMember(id, patch);
    return;
  }
  await fetchJson<void>(`/api/org/members/${id}`, {
    ...withCredentials,
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export async function resetMemberPassword(
  id: string,
): Promise<ResetPasswordResponse> {
  if (USE_MOCK) return { temporaryPassword: mockAuth.resetPassword(id) };
  return fetchJson<ResetPasswordResponse>(
    `/api/org/members/${id}/reset-password`,
    { ...withCredentials, method: "POST" },
  );
}
