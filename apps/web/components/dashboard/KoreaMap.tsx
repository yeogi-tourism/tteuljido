"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { getOpportunities } from "@/lib/api/opportunities";
import { ApiError } from "@/lib/fetchJson";
import { MAP_VIEW, PROVINCES } from "@/lib/koreaProvinces";
import { useAsync } from "@/lib/useAsync";
import { areaCodeOf } from "@/types/regions";
import { ErrorState, LoadingRegion } from "@/components/ui/States";

/**
 * 히어로 지도 — 기회가 감지된 시도가 진해진다.
 * 경계는 통계청 행정구역경계를 단순화한 실제 데이터다 (lib/koreaProvinces.ts).
 *
 * 색만으로 읽히지 않도록 건수는 지도 아래 목록에 숫자로 함께 쓴다.
 */
export function KoreaMap() {
  const router = useRouter();
  const { status, data, error, slow, retry } = useAsync(async () => {
    try {
      const res = await getOpportunities();
      return { cards: res.cards, unauthenticated: false };
    } catch (error: unknown) {
      // 첫 화면의 지도는 공개 현황판이다. 기회 API가 인증을 요구해도
      // 로그인 안내로 지도를 가리지 않고 빈 지도부터 보여준다.
      if (error instanceof ApiError && error.code === "UNAUTHENTICATED") {
        return { cards: [], unauthenticated: true };
      }
      throw error;
    }
  });
  const [hover, setHover] = useState<string | null>(null);

  const countByArea = new Map<string, number>();
  // 시도 클릭 시 실제로 이동할 시군구 — 그 시도 안에서 기회 카드가 가장 많은
  // regionCode 로 보낸다. countByArea(시도 집계)만 쓰면 어느 시군구로 갈지
  // 알 수 없어, 예전엔 지역 목록의 "그 시도 첫 항목"으로 가는 바람에 기회가
  // 없는 시군구로 넘어가는 문제가 있었다.
  const countByRegion = new Map<string, number>();
  if (status === "ready") {
    for (const card of data.cards) {
      // regionCode 는 법정동 5자리 — 앞 2자리가 시도다 (types/regions.ts areaCodeOf)
      const area = areaCodeOf(card.regionCode);
      countByArea.set(area, (countByArea.get(area) ?? 0) + 1);
      countByRegion.set(
        card.regionCode,
        (countByRegion.get(card.regionCode) ?? 0) + 1,
      );
    }
  }
  const bestRegionByArea = new Map<string, string>();
  for (const [regionCode, count] of countByRegion) {
    const area = areaCodeOf(regionCode);
    const current = bestRegionByArea.get(area);
    if (!current || count > (countByRegion.get(current) ?? 0)) {
      bestRegionByArea.set(area, regionCode);
    }
  }
  const max = Math.max(1, ...countByArea.values());

  function enter(areaCode: string) {
    const regionCode = bestRegionByArea.get(areaCode);
    if (!regionCode) return;
    router.push(`/dashboard?region=${regionCode}`);
  }

  if (status === "error") return <ErrorState message={error} onRetry={retry} />;

  const active = PROVINCES.map((p) => ({
    ...p,
    count: countByArea.get(p.areaCode) ?? 0,
  }))
    .filter((p) => p.count > 0)
    .sort((a, b) => b.count - a.count);

  return (
    <LoadingRegion
      slow={slow}
      label={status === "loading" ? "지역별 기회 불러오는 중" : "지역 지도"}
    >
      <figure className="flex flex-col items-center gap-3">
        <svg
          viewBox={`0 0 ${MAP_VIEW.width} ${MAP_VIEW.height}`}
          className="h-auto w-full max-w-[340px]"
          role="img"
          aria-label={
            active.length
              ? `한국 지도. 기회 감지 지역 ${active.map((r) => `${r.name} ${r.count}건`).join(", ")}`
              : "한국 지도"
          }
        >
          {PROVINCES.map((p) => {
            const count = countByArea.get(p.areaCode) ?? 0;
            const on = count > 0;
            const isHover = hover === p.areaCode;
            return (
              <path
                key={p.areaCode}
                d={p.d}
                onClick={() => on && enter(p.areaCode)}
                onMouseEnter={() => setHover(p.areaCode)}
                onMouseLeave={() => setHover(null)}
                className={on ? "cursor-pointer" : undefined}
                fill={on ? "var(--tj-primary)" : "var(--tj-aqua-200)"}
                fillOpacity={
                  on ? (isHover ? 1 : 0.35 + (count / max) * 0.45) : 1
                }
                stroke="var(--tj-surface)"
                strokeWidth={0.4}
                strokeLinejoin="round"
              />
            );
          })}

          {/* 라벨은 기회가 있는 지역만. 전부 쓰면 작은 화면에서 글자가 겹친다 */}
          {status === "ready" &&
            active.map((p) => {
              const c = centroid(p.d);
              if (!c) return null;
              return (
                <text
                  key={`label-${p.areaCode}`}
                  x={c.x}
                  y={c.y}
                  textAnchor="middle"
                  fontSize={3.4}
                  fontWeight={700}
                  fill="var(--tj-on-primary)"
                  pointerEvents="none"
                >
                  {p.name}
                </text>
              );
            })}
        </svg>

        {/* 지도를 못 쓰는 환경·키보드 사용자를 위한 동일 기능 목록.
            기회 카드가 없는 공개 랜딩(로그인 전)에서는 active 가 비어 있어
            아무것도 안 뜬다 — 클릭할 지역 자체가 없으니 이동도 필요 없다. */}
        {status === "ready" && data.unauthenticated && (
          <p className="text-center text-xs text-fg-subtle">
            로그인하면 기회 감지 지역이 표시됩니다
          </p>
        )}
        {status === "ready" && (
          <figcaption className="flex w-full flex-wrap justify-center gap-1.5" aria-label="기회 감지 지역">
            {active.map((p) => (
              <button
                key={p.areaCode}
                type="button"
                onClick={() => enter(p.areaCode)}
                onMouseEnter={() => setHover(p.areaCode)}
                onMouseLeave={() => setHover(null)}
                className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-full border border-primary/30 bg-primary-subtle px-3 text-[13px] font-medium text-primary transition-colors duration-200 ease-out hover:border-primary"
              >
                {p.name}
                <span className="tabular text-xs" data-numeric>
                  기회 {p.count}
                </span>
              </button>
            ))}
          </figcaption>
        )}
      </figure>
    </LoadingRegion>
  );
}

/**
 * path 의 점 평균으로 라벨 위치를 잡는다.
 * 정확한 무게중심은 아니지만 시도 단위에서는 충분하고, 계산이 가볍다.
 */
function centroid(d: string) {
  const nums = d.match(/-?\d+(?:\.\d+)?/g);
  if (!nums || nums.length < 4) return null;
  let sx = 0;
  let sy = 0;
  let n = 0;
  for (let i = 0; i + 1 < nums.length; i += 2) {
    sx += Number(nums[i]);
    sy += Number(nums[i + 1]);
    n++;
  }
  return { x: sx / n, y: sy / n };
}
