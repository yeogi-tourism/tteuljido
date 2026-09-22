export const DATA_ATTRIBUTION = "출처: ⓒ한국관광공사";

export function DataAttribution({ className = "" }: { className?: string }) {
  return (
    <p className={`text-xs leading-relaxed text-fg-subtle ${className}`.trim()}>
      {DATA_ATTRIBUTION}
    </p>
  );
}
