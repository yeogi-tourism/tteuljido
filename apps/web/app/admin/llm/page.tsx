"use client";

import { useCallback, useMemo, useState } from "react";
import { ProhibitIcon } from "@phosphor-icons/react/dist/ssr";
import { Button } from "@/components/ui/Button";
import {
  EmptyState,
  ErrorState,
  LoadingRegion,
  Skeleton,
} from "@/components/ui/States";
import { getLlmUsage } from "@/lib/api/observability";
import { useAsync } from "@/lib/useAsync";
import { useSession } from "@/lib/sessionContext";

const iso = (date: Date) => date.toISOString().slice(0, 10);

export default function LlmOperationsPage() {
  const { ready, session, isAdmin } = useSession();
  if (!ready)
    return (
      <LoadingRegion label="관리자 권한 확인 중">
        <Skeleton className="mx-auto mt-6 h-48 max-w-[1200px]" />
      </LoadingRegion>
    );
  if (!session) return null;
  if (!isAdmin)
    return (
      <div className="mx-auto flex max-w-[520px] flex-col items-center gap-3 px-4 py-20 text-center">
        <ProhibitIcon size={36} weight="fill" className="text-fg-subtle" />
        <h1 className="text-lg font-bold text-fg">권한이 없습니다</h1>
        <p className="text-sm text-fg-muted">
          AI 운영 현황은 기관 관리자만 볼 수 있습니다.
        </p>
      </div>
    );
  return <UsageDashboard />;
}

function UsageDashboard() {
  const today = useMemo(() => new Date(), []);
  const [range, setRange] = useState(() => ({
    start: iso(new Date(today.getTime() - 6 * 86400000)),
    end: iso(today),
  }));
  const [applied, setApplied] = useState(range);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState<string | null>(null);
  return (
    <div className="mx-auto flex max-w-[1200px] flex-col gap-5 px-4 py-6 md:px-6 md:py-8">
      <header>
        <h1 className="text-xl font-bold tracking-tight text-fg">
          AI 운영 현황
        </h1>
        <p className="mt-1 text-sm text-fg-muted">
          소속 기관의 기능별 호출량, 토큰, 예상 비용과 응답 지연을 확인합니다.
          날짜는 UTC 기준이며 최대 366일까지 조회할 수 있습니다.
        </p>
      </header>
      <form
        className="flex flex-wrap items-end gap-3 rounded-xl border border-line bg-surface p-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (!range.start || !range.end || range.start > range.end) {
            setError("시작일은 종료일보다 늦을 수 없습니다.");
            return;
          }
          if (
            (Date.parse(range.end) - Date.parse(range.start)) / 86400000 >=
            366
          ) {
            setError(
              "사용량 조회 기간은 시작일과 종료일을 포함해 366일 이하여야 합니다.",
            );
            return;
          }
          setError(null);
          setApplied({ ...range });
          setRevision((value) => value + 1);
        }}
      >
        <DateField
          label="시작일"
          value={range.start}
          onChange={(start) => setRange({ ...range, start })}
        />
        <DateField
          label="종료일"
          value={range.end}
          onChange={(end) => setRange({ ...range, end })}
        />
        <Button type="submit" size="sm">
          조회
        </Button>
      </form>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
      <UsageResults
        key={`${applied.start}:${applied.end}:${revision}`}
        start={applied.start}
        end={applied.end}
      />
    </div>
  );
}

