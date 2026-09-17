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
    { ldongCode: "11110", areaName: "서울특별시", sigunguName: "종로구" },
    { ldongCode: "26500", areaName: "부산광역시", sigunguName: "수영구" },
    { ldongCode: "27110", areaName: "대구광역시", sigunguName: "중구" },
    { ldongCode: "28125", areaName: "인천광역시", sigunguName: "제물포구" },
    { ldongCode: "12210", areaName: "광주광역시", sigunguName: "동구" },
    { ldongCode: "30200", areaName: "대전광역시", sigunguName: "유성구" },
    { ldongCode: "31110", areaName: "울산광역시", sigunguName: "동구" },
    { ldongCode: "36110", areaName: "세종특별자치시", sigunguName: "세종동 일대" },
    { ldongCode: "41110", areaName: "경기도", sigunguName: "수원시" },
    { ldongCode: "51110", areaName: "강원특별자치도", sigunguName: "춘천시" },
    { ldongCode: "43110", areaName: "충청북도", sigunguName: "청주시" },
    { ldongCode: "44130", areaName: "충청남도", sigunguName: "천안시" },
    { ldongCode: "52110", areaName: "전북특별자치도", sigunguName: "전주시" },
    { ldongCode: "12130", areaName: "전라남도", sigunguName: "여수시" },
    { ldongCode: "47130", areaName: "경상북도", sigunguName: "경주시" },
    { ldongCode: "48310", areaName: "경상남도", sigunguName: "거제시" },
    { ldongCode: "50130", areaName: "제주특별자치도", sigunguName: "서귀포시" },
    { ldongCode: "51130", areaName: "강원특별자치도", sigunguName: "원주시" },
    { ldongCode: "51150", areaName: "강원특별자치도", sigunguName: "강릉시" },
    { ldongCode: "51170", areaName: "강원특별자치도", sigunguName: "동해시" },
    { ldongCode: "51190", areaName: "강원특별자치도", sigunguName: "태백시" },
    { ldongCode: "51210", areaName: "강원특별자치도", sigunguName: "속초시" },
    { ldongCode: "51230", areaName: "강원특별자치도", sigunguName: "삼척시" },
    { ldongCode: "51720", areaName: "강원특별자치도", sigunguName: "홍천군" },
    { ldongCode: "51730", areaName: "강원특별자치도", sigunguName: "횡성군" },
    { ldongCode: "51750", areaName: "강원특별자치도", sigunguName: "영월군" },
    { ldongCode: "51760", areaName: "강원특별자치도", sigunguName: "평창군" },
    { ldongCode: "51770", areaName: "강원특별자치도", sigunguName: "정선군" },
    { ldongCode: "51780", areaName: "강원특별자치도", sigunguName: "철원군" },
    { ldongCode: "51790", areaName: "강원특별자치도", sigunguName: "화천군" },
    { ldongCode: "51800", areaName: "강원특별자치도", sigunguName: "양구군" },
    { ldongCode: "51810", areaName: "강원특별자치도", sigunguName: "인제군" },
    { ldongCode: "51820", areaName: "강원특별자치도", sigunguName: "고성군" },
    { ldongCode: "51830", areaName: "강원특별자치도", sigunguName: "양양군" },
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
  const response = await fetchJson<RegionsResponse>("/api/regions", {
    credentials: "include",
  });
  return {
    regions: response.regions
      // 통합 특별시의 기존 시·군·구는 제출 대상인 광주 동구·전남 여수시만
      // 남겨 화면 권역 선택과 실제 API 코드가 어긋나지 않게 한다.
      .filter(
        (region) =>
          region.areaName !== "전남광주통합특별시" ||
          region.ldongCode === "12210" ||
          region.ldongCode === "12130",
      )
      .map((region) => {
      if (region.ldongCode === "12210") {
        return { ...region, areaName: "광주광역시", sigunguName: "동구" };
      }
      if (region.ldongCode === "12130") {
        return { ...region, areaName: "전라남도", sigunguName: "여수시" };
      }
      if (region.ldongCode === "36110") {
        return { ...region, sigunguName: "세종동 일대" };
      }
      return region;
      }),
  };
}
