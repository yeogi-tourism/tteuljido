/**
 * 기획 생성 API와 폼이 공유하는 선택값의 단일 정본.
 * label은 화면 표시, value는 Conditions에 그대로 전송하는 canonical 값이다.
 */
export const PROPOSAL_THEME_OPTIONS = [
  { value: "웰니스", label: "웰니스" },
  { value: "반려동물", label: "반려동물" },
  { value: "무장애", label: "무장애" },
  { value: "걷기", label: "걷기" },
  { value: "캠핑", label: "캠핑" },
] as const;

export type ProposalTheme = (typeof PROPOSAL_THEME_OPTIONS)[number]["value"];

export const AGE_OPTIONS = ["20대", "30대", "40대", "50대+"] as const;
export type AgeOption = (typeof AGE_OPTIONS)[number];

export const COMPANION_OPTIONS = [
  "혼자",
  "친구",
  "부부·커플",
  "가족(아동동반)",
  "반려동반",
  "단체",
] as const;
export type CompanionOption = (typeof COMPANION_OPTIONS)[number];

export const CONDITION_FLAGS = [
  { value: "반려동물", label: "반려동물 동반" },
  { value: "무장애", label: "장애인·이동약자 우선" },
  { value: "숙박포함", label: "숙박 포함" },
  { value: "음식", label: "음식 포함" },
  { value: "체험", label: "체험 포함" },
  { value: "실내대체", label: "실내 대체 필요" },
] as const;

export const CONDITION_FLAG_KEYS = CONDITION_FLAGS.map(({ value }) => value);
export const CONDITION_FLAG_LABELS = Object.fromEntries(
  CONDITION_FLAGS.map(({ value, label }) => [value, label]),
) as Record<string, string>;

export function isAgeOption(value: string): value is AgeOption {
  return (AGE_OPTIONS as readonly string[]).includes(value);
}

export function isCompanionOption(value: string): value is CompanionOption {
  return (COMPANION_OPTIONS as readonly string[]).includes(value);
}

export function supportedThemes(values: readonly string[]): ProposalTheme[] {
  const allowed = new Set<string>(PROPOSAL_THEME_OPTIONS.map(({ value }) => value));
  return Array.from(new Set(values.filter((value): value is ProposalTheme => allowed.has(value))));
}