function UsageResults({ start, end }: { start: string; end: string }) {
  const load = useCallback(() => getLlmUsage(start, end), [start, end]);
  const query = useAsync(load);
  const items = query.status === "ready" ? query.data.items : [];
  const totals = items.reduce(
    (a, x) => ({
      calls: a.calls + x.calls,
      tokens: a.tokens + x.inputTokens + x.outputTokens,
      cost: a.cost + Number(x.estimatedCostUsd),
      errors: a.errors + x.errors,
      retries: a.retries + x.retries,
    }),
    { calls: 0, tokens: 0, cost: 0, errors: 0, retries: 0 },
  );
  const hasRecords = items.length > 0;
  const errorRate =
    totals.calls > 0
      ? `${((totals.errors / totals.calls) * 100).toFixed(1)}%`
      : "집계 없음";

  return (
    <>
      <p className="text-xs text-fg-subtle">
        조회 기간: {start} ~ {end} (UTC, 양 끝 날짜 포함)
      </p>
      {query.status === "loading" && (
        <LoadingRegion slow={query.slow} label="AI 사용량 집계 중">
          <Skeleton className="h-48 w-full" />
        </LoadingRegion>
      )}
      {query.status === "error" && (
        <ErrorState
          message={`AI 사용량을 불러오지 못했습니다. ${query.error}`}
          onRetry={query.retry}
        />
      )}
      {query.status === "ready" && (
        <>
          <section
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5"
            aria-label="사용량 요약"
          >
            <Metric
              label="기록된 호출 (실패 포함)"
              value={totals.calls.toLocaleString()}
            />
            <Metric
              label="기록된 전체 토큰"
              value={hasRecords ? totals.tokens.toLocaleString() : "집계 없음"}
            />
            <Metric
              label="예상 비용 (USD)"
              value={hasRecords ? formatCost(totals.cost) : "집계 없음"}
            />
            <Metric
              label="오류·미완료"
              value={
                hasRecords
                  ? `${totals.errors.toLocaleString()}건 (${errorRate})`
                  : "집계 없음"
              }
            />
            <Metric
              label="재시도 호출"
              value={hasRecords ? totals.retries.toLocaleString() : "집계 없음"}
            />
          </section>
          {hasRecords && (
            <p className="text-xs leading-relaxed text-fg-subtle">
              서버에 저장된 호출 로그의 집계입니다. 기록되지 않은 사용량은
              포함하지 않으며, 토큰은 기록된 값만 합산합니다. 예상 비용은 설정
              단가로 계산한 값으로 실제 청구액과 다를 수 있습니다. p95는 해당
              날짜·기능별 호출의 95%가 이 시간 이내에 완료되었음을 뜻하며
              실패·미완료 호출도 포함합니다.
            </p>
          )}
          {hasRecords && totals.cost === 0 && (
            <p
              role="status"
              className="rounded-lg border border-line bg-surface p-3 text-sm text-fg-muted"
            >
              호출 기록은 있지만 예상 비용은 0으로 집계되었습니다. 무료 사용을
              의미하지 않습니다. 운영자에게 비용 단가 설정과 토큰 기록을 확인해
              주세요.
            </p>
          )}
          {totals.errors > 0 && (
            <p
              role="status"
              className="rounded-lg border border-warning/40 bg-warning-bg p-3 text-sm text-warning-text"
            >
              기록된 호출 중 {totals.errors.toLocaleString()}건({errorRate})이
              오류 또는 미완료로 종료되었습니다. 아래 기능별 내역을 확인해
              주세요. 이 집계에는 개별 실패 원인이 포함되지 않습니다.
            </p>
          )}
          {query.data.alerts.length > 0 && (
            <div
              role="alert"
              className="rounded-lg border border-warning/40 bg-warning-bg px-4 py-3 text-sm text-warning-text"
            >
              <p className="font-semibold">확인이 필요한 AI 호출이 있습니다.</p>
              <ul className="mt-1 list-disc pl-5">
                {query.data.alerts.map((alert, index) => (
                  <li
                    key={`${alert.code}-${alert.date}-${alert.feature}-${index}`}
                  >
                    {alert.date} · {alert.feature ?? "전체"} ·{" "}
                    {alert.code === "EXCESSIVE_RETRY"
                      ? `재시도 3회 초과 ${alert.count}건`
                      : alert.code === "DAILY_BUDGET"
                        ? "일일 호출 한도 도달"
                        : `일일 비용 경고 $${alert.count}`}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {items.length === 0 ? (
            <EmptyState
              title="이 기간의 AI 호출 기록이 없습니다"
              hint="선택한 기간에 소속 기관의 호출 로그가 조회되지 않았습니다. 사용하지 않았거나 기록되지 않은 경우를 이 결과만으로 구분할 수 없습니다. 실제 사용한 날짜를 포함하도록 기간을 바꾸거나 다시 조회해 주세요."
              action={
                <Button variant="secondary" size="sm" onClick={query.retry}>
                  다시 조회
                </Button>
              }
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-line bg-surface">
              <table className="w-full min-w-[980px] border-collapse text-sm">
                <caption className="sr-only">
                  {start}부터 {end}까지 기능별 AI 호출 기록
                </caption>
                <thead>
                  <tr className="border-b border-line text-left text-xs text-fg-subtle">
                    {[
                      "날짜 (UTC)",
                      "기능",
                      "호출 (실패 포함)",
                      "입력 토큰",
                      "출력 토큰",
                      "예상 비용 (USD)",
                      "p95 지연",
                      "오류·미완료",
                      "재시도 호출",
                      "중복 호출",
                    ].map((h) => (
                      <th scope="col" key={h} className="px-3 py-3 font-medium">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {items.map((x) => (
                    <tr
                      key={`${x.date}-${x.feature}`}
                      className="border-b border-line last:border-0"
                    >
                      <td className="px-3 py-3">{x.date}</td>
                      <td className="px-3 py-3 font-medium text-fg">
                        {x.feature}
                      </td>
                      {[x.calls, x.inputTokens, x.outputTokens].map((v, i) => (
                        <td key={i} className="px-3 py-3 tabular-nums">
                          {v.toLocaleString()}
                        </td>
                      ))}
                      <td className="px-3 py-3 tabular-nums">
                        {formatCost(x.estimatedCostUsd)}
                      </td>
                      <td className="px-3 py-3 tabular-nums">
                        {x.p95LatencyMs.toLocaleString()}ms
                      </td>
                      <td className="px-3 py-3 tabular-nums">{x.errors}</td>
                      <td className="px-3 py-3 tabular-nums">{x.retries}</td>
                      <td className="px-3 py-3 tabular-nums">
                        {x.duplicateCalls}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </>
  );
}

function formatCost(value: number | string) {
  if (value === "" || !Number.isFinite(Number(value))) return "확인 불가";
  const amount = Number(value);
  return amount > 0 && amount < 0.000001
    ? "<$0.000001"
    : `$${amount.toFixed(6)}`;
}

function DateField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium text-fg-muted">
      {label}
      <input
        type="date"
        required
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-10 rounded-md border border-line-strong bg-surface px-3 text-sm text-fg"
      />
    </label>
  );
}
function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-line bg-surface p-4">
      <p className="text-xs text-fg-subtle">{label}</p>
      <p className="mt-1 text-xl font-bold tabular-nums text-fg">{value}</p>
    </div>
  );
}
