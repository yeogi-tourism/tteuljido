import { periodLabel } from "../format";
import type {
  Candidate,
  ItineraryDay,
  Conditions,
  CourseItem,
  DocumentResponse,
  DocumentType,
  ParsedConditions,
  ProposalDetail,
  PromoResponse,
} from "@/types/proposalDetail";

type ParseResponse = { conditions: ParsedConditions; unresolvedFields: string[] };

const FETCHED = "2026-08-06T09:00:00+09:00";
const ev = (evidenceId: string, sourceApi: string, note?: string) => ({
  evidenceId,
  sourceApi,
  fetchedAt: FETCHED,
  reason: "지역 내 중심 관광지 후보이며 주변 음식·숙박과의 연결성이 높음",
  role: "중심 관광지",
  themeFit: [
    { theme: "웰니스", ok: true },
    { theme: "반려동물", ok: null },
  ],
  ...(note ? { note } : {}),
});

export const DEFAULT_CONDITIONS: Conditions = {
  ldongCode: "51110",
  regionLabel: "강원 춘천시",
  nights: 2,
  days: 3,
  themes: ["웰니스", "반려동물"],
  audience: "",
  mustPlaces: [],
  excludePlaces: [],
  flags: {
    반려동물: true,
    무장애: false,
    숙박포함: true,
    음식: true,
    체험: false,
    실내대체: false,
  },
};

/** 데모용 지역 사전. 실제 파싱은 백엔드 LLM 이 한다 */
const REGION_HINTS: { keyword: string; ldongCode: string; label: string }[] = [
  { keyword: "곡성", ldongCode: "12720", label: "전남 곡성군" },
  { keyword: "여수", ldongCode: "46130", label: "전남 여수시" },
  { keyword: "춘천", ldongCode: "51110", label: "강원 춘천시" },
  { keyword: "강릉", ldongCode: "51150", label: "강원 강릉시" },
  { keyword: "경주", ldongCode: "47130", label: "경북 경주시" },
];

const THEME_HINTS = ["웰니스", "반려동물", "무장애", "걷기", "미식", "야간", "역사", "해양"];

/**
 * 자연어에서 지역·기간·테마를 뽑는 시늉을 한다.
 * 입력을 무시하고 고정값을 돌려주면 데모에서 "곡성"을 넣어도 춘천이 나온다.
 *
 * 대상(audience)은 일부러 비워 둔다 — 임의 확정값 채우기 금지 (TTJ035).
 */
export function mockParse(text = ""): ParseResponse {
  const region = REGION_HINTS.find((r) => text.includes(r.keyword));
  const themes = THEME_HINTS.filter((t) => text.includes(t));

  const nightMatch = text.match(/(\d+)\s*박/);
  const dayMatch = text.match(/(\d+)\s*일/);
  const sameDay = /당일치기|당일/.test(text);

  const nights = sameDay ? 0 : nightMatch ? Number(nightMatch[1]) : DEFAULT_CONDITIONS.nights;
  const days = sameDay ? 1 : dayMatch ? Number(dayMatch[1]) : nights + 1;

  return {
    conditions: {
      ...DEFAULT_CONDITIONS,
      ldongCode: region?.ldongCode ?? DEFAULT_CONDITIONS.ldongCode,
      regionLabel: region?.label ?? DEFAULT_CONDITIONS.regionLabel,
      nights,
      days,
      themes: themes.length ? themes : DEFAULT_CONDITIONS.themes,
      // Conditions.audience는 optional(string|undefined)이라 ParsedConditions가
      // 요구하는 string|null과 안 맞는다 — 여기서만 명시적으로 null로 맞춘다.
      audience: null,
      flags: {
        ...DEFAULT_CONDITIONS.flags,
        무장애: text.includes("무장애"),
        반려동물: text.includes("반려동물"),
        숙박포함: nights > 0,
      },
    },
    unresolvedFields: ["audience"],
  };
}

const course = (
  contentId: string,
  day: number,
  slot: CourseItem["slot"],
  placeName: string,
  category: CourseItem["category"] = "관광지",
  unverified: string[] = [],
): CourseItem => ({
  id: `${day}-${slot}-${placeName}`,
  day,
  slot,
  contentId,
  placeName,
  category,
  evidence: ev(
    `ev-${contentId}`,
    "국문 관광정보",
    unverified.length ? `${unverified.join(", ")} 미확인` : undefined,
  ),
  evidenceIds: [`ev-${contentId}`],
  unverified,
  isPinned: false,
  distanceFromPreviousKm: null,
});

