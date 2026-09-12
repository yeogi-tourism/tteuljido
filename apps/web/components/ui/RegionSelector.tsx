"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { CaretDownIcon, MapPinIcon } from "@phosphor-icons/react/dist/ssr";
import { useRegion } from "@/lib/regionContext";

/**
 * 헤더 고정. 선택값은 세션 유지, 전 화면 공유 (TTJ002).
 * 값은 RegionProvider 가 들고 있어서 여기서 바꾸면 대시보드 지표가 같이 바뀐다.
 *
 * 269개 지역을 스크롤로 고르긴 불편해서 검색 콤보박스로 뺐다 — 시도·시군구
 * 어느 쪽으로 쳐도 걸리게 부분일치(대소문자 무시)만 쓴다. 초성 검색은 안 함
 * (라이브러리 없이 정확도 낮은 구현을 넣느니 없는 게 낫다는 판단).
 */
export function RegionSelector() {
  const { regions, ldongCode, label, setRegion } = useRegion();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);

  const rootRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return regions;
    return regions.filter((r) =>
      `${r.areaName} ${r.sigunguName}`.toLowerCase().includes(q),
    );
  }, [regions, query]);

  // 열릴 때 검색창 포커스, 닫힐 때 바깥 클릭·ESC 처리.
  // query·activeIndex 초기화는 여는 클릭 핸들러 쪽에서 한다 — effect 안 동기 setState는 린트 금지(캐스케이딩 렌더)
  useEffect(() => {
    if (!open) return;
    inputRef.current?.focus();

    function onPointerDown(e: MouseEvent) {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  // 활성 항목이 스크롤 밖으로 나가지 않게 따라간다
  useEffect(() => {
    if (!open) return;
    const el = listRef.current?.children[activeIndex] as HTMLElement | undefined;
    el?.scrollIntoView({ block: "nearest" });
  }, [open, activeIndex]);

  function choose(next: string) {
    setRegion(next);
    setOpen(false);
  }

  function onInputKeyDown(e: React.KeyboardEvent) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((i) => Math.min(i + 1, filtered.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      const hit = filtered[activeIndex];
      if (hit) choose(hit.ldongCode);
    }
  }

  if (regions.length === 0) {
    return (
      <div className="inline-flex h-11 items-center gap-1.5 rounded-md border border-line-strong bg-surface pl-2.5 pr-3 text-sm text-fg-subtle">
        <MapPinIcon size={16} aria-hidden />
        지역 불러오는 중…
      </div>
    );
  }

  return (
    <div ref={rootRef} className="relative inline-block text-sm">
      <button
        type="button"
        role="combobox"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls="region-listbox"
        onClick={() => {
          setQuery("");
          setActiveIndex(0);
          setOpen((v) => !v);
        }}
        className="inline-flex h-11 min-w-56 cursor-pointer items-center gap-1.5 rounded-md border border-line-strong bg-surface pl-2.5 pr-2 font-medium text-fg outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <MapPinIcon size={16} className="shrink-0 text-fg-subtle" aria-hidden />
        <span className="flex-1 truncate text-left">{label}</span>
        <CaretDownIcon size={14} className="shrink-0 text-fg-subtle" aria-hidden />
      </button>

      {open && (
        <div className="absolute left-0 top-full z-50 mt-1 w-72 overflow-hidden rounded-md border border-line-strong bg-surface-raised shadow-lg">
          <div className="border-b border-line p-2">
            <input
              ref={inputRef}
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setActiveIndex(0);
              }}
              onKeyDown={onInputKeyDown}
              placeholder="지역 검색 (예: 춘천)"
              aria-label="지역 검색"
              aria-controls="region-listbox"
              aria-activedescendant={
                filtered[activeIndex] ? `region-opt-${filtered[activeIndex].ldongCode}` : undefined
              }
              className="h-9 w-full rounded bg-transparent px-2 text-fg outline-none placeholder:text-fg-subtle"
            />
          </div>
          <ul
            id="region-listbox"
            ref={listRef}
            role="listbox"
            aria-label="지역 목록"
            className="max-h-72 overflow-y-auto py-1"
          >
            {filtered.length === 0 && (
              <li className="px-3 py-2 text-fg-subtle">검색 결과 없음</li>
            )}
            {filtered.map((r, i) => (
              <li
                key={r.ldongCode}
                id={`region-opt-${r.ldongCode}`}
                role="option"
                aria-selected={r.ldongCode === ldongCode}
                onMouseEnter={() => setActiveIndex(i)}
                onClick={() => choose(r.ldongCode)}
                className={`cursor-pointer px-3 py-2 ${
                  i === activeIndex ? "bg-primary-subtle text-primary" : "text-fg"
                } ${r.ldongCode === ldongCode ? "font-semibold" : ""}`}
              >
                {r.areaName} {r.sigunguName}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
