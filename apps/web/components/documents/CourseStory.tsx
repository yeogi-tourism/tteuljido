"use client";
import { getProposal } from "@/lib/api/proposals";
import { useAsync } from "@/lib/useAsync";
import { activityLabel, courseRole } from "@/lib/coursePresentation";
import { ErrorState, Skeleton } from "@/components/ui/States";

export function CourseStory({ proposalId }: { proposalId: string }) {
  const result = useAsync(() => getProposal(proposalId));
  if (result.status === "loading") return <Skeleton className="h-48 w-full" />;
  if (result.status === "error")
    return <ErrorState message={result.error} onRetry={result.retry} />;
  return (
    <section className="course-story">
      <div className="studio-eyebrow">THE REASON BEHIND THE ROUTE</div>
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
                  DAY {item.day} · {item.slot}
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
                <strong>선정 근거</strong>
                <p>
                  {item.evidence.reason ||
                    "장소별 선정 이유가 아직 제공되지 않았습니다. 공식 장소 등록 여부와 추천 적합성은 구분해 검토해야 합니다."}
                </p>
                <span>
                  {item.evidence.sourceApi || "출처 미제공"}
                  {item.evidence.fetchedAt
                    ? ` · ${item.evidence.fetchedAt.slice(0, 10)} 조회`
                    : ""}
                </span>
              </div>
              {item.distanceFromPreviousKm != null && (
                <p className="mt-2 text-xs text-fg-subtle">
                  이전 장소에서 직선거리{" "}
                  {item.distanceFromPreviousKm.toFixed(1)} km · 실제 이동 경로
                  확인 필요
                </p>
              )}
              {item.unverified.length > 0 && (
                <p className="mt-2 text-xs text-fg-subtle">
                  방문 전 확인 · {item.unverified.join(" / ")}
                </p>
              )}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
