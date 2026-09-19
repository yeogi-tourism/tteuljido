"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, API_ERROR_MESSAGE } from "./fetchJson";

type State<T> =
  | { status: "loading"; data: null; error: null; code: null }
  | { status: "ready"; data: T; error: null; code: null }
  | { status: "error"; data: null; error: string; code: string };

const LOADING = { status: "loading", data: null, error: null, code: null } as const;

/**
 * 상태 4종을 한 곳에서 만든다 (screen-design.md 2장).
 * slow = 3초 초과 → "관광데이터 조회 중" 문구 (TTJ066).
 *
 * fn 은 마운트 시점에 한 번 캡처한다. 재실행은 retry() 로만 한다.
 * (effect 본문에서 동기 setState 를 하면 React 19 린트가 막는다 — 상태 변경은
 *  전부 async 콜백이나 이벤트 핸들러 안에서 일어나야 한다.)
 */
export function useAsync<T>(fn: () => Promise<T>) {
  const [state, setState] = useState<State<T>>(LOADING);
  const [slow, setSlow] = useState(false);
  const [nonce, setNonce] = useState(0);
  const fnRef = useRef(fn);

  useEffect(() => {
    let alive = true;
    const timer = setTimeout(() => {
      if (alive) setSlow(true);
    }, 3000);

    fnRef
      .current()
      .then((data) => {
        if (alive) setState({ status: "ready", data, error: null, code: null });
      })
      .catch((e: unknown) => {
        if (!alive) return;
        const message =
          e instanceof ApiError
            ? e.message
            : API_ERROR_MESSAGE.UPSTREAM_API_ERROR;
        const code = e instanceof ApiError ? e.code : "UPSTREAM_API_ERROR";
        setState({ status: "error", data: null, error: message, code });
      })
      .finally(() => clearTimeout(timer));

    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [nonce]);

  const retry = useCallback(() => {
    setState(LOADING);
    setSlow(false);
    setNonce((n) => n + 1);
  }, []);

  return { ...state, slow, retry };
}
