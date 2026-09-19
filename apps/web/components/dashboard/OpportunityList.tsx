"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRightIcon, FunnelIcon, SparkleIcon } from "@phosphor-icons/react/dist/ssr";
import { getOpportunities } from "@/lib/api/opportunities";
import { useAsync } from "@/lib/useAsync";
import { Button } from "@/components/ui/Button";
import { EvidenceBadge } from "@/components/ui/EvidenceBadge";
import {
  EmptyState,
  ErrorState,
  LoadingRegion,
  Skeleton,
} from "@/components/ui/States";
import {
  cardEvidence,
  cardTitle,
  evidenceSummary,
} from "@/lib/opportunityCard";
import type { Evidence } from "@/types/evidence";
import type {
  OpportunityCard,
  OpportunitySortBy,
} from "@/types/opportunities";

const MIN_SCORES = [0, 60, 70, 80];

/**
 * 기회 카드 목록 — 캐시 읽기 전용. 사용자 요청으로 재계산하지 않는다 (4.3 결정).
 *
 * 필터·정렬은 전부 서버가 건다(`GET /api/opportunities` 쿼리 파라미터).
 * 지역은 대시보드 페이지의 지역 선택기를 따라가고, 그 외 조건은 이 안에서 고른다.
 */
export function OpportunityList({
  ldongCode,
  onOpenEvidence,
}: {
  ldongCode: string;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const [theme, setTheme] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [sortBy, setSortBy] = useState<OpportunitySortBy>("score");

  // 서버 쿼리가 바뀔 때만 새로 불러온다. useAsync 는 마운트 시 fn 을 캡처하므로
  // 조건을 키로 만들어 인스턴스를 갈아끼운다
  const queryKey = `${ldongCode}|${theme}|${minScore}|${sortBy}`;

  return (
    <Cards
      key={queryKey}
      ldongCode={ldongCode}
      theme={theme}
      minScore={minScore}
      sortBy={sortBy}
      onTheme={setTheme}
      onMinScore={setMinScore}
      onSortBy={setSortBy}
      onOpenEvidence={onOpenEvidence}
    />
  );
}

function Cards({
  ldongCode,
  theme,
  minScore,
  sortBy,
  onTheme,
  onMinScore,
  onSortBy,
  onOpenEvidence,
}: {
  ldongCode: string;
  theme: string;
  minScore: number;
  sortBy: OpportunitySortBy;
  onTheme: (v: string) => void;
  onMinScore: (v: number) => void;
  onSortBy: (v: OpportunitySortBy) => void;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getOpportunities({
      regionCode: ldongCode,
      theme: theme || undefined,
      minScore: minScore || undefined,
      sortBy,
    }),
  );

  // 테마 선택지는 지역이 걸린 결과에서 뽑는다. 필터가 걸린 뒤에는 그 값이 사라지면
  // 안 되므로 현재 선택값을 항상 목록에 남긴다
  const themes = useMemo(() => {
    const found =
      status === "ready"
        ? data.cards
            .map((c) => c.theme)
            .filter((t): t is string => Boolean(t))
        : [];
    return Array.from(new Set(theme ? [theme, ...found] : found));
  }, [status, data, theme]);

  const cards = status === "ready" ? data.cards : [];
  const hasFilters = Boolean(theme) || minScore > 0;

  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="mr-auto text-sm font-semibold text-fg">기회 카드</h2>

        <FunnelIcon size={16} className="text-fg-subtle" aria-hidden />
        <Select
          label="테마"
          value={theme}
          onChange={onTheme}
          options={[{ value: "", label: "테마 전체" }].concat(
            themes.map((t) => ({ value: t, label: t })),
          )}
        />
        <Select
          label="최소 점수"
          value={String(minScore)}
          onChange={(v) => onMinScore(Number(v))}
          options={MIN_SCORES.map((s) => ({
            value: String(s),
            label: s === 0 ? "점수 전체" : `점수 ${s}+`,
          }))}
        />
        <Select
          label="정렬"
          value={sortBy}
          onChange={(v) => onSortBy(v as OpportunitySortBy)}
          options={[
            { value: "score", label: "점수 높은 순" },
            { value: "reviewBy", label: "검토 임박 순" },
          ]}
        />
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            onTheme("");
            onMinScore(0);
            onSortBy("score");
          }}
        >
          초기화
        </Button>
      </div>

      {status === "loading" && (
        <LoadingRegion slow={slow} label="기회 카드 불러오는 중">
          <div className="flex flex-col gap-2">
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
          </div>
        </LoadingRegion>
      )}

      {status === "error" && <ErrorState message={error} onRetry={retry} />}

      {status === "ready" &&
        (cards.length === 0 ? (
          <EmptyState
            title={hasFilters ? "현재 필터에 맞는 기회 카드가 없습니다" : "선택한 지역에 표시할 기회 카드가 없습니다"}
            hint={hasFilters
              ? "테마·최소 점수 조건에 맞는 결과가 없습니다. 필터를 초기화해 이 지역의 전체 카드를 확인해 보세요."
              : "현재 조회 결과가 비어 있습니다. 이 응답만으로는 데이터 부족, 카드 미생성, 감지 조건 미충족 중 어떤 이유인지 확인할 수 없습니다. 관광 수요나 사업 기회가 없다는 뜻은 아닙니다."}
            action={hasFilters ? (
              <Button variant="secondary" size="sm" onClick={() => { onTheme(""); onMinScore(0); }}>
                필터 초기화
              </Button>
            ) : (
              <a href="#dashboard-region" className="text-sm font-medium text-primary underline underline-offset-4">
                다른 지역 선택하기
              </a>
            )}
          />
        ) : (
          <ul className="grid gap-3 lg:grid-cols-2">
            {cards.map((card) => (
              <Card key={card.id} card={card} onOpenEvidence={onOpenEvidence} />
            ))}
          </ul>
        ))}
    </section>
  );
}

