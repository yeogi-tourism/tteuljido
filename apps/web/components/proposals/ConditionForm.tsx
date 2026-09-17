"use client";

import { useEffect, useState } from "react";
import { CheckIcon, PlusIcon, XIcon } from "@phosphor-icons/react/dist/ssr";
import { Button } from "@/components/ui/Button";
import { PlacePickerModal } from "@/components/proposals/PlacePickerModal";
import { getThemeAvailability } from "@/lib/api/places";
import type { Conditions, ParsedConditions } from "@/types/proposalDetail";
import {
  COMPANION_OPTIONS,
  CONDITION_FLAG_KEYS,
  CONDITION_FLAG_LABELS,
  PROPOSAL_THEME_OPTIONS,
  isCompanionOption,
  supportedThemes,
  type CompanionOption,
} from "@/lib/proposalOptions";

const ALLOWED_THEMES = ["웰니스", "반려동물", "무장애", "걷기", "캠핑"];
// 상품 생성 최소 근거 기준(candidate_generation.py, 7곳)과 맞춘 휴리스틱 — 무장애·
// 반려동물은 하드 필터라 이 수가 곧 상한이지만, 웰니스·걷기·캠핑은 재랭킹 가중치일
// 뿐이라 이 값이 성공을 보장하진 않는다("최소한 이만큼은 있다"는 하한선).
const MIN_THEME_PLACES = 7;
const EXTRA_NOTE_MAX = 500; // 백엔드 Conditions.extraNote max_length과 일치
const EXTRA_NOTE_EXAMPLE = "예: 수영장 있는 숙소면 좋겠어요";
// 문장에 접근성 관련 단어가 있으면 무장애 테마·체크박스를 자동으로 켠다(팀원2
// 원 구현, LLM 아닌 정규식 — 자연어 파싱 기능을 없애면서도 이 부분만 이식했다).
const ACCESSIBILITY_INTENT =
  /장애인|이동약자|휠체어|거동\s*불편|무장애|배리어프리/;
// opportunities.ts DEFAULT_CONDITIONS.flags 와 같은 키 집합 — 파싱 결과 유무와
// 무관하게 체크박스를 항상 같은 순서로 보여주기 위해 고정한다.

/** 파싱/기회카드 제안이 아직 없을 때의 시작 상태. 지역은 페이지 상단 드롭다운이 따로 관리한다. */
const EMPTY_CONDITIONS: ParsedConditions = {
  ldongCode: null,
  regionLabel: null,
  nights: null,
  days: null,
  themes: [],
  audience: null,
  mustPlaces: [],
  excludePlaces: [],
  flags: Object.fromEntries(CONDITION_FLAG_KEYS.map((key) => [key, false])),
};

/** 페이지 상단 지역 드롭다운이 확정한 값. null 이면 아직 미확정 */
export type SelectedRegion = { ldongCode: string; regionLabel: string };

/** 동반유형을 백엔드 `audience: string` 하나로 합친다 */
function composeAudience(companion: CompanionOption | null): string {
  return companion ?? "";
}

/**
 * composeAudience 의 역변환 — 기회 카드 제안값(audience 문자열)에서 칩 상태만
 * 복원한다. 칩으로 안 걸리는 나머지 텍스트는 버린다(대상 전용 자유 텍스트를
 * 없애고 폼 맨 아래 "추가 메모" 하나로 합쳤다, 2026-09-15 — 같은 성격의 빈칸이
 * 둘이면 뭘 어디에 적어야 할지 헷갈린다는 지적).
 */
function parseAudience(raw: string | null): { companion: CompanionOption | null } {
  if (!raw) return { companion: null };
  const tokens: string[] = raw.trim().split(/\s+/).filter(Boolean);
  const companion = tokens.find(isCompanionOption) ?? null;
  return { companion };
}

/**
 * 확정 전 파싱 결과를 상품 생성 API가 받는 완전한 조건으로 변환한다.
 * 지역과 기간이 없거나 서로 모순되면 기본값을 꾸며내지 않고 제출을 거부한다.
 */
