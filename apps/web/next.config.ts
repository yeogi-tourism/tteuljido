import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // 필수 — EC2 배포는 standalone 산출물만 전송한다 (deployment-spec.md 4-4).
  output: "standalone",
};

export default nextConfig;
