"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { CheckCircleIcon } from "@phosphor-icons/react/dist/ssr";

const TOAST_MS = 4000;

interface ToastItem {
  id: number;
  message: string;
}

const ToastContext = createContext<{ show: (message: string) => void } | null>(
  null,
);

/**
 * 토스트 1개 — 저장·복사·읽음·확정 같은 "됐다"는 신호 (MASTER 8장).
 * aria-live="polite" 로 읽히고 포커스는 옮기지 않는다. 4초 뒤 사라진다.
 */
export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const nextId = useRef(0);
  const timers = useRef<Set<ReturnType<typeof setTimeout>>>(new Set());

  const show = useCallback((message: string) => {
    const id = nextId.current++;
    setItems((prev) => [...prev, { id, message }]);
    const timer = setTimeout(() => {
      timers.current.delete(timer);
      setItems((prev) => prev.filter((item) => item.id !== id));
    }, TOAST_MS);
    timers.current.add(timer);
  }, []);

  const value = useMemo(() => ({ show }), [show]);

  useEffect(() => {
    const active = timers.current;
    return () => active.forEach(clearTimeout);
  }, []);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed bottom-20 right-4 z-[1000] flex flex-col items-end gap-2 lg:bottom-4 print:hidden"
      >
        {items.map((item) => (
          <div
            key={item.id}
            role="status"
            className="pointer-events-auto flex max-w-sm items-center gap-2 rounded-lg border border-line bg-surface px-4 py-3 text-sm font-medium text-fg shadow-lg"
          >
            <CheckCircleIcon size={18} weight="fill" className="shrink-0 text-success" aria-hidden />
            {item.message}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast 는 ToastProvider 안에서만 쓸 수 있다");
  return ctx;
}
