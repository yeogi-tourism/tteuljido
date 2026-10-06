#!/usr/bin/env bash
# 로컬에서 Next.js를 빌드해 standalone 산출물만 EC2로 보낸다.
# EC2에서 next build를 직접 하지 않는다 — RAM 1GB에서 OOM (deployment-spec.md 4-4).
set -euo pipefail

EC2_HOST="${EC2_HOST:?EC2_HOST 환경변수 필요 (예: ubuntu@tteuljido.duckdns.org)}"
KEY="${EC2_KEY:?EC2_KEY 환경변수 필요 (.pem 경로)}"
REMOTE_DIR="${REMOTE_DIR:-~/tteuljido-api}"

# demo 빌드는 상대경로(/api/...)로 호출해야 한다 — 로컬 값이 번들에 박히면 안 된다.
# unset이 아니라 빈 문자열로 명시 지정한다: Next.js는 process.env에 이미 있는 키를
# .env.local이 덮어쓰지 않는다 — unset만 하면 .env.local의 로컬 URL이 다시 채워진다
# (2026-09-17 실측 — 로그인이 http://localhost:8000으로 요청을 보내던 버그의 원인).
export NEXT_PUBLIC_API_BASE_URL=""
export NEXT_PUBLIC_DATA_SOURCE=api

cd "$(dirname "$0")/../apps/web"
npm ci
npm run build

rm -rf ../../web-build
cp -r .next/standalone ../../web-build
cp -r .next/static     ../../web-build/.next/static
[ -d public ] && cp -r public ../../web-build/public
# compose 의 tmpfs 마운트 지점 — 없으면 web 컨테이너가 시작되지 않는다
mkdir -p ../../web-build/.next/cache

cd ../..
rsync -az --delete -e "ssh -i $KEY" web-build/ "$EC2_HOST:$REMOTE_DIR/web-build/"
ssh -i "$KEY" "$EC2_HOST" "cd $REMOTE_DIR && mkdir -p web-build/.next/cache && docker compose -f docker-compose.demo.yml up -d web && docker compose -f docker-compose.demo.yml restart web"
