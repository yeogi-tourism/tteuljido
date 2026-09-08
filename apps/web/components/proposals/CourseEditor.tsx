"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowDownIcon,
  ArrowUpIcon,
  ArrowsClockwiseIcon,
  PaperPlaneRightIcon,
  PlusIcon,
  TrashIcon,
  WarningIcon,
} from "@phosphor-icons/react/dist/ssr";
import type { Place } from "@/lib/api/places";
import { computeCoverage } from "@/lib/evidenceCoverage";
import { confirmProposal, getProposalHistory, restoreProposalVersion } from "@/lib/api/proposals";
import { ApiError, API_ERROR_MESSAGE } from "@/lib/fetchJson";
import { Button } from "@/components/ui/Button";
import { EvidenceBadge, UnverifiedTag } from "@/components/ui/EvidenceBadge";
import { EvidenceCoverageCard } from "@/components/documents/EvidenceCoverageCard";
import { HistoryModal, type HistoryEntry } from "./HistoryModal";
import { PlacePickerModal } from "./PlacePickerModal";
import type { Evidence } from "@/types/evidence";
import type { CourseItem, ValidationWarning } from "@/types/proposalDetail";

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
  course,
  onCourseChange,
  validation,
  onOpenEvidence,
  onSaved,
  onManualSave,
}: {
  proposalId: string;
  course: CourseItem[];
  onCourseChange: (next: CourseItem[], summary: string) => void;
  validation: { themeOk: boolean; warnings: ValidationWarning[] };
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
  const [picker, setPicker] = useState<
    | { mode: "add"; day: number }
    | { mode: "replace"; item: CourseItem }
    | null
  >(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [saving, setSaving] = useState(false);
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

  const open = validation.warnings.filter((w) => !resolved(w));
  const canConfirm = open.every((w) => ack.includes(w.id));
  const days = Array.from(new Set(course.map((i) => i.day))).sort();

  function apply(next: CourseItem[], summary: string, touched: string[] = []) {
    onCourseChange(next, summary);
    setChanged(touched);
  }

  function move(item: CourseItem, dir: -1 | 1) {
    const sameDay = course.filter((i) => i.day === item.day);
    const idx = sameDay.findIndex((i) => i.id === item.id);
    const target = idx + dir;
    if (target < 0 || target >= sameDay.length) return;

    const reordered = [...sameDay];
    [reordered[idx], reordered[target]] = [reordered[target], reordered[idx]];
    // 슬롯(오전/오후/저녁)은 자리에 붙어 있으므로 순서와 함께 교환한다
    const slots = sameDay.map((i) => i.slot);
    const withSlots = reordered.map((i, n) => ({ ...i, slot: slots[n] }));

    apply(
      course.map((i) =>
        i.day === item.day ? withSlots[sameDay.findIndex((s) => s.id === i.id)] : i,
      ),
      `${item.placeName} 순서 변경`,
      [item.id],
    );
  }

  function remove(item: CourseItem) {
    apply(
      course.filter((i) => i.id !== item.id),
      `${item.placeName} 제외`,
    );
  }

  function pick(place: Place) {
    if (!picker) return;

    if (picker.mode === "replace") {
      const next = course.map((i) =>
        i.id === picker.item.id
          ? {
              ...i,
              id: `${i.day}-${i.slot}-${place.name}`,
              contentId: place.contentId,
              placeName: place.name,
              category: place.category,
              evidence: place.evidence,
              evidenceIds: [place.evidence.evidenceId],
              unverified: place.unverified,
            }
          : i,
      );
      apply(next, `${picker.item.placeName} → ${place.name} 교체`, [
        `${picker.item.day}-${picker.item.slot}-${place.name}`,
      ]);
      return;
    }

    const dayItems = course.filter((i) => i.day === picker.day);
    const slot: CourseItem["slot"] =
      dayItems.length === 0 ? "오전" : dayItems.length === 1 ? "오후" : "저녁";
    const added: CourseItem = {
      id: `${picker.day}-${slot}-${place.name}`,
      day: picker.day,
      slot,
      contentId: place.contentId,
      placeName: place.name,
      category: place.category,
      evidence: place.evidence,
      evidenceIds: [place.evidence.evidenceId],
      unverified: place.unverified,
    };
    apply([...course, added], `${place.name} 추가`, [added.id]);
  }

  /** 추가 요청 — 기존 항목은 유지하고 변경분만 표시한다 (TTJ042) */
  async function sendRequest() {
    setRequesting(true);
    await new Promise((r) => setTimeout(r, 1200));

    const lastDay = Math.max(...course.map((i) => i.day), 1);
    const extras = ([
      {
        id: `${lastDay}-저녁-국립춘천박물관`,
        day: lastDay,
        slot: "저녁" as const,
        contentId: "12510",
        placeName: "국립춘천박물관",
        category: "문화시설",
        evidence: {
          evidenceId: "ev-place-12510",
          sourceApi: "국문 관광정보",
          fetchedAt: "2026-08-06T09:00:00+09:00",
        },
        evidenceIds: ["ev-place-12510"],
        unverified: [],
      },
      {
        id: `${lastDay}-오후-춘천 실내빙상장`,
        day: lastDay,
        slot: "오후" as const,
        contentId: "12509",
        placeName: "춘천 실내빙상장",
        category: "레포츠",
        evidence: {
          evidenceId: "ev-place-12509",
          sourceApi: "국문 관광정보",
          fetchedAt: "2026-08-06T09:00:00+09:00",
          note: "운영시간 미확인",
        },
        evidenceIds: ["ev-place-12509"],
        unverified: ["운영시간"],
      },
    ] satisfies CourseItem[]).filter(
      (e) => !course.some((i) => i.placeName === e.placeName),
    );

    apply(
      [...course, ...extras],
      `추가 요청: ${request.trim()}`,
      extras.map((e) => e.id),
    );
    setRequest("");
    setRequesting(false);
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center gap-2">
        {changed.length > 0 && (
          <span className="rounded-full bg-success-bg px-2.5 py-1 text-xs font-medium text-success">
            변경분 {changed.length}건 반영됨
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
          variant="ghost"
          size="sm"
          className="ml-auto"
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

      {confirmError && (
        <p role="alert" className="text-sm text-danger">
          {confirmError}
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <section className="flex flex-col gap-4">
          {days.map((day) => {
            const items = course.filter((i) => i.day === day);
            return (
              <div key={day} className="flex flex-col gap-2">
                <h3 className="text-sm font-semibold text-fg">{day}일차</h3>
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
                          disabled={idx === 0}
                          aria-label={`${item.placeName} 앞으로 이동`}
                          className="cursor-pointer text-fg-subtle hover:text-fg disabled:cursor-not-allowed disabled:opacity-30"
                        >
                          <ArrowUpIcon size={13} aria-hidden />
                        </button>
                        <button
                          type="button"
                          onClick={() => move(item, 1)}
                          disabled={idx === items.length - 1}
                          aria-label={`${item.placeName} 뒤로 이동`}
                          className="cursor-pointer text-fg-subtle hover:text-fg disabled:cursor-not-allowed disabled:opacity-30"
                        >
                          <ArrowDownIcon size={13} aria-hidden />
                        </button>
                      </span>

                      <span className="w-10 text-xs text-fg-muted">
                        {item.slot}
                      </span>
                      <span className="text-sm font-medium text-fg">
                        {item.placeName}
                      </span>
                      <EvidenceBadge
                        evidence={item.evidence}
                        onOpen={(e) => onOpenEvidence(e, item.placeName)}
                      />
                      {item.unverified.map((u) => (
                        <UnverifiedTag key={u}>{`${u} 확인 필요`}</UnverifiedTag>
                      ))}

                      <span className="ml-auto flex items-center gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setPicker({ mode: "replace", item })}
                        >
                          <ArrowsClockwiseIcon size={14} aria-hidden />
                          교체
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`${item.placeName} 제외`}
                          onClick={() => remove(item)}
                        >
                          <TrashIcon size={14} aria-hidden />
                        </Button>
                      </span>
                    </li>
                  ))}
                </ul>
                <Button
                  variant="secondary"
                  size="sm"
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

        <div className="flex flex-col gap-3">
          <EvidenceCoverageCard coverage={coverage} />

          <aside className="flex h-fit flex-col gap-3 rounded-lg border border-warning/40 bg-warning-bg p-4">
            <h3 className="flex items-center gap-1.5 text-sm font-semibold text-warning-text">
              <WarningIcon size={16} weight="fill" aria-hidden />
              재검증 결과
            </h3>
            <ul className="flex flex-col gap-3">
              {validation.warnings.map((w) => (
                <li key={w.id} className="flex flex-col gap-1.5 text-sm">
                  <span className="text-fg">{w.message}</span>
                  {w.alternatives > 0 && (
                    <button
                      type="button"
                      onClick={() => {
                        const target = course.find(
                          (i) => i.placeName === w.placeName,
                        );
                        if (target) setPicker({ mode: "replace", item: target });
                      }}
                      className="w-fit cursor-pointer text-xs font-medium text-primary underline underline-offset-2"
                    >
                      대체 후보 {w.alternatives}곳 보기
                    </button>
                  )}
                  <label className="flex w-fit cursor-pointer items-center gap-2 text-xs text-fg-muted">
                    <input
                      type="checkbox"
                      checked={ack.includes(w.id)}
                      onChange={(e) =>
                        setAck((prev) =>
                          e.target.checked
                            ? [...prev, w.id]
                            : prev.filter((id) => id !== w.id),
                        )
                      }
                      className="size-4 cursor-pointer accent-[var(--tj-primary)]"
                    />
                    확인함
                  </label>
                </li>
              ))}
            </ul>
            {!canConfirm && (
              <p className="border-t border-warning/30 pt-2 text-xs text-warning-text">
                경고 확인 전에는 확정할 수 없습니다.
              </p>
            )}
          </aside>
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
        category="관광지"
        excludeName={picker?.mode === "replace" ? picker.item.placeName : undefined}
        onPick={pick}
        onClose={() => setPicker(null)}
      />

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
