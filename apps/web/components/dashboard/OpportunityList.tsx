"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowRightIcon,
  FunnelIcon,
  MapTrifoldIcon,
  SparkleIcon,
} from "@phosphor-icons/react/dist/ssr";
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
  dispersionSummary,
  evidenceSummary,
  reasonWithoutRegion,
} from "@/lib/opportunityCard";
import type { Evidence } from "@/types/evidence";
import type {
  OpportunityCard,
} from "@/types/opportunities";

/** 점수 정렬 방향. 서버는 점수 높은 순으로 주고, 낮은 순은 화면에서 뒤집는다(카드가 수십 장 이하) */
type ScoreOrder = "desc" | "asc";

/**
 * 기회 카드 목록 — 캐시 읽기 전용. 사용자 요청으로 재계산하지 않는다 (4.3 결정).
 *
 * 지역·테마 필터는 서버가 건다(`GET /api/opportunities` 쿼리 파라미터). 점수 정렬(높은 순/낮은 순)은
 * 화면에서 한다. 지역은 대시보드 페이지의 지역 선택기를 따라가고, 그 외 조건은 이 안에서 고른다.
 */
export function OpportunityList({
  ldongCode,
  onOpenEvidence,
}: {
  ldongCode: string;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const [theme, setTheme] = useState("");
  const [order, setOrder] = useState<ScoreOrder>("desc");

  // 서버 쿼리가 바뀔 때만 새로 불러온다. useAsync 는 마운트 시 fn 을 캡처하므로
  // 조건을 키로 만들어 인스턴스를 갈아끼운다
  const queryKey = `${ldongCode}|${theme}`;

  return (
    <Cards
      key={queryKey}
      ldongCode={ldongCode}
      theme={theme}
      order={order}
      onTheme={setTheme}
      onOrder={setOrder}
      onOpenEvidence={onOpenEvidence}
    />
  );
}

function Cards({
  ldongCode,
  theme,
  order,
  onTheme,
  onOrder,
  onOpenEvidence,
}: {
  ldongCode: string;
  theme: string;
  order: ScoreOrder;
  onTheme: (v: string) => void;
  onOrder: (v: ScoreOrder) => void;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getOpportunities({
      regionCode: ldongCode,
      theme: theme || undefined,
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

  const cards = useMemo(() => {
    if (status !== "ready") return [];
    // 서버가 점수 높은 순으로 준다. 낮은 순은 뒤집어서 보여준다
    return order === "asc" ? [...data.cards].reverse() : data.cards;
  }, [status, data, order]);
  const hasFilters = Boolean(theme);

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
          label="정렬"
          value={order}
          onChange={(v) => onOrder(v as ScoreOrder)}
          options={[
            { value: "desc", label: "점수 높은 순" },
            { value: "asc", label: "점수 낮은 순" },
          ]}
        />
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            onTheme("");
            onOrder("desc");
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
            action={hasFilters ? (
              <Button variant="secondary" size="sm" onClick={() => onTheme("")}>
                필터 초기화
              </Button>
            ) : (
              <a href="#dashboard-region" className="text-sm font-medium text-primary underline underline-offset-4">
                다른 지역 선택하기
              </a>
            )}
          />
        ) : (
          <ul className="stagger grid gap-3 lg:grid-cols-2">
            {cards.map((card, i) => (
              <Card key={card.id} card={card} index={i} onOpenEvidence={onOpenEvidence} />
            ))}
          </ul>
        ))}
    </section>
  );
}

function Card({
  card,
  index,
  onOpenEvidence,
}: {
  card: OpportunityCard;
  index: number;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const title = cardTitle(card);
  const dispersion = dispersionSummary(card);

  return (
    <li
      id={card.id}
      style={{ "--i": index } as React.CSSProperties}
      className="flex h-full flex-col gap-3 rounded-lg border border-line bg-surface p-4 transition-colors duration-200 ease-out hover:border-line-strong"
    >
      <div className="flex flex-wrap items-center gap-2">
        {!card.read && (
          <span className="flex items-center gap-1 text-xs font-medium text-primary">
            <span className="size-2 rounded-full bg-primary" aria-hidden />
            안읽음
          </span>
        )}
        <span
          className="tabular rounded-full bg-accent-bg px-2 py-0.5 text-xs font-semibold text-accent-ink"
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
        {reasonWithoutRegion(card)}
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

      {/* 분산형은 규칙 기반이라 LLM 설명이 없다 — 같은 자리·같은 모양으로 근거 장소로 조립한 요약을 둔다(AI 표기 없음) */}
      {!card.pitch && dispersion && (
        <p className="flex gap-1.5 rounded-md bg-unverified-bg px-3 py-2 text-xs leading-relaxed text-fg-muted">
          <MapTrifoldIcon
            size={13}
            weight="fill"
            className="mt-0.5 shrink-0 text-unverified"
            aria-hidden
          />
          <span>
            <span className="font-medium">분산 제안 요약</span> — {dispersion}
          </span>
        </p>
      )}

      <p className="text-xs text-fg-subtle">
        근거 장소: {evidenceSummary(card)}
      </p>

      {/* 카드 높이가 달라도(설명이 있는 카드/없는 카드) 버튼은 항상 카드 아래 끝에 맞춘다 */}
      <div className="mt-auto flex flex-wrap items-center justify-end gap-2">
        <Link
          href={`/proposals/new?from=${card.id}`}
          className="inline-flex h-9 cursor-pointer items-center gap-1 rounded-md bg-primary px-3 text-[13px] font-medium text-on-primary transition-colors duration-200 ease-out hover:bg-primary-hover"
        >
          이 아이디어로 기획하기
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
