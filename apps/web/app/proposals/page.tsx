import Link from "next/link";
import { PlusIcon } from "@phosphor-icons/react/dist/ssr";
import { ProposalTable } from "@/components/proposals/ProposalTable";
import { ResetDemoData } from "@/components/proposals/ResetDemoData";
import { CAN_RESET_DEMO } from "@/lib/api/proposals";

/** 내 기획 — 저장된 기획 전체 목록 (TTJ003) */
export default function ProposalsPage() {
  return (
    <div className="mx-auto flex max-w-[1200px] flex-col gap-5 px-4 py-6 md:px-6">
      <div className="flex flex-wrap items-start gap-3">
        <div className="flex flex-col gap-1">
          <h1 className="text-xl font-bold tracking-tight text-fg">내 기획</h1>
          <p className="text-sm text-fg-muted">
            저장된 기획을 열면 마지막 저장 버전부터 이어서 작업합니다.
          </p>
        </div>
        <Link
          href="/proposals/new"
          className="ml-auto inline-flex h-11 cursor-pointer items-center gap-1.5 rounded-md bg-primary px-4 text-sm font-semibold text-on-primary transition-colors duration-200 ease-out hover:bg-primary-hover"
        >
          <PlusIcon size={16} weight="bold" aria-hidden />새 기획 만들기
        </Link>
      </div>

      <ProposalTable searchable />

      {/* 데모 저장소가 있을 때만. API 모드에서는 서버가 저장의 주인이라 초기화 개념이 없다 */}
      {CAN_RESET_DEMO && (
        <div className="flex justify-end">
          <ResetDemoData />
        </div>
      )}
    </div>
  );
}
