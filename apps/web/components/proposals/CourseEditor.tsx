"use client";
import { activityLabel } from "@/lib/coursePresentation";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowDownIcon,
  ArrowUpIcon,
  ArrowsClockwiseIcon,
  ListChecksIcon,
  PaperPlaneRightIcon,
  PlusIcon,
  TrashIcon,
} from "@phosphor-icons/react/dist/ssr";
import type { Place } from "@/lib/api/places";
import { computeCoverage } from "@/lib/evidenceCoverage";
import {
  applyAdditionalRequest,
  confirmProposal,
  editProposalCourse,
  getProposalHistory,
  restoreProposalVersion,
  type CourseOperation,
} from "@/lib/api/proposals";
import { ApiError, API_ERROR_MESSAGE } from "@/lib/fetchJson";
import { Button } from "@/components/ui/Button";
import { EvidenceBadge } from "@/components/ui/EvidenceBadge";
import { EvidenceCoverageCard } from "@/components/documents/EvidenceCoverageCard";
import { Modal } from "@/components/ui/Modal";
import { HistoryModal, type HistoryEntry } from "./HistoryModal";
import { PlacePickerModal } from "./PlacePickerModal";
import type { Evidence } from "@/types/evidence";
import type { Conditions, CourseItem, ValidationWarning } from "@/types/proposalDetail";

/**
 * S6. 코스 편집 — 일정 수정 + 대화형 추가 요청 + 조건 재검증.
 *
 * 확정 차단은 하드 룰 (TTJ047): 미확인 경고가 남아 있으면 [확정] disabled.
 * 각 경고를 [확인함] 체크해야 활성된다.
 *
 * 지금은 변경이 화면 상태에만 남는다. 백엔드가 붙으면 각 조작이
 * PATCH /{id}/course 의 reorder/replace/add/remove 로 나가야 한다 (TTJ044~046).
 */
