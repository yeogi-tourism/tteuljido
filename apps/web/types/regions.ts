/** GET /api/regions — 광역·기초 2단 (TTJ002) */
export interface Region {
  areaCode: string;
  areaName: string;
  sigunguCode: string;
  sigunguName: string;
}

export interface RegionsResponse {
  regions: Region[];
}

/** 지역 셀렉터 선택값. 전 화면 공유, 세션 유지 */
export interface SelectedRegion {
  areaCode: string;
  sigunguCode: string;
  label: string;
}
