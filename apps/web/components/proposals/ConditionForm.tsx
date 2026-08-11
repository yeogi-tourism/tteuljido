"use client";

import { useState } from "react";
import { XIcon } from "@phosphor-icons/react/dist/ssr";
import { Button } from "@/components/ui/Button";
import type { Conditions } from "@/types/proposalDetail";

/**
 * 파싱 결과 확인·수정 폼 (TTJ035, 036).
 * unresolved 필드는 노란 테두리 + "확인 못 했어요" — 임의 확정값 채우기 금지.
 */
export function ConditionForm({
  initial,
  unresolved,
  onSubmit,
}: {
  initial: Conditions;
  unresolved: string[];
  onSubmit: (c: Conditions) => void;
}) {
  const [c, setC] = useState<Conditions>(initial);
  const audienceMissing = unresolved.includes("audience") && !c.audience.trim();

  return (
    <form
      className="flex flex-col gap-5 rounded-xl border border-line bg-surface p-5"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(c);
      }}
    >
      <Field label="지역">
        <span className="text-sm text-fg">{c.regionLabel}</span>
      </Field>

      <Field label="기간">
        <span className="flex items-center gap-2">
          <NumberInput
            label="박"
            value={c.nights}
            onChange={(v) => setC({ ...c, nights: v })}
          />
          <NumberInput
            label="일"
            value={c.days}
            onChange={(v) => setC({ ...c, days: v })}
          />
        </span>
      </Field>

      <Field label="테마">
        <span className="flex flex-wrap gap-1.5">
          {c.themes.map((t) => (
            <span
              key={t}
              className="inline-flex items-center gap-1 rounded-full bg-primary-subtle px-2.5 py-1 text-xs font-medium text-primary"
            >
              {t}
              <button
                type="button"
                aria-label={`${t} 테마 제거`}
                onClick={() =>
                  setC({ ...c, themes: c.themes.filter((x) => x !== t) })
                }
                className="cursor-pointer"
              >
                <XIcon size={12} weight="bold" aria-hidden />
              </button>
            </span>
          ))}
        </span>
      </Field>

      <Field label="대상" error={audienceMissing ? "확인 못 했어요 — 입력해 주세요" : undefined}>
        <input
          value={c.audience}
          onChange={(e) => setC({ ...c, audience: e.target.value })}
          placeholder="예: 30~40대 반려인 부부"
          aria-invalid={audienceMissing}
          className={`h-11 w-full rounded-md border bg-surface px-3 text-sm text-fg outline-none placeholder:text-fg-subtle focus:border-primary ${
            audienceMissing ? "border-warning bg-warning-bg" : "border-line-strong"
          }`}
        />
      </Field>

      <fieldset className="flex flex-col gap-2 border-t border-line pt-4">
        <legend className="text-xs font-medium text-fg-muted">추가 조건</legend>
        <div className="flex flex-wrap gap-x-4 gap-y-2">
          {Object.entries(c.flags).map(([key, on]) => (
            <label
              key={key}
              className="flex cursor-pointer items-center gap-2 text-sm text-fg"
            >
              <input
                type="checkbox"
                checked={on}
                onChange={(e) =>
                  setC({ ...c, flags: { ...c.flags, [key]: e.target.checked } })
                }
                className="size-4 cursor-pointer accent-[var(--tj-primary)]"
              />
              {key}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="flex justify-end">
        <Button type="submit" variant="primary" size="lg">
          상품 3안 생성
        </Button>
      </div>
    </form>
  );
}

function Field({
  label,
  error,
  children,
}: {
  label: string;
  error?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="grid gap-1.5 sm:grid-cols-[80px_1fr] sm:items-center sm:gap-3">
      <span className="text-xs font-medium text-fg-muted">{label}</span>
      <span className="flex flex-col gap-1">
        {children}
        {error && (
          <span className="text-xs font-medium text-warning-text">{error}</span>
        )}
      </span>
    </div>
  );
}

function NumberInput({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
}) {
  return (
    <span className="inline-flex items-center gap-1">
      <label className="sr-only" htmlFor={`num-${label}`}>
        {label}
      </label>
      <input
        id={`num-${label}`}
        type="number"
        inputMode="numeric"
        min={0}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="tabular h-11 w-16 rounded-md border border-line-strong bg-surface px-2 text-center text-sm text-fg outline-none focus:border-primary"
        data-numeric
      />
      <span className="text-sm text-fg-muted">{label}</span>
    </span>
  );
}
