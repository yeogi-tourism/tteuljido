"use client";

import { useState } from "react";
import { CaretDownIcon } from "@phosphor-icons/react/dist/ssr";
import { Button } from "@/components/ui/Button";
import { EvidenceBadge, UnverifiedTag } from "@/components/ui/EvidenceBadge";
import type { Evidence } from "@/types/evidence";
import type { Candidate } from "@/types/proposalDetail";

/** 이동시간 문구는 고정 노출 (TTJ040 완료 조건) */
const TRAVEL_NOTE =
  "※ 이동시간은 직선거리 기준 — 실제 이동시간 확인 필요";

/** 비교 축 5개는 TTJ041 명시 항목 그대로. 임의 축 추가 금지 */
const AXES = [
  { key: "concept", label: "콘셉트" },
  { key: "placeCount", label: "장소 수" },
  { key: "staysIncluded", label: "숙박 포함" },
  { key: "dispersion", label: "분산 정도" },
  { key: "dataCoverage", label: "데이터 충족도" },
] as const;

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
  const [openId, setOpenId] = useState(candidates[0]?.id ?? "");
  const open = candidates.find((c) => c.id === openId);

  return (
    <div className="flex flex-col gap-5">
      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[560px] border-collapse text-left text-[13px]">
          <thead>
            <tr className="border-b border-line">
              <th scope="col" className="px-4 py-3" />
              {candidates.map((c) => (
                <th key={c.id} scope="col" className="px-4 py-3 text-fg">
                  <span className="flex flex-col gap-1">
                    {c.label}
                    {c.recommended && (
                      <span className="w-fit rounded-full bg-success-bg px-2 py-0.5 text-xs font-semibold text-success">
                        데이터 추천
                      </span>
                    )}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {AXES.map((axis) => (
              <tr key={axis.key} className="border-b border-line">
                <th
                  scope="row"
                  className="px-4 py-2.5 text-xs font-medium text-fg-muted"
                >
                  {axis.label}
                </th>
                {candidates.map((c) => (
                  <td key={c.id} className="px-4 py-2.5 text-fg">
                    <AxisValue axis={axis.key} candidate={c} />
                  </td>
                ))}
              </tr>
            ))}
            <tr>
              <td className="px-4 py-3" />
              {candidates.map((c) => (
                <td key={c.id} className="px-4 py-3">
                  <Button
                    size="sm"
                    variant={selectedId === c.id ? "primary" : "secondary"}
                    onClick={() => onSelect(c.id)}
                  >
                    {selectedId === c.id ? "선택됨" : "이 안 선택"}
                  </Button>
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>

      <section className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <CaretDownIcon size={14} className="text-fg-subtle" aria-hidden />
          <h3 className="text-sm font-semibold text-fg">일정 미리보기</h3>
          <span className="ml-auto flex gap-1">
            {candidates.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setOpenId(c.id)}
                className={`h-9 cursor-pointer rounded-md px-3 text-[13px] font-medium transition-colors duration-200 ease-out ${
                  openId === c.id
                    ? "bg-primary-subtle text-primary"
                    : "text-fg-muted hover:bg-unverified-bg"
                }`}
              >
                {c.label.split(" ")[0]}안
              </button>
            ))}
          </span>
        </div>

        <ul className="flex flex-col divide-y divide-line rounded-lg border border-line bg-surface">
          {open?.preview.map((item) => (
            <li
              key={item.id}
              className="flex flex-wrap items-center gap-2 px-4 py-2.5 text-sm"
            >
              <span className="tabular w-16 text-xs text-fg-subtle" data-numeric>
                {item.day}일차
              </span>
              <span className="w-10 text-xs text-fg-muted">{item.slot}</span>
              <span className="font-medium text-fg">{item.placeName}</span>
              <EvidenceBadge
                evidence={item.evidence}
                onOpen={(e) => onOpenEvidence(e, item.placeName)}
              />
              {item.unverified.map((u) => (
                <UnverifiedTag key={u}>{`${u} 확인 필요`}</UnverifiedTag>
              ))}
            </li>
          ))}
        </ul>

        <p className="text-xs text-fg-subtle">{TRAVEL_NOTE}</p>
      </section>
    </div>
  );
}

function AxisValue({
  axis,
  candidate,
}: {
  axis: (typeof AXES)[number]["key"];
  candidate: Candidate;
}) {
  if (axis === "concept") return <>{candidate.concept}</>;
  if (axis === "placeCount")
    return (
      <span className="tabular" data-numeric>
        {candidate.placeCount}
      </span>
    );
  if (axis === "staysIncluded")
    return <>{candidate.staysIncluded ? "포함" : "미포함"}</>;
  if (axis === "dispersion")
    return (
      <>
        {candidate.dispersion}{" "}
        <span className="tabular text-xs text-fg-subtle" data-numeric>
          {candidate.dispersionScore}점
        </span>
      </>
    );

  return (
    <span className="flex items-center gap-2">
      <span
        className="h-1.5 w-16 overflow-hidden rounded-full bg-unverified-bg"
        aria-hidden
      >
        <span
          className="block h-full rounded-full bg-chart-1"
          style={{ width: `${candidate.dataCoverage}%` }}
        />
      </span>
      <span className="tabular text-xs" data-numeric>
        {candidate.dataCoverage}%
      </span>
    </span>
  );
}
