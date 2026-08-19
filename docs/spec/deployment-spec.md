# 배포 환경 명세서 (뜰지도)

> **이 문서의 위치.** 다른 명세서가 "무엇을 어떻게 만드는가"라면, 이 문서는
> **"그것을 어디에 올리고, 어떻게 살려 두고, 얼마가 드는가"** 를 정의한다.
> 환경 구분, 인프라 구성, 환경변수 전체 목록, 배포 절차, 비용 상한, 데모 대비 체크리스트.
>
> 관련: `backend-structure.md` · `frontend-structure.md` · `external-api-spec.md`(트래픽 한도) · `prompt-spec.md`(LLM 비용) · `test-plan.md`(9장 데모)
> 작성일 2026-08-10. 개정 2026-08-10 — 프론트 호스팅을 Vercel → 동일 EC2로 변경(0-1 참고).

---

## 0. 결정 요약

| 항목 | 결정 | 근거 |
|---|---|---|
| 전체 호스팅 | **AWS EC2 `t3.micro` 1대에 프론트·백엔드 동거** | 동일 오리진 확보 (0-1) |
| 라우팅 | **Caddy 경로 분기** — `/api/*`→FastAPI, `/*`→Next.js | 리버스 프록시 1대로 해결 |
| DB | **EC2 안에 Docker Postgres + pgvector** | RDS 프리티어는 12개월 한정. pgvector 필요 (`data-model.md` 6장 확정①) |
| 인증서 | **Caddy + Let's Encrypt 자동** | 갱신까지 자동 |
| 도메인 | **DuckDNS 무료 서브도메인** | HTTPS에 도메인 필수. 유료 도메인 불필요 |
| 프론트 빌드 | **로컬/CI에서 빌드 → 산출물만 EC2로 전송** | t3.micro에서 `next build` 시 OOM (4-4) |
| 컨테이너 | **docker compose** | caddy · web · api · db 4서비스 |
| CI/CD | **없음 (수동 배포 스크립트)** | 팀원 2명·공모전 일정 |
| 리전 | **ap-northeast-2 (서울)** | 심사 시연 지연 최소화 |

### 0-1. 왜 프론트를 별도 호스팅(Vercel)에서 EC2로 옮겼나

**동일 오리진이 되면 경계면 버그 한 종류가 통째로 사라진다.**

| 분리 배포일 때 | 동거 배포일 때 |
|---|---|
| `CORS_ORIGINS` 설정·동기화 필요 | **CORS 자체가 발생하지 않음** |
| 프론트 https + 백엔드 http → **mixed content 차단** | 오리진이 같아 애초에 불가능한 상황 |
| `NEXT_PUBLIC_API_BASE_URL` 값 불일치 시 전 API 실패 | 상대경로 사용 — 값 자체가 없음 |
| 도메인·인증서 2벌 | 1벌 |

`integration-qa` 스킬의 환경변수 대조 항목 4개 중 3개가 없어진다. 팀원 2명이 각자 다른 환경에서 개발하는 구조(`CLAUDE.md` 변경 이력)에서 **설정 불일치가 가장 흔한 사고 원인**이라 이 이득이 크다.

**요구사항 4.4 "프론트·백엔드 별도 배포, REST 경계"는 유지된다** — 서로 다른 프로세스·컨테이너이고 통신은 REST뿐이다. 물리 호스트를 공유할 뿐 코드·배포 단위는 분리돼 있다.

**대신 감수하는 것:** EC2가 죽으면 프론트도 같이 죽는다. 단일 장애점. 심사 대비는 10장(백업·시연 영상)으로 보완한다.

> **이 문서의 "확정"은 공모전 데모까지의 결정이다.** 실제 서비스 규모로 가면 프론트를 CDN으로 분리하고 RDS·ALB를 세워야 하지만, 지금 그걸 하면 프리티어를 벗어나고 운영 부담이 개발을 잡아먹는다.

---

## 1. 환경 구분

| 환경 | 프론트 | 백엔드 | 오리진 | DB | 공공API | LLM |
|---|---|---|---|---|---|---|
| **local** | `localhost:3000` (`next dev`) | `localhost:8000` | **다름** → CORS 필요 | 로컬 docker Postgres | mock 우선 | `mock` |
| **demo** (=운영) | `https://<도메인>/` | `https://<도메인>/api/` | **같음** → CORS 불필요 | EC2 docker Postgres | 실제 개발계정 키 | 실제 프로바이더 |

> **local만 오리진이 다르다.** `next dev`의 HMR 때문에 로컬에서까지 Caddy를 띄우진 않는다. 따라서 **CORS 설정은 local 전용으로 남긴다**(5-1). demo에서는 동작하지 않아도 무방하지만, 설정을 지우면 로컬 개발이 깨지므로 유지한다.

**staging을 만들지 않는다.** 팀 2명·EC2 1대에서 환경을 늘리면 프리티어 시간(750h/월)을 두 대가 나눠 쓰게 되고 설정 동기화 실수가 늘어난다. demo 배포 전 반드시 local에서 통합 테스트(T-I) 통과.

---

## 2. AWS 계정과 프리티어

### 2-1. 계정 유형 확인 — 먼저 할 것

AWS 프리티어는 **2025년 7월부터 신규 계정 구조가 바뀌었다.**

| 가입 시점 | 구조 | 이 프로젝트에서 |
|---|---|---|
| 2025-07 **이전** | 12개월 프리티어 (EC2 750h/월 등) | 그대로 사용 |
| 2025-07 **이후** | **크레딧 방식** — 가입 시 $100, 활동별 추가 최대 $100. 6개월 또는 크레딧 소진까지 | **Free Plan 선택 필수** |