/** 지역별 코스. 곡성은 지자체 데모 시나리오라 별도로 둔다 */
const COURSE_BY_AREA: Record<string, CourseItem[]> = {
  "12720": [
    course("2733967", 1, "오전", "섬진강 기차마을", "관광지", ["운영시간"]),
    course("2612345", 1, "오후", "곡성 침실습지"),
    course("1252001", 2, "오전", "도림사 계곡", "관광지", ["요금"]),
    course("1252002", 2, "오후", "곡성 전통시장", "쇼핑"),
  ],
  "51110": [
    course("1251001", 1, "오전", "남이섬", "관광지", ["운영시간"]),
    course("12507", 1, "오후", "소양강 스카이워크"),
    course("12508", 2, "오전", "제이드가든", "관광지", ["요금"]),
    course("1251004", 2, "오후", "춘천 닭갈비골목", "음식점"),
  ],
};

/**
 * 후보 3안을 조건에서 만든다.
 * 고정 배열이면 곡성 당일치기를 요청해도 춘천 2박3일 일정이 나온다 — 데모가 깨진다.
 * 실제 후보 생성은 백엔드 LLM + RAG 가 한다.
 */
function buildCandidates(c: Conditions): Candidate[] {
  const base = COURSE_BY_AREA[c.ldongCode] ?? COURSE_BY_AREA["51110"];
  const stays = c.nights > 0;
  const dayCount = Math.max(1, c.days);
  const trim = (n: number) =>
    base.filter((i) => i.day <= dayCount).slice(0, n);

  return [
    {
      id: "cand-a",
      type: "대표 관광지형",
      label: "A 대표관광지형",
      concept: "명소 중심",
      placeCount: stays ? 8 : 4,
      staysIncluded: stays,
      dispersion: "낮음",
      dispersionScore: 62,
      dataCoverage: 90,
      preview: trim(3),
    },
    {
      id: "cand-b",
      type: "체류시간 연장형",
      label: "B 체류연장형",
      concept: stays ? "한 곳 깊게" : "머무는 시간 늘리기",
      placeCount: stays ? 5 : 3,
      staysIncluded: stays,
      dispersion: "중간",
      dispersionScore: 78,
      dataCoverage: 75,
      recommended: true,
      preview: trim(2),
    },
    {
      id: "cand-c",
      type: "방문 분산형",
      label: "C 분산형",
      concept: "외곽 분산",
      placeCount: stays ? 7 : 4,
      staysIncluded: stays,
      dispersion: "높음",
      dispersionScore: 91,
      dataCoverage: 80,
      preview: trim(4),
    },
  ];
}

/**
 * 목록의 상태와 상세를 맞춘다.
 * "편집중"·"확정"인 기획을 열었는데 후보 미선택 상태로 오면 코스 편집 탭이 잠겨,
 * 사용자는 이미 하던 작업을 이어갈 수 없다.
 */
const SAVED_STATE: Record<
  string,
  {
    status: ProposalDetail["status"];
    selected: string | null;
    /** 문서·장소 편집 화면의 고정 시나리오에서 사용할 지역·테마 */
    conditions: Conditions;
  }
> = {
  "prop-001": {
    status: "editing",
    selected: "cand-b",
    conditions: DEFAULT_CONDITIONS,
  },
  "prop-002": {
    status: "confirmed",
    selected: "cand-a",
    conditions: {
      ...DEFAULT_CONDITIONS,
      ldongCode: "46720",
      regionLabel: "전남 곡성군",
      nights: 1,
      days: 2,
      themes: ["걷기"],
      flags: { ...DEFAULT_CONDITIONS.flags, 반려동물: false, 무장애: true },
    },
  },
  "prop-003": {
    status: "draft",
    selected: null,
    conditions: {
      ...DEFAULT_CONDITIONS,
      nights: 0,
      days: 1,
      themes: ["미식", "야간"],
      flags: { ...DEFAULT_CONDITIONS.flags, 반려동물: false, 숙박포함: false },
    },
  },
};

/**
 * 재검증 결과도 조건·코스에서 만든다.
 * 고정 경고를 쓰면 곡성 코스에 춘천 장소 경고가 뜬다.
 * 실제 검증은 백엔드가 PATCH 응답으로 돌려줘야 한다 (TTJ047).
 */