function Card({
  card,
  onOpenEvidence,
}: {
  card: OpportunityCard;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const title = cardTitle(card);

  return (
    <li
      id={card.id}
      className="flex flex-col gap-3 rounded-lg border border-line bg-surface p-4 transition-colors duration-200 ease-out hover:border-line-strong"
    >
      <div className="flex flex-wrap items-center gap-2">
        {!card.read && (
          <span className="flex items-center gap-1 text-xs font-medium text-primary">
            <span className="size-2 rounded-full bg-primary" aria-hidden />
            안읽음
          </span>
        )}
        <span
          className="tabular rounded-full bg-sand-200 px-2 py-0.5 text-xs font-semibold text-sand-ink"
          data-numeric
        >
          점수 {card.score.toFixed(1)}
        </span>
        <span className="text-sm font-semibold text-fg">
          {card.theme ? `${card.theme} · ${card.productFormat}` : card.productFormat}
        </span>
        <span className="ml-auto">
          <EvidenceBadge
            evidence={cardEvidence(card)}
            onOpen={(e) => onOpenEvidence(e, `${card.regionName} ${title}`)}
          />
        </span>
      </div>

      <p className="text-sm text-fg-muted">
        <span className="font-medium text-fg">{card.regionName}</span> —{" "}
        {card.reason}
      </p>

      {/* 검증된 reason 과 구분해서 보여준다. pitchStatus !== "ok" 면 서버가 null 을 준다 */}
      {card.pitch && (
        <p className="flex gap-1.5 rounded-md bg-unverified-bg px-3 py-2 text-xs leading-relaxed text-fg-muted">
          <SparkleIcon
            size={13}
            weight="fill"
            className="mt-0.5 shrink-0 text-unverified"
            aria-hidden
          />
          <span>
            <span className="font-medium">AI 참고 설명</span> — {card.pitch}
          </span>
        </p>
      )}

      <p className="text-xs text-fg-subtle">
        근거 장소: {evidenceSummary(card)}
      </p>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="tabular text-xs text-asof" data-numeric>
          검토 시기 ~{card.reviewBy.replace(/-/g, ".")}
        </span>
        <Link
          href={`/proposals/new?from=${card.id}`}
          className="inline-flex h-9 cursor-pointer items-center gap-1 rounded-md bg-primary px-3 text-[13px] font-medium text-on-primary transition-colors duration-200 ease-out hover:bg-primary-hover"
        >
          이 아이디어로 상품
          <ArrowRightIcon size={14} weight="bold" aria-hidden />
        </Link>
      </div>
    </li>
  );
}

function Select({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <>
      <label className="sr-only" htmlFor={`filter-${label}`}>
        {label}
      </label>
      <select
        id={`filter-${label}`}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 cursor-pointer rounded-md border border-line-strong bg-surface px-2 text-[13px] text-fg"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </>
  );
}
