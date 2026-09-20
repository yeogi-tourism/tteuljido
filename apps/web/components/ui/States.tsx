import type { ReactNode } from "react";
import Link from "next/link";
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

/** 스크롤 위치와 관계없이 보이는 간결한 처리 상태 안내. */
export function ProcessingNotice({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="pointer-events-none fixed inset-0 z-50 flex items-center justify-center bg-black/15 p-6 backdrop-blur-[2px] print:hidden">
      <div role="status" aria-live="polite" aria-atomic="true" className="max-h-[calc(100dvh-3rem)] w-full max-w-md overflow-y-auto rounded-2xl border border-line bg-surface p-6 shadow-xl">
        <div className="flex items-center gap-3">
          <span aria-hidden className="h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-primary-subtle border-t-primary motion-reduce:animate-none" />
          <p className="text-sm font-semibold text-fg">{title}</p>
        </div>
        <div className="mt-1 pl-7 text-xs leading-relaxed text-fg-muted">{children}</div>
      </div>
    </div>
  );
}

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
        <div className="mt-3 rounded-lg border border-line bg-surface px-3 py-3 text-xs text-fg-muted">
          <p className="font-semibold text-fg">처리가 예상보다 오래 걸리고 있습니다</p>
          <ol className="mt-2 grid gap-1 sm:grid-cols-3" aria-label="처리 과정 안내">
            <li>1. 요청 확인</li>
            <li>2. 관광데이터·AI 처리</li>
            <li>3. 결과 정리</li>
          </ol>
          <p className="mt-2 text-fg-subtle">서버가 진행률을 보내지 않아 단계별 완료 여부는 표시하지 않습니다.</p>
        </div>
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

/**
 * 에러 — 문구 + 재시도. 문구는 fetchJson 의 API_ERROR_MESSAGE 에서 온다.
 * NOT_FOUND·FORBIDDEN 은 다시 시도해도 같은 결과라 홈으로 보낸다.
 */
export function ErrorState({
  message,
  code,
  onRetry,
}: {
  message: string;
  code?: string;
  onRetry?: () => void;
}) {
  const dead = code === "NOT_FOUND" || code === "FORBIDDEN";
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-lg border border-line bg-danger-bg px-4 py-4"
    >
      <p className="text-sm text-fg">{message}</p>
      {dead ? (
        <Link
          href="/home"
          className="inline-flex h-9 items-center rounded-md bg-primary px-3 text-[13px] font-medium text-on-primary transition-colors duration-200 ease-out hover:bg-primary-hover"
        >
          홈으로
        </Link>
      ) : (
        onRetry && (
          <Button size="sm" onClick={onRetry}>
            <ArrowClockwiseIcon size={16} aria-hidden />
            다시 시도
          </Button>
        )
      )}
    </div>
  );
}