**신규 계정이면 가입 시 Free Plan을 선택한다.** 크레딧을 다 쓰면 계정이 정지될 뿐 청구되지 않는다. Paid Plan을 고르면 크레딧 소진 후 그대로 과금된다.

공모전 심사 종료까지만 살아 있으면 되므로 어느 쪽이든 충분하다.

### 2-2. 절대 만들지 않을 것 — 프리티어 밖 과금원

| 서비스 | 비용 | 이 프로젝트 대응 |
|---|---|---|
| **NAT Gateway** | ~$32/월 | **만들지 않는다.** 퍼블릭 서브넷 + 인터넷 게이트웨이만 |
| **ALB / NLB** | ~$16/월 | 쓰지 않는다. EC2에 Caddy 직접 |
| **RDS** (프리티어 종료 후) | ~$15/월 | Docker Postgres |
| **미연결 Elastic IP** | ~$3.6/월 | EIP를 만들면 반드시 EC2에 연결. 인스턴스 종료 시 EIP 즉시 해제 |
| **NAT/VPC 엔드포인트** | 시간당 과금 | 만들지 않는다 |
| **EBS 30GB 초과** | GB당 | 볼륨 20GB 고정 |
| **CloudWatch 상세 모니터링** | 인스턴스당 | 기본(5분) 유지 |

VPC 구성은 **기본 VPC 그대로** 쓴다. 커스텀 VPC를 만들면 NAT를 만들고 싶어진다.

### 2-3. 필수 안전장치

배포 착수 전에 전부 설정한다.

1. **루트 계정 MFA 활성화**
2. **Billing → Budgets**: $1 알림, $5 알림 (이메일)
3. **IAM 사용자로 작업**, 루트 계정 상시 사용 금지
4. **액세스 키를 git에 커밋하지 않는다** — `.gitignore`에 `.env*` 확인. 유출 시 자동화 봇이 즉시 EC2를 대량 생성해 수천 달러가 발생한다. 프리티어 사고 원인 1위
5. 첫 주는 **매일 Cost Explorer 1회 확인**

> git에 키를 커밋했다면: 커밋을 되돌리는 것으로는 부족하다. **AWS 콘솔에서 해당 키를 즉시 비활성화·삭제**한 뒤 새 키를 발급한다. 공개 리포지토리는 커밋 후 수 분 내에 스캔된다.

### 2-4. HTTPS와 도메인

동일 오리진이 되어 mixed content 문제는 사라졌지만 **HTTPS는 여전히 필요하다** — 공개 서비스이고 심사위원이 브라우저로 접속한다. `http://` 사이트는 브라우저가 "안전하지 않음"으로 표시한다.

IP 주소로는 Let's Encrypt 인증서를 발급받을 수 없다 → 도메인이 필요하다 → **DuckDNS 무료 서브도메인**(`tteuljido.duckdns.org`)에 Elastic IP를 연결하고 Caddy가 자동 발급·갱신한다.

**도메인 1개로 프론트·백엔드가 모두 커버된다.** 이게 A안을 고른 실질적 이득이다.

---

## 3. 아키텍처

```
                         사용자 브라우저
                               │
                               │ https://tteuljido.duckdns.org
                               ▼
   ┌───────────────────────────────────────────────────────────┐
   │                EC2 t3.micro (ap-northeast-2a)             │
   │                                                           │
   │   ┌─────────────────────────────────────────────────┐     │
   │   │  Caddy  :80 :443   (Let's Encrypt 자동)          │     │
   │   │     ├── /api/*  ─────────────┐                  │     │
   │   │     └── /*      ──────┐      │                  │     │
   │   └───────────────────────┼──────┼──────────────────┘     │
   │                           ▼      ▼                        │
   │            ┌──────────────────┐  ┌────────────────────┐   │
   │            │ Next.js :3000    │  │ FastAPI :8000      │   │
   │            │ (standalone)     │  │ (uvicorn)          │   │
   │            └──────────────────┘  └─────────┬──────────┘   │
   │                                            ▼              │
   │                                  ┌────────────────────┐   │
   │                                  │ Postgres 16        │   │
   │                                  │ + pgvector         │   │
   │                                  └────────────────────┘   │
   │                                                           │
   │   cron 03:00 → 수집 배치 / 03:30 → 기회카드 재계산         │
   └────────────────────────────┬──────────────────────────────┘
                                │ https
            ┌───────────────────┼───────────────────┐
            ▼                                       ▼
   ┌──────────────────┐                   ┌──────────────────┐
   │ 한국관광공사      │                   │ LLM 프로바이더    │
   │ TourAPI (개발계정)│                   │ (미확정)          │
   │ 1,000건/일       │                   └──────────────────┘
   └──────────────────┘

   정적 이미지(선택): S3 + CloudFront — 프리티어. 1차 미도입
```

**브라우저 → Next.js → FastAPI 경로는 없다.** 프론트는 `fetchJson`으로 **브라우저에서 직접** `/api/*`를 호출한다(`frontend-structure.md` 타입 안전 fetch 패턴). Next.js 서버는 화면만 서빙한다.

### 3-1. 왜 EC2 한 대인가

| 대안 | 탈락 이유 |
|---|---|
| Lambda + API Gateway | LLM 생성이 10~30초. 콜드스타트 + pgvector 연결 풀 문제. 배치 스케줄러도 별도 필요 |
| ECS/Fargate | 프리티어 없음 |
| EC2 + RDS 분리 | RDS 프리티어 12개월 한정, 신규 계정은 크레딧 소진. 두 대분 관리 부담 |
| S3 + CloudFront (프론트 정적) | **`output: export`가 동적 라우트를 못 씀.** `proposals/[id]`, `promo/[proposalId]`의 ID가 런타임 생성이라 `generateStaticParams` 불가. 라우팅을 쿼리파라미터로 바꿔야 하는데 `frontend-structure.md` 설계가 깨짐 |
| Amplify Hosting | Next SSR 지원하나 프리티어 12개월/크레딧 차감. 동일 오리진 이득도 없음 |
| Railway/Render 무료 | 무료 티어 슬립(cold start) — 심사 중 첫 요청이 30초 걸리면 치명적 |

