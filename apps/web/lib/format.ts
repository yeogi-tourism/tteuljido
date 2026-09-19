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

const HAS_TZ = /(Z|[+-]\d{2}:?\d{2})$/;

/** 타임존이 붙은 값은 로컬 시각으로 바꿔 "YYYY-MM-DDTHH:mm" 형태로 맞춘다 */
function normalizeIso(iso: string) {
  if (!HAS_TZ.test(iso) || iso.length <= 10) return iso;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}

/** "2026.09.15" */
export function formatDate(iso: string) {
  return normalizeIso(iso).slice(0, 10).replace(/-/g, ".");
}

/** "2026.09.17 10:51" */
export function formatDateTime(iso: string) {
  const v = normalizeIso(iso);
  return `${formatDate(v)} ${v.slice(11, 16)}`;
}

/**
 * 시각까지 오는 값(`computedAt`)과 날짜만 오는 값(지표 `asOf`)이 섞여 있다.
 * 없는 시각을 " 00:00" 처럼 만들어 붙이지 않는다.
 */
export function formatFetchedAt(iso: string) {
  if (!iso) return "기준일 미상";
  const v = normalizeIso(iso);
  return v.slice(11, 16) ? formatDateTime(v) : formatDate(v);
}
