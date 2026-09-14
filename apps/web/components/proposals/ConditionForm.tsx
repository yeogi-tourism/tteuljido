"use client";

import { useState } from "react";
import { PlusIcon, XIcon } from "@phosphor-icons/react/dist/ssr";
import { Button } from "@/components/ui/Button";
import { PlacePickerModal } from "@/components/proposals/PlacePickerModal";
import { getActualRegions } from "@/lib/api/regions";
import { useAsync } from "@/lib/useAsync";
import type { Conditions, ParsedConditions } from "@/types/proposalDetail";
import { areaCodeOf } from "@/types/regions";

const ALLOWED_THEMES = ["웰니스", "반려동물", "무장애", "걷기", "캠핑"];
const FLAG_LABELS: Record<string, string> = {
  반려동물: "반려동물 동반",
  무장애: "접근성(무장애) 우선",
  숙박포함: "숙박 포함",
  음식: "음식 포함",
  체험: "체험 포함",
  실내대체: "실내 대체 필요",
};

/**
 * 확정 전 파싱 결과를 상품 생성 API가 받는 완전한 조건으로 변환한다.
 * 지역 코드와 기간이 없거나 서로 모순되면 기본값을 꾸며내지 않고 제출을 거부한다.
 */
function toConfirmedConditions(draft: ParsedConditions): Conditions | null {
  if (
    !draft.ldongCode ||
    !draft.regionLabel?.trim() ||
    draft.nights === null ||
    draft.days === null ||
    draft.days !== draft.nights + 1
  ) {
    return null;
  }

  return {
    ...draft,
    ldongCode: draft.ldongCode,
    regionLabel: draft.regionLabel,
    nights: draft.nights,
    days: draft.days,
    audience: draft.audience ?? "",
  };
}

/**
 * 파싱 결과 확인·수정 폼 (TTJ035, 036).
 * unresolved 필드는 노란 테두리 + "확인 못 했어요" — 임의 확정값 채우기 금지.
 */
