"use client";

import { getDocument } from "@/lib/api/documents";
import { getProposal } from "@/lib/api/proposals";
import { summarizeSources } from "@/lib/evidenceCoverage";
import { formatDate } from "@/lib/format";
import { useAsync } from "@/lib/useAsync";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import type { DocumentType } from "@/types/proposalDetail";
import { exportDocumentPptx } from "@/lib/exportPptx";
import { CourseStory } from "./CourseStory";
import { Button } from "@/components/ui/Button";

/**
 * 공식 근거를 포함한 기획서.
 * PDF 는 window.print() + @media print (서버 생성 없음, 4.3 결정).
 * 문서 하단 "확인 필요" 섹션은 고정 유지 (TTJ048).
 */
export function ProposalDocument({
  proposalId,
  type,
  outline,
}: {
  proposalId: string;
  type: DocumentType;
  outline?: string;
}) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getDocument(proposalId, type, outline),
  );
  // 개조식 보고서는 □ ○ - 계층으로 그린다
  const isReport = type === "report";

  if (status === "loading")
    return (
      <LoadingRegion slow={slow} label="문서 불러오는 중">
        <Skeleton className="h-64 w-full" />
      </LoadingRegion>
    );

  if (status === "error")
    return <ErrorState message={error} onRetry={retry} />;

  return (
    <article className="flex flex-col gap-6 rounded-xl border border-line bg-surface p-6 md:p-8">
      <div className="flex items-center justify-between border-b border-line pb-4 print:hidden">
        <p className="text-xs text-fg-subtle">행정 검토용 초안 · 확정 기획 및 공식 데이터 기준</p>
        <Button size="sm" variant="secondary" onClick={() => void exportDocumentPptx(data.sections[0]?.bullets[0]?.text ?? "관광상품 기획서", data)}>PPTX 내보내기</Button>
      </div>
      <header className="border-b-2 border-primary pb-6"><span className="studio-eyebrow">TOURISM PRODUCT PROPOSAL</span><h2 className="mt-3 text-3xl font-extrabold leading-tight tracking-tight text-fg">{data.sections.find(s => s.heading === "상품 개요")?.bullets[0]?.text ?? "관광상품 운영 기획서"}</h2><p className="mt-3 text-sm text-fg-muted">코스 구성 · 장소별 선정 근거 · 운영 검토</p></header>
      {data.sections.map((section, index) => (
        <section key={section.heading} className="flex flex-col gap-2">
          <h2 className="flex items-center gap-3 text-base font-bold text-fg"><span className="text-xs font-semibold text-primary">{isReport ? "□" : String(index + 1).padStart(2, "0")}</span>{section.heading}</h2>
          <ul className="flex flex-col gap-2">
            {section.bullets.map((b) => (
              <li key={b.text} className="flex flex-col gap-1">
                <span className="text-md leading-relaxed text-fg">
                  {isReport && "○ "}
                  {b.text}
                </span>
                {b.sub?.map((s) => (
                  <span
                    key={s}
                    className="pl-4 text-sm leading-relaxed text-fg-muted"
                  >
                    - {s}
                  </span>
                ))}
              </li>
            ))}
          </ul>
        </section>
      ))}

      {type === "full" && <CourseStory proposalId={proposalId} />}
      <SourceAppendix proposalId={proposalId} isReport={isReport} />
      {data.unverified.length > 0 && <p className="border-t border-line pt-4 text-sm text-fg-subtle">확정 전 확인: {data.unverified.join(", ")}</p>}
    </article>
  );
}

/** 말미 "데이터 출처" 부록 — 데이터 이름과 조회일만 적는다. 근거 ID·API 코드는 넣지 않는다 */
function SourceAppendix({
  proposalId,
  isReport,
}: {
  proposalId: string;
  isReport: boolean;
}) {
  const { status, data } = useAsync(() => getProposal(proposalId));
  if (status !== "ready") return null;
  const summary = summarizeSources(data.course);
  if (summary.names.length === 0) return null;

  return (
    <section className="flex flex-col gap-2 border-t border-line pt-4">
      <h2 className="text-base font-bold text-fg">
        {isReport && "□ "}데이터 출처
      </h2>
      <p className="text-sm leading-relaxed text-fg-muted">
        {isReport && "○ "}
        {summary.names.join(" · ")}
        {summary.latestFetchedAt && ` (조회일 ${formatDate(summary.latestFetchedAt)})`}
      </p>
    </section>
  );
}
