"use client";

import { useState } from "react";
import Link from "next/link";
import { BellRingingIcon } from "@phosphor-icons/react/dist/ssr";
import { getOpportunities, markOpportunityRead } from "@/lib/api/opportunities";
import { useAsync } from "@/lib/useAsync";
import { Button } from "@/components/ui/Button";
import { EvidenceBadge } from "@/components/ui/EvidenceBadge";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import {
  cardEvidence,
  cardTitle,
  notificationLabel,
} from "@/lib/opportunityCard";
import type { OpportunityCard } from "@/types/opportunities";

/**
 * S1 신규 기회 알림 — 미읽음 기회 카드 (TTJ025).
 * 별도 알림 엔드포인트 없음. unreadOnly=true 로 같은 리소스를 읽는다.
 * 알림 0건이면 영역 자체를 숨긴다 (screen-design.md S1 빈값 규칙).
 */
export function OpportunityAlerts() {
  const { status, data, error, slow, retry } = useAsync(() =>
    getOpportunities({ unreadOnly: true }),
  );
  const [readIds, setReadIds] = useState<string[]>([]);

  if (status === "loading") {
    return (
      <Section title="신규 기회 알림">
        <LoadingRegion slow={slow} label="신규 기회 알림 불러오는 중">
          <div className="flex flex-col gap-2">
            <Skeleton className="h-14 w-full" />
            <Skeleton className="h-14 w-full" />
          </div>
        </LoadingRegion>
      </Section>
    );
  }

  if (status === "error") {
    return (
      <Section title="신규 기회 알림">
        <ErrorState message={error} onRetry={retry} />
      </Section>
    );
  }

  const cards = data.cards.filter((c) => !readIds.includes(c.id));
  if (cards.length === 0) return null; // 빈값 = 영역 숨김

  async function markRead(id: string) {
    setReadIds((prev) => [...prev, id]);
    await markOpportunityRead(id);
  }

  async function markAllRead() {
    const ids = cards.map((c) => c.id);
    setReadIds((prev) => [...prev, ...ids]);
    await Promise.all(ids.map(markOpportunityRead));
  }

  return (
    <Section
      title="신규 기회 알림"
      count={cards.length}
      action={
        <Button variant="ghost" size="sm" onClick={markAllRead}>
          모두 읽음
        </Button>
      }
    >
      <ul className="flex flex-col divide-y divide-line rounded-lg border border-line bg-surface">
        {cards.map((card) => (
          <AlertRow key={card.id} card={card} onRead={() => markRead(card.id)} />
        ))}
      </ul>
    </Section>
  );
}

function AlertRow({
  card,
  onRead,
}: {
  card: OpportunityCard;
  onRead: () => void;
}) {
  const why = notificationLabel(card);

  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
      <span
        className="size-2 shrink-0 rounded-full bg-primary"
        aria-label="안읽음"
        role="img"
      />
      <span className="text-sm font-medium text-fg">
        {card.regionName} · {cardTitle(card)}
      </span>
      {/* "새 기회"와 "점수가 크게 바뀐 기존 기회"를 구분한다 (TTJ025) */}
      {why && (
        <span className="shrink-0 rounded-full bg-primary-subtle px-2 py-0.5 text-xs font-medium text-primary">
          {why}
        </span>
      )}
      <span className="text-sm text-fg-muted">{card.reason}</span>
      <EvidenceBadge evidence={cardEvidence(card)} />
      <span className="ml-auto flex items-center gap-1">
        <Button variant="ghost" size="sm" onClick={onRead}>
          읽음
        </Button>
        <Link
          href={`/dashboard?region=${card.regionCode}#${card.id}`}
          className="inline-flex h-9 cursor-pointer items-center rounded-md border border-line-strong px-3 text-[13px] font-medium text-fg transition-colors duration-200 ease-out hover:border-primary hover:bg-primary-subtle"
        >
          보기
        </Link>
      </span>
    </li>
  );
}

function Section({
  title,
  count,
  action,
  children,
}: {
  title: string;
  count?: number;
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="flex flex-col gap-3">
      <div className="flex items-center gap-2">
        <BellRingingIcon size={18} className="text-fg-muted" aria-hidden />
        <h2 className="text-sm font-semibold text-fg">
          {title}
          {count !== undefined && (
            <span className="ml-1 tabular text-fg-subtle" data-numeric>
              ({count})
            </span>
          )}
        </h2>
        <span className="ml-auto">{action}</span>
      </div>
      {children}
    </section>
  );
}
