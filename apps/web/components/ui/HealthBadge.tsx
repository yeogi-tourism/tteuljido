"use client";

import { getHealth, HEALTH_LABEL } from "@/lib/api/health";
import { useAsync } from "@/lib/useAsync";

const TONE = {
  ok: "bg-success",
  degraded: "bg-warning",
  down: "bg-danger",
} as const;

/** 헤더의 공공API 연결 상태. 점 색만으로 구분하지 않도록 문구를 함께 쓴다 */
export function HealthBadge() {
  const { status, data } = useAsync(() => getHealth());

  if (status !== "ready") return null;

  return (
    <span
      className="hidden items-center gap-1.5 text-xs text-fg-muted md:inline-flex"
      role="status"
    >
      <span
        className={`size-2 rounded-full ${TONE[data.state]}`}
        aria-hidden
      />
      {HEALTH_LABEL[data.state]}
    </span>
  );
}
