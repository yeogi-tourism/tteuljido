"use client";

import { useEffect, useState } from "react";
import { MagnifyingGlassIcon } from "@phosphor-icons/react/dist/ssr";
import { getAlternatives, searchPlaces, type Place } from "@/lib/api/places";
import { ApiError, API_ERROR_MESSAGE } from "@/lib/fetchJson";
import { Modal } from "@/components/ui/Modal";
import { EmptyState, Skeleton } from "@/components/ui/States";
import { formatDate } from "@/lib/format";
import { DATA_ATTRIBUTION } from "@/components/ui/DataAttribution";

/**
 * 장소 교체·추가 공용 피커.
 *
 * mode="alternatives" 는 같은 유형 후보만 보여준다 (TTJ045).
 * 후보 목록은 실제 API 출처만 요약한다. 누락된 운영정보를 추측해 표시하지 않는다.
 */
export function PlacePickerModal({
  open,
  title,
  mode = "search",
  proposalId,
  itemId,
  regionCode,
  excludeContentIds = [],
  category,
  excludeName,
  header,
  onPick,
  onClose,
}: {
  open: boolean;
  title: string;
  mode?: "search" | "alternatives";
  proposalId?: string;
  itemId?: string;
  regionCode: string;
  excludeContentIds?: string[];
  category?: string;
  /** 교체 대상 자신은 후보에서 뺀다 */
  excludeName?: string;
  /** 검색창 위에 붙이는 영역 (예: 시간대 칩) */
  header?: React.ReactNode;
  onPick: (place: Place) => void;
  onClose: () => void;
}) {
  const [q, setQ] = useState("");
  const [places, setPlaces] = useState<Place[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const excludeKey = excludeContentIds.join(",");

  /** 닫을 때 검색 상태를 비운다 — 컴포넌트가 계속 마운트돼 있어서 안 비우면
   * 다음에 열었을 때 이전 검색어·결과가 그대로 남는다. */
  function handleClose() {
    setQ("");
    setPlaces(null);
    setLoadError(null);
    onClose();
  }

  useEffect(() => {
    if (!open) return;
    let alive = true;

    // 상태 변경은 전부 async 콜백 안에서 한다 — effect 본문 동기 setState 는
    // React 19 린트가 막는다 (lib/useAsync.ts 와 같은 이유).
    const timer = setTimeout(() => {
      const load =
        mode === "alternatives" && itemId && proposalId
          ? getAlternatives(proposalId, itemId)
          : searchPlaces(
              q,
              regionCode,
              category,
              excludeKey ? excludeKey.split(",") : [],
            );

      load
        .then((res) => {
          if (alive) {
            setLoadError(null);
            setPlaces(res.places);
          }
        })
        .catch((error) => {
          if (alive) {
            setPlaces([]);
            setLoadError(
              error instanceof ApiError
                ? error.message
                : API_ERROR_MESSAGE.UPSTREAM_API_ERROR,
            );
          }
        });
    }, 200);

    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [
    open,
    q,
    mode,
    category,
    excludeName,
    proposalId,
    itemId,
    regionCode,
    excludeKey,
  ]);

  return (
    <Modal open={open} title={title} onClose={handleClose}>
      <div className="flex flex-col gap-3">
        {header}
        {mode === "search" && (
          <div className="relative">
            <MagnifyingGlassIcon
              size={16}
              aria-hidden
              className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-fg-subtle"
            />
            <label className="sr-only" htmlFor="place-search">
              장소 검색
            </label>
            <input
              id="place-search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="장소명 또는 유형으로 검색"
              className="h-11 w-full rounded-md border border-line-strong bg-surface pl-9 pr-3 text-sm text-fg outline-none placeholder:text-fg-subtle focus:border-primary"
            />
          </div>
        )}

        {places === null && (
          <div className="flex flex-col gap-1.5">
            <Skeleton className="h-14 w-full" />
            <Skeleton className="h-14 w-full" />
          </div>
        )}

        {loadError && (
          <p role="alert" className="text-sm text-danger">
            {loadError}
          </p>
        )}

        {places?.length === 0 && (
          <EmptyState
            title="조건에 맞는 장소가 없습니다"
            hint="검색어를 바꾸거나 다른 유형으로 찾아보세요."
          />
        )}

        {places && places.length > 0 && (
          <ul className="flex max-h-80 flex-col gap-1.5 overflow-y-auto">
            {places.map((p) => (
              <li key={p.contentId}>
                <button
                  type="button"
                  onClick={() => {
                    onPick(p);
                    handleClose();
                  }}
                  className="flex w-full cursor-pointer flex-col gap-1 rounded-lg border border-line bg-surface px-3 py-2.5 text-left transition-colors duration-200 ease-out hover:border-primary hover:bg-primary-subtle"
                >
                  <span className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-medium text-fg">
                      {p.name}
                    </span>
                    <span className="rounded-full bg-unverified-bg px-2 py-0.5 text-xs text-fg-muted">
                      {p.category}
                    </span>
                  </span>
                  <span className="text-xs text-fg-subtle">
                    사용 데이터 {p.evidence.sourceApi} · {DATA_ATTRIBUTION} · 조회{" "}
                    {formatDate(p.evidence.fetchedAt)}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Modal>
  );
}
