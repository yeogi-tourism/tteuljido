"use client";

import { useState } from "react";
import { getTrends } from "@/lib/api/trends";
import { useRegion } from "@/lib/regionContext";
import { useAsync } from "@/lib/useAsync";
import { AsOf } from "@/components/ui/EvidenceBadge";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import { EvidenceModal } from "@/components/dashboard/EvidenceModal";
import { OpportunityList } from "@/components/dashboard/OpportunityList";
import { RegionCompare } from "@/components/dashboard/RegionCompare";
import { TrendCard } from "@/components/dashboard/TrendCard";
import { latestAsOf, TREND_METRIC_KEYS } from "@/lib/trendMetrics";
import type { Evidence } from "@/types/evidence";

/**
 * S2. 트렌드 레이더 — 지역 관광 흐름 파악 → 기회 카드에서 상품 생성으로 연결.
 * 완료 조건: 지역 변경 시 모든 지표가 동일 지역으로 갱신 (TTJ017).
 * 지역은 헤더 셀렉터와 RegionProvider 로 공유한다.
 */
export default function DashboardPage() {
  const [evidence, setEvidence] = useState<{
    evidence: Evidence;
    subject: string;
  } | null>(null);

  const openEvidence = (e: Evidence, subject: string) =>
    setEvidence({ evidence: e, subject });

  return (
    <div className="mx-auto flex max-w-[1440px] flex-col gap-8 px-4 py-6 md:px-6">
      <TrendSection onOpenEvidence={openEvidence} />
      <OpportunitySection onOpenEvidence={openEvidence} />

      <EvidenceModal
        evidence={evidence?.evidence ?? null}
        subject={evidence?.subject}
        onClose={() => setEvidence(null)}
      />
    </div>
  );
}

function TrendSection({
  onOpenEvidence,
}: {
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const { ldongCode } = useRegion();
  // 지역이 바뀌면 useAsync 를 새 인스턴스로 갈아끼워 전 지표를 함께 갱신한다 (TTJ017)
  return (
    <TrendCards
      key={ldongCode}
      ldongCode={ldongCode}
      onOpenEvidence={onOpenEvidence}
    />
  );
}

/** 기회 카드도 헤더 지역 셀렉터를 따라간다 — 서버가 regionCode 필터를 지원한다 */
function OpportunitySection({
  onOpenEvidence,
}: {
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const { ldongCode } = useRegion();
  return (
    <OpportunityList
      key={ldongCode}
      ldongCode={ldongCode}
      onOpenEvidence={onOpenEvidence}
    />
  );
}

function TrendCards({
  ldongCode,
  onOpenEvidence,
}: {
  ldongCode: string;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getTrends(ldongCode),
  );

  const asOf =
    status === "ready"
      ? latestAsOf(TREND_METRIC_KEYS.map((k) => data[k]))
      : null;

  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline gap-2">
        <h1 className="text-lg font-bold tracking-tight text-fg">
          {status === "ready" ? data.region.name : "지역"} 현황
        </h1>
        {asOf && (
          <span className="ml-auto">
            <AsOf date={asOf} />
          </span>
        )}
      </div>

      {status === "loading" && (
        <LoadingRegion slow={slow} label="지역 현황 불러오는 중">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-28 w-full" />
            ))}
          </div>
        </LoadingRegion>
      )}

      {status === "error" && <ErrorState message={error} onRetry={retry} />}

      {status === "ready" && (
        <div className="grid gap-4 xl:grid-cols-[2fr_1fr]">
          <div className="grid h-fit gap-3 sm:grid-cols-2">
            {TREND_METRIC_KEYS.map((key) => (
              <TrendCard
                key={key}
                metricKey={key}
                metric={data[key]}
                regionCode={data.region.ldongCode}
                onOpenEvidence={onOpenEvidence}
              />
            ))}
          </div>

          <RegionCompare />
        </div>
      )}
    </section>
  );
}
