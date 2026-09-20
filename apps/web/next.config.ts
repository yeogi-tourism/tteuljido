import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // 필수 — EC2 배포는 standalone 산출물만 전송한다 (deployment-spec.md 4-4).
  output: "standalone",
  // 레포 루트에 실수로 package-lock.json이 또 생기면 Turbopack이 그걸
  // 모노레포 루트로 오인해 standalone 산출물 경로가 apps/web/ 한 단계
  // 더 들어가버린다(2026-09-17 실측) — 루트를 이 디렉토리로 고정해 방지.
  turbopack: {
    root: import.meta.dirname,
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: "http://localhost:8000/api/:path*",
      },
    ];
  },
};

export default nextConfig;
