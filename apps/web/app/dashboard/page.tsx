"use client";

import { useState } from "react";
import { getTrends } from "@/lib/api/trends";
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
  const { regions, ldongCode, label, setRegion } = useRegion();
  const query = useAsync(getRegions);
  const [search, setSearch] = useState("");
  const options = query.status === "ready" ? query.data.regions : regions;
  const selected = options.find((r) => r.ldongCode === ldongCode);
  const selectedLabel = selected
    ? `${selected.areaName} ${selected.sigunguName}`
    : label === "지역 선택" ? `선택 지역 (${ldongCode})` : label;
  const filtered = options.filter((r) =>
    `${r.areaName} ${r.sigunguName}`.replace(/\s/g, "").includes(search.replace(/\s/g, "")),
  );
  const areas = Array.from(new Set(filtered.map((r) => r.areaName)));
  return (
    <section id="dashboard-region-picker" className="rounded-xl border border-line bg-surface p-4" aria-label="트렌드 지역 선택">
      <div className="flex flex-wrap items-center gap-3">
        <div>
          <p className="text-xs font-semibold text-fg-subtle">트렌드 조회 지역</p>
          <p className="mt-0.5 text-sm text-fg" aria-live="polite">{selectedLabel}</p>
        </div>
        <input
          type="search"
          aria-label="트렌드 지역 검색"
          placeholder="시도·시군구 검색"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="h-11 w-full rounded-md border border-line-strong bg-surface px-3 text-sm text-fg focus-visible:outline-ring sm:w-52"
        />
        <select
          id="dashboard-region"
          aria-label="트렌드 지역"
          aria-describedby="dashboard-region-help"
          value={ldongCode}
          disabled={options.length === 0}
          onChange={(e) => {
            setRegion(e.target.value);
            setSearch("");
          }}
          className="h-11 w-full min-w-0 scroll-mt-24 rounded-md border border-line-strong bg-surface px-3 text-sm text-fg focus-visible:outline-ring disabled:opacity-50 sm:w-auto sm:max-w-full"
        >
          {!filtered.some((r) => r.ldongCode === ldongCode) && (
            <option value={ldongCode} disabled>{selectedLabel} (현재 선택)</option>
          )}
          {areas.map((area) => (
            <optgroup key={area} label={area}>
              {filtered.filter((r) => r.areaName === area).map((r) => (
                <option key={r.ldongCode} value={r.ldongCode}>{r.areaName} {r.sigunguName}</option>
              ))}
            </optgroup>
          ))}
        </select>
        {query.status === "error" && <Button variant="ghost" size="sm" onClick={query.retry}>지역 목록 다시 불러오기</Button>}
      </div>
      <p id="dashboard-region-help" role="status" className="mt-3 text-xs text-fg-subtle">
        {query.status === "error"
          ? options.length > 0 ? "지역 목록을 새로 불러오지 못했습니다. 기존 목록에서 선택할 수 있습니다." : "지역 목록을 불러오지 못했습니다. 다시 불러오기를 눌러 주세요."
          : query.status === "loading" ? "지역 목록을 불러오는 중입니다."
          : options.length === 0 ? "선택 가능한 지역이 없습니다."
          : filtered.length === 0 ? "검색 결과가 없습니다. 시도·시군구 이름을 바꿔 검색해 주세요."
          : "지역을 바꾸면 아래 현황·비교·기회 카드와 상단 지역 선택에 함께 반영됩니다. 지역 목록에 있어도 지표나 기회 카드가 없을 수 있습니다."}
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
