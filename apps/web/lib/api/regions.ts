import { fetchJson, USE_MOCK } from "../fetchJson";
import type { RegionsResponse } from "@/types/regions";

/** 광역·기초 2단 (TTJ002). 코드는 한국관광공사 API 기준 그대로 */
const mockRegions: RegionsResponse = {
  regions: [
    { areaCode: "32", areaName: "강원", sigunguCode: "1", sigunguName: "춘천시" },
    { areaCode: "32", areaName: "강원", sigunguCode: "2", sigunguName: "강릉시" },
    { areaCode: "32", areaName: "강원", sigunguCode: "5", sigunguName: "속초시" },
    { areaCode: "38", areaName: "전남", sigunguCode: "7", sigunguName: "곡성군" },
    { areaCode: "38", areaName: "전남", sigunguCode: "13", sigunguName: "여수시" },
    { areaCode: "35", areaName: "경북", sigunguCode: "3", sigunguName: "경주시" },
  ],
};

export async function getRegions(): Promise<RegionsResponse> {
  if (USE_MOCK) return mockRegions;
  return fetchJson<RegionsResponse>("/api/regions");
}
