"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { MagnifyingGlassIcon } from "@phosphor-icons/react/dist/ssr";
import { deleteProposal, listProposals } from "@/lib/api/proposals";
import { useAsync } from "@/lib/useAsync";
import {
  EmptyState,
  ErrorState,
  LoadingRegion,
  Skeleton,
} from "@/components/ui/States";
import {
  PROPOSAL_STATUS_LABEL,
  type ProposalListItem,
  type ProposalStatus,
} from "@/types/proposals";
import { formatDate } from "@/lib/format";

/**
 * 기획 목록 (TTJ003). [열기] 시 마지막 저장 버전으로 이동한다.
 * searchable=true 면 검색·상태 필터를 붙인다 — 홈에서는 최근 5건만 보여주면 되므로 끈다.
 */
export function ProposalTable({
  limit = 20,
  searchable = false,
  scope = "mine",
}: {
  limit?: number;
  searchable?: boolean;
  scope?: "mine" | "organization";
}) {
  const { status, data, error, slow, retry } = useAsync(() =>
    listProposals({ limit, scope }),
  );
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState<ProposalStatus | "">("");

  const items = useMemo(() => {
    if (status !== "ready") return [];
    const needle = q.trim().toLowerCase();
    return data.items.filter((p) => {
      const matchQ =
        !needle ||
        [p.docNo, p.regionName, ...p.theme].some((v) =>
          v.toLowerCase().includes(needle),
        );
      return matchQ && (!filter || p.status === filter);
    });
  }, [status, data, q, filter]);

  return (
    <div className="flex flex-col gap-3">
      {searchable && (
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-0 flex-1 sm:max-w-xs">
            <MagnifyingGlassIcon
              size={16}
              aria-hidden
              className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-fg-subtle"
            />
            <label className="sr-only" htmlFor="proposal-search">
              기획 검색
            </label>
            <input
              id="proposal-search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="관리번호, 지역, 테마로 검색"
              className="h-11 w-full rounded-md border border-line-strong bg-surface pl-9 pr-3 text-sm text-fg outline-none placeholder:text-fg-subtle focus:border-primary"
            />
          </div>

          <label className="sr-only" htmlFor="proposal-status">
            상태 필터
          </label>
          <select
            id="proposal-status"
            value={filter}
            onChange={(e) => setFilter(e.target.value as ProposalStatus | "")}
            className="h-11 cursor-pointer rounded-md border border-line-strong bg-surface px-3 text-sm text-fg"
          >
            <option value="">전체 상태</option>
            {(
              Object.keys(PROPOSAL_STATUS_LABEL) as ProposalStatus[]
            ).map((s) => (
              <option key={s} value={s}>
                {PROPOSAL_STATUS_LABEL[s]}
              </option>
            ))}
          </select>

          {status === "ready" && (
            <span className="tabular ml-auto text-xs text-fg-subtle" data-numeric>
              총 {items.length}건
            </span>
          )}
        </div>
      )}

      {status === "loading" && (
        <LoadingRegion slow={slow} label="기획 목록 불러오는 중">
          <div className="flex flex-col gap-1.5">
            <Skeleton className="h-11 w-full" />
            <Skeleton className="h-11 w-full" />
            <Skeleton className="h-11 w-full" />
          </div>
        </LoadingRegion>
      )}

      {status === "error" && <ErrorState message={error} onRetry={retry} />}

      {status === "ready" &&
        (items.length === 0 ? (
          <EmptyState
            title={
              q || filter
                ? "조건에 맞는 기획이 없습니다"
                : "아직 만든 기획이 없습니다"
            }
            hint={
              q || filter
                ? "검색어나 상태 필터를 완화해 보세요."
                : "지도에서 지역을 고르거나 조건을 직접 입력해 시작하세요."
            }
          />
        ) : (
          <Table items={items} onDeleted={searchable ? retry : undefined} />
        ))}
    </div>
  );
}

function Table({ items, onDeleted }: { items: ProposalListItem[]; onDeleted?: () => void }) {
  const router = useRouter();
  const [deleting, setDeleting] = useState<string | null>(null);

  async function remove(p: ProposalListItem) {
    if (!window.confirm(`${p.docNo} 기획을 삭제할까요?\n편집 이력과 후보도 함께 지워지며 되돌릴 수 없습니다.`)) return;
    setDeleting(p.id);
    try {
      await deleteProposal(p.id);
      onDeleted?.();
    } catch (e) {
      window.alert(e instanceof Error ? e.message : "삭제하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    } finally {
      setDeleting(null);
    }
  }
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[720px] border-collapse text-left text-[13px]">
        <thead>
          <tr className="border-b border-line text-xs text-fg-muted">
            <Th>관리번호</Th>
            <Th>지역 · 테마</Th>
            <Th>생성일</Th>
            <Th>상태</Th>
            <Th>담당</Th>
            <Th className="text-right">　</Th>
          </tr>
        </thead>
        <tbody>
          {items.map((p) => (
            <tr
              key={p.id}
              // 행 전체 클릭 — 안쪽 링크·버튼(키보드용 "열기")은 자기 동작을 유지한다
              onClick={(e) => {
                if ((e.target as HTMLElement).closest("a,button")) return;
                router.push(`/proposals/${p.id}`);
              }}
              className="cursor-pointer border-b border-line transition-colors duration-200 ease-out last:border-0 hover:bg-primary-subtle"
            >
              <Td>
                <span className="tabular font-medium text-fg-muted" data-numeric>
                  {p.docNo}
                </span>
              </Td>
              <Td>
                <span className="flex flex-col">
                  <span className="font-medium text-fg">{p.regionName}</span>
                  <span className="text-xs text-fg-subtle">
                    {p.theme.join(" · ")}
                  </span>
                </span>
              </Td>
              <Td data-numeric>{formatDate(p.createdAt)}</Td>
              <Td>
                <StatusChip status={p.status} />
              </Td>
              <Td>{p.owner}</Td>
              <Td className="text-right sticky right-0 bg-surface">
                <Link
                  href={`/proposals/${p.id}`}
                  className="inline-flex h-9 cursor-pointer items-center rounded-md px-3 font-medium text-primary hover:bg-primary-subtle"
                >
                  열기
                </Link>
                {onDeleted && (
                <button
                  type="button"
                  disabled={deleting === p.id}
                  onClick={() => remove(p)}
                  className="inline-flex h-9 cursor-pointer items-center rounded-md px-3 font-medium text-danger hover:bg-danger-bg disabled:cursor-wait disabled:opacity-50"
                >
                  {deleting === p.id ? "삭제 중…" : "삭제"}
                </button>
                )}
              </Td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** 색만으로 구분하지 않도록 라벨 텍스트를 함께 쓴다 */
const STATUS_STYLE: Record<ProposalStatus, string> = {
  draft: "bg-unverified-bg text-unverified",
  selected: "bg-info-bg text-info",
  editing: "bg-warning-bg text-warning-text",
  confirmed: "bg-success-bg text-success",
};

function StatusChip({ status }: { status: ProposalStatus }) {
  return (
    <span
      className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_STYLE[status]}`}
    >
      {PROPOSAL_STATUS_LABEL[status]}
    </span>
  );
}

function Th({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <th scope="col" className={`px-4 py-2.5 font-medium ${className}`}>
      {children}
    </th>
  );
}

function Td({
  children,
  className = "",
  ...rest
}: React.TdHTMLAttributes<HTMLTableCellElement>) {
  return (
    <td className={`px-4 py-2.5 text-fg ${className}`} {...rest}>
      {children}
    </td>
  );
}
