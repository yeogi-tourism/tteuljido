"use client";

import { use, useRef, useState } from "react";
import Link from "next/link";
import { ArrowLeftIcon, InfoIcon, LockSimpleIcon } from "@phosphor-icons/react/dist/ssr";
import { getProposal, updateProposal } from "@/lib/api/proposals";
import { ApiError } from "@/lib/fetchJson";
import { PROPOSAL_STATUS_LABEL } from "@/types/proposals";
import { useAsync } from "@/lib/useAsync";
import { useAutosave } from "@/lib/useAutosave";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import { EvidenceModal } from "@/components/dashboard/EvidenceModal";
import { CandidateCompare } from "@/components/proposals/CandidateCompare";
import { CourseEditor } from "@/components/proposals/CourseEditor";
import { QualityCard } from "@/components/proposals/QualityCard";
import type { Evidence } from "@/types/evidence";
import type { ProposalDetail } from "@/types/proposalDetail";

/** S5(탭1) 후보 비교 · S6(탭2) 코스 편집 — 선택 완료 시에만 탭2 활성 */
export default function ProposalDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { status, data, error, slow, retry } = useAsync(() => getProposal(id));

  if (status === "loading")
    return (
      <Wrapper>
        <LoadingRegion slow={slow} label="기획 불러오는 중">
          <Skeleton className="h-64 w-full" />
        </LoadingRegion>
      </Wrapper>
    );

  if (status === "error")
    return (
      <Wrapper>
        <ErrorState message={error} onRetry={retry} />
      </Wrapper>
    );

  // 편집 상태를 응답 단위로 갈아끼운다 — 다른 기획을 열었을 때 상태가 섞이면 안 된다
  return <Workspace key={data.id} proposal={data} />;
}

