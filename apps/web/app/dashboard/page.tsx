"use client";

import { useState } from "react";
import { getTrends } from "@/lib/api/trends";
import { useRegion } from "@/lib/regionContext";
import { useAsync } from "@/lib/useAsync";
import { AsOf } from "@/components/ui/EvidenceBadge";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import { ConcentrationChart } from "@/components/dashboard/ConcentrationChart";
import { EvidenceModal } from "@/components/dashboard/EvidenceModal";
import { OpportunityList } from "@/components/dashboard/OpportunityList";
import { RegionCompare } from "@/components/dashboard/RegionCompare";
import { TrendCard } from "@/components/dashboard/TrendCard";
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
      <OpportunityList onOpenEvidence={openEvidence} />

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
  const { areaCode, sigunguCode } = useRegion();
  // 지역이 바뀌면 useAsync 를 새 인스턴스로 갈아끼워 전 지표를 함께 갱신한다 (TTJ017)
  return (
    <TrendCards
      key={`${areaCode}/${sigunguCode}`}
      areaCode={areaCode}
      sigunguCode={sigunguCode}
      onOpenEvidence={onOpenEvidence}
    />
  );
}

function TrendCards({
  areaCode,
  sigunguCode,
  onOpenEvidence,
}: {
  areaCode: string;
  sigunguCode: string;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getTrends(areaCode, sigunguCode),
  );

  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline gap-2">
        <h1 className="text-lg font-bold tracking-tight text-fg">
          {status === "ready" ? data.region.name : "지역"} 현황
        </h1>
        {status === "ready" && (
          <span className="ml-auto">
            <AsOf date={data.asOf} />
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
          <div className="flex flex-col gap-3">
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              <TrendCard
                label="방문자 변화"
                value={`${data.visitorTrend.changeRate > 0 ? "+" : ""}${data.visitorTrend.changeRate}`}
                suffix={data.visitorTrend.unit}
                delta={data.visitorTrend.changeRate}
                judgement={judgeChange(data.visitorTrend.changeRate)}
                evidence={data.visitorTrend.evidence}
                onOpenEvidence={onOpenEvidence}
              />
              <TrendCard
                label="수요강도"
                value={String(data.demandScore.value)}
                suffix="/100"
                judgement={judgeScore(data.demandScore.value)}
                evidence={data.demandScore.evidence}
                onOpenEvidence={onOpenEvidence}
              />
              <TrendCard
                label="다양성"
                value={String(data.diversityScore.value)}
                suffix="/100"
                judgement={judgeScore(data.diversityScore.value)}
                evidence={data.diversityScore.evidence}
                onOpenEvidence={onOpenEvidence}
              />
            </div>

            <TrendCard
              label="30일 집중률"
              evidence={data.demandScore.evidence}
              onOpenEvidence={onOpenEvidence}
            >
              <ConcentrationChart points={data.concentration30d} />
            </TrendCard>
          </div>

          <RegionCompare />
        </div>
      )}
    </section>
  );
}

/** 점수 해석 — 임계값은 백엔드 산출 기준이 확정되면 그쪽으로 옮긴다 */
function judgeScore(v: number) {
  if (v >= 80) return { label: "상위 구간", tone: "good" as const };
  if (v >= 60) return { label: "보통", tone: "neutral" as const };
  return { label: "보완 필요", tone: "warn" as const };
}

function judgeChange(v: number) {
  if (v >= 5) return { label: "증가세", tone: "good" as const };
  if (v <= -5) return { label: "감소세", tone: "bad" as const };
  return { label: "보합", tone: "neutral" as const };
}
