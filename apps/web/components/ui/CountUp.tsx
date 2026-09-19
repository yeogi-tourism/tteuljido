"use client";

import { useEffect, useState } from "react";

const NUMBER = /^([+-]?)(\d+(?:\.(\d+))?)$/;
const DURATION_MS = 300;

/**
 * 지표 숫자 카운트업 0.3초. "+4.2" · "82.2" · "-0.37" 처럼 부호+숫자만 애니메이션하고,
 * 그 외 문자열은 그대로 그린다. reduced-motion 이면 바로 최종값.
 * 스크린리더에는 최종값만 읽히게 sr-only 텍스트를 따로 둔다.
 */
export function CountUp({ value }: { value: string }) {
  const match = NUMBER.exec(value);
  const target = match ? Number(match[2]) : 0;
  const decimals = match?.[3]?.length ?? 0;
  const [shown, setShown] = useState(0);

  useEffect(() => {
    if (!match) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const t = reduce ? 1 : Math.min(1, (now - start) / DURATION_MS);
      setShown(target * (1 - Math.pow(1 - t, 3)));
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
    // match 는 value 에서 파생되므로 value 만 의존성으로 둔다
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  if (!match) return <>{value}</>;
  return (
    <>
      <span className="sr-only">{value}</span>
      <span aria-hidden>
        {match[1]}
        {shown.toFixed(decimals)}
      </span>
    </>
  );
}