---

## 4. 컴포넌트별 스펙

### 4-1. EC2

| 항목 | 값 |
|---|---|
| 인스턴스 | `t3.micro` (2 vCPU / 1 GiB RAM) |
| AMI | Ubuntu 22.04 LTS (x86_64) |
| 스토리지 | gp3 **20 GB** (프리티어 30GB 한도 내) |
| 리전/AZ | `ap-northeast-2a` |
| 퍼블릭 IP | **Elastic IP 1개** (DuckDNS A 레코드 대상) |
| 키페어 | 팀 공용 `.pem` — **git 커밋 금지**, 별도 공유 |

**스왑 4GB 필수.** RAM 1GB에 Caddy + Next + FastAPI + Postgres 4개가 올라간다. 스왑 없이는 수집 배치가 도는 순간 OOM으로 컨테이너가 죽는다.

```bash
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
sudo sysctl vm.swappiness=10          # 스왑은 비상용, 평시엔 RAM 우선
echo 'vm.swappiness=10' | sudo tee -a /etc/sysctl.conf
```

**메모리 예산 (대략):**

| 프로세스 | 상시 |
|---|---|
| Postgres | ~150 MB |
| FastAPI (uvicorn) | ~150 MB |
| Next.js standalone | ~100 MB |
| Caddy | ~20 MB |
| OS | ~200 MB |
| **소계** | **~620 MB** |
| 여유 (1 GiB 기준) | ~400 MB ← 수집 배치·임베딩 계산이 여기서 튄다 |

여유가 400MB뿐이라 **배치는 반드시 새벽 cron으로 분리한다**(7장). 시연 중 배치를 수동 실행하지 않는다.

### 4-2. 보안 그룹

| 방향 | 포트 | 소스 | 용도 |
|---|---|---|---|
| 인바운드 | 22 | **팀원 고정 IP만** | SSH |
| 인바운드 | 80 | 0.0.0.0/0 | Let's Encrypt 챌린지 + HTTPS 리다이렉트 |
| 인바운드 | 443 | 0.0.0.0/0 | 프론트 + API |
| 아웃바운드 | 전체 | 0.0.0.0/0 | 공공API·LLM 호출 |

**3000·8000·5432를 열지 않는다.** 전부 docker 내부 네트워크에서만 접근하고 외부 노출은 Caddy가 단독으로 한다. 8000을 열어두면 CORS·인증 없는 API가 그대로 공개된다.

**22번을 0.0.0.0/0으로 열지 않는다.** 공개 SSH는 몇 분 안에 무차별 로그인 시도를 받는다. 팀원 IP가 유동이면 접속할 때만 열고 닫거나 EC2 Instance Connect를 쓴다.

### 4-3. Docker Compose 구성

```yaml
# 프로젝트 루트 docker-compose.yml (실제 파일은 구현 시 작성 — 아래는 규격)
services:
  caddy:
    image: caddy:2
    ports: ["80:80", "443:443"]
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy_data:/data
      - caddy_config:/config
    depends_on: [web, api]
    restart: unless-stopped
    logging: &logging
      driver: json-file
      options: { max-size: "10m", max-file: "3" }

  web:
    image: node:20-alpine
    working_dir: /app
    command: node server.js
    environment:
      PORT: "3000"
      HOSTNAME: "0.0.0.0"
    volumes:
      - ./web-build:/app:ro        # 로컬/CI에서 빌드한 standalone 산출물 (4-4)
    restart: unless-stopped
    logging: *logging
    # ports 미노출 — Caddy만 접근

  api:
    build: ./apps/api
    env_file: ./apps/api/.env
    depends_on: [db]
    restart: unless-stopped
    logging: *logging
    # ports 미노출 — Caddy만 접근

  db:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: tteuljido
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - pgdata:/var/lib/postgresql/data
    restart: unless-stopped
    logging: *logging
    # ports 미노출 — 내부 네트워크만

volumes:
  pgdata:
  caddy_data:
  caddy_config:
```

**`Caddyfile` — 경로 분기가 전부다:**

```
tteuljido.duckdns.org {
    encode gzip

    handle /api/* {
        reverse_proxy api:8000
    }

    handle {
        reverse_proxy web:3000
    }
}
```

`handle` 블록은 **위에서부터 먼저 매칭되는 하나만** 실행된다. `/api/*`가 먼저 걸리므로 나머지 전부가 Next.js로 간다.

> **FastAPI 라우터가 이미 `/api` 프리픽스를 갖고 있다**(`backend-structure.md` `main.py`). Caddy에서 `uri strip_prefix /api`를 **하지 않는다.** 벗기면 `/api/trends` → `/trends`가 되어 404가 난다.

**`pgdata` 볼륨이 유일한 상태(state)다.** 백업 대상은 이것뿐 (10장). `web-build`는 언제든 다시 만들 수 있다.

### 4-4. 프론트 빌드·배포 전략

**EC2에서 `next build`를 하지 않는다.** RAM 1GB에서 Next 빌드는 OOM으로 실패하거나 스왑을 타면서 수십 분이 걸린다.

**빌드는 로컬(또는 CI), EC2에는 산출물만 보낸다.**

`apps/web/next.config.js`:

```js
module.exports = {
  output: "standalone",   // 필수 — 실행에 필요한 최소 파일만 묶음
};
```

