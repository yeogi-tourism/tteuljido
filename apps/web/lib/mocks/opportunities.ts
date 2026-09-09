import type { OpportunitiesResponse } from "@/types/opportunities";

/**
 * 백엔드 미완성 구간용. shape 은 `app/opportunities/schema.py` 그대로 유지할 것.
 * 지역 코드는 실제 `REGION` 값이다 — 광주·전남은 2026-07-01 통합으로 `12` 하나다.
 */
const COMPUTED_AT = "2026-08-28T09:12:03.512Z";

export const mockOpportunities: OpportunitiesResponse = {
  cards: [
    {
      id: "3f6c9f21-0000-4000-8000-000000000001",
      regionCode: "51110",
      regionName: "춘천시",
      theme: "웰니스",
      productFormat: "체류시간 연장형",
      score: 82,
      reason:
        "춘천시 — 지역 기회 점수 82.0점(임계치 60 이상). 웰니스 테마 근거 장소 3곳 확인.",
      reviewBy: "2026-09-01",
      read: false,
      computedAt: COMPUTED_AT,
      pitch: null,
      pitchStatus: "skipped",
      notification: { reason: "new_card", createdAt: COMPUTED_AT, scoreDelta: null },
      evidencePlaces: [
        { placeId: "p-12345", name: "남이섬", role: "중심 관광지", sourceApi: "A5", rank: 1 },
        { placeId: null, name: "소양강 스카이워크", role: "연관 관광지", sourceApi: "A5", rank: 2 },
        { placeId: "p-12347", name: "제이드가든", role: "연관 관광지", sourceApi: "A5", rank: 3 },
      ],
    },
    {
      id: "3f6c9f21-0000-4000-8000-000000000002",
      regionCode: "12720",
      regionName: "곡성군",
      theme: null,
      productFormat: "방문 분산형",
      score: 74,
      reason:
        "곡성군 — 집중 위험도 1.42배. 중심 관광지 방문을 인근 연관 장소로 분산할 여지가 있음.",
      reviewBy: "2026-09-14",
      read: false,
      computedAt: COMPUTED_AT,
      pitch: null,
      pitchStatus: "llm_failed",
      notification: {
        reason: "score_changed",
        createdAt: COMPUTED_AT,
        scoreDelta: 12.5,
      },
      evidencePlaces: [
        { placeId: "p-22101", name: "섬진강 기차마을", role: "중심 관광지", sourceApi: "A4", rank: 1 },
        { placeId: null, name: "곡성 침실습지", role: "연관 관광지", sourceApi: "A5", rank: 1 },
      ],
    },
    {
      id: "3f6c9f21-0000-4000-8000-000000000003",
      regionCode: "51110",
      regionName: "춘천시",
      theme: "반려동물",
      productFormat: "체류시간 연장형",
      score: 68,
      reason:
        "춘천시 — 지역 기회 점수 68.0점. 반려동물 테마 근거 장소 5곳 확인(theme_fit=0.19).",
      reviewBy: "2026-08-28",
      read: false,
      computedAt: COMPUTED_AT,
      pitch: "강아지숲과 감자밭을 잇는 반려견 동반 코스로 체류시간을 늘릴 수 있습니다.",
      pitchStatus: "ok",
      notification: null,
      evidencePlaces: [
        { placeId: "p-12401", name: "강아지숲", role: "중심 관광지", sourceApi: "A16", rank: null },
        { placeId: "p-12402", name: "감자밭", role: "연관 관광지", sourceApi: "A16", rank: null },
      ],
    },
    {
      id: "3f6c9f21-0000-4000-8000-000000000004",
      regionCode: "47130",
      regionName: "경주시",
      theme: "무장애",
      productFormat: "체류시간 연장형",
      score: 79,
      reason: "경주시 — 지역 기회 점수 79.0점. 무장애 테마 근거 장소 8곳 확인.",
      reviewBy: "2026-09-20",
      read: true,
      computedAt: COMPUTED_AT,
      pitch: null,
      pitchStatus: null,
      notification: null,
      evidencePlaces: [
        { placeId: "p-31001", name: "불국사", role: "중심 관광지", sourceApi: "A6", rank: null },
      ],
    },
    {
      id: "3f6c9f21-0000-4000-8000-000000000005",
      regionCode: "12130",
      regionName: "여수시",
      theme: "걷기",
      productFormat: "방문 분산형",
      score: 71,
      reason: "여수시 — 집중 위험도 1.35배. 연관 장소로 분산할 여지가 있음.",
      reviewBy: "2026-09-05",
      read: true,
      computedAt: COMPUTED_AT,
      pitch: null,
      pitchStatus: "skipped",
      notification: null,
      evidencePlaces: [
        {
          placeId: null,
          name: "여수 밤바다 해상케이블카",
          role: "중심 관광지",
          sourceApi: "A4",
          rank: 1,
        },
      ],
    },
    {
      id: "3f6c9f21-0000-4000-8000-000000000006",
      regionCode: "51150",
      regionName: "강릉시",
      theme: "캠핑",
      productFormat: "체류시간 연장형",
      score: 66,
      reason: "강릉시 — 지역 기회 점수 66.0점. 캠핑 테마 근거 장소 12곳 확인.",
      reviewBy: "2026-08-30",
      read: true,
      computedAt: COMPUTED_AT,
      pitch: null,
      pitchStatus: "skipped",
      notification: null,
      evidencePlaces: [
        { placeId: "p-32011", name: "안목해변", role: "중심 관광지", sourceApi: "A7", rank: null },
      ],
    },
  ],
};
