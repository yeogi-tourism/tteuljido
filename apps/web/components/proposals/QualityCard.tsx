"use client";

import { useCallback } from "react";
import { getProposalQuality } from "@/lib/api/observability";
import { useAsync } from "@/lib/useAsync";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";

export function QualityCard({ proposalId }: { proposalId: string }) {
  const load = useCallback(() => getProposalQuality(proposalId), [proposalId]);
  const query = useAsync(load);
  if (query.status === "loading")
    return (
      <LoadingRegion slow={query.slow} label="기획 품질 확인 중">
        <Skeleton className="h-24 w-full" />
      </LoadingRegion>
    );
  if (query.status === "error")
    return <ErrorState message={query.error} onRetry={query.retry} />;
  const q = query.data;
  const metrics = [
    ["장소 존재", q.placeExistenceRate],
    ["출처 연결", q.sourceAttributionRate],
    ["필수 항목", q.requiredFieldRate],
    ["일정 충돌 없음", 1 - q.scheduleConflictRate],
  ] as const;
  return (
    <section
      className="rounded-xl border border-line bg-surface p-4"
      aria-labelledby="quality-title"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="quality-title" className="text-sm font-bold text-fg">
            기획 품질 점검
          </h2>
          <p className="mt-0.5 text-xs text-fg-subtle">
            현재 저장된 코스를 공식 근거 기준으로 평가했습니다.
          </p>
        </div>
        <span
          className={`rounded-full px-2.5 py-1 text-xs font-semibold ${q.evidenceClass === "sufficient" ? "bg-success-bg text-success" : "bg-warning-bg text-warning-text"}`}
        >
          {q.evidenceClass === "sufficient"
            ? "근거 충분"
            : q.evidenceClass === "partial"
              ? "근거 일부"
              : "근거 없음"}
        </span>
      </div>
      <dl className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        {metrics.map(([label, value]) => (
          <div key={label}>
            <dt className="text-xs text-fg-subtle" title={label === "일정 충돌 없음" ? "날짜·시간대·장소 중복이 없을수록 높아집니다." : undefined}>{label}</dt>
            <dd className="mt-1 text-lg font-bold tabular-nums text-fg">
              {Math.round(value * 100)}%
            </dd>
          </div>
        ))}
      </dl>
      {q.unsupportedCoreStatements.length > 0 && (
        <p className="mt-3 rounded-md bg-warning-bg px-3 py-2 text-xs text-warning-text">
          근거 확인 필요: {q.unsupportedCoreStatements.join(" · ")}
        </p>
      )}
    </section>
  );
}
