"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AppBottomNav, AppSidebar } from "./AppNav";
import { HealthBadge } from "./HealthBadge";
import { RegionSelector } from "./RegionSelector";

/**
 * 랜딩(`/`)과 앱 화면의 껍데기가 다르다.
 * - 랜딩: 넓게. 사이드바·지역 셀렉터 없음, CTA 만
 * - 앱: 사이드바(≥1024) / 하단탭(<1024) + 헤더 지역 셀렉터
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isLanding = pathname === "/";

  return (
    <>
      <header className="sticky top-0 z-10 border-b border-line bg-surface">
        <div className="mx-auto flex h-14 max-w-[1440px] items-center justify-between gap-4 px-4 md:px-6">
          <Link
            href={isLanding ? "/" : "/home"}
            className="flex items-baseline gap-2 text-base font-bold tracking-tight text-fg hover:text-primary"
          >
            뜰지도
            <span className="hidden text-[11px] font-medium tracking-wide text-fg-subtle sm:inline">
              관광상품 기획 자동화
            </span>
          </Link>

          {isLanding ? (
            <Link
              href="/home"
              className="inline-flex h-10 items-center rounded-md bg-primary px-4 text-sm font-semibold text-on-primary transition-colors duration-200 ease-out hover:bg-primary-hover"
            >
              시작하기
            </Link>
          ) : (
            <span className="flex items-center gap-3">
              <HealthBadge />
              <RegionSelector />
            </span>
          )}
        </div>
      </header>

      {isLanding ? (
        <main id="main">{children}</main>
      ) : (
        <>
          <div className="flex min-h-[calc(100dvh-3.5rem)]">
            <AppSidebar />
            <main id="main" className="min-w-0 flex-1">
              {children}
            </main>
          </div>
          <AppBottomNav />
        </>
      )}
    </>
  );
}
