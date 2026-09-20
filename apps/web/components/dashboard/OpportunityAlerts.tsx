"use client";

import { useState } from "react";
import Link from "next/link";
import { BellRingingIcon } from "@phosphor-icons/react/dist/ssr";
import { getOpportunities, markOpportunityRead } from "@/lib/api/opportunities";
import { useAsync } from "@/lib/useAsync";
import { useRegion } from "@/lib/regionContext";
import { Button } from "@/components/ui/Button";
import { EvidenceBadge } from "@/components/ui/EvidenceBadge";
import { useToast } from "@/components/ui/Toast";
import { EvidenceModal } from "@/components/dashboard/EvidenceModal";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import {
  cardEvidence,
  cardTitle,
  notificationLabel,
  reasonWithoutRegion,
} from "@/lib/opportunityCard";
import type { Evidence } from "@/types/evidence";
import type { OpportunityCard } from "@/types/opportunities";

const ALERT_LIMIT = 5;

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
  const [expanded, setExpanded] = useState(false);
  const { ldongCode, regions } = useRegion();
  const toast = useToast();
  const [evidence, setEvidence] = useState<{
    evidence: Evidence;
    subject: string;
  } | null>(null);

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

  // 관할 지역 우선, 그다음 점수 순. 홈이 알림으로 길어지지 않게 처음엔 상위 5건만 보이고, 나머지는 펼쳐서 본다
  const sorted = [...cards].sort(
    (a, b) =>
      Number(b.regionCode === ldongCode) - Number(a.regionCode === ldongCode) ||
      b.score - a.score,
  );
  const visible = expanded ? sorted : sorted.slice(0, ALERT_LIMIT);
  const hidden = sorted.length - ALERT_LIMIT;

  // 읽음 처리는 부가 동작이다 — 실패해도 화면이 깨지거나 "보기" 이동을 막으면 안 된다.
  // 낙관적으로 목록에서 빼고, 서버가 거부하면 되돌린 뒤 알린다(처리하지 않은 예외로 두면
  // 개발 화면에 런타임 에러 오버레이가 뜬다).
  // 다른 광역에 같은 이름의 기초 지역이 있다(대구 중구·부산 중구·서울 중구…) — 광역까지 붙여야 어디인지 구분된다
  function regionLabel(regionCode: string, fallback: string): string {
    const r = regions.find((x) => x.ldongCode === regionCode);
    return r ? `${r.areaName} ${r.sigunguName}` : fallback;
  }

  async function markRead(id: string) {
    setReadIds((prev) => [...prev, id]);
    try {
      await markOpportunityRead(id);
    } catch {
      setReadIds((prev) => prev.filter((x) => x !== id));
      toast.show("읽음 처리하지 못했습니다. 잠시 후 다시 시도해 주세요");
    }
  }

  async function markAllRead() {
    const ids = cards.map((c) => c.id);
    setReadIds((prev) => [...prev, ...ids]);
    const results = await Promise.allSettled(ids.map(markOpportunityRead));
    const failed = ids.filter((_, i) => results[i].status === "rejected");
    if (failed.length > 0) {
      setReadIds((prev) => prev.filter((x) => !failed.includes(x)));
      toast.show(`알림 ${failed.length}건은 읽음 처리하지 못했습니다`);
      return;
    }
    toast.show(`알림 ${ids.length}건을 읽음 처리했습니다`);
  }

  return (
    <Section
      title="신규 기회 알림"
      count={cards.length}
      action={
        <Button variant="ghost" size="sm" onClick={markAllRead}>
          모두 읽음 처리
        </Button>
      }
    >
      <ul className="flex flex-col divide-y divide-line rounded-lg border border-line bg-surface">
        {visible.map((card) => (
          <AlertRow
            key={card.id}
            card={card}
            regionLabel={regionLabel(card.regionCode, card.regionName)}
            onRead={() => markRead(card.id)}
            onOpenEvidence={(e) =>
              setEvidence({
                evidence: e,
                subject: `${regionLabel(card.regionCode, card.regionName)} ${cardTitle(card)}`,
              })
            }
          />
        ))}
      </ul>
      {hidden > 0 && (
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          aria-expanded={expanded}
          className="w-fit cursor-pointer text-sm font-medium text-primary underline underline-offset-4"
        >
          {expanded ? "접기" : `${hidden}건 더 보기`}
        </button>
      )}
      <EvidenceModal
        evidence={evidence?.evidence ?? null}
        subject={evidence?.subject}
        onClose={() => setEvidence(null)}
      />
    </Section>
  );
}

function AlertRow({
  card,
  regionLabel,
  onRead,
  onOpenEvidence,
}: {
  card: OpportunityCard;
  regionLabel: string;
  onRead: () => void;
  onOpenEvidence: (evidence: Evidence) => void;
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
        {regionLabel} · {cardTitle(card)}
      </span>
      {/* "새 기회"와 "점수가 크게 바뀐 기존 기회"를 구분한다 (TTJ025) */}
      {why && (
        <span className="shrink-0 rounded-full bg-primary-subtle px-2 py-0.5 text-xs font-medium text-primary">
          {why}
        </span>
      )}
      <span className="text-sm text-fg-muted">{reasonWithoutRegion(card)}</span>
      <EvidenceBadge evidence={cardEvidence(card)} onOpen={onOpenEvidence} />
      <span className="ml-auto flex items-center gap-1">
        {/* 상세로 이동하면 본 알림이므로 함께 읽음 처리한다 — 행마다 버튼은 "보기" 하나만 둔다.
            보지 않고 치우려면 상단의 "모두 읽음 처리"를 쓴다 */}
        <Link
          href={`/dashboard?region=${card.regionCode}#${card.id}`}
          onClick={onRead}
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
