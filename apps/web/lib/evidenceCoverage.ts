import type { CourseItem } from "@/types/proposalDetail";

/**
 * 근거 완전성 — "이 기획의 장소 중 몇 %가 공공API 출처를 갖고 있는가".
 *
 * 이 서비스의 핵심 주장(LLM 단독 생성 금지, 공공API 근거 필수 — TTJ032, 058)을
 * 숫자 하나로 보여주는 지표다. 지금은 화면에서 계산하지만, 백엔드가 붙으면
 * 서버가 계산해 응답에 넣는 게 맞다 — 문서 생성 시점의 값이 고정돼야 하기 때문.
 */
export interface EvidenceCoverage {
  total: number;
  withEvidence: number;
  /** 0~100 정수 */
  percent: number;
  /** 미확인 항목이 하나라도 남은 장소 수 */
  unverifiedPlaces: number;
}

export function computeCoverage(course: CourseItem[]): EvidenceCoverage {
  const total = course.length;
  const withEvidence = course.filter((i) => Boolean(i.evidence?.sourceApi))
    .length;
  const unverifiedPlaces = course.filter((i) => i.unverified.length > 0).length;

  return {
    total,
    withEvidence,
    percent: total === 0 ? 0 : Math.round((withEvidence / total) * 100),
    unverifiedPlaces,
  };
}
