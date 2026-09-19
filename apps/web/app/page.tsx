import Link from "next/link";
import {
  ArrowRightIcon,
  ChartLineUpIcon,
  MapTrifoldIcon,
  SealCheckIcon,
  SparkleIcon,
} from "@phosphor-icons/react/dist/ssr";
import { KoreaMap } from "@/components/dashboard/KoreaMap";

/**
 * 랜딩 — 처음 오는 사람(심사위원·신규 담당자)을 위한 화면.
 * 사이드바 없이 넓게 쓴다. 반복 사용자는 /home 으로 바로 들어간다.
 */
export default function LandingPage() {
  return (
    <div className="flex flex-col">
      <Hero />
      <HowItWorks />
      <EvidenceSection />
      <DemoSection />
      <TourSection />
      <ClosingCta />
    </div>
  );
}

function Hero() {
  return (
    <section className="relative overflow-hidden bg-linear-to-b from-sky-200 via-sky-100 to-background">
      <span
        aria-hidden
        className="pointer-events-none absolute -left-32 -top-32 size-96 rounded-full bg-aqua-300 opacity-25 blur-3xl"
      />
      <span
        aria-hidden
        className="pointer-events-none absolute -right-20 top-1/3 size-80 rounded-full bg-sand-200 opacity-40 blur-3xl"
      />

      <div className="relative mx-auto grid max-w-[1200px] items-center gap-10 px-4 py-14 md:grid-cols-[1.05fr_1fr] md:px-6 md:py-20">
        <div className="flex flex-col gap-6">
          <span className="inline-flex w-fit items-center gap-1.5 rounded-full bg-surface px-3 py-1.5 text-xs font-medium text-primary shadow-sm">
            <SparkleIcon size={13} weight="fill" aria-hidden />
            2026 한국관광데이터랩 공모전 · 지정과제 7
          </span>

          <h1 className="text-3xl font-bold leading-[1.25] tracking-tight text-fg md:text-[2.75rem]">
            어디가 뜰지,
            <br />
            데이터가 먼저 알려줍니다.
          </h1>

          <p className="max-w-[52ch] text-lg leading-relaxed text-fg-muted">
            지역 관광 흐름에서 관광상품 기회를 먼저 찾아내고, 조건을 입력하면 근거가
            붙은 관광상품 기획안을 만들어 드립니다. 지자체와 여행사 담당자를 위한
            도구입니다.
          </p>

          <div className="flex flex-wrap items-center gap-3">
            <Link
              href="/login?next=/home"
              className="inline-flex h-12 cursor-pointer items-center gap-2 rounded-lg bg-primary px-6 text-base font-semibold text-on-primary transition-colors duration-200 ease-out hover:bg-primary-hover"
            >
              지도에서 시작하기
              <ArrowRightIcon size={18} weight="bold" aria-hidden />
            </Link>
            <Link
              href="/login?next=/dashboard"
              className="inline-flex h-12 cursor-pointer items-center gap-2 rounded-lg border border-line-strong bg-surface px-5 text-base font-medium text-fg transition-colors duration-200 ease-out hover:border-primary"
            >
              트렌드 레이더 보기
            </Link>
          </div>

          <p className="text-sm text-fg-subtle">
            심사용 계정으로 로그인해 둘러보세요.
          </p>
        </div>

        <div className="flex flex-col gap-3 rounded-2xl border border-line bg-surface p-5 shadow-lg">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="text-sm font-semibold text-fg">지금 뜨는 지역</h2>
            <span className="text-xs text-asof">실시간 기회 감지 현황</span>
          </div>
          <KoreaMap />
        </div>
      </div>
    </section>
  );
}

const STEPS = [
  {
    Icon: MapTrifoldIcon,
    title: "기회를 먼저 감지합니다",
    body: "방문자 변화·수요강도·집중률을 지역별로 훑어 관광상품이 될 만한 지점을 카드로 띄웁니다. 담당자가 찾아 나서지 않아도 됩니다.",
  },
  {
    Icon: SparkleIcon,
    title: "조건을 확인하고 3안을 만듭니다",
    body: "지역·기간·테마·대상을 직접 선택해 조건을 확정합니다. 비어 있거나 확인하지 못한 항목은 임의로 채우지 않습니다.",
  },
  {
    Icon: ChartLineUpIcon,
    title: "행정 문서까지 이어집니다",
    body: "기획서·일정표·채널별 홍보 콘텐츠를 한 번에 만듭니다. 인쇄해서 PDF로 저장할 수 있습니다.",
  },
];

