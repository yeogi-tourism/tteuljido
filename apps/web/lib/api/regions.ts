import { fetchJson, USE_MOCK } from "../fetchJson";
import type { RegionsResponse } from "@/types/regions";

/**
 * 광역·기초 2단 (TTJ002). 코드는 **법정동 시군구 5자리**다.
 *
 * 값은 로컬 DB `REGION`(`ldongCode2` 실시간 호출로 적재) 실측이다. xlsx 코드표를
 * 근거로 삼으면 안 된다 — 2026-07-01 전남광주통합특별시 출범(광주 `29` + 전남 `46`
 * → `12`) 이전 스냅샷이라 곡성·여수가 존재하지 않는 코드로 남는다.
 */
const mockRegions: RegionsResponse = {
  regions: [
    { ldongCode: "51110", areaName: "강원특별자치도", sigunguName: "춘천시" },
    { ldongCode: "51150", areaName: "강원특별자치도", sigunguName: "강릉시" },
    { ldongCode: "51210", areaName: "강원특별자치도", sigunguName: "속초시" },
    { ldongCode: "12720", areaName: "전남광주통합특별시", sigunguName: "곡성군" },
    { ldongCode: "12130", areaName: "전남광주통합특별시", sigunguName: "여수시" },
    { ldongCode: "47130", areaName: "경상북도", sigunguName: "경주시" },
  ],
};

export async function getRegions(): Promise<RegionsResponse> {
  if (USE_MOCK) return mockRegions;
  return getActualRegions();
}

/**
 * 조건 편집처럼 실제 REGION 검증값이 필요한 화면에서 사용하는 지역 조회다.
 * 전역 mock 설정과 무관하게 서버의 지역 마스터를 읽고 세션 쿠키를 전달한다.
 */
export async function getActualRegions(): Promise<RegionsResponse> {
  return fetchJson<RegionsResponse>("/api/regions", {
    credentials: "include",
  });
}