로컬 빌드 → 전송 스크립트 (`scripts/deploy-web.sh`):

```bash
#!/usr/bin/env bash
set -euo pipefail

EC2_HOST="ubuntu@tteuljido.duckdns.org"
KEY="~/.ssh/tteuljido.pem"

cd apps/web
npm ci
npm run build

# standalone 산출물 조립 — Next는 static/public을 따로 두므로 직접 합쳐야 함
rm -rf ../../web-build
cp -r .next/standalone ../../web-build
cp -r .next/static     ../../web-build/.next/static
[ -d public ] && cp -r public ../../web-build/public

cd ../..
rsync -az --delete -e "ssh -i $KEY" web-build/ "$EC2_HOST:~/tteuljido-api/web-build/"
ssh -i "$KEY" "$EC2_HOST" "cd ~/tteuljido-api && docker compose restart web"
```

> **`.next/static`과 `public` 복사를 빠뜨리면** 페이지는 뜨는데 CSS·JS·이미지가 전부 404가 난다. Next standalone의 가장 흔한 함정이라 스크립트로 고정한다.

`web-build/`는 **`.gitignore`에 넣는다.** 빌드 산출물을 커밋하지 않는다.

### 4-5. S3 + CloudFront (선택)

TTJ055 관광사진 후보를 자체 호스팅할 경우에만. **1차는 도입하지 않는다** — 공공API가 주는 이미지 URL을 그대로 쓴다. 도입 시 S3 5GB·CloudFront 1TB/월이 프리티어 범위.

---

## 5. 환경변수 명세

> **`integration-qa` 스킬의 환경변수 대조 대상이 이 표다.** 동일 오리진 전환으로 대조 항목이 줄었지만(5-3), 남은 것은 여전히 배포 실패의 직접 원인이다.

### 5-1. 백엔드 (`apps/api/.env`)

| 변수 | local | demo | 필수 | 비고 |
|---|---|---|---|---|
| **앱** |||||
| `APP_ENV` | `local` | `demo` | ✅ | `demo`에서 FastAPI `debug=False`. **세션 쿠키 `Secure` 여부도 이 값으로 분기** (8-3) |
| `CORS_ORIGINS` | `http://localhost:3000` | **(빈 값)** | ✅ | **local 전용.** demo는 동일 오리진이라 불필요 (1장). local은 쿠키 인증이라 `allow_credentials=True` 필요 |
| **인증** (TTJ068) |||||
| `SESSION_SECRET` | (강한 임의값) | **(다른 값)** | ✅ | 세션 서명 키. **커밋 금지, local/demo 값을 같게 쓰지 않는다** |
| `SESSION_TTL_HOURS` | `12` | 동일 | ✅ | |
| `LOGIN_LOCK_THRESHOLD` / `_MINUTES` | `10` / `10` | 동일 | ✅ | 연속 실패 잠금 (F-A1) |
| `PASSWORD_MIN_LENGTH` | `8` | 동일 | ✅ | |
| **DB** |||||
| `POSTGRES_USER` | `tteuljido` | 동일 | ✅ | |
| `POSTGRES_PASSWORD` | (강한 임의값) | (다른 값) | ✅ | local/demo 값을 같게 쓰지 않는다 |
| `DATABASE_URL` | `postgresql://user:pw@localhost:5432/tteuljido` | `...@db:5432/...` | ✅ | demo는 compose 서비스명 `db` |
| **공공API** (TTJ005) |||||
| `TOUR_API_SERVICE_KEY` | (디코딩된 키) | 동일 | ✅ | **로그·응답에 절대 노출 금지** |
| `TOUR_API_BASE_URL` | `https://apis.data.go.kr/B551011` | 동일 | ✅ | |
| `DAILY_API_CALL_BUDGET` | `1000` | 동일 | ✅ | **API 1종당** 기본 한도. 카운터는 `(api_code, 날짜)`별. 80% 도달 시 그 API의 수집만 중단 (`external-api-spec.md` 3장) |
| `COLLECT_TARGET_REGIONS` | `51110,12720` | 동일 | ✅ | 데모 대상 시군구. **법정동 시군구 5자리**(춘천시 `51110`, 곡성군 `12720`) — 곡성군은 2026-08-18 실측으로 `46720`(전라남도)에서 옮겼다. 광주·전남이 `전남광주통합특별시`로 합쳐지며 앞 2자리가 바뀌었다(`team-conventions.md` 4장). **A3 집중률은 이 목록이 곧 일일 예산이다** (3장) |
| **LLM** (`prompt-spec.md` 10장) |||||
| `LLM_PROVIDER` | `mock` | `mock`\|`gemini` | ✅ | **2026-08-18 확정 — Google Gemini.** 개발 중 `mock` |
| `LLM_API_KEY` | — | (Gemini API 키, `aistudio.google.com/apikey` 발급) | provider≠mock 시 | |
| `LLM_MODEL_STRICT` / `_BALANCED` / `_CREATIVE` | `gemini-3.7-flash` (셋 다 동일) | 동일 | ✅ | 무료 티어가 Flash 계열 하나뿐이라 지금은 3개가 같은 값. 프로필 분리는 유지(`prompt-spec.md` 875행) |
| `LLM_DAILY_CALL_BUDGET` | `300` | 동일 | ✅ | |
| `LLM_DAILY_COST_ALERT_USD` | `5` | 동일 | ✅ | |
| `LLM_RETRY_MAX` | `2` | 동일 | ✅ | |
| `TIMEOUT_GENERATION_SEC` | `30` | 동일 | ✅ | |
| **알고리즘 파라미터** |||||
| `OPPORTUNITY_WEIGHTS` 외 | `functional-spec.md` 9장 표 전체 | ✅ | 하드코딩 금지 |

