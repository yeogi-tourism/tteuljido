import type { ConcentrationPoint } from "@/types/trends";

/**
 * 30일 집중률 — 날짜순 (TTJ008).
 *
 * 실측과 예측을 다르게 그린다. A3 는 "집중률 예측" API 라서 뒤쪽 구간이 예측인데,
 * 같은 모양으로 그리면 확정되지 않은 값을 확정처럼 보여주게 된다 (TTJ048 위반).
 * 색 차이만으로 구분하지 않도록 예측 구간은 빗금 패턴을 함께 넣는다.
 */
export function ConcentrationChart({
  points,
}: {
  points: ConcentrationPoint[];
}) {
  if (points.length === 0) return null;

  const W = 260;
  const H = 64;
  const gap = 1.5;
  const barW = W / points.length - gap;
  const max = Math.max(...points.map((p) => p.value));
  const min = Math.min(...points.map((p) => p.value));
  const span = max - min || 1;

  const forecastFrom = points.findIndex((p) => p.forecast);
  const last = points[points.length - 1];

  return (
    <div className="flex flex-col gap-2">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="h-16 w-full"
        role="img"
        aria-label={`최근 30일 집중률. 최저 ${min.toFixed(2)}, 최고 ${max.toFixed(2)}, 마지막 값 ${last.value.toFixed(2)}${forecastFrom >= 0 ? `. 마지막 ${points.length - forecastFrom}일은 예측값` : ""}`}
      >
        <defs>
          <pattern
            id="tj-forecast"
            width="4"
            height="4"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <rect width="4" height="4" fill="var(--tj-chart-2)" opacity="0.25" />
            <line
              x1="0"
              y1="0"
              x2="0"
              y2="4"
              stroke="var(--tj-chart-2)"
              strokeWidth="1.6"
            />
          </pattern>
        </defs>

        {points.map((p, i) => {
          const h = Math.max(2, ((p.value - min) / span) * (H - 6) + 4);
          return (
            <rect
              key={p.date}
              x={i * (barW + gap)}
              y={H - h}
              width={barW}
              height={h}
              rx={1}
              fill={p.forecast ? "url(#tj-forecast)" : "var(--tj-chart-1)"}
            />
          );
        })}
      </svg>

      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-fg-subtle">
        <span className="flex items-center gap-1">
          <span className="size-2.5 rounded-xs bg-chart-1" aria-hidden />
          실측
        </span>
        {forecastFrom >= 0 && (
          <span className="flex items-center gap-1">
            <span
              className="size-2.5 rounded-xs border border-chart-2 bg-chart-2/25"
              aria-hidden
            />
            예측 — 확인 필요
          </span>
        )}
        <span className="tabular ml-auto" data-numeric>
          최근 {last.value.toFixed(2)}
        </span>
      </div>
    </div>
  );
}
