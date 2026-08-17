/**
 * 계정·권한 타입 (TTJ067~071).
 * 백엔드 `api-contract.md` 4장 응답 shape 과 1:1.
 */

/** 회사 유형 — 산출물 기본 묶음이 갈린다 (requirements.md 4.2) */
export type OrgType = "gov" | "dmo" | "agency" | "durae";

/** 지자체 축은 보고서, 여행사 축은 운영기획서·홍보 */
export type DocPreset = "admin" | "business";

/** 권한은 2개뿐. 직급(title)은 권한이 아니라 표시값이다 */
export type Role = "admin" | "member";

export type AccountStatus = "active" | "suspended";

/** 회사 — 계약 단위. 운영자가 시드로 등록한다 (TTJ067) */
export interface Org {
  /** 회사코드. 대소문자 무시하고 대문자로 정규화해 보관 */
  code: string;
  name: string;
  orgType: OrgType;
  /** 관할 지역 — 로그인 직후 지역 셀렉터 초기값 (TTJ002) */
  areaCode: string;
  sigunguCode: string;
}

export interface User {
  id: string;
  loginId: string;
  name: string;
  /** 부서는 회사가 아니라 사람에 붙는다 (data-model.md 1-A) */
  department: string;
  /** 과장·주임 — 문서 발신 명의에만 쓰인다 */
  title: string;
  role: Role;
  /** true 면 비밀번호 변경 외 모든 기능이 막힌다 (TTJ070) */
  mustChangePassword: boolean;
}

/** 조직 관리 화면의 목록 행 (TTJ069) */
export interface Member extends User {
  status: AccountStatus;
  lastLoginAt: string | null;
}

export interface Session {
  user: User;
  org: Org;
}

export interface LoginRequest {
  orgCode: string;
  loginId: string;
  password: string;
}

export interface MembersResponse {
  members: Member[];
}

export interface CreateMemberRequest {
  loginId: string;
  name: string;
  department: string;
  title: string;
  role: Role;
}

/**
 * 임시 비밀번호는 이 응답에서 **한 번만** 나온다.
 * 서버는 해시만 저장하므로 이후 어떤 조회로도 복원할 수 없다 (functional-spec.md F-A3).
 */
export interface CreateMemberResponse {
  member: Member;
  temporaryPassword: string;
}

export interface ResetPasswordResponse {
  temporaryPassword: string;
}

export interface OrgTypeMeta {
  value: OrgType;
  label: string;
  preset: DocPreset;
}

export const ORG_TYPES: OrgTypeMeta[] = [
  { value: "gov", label: "지자체", preset: "admin" },
  { value: "dmo", label: "관광재단·DMO", preset: "admin" },
  { value: "agency", label: "여행사", preset: "business" },
  { value: "durae", label: "관광두레", preset: "business" },
];

export function docPresetOf(orgType: OrgType): DocPreset {
  return ORG_TYPES.find((o) => o.value === orgType)?.preset ?? "admin";
}

/** 문서 발신 명의 — 저장하지 않고 조합한다 (data-model.md 1-A) */
export function signatureOf(session: Session): string {
  const { org, user } = session;
  return [org.name, user.department, user.title, user.name]
    .filter(Boolean)
    .join(" ");
}