`.env.example`에 **키 이름만** 전부 넣고 값은 비운다. 실제 값이 예시 파일에 들어가는 순간 커밋된다.

### 5-2. 프론트 (`apps/web/.env.local`)

| 변수 | local | demo |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | **빈 문자열** (미설정) |

demo에서는 값을 비워 **상대경로**로 호출한다. `fetch("/api/proposals")` → 같은 오리진의 Caddy가 FastAPI로 넘긴다.

**`lib/fetchJson.ts`는 아래 형태여야 한다** — `?? ""` 가 없으면 demo에서 `undefined/api/...`로 요청이 나간다.
(2026-08-14 확인: 실제 코드·`frontend-structure.md` 모두 반영 완료)

```ts
// lib/fetchJson.ts
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";   // ← ?? "" 필수

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) throw new Error(`API ${path} failed: ${res.status}`);
  return res.json() as Promise<T>;
}
```

> **`NEXT_PUBLIC_` 값은 빌드 시점에 번들에 박힌다.** 런타임 환경변수가 아니다. 따라서 **로컬에서 demo용 빌드를 만들 때 `NEXT_PUBLIC_API_BASE_URL`이 로컬 값으로 남아 있으면 안 된다** — 배포 스크립트(4-4)는 이 변수가 비어 있는 상태에서 빌드해야 한다. 실수 방지를 위해 `scripts/deploy-web.sh` 상단에 `unset NEXT_PUBLIC_API_BASE_URL` 을 넣는다.

### 5-3. 대조 규칙 (통합 QA)

동일 오리진 전환으로 3개가 삭제됐다.

| # | 규칙 | 상태 |
|---|---|---|
| 1 | ~~`NEXT_PUBLIC_API_BASE_URL` == 백엔드 실제 주소~~ | **삭제** — demo는 상대경로 |
| 2 | ~~백엔드 `CORS_ORIGINS`에 프론트 도메인 포함~~ | **local만 유지** |
| 3 | ~~프론트·백엔드 둘 다 `https://`~~ | **삭제** — 오리진이 하나 |
| 4 | 백엔드 `.env`의 모든 키가 `.env.example`에 존재 | **유지** (누락 = 기동 시 KeyError) |
| 5 | **demo 빌드 시 `NEXT_PUBLIC_API_BASE_URL`이 비어 있음** | **신규** (5-2) |
| 6 | **Caddy `/api/*` 라우팅이 prefix를 벗기지 않음** | **신규** (4-3) |

---

## 6. 배포 절차

### 6-1. 최초 프로비저닝 (1회)

```
① AWS 계정 생성 → Free Plan 선택 → 루트 MFA → Budgets 알림 설정
② IAM 사용자 생성 (콘솔 + 프로그래밍 접근)
③ EC2 t3.micro 생성 (Ubuntu 22.04, gp3 20GB, 기본 VPC 퍼블릭 서브넷)
④ Elastic IP 할당 → 인스턴스에 연결
⑤ 보안 그룹 설정 (4-2 표) — 3000·8000·5432 열지 않음
⑥ DuckDNS 계정 → 서브도메인 생성 → A 레코드에 EIP 입력
⑦ SSH 접속 → 스왑 4GB + swappiness 설정 (4-1)
⑧ docker, docker compose 설치
⑨ 리포지토리 clone → apps/api/.env 작성 (5-1) → Caddyfile 도메인 확인
⑩ 로컬에서 scripts/deploy-web.sh 실행 → web-build 전송 (4-4)
⑪ docker compose up -d
⑫ https://<도메인>/       → 프론트 화면 확인
   https://<도메인>/api/docs → FastAPI 자동 문서 확인
⑬ DB 마이그레이션 + 프롬프트 시드 (prompt-spec 9-2)
   + 회사·관리자 계정 시드 (TTJ067) — 심사 시연 계정 2개 포함
⑭ 수집 배치 1회 수동 실행 → 데이터 확인
⑮ 브라우저 개발자도구 Network 탭에서 /api 호출 200 확인
```

**⑥과 ⑪ 사이 순서를 지킨다.** 도메인 A 레코드가 EIP를 가리키기 전에 Caddy를 올리면 인증서 발급이 실패하고, Let's Encrypt는 실패를 반복하면 일시적으로 요청을 제한한다(약 1시간). 서두르다 데모 전날 인증서를 못 받는 상황이 나온다.

**⑫에서 두 URL을 모두 확인한다.** 프론트만 뜨고 `/api`가 404면 Caddyfile `handle` 순서 문제다.

### 6-2. 이후 배포 (반복)

**백엔드만 변경:**

```bash
ssh -i ~/.ssh/tteuljido.pem ubuntu@tteuljido.duckdns.org
cd ~/tteuljido-api
git pull origin main
docker compose build api
docker compose up -d api
docker compose logs -f api    # 기동 확인 후 Ctrl+C
```

**프론트만 변경:** 로컬에서

```bash
./scripts/deploy-web.sh        # 빌드 → rsync → web 컨테이너 재시작
```

**둘 다 변경:** 백엔드 먼저(API 계약이 바뀌었을 수 있음), 그다음 프론트.

**DB 스키마 변경이 있으면 `docker compose up -d api` 전에 마이그레이션을 먼저 적용한다.** 순서가 바뀌면 새 코드가 없는 컬럼을 조회한다.

### 6-3. 롤백

| 대상 | 방법 |
|---|---|
| 백엔드 | `git checkout <직전 정상 커밋>` → `docker compose build api && docker compose up -d api` |
| 프론트 | 직전 커밋으로 `deploy-web.sh` 재실행. (또는 EC2에 `web-build.prev/` 를 1세대 보관해두고 교체) |
| 프롬프트 | **배포 없이** `PROMPT_TEMPLATE.is_active` 스위치 (`prompt-spec.md` 9-2) |

