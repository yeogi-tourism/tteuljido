import { fetchJson, USE_MOCK } from "../fetchJson";
import { mockCompare, mockTrends } from "../mocks/trends";
import type { CompareResponse, TrendsResponse } from "@/types/trends";

/** 백엔드 app/trends/ 와 1:1 대응 */
export async function getTrends(ldongCode: string): Promise<TrendsResponse> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 500));
    return mockTrends(ldongCode);
  }
  const params = new URLSearchParams({ regionCode: ldongCode });
  return fetchJson<TrendsResponse>(`/api/trends?${params}`);
}

/** 최대 3개 지역 비교 (TTJ018). 정규화된 값으로 온다 */
export async function getTrendsCompare(
  regionCodes: string[],
): Promise<CompareResponse> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 450));
    return mockCompare(regionCodes);
  }
  return fetchJson<CompareResponse>(
    `/api/trends/compare?regionCodes=${regionCodes.join(",")}`,
  );
}
