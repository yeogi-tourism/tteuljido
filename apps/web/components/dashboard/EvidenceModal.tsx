"use client";

import { Modal } from "@/components/ui/Modal";
import { WarningIcon } from "@phosphor-icons/react/dist/ssr";
import { formatFetchedAt } from "@/components/ui/EvidenceBadge";
import type { Evidence } from "@/types/evidence";

/**
 * M1. 근거 상세 — 전 화면의 근거 뱃지 클릭 시 공통 호출 (TTJ033).
 * 미확인 조건은 체크 안 된 상태로 명시한다. 확정 표현 금지 (TTJ014, 048).
 *
 * `variant`
 * - `"metric"`(기본) — 트렌드 지표·기회 카드/알림 근거. "확인 필요" 행은 실제로 확인할 이유(`note`,
 *   예: 기준일이 오래됨·일부 근거 장소 미매칭)가 있을 때만 보이고, 운영시간·요금 안내는 붙이지 않는다
 *   (통계 지표와 무관한 문구라 "왜 여기 있죠?"가 된다).
 * - `"place"` — 기획 상세의 코스·후보 장소 근거. 운영시간·요금·예약·이동시간은 공공데이터로 확정할 수
 *   없으므로 "확인 필요" 행과 안내를 항상 보여준다.
 */
export function EvidenceModal({
  evidence,
  subject,
  onClose,
  variant = "metric",
}: {
  evidence: Evidence | null;
  subject?: string;
  onClose: () => void;
  variant?: "metric" | "place";
}) {
  return (
    <Modal
      open={evidence !== null}
      title={`${subject ?? "지표"} · 근거`}
      onClose={onClose}
      headerClassName="border-b-2 border-evidence pb-2"
    >
      {evidence && (
        <dl className="flex flex-col gap-3 text-sm">
          {evidence.reason && (
            <Row label="추천 이유">
              <ul className="list-disc space-y-1 pl-5 leading-relaxed">
                {evidence.reason
                  .split(";")
                  .map((reason) => reason.trim())
                  .filter(Boolean)
                  .map((reason) => <li key={reason}>{reason}</li>)}
              </ul>
            </Row>
          )}
          {evidence.role && <Row label="장소 역할">{evidence.role}</Row>}
          <Row label="사용 API">{evidence.sourceApi}</Row>
          <Row label="기준일">
            <span className="tabular" data-numeric>
              {formatFetchedAt(evidence.fetchedAt)}
            </span>
          </Row>
          {evidence.themeFit && (
            <Row label="테마 조건">
              <span className="flex flex-wrap gap-1.5">
                {evidence.themeFit.map((t) => (
                  <span
                    key={t.theme}
                    className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${
                      t.ok === true
                        ? "bg-success-bg text-success"
                        : "bg-unverified-bg text-unverified"
                    }`}
                  >
                    {t.ok === true ? "☑" : "☐"} {t.theme}
                    {t.ok === null && " (미확인)"}
                  </span>
                ))}
              </span>
            </Row>
          )}
          {(variant === "place" || evidence.note) && (
            <Row label="확인 필요">
              {evidence.note ? (
                // 행 제목이 이미 "확인 필요"라 알약을 또 붙이면 세 번 반복되고 설명이 따로 떨어져 보인다 —
                // 카드의 "AI 참고 설명"·"분산 제안 요약"과 같은 블록 안에 아이콘과 설명을 한 덩어리로 넣는다
                <span className="flex items-start gap-1.5 rounded-md bg-unverified-bg px-3 py-2 text-fg-muted">
                  <WarningIcon
                    size={14}
                    weight="fill"
                    className="mt-0.5 shrink-0 text-unverified"
                    aria-hidden
                  />
                  <span>{evidence.note}</span>
                </span>
              ) : (
                <span className="text-fg-muted">
                  이 근거에 별도 미확인 항목 없음
                </span>
              )}
            </Row>
          )}
          {variant === "place" && (
            <p className="rounded-md bg-unverified-bg px-3 py-2 text-xs leading-relaxed text-fg-muted">
              운영시간·요금·예약·이동시간은 공공데이터로 확정할 수 없어 항상
              &ldquo;확인 필요&rdquo;로 표시됩니다.
            </p>
          )}
        </dl>
      )}
    </Modal>
  );
}

function Row({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="grid grid-cols-[72px_1fr] items-start gap-3">
      <dt className="text-xs font-medium text-fg-subtle">{label}</dt>
      <dd className="text-fg">{children}</dd>
    </div>
  );
}