프론트 1세대 보관을 위해 `deploy-web.sh`의 rsync 직전에 EC2에서 `mv web-build web-build.prev` 를 넣어두면 즉시 되돌릴 수 있다.

---

## 7. 배치·스케줄러

### 7-1. 수집 배치 (TTJ016)

| 항목 | 값 |
|---|---|
| 실행 방식 | EC2 crontab → `docker compose exec api python -m app.jobs.collect` |
| 주기 | 매일 03:00 KST (트래픽 없는 시간) |
| 대상 | `COLLECT_TARGET_REGIONS` 지역만 |
| 한도 | **API별로** `DAILY_API_CALL_BUDGET` 80% 도달 시 해당 API 수집만 중단 (전역 중단 아님) |
| 실패 | 재시도 3회(2s→4s→8s) 후 다음 대상 진행. **배치 전체 중단 금지** (F-D1) |
| 멱등성 | `(region_id, metric_type, base_date, target_date)` upsert |

```cron
0  3 * * * cd /home/ubuntu/tteuljido-api && /usr/bin/docker compose exec -T api python -m app.jobs.collect  >> /var/log/tteuljido-collect.log 2>&1
30 3 * * * cd /home/ubuntu/tteuljido-api && /usr/bin/docker compose exec -T api python -m app.jobs.opportunity >> /var/log/tteuljido-opportunity.log 2>&1
```

> **메모리 경합 주의 (4-1).** 프론트가 같은 호스트에 올라오면서 상시 여유가 ~400MB로 줄었다. 배치는 반드시 새벽에만 돌리고, **시연 직전에 수동 실행하지 않는다.** 임베딩 갱신(TTJ027)이 무거우면 수집과 임베딩을 다른 시각으로 쪼갠다.

### 7-2. 기회 카드 재계산

요구사항 4.3 확정: **백그라운드 주기 갱신 + 캐시 읽기 전용.** 수집 배치 직후(03:30) 실행. 사용자 요청은 항상 캐시만 읽으므로 응답속도가 배치 타이밍에 좌우되지 않는다.

### 7-3. 로그 로테이션

```
/var/log/tteuljido-*.log {
    daily
    rotate 7
    compress
    missingok
}
```

20GB 볼륨이므로 로그가 디스크를 채우면 DB가 쓰기 실패한다. `logrotate` 설정 필수. Docker 로그 상한은 compose의 `logging` 앵커로 이미 걸어뒀다(4-3).

---

## 8. 보안

### 8-1. 키 관리 (TTJ005)

| 키 | 저장 위치 | 노출 금지 대상 |
|---|---|---|
| `TOUR_API_SERVICE_KEY` | EC2 `apps/api/.env` (600 권한) | 클라이언트 응답, 로그, 에러 메시지, git |
| `LLM_API_KEY` | 동일 | 동일 + LLM 응답 (`prompt-spec.md` 5-3 출력 후 검사) |
| AWS 액세스 키 | 로컬 `~/.aws/credentials` | **EC2에 올리지 않는다** |
| SSH `.pem` | 팀원 로컬 | git |

**EC2에 AWS 액세스 키를 두지 않는다.** 애플리케이션이 AWS API를 쓸 일이 없고, 두면 서버 침해 시 계정 전체가 넘어간다.

**프론트에 비밀값을 두지 않는다.** `NEXT_PUBLIC_` 접두사가 붙은 값은 브라우저 번들에 그대로 들어간다. 현재 프론트가 필요로 하는 값은 API base URL 하나뿐이고, demo에서는 그마저 비어 있다.

### 8-2. 로그 마스킹 (TTJ064)

| 대상 | 처리 |
|---|---|
| `serviceKey` 파라미터 | URL 로깅 시 `serviceKey=***` 치환 |
| LLM API 키 | 저장 전 제거 |
| 사용자 입력의 전화·이메일 | 패턴 마스킹 (T-S-11) |
| 스택트레이스 | **사용자 응답에 미노출** (T-S-13). `APP_ENV=demo`에서 `debug=False` |

**검증:** 배포 후 `grep -rE "serviceKey=[A-Za-z0-9%]" /var/log/` 결과 0건 (T-S-12).

Caddy 액세스 로그에도 쿼리스트링이 남는다. 공공API 키는 서버→서버 호출에만 쓰이므로 Caddy 로그에는 나타나지 않지만, 확인은 한다.

### 8-3. 인증 *(2026-08-14 개정 — 기존 "MVP 제외"에서 뒤집힘)*

**회사 단위 계정·권한이 MVP 범위에 들어왔다** (`requirements.md` 5장, TTJ067~071).
로그인 없이는 어떤 기능 API도 응답하지 않는다.

| 항목 | 값 |
|---|---|
| 방식 | 서버 세션 + **HttpOnly · Secure · SameSite=Lax 쿠키** |
| 비밀키 | `SESSION_SECRET` — **환경변수. 커밋 금지, demo와 local 값을 다르게** |
| 유효기간 | 12시간 (`SESSION_TTL_HOURS`) |
| 계정 발급 | 회사는 **DB 시드**, 직원은 회사 관리자가 발급 (셀프 가입 없음) |
| 비밀번호 | 해시 저장. 응답·로그 어디에도 나가지 않음 |

**`Secure` 쿠키는 HTTPS에서만 전송된다.** demo는 Caddy가 HTTPS를 처리하므로 문제없지만, **local(`http://localhost`)에서는 `Secure`를 끄지 않으면 로그인이 되지 않는다** — `APP_ENV`로 분기한다.

**여전히 남는 공개 표면**

