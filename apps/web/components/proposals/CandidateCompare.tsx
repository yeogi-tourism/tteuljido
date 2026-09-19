"use client";

import { CheckCircleIcon, CaretRightIcon } from "@phosphor-icons/react/dist/ssr";
import { Button } from "@/components/ui/Button";
import { EvidenceBadge } from "@/components/ui/EvidenceBadge";
import { UnverifiedTag } from "@/components/ui/EvidenceBadge";
import type { Evidence } from "@/types/evidence";
import type { Candidate } from "@/types/proposalDetail";

/** S5 후보 비교 — 표보다 빠르게 선택할 수 있는 카드형 비교 화면. */
export function CandidateCompare({
  candidates,
  selectedId,
  onSelect,
  onOpenEvidence,
}: {
  candidates: Candidate[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
}) {
  const supports = (item: Candidate["preview"][number], keyword: string, sourceKeyword: string) =>
    item.evidence.themeFit?.some((fit) => fit.theme === keyword && fit.ok === true)
      || item.evidence.sourceApi.includes(sourceKeyword)
      || item.evidence.reason?.includes(keyword) === true;

  const selected = candidates.find((candidate) => candidate.id === selectedId);
  const preview = selected ?? candidates.find((candidate) => candidate.recommended) ?? candidates[0];

  return (
    <div className="flex flex-col gap-6">
      <section className="rounded-2xl border border-line bg-surface p-4 md:p-5">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
          <div>
            <p className="text-xs font-medium text-primary">01 · 상품 방향 선택</p>
            <h2 className="mt-1 text-lg font-semibold tracking-tight text-fg">어떤 여행 흐름이 더 맞나요?</h2>
          </div>
          <p className="text-xs text-fg-subtle">선택 후 코스 편집에서 장소를 바꿀 수 있어요.</p>
        </div>

        <div className="grid gap-3 lg:grid-cols-3">
          {candidates.map((candidate, index) => {
            const active = selectedId === candidate.id;
            return (
              <article
                key={candidate.id}
                className={`flex min-h-56 flex-col rounded-xl border p-4 transition-colors ${
                  active ? "border-primary bg-primary-subtle" : "border-line bg-surface hover:border-primary/50"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="tabular text-xs font-semibold text-fg-subtle" data-numeric>
                    0{index + 1}
                  </span>
                  {candidate.recommended && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-success-bg px-2 py-1 text-xs font-semibold text-success">
                      <CheckCircleIcon size={13} weight="fill" aria-hidden /> 데이터 추천
                    </span>
                  )}
                </div>
                <h3 className="mt-4 text-base font-semibold text-fg">{candidate.label}</h3>
                <p className="mt-2 min-h-10 text-sm leading-relaxed text-fg-muted">{candidate.concept}</p>
                <dl className="mt-5 grid grid-cols-2 gap-2 border-t border-line pt-3">
                  <div>
                    <dt className="text-xs text-fg-subtle">장소</dt>
                    <dd className="mt-0.5 text-sm font-semibold text-fg">{candidate.placeCount}곳</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-fg-subtle">근거 충족도</dt>
                    <dd className="mt-0.5 text-sm font-semibold text-fg">{candidate.dataCoverage}%</dd>
                  </div>
                </dl>
                <Button
                  size="sm"
                  variant={active ? "primary" : "secondary"}
                  className="mt-auto w-full"
                  onClick={() => onSelect(candidate.id)}
                >
                  {active ? "선택됨" : "이 안으로 편집하기"}
                  {!active && <CaretRightIcon size={14} aria-hidden />}
                </Button>
              </article>
            );
          })}
        </div>
      </section>

      {preview && (
        <section className="rounded-2xl border border-line bg-surface p-4 md:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs font-medium text-primary">02 · 일정 미리보기</p>
              <h2 className="mt-1 text-base font-semibold text-fg">{preview.label}</h2>
            </div>
            {!selectedId && <span className="text-xs text-fg-subtle">추천안을 미리 보고 있어요</span>}
          </div>
          <ul className="mt-4 grid gap-2 md:grid-cols-2 xl:grid-cols-3">
            {preview.preview.map((item) => (
              <li key={item.id} className="flex items-center gap-3 rounded-lg bg-page px-3 py-3">
                <span className="flex size-9 shrink-0 flex-col items-center justify-center rounded-md bg-surface text-xs font-semibold text-primary shadow-sm">
                  <span>{item.day}일</span>
                  <span className="text-[10px] text-fg-muted">{item.slot}</span>
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium text-fg">{item.placeName}</span>
                  <span className="text-xs text-fg-subtle">{item.category}</span>
                  <span className="mt-1 flex flex-wrap gap-1">
                    {supports(item, "반려동물", "반려동물") && (
                      <span className="rounded-full bg-orange-100 px-1.5 py-0.5 text-[10px] font-semibold text-orange-800">반려동물 동반 가능</span>
                    )}
                    {supports(item, "무장애", "무장애") && (
                      <span className="rounded-full bg-blue-100 px-1.5 py-0.5 text-[10px] font-semibold text-blue-800">장애인·이동약자</span>
                    )}
                    {item.unverified.length > 0 && <UnverifiedTag />}
                  </span>
                </span>
                <EvidenceBadge evidence={item.evidence} onOpen={(e) => onOpenEvidence(e, item.placeName)} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
