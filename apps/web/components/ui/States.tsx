import type { ReactNode } from "react";
import { ArrowClockwiseIcon, TrayIcon } from "@phosphor-icons/react/dist/ssr";
import { Button } from "./Button";

/**
 * 상태 4종 (screen-design.md 2장) — 데이터 영역마다 로딩/빈값/에러/정상 전부 필요.
 * 여기 없는 걸 화면에서 즉석으로 만들지 말 것.
 */

/** 로딩 = 스켈레톤. 스피너 아님 */
export function Skeleton({ className = "" }: { className?: string }) {
  return (
    <div
      aria-hidden
      className={`animate-pulse rounded-md bg-unverified-bg ${className}`}
    />
  );
}

/** 3초 초과 시 "관광데이터 조회 중" 문구 추가 (TTJ066) */
export function LoadingRegion({
  children,
  slow,
  label = "불러오는 중",
}: {
  children: ReactNode;
  slow?: boolean;
  label?: string;
}) {
  return (
    <div role="status" aria-live="polite" aria-label={label}>
      {children}
      {slow && (
        <p className="mt-2 text-xs text-fg-subtle">관광데이터 조회 중…</p>
      )}
    </div>
  );
}

/** 빈값 — 빈 배열은 에러가 아니다 */
export function EmptyState({
  title,
  hint,
  action,
}: {
  title: string;
  hint?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-line-strong bg-surface px-4 py-8 text-center">
      <TrayIcon size={24} className="text-fg-subtle" aria-hidden />
      <p className="text-sm font-medium text-fg">{title}</p>
      {hint && <p className="text-xs text-fg-muted">{hint}</p>}
      {action}
    </div>
  );
}

/** 에러 — 문구 + 재시도. 문구는 fetchJson 의 API_ERROR_MESSAGE 에서 온다 */
export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-lg border border-line bg-danger-bg px-4 py-4"
    >
      <p className="text-sm text-fg">{message}</p>
      {onRetry && (
        <Button size="sm" onClick={onRetry}>
          <ArrowClockwiseIcon size={16} aria-hidden />
          다시 시도
        </Button>
      )}
    </div>
  );
}
