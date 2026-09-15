import { fetchJson } from "../fetchJson";
import type { Evidence } from "@/types/evidence";
import type { PlaceCategory } from "@/types/proposalDetail";

/** 실제 PLACE·PLACE_CHUNK 근거가 함께 있는 편집 후보만 표현한다. */
export interface Place {
  contentId: string;
  name: string;
  category: PlaceCategory;
  rerankScore: number;
  evidence: Evidence;
  unverified: string[];
}

export async function searchPlaces(
  q: string,
  regionCode: string,
  category?: string,
  excludeContentIds: string[] = [],
): Promise<{ places: Place[] }> {
  const params = new URLSearchParams({ q, regionCode, limit: "20" });
  if (category) params.set("category", category);
  if (excludeContentIds.length) params.set("exclude", excludeContentIds.join(","));
  return fetchJson<{ places: Place[] }>(`/api/places?${params}`);
}

export async function getAlternatives(
  proposalId: string,
  itemId: string,
): Promise<{ places: Place[] }> {
  const result = await fetchJson<{ alternatives: Place[] }>(
    `/api/proposals/${proposalId}/course/${encodeURIComponent(itemId)}/alternatives`,
  );
  return { places: result.alternatives };
}
