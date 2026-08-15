"use client";

import {
  BedIcon,
  ForkKnifeIcon,
  MapPinIcon,
} from "@phosphor-icons/react/dist/ssr";
import { getItinerary } from "@/lib/api/documents";
import { useAsync } from "@/lib/useAsync";
import { UnverifiedTag } from "@/components/ui/EvidenceBadge";
import {
  EmptyState,
  ErrorState,
  LoadingRegion,
  Skeleton,
} from "@/components/ui/States";

const KIND_ICON = {
  관광지: MapPinIcon,
  음식: ForkKnifeIcon,
  숙박: BedIcon,
} as const;

/**
 * 관광객용 일정표 (기획서 기능 5 "상품 구성" / 기능 7 "일정표").
 * 관광지·음식·숙박을 아이콘과 라벨로 함께 구분한다 — 아이콘만으로는 종류가 안 읽힌다.
 *
 * 데이터는 `lib/api/documents.getItinerary` 에서만 온다. 화면은 mock 인지 실 API 인지
 * 모른다 — 연결 시점에 이 파일을 고치지 않기 위해서다.
 */
export function ItineraryPanel({ proposalId }: { proposalId: string }) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getItinerary(proposalId),
  );

  if (status === "loading")
    return (
      <LoadingRegion slow={slow} label="일정표 불러오는 중">
        <Skeleton className="h-64 w-full" />
      </LoadingRegion>
    );

  if (status === "error") return <ErrorState message={error} onRetry={retry} />;

  if (data.length === 0)
    return (
      <EmptyState
        title="일정표가 아직 없습니다."
        hint="코스를 확정하면 일자별 일정이 만들어집니다."
      />
    );

  const days = data;

  return (
    <article className="flex flex-col gap-6 rounded-xl border border-line bg-surface p-6 md:p-8">
      <div className="flex flex-col gap-1">
        <h2 className="text-lg font-bold text-fg">일정표</h2>
        <p className="text-sm text-fg-muted">
          관광객에게 그대로 전달할 수 있는 일자별 일정입니다.
        </p>
      </div>

      {days.map((day) => (
        <section key={day.day} className="flex flex-col gap-3">
          <h3 className="text-base font-semibold text-fg">{day.day}일차</h3>
          <ol className="flex flex-col gap-2">
            {day.items.map((item) => {
              const Icon = KIND_ICON[item.kind];
              return (
                <li
                  key={`${day.day}-${item.slot}-${item.placeName}`}
                  className="flex flex-wrap items-center gap-2 rounded-lg border border-line px-3 py-2.5"
                >
                  <span className="w-12 text-xs font-medium text-fg-muted">
                    {item.slot}
                  </span>
                  <Icon size={16} aria-hidden className="text-primary" />
                  <span className="text-sm font-medium text-fg">
                    {item.placeName}
                  </span>
                  <span className="rounded-full bg-unverified-bg px-2 py-0.5 text-xs text-fg-muted">
                    {item.kind}
                  </span>
                  {item.unverified.map((u) => (
                    <UnverifiedTag key={u}>{`${u} 확인 필요`}</UnverifiedTag>
                  ))}
                  {item.note && (
                    <span className="w-full text-xs text-fg-subtle">
                      {item.note}
                    </span>
                  )}
                </li>
              );
            })}
          </ol>
        </section>
      ))}

      <p className="border-t border-line pt-4 text-sm text-unverified">
        ※ 이동시간은 직선거리 기준입니다. 운영시간·요금·예약 가능 여부는 방문
        전 확인이 필요합니다.
      </p>
    </article>
  );
}
