"use client";

import { InfoIcon, WarningIcon } from "@phosphor-icons/react/dist/ssr";
import type { Evidence } from "@/types/evidence";

/**
 * 모든 추천 장소·지표 옆 필수 (TTJ033, TTJ058).
 * 클릭 → M1 근거 상세 모달. 모달은 S2 작업 때 붙인다.
 *
 * 아이콘만 있는 버튼이라 aria-label 필수, 히트영역 44px 확보.
 */
export function EvidenceBadge({
  evidence,
  onOpen,
  label = "근거 보기",
}: {
  evidence: Evidence;
  onOpen?: (evidence: Evidence) => void;
  label?: string;
}) {
  const fetched = formatFetchedAt(evidence.fetchedAt);

  return (
    <button
      type="button"
      onClick={() => onOpen?.(evidence)}
      aria-label={`${label} — 출처 ${evidence.sourceApi}, 기준 ${fetched}`}
      title={`${evidence.sourceApi} · ${fetched}`}
      className="relative inline-flex cursor-pointer items-center gap-1 rounded-full bg-evidence-bg px-2 py-1 text-xs font-medium text-evidence transition-colors duration-200 ease-out hover:brightness-95 after:absolute after:inset-x-0 after:top-1/2 after:h-11 after:-translate-y-1/2 after:content-['']"
    >
      <InfoIcon size={14} weight="fill" aria-hidden />
      <span>근거</span>
    </button>
  );
}

/** "확인 필요" — 운영시간·요금·예약·이동시간은 확정 표현 금지 (TTJ048, TTJ040) */
export function UnverifiedTag({ children = "확인 필요" }: { children?: string }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-unverified-bg px-2 py-0.5 text-xs font-medium text-unverified">
      <WarningIcon size={12} weight="fill" aria-hidden />
      {children}
    </span>
  );
}

/** 기준일 표기 — 모든 데이터 지표에 병기 (TTJ017) */
export function AsOf({ date }: { date: string }) {
  return (
    <span className="text-asof text-xs tabular" data-numeric>
      기준일 {formatDate(date)}
    </span>
  );
}

function formatDate(iso: string) {
  return iso.slice(0, 10).replace(/-/g, ".");
}

/**
 * 시각까지 오는 값(`computedAt`)과 날짜만 오는 값(지표 `asOf`)이 섞여 있다.
 * 없는 시각을 " 00:00" 처럼 만들어 붙이지 않는다.
 */
export function formatFetchedAt(iso: string) {
  if (!iso) return "기준일 미상";
  const time = iso.slice(11, 16);
  return time ? `${formatDate(iso)} ${time}` : formatDate(iso);
}
