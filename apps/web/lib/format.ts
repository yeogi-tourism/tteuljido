import type { Conditions } from "@/types/proposalDetail";

/**
 * 화면 표기용 포매터. 데이터 출처(mock/API)와 무관하게 항상 필요하다.
 *
 * `lib/mocks/` 에 두면 안 되는 것들이다 — 백엔드가 붙어 mocks 폴더를 지울 때
 * 화면이 같이 깨진다. 순수 함수만 둘 것.
 */

/** "2박 3일" / "당일". 여러 화면에서 같은 문구를 써야 한다 */
export function periodLabel(c: Conditions) {
  return c.nights > 0 ? `${c.nights}박 ${c.days}일` : "당일";
}
