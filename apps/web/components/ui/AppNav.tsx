"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ChartLineUpIcon,
  FileTextIcon,
  FolderOpenIcon,
  MapTrifoldIcon,
  PencilSimpleLineIcon,
  UsersThreeIcon,
} from "@phosphor-icons/react/dist/ssr";
import { useSession } from "@/lib/sessionContext";

/**
 * 전 화면 공통 내비게이션.
 * - ≥1024px: 좌측 사이드바 (MASTER.md 5장 adaptive-navigation)
 * - <1024px: 하단 탭바. 항목 5개 이하 유지 (bottom-nav-limit)
 *
 * 아이콘만 쓰지 않는다 — 라벨 병기 (nav-label-icon).
 * 현재 위치는 색+배경+aria-current 로 표시 (nav-state-active).
 */
const ITEMS = [
  { href: "/home", label: "지도", desc: "지금 뜨는 지역", Icon: MapTrifoldIcon },
  {
    href: "/dashboard",
    label: "트렌드 레이더",
    desc: "지역 지표·기회 카드",
    Icon: ChartLineUpIcon,
  },
  {
    href: "/proposals/new",
    label: "기획 만들기",
    desc: "조건 입력 → 3안 생성",
    Icon: PencilSimpleLineIcon,
  },
  {
    href: "/proposals",
    label: "내 기획",
    desc: "저장한 기획 목록",
    Icon: FolderOpenIcon,
  },
  {
    href: "/promo",
    label: "문서·홍보물",
    desc: "기획서·보고서·일정표·홍보",
    Icon: FileTextIcon,
  },
];

/**
 * 관리자 전용 메뉴 (TTJ069).
 *
 * 사이드바에만 둔다 — 하단 탭바는 5개 상한이 있고(MASTER.md bottom-nav-limit),
 * 조직 관리는 표를 다루는 화면이라 모바일에서 자주 쓰지 않는다.
 *
 * **메뉴를 숨기는 것은 접근 통제가 아니다.** URL 을 직접 치면 들어와지고,
 * 실제 차단은 서버의 403 이다 (screen-design.md S8 접근 통제 3겹).
 */
const ADMIN_ITEMS = [
  // "AI 운영 현황"(/admin/llm)은 사이드바에서만 숨겼다 — 화면·API 는 그대로 있다(TTJ064·065).
  // 다시 보이려면 { href: "/admin/llm", label: "AI 운영 현황", desc: "사용량·비용·품질", Icon: GaugeIcon } 을
  // 이 배열에 추가하고 GaugeIcon import 도 복구한다.
  {
    href: "/org",
    label: "조직 관리",
    desc: "직원 계정·권한",
    Icon: UsersThreeIcon,
  },
];

/**
 * 현재 메뉴 판정.
 *
 * startsWith 만 쓰면 `/proposals/new` 가 `내 기획`(/proposals)까지 켠다.
 * 하위 경로 소유권을 명시적으로 나눈다:
 *   /proposals/new        → 기획 만들기
 *   /proposals, /proposals/{id} → 내 기획
 *   /promo, /promo/{id}   → 결과물
 */
function useActive() {
  const pathname = usePathname();

  return (href: string) => {
    if (href === "/proposals/new") return pathname === "/proposals/new";
    if (href === "/proposals")
      return pathname === "/proposals" || /^\/proposals\/(?!new$)[^/]+$/.test(pathname);
    if (href === "/home") return pathname === "/home";
    return pathname === href || pathname.startsWith(`${href}/`);
  };
}

export function AppSidebar() {
  const isActive = useActive();
  const { isAdmin } = useSession();

  const item = ({ href, label, desc, Icon }: (typeof ITEMS)[number]) => {
    const active = isActive(href);
    return (
      <Link
        key={href}
        href={href}
        aria-current={active ? "page" : undefined}
        className={`flex items-start gap-2.5 rounded-lg px-3 py-2.5 transition-colors duration-200 ease-out ${
          active
            ? "bg-primary-subtle text-primary"
            : "text-fg-muted hover:bg-unverified-bg hover:text-fg"
        }`}
      >
        <Icon
          size={18}
          weight={active ? "fill" : "regular"}
          aria-hidden
          className="mt-0.5 shrink-0"
        />
        <span className="flex min-w-0 flex-col">
          <span
            className={`text-sm font-medium ${active ? "text-primary" : "text-fg"}`}
          >
            {label}
          </span>
          <span className="text-xs text-fg-subtle">{desc}</span>
        </span>
      </Link>
    );
  };

  return (
    <aside className="sticky top-14 hidden h-[calc(100dvh-3.5rem)] w-60 shrink-0 flex-col justify-between border-r border-line bg-surface lg:flex">
      <nav aria-label="주요 메뉴" className="flex flex-col gap-1 p-3">
        {ITEMS.map(item)}

        {isAdmin && (
          <>
            <hr className="my-2 border-line" />
            {ADMIN_ITEMS.map(item)}
          </>
        )}
      </nav>

      {/* 제품의 전제를 화면에서 계속 상기시킨다 — 이 원칙이 흐려지면 서비스 이유가 사라진다 */}
      <div className="m-3 flex flex-col gap-1 rounded-lg bg-evidence-bg p-3">
        <span className="text-xs font-semibold text-evidence">
          데이터 근거 우선 원칙
        </span>
        <span className="text-xs leading-relaxed text-fg-muted">
          모든 추천은 한국관광공사 공식 데이터를 기반으로 만들어집니다.
        </span>
      </div>
    </aside>
  );
}

export function AppBottomNav() {
  const isActive = useActive();

  return (
    <nav
      aria-label="주요 메뉴"
      className="sticky bottom-0 z-10 flex border-t border-line bg-surface lg:hidden"
    >
      {ITEMS.map(({ href, label, Icon }) => {
        const active = isActive(href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={`flex min-h-14 flex-1 flex-col items-center justify-center gap-0.5 py-2 text-xs font-medium transition-colors duration-200 ease-out ${
              active ? "text-primary" : "text-fg-muted"
            }`}
          >
            <Icon size={20} weight={active ? "fill" : "regular"} aria-hidden />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
