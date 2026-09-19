"use client";

import { Suspense, use, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeftIcon,
  ArrowsClockwiseIcon,
  CheckCircleIcon,
  PrinterIcon,
} from "@phosphor-icons/react/dist/ssr";
import { getProposal, updateProposal } from "@/lib/api/proposals";
import { computeCoverage } from "@/lib/evidenceCoverage";
import { periodLabel } from "@/lib/format";
import { useAsync } from "@/lib/useAsync";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/States";
import { EvidenceCoverageCard } from "@/components/documents/EvidenceCoverageCard";
import { ItineraryPanel } from "@/components/documents/ItineraryPanel";
import { ProposalDocument } from "@/components/documents/ProposalDocument";
import { PromoPanel } from "@/components/documents/PromoPanel";
import type { DocumentType } from "@/types/proposalDetail";
import { TemplateUpload } from "@/components/documents/TemplateUpload";

type Tab = DocumentType | "itinerary" | "promo";

const TABS: { key: Tab; label: string }[] = [
  { key: "full", label: "기획서" },
  { key: "itinerary", label: "일정표" },
  { key: "promo", label: "홍보 콘텐츠" },
];

/**
 * S7. 결과물 / 홍보.
 * 이 화면만 밀도를 낮춘다 — design-system/pages/promo.md (data-page="promo").
 */
export default function PromoPage({
  params,
}: {
  params: Promise<{ proposalId: string }>;
}) {
  const { proposalId } = use(params);

  return (
    <Suspense fallback={null}>
      <PromoView proposalId={proposalId} />
    </Suspense>
  );
}

function PromoView({ proposalId }: { proposalId: string }) {
  const proposalQuery = useAsync(() => getProposal(proposalId));
  const [visibility, setVisibility] = useState<"private" | "public">("private");
  useEffect(() => {
    if (proposalQuery.data) setVisibility(proposalQuery.data.visibility ?? "private");
  }, [proposalQuery.data]);
  // 목록 카드에서 원하는 문서를 바로 열 수 있게 ?tab= 을 받는다
  const requested = useSearchParams().get("tab") as Tab | null;
  const [tab, setTab] = useState<Tab>(
    requested && TABS.some((t) => t.key === requested) ? requested : "full",
  );


  return (
    <div
      data-page="promo"
      className="mx-auto flex max-w-[1320px] flex-col gap-6 px-4 py-8 md:px-6"
    >
      <div className="flex flex-wrap items-center gap-3 print:hidden">
        <Link
          href={`/proposals/${proposalId}`}
          className="inline-flex h-9 items-center gap-1 rounded-md px-2 text-sm text-fg-muted hover:bg-unverified-bg hover:text-fg"
        >
          <ArrowLeftIcon size={16} aria-hidden />
          코스 수정
        </Link>
        <span className="ml-auto flex items-center gap-2">
          <Link
            href={`/proposals/${proposalId}`}
            className="inline-flex h-9 items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 text-[13px] font-medium text-fg hover:border-primary"
          >
            <ArrowsClockwiseIcon size={14} aria-hidden />
            다시 생성
          </Link>
          <Button size="sm" onClick={() => window.print()}>
            <PrinterIcon size={16} aria-hidden />
            PDF 저장
          </Button>
        </span>
      </div>

      <ResultHeader proposalId={proposalId} />

      <section className="rounded-xl border border-line bg-surface p-4 print:hidden">
        <p className="text-sm font-semibold text-fg">기획 공개 범위</p>
        <div className="mt-2 flex gap-4 text-sm">
          <label><input type="radio" checked={visibility === "private"} onChange={() => { setVisibility("private"); void updateProposal(proposalId, { visibility: "private", summary: "기획 비공개 설정" }); }} /> 비공개</label>
          <label><input type="radio" checked={visibility === "public"} onChange={() => { setVisibility("public"); void updateProposal(proposalId, { visibility: "public", summary: "기획 공개 설정" }); }} /> 공개</label>
        </div>
        <p className="mt-1 text-xs text-fg-subtle">비공개가 기본이며, 공개하면 같은 조직의 조직원에게 보입니다.</p>
      </section>

      <nav
        className="flex flex-wrap gap-1 border-b border-line pb-2 print:hidden"
        aria-label="문서 종류"
      >
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            aria-current={tab === t.key ? "page" : undefined}
            className={`h-11 cursor-pointer rounded-md px-3 text-sm font-medium transition-colors duration-200 ease-out ${
              tab === t.key
                ? "bg-primary-subtle text-primary"
                : "text-fg-muted hover:bg-unverified-bg hover:text-fg"
            }`}
          >
            {t.label}
          </button>
        ))}
      </nav>

      {tab === "full" && <TemplateUpload proposalId={proposalId} />}

      <div className={tab === "promo" ? "flex flex-col gap-6" : "grid gap-6 lg:grid-cols-[220px_1fr]"}>
        {tab !== "promo" && <ResultMeta proposalId={proposalId} />}

        <div className="min-w-0">
          {tab === "promo" ? (
            <PromoPanel proposalId={proposalId} />
          ) : tab === "itinerary" ? (
            <ItineraryPanel proposalId={proposalId} />
          ) : (
            <ProposalDocument proposalId={proposalId} type={tab} />
          )}
        </div>
      </div>
    </div>
  );
}