function toConfirmedConditions(
  draft: ParsedConditions,
  region: SelectedRegion | null,
  audience: string,
  extraNote: string,
): Conditions | null {
  if (
    !region ||
    draft.nights === null ||
    draft.days === null ||
    draft.days !== draft.nights + 1
  ) {
    return null;
  }

  const note = extraNote.trim();

  return {
    ...draft,
    ldongCode: region.ldongCode,
    regionLabel: region.regionLabel,
    nights: draft.nights,
    days: draft.days,
    themes: supportedThemes(draft.themes),
    audience,
    extraNote: note ? note : undefined,
  };
}

/**
 * 조건 확인·수정 폼 (TTJ035, 036). 항상 렌더되고 전부 선택형이다 — 빈 조건에서
 * 시작해 손으로 채운다. 기회 카드 경유 진입이면 `autofill`로 비어 있는 필드만
 * 채운다(사용자가 이미 채운 값은 덮어쓰지 않는다). 자연어 문장을 통째로 분석해
 * 자동 채우던 "조건 분석" 기능은 없앴다 — 대상·장소까지 포함한 조건을 정확한
 * 문장으로 적는 게 항목별로 고르는 것보다 느리다는 게 실사용 판단이었다
 * (2026-09-15). unresolved 필드는 노란 테두리 + "확인 못 했어요" — 임의
 * 확정값 채우기 금지. 지역은 페이지 상단 드롭다운(항상 노출)에서 확정하고, 이
 * 폼은 그 값을 받아 쓴다.
 */