| 위험 | 대응 |
|---|---|
| 로그인 화면 자체가 공개 | 회원가입 경로가 없어 계정 없이는 진입 불가 |
| 로그인 API 무차별 시도 | 연속 실패 10회 → 10분 잠금 (`functional-spec.md` F-A1) |
| 데모 URL 유출 | 심사 기간 외에는 EC2 중지 |
| LLM 비용 | `LLM_DAILY_CALL_BUDGET`(300) 상한 — 초과 시 503 |

로그인이 생기면서 **12장 미확정 #3(심사 기간 중 접근 제한)의 성격이 바뀌었다.** 기능 API는 이미 로그인으로 막히므로 Caddy basic auth는 선택 사항이 됐다. 필요하면 여전히 1블록으로 사이트 전체를 덮을 수 있다.

```
tteuljido.duckdns.org {
    basicauth { 심사위원 <bcrypt-hash> }   # 이제는 선택 사항
    ...
}
```

> **심사 시연용 계정은 시드에 포함한다** — 곡성군청·춘천투어 각 1개. PT 자료에 회사코드·아이디·비밀번호를 명시하고, 로그인 화면의 [체험 계정] 버튼이 그 계정으로 실제 로그인시킨다.

### 8-4. RAG 엔드포인트 미노출

`/api/rag/*` 는 **존재하지 않는다** (T-I-13: 404). `rag/`는 내부 모듈이며 라우터가 없다 (`backend-structure.md`). 인젝션 표면을 넓히지 않기 위한 설계.

---

## 9. 비용

### 9-1. 예상 월 비용

