import { SealCheckIcon } from "@phosphor-icons/react/dist/ssr";
import type { EvidenceCoverage } from "@/lib/evidenceCoverage";

/**
 * 근거 완전성 배지 — 심사기준 "데이터 활용 적절성"을 화면에서 숫자로 보여주는 자리.
 * 100% 가 아닐 때 그 사실을 감추지 않는다. 감추면 이 지표를 두는 의미가 없다.
 */
export function EvidenceCoverageCard({
  coverage,
}: {
  coverage: EvidenceCoverage;
}) {
  if (coverage.percent === null) {
    return (
      <div className="flex flex-col gap-1.5 rounded-lg border border-line bg-page px-3 py-2.5">
        <span className="flex items-center gap-1.5 text-sm font-semibold text-fg-muted">
          <SealCheckIcon size={16} aria-hidden />
          근거 완전성
        </span>
        <span className="text-xs leading-relaxed text-fg-muted">
          평가 대상 장소 없음
        </span>
      </div>
    );
  }

  const complete = coverage.percent === 100;

  return (
    <div
      className={`flex flex-col gap-1.5 rounded-lg border px-3 py-2.5 ${
        complete
          ? "border-success/30 bg-success-bg"
          : "border-warning/40 bg-warning-bg"
      }`}
    >
      <span
        className={`flex items-center gap-1.5 text-sm font-semibold ${
          complete ? "text-success" : "text-warning-text"
        }`}
      >
        <SealCheckIcon size={16} weight="fill" aria-hidden />
        <span className="tabular" data-numeric>
          근거 완전성 {coverage.percent}%
        </span>
      </span>

      <span className="text-xs leading-relaxed text-fg-muted">
        장소 {coverage.total}곳 중 {coverage.withEvidence}곳에 공식 관광정보 출처가
        있습니다.
      </span>
    </div>
  );
}
