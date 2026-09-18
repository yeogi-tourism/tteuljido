"use client";

import { useState } from "react";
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
  const { status, data, error, slow, retry } = useAsync(() =>
    getOpportunities().catch((error: unknown) => {
      // 첫 화면의 지도는 공개 현황판이다. 기회 API가 인증을 요구해도
      // 로그인 안내로 지도를 가리지 않고 빈 지도부터 보여준다.
      if (error instanceof ApiError && error.code === "UNAUTHENTICATED") {
        return { cards: [] };
      }
      throw error;
    }),
  );
  const [hover, setHover] = useState<string | null>(null);

  const countByArea = new Map<string, number>();
  if (status === "ready") {
    for (const card of data.cards) {
      // regionCode 는 법정동 5자리 — 앞 2자리가 시도다 (types/regions.ts areaCodeOf)
      const area = areaCodeOf(card.regionCode);
      countByArea.set(area, (countByArea.get(area) ?? 0) + 1);
    }
  }
  const max = Math.max(1, ...countByArea.values());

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
                onMouseEnter={() => setHover(p.areaCode)}
                onMouseLeave={() => setHover(null)}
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

        {/* 첫 화면에서는 지도만 보여주고 지역 이동은 하지 않는다. */}
        {status === "ready" && (
          <figcaption className="flex w-full flex-wrap justify-center gap-1.5" aria-label="기회 감지 지역">
            {active.map((p) => (
              <span
                key={p.areaCode}
                onMouseEnter={() => setHover(p.areaCode)}
                onMouseLeave={() => setHover(null)}
                className="inline-flex h-9 items-center gap-1.5 rounded-full border border-primary/30 bg-primary-subtle px-3 text-[13px] font-medium text-primary"
              >
                {p.name}
                <span className="tabular text-xs" data-numeric>
                  기회 {p.count}
                </span>
              </span>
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