/**
 * 확정 직후에 "무엇이 끝났는지"를 말해준다.
 * 확정을 눌러 화면이 바뀌었는데 아무 표시가 없으면 사용자는 저장이 됐는지 알 수 없다.
 */
function ResultHeader({ proposalId }: { proposalId: string }) {
  const { status, data } = useAsync(() => getProposal(proposalId));

  if (status !== "ready") return null;

  const confirmed = data.status === "confirmed";

  return (
    <div className="flex flex-col gap-1">
      <span className="flex flex-wrap items-center gap-2">
        {confirmed && (
          <span className="inline-flex items-center gap-1 rounded-full bg-success-bg px-2.5 py-1 text-xs font-semibold text-success">
            <CheckCircleIcon size={13} weight="fill" aria-hidden />
            확정 완료
          </span>
        )}
        <span className="tabular text-xs font-medium text-fg-subtle" data-numeric>
          {data.docNo}
        </span>
      </span>
      <h1 className="text-2xl font-bold tracking-tight text-fg">{data.title}</h1>
      <p className="text-sm text-fg-muted">
        {confirmed ? "확정한 코스를 기획서와 홍보 콘텐츠로 완성하세요." : "편집 중인 코스의 미리보기입니다. 코스를 확정한 뒤 최종 출력하세요."}
      </p>
    </div>
  );
}

/** 결과물 정보 — 무엇으로 만들어진 문서인지 옆에 붙여둔다 */
function ResultMeta({ proposalId }: { proposalId: string }) {
  const { status, data } = useAsync(() => getProposal(proposalId));

  if (status !== "ready")
    return <Skeleton className="h-64 w-full print:hidden" />;

  const coverage = computeCoverage(data.course);
  const c = data.conditions;

  return (
    <aside className="flex h-fit flex-col gap-3 rounded-xl border border-line bg-surface p-4 print:hidden">
      <h2 className="text-sm font-semibold text-fg">문서 정보</h2>

      <dl className="flex flex-col gap-2.5 text-sm">
        <Row label="대상 지역">{c.regionLabel}</Row>
        <Row label="여행 기간">{periodLabel(c)}</Row>
        <Row label="테마">{c.themes.join(" · ")}</Row>
        <Row label="근거 장소">
          <span className="tabular" data-numeric>
            {coverage.withEvidence}/{coverage.total}곳
          </span>
        </Row>
      </dl>

      <EvidenceCoverageCard coverage={coverage} />
    </aside>
  );
}

function Row({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-fg-subtle">{label}</dt>
      <dd className="font-medium text-fg">{children}</dd>
    </div>
  );
}
