"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRightIcon, FunnelIcon } from "@phosphor-icons/react/dist/ssr";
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
import type { Evidence } from "@/types/evidence";
import type { OpportunityCard } from "@/types/opportunities";

const MIN_SCORES = [0, 60, 70, 80];

/** 기회 카드 목록 — 캐시 읽기 전용. 사용자 요청으로 재계산하지 않는다 (4.3 결정) */
export function OpportunityList({
  onOpenEvidence,
}: {
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getOpportunities(),
  );
  const [theme, setTheme] = useState("");
  const [minScore, setMinScore] = useState(0);

  const themes =
    status === "ready"
      ? Array.from(new Set(data.cards.map((c) => c.theme)))
      : [];

  const cards =
    status === "ready"
      ? data.cards.filter(
          (c) => (!theme || c.theme === theme) && c.score >= minScore,
        )
      : [];

  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="mr-auto text-sm font-semibold text-fg">기회 카드</h2>

        <FunnelIcon size={16} className="text-fg-subtle" aria-hidden />
        <Select
          label="테마"
          value={theme}
          onChange={setTheme}
          options={[{ value: "", label: "테마 전체" }].concat(
            themes.map((t) => ({ value: t, label: t })),
          )}
        />
        <Select
          label="최소 점수"
          value={String(minScore)}
          onChange={(v) => setMinScore(Number(v))}
          options={MIN_SCORES.map((s) => ({
            value: String(s),
            label: s === 0 ? "점수 전체" : `점수 ${s}+`,
          }))}
        />
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            setTheme("");
            setMinScore(0);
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
            title="현재 감지된 기회가 없습니다"
            hint="필터를 완화해 보세요."
          />
        ) : (
          <ul className="grid gap-3 lg:grid-cols-2">
            {cards.map((card) => (
              <Card
                key={card.id}
                card={card}
                onOpenEvidence={onOpenEvidence}
              />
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
          점수 {card.score}
        </span>
        <span className="text-sm font-semibold text-fg">
          {card.theme} · {card.productFormat}
        </span>
        {card.evidence && (
          <span className="ml-auto">
            <EvidenceBadge
              evidence={card.evidence}
              onOpen={(e) =>
                onOpenEvidence(e, `${card.regionName ?? ""} ${card.theme}`)
              }
            />
          </span>
        )}
      </div>

      <p className="text-sm text-fg-muted">
        <span className="font-medium text-fg">{card.regionName}</span> —{" "}
        {card.reason}
      </p>

      <p className="text-xs text-fg-subtle">
        근거 장소: {card.evidencePlaces[0]?.name}
        {card.evidencePlaces.length > 1 &&
          `(${card.evidencePlaces[0].role}) 외 ${card.evidencePlaces.length - 1}곳`}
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
