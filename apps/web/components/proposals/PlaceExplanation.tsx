"use client";

import { useState } from "react";
import { fetchJson } from "@/lib/fetchJson";
import { useAsync } from "@/lib/useAsync";
import { ErrorState } from "@/components/ui/States";
import { DATA_ATTRIBUTION } from "@/components/ui/DataAttribution";

export function PlaceExplanation({ proposalId, itemId }: { proposalId: string; itemId: string }) {
  const [opened, setOpened] = useState(false);
  return (
    <details className="w-full rounded-lg bg-background p-3 text-sm leading-7 text-fg-muted" onToggle={event => { if (event.currentTarget.open) setOpened(true); }}>
      <summary className="cursor-pointer font-semibold text-primary">장소 설명 · 선정 근거</summary>
      {opened && <ExplanationContent proposalId={proposalId} itemId={itemId} />}
    </details>
  );
}

function ExplanationContent({ proposalId, itemId }: { proposalId: string; itemId: string }) {
  const result = useAsync(() => fetchJson<{ description: string; reason: string; source: string; basis: string; original: string }>(
    `/api/proposals/${proposalId}/course/${itemId}/description`,
  ));
  if (result.status === "loading") return <p role="status" className="mt-3">장소 소개를 불러오고 있어요.</p>;
  if (result.status === "error") return <ErrorState message={result.error} onRetry={result.retry} />;
  return (
    <dl className="mt-3 space-y-3">
      <div><dt className="font-medium text-fg">장소 설명</dt><dd className="whitespace-pre-line">{result.data.description}</dd></div>
      <div><dt className="font-medium text-fg">사용 데이터</dt><dd>{result.data.source}</dd></div>
      <div><dt className="font-medium text-fg">기관 출처</dt><dd>{DATA_ATTRIBUTION}</dd></div>
      <div><dt className="font-medium text-fg">어떤 내용을 근거로 했나요?</dt><dd>{result.data.basis}</dd></div>
      {result.data.original && <div><dt className="sr-only">근거 원문</dt><dd><details className="border-l-2 border-line pl-3"><summary className="cursor-pointer text-primary">공식 소개 원문 보기</summary><p className="mt-2 whitespace-pre-line">{result.data.original}</p></details></dd></div>}
    </dl>
  );
}
