/** GET /api/regions — 광역·기초 2단 (TTJ002) */
export interface Region {
  /**
   * **법정동 시군구 5자리.** 예 `"51110"`(춘천시), `"46720"`(곡성군).
   * 앞 2자리가 시도라 별도 필드를 두지 않는다 — `areaCodeOf()` 로 자른다.
   * 구 한국관광공사 코드(`32/1`)는 쓰지 않는다: 공공API 16종 중 7종이 그 체계를
   * 받지 않는다 (`docs/spec/external-api-spec.md` 5장).
   */
  ldongCode: string;
  areaName: string;
  sigunguName: string;
}

export interface RegionsResponse {
  regions: Region[];
}

/** 지역 셀렉터 선택값. 전 화면 공유, 세션 유지 */
export interface SelectedRegion {
  ldongCode: string;
  label: string;
}

/** 법정동 시도 2자리. 지도(`koreaProvinces.ts`)의 `areaCode` 와 같은 값이다 */
export function areaCodeOf(ldongCode: string): string {
  return ldongCode.slice(0, 2);
}

export const DEFAULT_SIGUNGU_BY_AREA: Record<string, string> = {
  "서울특별시": "종로구",
  "부산광역시": "수영구",
  "대구광역시": "중구",
  "인천광역시": "제물포구",
  "광주광역시": "동구",
  "대전광역시": "유성구",
  "울산광역시": "동구",
  "세종특별자치시": "세종동 일대",
  "경기도": "수원시",
  "강원특별자치도": "춘천시",
  "충청북도": "청주시",
  "충청남도": "천안시",
  "전북특별자치도": "전주시",
  "전라남도": "여수시",
  "경상북도": "경주시",
  "경상남도": "거제시",
  "제주특별자치도": "서귀포시",
};