function Workspace({ proposal: initialProposal }: { proposal: ProposalDetail }) {
  const [proposal, setProposal] = useState(initialProposal);
  const [tab, setTab] = useState<"compare" | "course">("compare");
  const { selectedCandidateId: selectedId, course, conditions, validation, candidates, conditionSummary } = proposal;
  const [evidence, setEvidence] = useState<{
    evidence: Evidence;
    subject: string;
  } | null>(null);
  const autosave = useAutosave();
  const saveQueue = useRef<Promise<void>>(Promise.resolve());
  const [saveError, setSaveError] = useState<string | null>(null);
  const [savePending, setSavePending] = useState(false);
  const [visibility, setVisibility] = useState<"private" | "public">(proposal.visibility ?? "private");

  function enqueueSave(patch: Parameters<typeof updateProposal>[1]): Promise<void> {
    setSavePending(true);
    saveQueue.current = saveQueue.current
      .catch(() => undefined)
      .then(async () => {
        setSaveError(null);
        const saved = await updateProposal(proposal.id, { saveMode: "edit", ...patch });
        setProposal(saved);
        autosave.markSaved();
      })
      .catch((error) => {
        setSaveError(error instanceof ApiError ? error.message : "저장에 실패했습니다. 다시 시도해 주세요.");
        if (error instanceof ApiError && error.validation) {
          setProposal((current) => ({ ...current, validation: error.validation! }));
        }
        throw error;
      })
      .finally(() => setSavePending(false));
    return saveQueue.current;
  }

  const openEvidence = (e: Evidence, subject: string) =>
    setEvidence({ evidence: e, subject });

  return (
    <Wrapper>
      <header className="rounded-2xl border border-line bg-surface p-4 md:p-5">
        <div className="flex flex-wrap items-start gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-primary-subtle px-2.5 py-1 text-xs font-semibold text-primary">{PROPOSAL_STATUS_LABEL[proposal.status]}</span>
              <span className="tabular text-xs text-fg-subtle" data-numeric>{proposal.docNo}</span>
              <span className="text-xs text-fg-subtle">{autosave.label}</span>
            </div>
            <h1 className="mt-3 text-xl font-bold tracking-tight text-fg md:text-2xl">{proposal.title}</h1>
            <p className="mt-1 text-sm text-fg-muted">후보를 고르고, 필요한 장소만 실제 관광 데이터로 다듬으세요.</p>
          </div>
          {saveError && <span role="alert" className="text-xs text-danger">{saveError}</span>}
        </div>

        <nav className="mt-5 flex w-fit rounded-lg bg-page p-1" aria-label="기획 단계">
          <Tab active={tab === "compare"} disabled={savePending} onClick={() => setTab("compare")}>
            후보 비교
          </Tab>
          <Tab
            active={tab === "course"}
            disabled={!selectedId || savePending}
            onClick={() => setTab("course")}
          >
            {!selectedId && <LockSimpleIcon size={13} aria-hidden />}
            코스 편집
          </Tab>
        </nav>
      </header>

      {conditionSummary && (
        <section aria-label="조건 적용 결과" className="rounded-xl border border-line bg-surface p-4 text-sm">
          <h2 className="font-semibold text-fg">조건 적용 결과</h2>
          <dl className="mt-3 grid gap-3 sm:grid-cols-3">
            <div><dt className="font-medium text-fg">적용 조건</dt><dd className="mt-1 text-fg-muted">{conditionSummary.applied.length ? conditionSummary.applied.join(" · ") : "없음"}</dd></div>
            <div><dt className="font-medium text-fg">완화 조건</dt><dd className="mt-1 text-fg-muted">{conditionSummary.relaxed.length ? conditionSummary.relaxed.join(" · ") : "없음"}</dd></div>
            <div><dt className="font-medium text-fg">조건으로 제외된 장소</dt><dd className="mt-1 text-fg-muted">{conditionSummary.excludedPlaceCount}곳</dd></div>
          </dl>
        </section>
      )}

      <QualityCard
        key={`${proposal.id}-${selectedId ?? "none"}-${course.length}`}
        proposalId={proposal.id}
      />

      {proposal.fallbackMessage && (
        <p
          className="flex items-start gap-2 rounded-lg border border-warning/40 bg-warning-bg px-3 py-2.5 text-sm text-warning-text"
          role="status"
        >
          <InfoIcon size={16} weight="fill" aria-hidden className="mt-0.5 shrink-0" />
          <span>{proposal.fallbackMessage}</span>
        </p>
      )}

      <div inert={savePending} aria-busy={savePending}>
      {tab === "compare" ? (
        <CandidateCompare
          candidates={candidates}
          selectedId={selectedId}
          onSelect={(candId) => {
            if (savePending) return;
            if (candId === selectedId) { setTab("course"); return; }
            const selected = candidates.find((candidate) => candidate.id === candId);
            void enqueueSave({
              selectedCandidateId: candId,
              course: selected?.preview,
              status: "selected",
              summary: "후보 선택",
            }).then(() => setTab("course")).catch(() => undefined);
          }}
          onOpenEvidence={openEvidence}
        />
      ) : (
        <div className="flex flex-col gap-5">
          <section className="rounded-xl border border-line bg-surface p-4">
            <p className="text-sm font-semibold text-fg">기획 공개 범위</p>
            <div className="mt-2 flex gap-4 text-sm">
              <label><input type="radio" checked={visibility === "private"} onChange={() => { setVisibility("private"); void enqueueSave({ visibility: "private", summary: "기획 비공개 설정" }); }} /> 비공개</label>
              <label><input type="radio" checked={visibility === "public"} onChange={() => { setVisibility("public"); void enqueueSave({ visibility: "public", summary: "기획 공개 설정" }); }} /> 공개</label>
            </div>
            <p className="mt-1 text-xs text-fg-subtle">비공개가 기본이며, 공개하면 같은 조직의 조직원에게 보입니다.</p>
          </section>
          <CourseEditor
          proposalId={proposal.id}
          regionCode={conditions.ldongCode}
          allowsEvening={conditions.nights > 0}
          totalDays={conditions.days}
          course={course}
          onProposalResult={setProposal}
          onBusyChange={setSavePending}
          onValidationResult={(next) => setProposal((current) => ({ ...current, validation: next }))}
          validation={validation}
          onOpenEvidence={openEvidence}
          onSaved={autosave.markSaved}
          onManualSave={() =>
            enqueueSave({
              course,
              status: "editing",
              saveMode: "manual",
              summary: "수동 저장",
            })
          }
          />
        </div>
      )}
      </div>

      <EvidenceModal
        evidence={evidence?.evidence ?? null}
        subject={evidence?.subject}
        onClose={() => setEvidence(null)}
      />
    </Wrapper>
  );
}

function Wrapper({ children }: { children: React.ReactNode }) {
  return (
    <div className="mx-auto flex max-w-[1200px] flex-col gap-5 px-4 py-6 md:px-6">
      <Link
        href="/dashboard"
        className="inline-flex h-9 w-fit items-center gap-1 rounded-md px-2 text-sm text-fg-muted hover:bg-unverified-bg hover:text-fg"
      >
        <ArrowLeftIcon size={16} aria-hidden />
        트렌드 레이더
      </Link>
      {children}
    </div>
  );
}

function Tab({
  active,
  disabled,
  onClick,
  children,
}: {
  active: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-current={active ? "page" : undefined}
      title={disabled ? "후보를 먼저 선택하세요" : undefined}
        className={`inline-flex h-10 cursor-pointer items-center gap-1.5 rounded-md px-3 text-sm font-medium transition-colors duration-200 ease-out disabled:cursor-not-allowed disabled:opacity-45 ${
          active
          ? "bg-surface text-primary shadow-sm"
          : "text-fg-muted hover:text-fg"
      }`}
    >
      {children}
    </button>
  );
}
