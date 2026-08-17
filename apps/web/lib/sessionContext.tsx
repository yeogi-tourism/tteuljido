"use client";

import { useCallback, useSyncExternalStore } from "react";
import * as authApi from "@/lib/api/auth";
import { docPresetOf, signatureOf } from "@/types/auth";
import type { DocPreset, LoginRequest, Session } from "@/types/auth";

/**
 * 로그인 세션 (TTJ068).
 *
 * **세션의 주인은 서버다.** 여기서 하는 일은 `GET /api/auth/me` 로 받은 것을
 * 화면에 나눠주는 것뿐이다. 토큰·비밀번호를 브라우저에 저장하지 않는다 —
 * 인증 수단은 스크립트가 읽을 수 없는 HttpOnly 쿠키다 (functional-spec.md F-A2).
 *
 * 이전 구현은 localStorage 에 소속·이름을 담아 두는 온보딩 폼이었다. 자유 입력이라
 * 담당자를 특정할 수 없어 TTJ003·TTJ049 가 동작하지 않았고, 한 기관에 사람이 여럿인
 * 구조도 담지 못했다. 폐기 배경은 `docs/requirements.md` 5장.
 *
 * Provider 를 두지 않고 `useSyncExternalStore` 를 쓰는 이유는 그대로다 —
 * 세션은 React 밖(서버)에 있는 상태이고, 이러면 effect 안에서 동기 setState 를
 * 할 일이 없어 React 19 린트에 걸리지 않는다. 덤으로 탭 간 동기화가 공짜다.
 */

interface Snapshot {
  session: Session | null;
  /** 서버에 물어보기 전에는 false. 이 값이 false 인 동안 게이트가 동작하면 안 된다 */
  ready: boolean;
}

/** 서버 렌더와 클라이언트 첫 렌더가 같아야 hydration 이 어긋나지 않는다 */
const INITIAL: Snapshot = { session: null, ready: false };

let snapshot: Snapshot = INITIAL;
let loaded = false;
const listeners = new Set<() => void>();

function emit() {
  listeners.forEach((l) => l());
}

function set(session: Session | null) {
  snapshot = { session, ready: true };
  emit();
}

/** 세션 조회는 앱 수명 동안 한 번. 이후 갱신은 signIn/signOut/refresh 로만 */
function load() {
  if (loaded) return;
  loaded = true;
  authApi
    .getMe()
    .then(set)
    .catch(() => set(null)); // 서버가 죽어도 화면은 로그인으로 떨어뜨린다
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  load();

  // 한 탭에서 로그아웃하면 다른 탭도 따라 나가야 한다.
  // mock 이 localStorage 를 쓰는 동안에만 의미가 있고, 서버 세션이 되면
  // 다른 탭은 다음 API 호출에서 401 을 받아 자연히 정리된다.
  const onStorage = (e: StorageEvent) => {
    if (e.key !== "tj:mock-auth" && e.key !== null) return;
    loaded = false;
    load();
  };
  window.addEventListener("storage", onStorage);

  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

const getSnapshot = () => snapshot;
const getServerSnapshot = () => INITIAL;

export function useSession() {
  const { session, ready } = useSyncExternalStore(
    subscribe,
    getSnapshot,
    getServerSnapshot,
  );

  const signIn = useCallback(async (req: LoginRequest) => {
    const next = await authApi.login(req);
    set(next);
    return next;
  }, []);

  const signOut = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      // 서버 호출이 실패해도 화면에서는 내보낸다
      set(null);
    }
  }, []);

  /** 비밀번호 변경·권한 변경 뒤 서버 상태를 다시 읽는다 */
  const refresh = useCallback(async () => {
    const next = await authApi.getMe();
    set(next);
    return next;
  }, []);

  return {
    session,
    ready,
    user: session?.user ?? null,
    org: session?.org ?? null,
    /** 관리자만 조직 관리에 들어갈 수 있다. 단, 이건 화면 편의고 차단은 서버가 한다 */
    isAdmin: session?.user.role === "admin",
    /** 임시 비밀번호 상태 — 변경 전에는 다른 화면을 쓸 수 없다 (TTJ070) */
    mustChangePassword: session?.user.mustChangePassword ?? false,
    /** 소속 유형에 따른 산출물 기본 묶음 (requirements.md 4.2) */
    docPreset: session ? docPresetOf(session.org.orgType) : (null as DocPreset | null),
    /** 문서 발신 명의 — "곡성군청 관광진흥과 과장 김담당" */
    signature: session ? signatureOf(session) : null,
    signIn,
    signOut,
    refresh,
  };
}