| 항목 | 프리티어 적용 시 | 프리티어 종료 후 |
|---|---|---|
| EC2 t3.micro (750h) | **$0** | ~$9 |
| EBS gp3 20GB | **$0** | ~$1.8 |
| Elastic IP (연결됨) | **$0** (프리티어 750h) | ~$3.6 |
| 데이터 아웃 (100GB/월까지) | **$0** | — |
| 도메인 (DuckDNS) | **$0** | $0 |
| 인증서 (Let's Encrypt) | **$0** | $0 |
| 공공API | **$0** | $0 |
| **AWS 소계** | **$0** | **~$15** |
| **LLM API** | **$50 ~ $150** | 동일 |

> **비용 1위는 AWS가 아니라 LLM이다.** `prompt-spec.md` 8장의 절감 대책(mock 개발, 프롬프트 캐싱, 프로필별 모델 차등)이 실질적인 비용 관리다. 프론트를 EC2로 옮겨도 AWS 비용은 그대로 $0 — 같은 인스턴스에 프로세스가 하나 더 붙을 뿐이다.

### 9-2. 상한 설정

| 대상 | 수단 | 값 |
|---|---|---|
| AWS | Billing Budgets 이메일 알림 | $1, $5 |
| AWS 신규계정 | Free Plan (크레딧 소진 시 자동 정지) | — |
| LLM | `LLM_DAILY_CALL_BUDGET` | 300회/일 |
| LLM | `LLM_DAILY_COST_ALERT_USD` | $5/일 |
| 공공API | `DAILY_API_CALL_BUDGET` | **API 1종당** 1,000건/일 (80% 자동중단). 16종 신청 시 총 16,000건/일 |

**세 개 다 코드/설정으로 강제한다.** 알림만으로는 새벽에 폭주하는 배치를 못 막는다.

---

## 10. 장애 대응·백업

### 10-1. 백업

상태를 가진 것은 `pgdata` 볼륨 하나뿐. `web-build`와 이미지는 언제든 재생성 가능.

```bash
# 매일 04:00 cron
cd /home/ubuntu/tteuljido-api && \
  docker compose exec -T db pg_dump -U $POSTGRES_USER tteuljido | gzip > ~/backup/db-$(date +%F).sql.gz
find ~/backup -name 'db-*.sql.gz' -mtime +7 -delete
```

**심사 직전 백업본은 로컬에도 내려받는다.** EC2가 죽으면 EC2 안의 백업도 같이 죽는다.

**단일 호스트라 EC2 장애 = 전체 장애다.** 이게 A안의 유일한 구조적 약점이므로 10-4 시연 대비를 반드시 준비한다.

### 10-2. 장애 시나리오

| 증상 | 원인 추정 | 조치 |
|---|---|---|
| 사이트 전체 접속 불가 | EC2 다운 / Caddy 죽음 | 콘솔에서 인스턴스 상태 확인 → `docker compose up -d` |
| 화면은 뜨는데 API만 502 | uvicorn 죽음(OOM) | `docker compose restart api`, `free -h`로 스왑 확인 |
| **API는 되는데 화면만 502** | web 컨테이너 죽음 / `web-build` 손상 | `docker compose logs web`, `deploy-web.sh` 재실행 |
| **화면은 뜨는데 CSS·JS 404** | standalone에 `.next/static`·`public` 누락 | 4-4 스크립트로 재배포 |
| API 전부 404 | Caddyfile `handle` 순서 / prefix strip | `/api/*` 블록이 위에 있는지, strip 안 하는지 확인 |
| DB 연결 실패 | Postgres 컨테이너 죽음 | `docker compose logs db`, 디스크 여유 확인 |
| HTTPS 인증서 오류 | Let's Encrypt 갱신 실패 | `docker compose logs caddy`, 80포트 개방·DNS 확인 |
| 공공API 502 | 개발계정 한도 소진(오류코드 22) | 캐시 폴백 확인. 다음 날까지 복구 불가 |
| 생성 API 503 | LLM 일일 한도 | `LLM_DAILY_CALL_BUDGET` 확인 |
| 디스크 풀 | 로그·이미지 누적 | `logrotate` 확인, `docker system prune -a` |
| 전반적으로 느림 | 스왑 과다 사용 | `free -h`, 배치가 돌고 있는지 `docker compose top` |

### 10-3. 폴백 정책

`functional-spec.md` 8장 오류 처리 정책 그대로. 인프라 관점 요약:

- 공공API 장애 → **캐시 → mock 순 폴백.** 심사 중 공공API가 죽어도 화면이 빈다는 인상을 주지 않는다
- 캐시 사용 시 화면에 "N일 전 데이터" 표기 (거짓말하지 않는다)
- LLM 실패 → "조건을 조금 바꿔 다시 시도해 주세요"

### 10-4. 단일 호스트 대비

| 대비 | 내용 |
|---|---|
| 시연 영상 녹화본 | 전체 플로우 3~5분. 네트워크·서버 장애 시 즉시 전환 |
| DB 백업 로컬 보관 | 인스턴스 재생성 시 데이터 복구 |
| AMI 스냅샷 1회 | 데모 직전 정상 상태를 이미지로 저장 → 최악의 경우 새 인스턴스에 복원 |
| 인스턴스 재시작 절차 숙지 | EIP는 유지되므로 재시작해도 도메인은 그대로 |

**AMI 생성은 프리티어 EBS 스냅샷 한도(보통 1GB 무료)를 넘길 수 있다.** 데모 직전 1개만 만들고 심사 후 삭제한다.

---

## 11. 데모 대비 체크리스트

심사 시연 전날 전부 확인한다.

**인프라**
- [ ] EC2 실행 중, `https://<도메인>/` 화면 정상
- [ ] `https://<도메인>/api/docs` 응답 200
- [ ] 브라우저 Network 탭에서 `/api/*` 호출 200 (상대경로로 나가는지 확인)
- [ ] 인증서 만료일 30일 이상 남음
- [ ] 디스크 여유 5GB 이상 (`df -h`)
- [ ] 스왑 활성 + 사용량 낮음 (`free -h`)
- [ ] 4개 컨테이너 전부 `Up` (`docker compose ps`)

**프론트**
- [ ] `web-build`가 최신 커밋 기준으로 빌드됨
- [ ] CSS·이미지 404 없음 (개발자도구 Console 확인)
- [ ] demo 빌드에 `NEXT_PUBLIC_API_BASE_URL`이 박혀 있지 않음 (번들 검색)
- [ ] `web-build.prev` 1세대 보관

**데이터**
- [ ] `COLLECT_TARGET_REGIONS` 전 지역에 `METRIC_SNAPSHOT` 존재
- [ ] 지역 선택 UI에 **수집된 지역만** 노출 (`external-api-spec.md` 3장)
- [ ] 데모 시나리오 A(선제형)·B(요청형) 지역 데이터 확인 (`test-plan.md` 9장)
- [ ] `PLACE_CHUNK.embedding` HNSW 인덱스 생성됨
- [ ] 당일 공공API 호출 잔여량 충분 (**시연 직전 배치 실행 금지** — 메모리)

**기능**
- [ ] T-S 인젝션 회귀 세트 전량 통과 (T-S-01~13)
- [ ] **T-A 계정·권한 필수 항목 통과 (T-A-01·02·05·07)**
- [ ] **심사 시연 계정 2개로 실제 로그인 확인** — 회사코드·아이디·비번을 PT 자료와 대조
- [ ] **[체험 계정] 버튼이 진짜 로그인으로 동작** (값 통과 아님)
- [ ] 로그에 `serviceKey`·비밀번호 평문 0건
- [ ] PDF 인쇄가 Chrome·Edge·Safari에서 깨지지 않음 (TTJ057)
- [ ] `PROMPT_TEMPLATE`에 `is_active=true` 버전이 name별로 정확히 1개
- [ ] LLM 일일 한도 잔여량 충분 (리허설로 소진하지 않았는지)

**대비**
- [ ] DB 백업본 로컬 보관
- [ ] AMI 스냅샷 생성
- [ ] 시연 영상 녹화본 준비
- [ ] 심사장 네트워크에서 도메인 접속 확인

---

## 12. 미확정

| # | 항목 | 결정 시점 |
|---|---|---|
| 1 | S3+CloudFront 도입 여부 (관광사진 자체 호스팅) | TTJ055 구현 시 |
| 2 | GitHub Actions로 프론트 빌드 자동화 | 로컬 빌드가 병목이 될 때 |
| 3 | 심사 기간 중 접근 제한 방식 (basic auth vs 무제한) | 심사 일정 확정 후 |
| 4 | 공공API 운영계정 승인 시 `COLLECT_TARGET_REGIONS` 확대 범위 | 승인 시점 |
| 5 | 심사 종료 후 인스턴스 처리 (중지 / 종료 / 유지) | 심사 종료 후 |
| 6 | 메모리 부족 시 대응 (`t3.small` 승격 vs 프론트 분리 복귀) | 부하 실측 후 |

---

## 참고

- `docs/spec/frontend-structure.md` — `fetchJson`의 `?? ""` 처리 (5-2, 반영 완료)
- `docs/spec/backend-structure.md` — FastAPI가 `/api` 프리픽스를 갖고 있음 (4-3 Caddy 설정과 직결)
- `docs/spec/external-api-spec.md` 3장 — 개발계정 1,000건/일 한도가 배치 설계를 규정
- `docs/spec/prompt-spec.md` 8장 — LLM 비용이 인프라 비용보다 큼
- `docs/spec/functional-spec.md` 8·9장 — 오류 처리 정책, 설정값 파라미터
- `docs/spec/test-plan.md` 6·9장 — 보안 회귀 세트, 데모 시나리오
- `.claude/skills/integration-qa/SKILL.md` — 환경변수 대조 절차 (5-3으로 축소됨)