function HowItWorks() {
  return (
    <section className="mx-auto flex w-full max-w-[1200px] flex-col gap-8 px-4 py-16 md:px-6">
      <div className="flex flex-col gap-2">
        <h2 className="text-2xl font-bold tracking-tight text-fg">
          기획 한 건에 걸리던 시간을 줄입니다
        </h2>
        <p className="max-w-[60ch] text-md leading-relaxed text-fg-muted">
          자료 찾기부터 보고서 작성까지 흩어져 있던 과정을 한 흐름으로 묶었습니다.
        </p>
      </div>

      <ol className="grid gap-4 md:grid-cols-3">
        {STEPS.map(({ Icon, title, body }, i) => (
          <li
            key={title}
            className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-5"
          >
            <span className="inline-flex size-10 items-center justify-center rounded-lg bg-primary-subtle text-primary">
              <Icon size={20} weight="fill" aria-hidden />
            </span>
            <span className="tabular text-xs font-semibold text-fg-subtle" data-numeric>
              STEP {i + 1}
            </span>
            <h3 className="text-base font-semibold text-fg">{title}</h3>
            <p className="text-sm leading-relaxed text-fg-muted">{body}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

function EvidenceSection() {
  return (
    <section className="border-y border-line bg-surface">
      <div className="mx-auto grid max-w-[1200px] items-center gap-8 px-4 py-16 md:grid-cols-2 md:px-6">
        <div className="flex flex-col gap-4">
          <span className="inline-flex w-fit items-center gap-1.5 rounded-full bg-evidence-bg px-3 py-1 text-xs font-semibold text-evidence">
            <SealCheckIcon size={13} weight="fill" aria-hidden />
            데이터 근거 우선 원칙
          </span>
          <h2 className="text-2xl font-bold tracking-tight text-fg">
            지어낸 장소는 한 곳도 넣지 않습니다
          </h2>
          <p className="max-w-[52ch] text-md leading-relaxed text-fg-muted">
            추천하는 모든 장소는 한국관광공사 공식 데이터에 존재하는 장소입니다.
            생성 과정에서 출처가 확인되지 않은 장소는 문서에 들어가기 전에
            걸러집니다. 화면의 모든 지표에는 어떤 API에서 언제 받은 값인지가 함께
            표시됩니다.
          </p>
          <p className="max-w-[52ch] text-md leading-relaxed text-fg-muted">
            운영시간·요금·예약 여부·실제 이동시간처럼 공공데이터로 확정할 수 없는
            항목은 단정하지 않고 <strong className="text-unverified">확인 필요</strong>로
            표시합니다.
          </p>
        </div>

        <ul className="flex flex-col gap-3">
          <ProofRow
            title="근거 뱃지"
            body="추천 옆의 근거 스탬프를 누르면 사용 API와 조회 시각이 나옵니다."
          />
          <ProofRow
            title="기준일 병기"
            body="모든 지표에 데이터를 받은 날짜가 붙습니다."
          />
          <ProofRow
            title="예측 구간 구분"
            body="집중 위험도는 예측값임을 라벨로 구분합니다."
          />
          <ProofRow
            title="근거 완전성"
            body="기획안마다 몇 %의 장소가 공식 출처를 가졌는지 보여줍니다."
          />
        </ul>
      </div>
    </section>
  );
}

function ProofRow({ title, body }: { title: string; body: string }) {
  return (
    <li className="flex items-start gap-3 rounded-lg border border-line bg-background p-4">
      <SealCheckIcon
        size={18}
        weight="fill"
        aria-hidden
        className="mt-0.5 shrink-0 text-primary"
      />
      <span className="flex flex-col gap-0.5">
        <span className="text-sm font-semibold text-fg">{title}</span>
        <span className="text-sm text-fg-muted">{body}</span>
      </span>
    </li>
  );
}

function DemoSection() {
  return (
    <section className="mx-auto flex w-full max-w-[1200px] flex-col gap-6 px-4 py-16 md:px-6">
      <div className="flex flex-col gap-2">
        <h2 className="text-2xl font-bold tracking-tight text-fg">
          두 가지 쓰임새로 만들었습니다
        </h2>
        <p className="text-md text-fg-muted">
          같은 데이터로 목적이 다른 문서가 나옵니다.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <DemoCard
          tag="지자체"
          title="대전 유성구 · 방문 분산"
          body="집중률이 높은 관광지의 부담을 인근으로 나누는 체류형 코스를 만들고, 장소별 근거를 담은 기획서까지 만듭니다."
          href="/login?next=%2Fdashboard%3Fregion%3D30200"
        />
        <DemoCard
          tag="여행사"
          title="거제시 · 캠핑 체류 기획"
          body="수요가 오르는 테마를 잡아 체류형 기획을 구성하고, 채널별 홍보 문구를 만듭니다."
          href="/login?next=%2Fdashboard%3Fregion%3D48310"
        />
      </div>
    </section>
  );
}

const TOUR_STEPS = [
  {
    title: "기회 카드",
    body: "지역별 방문 흐름에서 감지한 기회를 확인합니다.",
    href: "/login?next=/dashboard",
  },
  {
    title: "기획안 3안",
    body: "조건을 선택하면 서로 다른 세 가지 기획안이 나옵니다.",
    href: "/login?next=/proposals/new",
  },
  {
    title: "코스 편집",
    body: "장소를 교체하거나 추가하고 근거를 바로 확인합니다.",
    href: "/login?next=/proposals",
  },
  {
    title: "확정",
    body: "확인이 필요한 항목을 해소하면 코스를 확정합니다.",
    href: "/login?next=/proposals",
  },
  {
    title: "문서",
    body: "기획서·일정표·홍보 콘텐츠를 만들어 인쇄하거나 저장합니다.",
    href: "/login?next=/promo",
  },
];

function TourSection() {
  return (
    <section className="mx-auto flex w-full max-w-[1200px] flex-col gap-6 px-4 pb-16 md:px-6">
      <div className="flex flex-col gap-2">
        <h2 className="text-2xl font-bold tracking-tight text-fg">
          3분 둘러보기
        </h2>
        <p className="text-md text-fg-muted">
          다섯 단계로 기회 발견에서 문서까지 이어집니다.
        </p>
      </div>

      <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {TOUR_STEPS.map((step, i) => (
          <li key={step.title}>
            <Link
              href={step.href}
              className="group flex h-full flex-col gap-2 rounded-xl border border-line bg-surface p-4 transition-colors duration-200 ease-out hover:border-primary"
            >
              <span
                className="tabular text-xs font-semibold text-primary"
                data-numeric
              >
                {i + 1}단계
              </span>
              <h3 className="text-base font-semibold text-fg">{step.title}</h3>
              <p className="text-sm leading-relaxed text-fg-muted">
                {step.body}
              </p>
              <span className="mt-auto inline-flex items-center gap-1 pt-1 text-sm font-medium text-primary">
                로그인하고 보기
                <ArrowRightIcon
                  size={14}
                  weight="bold"
                  aria-hidden
                  className="transition-transform duration-200 ease-out group-hover:translate-x-0.5"
                />
              </span>
            </Link>
          </li>
        ))}
      </ol>
    </section>
  );
}

function DemoCard({
  tag,
  title,
  body,
  href,
}: {
  tag: string;
  title: string;
  body: string;
  href: string;
}) {
  return (
    <Link
      href={href}
      className="group flex flex-col gap-3 rounded-xl border border-line bg-surface p-5 transition-colors duration-200 ease-out hover:border-primary"
    >
      <span className="w-fit rounded-full bg-accent-bg px-2.5 py-1 text-xs font-semibold text-accent-ink">
        {tag}
      </span>
      <h3 className="text-lg font-semibold text-fg">{title}</h3>
      <p className="text-sm leading-relaxed text-fg-muted">{body}</p>
      <span className="mt-1 inline-flex items-center gap-1 text-sm font-medium text-primary">
        시나리오 보기
        <ArrowRightIcon
          size={14}
          weight="bold"
          aria-hidden
          className="transition-transform duration-200 ease-out group-hover:translate-x-0.5"
        />
      </span>
    </Link>
  );
}

function ClosingCta() {
  return (
    <section className="border-t border-line bg-linear-to-b from-background to-sky-100">
      <div className="mx-auto flex max-w-[1200px] flex-col items-center gap-5 px-4 py-16 text-center md:px-6">
        <h2 className="text-2xl font-bold tracking-tight text-fg">
          지금 어느 지역이 뜨고 있는지 확인해 보세요
        </h2>
        <Link
          href="/home"
          className="inline-flex h-12 cursor-pointer items-center gap-2 rounded-lg bg-primary px-6 text-base font-semibold text-on-primary transition-colors duration-200 ease-out hover:bg-primary-hover"
        >
          지도에서 시작하기
          <ArrowRightIcon size={18} weight="bold" aria-hidden />
        </Link>
      </div>
    </section>
  );
}

