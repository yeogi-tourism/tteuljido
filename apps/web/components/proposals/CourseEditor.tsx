"use client";
import { PlaceExplanation } from "./PlaceExplanation";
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
import { formatDateTime } from "@/lib/format";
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
import type { CourseItem, ProposalDetail, ProposalValidation, ValidationWarning } from "@/types/proposalDetail";

const REQUEST_EXAMPLES = [
  "우천 대체 코스 추가",
  "숙박 제외",
  "무장애 장소로 교체",
  "점심을 향토음식으로",
];

/**
 * S6. 코스 편집 — 일정 수정 + 대화형 추가 요청 + 조건 재검증.
 *
 * 필수 조건 오류는 코스를 수정해야 해소된다. 정보성 안내는 확정을 막지 않는다.
 */
export function CourseEditor({
  proposalStatus,
  proposalId,
  regionCode,
  allowsEvening,
  totalDays,
  course,
  onProposalResult,
  onValidationResult,
  onBusyChange,
  validation,
  saveError,
  onOpenEvidence,
  onSaved,
  onManualSave,
}: {
  proposalStatus: ProposalDetail["status"];
  proposalId: string;
  regionCode: string;
  allowsEvening: boolean;
  totalDays: number;
  course: CourseItem[];
  onProposalResult: (proposal: ProposalDetail) => void;
  onValidationResult: (validation: ProposalValidation) => void;
  onBusyChange: (busy: boolean) => void;
  validation: ProposalValidation;
  saveError?: string | null;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
  onSaved: () => void;
  onManualSave: () => Promise<void>;
}) {
  const router = useRouter();
  const [request, setRequest] = useState("");
  const [requesting, setRequesting] = useState(false);
  /** 방금 추가·교체된 항목. 변경분만 눈에 띄게 한다 (TTJ042 diff) */
  const [changed, setChanged] = useState<string[]>([]);
  const [changeDetails, setChangeDetails] = useState<string[]>([]);
  const [draggedItemId, setDraggedItemId] = useState<string | null>(null);
  const [picker, setPicker] = useState<
    | { mode: "add"; day: number }
    | { mode: "replace"; item: CourseItem }
    | null
  >(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [validationOpen, setValidationOpen] = useState(false);
  const [confirming, setConfirming] = useState(false);
  /** 장소 추가 시 고른 시간대. null 이면 빈 슬롯 순서대로 자동 배정 */
  const [pickSlot, setPickSlot] = useState<CourseItem["slot"] | null>(null);
  /** 필수·고정 장소 제외 확인 대기 중인 항목 */
  const [removeTarget, setRemoveTarget] = useState<CourseItem | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirmVisibility, setConfirmVisibility] = useState<"private" | "public">("private");
  const [saving, setSaving] = useState(false);
  const [mutating, setMutating] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);
  /** 서버가 확정을 거부한 이유. 버튼 옆에 그대로 띄운다 */
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [history, setHistory] = useState<(HistoryEntry & { versionNo: number })[]>([]);
  const [confirmAcknowledged, setConfirmAcknowledged] = useState(false);

  const coverage = computeCoverage(course);

  const isHardWarning = (warning: ValidationWarning) =>
    warning.id.startsWith("condition-")
    || warning.id.startsWith("missing-required-")
    || warning.id === "missing-lodging";
  const open = validation.warnings;
  // 운영시간·요금·예약 같은 안내성 경고는 확정 창의 체크 한 번으로 모두 확인 처리한다.
  const softWarnings = open.filter((warning) => !isHardWarning(warning));
  const confirmBlocked = validation.conflicts.length > 0 || !validation.themeOk || open.some(isHardWarning);
  const confirmNeedsAck = softWarnings.length > 0;
  const canConfirm = true;
  const days = Array.from(new Set([
    ...Array.from({ length: totalDays }, (_, index) => index + 1),
    ...course.map((item) => item.day),
  ])).sort((a, b) => a - b);

  function showValidation(error: unknown) {
    if (error instanceof ApiError && error.validation) {
      onValidationResult(error.validation);
      setValidationOpen(true);
    }
  }

  async function submitConfirmation() {
    // 공개 범위를 선택한 모달에서 바로 확정하고 결과 화면으로 이동한다.
    setConfirming(true);
    onBusyChange(true);
    setConfirmError(null);
    try {
      const saved = await confirmProposal(proposalId, softWarnings.map((warning) => warning.id), confirmVisibility);
      onProposalResult(saved);
      if (saved.status !== "confirmed") throw new Error("서버에서 확정되지 않았습니다. 일정 검증 내용을 확인해 주세요.");
      setConfirmOpen(false);
      router.push(`/promo/${proposalId}?confirmed=1`);
    } catch (e) {
      if (e instanceof ApiError && e.validation) {
        onValidationResult(e.validation);
        // 필수 조건 문제면 확정 창을 닫고 사유를 보여준다. 확인만 빠진 경우는 확정 창에서 바로 체크한다.
        if (e.validation.conflicts.length > 0 || !e.validation.themeOk || e.validation.warnings.some(isHardWarning)) {
          setConfirmOpen(false);
          setValidationOpen(true);
        }
      }
      setConfirmError(
        e instanceof Error ? e.message : API_ERROR_MESSAGE.UPSTREAM_API_ERROR,
      );
    } finally {
      setConfirming(false);
      onBusyChange(false);
    }
  }

  async function apply(operation: CourseOperation) {
    onBusyChange(true);
    setMutating(true);
    setEditError(null);
    try {
      const result = await editProposalCourse(proposalId, operation);
      onProposalResult(result);
      setConfirmError(null);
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
      showValidation(error);
      setEditError(error instanceof ApiError ? error.message : API_ERROR_MESSAGE.UPSTREAM_API_ERROR);
    } finally {
      setMutating(false);
      onBusyChange(false);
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

  function dropOn(target: CourseItem) {
    if (!draggedItemId || draggedItemId === target.id) return;
    const dragged = course.find((item) => item.id === draggedItemId);
    if (!dragged || dragged.day !== target.day) return;
    void apply({ operation: "reorder", itemId: dragged.id, targetItemId: target.id });
    setDraggedItemId(null);
  }

  function supports(item: CourseItem, keyword: string, sourceKeyword: string) {
    return item.evidence.themeFit?.some((fit) => fit.theme === keyword && fit.ok === true)
      || item.evidence.sourceApi.includes(sourceKeyword)
      || item.evidence.reason?.includes(keyword) === true;
  }

  function remove(item: CourseItem) {
    if (item.isPinned) {
      setRemoveTarget(item);
      return;
    }
    void apply({
      operation: "remove",
      itemId: item.id,
      acknowledgePinnedRemoval: item.isPinned,
    });
  }

  const slots: CourseItem["slot"][] = allowsEvening
    ? ["오전", "오후", "저녁"]
    : ["오전", "오후"];
  /** 한 시간대에는 장소를 2곳까지 둘 수 있다 */
  const slotOpen = (day: number, slot: CourseItem["slot"]) =>
    course.filter((i) => i.day === day && i.slot === slot).length < 2;

  function pick(place: Place) {
    if (!picker) return;

    if (picker.mode === "replace") {
      void apply({ operation: "replace", itemId: picker.item.id, contentId: place.contentId });
      return;
    }

    const slot = pickSlot && slotOpen(picker.day, pickSlot)
      ? pickSlot
      : slots.find((candidate) => slotOpen(picker.day, candidate));
    if (!slot) {
      setEditError(`${picker.day}일차에는 장소를 더 추가할 수 없습니다.`);
      return;
    }
    void apply({ operation: "add", contentId: place.contentId, day: picker.day, slot });
  }

  /** 추가 요청 — 기존 항목은 유지하고 변경분만 표시한다 (TTJ042) */
  async function sendRequest() {
    onBusyChange(true);
    setRequesting(true);
    setEditError(null);
    try {
      const result = await applyAdditionalRequest(proposalId, request.trim());
      onProposalResult(result);
      setConfirmError(null);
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
      showValidation(error);
      setEditError(error instanceof ApiError ? error.message : API_ERROR_MESSAGE.UPSTREAM_API_ERROR);
    } finally {
      setRequesting(false);
      onBusyChange(false);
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
              open.length > 0 || !canConfirm
                ? "bg-warning-bg text-warning-text"
                : "bg-success-bg text-success"
            }`}
          >
            <ListChecksIcon size={14} aria-hidden />
            검증 {open.length + validation.conflicts.length + (validation.themeOk ? 0 : 1)}건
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
              setEditError(null);
            } catch (error) {
              showValidation(error);
              setEditError(error instanceof ApiError ? error.message : API_ERROR_MESSAGE.UPSTREAM_API_ERROR);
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
                at: formatDateTime(item.changedAt),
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
          title={canConfirm ? undefined : "일정 검증에서 필수 조건 오류를 확인하고 코스를 수정해 주세요"}
          onClick={async () => {
            if (proposalStatus === "confirmed") {
              router.push(`/promo/${proposalId}?confirmed=1`);
              return;
            }
            if (!confirmOpen) { setConfirmOpen(true); return; }
            await submitConfirmation();
          }}
        >
          {confirming ? "확정 중…" : proposalStatus === "confirmed" ? "확정 완료 · 홍보 콘텐츠" : "확정"}
        </Button>
      </div>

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
      {saveError && saveError !== editError && (
        <p role="alert" className="rounded-lg border border-danger/30 bg-danger-bg px-3 py-2 text-sm text-danger">
          {saveError}
        </p>
      )}

      <Modal open={confirmOpen} title="기획 확정" onClose={() => setConfirmOpen(false)}>
        <div className="flex flex-col gap-4">
          <p className="text-sm text-fg-muted">확정 후 조직원에게 공개할지 선택해 주세요.</p>
          <label className="flex items-center gap-2 text-sm"><input type="radio" checked={confirmVisibility === "private"} onChange={() => setConfirmVisibility("private")} /> 비공개</label>
          <label className="flex items-center gap-2 text-sm"><input type="radio" checked={confirmVisibility === "public"} onChange={() => setConfirmVisibility("public")} /> 공개</label>
          {confirmBlocked ? (
            <div role="alert" className="rounded-lg border border-danger/40 bg-danger-bg p-3 text-sm text-danger">
              <p>필수 조건을 충족하지 못해 확정할 수 없습니다. 일정 검증에서 사유를 확인하고 일정을 수정해 주세요.</p>
              <button
                type="button"
                onClick={() => { setConfirmOpen(false); setValidationOpen(true); }}
                className="mt-2 cursor-pointer text-xs font-medium underline underline-offset-2"
              >
                일정 검증 보기
              </button>
            </div>
          ) : confirmNeedsAck ? (
            <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-line bg-surface p-3 text-sm text-fg">
              <input
                type="checkbox"
                className="mt-0.5"
                checked={confirmAcknowledged}
                onChange={(event) => setConfirmAcknowledged(event.target.checked)}
              />
              <span>
                운영시간·요금·예약 등 확인이 필요한 항목 {softWarnings.length}건은 방문 전에 직접 확인해야 함을 이해했습니다.
                <button
                  type="button"
                  onClick={(event) => { event.preventDefault(); setConfirmOpen(false); setValidationOpen(true); }}
                  className="ml-1 cursor-pointer text-xs font-medium text-primary underline underline-offset-2"
                >
                  항목 보기
                </button>
              </span>
            </label>
          ) : null}
          {confirmError && <p role="alert" className="text-sm text-danger">{confirmError}</p>}
          <Button
            variant="primary"
            disabled={confirming || confirmBlocked || (confirmNeedsAck && !confirmAcknowledged)}
            onClick={() => void submitConfirmation()}
          >
            {confirming ? "확정 중…" : confirmVisibility === "public" ? "공개하고 확정" : "비공개로 확정"}
          </Button>
        </div>
      </Modal>

      <div className="grid gap-4 lg:grid-cols-[1.4fr_0.6fr]">
        <section className="flex flex-col gap-5">
          {days.map((day) => {
            const items = course.filter((i) => i.day === day);
            return (
              <div key={day} className="flex flex-col gap-2 rounded-xl border border-line bg-surface p-3 md:p-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-fg">{day}일차</h3>
                  <span className="text-xs text-fg-subtle">{items.length}개 장소 · 드래그하여 순서 변경</span>
                </div>
                <ul className="flex flex-col gap-2">
                  {items.map((item, idx) => (
                    <li
                      key={item.id}
                      draggable={!mutating}
                      onDragStart={() => setDraggedItemId(item.id)}
                      onDragEnd={() => setDraggedItemId(null)}
                      onDragOver={(event) => event.preventDefault()}
                      onDrop={() => dropOn(item)}
                      className={`flex flex-wrap items-center gap-2 rounded-lg border bg-surface px-3 py-2.5 transition-colors duration-200 ease-out ${
                        changed.includes(item.id)
                          ? "border-success/50 bg-success-bg"
                          : "border-line"
                      } ${draggedItemId === item.id ? "opacity-50" : ""}`}
                    >
                      <span
                        aria-label="드래그하여 순서 변경"
                        title="드래그하여 순서 변경"
                        className="cursor-grab select-none text-fg-subtle active:cursor-grabbing"
                      >
                        ⋮⋮
                      </span>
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
                      {supports(item, "반려동물", "반려동물") && (
                        <span className="rounded-full bg-orange-100 px-2 py-0.5 text-xs font-semibold text-orange-800">반려동물 동반 가능</span>
                      )}
                      {supports(item, "무장애", "무장애") && (
                        <span className="rounded-full bg-blue-100 px-2 py-0.5 text-xs font-semibold text-blue-800">장애인·이동약자</span>
                      )}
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
                      <PlaceExplanation key={`${item.id}-${item.day}-${item.slot}`} proposalId={proposalId} itemId={item.id} />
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
        {/* 클릭하면 입력창만 채운다. 전송은 사용자가 직접 눌러야 한다 */}
        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="가능한 추가 요청">
          <span className="mr-1 text-xs font-semibold text-fg-subtle">추천</span>
          {REQUEST_EXAMPLES.filter((text) =>
            text === "우천 대체 코스 추가" ||
            (text === "숙박 제외" && course.some((item) => item.category === "숙박")) ||
            text === "무장애 장소로 교체" ||
            course.length > 0 && text === "점심을 향토음식으로"
          ).map((text) => (
            <button
              key={text}
              type="button"
              onClick={() => setRequest(text)}
              className="inline-flex h-9 cursor-pointer items-center rounded-full border border-line-strong bg-surface px-3 text-xs font-medium text-fg-muted transition-colors duration-200 ease-out hover:border-primary hover:text-primary"
            >
              {text}
            </button>
          ))}
        </div>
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
        {editError && <p role="alert" className="rounded-md border border-danger/30 bg-danger-bg px-3 py-2 text-xs leading-relaxed text-danger">{editError}</p>}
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
        header={
          picker?.mode === "add" ? (
            <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="시간대">
              <span className="text-xs font-medium text-fg-muted">시간대</span>
              {slots.map((slot) => {
                const open = slotOpen(picker.day, slot);
                const on = pickSlot === slot;
                return (
                  <button
                    key={slot}
                    type="button"
                    disabled={!open}
                    aria-pressed={on}
                    onClick={() => setPickSlot(on ? null : slot)}
                    className={`inline-flex h-9 cursor-pointer items-center rounded-full border px-3 text-xs font-medium disabled:cursor-not-allowed disabled:opacity-40 ${
                      on
                        ? "border-primary bg-primary-subtle text-primary"
                        : "border-line-strong bg-surface text-fg-muted hover:border-primary"
                    }`}
                  >
                    {slot}
                  </button>
                );
              })}
              <span className="text-xs text-fg-subtle">선택하지 않으면 빈 시간대에 자동 배치됩니다</span>
            </div>
          ) : undefined
        }
        onPick={pick}
        onClose={() => {
          setPicker(null);
          setPickSlot(null);
        }}
      />

      <Modal
        open={removeTarget !== null}
        title="고정 장소 제외"
        onClose={() => setRemoveTarget(null)}
      >
        <p className="text-sm leading-relaxed text-fg-muted">
          {removeTarget?.placeName}은(는) 필수 또는 사용자 고정 장소입니다. 그래도 제외하시겠습니까?
        </p>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" size="sm" onClick={() => setRemoveTarget(null)}>
            취소
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              if (!removeTarget) return;
              const item = removeTarget;
              setRemoveTarget(null);
              void apply({
                operation: "remove",
                itemId: item.id,
                acknowledgePinnedRemoval: true,
              });
            }}
          >
            제외
          </Button>
        </div>
      </Modal>

      <Modal open={validationOpen} title="일정 검증" onClose={() => setValidationOpen(false)}>
        <div className="flex max-h-[65vh] flex-col gap-4 overflow-y-auto pr-1">
          {!validation.themeOk && <p role="alert" className="text-sm text-danger">필수 조건을 충족하지 못했습니다. 아래 사유를 확인하고 장소를 교체·추가하거나 일정을 수정해 주세요.</p>}
          {canConfirm && open.length === 0 && validation.conflicts.length === 0 && validation.themeOk ? (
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
                      {isHardWarning(w) ? (
                        <span className="text-xs text-fg-muted">필수 조건 — 일정 수정 필요</span>
                      ) : (
                        <span className="text-xs text-fg-muted">확정할 때 한 번에 확인합니다</span>
                      )}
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
          onBusyChange(true);
          void restoreProposalVersion(proposalId, entry.versionNo).then((saved) => {
            onProposalResult(saved);
            onSaved();
            setHistoryOpen(false);
            setConfirmError(null);
          }).catch((error) => {
            showValidation(error);
            setEditError(error instanceof ApiError ? error.message : API_ERROR_MESSAGE.UPSTREAM_API_ERROR);
          }).finally(() => onBusyChange(false));
        }}
        onClose={() => setHistoryOpen(false)}
      />
    </div>
  );
}
