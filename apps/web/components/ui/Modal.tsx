"use client";

import { useEffect, useRef } from "react";
import { XIcon } from "@phosphor-icons/react/dist/ssr";

const FOCUSABLE =
  'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),summary,[tabindex]:not([tabindex="-1"])';

/**
 * 공통 모달 — 취소/닫기 경로 필수, ESC 로 닫힘, 스크림으로 배경 격리 (HIG).
 * M1 근거 상세 모달이 이걸 쓴다.
 */
export function Modal({
  open,
  title,
  onClose,
  headerClassName = "",
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  /** 제목 줄에 덧붙이는 클래스 (예: 근거 모달의 evidence 밑줄) */
  headerClassName?: string;
  children: React.ReactNode;
}) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  // onClose 가 매 렌더 새 함수여도 열린 동안 포커스를 다시 뺏지 않도록 ref 로 들고 있다
  const onCloseRef = useRef(onClose);
  useEffect(() => {
    onCloseRef.current = onClose;
  });

  // 열릴 때 포커스를 안으로 옮기고, Tab 을 모달 안에 가두고, 닫히면 열기 전 요소로 돌려준다
  useEffect(() => {
    if (!open) return;
    const opener = document.activeElement as HTMLElement | null;
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        onCloseRef.current();
        return;
      }
      if (e.key !== "Tab") return;
      const nodes = dialogRef.current?.querySelectorAll<HTMLElement>(FOCUSABLE);
      if (!nodes || nodes.length === 0) return;
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      const active = document.activeElement;
      if (e.shiftKey && (active === first || !dialogRef.current?.contains(active))) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && (active === last || !dialogRef.current?.contains(active))) {
        e.preventDefault();
        first.focus();
      }
    }
    document.addEventListener("keydown", onKey);
    closeRef.current?.focus();
    return () => {
      document.removeEventListener("keydown", onKey);
      opener?.focus?.();
    };
  }, [open]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[100] flex items-end justify-center p-4 sm:items-center"
      style={{ background: "var(--tj-scrim)" }}
      onClick={onClose}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-lg rounded-xl border border-line bg-surface p-5 shadow-lg"
      >
        <div className={`mb-3 flex items-start justify-between gap-3 ${headerClassName}`}>
          <h2 className="text-base font-semibold text-fg">{title}</h2>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            aria-label="닫기"
            className="inline-flex size-11 cursor-pointer items-center justify-center rounded-md text-fg-muted hover:bg-unverified-bg hover:text-fg"
          >
            <XIcon size={18} aria-hidden />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