export function ConditionForm({
  initial,
  unresolved,
  onSubmit,
}: {
  initial: ParsedConditions;
  unresolved: string[];
  onSubmit: (c: Conditions) => void;
}) {
  const [c, setC] = useState<ParsedConditions>(initial);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [placePicker, setPlacePicker] = useState<"must" | "exclude" | null>(null);
  const regionQuery = useAsync(getActualRegions);
  const regions = regionQuery.status === "ready" ? regionQuery.data.regions : [];
  const areaCodes = Array.from(new Set(regions.map((r) => areaCodeOf(r.ldongCode))));
  const selectedArea = c.ldongCode ? areaCodeOf(c.ldongCode) : "";
  const audienceMissing =
    unresolved.includes("audience") && !(c.audience ?? "").trim();
  const regionMissing = !c.ldongCode || !c.regionLabel?.trim();
  const periodMissing = c.nights === null || c.days === null;
  const periodInvalid =
    !periodMissing && c.days !== null && c.nights !== null
      ? c.days !== c.nights + 1
      : false;

  /** REGION 응답에서 선택한 값만 조건에 기록해 코드와 표시명의 불일치를 막는다. */
  function selectRegion(ldongCode: string) {
    const region = regions.find((item) => item.ldongCode === ldongCode);
    if (!region) return;
    setC({
      ...c,
      ldongCode: region.ldongCode,
      regionLabel: `${region.areaName} ${region.sigunguName}`,
    });
  }

  /** 필수·제외 장소는 중복시키지 않고 반대 목록에서도 제거한다. */
  function addPlace(kind: "must" | "exclude", name: string) {
    if (kind === "must") {
      setC({
        ...c,
        mustPlaces: Array.from(new Set([...c.mustPlaces, name])),
        excludePlaces: c.excludePlaces.filter((item) => item !== name),
      });
    } else {
      setC({
        ...c,
        excludePlaces: Array.from(new Set([...c.excludePlaces, name])),
        mustPlaces: c.mustPlaces.filter((item) => item !== name),
      });
    }
  }

  return (
    <form
      className="flex flex-col gap-5 rounded-xl border border-line bg-surface p-5"
      onSubmit={(e) => {
        e.preventDefault();
        const confirmed = toConfirmedConditions(c);
        if (!confirmed) {
          setSubmitError("지역과 기간을 확인한 뒤 상품을 생성해 주세요.");
          return;
        }
        setSubmitError(null);
        onSubmit(confirmed);
      }}
    >
      <Field
        label="지역"
        error={
          regionQuery.status === "error"
            ? "지역 목록을 불러오지 못했습니다"
            : regionMissing
              ? "확인 못 했어요 — 지역을 선택해 주세요"
              : undefined
        }
      >
        <span className="flex flex-wrap gap-2">
          <select
            aria-label="광역 지역 선택"
            value={selectedArea}
            disabled={regionQuery.status === "loading"}
            onChange={(e) => {
              const first = regions.find(
                (region) => areaCodeOf(region.ldongCode) === e.target.value,
              );
              if (first) selectRegion(first.ldongCode);
            }}
            className="h-11 min-w-36 rounded-md border border-line-strong bg-surface px-3 text-sm text-fg outline-none focus:border-primary disabled:opacity-60"
          >
            <option value="">{regionQuery.status === "loading" ? "불러오는 중…" : "광역 선택"}</option>
            {areaCodes.map((code) => {
              const region = regions.find((item) => areaCodeOf(item.ldongCode) === code);
              return <option key={code} value={code}>{region?.areaName}</option>;
            })}
          </select>
          <select
            aria-label="기초 지역 선택"
            value={c.ldongCode ?? ""}
            disabled={!selectedArea || regionQuery.status !== "ready"}
            onChange={(e) => selectRegion(e.target.value)}
            className="h-11 min-w-36 rounded-md border border-line-strong bg-surface px-3 text-sm text-fg outline-none focus:border-primary disabled:opacity-60"
          >
            <option value="">기초 지역 선택</option>
            {regions
              .filter((region) => areaCodeOf(region.ldongCode) === selectedArea)
              .map((region) => (
                <option key={region.ldongCode} value={region.ldongCode}>
                  {region.sigunguName}
                </option>
              ))}
          </select>
          {regionQuery.status === "error" && (
            <Button type="button" size="sm" onClick={regionQuery.retry}>다시 시도</Button>
          )}
        </span>
      </Field>

      <Field
        label="기간"
        error={
          periodMissing
            ? "확인 못 했어요 — 박·일 수를 입력해 주세요"
            : periodInvalid
              ? "여행 일수는 숙박 일수보다 1일 많아야 합니다"
              : undefined
        }
      >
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
          <label className="inline-flex items-center">
            <span className="sr-only">테마 추가</span>
            <select
              aria-label="테마 추가"
              value=""
              onChange={(e) => {
                if (e.target.value && !c.themes.includes(e.target.value)) {
                  setC({ ...c, themes: [...c.themes, e.target.value] });
                }
              }}
              className="h-8 cursor-pointer rounded-full border border-dashed border-primary bg-surface px-2 text-xs font-medium text-primary outline-none focus:border-primary"
            >
              <option value="">＋ 테마 추가</option>
              {ALLOWED_THEMES.filter((theme) => !c.themes.includes(theme)).map((theme) => (
                <option key={theme} value={theme}>{theme}</option>
              ))}
            </select>
          </label>
        </span>
      </Field>

      <Field label="대상" error={audienceMissing ? "확인 못 했어요 — 입력해 주세요" : undefined}>
        <input
          value={c.audience ?? ""}
          onChange={(e) => setC({ ...c, audience: e.target.value })}
          placeholder="예: 30~40대 반려인 부부"
          aria-invalid={audienceMissing}
          className={`h-11 w-full rounded-md border bg-surface px-3 text-sm text-fg outline-none placeholder:text-fg-subtle focus:border-primary ${
            audienceMissing ? "border-warning bg-warning-bg" : "border-line-strong"
          }`}
        />
      </Field>

      <Field label="필수 장소">
        <PlaceList
          items={c.mustPlaces}
          addLabel="필수 장소 검색"
          onAdd={() => setPlacePicker("must")}
          onRemove={(name) => setC({ ...c, mustPlaces: c.mustPlaces.filter((item) => item !== name) })}
        />
      </Field>

      <Field label="제외 장소">
        <PlaceList
          items={c.excludePlaces}
          addLabel="제외 장소 검색"
          onAdd={() => setPlacePicker("exclude")}
          onRemove={(name) => setC({ ...c, excludePlaces: c.excludePlaces.filter((item) => item !== name) })}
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
              {FLAG_LABELS[key] ?? key}
            </label>
          ))}
        </div>
        <p className="text-xs leading-relaxed text-fg-subtle">
          접근성(무장애) 우선은 장애인·이동약자가 이용 가능한지 공식 데이터로 확인된 장소만 우선 조회합니다.
        </p>
      </fieldset>

      <div className="flex justify-end">
        <Button
          type="submit"
          variant="primary"
          size="lg"
          disabled={regionMissing || periodMissing || periodInvalid}
        >
          상품 3안 생성
        </Button>
      </div>
      {submitError && (
        <p className="text-right text-xs font-medium text-danger" role="alert">
          {submitError}
        </p>
      )}

      <PlacePickerModal
        open={placePicker !== null}
        title={placePicker === "exclude" ? "제외 장소 검색" : "필수 장소 검색"}
        regionCode={c.ldongCode ?? ""}
        onPick={(place) => {
          if (placePicker) addPlace(placePicker, place.name);
        }}
        onClose={() => setPlacePicker(null)}
      />
    </form>
  );
}

/** 장소 조건을 칩으로 보여주고 검색 모달에서 추가할 수 있게 하는 편집 영역이다. */
function PlaceList({
  items,
  addLabel,
  onAdd,
  onRemove,
}: {
  items: string[];
  addLabel: string;
  onAdd: () => void;
  onRemove: (name: string) => void;
}) {
  return (
    <span className="flex flex-wrap items-center gap-1.5">
      {items.map((name) => (
        <span key={name} className="inline-flex items-center gap-1 rounded-full bg-unverified-bg px-2.5 py-1 text-xs text-fg">
          {name}
          <button type="button" onClick={() => onRemove(name)} aria-label={`${name} 제거`}>
            <XIcon size={12} weight="bold" aria-hidden />
          </button>
        </span>
      ))}
      <Button type="button" size="sm" onClick={onAdd}>
        <PlusIcon size={14} aria-hidden />
        {addLabel}
      </Button>
    </span>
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
  value: number | null;
  onChange: (v: number | null) => void;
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
        value={value ?? ""}
        onChange={(e) =>
          onChange(e.target.value === "" ? null : Number(e.target.value))
        }
        className="tabular h-11 w-16 rounded-md border border-line-strong bg-surface px-2 text-center text-sm text-fg outline-none focus:border-primary"
        data-numeric
      />
      <span className="text-sm text-fg-muted">{label}</span>
    </span>
  );
}
