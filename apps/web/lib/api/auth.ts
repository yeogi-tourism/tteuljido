import { ApiError, fetchJson } from "../fetchJson";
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
 * **여기에는 mock 분기가 없다.** 다른 도메인(trends·proposals 등)은 백엔드가
 * 없는 동안 `USE_MOCK` 으로 가짜 데이터를 쓰지만, 인증만은 예외다 —
 * 브라우저에서 비밀번호를 비교하는 코드는 인증이 아니라 인증처럼 보이는 화면일 뿐이고,
 * 그 구분이 흐려지면 "로그인 되니까 됐다"고 넘어가게 된다.
 * 이 파일이 동작하려면 `docker compose up` 으로 API 가 떠 있어야 한다.
 *
 * 세션은 서버가 발급한 HttpOnly 쿠키로 다닌다. 토큰을 본문으로 받아 저장하지 않으므로
 * 모든 호출에 `credentials: "include"` 가 필요하다 — 이게 빠지면 브라우저가
 * 쿠키를 실어 보내지 않아 전부 401 이 된다.
 */
const withCredentials: RequestInit = { credentials: "include" };

export async function login(req: LoginRequest): Promise<Session> {
  return fetchJson<Session>("/api/auth/login", {
    ...withCredentials,
    method: "POST",
    body: JSON.stringify(req),
  });
}

export async function logout(): Promise<void> {
  await fetchJson<void>("/api/auth/logout", {
    ...withCredentials,
    method: "POST",
  });
}

/** 새로고침·재진입 시 세션 복원. 미로그인(401)은 예외가 아니라 null 이다 */
export async function getMe(): Promise<Session | null> {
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
  await fetchJson<void>("/api/auth/password", {
    ...withCredentials,
    method: "POST",
    body: JSON.stringify({ currentPassword, newPassword }),
  });
}

/* ------------------------------------------------------------------ */
/* 조직 관리 — 관리자 전용 (TTJ069)                                     */
/* 화면에서 메뉴를 숨기는 것과 별개로 서버가 403 으로 거부한다           */
/* ------------------------------------------------------------------ */

export async function getMembers(): Promise<MembersResponse> {
  return fetchJson<MembersResponse>("/api/org/members", withCredentials);
}

export async function createMember(
  req: CreateMemberRequest,
): Promise<CreateMemberResponse> {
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
  await fetchJson<void>(`/api/org/members/${id}`, {
    ...withCredentials,
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export async function resetMemberPassword(
  id: string,
): Promise<ResetPasswordResponse> {
  return fetchJson<ResetPasswordResponse>(
    `/api/org/members/${id}/reset-password`,
    { ...withCredentials, method: "POST" },
  );
}
