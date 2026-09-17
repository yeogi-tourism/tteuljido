import Link from "next/link";
import {
  ArrowRightIcon,
  CalendarBlankIcon,
  MagnifyingGlassIcon,
  PencilSimpleLineIcon,
  SealCheckIcon,
  WarningIcon,
} from "@phosphor-icons/react/dist/ssr";
import { OpportunityAlerts } from "@/components/dashboard/OpportunityAlerts";
import { KoreaMap } from "@/components/dashboard/KoreaMap";
import Link2 from "next/link";
import { ProposalTable } from "@/components/proposals/ProposalTable";

/**
 * S1. 앱 홈(`/home`) — 지도로 지역을 고르거나, 두 기획 방식으로 바로 진입 + 최근 작업 복귀.
 * `/` 는 랜딩이 쓴다. screen-design.md 는 S1 을 `/` 로 적어두었으나,
 * 처음 방문자와 반복 사용자의 요구가 달라 분리했다 (MASTER.md 이탈 로그 참고).
 * 완료 조건: 각 기획 방식으로 1회 클릭 내 이동 (TTJ001).
 */
export default function HomePage() {
  return (
    <div className="flex flex-col">
      <Hero />

      <div className="mx-auto flex w-full max-w-[1440px] flex-col gap-8 px-4 py-8 md:px-6">
        <OpportunityAlerts />

        <section className="flex flex-col gap-3">
          <div className="flex flex-wrap items-baseline gap-2">
            <h2 className="text-sm font-semibold text-fg">최근 기획</h2>
            <Link2
              href="/proposals"
              className="ml-auto text-xs font-medium text-primary underline underline-offset-2"
            >
              전체 보기
            </Link2>
          </div>
          <ProposalTable limit={5} />
        </section>
      </div>
    </div>
  );
}

function Hero() {
  return (
    <section className="relative overflow-hidden border-b border-line bg-linear-to-b from-sky-200 via-sky-100 to-background">
      {/* 하늘하늘한 공기감용 장식. 데이터 위에 올라가지 않도록 뒤에만 깔린다 */}
      <span
        aria-hidden
        className="pointer-events-none absolute -left-24 -top-24 size-72 rounded-full bg-aqua-300 opacity-25 blur-3xl"
      />
      <span
        aria-hidden
        className="pointer-events-none absolute right-1/3 top-1/2 size-64 rounded-full bg-sand-200 opacity-40 blur-3xl"
      />

      <div className="relative mx-auto grid max-w-[1440px] items-center gap-8 px-4 py-10 md:grid-cols-[1.1fr_1fr] md:px-6 md:py-14">
        <div className="flex flex-col gap-5">
          <span className="inline-flex w-fit items-center rounded-full bg-surface/80 px-3 py-1 text-xs font-medium text-primary">
            한국관광데이터랩 · 2026
          </span>

          <h1 className="text-2xl font-bold leading-tight tracking-tight text-fg sm:text-3xl md:text-[2.25rem]">
            어디가 뜰지,
            <br />
            데이터가 먼저 알려줍니다.
          </h1>

          <p className="max-w-[46ch] text-md leading-relaxed text-fg-muted">
            지도에서 지역을 고르면 그 지역의 관광 흐름과 기회 카드가 열립니다.
            모든 추천에는 출처와 기준일이 함께 붙습니다.
          </p>

          <div className="flex flex-col gap-3 sm:flex-row">
            <EntryCard
              href="/dashboard"
              icon={<MagnifyingGlassIcon size={18} weight="bold" aria-hidden />}
              title="기회 찾아보기"
              desc="데이터가 먼저 유망 지역·테마를 고름"
              primary
            />
            <EntryCard
              href="/proposals/new"
              icon={<PencilSimpleLineIcon size={18} weight="bold" aria-hidden />}
              title="직접 요청하기"
              desc="지역·기간·테마·대상을 직접 선택"
            />
          </div>

          <ul className="mt-1 grid gap-x-6 gap-y-2 sm:grid-cols-3">
            <TrustPoint
              icon={<SealCheckIcon size={16} weight="fill" aria-hidden />}
              title="근거 표시"
              desc="추천마다 출처 API"
            />
            <TrustPoint
              icon={<CalendarBlankIcon size={16} weight="fill" aria-hidden />}
              title="기준일 병기"
              desc="언제 받은 데이터인지"
            />
            <TrustPoint
              icon={<WarningIcon size={16} weight="fill" aria-hidden />}
              title="확인 필요 표시"
              desc="미확정은 단정하지 않음"
            />
          </ul>
        </div>

        <div className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-4 shadow-md md:p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1">
            <h2 className="shrink-0 text-sm font-semibold text-fg">
              지금 뜨는 지역
            </h2>
            <span className="shrink-0 text-xs text-asof">
              클릭하면 트렌드 레이더로
            </span>
          </div>
          <KoreaMap />
        </div>
      </div>
    </section>
  );
}

function TrustPoint({
  icon,
  title,
  desc,
}: {
  icon: React.ReactNode;
  title: string;
  desc: string;
}) {
  return (
    <li className="flex items-start gap-2">
      <span className="mt-0.5 text-primary">{icon}</span>
      <span className="flex flex-col">
        <span className="text-[13px] font-semibold text-fg">{title}</span>
        <span className="text-xs text-fg-muted">{desc}</span>
      </span>
    </li>
  );
}

function EntryCard({
  href,
  icon,
  title,
  desc,
  primary = false,
}: {
  href: string;
  icon: React.ReactNode;
  title: string;
  desc: string;
  primary?: boolean;
}) {
  return (
    <Link
      href={href}
      className={[
        "group flex flex-1 items-center gap-3 rounded-lg border p-3.5 transition-colors duration-200 ease-out",
        primary
          ? "border-transparent bg-primary text-on-primary hover:bg-primary-hover"
          : "border-line bg-surface hover:border-line-strong",
      ].join(" ")}
    >
      <span
        className={[
          "inline-flex size-9 shrink-0 items-center justify-center rounded-md",
          primary ? "bg-white/15 text-on-primary" : "bg-primary-subtle text-primary",
        ].join(" ")}
      >
        {icon}
      </span>
      <span className="flex min-w-0 flex-col">
        <span
          className={`text-sm font-semibold ${primary ? "text-on-primary" : "text-fg"}`}
        >
          {title}
        </span>
        <span
          className={`truncate text-xs ${primary ? "text-on-primary/80" : "text-fg-muted"}`}
        >
          {desc}
        </span>
      </span>
      <ArrowRightIcon
        size={16}
        weight="bold"
        aria-hidden
        className={`ml-auto shrink-0 transition-transform duration-200 ease-out group-hover:translate-x-0.5 ${
          primary ? "text-on-primary" : "text-primary"
        }`}
      />
    </Link>
  );
}