function buildValidation(c: Conditions, course: CourseItem[]) {
  const warnings = [];

  if (c.flags["반려동물"] && course.length > 1) {
    warnings.push({
      id: "w1",
      message: `반려동물 조건 미충족: ${course[1].placeName}`,
      placeName: course[1].placeName,
      alternatives: 3,
    });
  }

  if (c.flags["무장애"] && course.length > 0) {
    warnings.push({
      id: "w-access",
      message: `무장애 정보 미확인: ${course[0].placeName}`,
      placeName: course[0].placeName,
      alternatives: 3,
    });
  }

  if (c.nights > 0) {
    warnings.push({
      id: "w2",
      message: `숙박 미포함 구간 있음 (${c.days}일차)`,
      alternatives: 0,
    });
  }

  return { themeOk: warnings.length === 0, conflicts: [], warnings };
}

/** 화면들이 같은 조건을 보도록 한 곳에서 푼다 */
export function resolveConditions(id: string): Conditions {
  return SAVED_STATE[id]?.conditions ?? DEFAULT_CONDITIONS;
}

/** 상품명 — 생성 시점에 정하고 목록·상세·결과물이 같은 이름을 쓴다 */
export function buildTitle(c: Conditions) {
  const region = c.regionLabel.split(" ").pop() ?? c.regionLabel;
  return `${region} ${c.themes[0] ?? "관광"} ${periodLabel(c)}`;
}

export function mockProposal(id: string): ProposalDetail {
  const saved = SAVED_STATE[id] ?? {
    status: "draft" as const,
    selected: null,
  };
  const conditions = resolveConditions(id);
  const key = conditions.ldongCode;

  // 요청한 일수만큼만 남긴다. 당일치기인데 2일차가 있으면 안 된다
  const course = (COURSE_BY_AREA[key] ?? COURSE_BY_AREA["51110"]).filter(
    (i) => i.day <= Math.max(1, conditions.days),
  );

  return {
    visibility: "private",
    id,
    docNo: "TTJ-2026-0810-01",
    title: buildTitle(conditions),
    status: saved.status,
    conditions,
    candidates: buildCandidates(conditions),
    selectedCandidateId: saved.selected,
    course,
    validation: buildValidation(conditions, course),
  };
}

/** 문서 본문도 조건·코스에서 만든다. 고정 문장이면 곡성 기획에 춘천 문장이 실린다 */
function buildSections(
  c: Conditions,
  course: CourseItem[],
): DocumentResponse["sections"] {
  const region = c.regionLabel.split(" ").pop() ?? c.regionLabel;
  const byDay = Array.from(new Set(course.map((i) => i.day))).sort();

  return [
    {
      heading: "추진 배경",
      bullets: [
        {
          text: `${region} 관광 수요강도 82점 (출처: 관광지 집중률 예측, 2026-08-06)`,
          sub: [
            "전년 대비 방문자 +12.5%",
            `${c.themes[0] ?? "관광"} 관련 관광지 3곳 연관 확인`,
          ],
        },
      ],
    },
    {
      heading: "상품 개요",
      bullets: [
        { text: `${periodLabel(c)} · ${c.themes.join(" + ") || "관광"}` },
        {
          text: `장소 ${course.length}곳, 숙박 ${c.nights > 0 ? "포함" : "미포함"}`,
        },
      ],
    },
    {
      heading: "상품 구성",
      bullets: byDay.map((d) => ({
        text: `${d}일차 — ${course
          .filter((i) => i.day === d)
          .map((i) => `${i.placeName}(${i.slot})`)
          .join(" · ")}`,
        sub: course
          .filter((i) => i.day === d && i.unverified.length > 0)
          .map((i) => `${i.placeName}: ${i.unverified.join(", ")} 확인 필요`),
      })),
    },
    {
      heading: "운영 개요",
      bullets: [
        { text: "권장 운영 시기: 2026년 9월 ~ 10월" },
        {
          text: `예상 소요: ${byDay.length}일 기준 (직선거리 기준, 실제 이동시간 확인 필요)`,
        },
      ],
    },
    {
      heading: "실행 정보",
      bullets: [
        { text: `홍보 포인트 — ${region} ${c.themes[0] ?? "관광"} 코스` },
        {
          text: "운영 리스크 — 성수기 주말 집중률 상승 구간 존재",
          sub: ["집중률 예측값 기준. 실측과 다를 수 있음"],
        },
        { text: "담당자 확인사항 — 운영시간, 요금, 단체 예약, 실제 이동시간" },
      ],
    },
    {
      heading: "향후 계획",
      bullets: [
        { text: "1단계 — 지역 사업자 협의 및 요금·운영시간 실측" },
        { text: "2단계 — 시범 운영 후 방문자 데이터로 코스 조정" },
      ],
    },
  ];
}

