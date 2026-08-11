import type { CompareResponse, TrendsResponse } from "@/types/trends";

const AS_OF = "2026-08-06";
const FETCHED = "2026-08-06T09:00:00+09:00";

const REGION_NAME: Record<string, string> = {
  "32/1": "춘천시",
  "32/2": "강릉시",
  "38/7": "곡성군",
  "38/13": "여수시",
  "35/3": "경주시",
};

/**
 * 지역 코드로 값이 조금씩 달라지게 만든 결정적(deterministic) 목데이터.
 * 랜덤을 쓰면 리렌더마다 숫자가 바뀌어 화면 검토가 안 된다.
 */
export function mockTrends(
  areaCode: string,
  sigunguCode = "1",
): TrendsResponse {
  const key = `${areaCode}/${sigunguCode}`;
  const seed = Number(areaCode) * 7 + Number(sigunguCode) * 13;

  return {
    region: {
      areaCode,
      sigunguCode,
      name: REGION_NAME[key] ?? `${areaCode}-${sigunguCode} 지역`,
    },
    visitorTrend: {
      changeRate: Number((((seed % 40) - 12) / 2).toFixed(1)),
      unit: "%",
      evidence: { sourceApi: "지역별 방문자 수", fetchedAt: FETCHED },
    },
    demandScore: {
      value: 45 + (seed % 50),
      evidence: { sourceApi: "관광지 집중률 예측", fetchedAt: FETCHED },
    },
    diversityScore: {
      value: 30 + (seed % 60),
      evidence: {
        sourceApi: "국문 관광정보",
        fetchedAt: FETCHED,
        note: "일부 소분류 미분류 — 담당자 확인 필요",
      },
    },
    // 뒤쪽 7일은 예측 구간. 화면에서 실측과 다르게 그린다
    concentration30d: Array.from({ length: 30 }, (_, i) => {
      const day = new Date(Date.UTC(2026, 6, 8 + i));
      const wave =
        0.42 +
        Math.sin((i + seed) / 3.2) * 0.14 +
        Math.sin((i + seed) / 9) * 0.08;
      return {
        date: day.toISOString().slice(0, 10),
        value: Number(wave.toFixed(3)),
        forecast: i >= 23,
      };
    }),
    asOf: AS_OF,
  };
}

/** 비교용 목데이터. 같은 지역이면 항상 같은 값이 나오도록 seed 기반 */
export function mockCompare(regionCodes: string[]): CompareResponse {
  const regions = regionCodes.slice(0, 3).map((code) => {
    const [areaCode, sigunguCode = "1"] = code.split("/");
    const t = mockTrends(areaCode, sigunguCode);
    const normalized = Math.round(
      t.demandScore.value * 0.5 +
        t.diversityScore.value * 0.3 +
        (50 + t.visitorTrend.changeRate) * 0.2,
    );
    return {
      areaCode,
      sigunguCode,
      name: t.region.name,
      normalizedScore: Math.min(100, normalized),
      demandScore: t.demandScore.value,
      diversityScore: t.diversityScore.value,
      visitorChangeRate: t.visitorTrend.changeRate,
    };
  });

  regions.sort((a, b) => b.normalizedScore - a.normalizedScore);
  return { regions, asOf: AS_OF };
}
