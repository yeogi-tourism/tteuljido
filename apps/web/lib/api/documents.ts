import { fetchJson, USE_MOCK } from "../fetchJson";
import { mockDocument, mockItinerary, mockPromo } from "../mocks/proposalDetail";
import type {
  DocumentResponse,
  DocumentType,
  ItineraryDay,
  PromoResponse,
} from "@/types/proposalDetail";

/** 백엔드 app/documents/ 와 1:1 대응 */

export async function getDocument(
  id: string,
  type: DocumentType,
): Promise<DocumentResponse> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 400));
    return mockDocument(id, type);
  }
  return fetchJson<DocumentResponse>(`/api/proposals/${id}/document?type=${type}`);
}

/**
 * 관광객용 일정표 (S7 일정표 탭).
 *
 * ⚠️ **계약 미반영** — `api-contract.md` 에 이 엔드포인트가 없다.
 * `GET /api/proposals/{id}/document` 응답은 `sections[]` 뿐이라 일정표를 담을 자리가 없고,
 * 일정표는 관광객에게 그대로 전달되는 산출물이라 문서 본문과 형태가 다르다.
 * team-conventions.md 2장 4항에 따라 합의 전까지 mock 으로 진행한다.
 * 합의 항목은 `docs/frontend-progress.md` "백엔드와 합의 필요"에 등록돼 있다.
 */
export async function getItinerary(id: string): Promise<ItineraryDay[]> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 350));
    return mockItinerary(id);
  }
  const res = await fetchJson<{ days: ItineraryDay[] }>(
    `/api/proposals/${id}/itinerary`,
  );
  return res.days;
}

export async function getPromo(id: string): Promise<PromoResponse> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 700));
    return mockPromo();
  }
  return fetchJson<PromoResponse>(`/api/proposals/${id}/promo`, {
    method: "POST",
  });
}
