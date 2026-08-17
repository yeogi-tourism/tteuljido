"use client";

import { CaretDownIcon, MapPinIcon } from "@phosphor-icons/react/dist/ssr";
import { useRegion } from "@/lib/regionContext";

/**
 * 헤더 고정. 선택값은 세션 유지, 전 화면 공유 (TTJ002).
 * 값은 RegionProvider 가 들고 있어서 여기서 바꾸면 대시보드 지표가 같이 바뀐다.
 */
export function RegionSelector() {
  const { regions, ldongCode, setRegion } = useRegion();

  return (
    <div className="relative inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface pl-2.5 pr-2 text-sm">
      <MapPinIcon size={16} className="text-fg-subtle" aria-hidden />
      <label htmlFor="region" className="sr-only">
        지역 선택
      </label>
      <select
        id="region"
        value={ldongCode}
        onChange={(e) => setRegion(e.target.value)}
        className="h-11 cursor-pointer appearance-none bg-transparent pr-5 font-medium text-fg outline-none"
      >
        {regions.length === 0 && (
          <option value={ldongCode}>지역 불러오는 중…</option>
        )}
        {regions.map((r) => (
          <option key={r.ldongCode} value={r.ldongCode}>
            {r.areaName} {r.sigunguName}
          </option>
        ))}
      </select>
      <CaretDownIcon
        size={14}
        className="pointer-events-none absolute right-2 text-fg-subtle"
        aria-hidden
      />
    </div>
  );
}
