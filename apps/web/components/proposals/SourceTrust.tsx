"use client";

import { useState } from "react";
import { SealCheckIcon } from "@phosphor-icons/react/dist/ssr";
import { Modal } from "@/components/ui/Modal";
import { computeCoverage, summarizeSources } from "@/lib/evidenceCoverage";
import { formatDate } from "@/lib/format";
import type { CourseItem } from "@/types/proposalDetail";
import { DATA_ATTRIBUTION } from "@/components/ui/DataAttribution";

/**
 * 데이터 출처 신뢰 마크 (3층).
 * 1층 칩 → 2층 드로어(사람 말 요약) → 3층 접힘(장소별 표, 근거 ID).
 * API 코드는 어느 층에도 쓰지 않는다. evidenceId 는 3층 표에서만 보인다.
 */
export function SourceTrustChip({ course }: { course: CourseItem[] }) {
  const [open, setOpen] = useState(false);
  const coverage = computeCoverage(course);
  if (course.length === 0) return null;

  const label =
    coverage.withEvidence === coverage.total
      ? `공식 데이터 기반 · 장소 ${coverage.total}곳 모두 출처 확인`
      : `공식 데이터 기반 · 장소 ${coverage.total}곳 중 ${coverage.withEvidence}곳 출처 확인`;
  const summary = summarizeSources(course);

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-flex cursor-pointer items-center gap-1 rounded-full bg-evidence-bg px-2.5 py-1 text-xs font-semibold text-evidence"
      >
        <SealCheckIcon size={13} weight="fill" aria-hidden />
        {label}
      </button>

      <Modal
        open={open}
        title="데이터 출처"
        onClose={() => setOpen(false)}
        headerClassName="border-b-2 border-evidence pb-2"
      >
        <dl className="flex flex-col gap-3 text-sm">
          <Row label="사용한 데이터">
            {summary.names.length ? summary.names.join(" · ") : "확인된 출처 없음"}
          </Row>
          <Row label="기관 출처">{DATA_ATTRIBUTION}</Row>
          <Row label="마지막 조회일">
            {summary.latestFetchedAt ? (
              <span className="tabular" data-numeric>
                {formatDate(summary.latestFetchedAt)}
              </span>
            ) : (
              "기준일 미상"
            )}
          </Row>
          <Row label="확인 필요">
            {summary.unverified.length ? (
              <ul className="flex flex-col gap-1">
                {summary.unverified.map((u) => (
                  <li key={u.label}>
                    {u.label}{" "}
                    <span className="tabular text-fg-subtle" data-numeric>
                      ({u.count}곳)
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              "별도 미확인 항목 없음"
            )}
          </Row>
        </dl>

        <details className="mt-4 text-sm">
          <summary className="cursor-pointer font-medium text-primary">
            상세 보기
          </summary>
          <div className="mt-2 max-h-[40vh] overflow-auto">
            <table className="w-full min-w-[520px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-line text-fg-muted">
                  <th className="py-1.5 pr-2 font-medium">장소</th>
                  <th className="py-1.5 pr-2 font-medium">유형</th>
                  <th className="py-1.5 pr-2 font-medium">사용 데이터</th>
                  <th className="py-1.5 pr-2 font-medium">조회일</th>
                  <th className="py-1.5 font-medium">근거 ID</th>
                </tr>
              </thead>
              <tbody>
                {course.map((item) => (
                  <tr key={item.id} className="border-b border-line last:border-0">
                    <td className="py-1.5 pr-2 text-fg">{item.placeName}</td>
                    <td className="py-1.5 pr-2">{item.category}</td>
                    <td className="py-1.5 pr-2">{item.evidence.sourceApi}</td>
                    <td className="tabular py-1.5 pr-2" data-numeric>
                      {formatDate(item.evidence.fetchedAt)}
                    </td>
                    <td className="break-all py-1.5 font-mono text-[11px]">
                      {item.evidence.evidenceId}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </Modal>
    </>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[88px_1fr] items-start gap-3">
      <dt className="text-xs font-medium text-fg-subtle">{label}</dt>
      <dd className="text-fg">{children}</dd>
    </div>
  );
}
