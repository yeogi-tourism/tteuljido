"use client";

import { useEffect } from "react";
import Link from "next/link";
import Image from "next/image";
import { usePathname, useRouter } from "next/navigation";
import { AppBottomNav, AppSidebar } from "./AppNav";
import { HealthBadge } from "./HealthBadge";
import { DataAttribution } from "./DataAttribution";
import { useSession } from "@/lib/sessionContext";

/** 세션 없이 볼 수 있는 화면 — 사이드바·지역 셀렉터도 붙지 않는다 */
const PUBLIC_PATHS = new Set(["/", "/login"]);

/**
 * 로그인은 했지만 메뉴를 붙이지 않는 화면.
 * `/password` 는 임시 비밀번호 상태에서 **벗어날 수 없는 화면**이라 메뉴를 주면
 * 눌러도 되돌아오는 링크가 된다 (screen-design.md S0-1).
 */
const BARE_PATHS = new Set(["/password"]);

/**
 * 랜딩(`/`)·로그인(`/login`)과 앱 화면의 껍데기가 다르다.
 * - 공개: 넓게. 사이드바 없음, CTA 만
 * - 비밀번호 변경: 헤더만. 메뉴 없음
 * - 앱: 사이드바(≥1024) / 하단탭(<1024)
 *
 * 지역 선택기는 헤더에 없다 — 지역이 필요한 화면(대시보드, 기획 만들기)마다
 * 그 화면 안에 자체 선택기를 둔다. 예전엔 헤더에도 있어서 같은 값을 바꾸는
 * 컨트롤이 두 곳에 보이는 이질감이 있었다(그마저도 /dashboard에선 페이지
 * 안 선택기와 겹쳐 숨겨야 했다) — 화면마다 필요한 곳에만 두는 쪽으로 정리했다.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isPublic = PUBLIC_PATHS.has(pathname);
  const isBare = BARE_PATHS.has(pathname);

  return (
    <>
      <SessionGate />

      <header className="sticky top-0 z-10 border-b border-line bg-surface">
        <div className="mx-auto flex h-14 max-w-[1440px] items-center justify-between gap-4 px-4 md:px-6">
          <Link
            href={isPublic ? "/" : "/home"}
            className="flex shrink-0 items-center gap-2 text-base font-bold tracking-tight text-fg hover:text-primary"
          >
            <Image src="/site-icon.png" alt="" width={28} height={28} />
            뜰지도
            <span className="hidden text-[11px] font-medium tracking-wide text-fg-subtle sm:inline">
              관광상품 기획 자동화
            </span>
          </Link>

          {isPublic ? (
            pathname === "/" && (
              <Link
                href="/login"
                className="inline-flex h-10 items-center rounded-md bg-primary px-4 text-sm font-semibold text-on-primary transition-colors duration-200 ease-out hover:bg-primary-hover"
              >
                시작하기
              </Link>
            )
          ) : isBare ? (
            <UserChip />
          ) : (
            <span className="flex items-center gap-3">
              <HealthBadge />
              <UserChip />
            </span>
          )}
        </div>
      </header>

      {isPublic || isBare ? (
        <>
          <main id="main">{children}</main>
          <footer className="border-t border-line bg-surface px-4 py-4 text-center">
            <DataAttribution />
          </footer>
        </>
      ) : (
        <>
          <div className="flex min-h-[calc(100dvh-3.5rem)]">
            <AppSidebar />
            <main id="main" className="flex min-w-0 flex-1 flex-col">
              <div className="flex-1">{children}</div>
              <footer className="border-t border-line bg-surface px-4 py-4 text-center">
                <DataAttribution />
              </footer>
            </main>
          </div>
          <AppBottomNav />
        </>
      )}
    </>
  );
}

/**
 * 화면 게이트 (TTJ068, TTJ070).
 *
 * 두 가지를 막는다.
 *   1. 미로그인 상태로 앱 화면 진입 → `/login?next=...`
 *   2. 임시 비밀번호 상태로 다른 화면 진입 → `/password` (변경 전엔 못 벗어난다)
 *
 * **이건 접근 통제가 아니다.** 브라우저에서 우회할 수 있다. 실제 차단은 서버가 한다 —
 * 미로그인은 401, 임시 비밀번호 상태는 403 PASSWORD_CHANGE_REQUIRED
 * (functional-spec.md F-A2·A3). 여기는 사용자가 막다른 화면을 보지 않게 하는 편의다.
 */
function SessionGate() {
  const pathname = usePathname();
  const router = useRouter();
  const { session, ready, mustChangePassword } = useSession();

  useEffect(() => {
    // ready 전에는 판단하지 않는다 — 서버에 묻기 전이라 항상 로그아웃으로 보인다
    if (!ready) return;

    if (!session) {
      if (PUBLIC_PATHS.has(pathname)) return;
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
      return;
    }

    if (mustChangePassword && pathname !== "/password") {
      router.replace("/password");
      return;
    }

    // 이미 로그인한 상태로 /login 에 오면 홈(또는 next)으로 보낸다
    if (pathname === "/login") {
      const raw = new URLSearchParams(window.location.search).get("next");
      const next = raw && raw.startsWith("/") && !raw.startsWith("//") ? raw : "/home";
      router.replace(next);
    }
  }, [ready, session, mustChangePassword, pathname, router]);

  return null;
}

function UserChip() {
  const { session, signOut } = useSession();
  const router = useRouter();

  if (!session) return null;

  const { user, org } = session;

  return (
    <span className="flex items-center gap-2">
      <span className="hidden flex-col leading-tight sm:flex">
        <span className="text-xs font-semibold text-fg">
          {user.name}
          <span className="ml-1 font-normal text-fg-subtle">{user.title}</span>
        </span>
        <span className="text-[11px] text-fg-subtle">
          {org.name} · {user.department}
        </span>
      </span>
      {user.role === "admin" && (
        <span className="rounded-full bg-primary-subtle px-2 py-0.5 text-[11px] font-medium text-primary">
          관리자
        </span>
      )}
      <button
        type="button"
        onClick={() => {
          void signOut().then(() => router.replace("/login"));
        }}
        className="cursor-pointer rounded-md px-2 py-1.5 text-xs font-medium text-fg-muted transition-colors duration-200 ease-out hover:bg-unverified-bg hover:text-fg"
      >
        로그아웃
      </button>
    </span>
  );
}