export function mockDocument(id: string, type: DocumentType): DocumentResponse {
  const proposal = mockProposal(id);
  const sections = buildSections(proposal.conditions, proposal.course);

  return {
    type,
    // 1p 요약은 앞 두 장만. 개조식·기획서는 전체
    sections: type === "summary" ? sections.slice(0, 3) : sections,
    unverified: ["운영시간", "요금", "실제 이동시간", "예약 가능 여부"],
  };
}

export function mockPromo(): PromoResponse {
  return {
    intro:
      "춘천의 아침은 물안개로 시작합니다. 호수를 따라 천천히 걷는 2박 3일, 반려동물과 함께 쉬어가는 일정입니다.",
    channels: [
      {
        key: "instagram",
        label: "인스타그램",
        body: "물안개 걷히는 춘천의 아침, 천천히 걸어보세요. 반려동물과 함께하는 2박 3일 웰니스 코스.",
        charCount: 138,
        charLimit: 150,
        hashtags: ["#춘천웰니스", "#반려동물동반", "#물안개", "#호수길"],
      },
      {
        key: "blog",
        label: "블로그",
        body: "춘천은 호수의 도시입니다. 이번 코스는 남이섬에서 시작해 소양강 스카이워크로 이어지는 완만한 동선으로 구성했습니다…",
        charCount: 412,
        charLimit: 1000,
      },
      {
        key: "press",
        label: "보도자료",
        body: "춘천시는 웰니스·반려동물 동반 수요 증가에 대응해 2박 3일 체류형 관광상품을 기획했다.",
        charCount: 96,
        charLimit: 300,
      },
      {
        key: "sms",
        label: "문자",
        body: "[춘천여행] 물안개 호수길 2박3일, 반려동물 동반 가능. 자세히 보기 ▶",
        charCount: 62,
        charLimit: 90,
      },
    ],
    cardNews: [
      { title: "표지", body: "물안개 호수길, 춘천 2박 3일" },
      { title: "콘셉트", body: "천천히 걷고 오래 머무는 웰니스" },
      { title: "일정", body: "1일차 남이섬 · 2일차 제이드가든" },
      { title: "장소 소개", body: "남이섬 — 중심 관광지" },
      { title: "유의사항", body: "운영시간·요금은 방문 전 확인 필요" },
    ],
    photos: [
      { name: "남이섬", source: "한국관광공사 관광사진", verified: true },
      { name: "춘천호", source: "관광사진 공모 수상작", verified: true },
      { name: "호수 일출", source: "출처 미확인", verified: false },
    ],
    languages: [
      {
        code: "ko",
        label: "한국어",
        available: true,
        intro: "춘천의 아침은 물안개로 시작합니다.",
      },
      {
        code: "en",
        label: "English",
        available: true,
        intro: "Chuncheon mornings begin in lake mist.",
      },
      { code: "ja", label: "日本語", available: true, intro: "春川の朝は湖の霧から始まります。" },
      { code: "zh", label: "中文", available: false },
    ],
  };
}

/** 관광객용 일정표 — 기획서 기능 5 "일자별 일정·관광지·음식·숙박 후보" */
export function mockItinerary(id: string): ItineraryDay[] {
  const proposal = mockProposal(id);
  const days = Array.from(new Set(proposal.course.map((i) => i.day))).sort();

  return days.map((day) => ({
    day,
    items: [
      ...proposal.course
        .filter((i) => i.day === day)
        .map((i) => ({
          slot: i.slot,
          placeName: i.placeName,
          kind: "관광지" as const,
          unverified: i.unverified,
        })),
      {
        slot: "점심",
        placeName: `${proposal.conditions.regionLabel.split(" ").pop()} 지역 음식점`,
        kind: "음식" as const,
        unverified: ["영업시간"],
      },
      ...(proposal.conditions.nights > 0 && day < days.length
        ? [
            {
              slot: "숙박",
              placeName: "지역 숙박시설",
              kind: "숙박" as const,
              unverified: ["예약 가능 여부", "요금"],
            },
          ]
        : []),
    ],
  }));
}
