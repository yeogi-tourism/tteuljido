"use client";

import { TrendDownIcon, TrendUpIcon } from "@phosphor-icons/react/dist/ssr";
import { EvidenceBadge } from "@/components/ui/EvidenceBadge";
import type { Evidence } from "@/types/evidence";

/** 지표 카드 — 각 지표에 evidence 필수 표시 (screen-design.md S2) */
export function TrendCard({
  label,
  value,
  suffix,
  delta,
  evidence,
  judgement,
  onOpenEvidence,
  children,
}: {
  label: string;
  value?: string;
  suffix?: string;
  /** 증감 지표일 때만. 색과 함께 화살표 아이콘을 쓴다 (색만으로 구분 금지) */
  delta?: number;
  /** 값의 해석. 숫자만 주면 실무자가 판단을 못 한다 */
  judgement?: { label: string; tone: "good" | "warn" | "bad" | "neutral" };
  evidence: Evidence;
  onOpenEvidence: (evidence: Evidence, subject: string) => void;
  children?: React.ReactNode;
}) {
  const up = (delta ?? 0) >= 0;

  return (
    <div className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-xs font-medium text-fg-muted">{label}</h3>
        <EvidenceBadge
          evidence={evidence}
          onOpen={(e) => onOpenEvidence(e, label)}
        />
      </div>

      {children ?? (
        <p className="flex items-baseline gap-1">
          {delta !== undefined && (
            <span className={up ? "text-success" : "text-danger"}>
              {up ? (
                <TrendUpIcon size={18} weight="bold" aria-hidden />
              ) : (
                <TrendDownIcon size={18} weight="bold" aria-hidden />
              )}
            </span>
          )}
          <span
            className="tabular text-xl font-bold tracking-tight text-fg"
            data-numeric
          >
            {value}
          </span>
          {suffix && (
            <span className="text-xs text-fg-muted">{suffix}</span>
          )}
        </p>
      )}

      {judgement && (
        <span
          className={`w-fit rounded-full px-2 py-0.5 text-xs font-medium ${TONE[judgement.tone]}`}
        >
          {judgement.label}
        </span>
      )}
    </div>
  );
}

const TONE = {
  good: "bg-success-bg text-success",
  warn: "bg-warning-bg text-warning-text",
  bad: "bg-danger-bg text-danger",
  neutral: "bg-unverified-bg text-unverified",
} as const;