export function ConditionForm({
  autofill,
  region,
  submitDisabled,
  onSubmit,
}: {
  /** 기회 카드 경유 제안값. null 이면 아직 아무 제안도 없다는 뜻 */
  autofill: ParsedConditions | null;
  region: SelectedRegion | null;
  /** 상품 3안 생성이 429로 막힌 동안 재제출을 막는다(페이지가 대기시간을 안다) */
  submitDisabled?: boolean;
  onSubmit: (c: Conditions) => void;
}) {
  const [c, setC] = useState<ParsedConditions>(EMPTY_CONDITIONS);
  const [submitError, setSubmitError] = useState<string | null>(null);
  // 아직 제출을 시도하지 않았으면 기간이 비어 있어도 "확인 못 했어요"를 띄우지
  // 않는다 — 그 경고는 "채우려 했는데 못 채웠다"는 뜻이라 아무것도 안 한 상태에
  // 뜨면 안 된다.
  const [submitAttempted, setSubmitAttempted] = useState(false);
  const [placePicker, setPlacePicker] = useState<"must" | "exclude" | null>(
    null,
  );
  // 빈 배열/null은 API 계약상 "전체"이며 기본값도 전체다.
  const [companion, setCompanion] = useState<CompanionOption | null>(null);
  // 구조화 항목으로 못 담는 내용만 적는 참고 메모. 상품 생성 시 Conditions.
  // extraNote 로 그대로 실려서 프롬프트에 참고 정도로만 반영된다(강제 매칭 아님).
  const [extraNote, setExtraNote] = useState("");
  const extraNoteTooLong = extraNote.length > EXTRA_NOTE_MAX;

  // 지역이 바뀔 때마다 그 지역에서 실제 근거가 있는 테마만 다시 조회한다. 아직 못
  // 받았거나(null) 지역이 없으면 전부 선택 가능한 것으로 두고(과하게 막지 않는다),
  // 응답이 오면 그걸로 좁힌다. 상태 변경은 항상 .then() 콜백 안에서 한다(effect 본문
  // 동기 setState 금지, apps/web/CLAUDE.md).
  const [themeCounts, setThemeCounts] = useState<Record<string, number> | null>(
    null,
  );
  // region 은 부모(page.tsx)가 매 렌더 새 객체로 만들어 낸다 — 참조가 아니라
  // ldongCode 값 하나만 꺼내 의존성으로 써야 매 렌더마다 다시 불러오지 않는다.
  const regionCode = region?.ldongCode ?? null;
  useEffect(() => {
    // 지역이 없으면 조회할 게 없어 건너뛴다 — 이전 지역의 카운트가 잠깐 남아있어도
    // 무해하다(과하게 막지만 않으면 된다는 원칙, 실제로는 헤더 기본값 덕에 지역이
    // 비는 경우가 거의 없다). 여기서 setState로 미리 비우면 effect 본문 동기
    // setState 린트 규칙에 걸린다(apps/web/CLAUDE.md) — 리셋은 이벤트 핸들러에서만.
    if (!regionCode) return;
    let alive = true;
    getThemeAvailability(regionCode)
      .then((res) => {
        if (!alive) return;
        setThemeCounts(Object.fromEntries(res.themes.map((t) => [t.theme, t.count])));
      })
      .catch(() => {
        if (alive) setThemeCounts(null);
      });
    return () => {
      alive = false;
    };
  }, [regionCode]);
  const selectableThemes = themeCounts
    ? ALLOWED_THEMES.filter((theme) => (themeCounts[theme] ?? 0) >= MIN_THEME_PLACES)
    : ALLOWED_THEMES;

  // 파싱/기회카드 제안이 새로 도착할 때마다 "비어 있는 필드만" 채운다. key
  // 리마운트를 쓰지 않으므로 사용자가 이미 고친 값은 그대로 남는다. effect 본문
  // 동기 setState는 린트가 막으므로(apps/web/CLAUDE.md), React 공식 "prop 변화에
  // 맞춰 state 조정" 패턴대로 렌더 중 비교 후 setState한다. 지역은 페이지가 별도
  // 드롭다운으로 관리하므로 여기서는 손대지 않는다.
  const [appliedAutofill, setAppliedAutofill] =
    useState<ParsedConditions | null>(null);
  if (autofill && autofill !== appliedAutofill) {
    setAppliedAutofill(autofill);
    setC((prev) => ({
      ...prev,
      nights: prev.nights ?? autofill.nights,
      days: prev.days ?? autofill.days,
      themes: prev.themes.length ? prev.themes : supportedThemes(autofill.themes),
      mustPlaces: prev.mustPlaces.length
        ? prev.mustPlaces
        : autofill.mustPlaces,
      excludePlaces: prev.excludePlaces.length
        ? prev.excludePlaces
        : autofill.excludePlaces,
      // 하나라도 체크돼 있으면 사용자가 손댄 것으로 보고 전체를 유지한다.
      flags: Object.values(prev.flags).some(Boolean)
        ? prev.flags
        : { ...prev.flags, ...autofill.flags },
    }));
    // 대상 칩은 비어 있을 때만 기회 카드 값을 복원한다.
    if (!companion && autofill.audience) {
      const parsedAudience = parseAudience(autofill.audience);
      setCompanion(parsedAudience.companion);
    }
  }

  const audience = composeAudience(companion);
  // 후보 3안의 공통 일정 용량을 넘는 필수 장소는 코스로 보장할 수 없다.
  const maxMustPlaces = c.nights !== null && c.nights > 0 ? 9 : 4;
  const periodMissing = c.nights === null || c.days === null;
  const periodInvalid =
    !periodMissing && c.days !== null && c.nights !== null
      ? c.days !== c.nights + 1
      : false;

  /**
   * 접근성 관련 단어가 새로 나타나면 무장애를 추가한다(있던 선택은 안 건드림
   * — 합집합이라 사용자가 나중에 직접 빼면 그대로 빠진다).
   */
  function handleExtraNoteChange(next: string) {
    setExtraNote(next);
    if (
      ACCESSIBILITY_INTENT.test(next) &&
      !ACCESSIBILITY_INTENT.test(extraNote)
    ) {
      setC((prev) => ({
        ...prev,
        themes: prev.themes.includes("무장애")
          ? prev.themes
          : [...prev.themes, "무장애"],
        flags: { ...prev.flags, 무장애: true },
      }));
    }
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
        setSubmitAttempted(true);
        const confirmed = toConfirmedConditions(c, region, audience, extraNote);
        if (!confirmed) {
          setSubmitError("지역과 기간을 확인한 뒤 상품을 생성해 주세요.");
          return;
        }
        setSubmitError(null);
        onSubmit(confirmed);
      }}
    >
      <Field
        label="기간"
        error={
          periodMissing && submitAttempted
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
            onChange={(v) =>
              setC({
                ...c,
                nights: v,
                flags: { ...c.flags, 숙박포함: v !== null && v > 0 },
              })
            }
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
          <ToggleChip active={c.themes.length === 0} onClick={() => setC({ ...c, themes: [] })}>
            전체
          </ToggleChip>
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
                const theme = supportedThemes([e.target.value])[0];
                if (theme && !c.themes.includes(theme)) {
                  setC({ ...c, themes: [...c.themes, theme] });
                }
              }}
              className="h-8 cursor-pointer rounded-full border border-dashed border-primary bg-surface px-2 text-xs font-medium text-primary outline-none focus:border-primary"
            >
              <option value="">＋ 테마 추가</option>
              {PROPOSAL_THEME_OPTIONS.filter(({ value }) => !c.themes.includes(value)).map(
                ({ value, label }) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ),
              )}
            </select>
          </label>
        </span>
        <div className="flex flex-col gap-1">
          <span className="flex flex-wrap gap-1.5">
            <ToggleChip active={c.themes.length === 0} onClick={() => setC({ ...c, themes: [] })}>전체</ToggleChip>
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
                disabled={
                  selectableThemes.filter((theme) => !c.themes.includes(theme))
                    .length === 0
                }
                onChange={(e) => {
                  if (e.target.value && !c.themes.includes(e.target.value)) {
                    setC({ ...c, themes: [...c.themes, e.target.value] });
                  }
                }}
                className="h-8 cursor-pointer rounded-full border border-dashed border-primary bg-surface px-2 text-xs font-medium text-primary outline-none focus:border-primary disabled:cursor-not-allowed disabled:opacity-45"
              >
                <option value="">＋ 테마 추가</option>
                {selectableThemes
                  .filter((theme) => !c.themes.includes(theme))
                  .map((theme) => (
                    <option key={theme} value={theme}>
                      {theme}
                      {themeCounts ? `(${themeCounts[theme] ?? 0}곳)` : ""}
                    </option>
                  ))}
              </select>
            </label>
          </span>
          {themeCounts && selectableThemes.length < ALLOWED_THEMES.length && (
            <span className="text-xs text-fg-subtle">
              이 지역에 근거 장소가 충분한 테마만 보여드려요.
            </span>
          )}
        </div>
      </Field>

      <Field label="대상">
        <div className="flex flex-col gap-2">
          <span className="flex flex-wrap gap-1.5">
            <ToggleChip active={companion === null} onClick={() => setCompanion(null)}>
              전체
            </ToggleChip>
            {COMPANION_OPTIONS.map((type) => (
              <ToggleChip
                key={type}
                active={companion === type}
                onClick={() => setCompanion(companion === type ? null : type)}
              >
                {type}
              </ToggleChip>
            ))}
          </span>
        </div>
      </Field>

      <Field
        label="필수 장소"
        error={!region ? "지역을 먼저 선택해 주세요" : undefined}
      >
        <PlaceList
          items={c.mustPlaces}
          addLabel="필수 장소 검색"
          onAdd={() => {
            if (c.mustPlaces.length < maxMustPlaces) setPlacePicker("must");
          }}
          onRemove={(name) =>
            setC({
              ...c,
              mustPlaces: c.mustPlaces.filter((item) => item !== name),
            })
          }
        />
        {c.mustPlaces.length >= maxMustPlaces && (
          <p className="mt-1 text-xs text-warning-text">
            필수 장소는 현재 일정에서 보장 가능한 {maxMustPlaces}곳까지 선택할 수 있습니다.
          </p>
        )}
      </Field>

      <Field
        label="제외 장소"
        error={!region ? "지역을 먼저 선택해 주세요" : undefined}
      >
        <PlaceList
          items={c.excludePlaces}
          addLabel="제외 장소 검색"
          disabled={!region}
          onAdd={() => setPlacePicker("exclude")}
          onRemove={(name) =>
            setC({
              ...c,
              excludePlaces: c.excludePlaces.filter((item) => item !== name),
            })
          }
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
              {CONDITION_FLAG_LABELS[key] ?? key}
            </label>
          ))}
        </div>
        <p className="text-xs leading-relaxed text-fg-subtle">
          장애인·이동약자 우선은 공식 데이터로 이용 가능 여부가 확인된 장소만
          우선 조회합니다. API에는 무장애 조건으로 전달됩니다.
        </p>
      </fieldset>

      <Field
        label="추가 메모"
        error={
          extraNoteTooLong ? `너무 깁니다(최대 ${EXTRA_NOTE_MAX}자)` : undefined
        }
      >
        <div className="flex flex-col gap-1">
          <textarea
            value={extraNote}
            onChange={(e) => handleExtraNoteChange(e.target.value)}
            rows={2}
            placeholder={EXTRA_NOTE_EXAMPLE}
            aria-invalid={extraNoteTooLong}
            className={`w-full rounded-md border bg-surface p-2.5 text-sm text-fg outline-none placeholder:text-fg-subtle focus:border-primary ${
              extraNoteTooLong ? "border-danger" : "border-line-strong"
            }`}
          />
          <span className="flex items-center justify-between text-xs text-fg-subtle">
            <span>
              위 항목에 없는 내용만 적어 주세요 (선택) — 상품 생성 시 참고로만
              반영돼요
            </span>
            <span
              className={`tabular ${extraNoteTooLong ? "text-danger" : ""}`}
              data-numeric
            >
              {extraNote.length}/{EXTRA_NOTE_MAX}
            </span>
          </span>
        </div>
      </Field>

      <div className="flex justify-end">
        <Button
          type="submit"
          variant="primary"
          size="lg"
          disabled={
            !region ||
            periodMissing ||
            periodInvalid ||
            extraNoteTooLong ||
            submitDisabled
          }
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
        regionCode={region?.ldongCode ?? ""}
        onPick={(place) => {
          if (placePicker) addPlace(placePicker, place.name);
        }}
        onClose={() => setPlacePicker(null)}
      />
    </form>
  );
}

