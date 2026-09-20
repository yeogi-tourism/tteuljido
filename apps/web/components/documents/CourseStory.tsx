"use client";
import { getProposal } from "@/lib/api/proposals";
import { useAsync } from "@/lib/useAsync";
import { activityLabel, courseRole } from "@/lib/coursePresentation";
import { ErrorState, Skeleton } from "@/components/ui/States";

function readableReason(item: { placeName: string; day: number; slot: string; evidence: { reason?: string | null }; category: string }) {
  const theme = item.evidence.reason?.match(/공식 확인 테마:\s*[^.;]+/)?.[0]?.replace("공식 확인 테마:", "").trim();
  const themeText = theme ? `${theme} 테마에 등재되어 있어 ` : "공식 관광정보가 확인되어 ";
  const role = item.category === "음식점" ? "식사와 휴식" : item.category === "숙박" ? "숙박과 체류" : "관광과 체험";
  return `${item.placeName}은(는) ${themeText}${role}을 담당하는 장소입니다. 한국관광공사 공식 관광정보에서 확인한 장소 설명과 ${item.day}일차 ${item.slot} 일정의 역할을 함께 검토해 이 순서에 배치했습니다.`;
}

export function CourseStory({ proposalId }: { proposalId: string }) {
  const result = useAsync(() => getProposal(proposalId));
  if (result.status === "loading") return <Skeleton className="h-48 w-full" />;
  if (result.status === "error")
    return <ErrorState message={result.error} onRetry={result.retry} />;
  return (
    <section className="course-story">
      <div className="studio-eyebrow">코스 구성 이유</div>
      <h2>이 코스, 이렇게 구성했습니다.</h2>
      <p className="text-sm text-fg-muted">
        방문 순서부터 장소별 선정 근거까지, 하나의 일정으로 읽어보세요.
      </p>
      <ol>
        {result.data.course.map((item, i) => (
          <li key={item.id}>
            <span className="route-number">
              {String(i + 1).padStart(2, "0")}
            </span>
            <div className="min-w-0 flex-1">
              <div className="mb-2 flex flex-wrap items-center gap-2">
                <span className="text-xs text-fg-muted">
                  {item.day}일차 · {item.slot}
                </span>
                <span className="activity-tag" data-kind={activityLabel(item)}>
                  {activityLabel(item)}
                </span>
              </div>
              <h3 className="text-lg font-bold">{item.placeName}</h3>
              <p className="my-2 text-sm leading-7 text-fg-muted">
                {courseRole(item)}
              </p>
              <div className="route-evidence">
                <strong>확인된 선정 근거</strong>
                <p>
                  {readableReason(item)}
                </p>
                <span>
                  {item.evidence.sourceApi ? "한국관광공사 공식 관광정보" : "공식 출처 미제공"}
                  {item.evidence.fetchedAt
                    ? ` · ${item.evidence.fetchedAt.slice(0, 10)} 조회`
                    : ""}
                </span>
                {item.distanceFromPreviousKm != null && <span>이전 장소에서 직선거리 {item.distanceFromPreviousKm.toFixed(1)}킬로미터입니다. 실제 이동 경로는 확인이 필요합니다.</span>}
                {item.unverified.length > 0 && <div className="mt-3 border-t border-line pt-3">
                  <strong className="text-warning-text">추가 확인 필요</strong>
                  {item.unverified.map((entry) => <span key={entry}>- {entry}</span>)}
                </div>}
              </div>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
