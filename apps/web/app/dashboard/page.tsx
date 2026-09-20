"use client";

import { useState } from "react";
import { getTrends, getTrendsCompare } from "@/lib/api/trends";
import { getRegions } from "@/lib/api/regions";
import { useRegion } from "@/lib/regionContext";
import { useAsync } from "@/lib/useAsync";
import { AsOf } from "@/components/ui/EvidenceBadge";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import { EvidenceModal } from "@/components/dashboard/EvidenceModal";
import { OpportunityList } from "@/components/dashboard/OpportunityList";
import { RegionCompare } from "@/components/dashboard/RegionCompare";
import { TrendCard } from "@/components/dashboard/TrendCard";
import { latestAsOf, TREND_METRIC_KEYS } from "@/lib/trendMetrics";
import type { Evidence } from "@/types/evidence";
import { areaCodeOf, DEFAULT_SIGUNGU_BY_AREA } from "@/types/regions";

/**
 * S2. 트렌드 레이더 — 지역 관광 흐름 파악 → 기회 카드에서 상품 생성으로 연결.
 * 완료 조건: 지역 변경 시 모든 지표가 동일 지역으로 갱신 (TTJ017).
 * 지역은 이 페이지의 DashboardRegionPicker가 RegionProvider로 공유한다.
 */
export default function DashboardPage() {
  const { ldongCode } = useRegion();
  return (
    <div className="mx-auto flex max-w-[1440px] flex-col gap-8 px-4 py-6 md:px-6">
      <DashboardRegionPicker />
      <DashboardResults key={ldongCode} />
    </div>
  );
}

function DashboardResults() {
  const [evidence, setEvidence] = useState<{
    evidence: Evidence;
    subject: string;
  } | null>(null);

  const openEvidence = (e: Evidence, subject: string) =>
    setEvidence({ evidence: e, subject });

  return (
    <>
      <TrendSection onOpenEvidence={openEvidence} />
      <OpportunitySection onOpenEvidence={openEvidence} />

      <EvidenceModal
        evidence={evidence?.evidence ?? null}
        subject={evidence?.subject}
        onClose={() => setEvidence(null)}
      />
    </>
  );
}

function DashboardRegionPicker() {
  const { regions, ldongCode, setRegion } = useRegion();
  const query = useAsync(getRegions);
  const options = query.status === "ready" ? query.data.regions : regions;
  const areaCodes = Array.from(
    new Set(options.map((r) => areaCodeOf(r.ldongCode))),
  );
  const currentArea = areaCodeOf(ldongCode);
  return (
    <section id="dashboard-region-picker" className="flex flex-col gap-2 rounded-xl border border-line bg-surface p-4" aria-label="트렌드 지역 선택">
      <p className="text-xs font-semibold text-fg-subtle">트렌드 조회 지역</p>
      <div className="flex flex-wrap items-center gap-2">
        <select
          aria-label="광역 지역 선택"
          value={currentArea}
          disabled={query.status === "loading"}
          onChange={(e) => {
            // 안내 항목을 고르면 "지역 미선택"으로 돌아간다
            if (!e.target.value) {
              setRegion("");
              return;
            }
            const areaRegions = options.filter((r) => areaCodeOf(r.ldongCode) === e.target.value);
            const preferredName = areaRegions[0]?.areaName
              ? DEFAULT_SIGUNGU_BY_AREA[areaRegions[0].areaName]
              : undefined;
            const first = areaRegions.find((r) => r.sigunguName === preferredName) ?? areaRegions[0];
            if (first) setRegion(first.ldongCode);
          }}
          className="h-11 min-w-36 rounded-md border border-line-strong bg-surface px-3 text-sm text-fg focus-visible:outline-ring disabled:opacity-50"
        >
          <option value="">
            {query.status === "loading" ? "불러오는 중…" : "광역 선택"}
          </option>
          {areaCodes.map((code) => {
            const r = options.find((item) => areaCodeOf(item.ldongCode) === code);
            return (
              <option key={code} value={code}>
                {r?.areaName}
              </option>
            );
          })}
        </select>
        <select
          id="dashboard-region"
          aria-label="기초 지역 선택"
          aria-describedby="dashboard-region-help"
          value={ldongCode}
          disabled={!currentArea || query.status !== "ready"}
          onChange={(e) => setRegion(e.target.value)}
          className="h-11 min-w-36 rounded-md border border-line-strong bg-surface px-3 text-sm text-fg focus-visible:outline-ring disabled:opacity-50"
        >
          <option value="">기초 지역 선택</option>
          {options
            .filter((r) => areaCodeOf(r.ldongCode) === currentArea)
            .map((r) => (
              <option key={r.ldongCode} value={r.ldongCode}>
                {r.sigunguName}
              </option>
            ))}
        </select>
        {query.status === "error" && <Button variant="ghost" size="sm" onClick={query.retry}>지역 목록 다시 불러오기</Button>}
      </div>
      <p id="dashboard-region-help" role="status" className="text-xs text-fg-subtle">
        {query.status === "error"
          ? options.length > 0 ? "지역 목록을 새로 불러오지 못했습니다. 기존 목록에서 선택할 수 있습니다." : "지역 목록을 불러오지 못했습니다. 다시 불러오기를 눌러 주세요."
          : query.status === "loading" ? "지역 목록을 불러오는 중입니다."
          : options.length === 0 ? "선택 가능한 지역이 없습니다."
          : "지역을 바꾸면 아래 현황·비교·기회 카드에 함께 반영됩니다. 지역 목록에 있어도 지표나 기회 카드가 없을 수 있습니다."}
      </p>
    </section>
  );
}

