import { fetchJson, USE_MOCK } from "../fetchJson";
import type { Evidence } from "@/types/evidence";
import type { PlaceCategory } from "@/types/proposalDetail";

/** GET /api/places — 장소 검색 (api-contract.md 1장). 교체·추가에서 쓴다 */
export interface Place {
  contentId: string;
  name: string;
  category: PlaceCategory;
  evidence: Evidence;
  /** 공공데이터로 확정할 수 없는 항목 */
  unverified: string[];
}

const FETCHED = "2026-08-06T09:00:00+09:00";

const MOCK_PLACE_DATA: Omit<Place, "evidence">[] = [
  { contentId: "12501", name: "김유정문학촌", category: "문화시설", unverified: ["운영시간"] },
  { contentId: "12502", name: "의암호 자전거길", category: "레포츠", unverified: [] },
  { contentId: "12503", name: "청평사", category: "관광지", unverified: ["요금"] },
  { contentId: "12504", name: "구곡폭포", category: "관광지", unverified: ["운영시간", "요금"] },
  { contentId: "12505", name: "춘천 애니메이션박물관", category: "문화시설", unverified: ["예약"] },
  { contentId: "12506", name: "강촌레일파크", category: "레포츠", unverified: ["예약"] },
  { contentId: "12507", name: "소양강 스카이워크", category: "관광지", unverified: [] },
  { contentId: "12508", name: "제이드가든", category: "관광지", unverified: ["요금"] },
  { contentId: "12509", name: "춘천 실내빙상장", category: "레포츠", unverified: ["운영시간"] },
  { contentId: "12510", name: "국립춘천박물관", category: "문화시설", unverified: [] },
];

const MOCK_PLACES: Place[] = MOCK_PLACE_DATA.map((p) => ({
  ...p,
  evidence: {
    evidenceId: `ev-place-${p.contentId}`,
    sourceApi: "국문 관광정보",
    fetchedAt: FETCHED,
    ...(p.unverified.length ? { note: `${p.unverified.join(", ")} 미확인` } : {}),
  },
}));

export async function searchPlaces(q: string): Promise<{ places: Place[] }> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 350));
    const needle = q.trim();
    return {
      places: needle
        ? MOCK_PLACES.filter(
            (p) => p.name.includes(needle) || p.category.includes(needle),
          )
        : MOCK_PLACES.slice(0, 6),
    };
  }
  return fetchJson<{ places: Place[] }>(
    `/api/places?q=${encodeURIComponent(q)}&limit=20`,
  );
}

/**
 * 같은 유형의 대체 후보 (TTJ045). 후보에도 근거를 그대로 표시해야 하므로 evidence 를 들고 온다.
 *
 * 교체 대상 자신은 제외한다 — 목록에 자기가 있으면 "교체"가 아니다.
 * 같은 유형 후보가 3곳이 안 되면 다른 유형으로 채운다. 후보가 0곳이면
 * 사용자는 경고를 해소할 방법이 없어진다.
 */
export async function getAlternatives(
  category: string,
  excludeName?: string,
): Promise<{ places: Place[] }> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 350));
    const pool = MOCK_PLACES.filter((p) => p.name !== excludeName);
    const same = pool.filter((p) => p.category === category);
    const others = pool.filter((p) => p.category !== category);
    return { places: [...same, ...others].slice(0, 3) };
  }
  const params = new URLSearchParams({ category, limit: "3" });
  if (excludeName) params.set("exclude", excludeName);
  return fetchJson<{ places: Place[] }>(`/api/places?${params}`);
}
