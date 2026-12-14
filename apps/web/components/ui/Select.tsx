"use client";

import { useEffect, useId, useRef, useState } from "react";
import { CaretDownIcon, CheckIcon } from "@phosphor-icons/react/dist/ssr";

export type SelectOption = { value: string; label: string };

/**
 * 공통 드롭다운 — 네이티브 <select> 대신 쓴다.
 * 네이티브 목록은 OS 가 선택된 항목을 select 위치에 맞춰 얹기 때문에, 항목이 많으면(예: 부산의 구)
 * 목록이 위로 밀려 올라가 화면 밖·브라우저 주소창까지 덮는다. 여기서는 항상 트리거 바로 아래로 열고,
 * 길면 목록 안에서 스크롤한다. 광역·기초 지역 선택이 같은 모양·같은 방식으로 열리게 하는 것이 목적이다.
 *
 * 키보드: ↑↓ 이동, Home/End, Enter·Space 선택, Esc 닫기(트리거로 포커스 복귀), Tab 닫기.
 */
export function Select({
  value,
  options,
  onChange,
  ariaLabel,
  id,
  ariaDescribedBy,
  disabled = false,
  className = "",
}: {
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
  ariaLabel: string;
  id?: string;
  ariaDescribedBy?: string;
  disabled?: boolean;
  /** 트리거 너비 등 덧붙이는 클래스 */
  className?: string;
}) {
  const uid = useId();
  const listId = `${uid}-list`;
  const optionId = (i: number) => `${uid}-opt-${i}`;
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLUListElement>(null);

  const selectedIndex = options.findIndex((o) => o.value === value);
  const selected = options[selectedIndex];

  // 열려 있는 동안 바깥을 누르면 닫는다
  useEffect(() => {
    if (!open) return;
    function onPointerDown(e: PointerEvent) {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [open]);

  // 활성 항목이 목록 안에서 보이도록 목록만 스크롤한다(페이지는 움직이지 않는다)
  useEffect(() => {
    if (!open) return;
    const list = listRef.current;
    const el = list?.children[active] as HTMLElement | undefined;
    if (!list || !el) return;
    if (el.offsetTop < list.scrollTop) list.scrollTop = el.offsetTop;
    else if (el.offsetTop + el.offsetHeight > list.scrollTop + list.clientHeight)
      list.scrollTop = el.offsetTop + el.offsetHeight - list.clientHeight;
  }, [open, active]);

  function openList() {
    if (disabled) return;
    setActive(selectedIndex >= 0 ? selectedIndex : 0);
    setOpen(true);
  }

  function choose(i: number) {
    const opt = options[i];
    setOpen(false);
    triggerRef.current?.focus();
    if (opt && opt.value !== value) onChange(opt.value);
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (!open) {
      if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openList();
      }
      return;
    }
    switch (e.key) {
      case "ArrowDown":
        e.preventDefault();
        setActive((a) => Math.min(a + 1, options.length - 1));
        break;
      case "ArrowUp":
        e.preventDefault();
        setActive((a) => Math.max(a - 1, 0));
        break;
      case "Home":
        e.preventDefault();
        setActive(0);
        break;
      case "End":
        e.preventDefault();
        setActive(options.length - 1);
        break;
      case "Enter":
      case " ":
        e.preventDefault();
        choose(active);
        break;
      case "Escape":
        e.preventDefault();
        setOpen(false);
        break;
      case "Tab":
        setOpen(false);
        break;
    }
  }

  return (
    <div ref={rootRef} className="relative">
      <button
        ref={triggerRef}
        id={id}
        type="button"
        role="combobox"
        aria-label={ariaLabel}
        aria-describedby={ariaDescribedBy}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        aria-activedescendant={open ? optionId(active) : undefined}
        disabled={disabled}
        onClick={() => (open ? setOpen(false) : openList())}
        onKeyDown={onKeyDown}
        className={[
          "flex h-11 min-w-36 cursor-pointer items-center justify-between gap-2 rounded-md border border-line-strong bg-surface px-3 text-left text-sm text-fg",
          "focus-visible:outline-ring disabled:cursor-not-allowed disabled:opacity-50",
          className,
        ].join(" ")}
      >
        <span className="truncate">{selected?.label ?? ""}</span>
        <CaretDownIcon
          size={14}
          aria-hidden
          className={`shrink-0 text-fg-muted transition-transform duration-150 ${open ? "rotate-180" : ""}`}
        />
      </button>
      {open && (
        <ul
          ref={listRef}
          id={listId}
          role="listbox"
          aria-label={ariaLabel}
          className="absolute left-0 top-full z-50 mt-1 max-h-72 min-w-full overflow-y-auto rounded-lg border border-line bg-surface-raised p-1 shadow-lg"
        >
          {options.map((o, i) => {
            const isSelected = o.value === value;
            return (
              <li
                key={o.value || `__empty-${i}`}
                id={optionId(i)}
                role="option"
                aria-selected={isSelected}
                // mousedown 에서 포커스가 트리거를 떠나지 않게 막고, 클릭으로 선택한다
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => choose(i)}
                onMouseEnter={() => setActive(i)}
                className={[
                  "flex cursor-pointer items-center gap-2 whitespace-nowrap rounded-md px-2.5 py-2 text-sm",
                  i === active ? "bg-primary-subtle" : "",
                  isSelected ? "font-semibold text-primary" : "text-fg",
                  o.value === "" ? "text-fg-muted" : "",
                ].join(" ")}
              >
                <span className="inline-flex w-4 shrink-0 justify-center" aria-hidden>
                  {isSelected && <CheckIcon size={14} weight="bold" />}
                </span>
                {o.label}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
