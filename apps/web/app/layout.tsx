import type { Metadata, Viewport } from "next";
import "./globals.css";
import { RegionProvider } from "@/lib/regionContext";
import { AppShell } from "@/components/ui/AppShell";
import { ToastProvider } from "@/components/ui/Toast";

export const metadata: Metadata = {
  title: "뜰지도 — 관광상품 기획 자동화",
  description:
    "관광 데이터로 유망 지역·테마를 찾고, 근거가 붙은 관광상품 기획안을 만듭니다.",
  icons: {
    icon: { url: "/site-icon.png", type: "image/png" },
    shortcut: "/site-icon.png",
    apple: "/site-icon.png",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  // maximumScale/userScalable 을 건드리지 않는다 — 확대 차단 금지
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ko">
      <body className="min-h-dvh antialiased">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-on-primary"
        >
          본문 바로가기
        </a>
        <RegionProvider>
          <ToastProvider>
            <AppShell>{children}</AppShell>
          </ToastProvider>
        </RegionProvider>
      </body>
    </html>
  );
}
