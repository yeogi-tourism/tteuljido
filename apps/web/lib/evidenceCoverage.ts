import { sourceApiLabel } from "@/lib/opportunityCard";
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
  /** 0~100 정수. 평가할 장소가 없으면 null */
  percent: number | null;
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
    percent: total === 0 ? null : Math.round((withEvidence / total) * 100),
    unverifiedPlaces,
  };
}

export interface SourceSummary {
  /** 사용한 공공 데이터 이름 (중복 제거) */
  names: string[];
  /** 가장 최근 조회 시각. 값이 없으면 null */
  latestFetchedAt: string | null;
  /** 확인 필요 항목 종류별 장소 수 */
  unverified: { label: string; count: number }[];
}

/** 코스 근거를 사람이 읽는 말로 요약한다. API 코드는 이름으로 바꿔 내보내지 않는다 */
export function summarizeSources(course: CourseItem[]): SourceSummary {
  const names = new Set<string>();
  let latest: string | null = null;
  const unverified = new Map<string, number>();

  for (const item of course) {
    for (const part of (item.evidence?.sourceApi ?? "").split(" · ")) {
      const name = part.trim();
      if (name) names.add(/^A\d+$/.test(name) ? sourceApiLabel(name) : name);
    }
    const fetched = item.evidence?.fetchedAt;
    if (fetched && (!latest || fetched > latest)) latest = fetched;
    for (const label of new Set(item.unverified)) {
      unverified.set(label, (unverified.get(label) ?? 0) + 1);
    }
  }

  return {
    names: [...names],
    latestFetchedAt: latest,
    unverified: [...unverified].map(([label, count]) => ({ label, count })),
  };
}