export function CourseEditor({
  proposalId,
  regionCode,
  allowsEvening,
  course,
  onCourseResult,
  validation,
  onOpenEvidence,
  onSaved,
  onManualSave,
}: {
  proposalId: string;
  regionCode: string;
  allowsEvening: boolean;
  course: CourseItem[];
  onCourseResult: (
    next: CourseItem[],
    validation: { themeOk: boolean; conflicts: string[]; warnings: ValidationWarning[] },
    conditions?: Conditions,
  ) => void;
  validation: { themeOk: boolean; conflicts: string[]; warnings: ValidationWarning[] };
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
  onSaved: () => void;
  onManualSave: () => Promise<void>;
}) {
  const router = useRouter();
  const [ack, setAck] = useState<string[]>([]);
  const [request, setRequest] = useState("");
  const [requesting, setRequesting] = useState(false);
  /** 방금 추가·교체된 항목. 변경분만 눈에 띄게 한다 (TTJ042 diff) */
  const [changed, setChanged] = useState<string[]>([]);
  const [changeDetails, setChangeDetails] = useState<string[]>([]);
  const [picker, setPicker] = useState<
    | { mode: "add"; day: number }
    | { mode: "replace"; item: CourseItem }
    | null
  >(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [validationOpen, setValidationOpen] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [saving, setSaving] = useState(false);
  const [mutating, setMutating] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);
  /** 서버가 확정을 거부한 이유. 버튼 옆에 그대로 띄운다 */
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [history, setHistory] = useState<(HistoryEntry & { versionNo: number })[]>([]);

  const coverage = computeCoverage(course);

  /**
   * 경고가 가리키는 장소가 코스에서 빠졌으면(교체·제외) 그 경고는 해소된 것으로 본다.
   * 실제 재검증은 백엔드가 PATCH 응답으로 돌려줘야 한다 — 지금은 화면에서만 판정한다.
   */
  const resolved = (w: ValidationWarning) =>
    Boolean(w.placeName) && !course.some((i) => i.placeName === w.placeName);

  // 운영시간·요금·예약 여부는 여행 전 확인할 안내사항이지, 상품 확정을
  // 막을 사유는 아니다. 조건 미충족/숙박 누락 같은 실제 조건 경고만 확인한다.
  const open = validation.warnings.filter(
    (w) => (w.id.startsWith("condition-") || w.id === "missing-lodging") && !resolved(w),
  );
  const canConfirm = validation.themeOk && validation.conflicts.length === 0
    && open.every((w) => ack.includes(w.id));
  const days = Array.from(new Set(course.map((i) => i.day))).sort();

  async function apply(operation: CourseOperation) {
    setMutating(true);
    setEditError(null);
    try {
      const result = await editProposalCourse(proposalId, operation);
      onCourseResult(result.course, result.validation);
      const beforeById = new Map(course.map((item) => [item.id, item]));
      const changedItems = result.course.filter((item, index) => {
        const before = beforeById.get(item.id);
        return !before || before.day !== item.day || before.slot !== item.slot
          || before.contentId !== item.contentId
          || course.findIndex((candidate) => candidate.id === item.id) !== index;
      });
      setChanged(changedItems.map((item) => item.id));
      if (operation.operation === "remove") {
        setChangeDetails([`${beforeById.get(operation.itemId)?.placeName ?? "장소"} 제외`]);
      } else if (operation.operation === "replace") {
        const before = beforeById.get(operation.itemId);
        const after = changedItems.find((item) => item.contentId === operation.contentId);
        setChangeDetails([`${before?.placeName ?? "장소"} → ${after?.placeName ?? "새 장소"}`]);
      } else if (operation.operation === "add") {
        const after = changedItems.find((item) => item.contentId === operation.contentId);
        setChangeDetails([`${after?.placeName ?? "장소"} 추가`]);
      } else {
        setChangeDetails(changedItems.map((item) => `${item.placeName} 순서 변경`));
      }
      onSaved();
    } catch (error) {
      setEditError(error instanceof ApiError ? error.message : API_ERROR_MESSAGE.UPSTREAM_API_ERROR);
    } finally {
      setMutating(false);
    }
  }

  function move(item: CourseItem, dir: -1 | 1) {
    const sameDay = course.filter((i) => i.day === item.day);
    const idx = sameDay.findIndex((i) => i.id === item.id);
    const target = idx + dir;
    if (target < 0 || target >= sameDay.length) return;

    void apply(
      { operation: "reorder", itemId: item.id, targetItemId: sameDay[target].id },
    );
  }

  function remove(item: CourseItem) {
    const acknowledged = !item.isPinned || window.confirm(
      `${item.placeName}은(는) 필수 또는 사용자 고정 장소입니다. 그래도 제외할까요?`,
    );
    if (!acknowledged) return;
    void apply({
      operation: "remove",
      itemId: item.id,
      acknowledgePinnedRemoval: item.isPinned,
    });
  }

  function pick(place: Place) {
    if (!picker) return;

    if (picker.mode === "replace") {
      void apply({ operation: "replace", itemId: picker.item.id, contentId: place.contentId });
      return;
    }

    const slots: CourseItem["slot"][] = allowsEvening
      ? ["오전", "오후", "저녁"]
      : ["오전", "오후"];
    const slot = slots.find(
      (candidate) => course.filter((i) => i.day === picker.day && i.slot === candidate).length < 2,
    );
    if (!slot) {
      setEditError(`${picker.day}일차에는 장소를 더 추가할 수 없습니다.`);
      return;
    }
    void apply({ operation: "add", contentId: place.contentId, day: picker.day, slot });
  }

  /** 추가 요청 — 기존 항목은 유지하고 변경분만 표시한다 (TTJ042) */
  async function sendRequest() {
    setRequesting(true);
    setEditError(null);
    try {
      const result = await applyAdditionalRequest(proposalId, request.trim());
      onCourseResult(result.course, result.validation, result.conditions);
      const beforeBySlot = new Map(course.map((item) => [`${item.day}-${item.slot}`, item]));
      const changedItems = result.course.filter((item) => {
        const before = beforeBySlot.get(`${item.day}-${item.slot}`);
        return !before || before.contentId !== item.contentId;
      });
      const removed = course.filter((item) => !result.course.some((next) => next.contentId === item.contentId));
      setChanged(changedItems.map((item) => item.id));
      setChangeDetails([
        ...removed.map((item) => `${item.placeName} 제외`),
        ...changedItems.map((item) => {
          const before = beforeBySlot.get(`${item.day}-${item.slot}`);
          return before ? `${before.placeName} → ${item.placeName}` : `${item.placeName} 추가`;
        }),
      ]);
      setRequest("");
      onSaved();
    } catch (error) {
      setEditError(error instanceof ApiError ? error.message : API_ERROR_MESSAGE.UPSTREAM_API_ERROR);
    } finally {
      setRequesting(false);
    }
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface p-3">
        <div className="mr-auto flex items-center gap-2">
          <span className="text-sm font-semibold text-fg">일정 편집</span>
          <button
            type="button"
            onClick={() => setValidationOpen(true)}
            className={`inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-md px-2.5 text-xs font-medium ${
              open.length > 0 || validation.conflicts.length > 0
                ? "bg-warning-bg text-warning-text"
                : "bg-success-bg text-success"
            }`}
          >
            <ListChecksIcon size={14} aria-hidden />
            검증 {open.length + validation.conflicts.length}건
          </button>
        </div>
        {changeDetails.length > 0 && (
          <span className="rounded-full bg-success-bg px-2.5 py-1 text-xs font-medium text-success">
            변경분 {changeDetails.length}건 반영됨
          </span>
        )}
        <Button
          variant="secondary"
          size="sm"
          disabled={saving}
          onClick={async () => {
            setSaving(true);
            try {
              await onManualSave();
            } finally {
              setSaving(false);
            }
          }}
        >
          {saving ? "저장 중…" : "저장"}
        </Button>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => {
            void getProposalHistory(proposalId).then((items) => {
              setHistory(items.map((item) => ({
                id: item.id,
                versionNo: item.versionNo,
                at: new Date(item.changedAt).toLocaleString("ko-KR"),
                summary: `${item.summary} · ${item.changedBy}`,
              })));
              setHistoryOpen(true);
            });
          }}
        >
          이력
        </Button>
        <Button
          variant="primary"
          size="sm"
          disabled={!canConfirm || confirming}
          title={canConfirm ? undefined : "남은 경고를 확인해야 확정할 수 있습니다"}
          onClick={async () => {
            // 확정 = 결과물 생성 단계로 넘어가는 것. 마지막 단계다 (기획서 5.1)
            // 서버가 경고를 다시 검증하므로(TTJ047), 성공한 뒤에만 이동한다.
            setConfirming(true);
            setConfirmError(null);
            try {
              await confirmProposal(proposalId, ack);
              router.push(`/promo/${proposalId}?confirmed=1`);
            } catch (e) {
              setConfirmError(
                e instanceof ApiError ? e.message : API_ERROR_MESSAGE.UPSTREAM_API_ERROR,
              );
              setConfirming(false);
            }
          }}
        >
          {confirming ? "확정 중…" : "확정"}
        </Button>
      </div>

      {editError && <p role="alert" className="text-sm text-danger">{editError}</p>}
      {changeDetails.length > 0 && (
        <ul className="rounded-lg border border-success/30 bg-success-bg px-4 py-2 text-xs text-success">
          {changeDetails.map((detail) => <li key={detail}>변경: {detail}</li>)}
        </ul>
      )}
      {confirmError && (
        <p role="alert" className="text-sm text-danger">
          {confirmError}
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-[1.4fr_0.6fr]">
        <section className="flex flex-col gap-5">
          {days.map((day) => {
            const items = course.filter((i) => i.day === day);
            return (
              <div key={day} className="flex flex-col gap-2 rounded-xl border border-line bg-surface p-3 md:p-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-fg">{day}일차</h3>
                  <span className="text-xs text-fg-subtle">{items.length}개 장소</span>
                </div>
                <ul className="flex flex-col gap-2">
                  {items.map((item, idx) => (
                    <li
                      key={item.id}
                      className={`flex flex-wrap items-center gap-2 rounded-lg border bg-surface px-3 py-2.5 transition-colors duration-200 ease-out ${
                        changed.includes(item.id)
                          ? "border-success/50 bg-success-bg"
                          : "border-line"
                      }`}
                    >
                      <span className="flex flex-col">
                        <button
                          type="button"
                          onClick={() => move(item, -1)}
                          disabled={idx === 0 || mutating}
                          aria-label={`${item.placeName} 앞으로 이동`}
                          className="cursor-pointer text-fg-subtle hover:text-fg disabled:cursor-not-allowed disabled:opacity-30"
                        >
                          <ArrowUpIcon size={13} aria-hidden />
                        </button>
                        <button
                          type="button"
                          onClick={() => move(item, 1)}
                          disabled={idx === items.length - 1 || mutating}
                          aria-label={`${item.placeName} 뒤로 이동`}
                          className="cursor-pointer text-fg-subtle hover:text-fg disabled:cursor-not-allowed disabled:opacity-30"
                        >
                          <ArrowDownIcon size={13} aria-hidden />
                        </button>
                      </span>

                      <span className="w-10 text-xs font-medium text-fg-muted">
                        {item.slot}
                      </span>
                      <span className="text-sm font-semibold text-fg">
                        {item.placeName}
                      </span>
                      <span className="activity-tag" data-kind={activityLabel(item)}>
                        {activityLabel(item)}
                      </span>
                      {item.isPinned && (
                        <span className="rounded-full bg-primary-subtle px-2 py-0.5 text-xs text-primary">
                          고정
                        </span>
                      )}
                      <EvidenceBadge
                        evidence={item.evidence}
                        onOpen={(e) => onOpenEvidence(e, item.placeName)}
                      />
                      <span className="ml-auto flex items-center gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={mutating}
                          onClick={() => setPicker({ mode: "replace", item })}
                        >
                          <ArrowsClockwiseIcon size={14} aria-hidden />
                          교체
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={mutating}
                          aria-label={`${item.placeName} 제외`}
                          onClick={() => remove(item)}
                        >
                          <TrashIcon size={14} aria-hidden />
                        </Button>
                      </span>
                      <div className="w-full rounded-lg bg-background p-3 text-sm leading-7 text-fg-muted"><span className="mr-2 font-semibold text-primary">장소 설명 · 선정 근거</span>{item.evidence.reason || "선정 이유가 제공되지 않았습니다. 근거 상세에서 장소 정보를 확인해 주세요."}</div>
                    </li>
                  ))}
                </ul>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={mutating}
                  className="w-fit"
                  onClick={() => setPicker({ mode: "add", day })}
                >
                  <PlusIcon size={14} aria-hidden />
                  장소 추가
                </Button>
              </div>
            );
          })}
        </section>

        <div className="flex flex-col gap-3 lg:sticky lg:top-4 lg:self-start">
          <EvidenceCoverageCard coverage={coverage} />
          <p className="px-1 text-xs leading-relaxed text-fg-subtle">
            출처와 검증 상세는 필요한 순간에만 열어 확인할 수 있습니다.
          </p>
        </div>
      </div>

      <section className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-4">
        <label htmlFor="additional" className="text-sm font-medium text-fg">
          추가 요청
        </label>
        <div className="flex flex-wrap gap-2">
          <input
            id="additional"
            value={request}
            onChange={(e) => setRequest(e.target.value)}
            placeholder="우천 대체 코스 추가해줘"
            className="h-11 min-w-0 flex-1 rounded-md border border-line-strong bg-surface px-3 text-sm text-fg outline-none placeholder:text-fg-subtle focus:border-primary"
          />
          <Button
            variant="primary"
            disabled={!request.trim()}
            loading={requesting}
            onClick={sendRequest}
          >
            <PaperPlaneRightIcon size={16} aria-hidden />
            요청
          </Button>
        </div>
        <p className="text-xs text-fg-subtle">
          기존 확정 항목은 유지되고 변경분만 표시됩니다 (TTJ042).
        </p>
      </section>

      <PlacePickerModal
        open={picker !== null}
        title={
          picker?.mode === "replace"
            ? `${picker.item.placeName} 교체`
            : "장소 추가"
        }
        mode={picker?.mode === "replace" ? "alternatives" : "search"}
        proposalId={proposalId}
        itemId={picker?.mode === "replace" ? picker.item.id : undefined}
        regionCode={regionCode}
        excludeContentIds={course.map((item) => item.contentId)}
        category={picker?.mode === "replace" ? picker.item.category : undefined}
        excludeName={picker?.mode === "replace" ? picker.item.placeName : undefined}
        onPick={pick}
        onClose={() => setPicker(null)}
      />

      <Modal open={validationOpen} title="일정 검증" onClose={() => setValidationOpen(false)}>
        <div className="flex max-h-[65vh] flex-col gap-4 overflow-y-auto pr-1">
          {validation.conflicts.length === 0 && open.length === 0 ? (
            <p className="rounded-lg bg-success-bg px-3 py-2.5 text-sm text-success">
              현재 코스에서 확인이 필요한 충돌이 없습니다.
            </p>
          ) : (
            <>
              {validation.conflicts.length > 0 && (
                <div role="alert" className="rounded-lg border border-danger/40 bg-danger-bg p-3 text-sm text-danger">
                  <p className="font-semibold">일정 충돌</p>
                  <ul className="mt-1 list-disc pl-5">
                    {validation.conflicts.map((conflict) => <li key={conflict}>{conflict}</li>)}
                  </ul>
                </div>
              )}
              <ul className="flex flex-col gap-3">
                {open.map((w) => (
                  <li key={w.id} className="rounded-lg border border-line p-3 text-sm">
                    <p className="text-fg">{w.message}</p>
                    <div className="mt-2 flex flex-wrap items-center gap-3">
                      {w.alternatives > 0 && (
                        <button
                          type="button"
                          onClick={() => {
                            const target = course.find((i) => i.placeName === w.placeName);
                            if (target) {
                              setPicker({ mode: "replace", item: target });
                              setValidationOpen(false);
                            }
                          }}
                          className="cursor-pointer text-xs font-medium text-primary underline underline-offset-2"
                        >
                          대체 후보 {w.alternatives}곳 보기
                        </button>
                      )}
                      <label className="flex cursor-pointer items-center gap-2 text-xs text-fg-muted">
                        <input
                          type="checkbox"
                          checked={ack.includes(w.id)}
                          onChange={(e) => setAck((prev) => e.target.checked ? [...prev, w.id] : prev.filter((id) => id !== w.id))}
                          className="size-4 cursor-pointer accent-[var(--tj-primary)]"
                        />
                        확인함
                      </label>
                    </div>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      </Modal>

      <HistoryModal
        open={historyOpen}
        entries={history}
        onRestore={(id) => {
          const entry = history.find((h) => h.id === id);
          if (!entry) return;
          void restoreProposalVersion(proposalId, entry.versionNo).then(() => {
            onSaved();
            window.location.reload();
          });
        }}
        onClose={() => setHistoryOpen(false)}
      />
    </div>
  );
}


