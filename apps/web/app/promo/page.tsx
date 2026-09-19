"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { CheckCircleIcon, FileTextIcon } from "@phosphor-icons/react/dist/ssr";
import { listProposals } from "@/lib/api/proposals";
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
} from "@/types/proposals";
import { formatDate } from "@/lib/format";

/**
 * 문서·홍보물 — 만들어진 문서를 꺼내 쓰는 곳.
 *
 * 내 기획과 같은 표 형태지만 마지막 열이 다르다. 내 기획은 `열기`(작업하러 감) 하나,
 * 여기는 문서별 바로가기다. 두 화면의 차이는 생김새가 아니라 그 열에 있다.
 */
const DOC_TABS = [
  { key: "full", label: "기획서" },
  { key: "summary", label: "1p 요약" },
  { key: "report", label: "개조식 보고서" },
  { key: "itinerary", label: "일정표" },
  { key: "promo", label: "홍보" },
] as const;

export default function DocumentsPage() {
  const { status, data, error, slow, retry } = useAsync(() =>
    listProposals({ limit: 20 }),
  );

  // 확정된 것이 이 화면의 주인공이다. 아직 문서가 없는 기획은 뒤로 보낸다
  const items =
    status === "ready"
      ? [...data.items].sort(
          (a, b) =>
            Number(b.status === "confirmed") - Number(a.status === "confirmed"),
        )
      : [];

  return (
    <div className="mx-auto flex max-w-[1200px] flex-col gap-5 px-4 py-6 md:px-6">
      <div className="flex flex-col gap-1">
        <h1 className="flex items-center gap-2 text-xl font-bold tracking-tight text-fg">
          <FileTextIcon
            size={20}
            weight="fill"
            aria-hidden
            className="text-primary"
          />
          문서·홍보물
        </h1>
        <p className="text-sm text-fg-muted">
          기획의 근거부터 여행의 매력까지. 기획서·일정표·홍보 콘텐츠를 한곳에서 완성하세요.
        </p>
      </div>

      {status === "loading" && (
        <LoadingRegion slow={slow} label="문서 목록 불러오는 중">
          <div className="flex flex-col gap-1.5">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        </LoadingRegion>
      )}

      {status === "error" && <ErrorState message={error} onRetry={retry} />}

      {status === "ready" &&
        (items.length === 0 ? (
          <EmptyState
            title="아직 만든 문서가 없습니다"
            hint="기획을 확정하면 문서와 홍보물이 만들어집니다."
          />
        ) : (
          <div className="overflow-x-auto rounded-lg border border-line bg-surface">
            <table className="w-full min-w-[860px] border-collapse text-left text-[13px]">
              <thead>
                <tr className="border-b border-line text-xs text-fg-muted">
                  <Th>관리번호</Th>
                  <Th>지역 · 테마</Th>
                  <Th>생성일</Th>
                  <Th>상태</Th>
                  <Th>문서</Th>
                </tr>
              </thead>
              <tbody>
                {items.map((p) => (
                  <Row key={p.id} proposal={p} />
                ))}
              </tbody>
            </table>
          </div>
        ))}
    </div>
  );
}

function Row({ proposal }: { proposal: ProposalListItem }) {
  const router = useRouter();
  const confirmed = proposal.status === "confirmed";

  return (
    <tr
      onClick={(e) => {
        if ((e.target as HTMLElement).closest("a,button")) return;
        router.push(confirmed ? `/promo/${proposal.id}` : `/proposals/${proposal.id}`);
      }}
      className={`cursor-pointer border-b border-line last:border-0 ${
        confirmed ? "hover:bg-primary-subtle" : "opacity-70"
      } transition-colors duration-200 ease-out`}
    >
      <Td>
        <span className="tabular font-medium text-fg-muted" data-numeric>
          {proposal.docNo}
        </span>
      </Td>
      <Td>
        <span className="flex flex-col">
          <span className="font-medium text-fg">{proposal.regionName}</span>
          <span className="text-xs text-fg-subtle">
            {proposal.theme.join(" · ")}
          </span>
        </span>
      </Td>
      <Td data-numeric>{formatDate(proposal.createdAt)}</Td>
      <Td>
        {confirmed ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-success-bg px-2 py-0.5 text-xs font-medium text-success">
            <CheckCircleIcon size={12} weight="fill" aria-hidden />
            확정
          </span>
        ) : (
          <span className="inline-flex rounded-full bg-unverified-bg px-2 py-0.5 text-xs font-medium text-unverified">
            {PROPOSAL_STATUS_LABEL[proposal.status]}
          </span>
        )}
      </Td>
      <Td className="sticky right-0 bg-surface">
        {confirmed ? (
          <span className="flex flex-wrap gap-1">
            {DOC_TABS.map((t) => (
              <Link
                key={t.key}
                href={`/promo/${proposal.id}?tab=${t.key}`}
                className="inline-flex h-8 cursor-pointer items-center rounded-md border border-line-strong bg-surface px-2.5 text-xs font-medium text-fg transition-colors duration-200 ease-out hover:border-primary hover:bg-primary-subtle hover:text-primary"
              >
                {t.label}
              </Link>
            ))}
          </span>
        ) : (
          <span className="flex flex-wrap items-center gap-2 text-xs text-fg-muted">
            확정 후 생성됩니다
            <Link
              href={`/proposals/${proposal.id}`}
              className="font-medium text-primary underline underline-offset-2"
            >
              이어서 작업
            </Link>
          </span>
        )}
      </Td>
    </tr>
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

