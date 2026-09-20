import type { Evidence } from "./evidence";

export type PlaceCategory =
  | "관광지"
  | "문화시설"
  | "축제공연행사"
  | "숙박"
  | "음식점"
  | "레포츠"
  | "쇼핑";

export type CandidateType =
  | "대표 관광지형"
  | "체류시간 연장형"
  | "방문 분산형";

/** POST /api/proposals/parse 로 뽑아낸 조건 (S4) */
export interface Conditions {
  /** 법정동 시군구 5자리 */
  ldongCode: string;
  regionLabel: string;
  nights: number;
  days: number;
  themes: string[];
  /** 대상(고객층) — 조건 폼 UI에서 제거했다. 프론트는 값을 보내지 않는다(optional) */
  audience?: string;
  mustPlaces: string[];
  excludePlaces: string[];
  flags: Record<string, boolean>;
  /** 폼 항목으로 담기 어려운 자유 서술. 500자 이하, 빈 문자열이면 생략(undefined) */
  extraNote?: string;
}

/**
 * POST /api/proposals/parse가 반환하는 확정 전 조건.
 * LLM이 원문에서 찾지 못했거나 REGION DB에서 검증하지 못한 값은 null이며,
 * 실제 상품 생성 요청의 Conditions와 구분해 센티넬 기본값 사용을 막는다.
 */
export interface ParsedConditions {
  ldongCode: string | null;
  regionLabel: string | null;
  nights: number | null;
  days: number | null;
  themes: string[];
  audience: string | null;
  mustPlaces: string[];
  excludePlaces: string[];
  flags: Record<string, boolean>;
}

/** S5 후보 — 비교 축 5개는 TTJ041 명시 항목 그대로. 임의 축 추가 금지 */
export interface Candidate {
  id: string;
  type: CandidateType;
  label: string;
  concept: string;
  placeCount: number;
  staysIncluded: boolean;
  dispersion: "낮음" | "중간" | "높음";
  /** 분산 정도를 0~100 으로도 준다. 라벨만으로는 후보 간 차이가 안 보인다 */
  dispersionScore: number;
  dataCoverage: number;
  /** 데이터 기준으로 시스템이 미는 안. 3안 중 하나에만 붙는다 */
  recommended?: boolean;
  preview: CourseItem[];
}

export interface CourseItem {
  id: string;
  day: number;
  slot: "오전" | "오후" | "저녁";
  /** 한국관광공사 장소 동일성의 기준 */
  contentId: string;
  placeName: string;
  category: PlaceCategory;
  evidence: Evidence;
  /** 상품 생성에 실제로 사용한 RAG 근거 ID */
  evidenceIds: string[];
  /** 확정할 수 없는 항목 (운영시간·요금·예약·이동시간) */
  unverified: string[];
  /** 필수 장소 또는 사용자가 직접 편집해 부분 재생성에서 유지할 장소 */
  isPinned: boolean;
  /** 같은 날짜 직전 장소와의 직선거리. 실제 도로 이동시간이 아니다 */
  distanceFromPreviousKm: number | null;
}

export interface ValidationWarning {
  id: string;
  message: string;
  /**
   * 이 경고가 가리키는 장소. 그 장소가 일정에서 빠지면 경고가 해소된다.
   * 장소와 무관한 경고(숙박 미포함 등)는 비워 두고, 사용자가 확인해야만 넘어간다.
   */
  placeName?: string | null;
  /** 대체 후보 개수. 0 이면 [보기] 숨김 */
  alternatives: number;
}

export interface ProposalValidation {
  themeOk: boolean;
  conflicts: string[];
  warnings: ValidationWarning[];
}

export interface GenerationProgress {
  stage: "queued" | "evidence" | "generation" | "planning" | "saving" | "completed" | "failed";
  message: string;
  proposalId?: string;
  error?: { code: string; message: string };
}

export interface ProposalDetail {
  id: string;
  /** 사람이 읽는 관리번호. 목록의 docNo 와 같은 값 */
  docNo: string;
  title: string;
  status: "draft" | "selected" | "editing" | "confirmed";
  visibility: "private" | "public";
  conditions: Conditions;
  candidates: Candidate[];
  selectedCandidateId: string | null;
  course: CourseItem[];
  validation: ProposalValidation;
  conditionSummary?: { applied: string[]; relaxed: string[]; excludedPlaceCount: number } | null;
  /** 정확 일치가 없어 서버가 지역을 유지한 채 완화한 조건 목록. */
  relaxedConditions?: string[];
  /** 조건 완화가 적용됐을 때 사용자에게 그대로 알릴 안내 문구. */
  fallbackMessage?: string | null;
}

/** S7 문서 — 기획서 기능 5·6 (관광상품 기획서 / 공무원용 보고자료) */
export type DocumentType = "full";

export interface DocumentSection {
  heading: string;
  bullets: { text: string; sub?: string[] }[];
}

export interface DocumentResponse {
  type: DocumentType;
  sections: DocumentSection[];
  unverified: string[];
}

/** S7 홍보 — 채널은 응답 순서대로 동적 렌더링 (프론트 하드코딩 금지) */
export interface PromoChannel {
  key: string;
  label: string;
  body: string;
  charCount: number;
  charLimit: number;
  hashtags?: string[];
}

export interface PromoResponse {
  intro: string;
  channels: PromoChannel[];
  cardNews: { title: string; body: string; imageUrl?: string | null; imageAlt?: string | null; imageMediaId?: string | null }[];
  /**
   * 코스 장소의 관광사진 후보 (A9·A12). 키 이름은 `app/documents/service.py::_photos`
   * 가 만드는 dict 그대로다 — 응답이 `list[dict]` 라 스키마가 이름을 잡아 주지 않는다.
   */
  photos: {
    contentId: string;
    placeName: string;
    title: string;
    mediaId: string;
    url: string | null;
    thumbUrl: string | null;
    sourceApi: string;
    photographer: string | null;
    shotLocation: string | null;
    verified: boolean;
    autoSelected: boolean;
    note: string | null;
  }[];
  /**
   * 공식 다국어 관광정보 기반 홍보 페이지 (기획서 기능 7).
   * 없는 언어는 감추지 않고 "미제공"으로 표시한다 (TTJ056).
   * 키 이름은 `_languages` 가 만드는 dict 그대로다(위 `photos` 와 같은 이유).
   */
  languages: {
    lang: string;
    sourceApi: string;
    availablePlaces: number;
    totalPlaces: number;
    items: {
      contentId: string;
      placeName: string;
      available: boolean;
      title: string | null;
      titleEn: string | null;
      overview: string | null;
      url: string | null;
      reason: string | null;
    }[];
  }[];
}

/** 관광객용 일정표 (기획서 기능 5 "상품 구성", 기능 7 "일정표") */
export interface ItineraryDay {
  day: number;
  date?: string;
  items: {
    slot: string;
    placeName: string;
    kind: string;
    note?: string;
    unverified: string[];
  }[];
}
