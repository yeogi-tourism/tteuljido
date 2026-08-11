"use client";

import { getDocument } from "@/lib/api/documents";
import { useAsync } from "@/lib/useAsync";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import type { DocumentType } from "@/types/proposalDetail";

/**
 * 기획서 / 1p 요약 / 개조식 보고서.
 * PDF 는 window.print() + @media print (서버 생성 없음, 4.3 결정).
 * 문서 하단 "확인 필요" 섹션은 고정 유지 (TTJ048).
 */
export function ProposalDocument({
  proposalId,
  type,
}: {
  proposalId: string;
  type: DocumentType;
}) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getDocument(proposalId, type),
  );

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
      {data.sections.map((section) => (
        <section key={section.heading} className="flex flex-col gap-2">
          <h2 className="text-base font-bold text-fg">□ {section.heading}</h2>
          <ul className="flex flex-col gap-2">
            {section.bullets.map((b) => (
              <li key={b.text} className="flex flex-col gap-1">
                <span className="text-md leading-relaxed text-fg">
                  ○ {b.text}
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

      <p className="border-t border-line pt-4 text-sm text-unverified">
        ※ 확인 필요: {data.unverified.join(", ")}
      </p>
    </article>
  );
}
