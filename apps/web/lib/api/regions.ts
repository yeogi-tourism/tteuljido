import { fetchJson, USE_MOCK } from "../fetchJson";
import type { RegionsResponse } from "@/types/regions";

/**
 * 광역·기초 2단 (TTJ002). 코드는 **법정동 시군구 5자리**다.
 * 값은 공식 코드표(`한국관광공사_TourAPI_관광지_시군구_코드정보_v1.0.xlsx`) 실측.
 */
const mockRegions: RegionsResponse = {
  regions: [
    { ldongCode: "51110", areaName: "강원특별자치도", sigunguName: "춘천시" },
    { ldongCode: "51150", areaName: "강원특별자치도", sigunguName: "강릉시" },
    { ldongCode: "51210", areaName: "강원특별자치도", sigunguName: "속초시" },
    { ldongCode: "46720", areaName: "전라남도", sigunguName: "곡성군" },
    { ldongCode: "46130", areaName: "전라남도", sigunguName: "여수시" },
    { ldongCode: "47130", areaName: "경상북도", sigunguName: "경주시" },
  ],
};

export async function getRegions(): Promise<RegionsResponse> {
  if (USE_MOCK) return mockRegions;
  return fetchJson<RegionsResponse>("/api/regions");
}