function TrendSection({
  onOpenEvidence,
}: {
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const { ldongCode } = useRegion();
  // 지역을 고르지 않았으면 지표를 조회하지 않는다 — 빈 코드로 부르면 "지역을 찾을 수 없습니다" 오류가 뜬다
  if (!ldongCode) {
    return (
      <section className="flex flex-col gap-2 rounded-xl border border-dashed border-line-strong bg-surface p-6">
        <h1 className="text-lg font-bold tracking-tight text-fg">지역을 선택해 주세요</h1>
        <p className="text-sm text-fg-muted">
          위에서 광역·기초 지역을 고르면 방문자 변화·수요강도·다양성·집중 위험도 지표가 표시됩니다.
          아래 기회 카드는 지역을 고르지 않으면 전국 카드가 모두 보입니다.
        </p>
      </section>
    );
  }
  // 지역이 바뀌면 useAsync 를 새 인스턴스로 갈아끼워 전 지표를 함께 갱신한다 (TTJ017)
  return (
    <TrendCards
      key={ldongCode}
      ldongCode={ldongCode}
      onOpenEvidence={onOpenEvidence}
    />
  );
}

/** 기회 카드도 같은 지역 선택을 따라간다 — 서버가 regionCode 필터를 지원한다 */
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
  const { label } = useRegion();
  const { status, data, error, slow, retry } = useAsync(() =>
    getTrends(ldongCode),
  );
  // 카드 안 백분위 막대용. 실패해도 카드는 그대로 보이고 막대만 빠진다
  const compare = useAsync(() => getTrendsCompare([ldongCode]));
  const compareRow =
    compare.status === "ready"
      ? compare.data.regions.find((r) => r.region.ldongCode === ldongCode)
      : undefined;

  const asOf =
    status === "ready"
      ? latestAsOf(TREND_METRIC_KEYS.map((k) => data[k]))
      : null;
  const missingCount = status === "ready"
    ? TREND_METRIC_KEYS.filter((key) => data[key].status !== "ok" || data[key].value === null).length
    : 0;

  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline gap-2">
        <h1 className="text-lg font-bold tracking-tight text-fg">
          {status === "ready" ? data.region.name : label} 현황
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

      {missingCount > 0 && (
        <p role="status" className="rounded-lg border border-line bg-surface p-3 text-sm text-fg-muted">
          {missingCount === TREND_METRIC_KEYS.length ? "현재 표시할 수 있는 지표가 없습니다." : `${TREND_METRIC_KEYS.length}개 지표 중 ${missingCount}개를 표시할 수 없습니다.`}
          {" "}각 카드에서 확인된 사유를 안내합니다. 값이 없다는 것은 수요가 없거나 기회가 없다는 뜻이 아닙니다. 다른 지역은 위에서 선택할 수 있습니다.
        </p>
      )}

      {status === "ready" && (
        <div className="grid gap-4 xl:grid-cols-[2fr_1fr]">
          <div className="stagger grid h-fit gap-3 sm:grid-cols-2">
            {TREND_METRIC_KEYS.map((key, i) => (
              <TrendCard
                key={key}
                index={i}
                metricKey={key}
                metric={data[key]}
                percentile={compareRow?.[key].normalized ?? null}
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