/** 나이대·동반유형 칩. 색만으로 선택 여부를 나타내지 않도록 체크 아이콘을 함께 쓴다 */
function ToggleChip({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-medium ${
        active
          ? "border-primary bg-primary-subtle text-primary"
          : "border-line-strong bg-surface text-fg-muted hover:border-primary"
      }`}
    >
      {active && <CheckIcon size={12} weight="bold" aria-hidden />}
      {children}
    </button>
  );
}

/** 장소 조건을 칩으로 보여주고 검색 모달에서 추가할 수 있게 하는 편집 영역이다. */
function PlaceList({
  items,
  addLabel,
  disabled,
  onAdd,
  onRemove,
}: {
  items: string[];
  addLabel: string;
  disabled?: boolean;
  onAdd: () => void;
  onRemove: (name: string) => void;
}) {
  return (
    <span className="flex flex-wrap items-center gap-1.5">
      {items.map((name) => (
        <span
          key={name}
          className="inline-flex items-center gap-1 rounded-full bg-unverified-bg px-2.5 py-1 text-xs text-fg"
        >
          {name}
          <button
            type="button"
            onClick={() => onRemove(name)}
            aria-label={`${name} 제거`}
          >
            <XIcon size={12} weight="bold" aria-hidden />
          </button>
        </span>
      ))}
      <Button type="button" size="sm" disabled={disabled} onClick={onAdd}>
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
