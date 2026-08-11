import { fetchJson, USE_MOCK } from "../fetchJson";
import { mockDocument, mockPromo } from "../mocks/proposalDetail";
import type {
  DocumentResponse,
  DocumentType,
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

export async function getPromo(id: string): Promise<PromoResponse> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 700));
    return mockPromo();
  }
  return fetchJson<PromoResponse>(`/api/proposals/${id}/promo`, {
    method: "POST",
  });
}
