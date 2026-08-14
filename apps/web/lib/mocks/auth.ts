"use client";

import type {
  CreateMemberRequest,
  CreateMemberResponse,
  LoginRequest,
  Member,
  Org,
  Session,
} from "@/types/auth";

/**
 * 계정 mock — 백엔드가 붙으면 이 파일은 통째로 사라진다.
 *
 * 중요한 전제: **이건 인증이 아니다.** 비밀번호 비교가 브라우저에서 일어나고
 * 계정 목록이 번들에 들어 있다. 진짜 방어는 서버에만 있을 수 있다
 * (functional-spec.md F-A1~A4). 여기서 하는 일은 화면 흐름을 완성해 두는 것뿐이다.
 *
 * 그래서 API 경계(`lib/api/auth.ts`)만 실제 계약과 똑같이 맞춰 둔다.
 * 서버가 오면 mock 분기만 빠지고 화면 코드는 그대로 남는다.
 */

const KEY = "tj:mock-auth";

/** 심사 시연용 회사 2곳 — team-conventions.md 4장 데모 고정 데이터 */
const ORGS: Org[] = [
  {
    code: "GOKSEONG",
    name: "곡성군청",
    orgType: "gov",
    areaCode: "38",
    sigunguCode: "7",
  },
  {
    code: "CHUNCHEON",
    name: "춘천투어",
    orgType: "agency",
    areaCode: "32",
    sigunguCode: "1",
  },
];

interface MockAccount extends Member {
  orgCode: string;
  password: string;
}

const SEED: MockAccount[] = [
  {
    id: "usr-001",
    orgCode: "GOKSEONG",
    loginId: "kim",
    password: "tteuljido1",
    name: "김담당",
    department: "관광진흥과",
    title: "과장",
    role: "admin",
    status: "active",
    mustChangePassword: false,
    lastLoginAt: null,
  },
  {
    id: "usr-002",
    orgCode: "GOKSEONG",
    loginId: "lee",
    password: "tteuljido1",
    name: "이주임",
    department: "관광진흥과",
    title: "주임",
    role: "member",
    status: "active",
    mustChangePassword: false,
    lastLoginAt: null,
  },
  {
    id: "usr-003",
    orgCode: "CHUNCHEON",
    loginId: "choi",
    password: "tteuljido1",
    name: "최기획",
    department: "상품기획팀",
    title: "대리",
    role: "admin",
    status: "active",
    mustChangePassword: false,
    lastLoginAt: null,
  },
];

interface MockState {
  accounts: MockAccount[];
  /** 로그인한 사용자 id. 서버 세션 쿠키 자리 */
  currentUserId: string | null;
}

function read(): MockState {
  if (typeof window === "undefined") return { accounts: SEED, currentUserId: null };
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return { accounts: SEED, currentUserId: null };
    const parsed = JSON.parse(raw) as MockState;
    // 시드 계정이 추가된 경우를 흡수 — 없는 것만 채운다
    const ids = new Set(parsed.accounts.map((a) => a.id));
    return {
      ...parsed,
      accounts: [...parsed.accounts, ...SEED.filter((s) => !ids.has(s.id))],
    };
  } catch {
    localStorage.removeItem(KEY);
    return { accounts: SEED, currentUserId: null };
  }
}

function write(state: MockState) {
  if (typeof window === "undefined") return;
  localStorage.setItem(KEY, JSON.stringify(state));
}

/**
 * 밖으로 내보낼 필드를 **명시적으로 고른다.**
 * 구조분해로 몇 개만 빼는 방식은, 나중에 계정에 필드가 하나 늘면 그게 조용히
 * 응답에 실려 나간다. 비밀번호가 있는 객체에서는 그 실수가 치명적이다.
 */
function toUser(account: MockAccount) {
  return {
    id: account.id,
    loginId: account.loginId,
    name: account.name,
    department: account.department,
    title: account.title,
    role: account.role,
    mustChangePassword: account.mustChangePassword,
  };
}

function toSession(account: MockAccount): Session {
  const org = ORGS.find((o) => o.code === account.orgCode);
  if (!org) throw new Error(`unknown org: ${account.orgCode}`);
  return { user: toUser(account), org };
}

function toMember(account: MockAccount): Member {
  return {
    ...toUser(account),
    status: account.status,
    lastLoginAt: account.lastLoginAt,
  };
}

/** 사람이 읽고 옮겨 적을 수 있는 문자만 — 0/O, 1/l/I 제외 (F-A3) */
function makeTempPassword(): string {
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789";
  let out = "";
  for (let i = 0; i < 8; i += 1) {
    out += chars[Math.floor(Math.random() * chars.length)];
  }
  return `${out.slice(0, 4)}-${out.slice(4)}`;
}

export const mockAuth = {
  login({ orgCode, loginId, password }: LoginRequest): Session | null {
    const state = read();
    const code = orgCode.trim().toUpperCase();
    const found = state.accounts.find(
      (a) =>
        a.orgCode === code &&
        a.loginId === loginId.trim() &&
        a.password === password &&
        a.status === "active",
    );
    // 실패 사유를 구분해 돌려주지 않는다 — 계정 존재 여부를 흘리지 않기 위해 (F-A1)
    if (!found) return null;

    write({
      ...state,
      currentUserId: found.id,
      accounts: state.accounts.map((a) =>
        a.id === found.id ? { ...a, lastLoginAt: new Date().toISOString() } : a,
      ),
    });
    return toSession(found);
  },

  logout() {
    write({ ...read(), currentUserId: null });
  },

  me(): Session | null {
    const state = read();
    const found = state.accounts.find((a) => a.id === state.currentUserId);
    return found && found.status === "active" ? toSession(found) : null;
  },

  changePassword(currentPassword: string, newPassword: string): boolean {
    const state = read();
    const me = state.accounts.find((a) => a.id === state.currentUserId);
    if (!me || me.password !== currentPassword) return false;
    write({
      ...state,
      accounts: state.accounts.map((a) =>
        a.id === me.id
          ? { ...a, password: newPassword, mustChangePassword: false }
          : a,
      ),
    });
    return true;
  },

  members(): Member[] {
    const state = read();
    const me = state.accounts.find((a) => a.id === state.currentUserId);
    if (!me) return [];
    // 회사 격리 — 자기 회사만 (TTJ071)
    return state.accounts
      .filter((a) => a.orgCode === me.orgCode)
      .map(toMember);
  },

  createMember(req: CreateMemberRequest): CreateMemberResponse | "duplicate" {
    const state = read();
    const me = state.accounts.find((a) => a.id === state.currentUserId);
    if (!me) throw new Error("not authenticated");

    const loginId = req.loginId.trim();
    // 아이디는 회사 안에서만 유일하면 된다 (data-model.md 1-A)
    if (state.accounts.some((a) => a.orgCode === me.orgCode && a.loginId === loginId)) {
      return "duplicate";
    }

    const temporaryPassword = makeTempPassword();
    const account: MockAccount = {
      id: `usr-${Date.now()}`,
      orgCode: me.orgCode,
      loginId,
      password: temporaryPassword,
      name: req.name.trim(),
      department: req.department.trim(),
      title: req.title.trim(),
      role: req.role,
      status: "active",
      mustChangePassword: true,
      lastLoginAt: null,
    };
    write({ ...state, accounts: [...state.accounts, account] });
    return { member: toMember(account), temporaryPassword };
  },

  updateMember(id: string, patch: Partial<Pick<Member, "role" | "status">>) {
    const state = read();
    write({
      ...state,
      accounts: state.accounts.map((a) => (a.id === id ? { ...a, ...patch } : a)),
    });
  },

  resetPassword(id: string): string {
    const state = read();
    const temporaryPassword = makeTempPassword();
    write({
      ...state,
      accounts: state.accounts.map((a) =>
        a.id === id
          ? { ...a, password: temporaryPassword, mustChangePassword: true }
          : a,
      ),
    });
    return temporaryPassword;
  },
};

/** 로그인 화면 [체험 계정] 버튼 — 진짜 계정으로 실제 로그인한다 (값 통과 아님) */
export const DEMO_LOGINS: { key: string; label: string; credentials: LoginRequest }[] = [
  {
    key: "gokseong",
    label: "곡성군청 · 지자체",
    credentials: { orgCode: "GOKSEONG", loginId: "kim", password: "tteuljido1" },
  },
  {
    key: "chuncheon",
    label: "춘천투어 · 여행사",
    credentials: { orgCode: "CHUNCHEON", loginId: "choi", password: "tteuljido1" },
  },
];
