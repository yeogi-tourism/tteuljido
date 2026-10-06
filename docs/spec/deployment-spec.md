# 배포 환경 명세서 (뜰지도)

> **이 문서의 위치.** 다른 명세서가 "무엇을 어떻게 만드는가"라면, 이 문서는
> **"그것을 어디에 올리고, 어떻게 살려 두고, 얼마가 드는가"** 를 정의한다.
> 환경 구분, 인프라 구성, 환경변수 전체 목록, 배포 절차, 비용 상한, 데모 대비 체크리스트.
>
> 관련: `backend-structure.md` · `frontend-structure.md` · `external-api-spec.md`(트래픽 한도) · `prompt-spec.md`(LLM 비용) · `test-plan.md`(9장 데모)
> 작성일 2026-08-10. 개정 2026-08-10 — 프론트 호스팅을 Vercel → 동일 EC2로 변경(0-1 참고).
> 개정 2026-08-19 — **5-1 환경변수 표를 `app/config.py` 실물과 대조해 정정**했다(없는 키 `SESSION_SECRET` 삭제, 실재하는 키 6종 추가). LLM 프로바이더는 Gemini로 확정됐다.
> 개정 2026-09-15 — **6-1에 pg_dump 이관 단계(6-1a)를 추가**했다. 기존 절차대로면 EC2가
> 로컬에서 이미 임베딩 끝낸 지역까지 처음부터 재수집·재임베딩해 Gemini 무료 티어 할당량을
> 이중으로 소모한다 — 로컬 DB를 그대로 복원하고 신규 지역만 증분 수집하도록 바꿨다.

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

`integration-qa` 스킬의 환경변수 대조 항목 4개 중 3개가 없어진다. 팀원 2명이 각자 다른 환경에서 개발하는 구조(`docs/change-log.md`)에서 **설정 불일치가 가장 흔한 사고 원인**이라 이 이득이 크다.

**요구사항 4.4 "프론트·백엔드 별도 배포, REST 경계"는 유지된다** — 서로 다른 프로세스·컨테이너이고 통신은 REST뿐이다. 물리 호스트를 공유할 뿐 코드·배포 단위는 분리돼 있다.

**대신 감수하는 것:** EC2가 죽으면 프론트도 같이 죽는다. 단일 장애점. 심사 대비는 10장(백업·시연 영상)으로 보완한다.

> **이 문서의 "확정"은 공모전 데모까지의 결정이다.** 실제 서비스 규모로 가면 프론트를 CDN으로 분리하고 RDS·ALB를 세워야 하지만, 지금 그걸 하면 프리티어를 벗어나고 운영 부담이 개발을 잡아먹는다.

---

## 1. 환경 구분

| 환경 | 프론트 | 백엔드 | 오리진 | DB | 공공API | LLM |
|---|---|---|---|---|---|---|
| **local** | `localhost:3000` (`next dev`) | `localhost:8000` | **다름** → CORS 필요 | 로컬 docker Postgres | #15부터 완성 엔드포인트는 API, 자동 테스트만 mock | `gemini`(수동 통합) / `mock`(테스트) |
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
   │ 한국관광공사      │                   │ Google Gemini     │
   │ TourAPI (개발계정)│                   │ (2026-08-18 확정) │
   │ API 1종당        │                   │gemini-3.5-flash-lite│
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

> **주의 — 지금 레포에 있는 `docker-compose.yml`은 아래 규격이 아니다** [2026-08-19].
> 루트의 실제 파일은 **로컬 개발용 2서비스(`db` + `api`)** 이고, `db:5432`·`api:8000`을
> `127.0.0.1`에만 바인딩한다(프론트는 HMR 때문에 호스트에서 `npm run dev`로 띄운다).
> `api` 컨테이너는 기동 시 `alembic upgrade head && python -m app.seeds` 를 먼저 돌린다.
> **아래 4서비스 구성은 demo 배포용이며 아직 작성되지 않았다** — `Caddyfile`도 없다.

```yaml
# 프로젝트 루트 docker-compose.yml (demo 배포용 규격 — 아직 미작성)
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

**`Caddyfile` — 경로 분기와 요청 본문 상한:**

```
tteuljido.duckdns.org {
    encode gzip

    # 양식 업로드(API 상한 10MB)는 일반 API 보다 먼저 매칭
    handle /api/proposals/*/document/template {
        request_body { max_size 11MB }
        reverse_proxy api:8000
    }

    handle /api/* {
        request_body { max_size 1MB }   # 과대 요청 본문 차단 (SEC-03)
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

> **아래 표는 2026-08-19에 `apps/api/app/config.py` 실물과 한 줄씩 대조했다.** 「상태」 칸의
> **구현**은 `Settings` 클래스에 실재하는 키, **예정**은 아직 코드에 없고 해당 기능 구현 시 추가할 키다.
> 예정 키를 `.env`에 넣어도 `extra="ignore"` 라 조용히 무시된다 — **없는 키를 설정했다고 안심하지 말 것.**

| 변수 | local | demo | 상태 | 비고 |
|---|---|---|---|---|
| **앱** |||||
| `APP_ENV` | `local` | `demo` | 구현 | `demo`에서 FastAPI `debug=False`. **세션 쿠키 `Secure` 여부도 이 값으로 분기** (8-3, `config.cookie_secure`) |
| `CORS_ORIGINS` | `http://localhost:3000` | **(빈 값)** | 구현 | **local 전용.** demo는 동일 오리진이라 불필요 (1장). local은 쿠키 인증이라 `allow_credentials=True` 필요 |
| **인증** (TTJ068) |||||
| `SESSION_COOKIE_NAME` | `tj_session` | 동일 | 구현 | 쿠키 이름 |
| `SESSION_TTL_HOURS` | `12` | 동일 | 구현 | |
| `LOGIN_LOCK_THRESHOLD` / `_MINUTES` | `10` / `10` | 동일 | 구현 | 연속 실패 잠금 (F-A1) |
| `PASSWORD_MIN_LENGTH` | `8` | 동일 | 구현 | |
| `SEED_ADMIN_PASSWORD` | (강한 임의값) | **(다른 값)** | 구현 | 시드가 만드는 관리자 계정의 초기 비밀번호. **기본값이 없다 — 비워두면 시드가 거부한다** (동작하는 값이 코드에 있으면 그대로 배포된다). `team-conventions.md` 5장 |
| ~~`SESSION_SECRET`~~ | — | — | **없음** | **이 키는 존재하지 않는다** [2026-08-19 확인]. 세션을 서명 쿠키가 아니라 **DB 테이블(`app_session`)** 로 만들었고, 토큰은 256비트 난수를 sha256으로 해시해 저장한다(`app/auth/security.py`). 서명할 것이 없으니 비밀키도 없다 |
| **DB** |||||
| `POSTGRES_USER` | `tteuljido` | 동일 | 구현 | **compose 전용** — `docker-compose.yml`의 `db` 서비스가 읽는다. FastAPI는 안 읽는다 |
| `POSTGRES_PASSWORD` | (강한 임의값) | (다른 값) | 구현 | 위와 같음. local/demo 값을 같게 쓰지 않는다 |
| `DATABASE_URL` | `postgresql+psycopg://tteuljido:localdev@localhost:5432/tteuljido` | `...@db:5432/...` | 구현 | **드라이버 접두사 `+psycopg` 가 필요하다** — 빼면 SQLAlchemy가 psycopg2를 찾다가 기동에 실패한다. demo는 compose 서비스명 `db` |
| **공공API** (TTJ005) |||||
| `TOUR_API_SERVICE_KEY` | (디코딩된 키) | 동일 | 구현 | **Decoding 키를 넣는다.** Encoding 키는 httpx 자동 인코딩과 겹쳐 이중 인코딩이 되고 오류코드 30으로 떨어진다. **로그·응답에 절대 노출 금지** |
| `TOUR_API_BASE_URL` | `https://apis.data.go.kr/B551011` | 동일 | 구현 | |
| `TOUR_API_MOBILE_OS` / `_MOBILE_APP` | `ETC` / `TteuljidoApi` | 동일 | 구현 | 서버 호출이라 `ETC`. 활용 통계 산출용이므로 반드시 보낸다 |
| `TOUR_API_TIMEOUT_SEC` | `5.0` | 동일 | 구현 | |
| `TOUR_API_MAX_RETRIES` | `3` | 동일 | 구현 | F-D1 지수 백오프 2s→4s→8s |
| `DAILY_API_CALL_BUDGET` | `1000` | 동일 | 구현 | **API 1종당** 기본 한도. 카운터는 `(api_code, 날짜)`별. `external-api-spec.md` 3장 |
| `API_BUDGET_STOP_RATIO` | `0.8` | 동일 | 구현 | 한도의 몇 %에서 그 API 수집을 멈출지. 다 쓰면 코드 22가 나고 **다음 날까지 복구가 안 되므로** 미리 멈춘다 |
| `COLLECT_TARGET_REGIONS` | 19개 지역(`config.py` 기본값: 춘천·곡성·강남·해운대·수영·종로·대구 중구·제물포·광주 동구·유성·대구 동구·수원 팔달·청주 상당·천안 동남·전주 완산·여수·경주·거제·서귀포) | 동일 | 구현 | 수집·기회 카드 대상 시군구(시연 기본 지역은 수영구 `26500`). **법정동 시군구 5자리** — 곡성군은 2026-08-18 실측으로 `46720`(전라남도)에서 `12720`으로 옮겼다. 광주·전남이 `전남광주통합특별시`로 합쳐지며 앞 2자리가 바뀌었다(`team-conventions.md` 4장). **A3 집중률은 이 목록이 곧 일일 예산이다** (3장) |
| **LLM** (`prompt-spec.md` 10장) |||||
| `LLM_PROVIDER` | `mock` | `mock`\|`gemini` | 구현 | **2026-08-18 확정 — Google Gemini.** 기본값이 `mock`이라 키 없이도 전 구간 개발 가능 |
| `LLM_API_KEY` | — | (Gemini API 키, `aistudio.google.com/apikey` 발급) | 구현 | `LLM_PROVIDER=gemini` 인데 비어 있으면 **기동이 아니라 첫 호출에서** `ValueError` |
| `LLM_MODEL_STRICT` / `_BALANCED` / `_CREATIVE` | `gemini-3.5-flash-lite` (셋 다 동일) | 동일 | 구현 | 2026-09-14 Flash-Lite로 전환(구 `gemini-3.7-flash`의 무료 티어 RPD가 20건뿐이라 하루 한도 소진 시 복구 불가). 프로필 분리는 유지(`prompt-spec.md` 5-2) |
| `LLM_DAILY_CALL_BUDGET` | `300` | 동일 | 구현 | 한도 강제 로직은 생성 엔드포인트 구현 시 붙는다 |
| `LLM_RETRY_MAX` | `0` | 동일 | 구현 | 무료 티어 호출 보호로 앱 계층 재시도 없음 — 실패는 규칙 기반 폴백으로 대체(F-Q2 [2026-09-19 정정]) |
| `LLM_DAILY_COST_ALERT_USD` | `5` | 동일 | **예정** | 8-4·9-2가 참조하지만 `config.py`에 아직 없다 |
| `TIMEOUT_GENERATION_SEC` | `30` | 동일 | 구현 | 2026-09-10 TTJ066 — `gemini_provider.py::GeminiProvider`(생성)의 `genai.Client` 타임아웃 |
| `EMBEDDING_TIMEOUT_SEC` | `10` | 동일 | 구현 | 2026-09-10 TTJ066 신설 — `GeminiEmbeddingProvider`(RAG 검색 쿼리 임베딩) 전용, 목표 3초에 맞춰 생성용보다 짧게 잡음 |
| **수집 작업 스케줄링** (TTJ016, F-D5) |||||
| `JOB_RETRY_MAX` | `2` | 동일 | 구현 | job(=`collect_*.run()` 1회) 레벨 재시도 횟수. HTTP 콜 재시도(`TOUR_API_MAX_RETRIES`)와 다른 층위 — `QuotaExceededError`·`AuthConfigError`는 이 값과 무관하게 즉시 실패 |
| `JOB_RETRY_BACKOFF_SEC` | `30.0` | 동일 | 구현 | job 레벨 재시도 간격(고정, 지수 백오프 아님) |
| **알고리즘 파라미터** |||||
| `OPPORTUNITY_WEIGHTS` 외 | `functional-spec.md` 9장 표 전체 | | **예정** | 하드코딩 금지. TTJ019 구현 시 추가 |

`.env.example`에 **키 이름만** 전부 넣고 값은 비운다. 실제 값이 예시 파일에 들어가는 순간 커밋된다.

### 5-2. 프론트 (`apps/web/.env.local`)

| 변수 | local | demo |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | **빈 문자열** (미설정) |
| `NEXT_PUBLIC_DATA_SOURCE` | (미설정 = mock) | **`api`** |

demo에서는 `NEXT_PUBLIC_API_BASE_URL`을 비워 **상대경로**로 호출한다. `fetch("/api/proposals")` → 같은 오리진의 Caddy가 FastAPI로 넘긴다.

> **`NEXT_PUBLIC_DATA_SOURCE`를 빠뜨리면 화면이 조용히 가짜 데이터를 보여준다** [2026-08-19 추가].
> `lib/fetchJson.ts`의 `USE_MOCK = process.env.NEXT_PUBLIC_DATA_SOURCE !== "api"` 가 판정하므로
> **미설정이 곧 mock**이고, 에러도 경고도 나지 않는다 — 심사 시연에서 가장 사고나기 쉬운 형태다.
> 단, `lib/api/auth.ts`만은 mock 분기가 없어 로그인은 항상 실제 서버로 간다. 즉 **로그인은 되는데
> 대시보드 숫자만 가짜인 상태**가 성립한다. 11장 데모 체크리스트에서 반드시 확인한다.

> **로컬 점진 전환 원칙 (2026-09-01):** 팀원2는 #15의 parse부터 실제 API를 사용한다.
> #16 저장·목록, #17 생성 순으로 완성된 엔드포인트를 즉시 연결한다. #17까지 mock/fixture로
> 남겨도 되는 것은 실제 RAG 미완성 때문에 필요한 관광지 근거 패키지뿐이다. 전역
> `NEXT_PUBLIC_DATA_SOURCE`가 미완성 도메인까지 함께 바꾼다면 도메인별 전환으로 분리한다.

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
   https://<도메인>/api/health → 200 확인, 응답 `data`로 적재 건수 확인 (demo 는 `/api/docs`·`/api/openapi.json`을 끈다 — 404 가 정상)
⑬ DB 마이그레이션 + 프롬프트 시드 (prompt-spec 9-2)
   + 회사·관리자 계정 시드 (TTJ067) — 시연 조직 `DEMO`(관광기획센터) — 심사용 공개 계정 `openapi` + 직원 5명 포함(옛 `KTO` 는 시드가 이관)
⑭ **로컬 pg_dump 백업을 EC2 DB로 restore** — 아래 6-1a. 로컬에서 이미
   청킹·임베딩까지 끝낸 지역은 이 한 단계로 끝난다
⑮ **로컬에 없던 지역만** 수집 배치 실행(증분) → 데이터 확인
⑯ 브라우저 개발자도구 Network 탭에서 /api 호출 200 확인
```

**⑥과 ⑪ 사이 순서를 지킨다.** 도메인 A 레코드가 EIP를 가리키기 전에 Caddy를 올리면 인증서 발급이 실패하고, Let's Encrypt는 실패를 반복하면 일시적으로 요청을 제한한다(약 1시간). 서두르다 데모 전날 인증서를 못 받는 상황이 나온다.

**⑫에서 두 URL을 모두 확인한다.** 프론트만 뜨고 `/api`가 404면 Caddyfile `handle` 순서 문제다.

### 6-1a. 왜 ⑭에서 EC2가 처음부터 재수집·재임베딩하면 안 되나 [2026-09-15]

**⑬ 직후 그대로 ⑮(수집 배치)만 돌리면, 로컬에서 이미 끝낸 지역까지 EC2가
청킹·임베딩을 처음부터 다시 한다.** 청킹(`collect_chunks.py`)은 Gemini를 안
쓰니 문제없지만, **임베딩(`collect_embeddings.py`)은 지역마다 Gemini
`embed_content` 호출이 수백 건 나간다** — 로컬에서 이미 쓴 무료 티어 할당량을
EC2에서 통째로 한 번 더 소모하는 꼴이다. 지역을 여러 곳(17곳 후보, `docs/change-log.md`
2026-09-15) 늘릴수록 이 이중 소모 폭도 같이 커진다.

**그래서 ⑭를 먼저 넣는다** — 로컬 `pgdata`(청킹·임베딩 결과가 들어있는 볼륨)를
`pg_dump`로 내보내 EC2 DB로 그대로 복원한다. `PLACE_CHUNK.embedding`까지 이미
채워진 상태로 들어오므로, EC2는 그 지역들을 **다시 임베딩할 필요가 없다**
(`collect_embeddings.py`가 `embedded_content_hash == content_hash`인 행은
자동으로 건너뛴다 — 재실행해도 안전).

```bash
# 로컬 — 백업 (10-1과 동일한 형태, 배포 직전 최신 상태로 새로 뜬다)
docker compose exec -T db pg_dump -U tteuljido -d tteuljido | gzip > backup/db-deploy.sql.gz

# 로컬 → EC2 전송
scp -i ~/.ssh/tteuljido.pem backup/db-deploy.sql.gz ubuntu@tteuljido.duckdns.org:~/

# EC2 — 마이그레이션·시드(⑬) 끝난 직후, 빈 스키마에 restore
ssh -i ~/.ssh/tteuljido.pem ubuntu@tteuljido.duckdns.org
cd ~/tteuljido-api
gunzip -c ~/db-deploy.sql.gz | docker compose exec -T db psql -U tteuljido -d tteuljido
```

**⑮가 "로컬에 없던 지역만"인 이유** — 로컬 백업에 이미 포함된 지역까지 수집
배치를 또 돌리면 `Place`·`PlaceTheme`는 upsert라 무해하지만, 청크는 원본이 같으면
`content_hash`가 같아 재임베딩되지 않는다 — 즉 다시 돌려도 사고는 안 나지만
**필요가 없다.** 신규 지역만 골라 돌리면 그만큼 배치 시간·API 호출이 준다
(t3.micro 메모리 여유가 400MB뿐이라는 4-1의 제약과도 맞물린다).

### 6-2. 이후 배포 (반복)

**빠른 배포 — 위에서부터 그대로 복붙 (2026-09-21 실제 배포로 검증).** 백엔드·프론트를 함께 올린다. 마이그레이션이 있으면 3단계 앞에 `run --rm --no-deps api alembic upgrade head` 를 넣는다. 로컬에서 `next dev` 가 켜져 있으면 4단계를 `deploy-web.sh` 대신 아래 «로컬 `next dev` 가 켜져 있으면» 절차로 한다.

```bash
K=~/Downloads/tteuljido.pem; H=ubuntu@tteuljido.duckdns.org; C="docker compose -f docker-compose.demo.yml"
git checkout develop && git pull origin develop                      # 0. 로컬 develop 최신
ssh -i $K $H "cd ~/tteuljido-api && $C exec -T db pg_dump -U tteuljido -d tteuljido | gzip > ~/backup/db-pre-deploy-\$(date +%F-%H%M).sql.gz"   # 1. DB 백업
S=$(ssh -i $K $H 'cd ~/tteuljido-api && git rev-parse HEAD')         # 2. 서버가 지금 어느 커밋인지
git bundle create /tmp/deploy.bundle $S..develop && scp -i $K /tmp/deploy.bundle $H:/tmp/
ssh -i $K $H 'cd ~/tteuljido-api && git fetch /tmp/deploy.bundle develop && git merge --ff-only FETCH_HEAD'
ssh -i $K $H "cd ~/tteuljido-api && $C build api && $C up -d api"     # 3. 백엔드 (build 는 몇 분)
ssh -i $K $H 'cd ~/tteuljido-api && rm -rf web-build.prev && cp -a web-build web-build.prev'   # 4. 프론트 (롤백용 보관 후)
EC2_HOST=$H EC2_KEY=$K ./scripts/deploy-web.sh
curl -s https://tteuljido.duckdns.org/api/health                     # 5. 확인 (status ok)
```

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

#### 실제 배포 시 함정 (2026-09-19 실측)

- **EC2 는 GitHub 에 접근하지 못한다**(SSH 키 없음 — `git fetch`·`git pull origin` 실패). 로컬에서 `git bundle create develop.bundle develop` → `scp` → EC2 에서 `git fetch /tmp/develop.bundle develop:refs/heads/deploy-develop && git checkout deploy-develop`. 위 `git pull origin main` 은 그대로는 안 된다.
- **EC2 작업 트리에 git 에 없는 수정이 남아 있을 수 있다** — 지우지 말고 `git stash push -u`로 보관한 뒤 체크아웃한다.
- **DB 스키마가 바뀌면 배포 전에 `pg_dump` 백업**(`~/backup/db-pre-deploy-*.sql.gz`). demo compose 의 api 는 기동 시 `alembic upgrade head`를 먼저 실행하므로 `up -d api`만으로 마이그레이션이 적용된다.
- **`Caddyfile`이 바뀌었으면 `docker compose exec caddy caddy reload`** — 컨테이너가 파일을 읽기 전용으로 마운트해 두므로 파일 교체만으로는 반영되지 않는다.
- **프론트는 `deploy-web.sh` 전에 `web-build`를 `web-build.prev`로 복사**해 두면 즉시 롤백된다.
- **작업 폴더에 커밋 안 된 수정이 있으면 `deploy-web.sh`가 그대로 빌드에 넣는다**(2026-09-20 실측 — 다른 세션이 편집 중인 파일 3개가 생겨 있었다). 그럴 땐 커밋된 상태만 깨끗한 사본에서 빌드한다: `git archive <커밋> apps/web | tar -x -C <임시폴더>` → 임시폴더의 `apps/web`에 `node_modules`를 `cp -Rc`로 복사 → 아래 두 환경변수를 지정해 `npm run build` → `.next/standalone` 조립·`rsync`. 끝나면 임시폴더를 지운다.
- **스크립트를 쓰지 않고 수동으로 빌드·재시작할 때 두 가지를 빠뜨리지 말 것.** ① `NEXT_PUBLIC_API_BASE_URL=`(빈 문자열)과 `NEXT_PUBLIC_DATA_SOURCE=api`를 명령에 붙인다 — 안 붙이면 `.env.local`의 `localhost:8000`이 번들에 박혀 접속자 브라우저가 자기 PC로 요청한다(빌드 후 `grep -rl localhost:8000 .next/static`이 0개인지 확인). ② 서버의 compose 명령은 전부 `-f docker-compose.demo.yml`을 붙인다 — 기본 파일(`docker-compose.yml`)에는 `web`·`caddy`가 없어 `docker compose restart web`이 "no such service: web"으로 실패한다.
- **서버 브랜치가 이미 `deploy-develop`에 체크아웃돼 있으면 `git fetch <bundle> develop:refs/heads/deploy-develop`가 거부된다.** `git bundle create x.bundle <서버 커밋>..develop` → `scp` → 서버에서 `git fetch /tmp/x.bundle develop && git merge --ff-only FETCH_HEAD`.
- **백엔드 배포 순서(마이그레이션 있는 경우, 2026-09-20 실행):** `pg_dump` 백업 → `docker compose -f docker-compose.demo.yml build api` → `run --rm --no-deps api alembic upgrade head` → `up -d api` → `/api/health`·`alembic current` 확인. 새 컬럼이 기본값이 있는 추가형이면 옛 api 가 도는 동안 적용해도 안전하다.
- **`deploy-web.sh`는 로컬에서 `npm ci`+`next build`를 돌려 `apps/web/.next`를 운영 빌드로 덮어쓴다 — 로컬 `next dev`를 켜 둔 채 돌리면 개발 서버가 500 이 난다.** 배포 전에 개발 서버를 끄고, 끝난 뒤 `rm -rf apps/web/.next` 후 `npm run dev`를 다시 띄운다.
- **로컬에서 만든 임베딩은 EC2 에서 다시 만들지 않고 병합한다.** 전체 덤프 복원은 EC2 에 쌓인 데이터(계정·기획·`job_run`)를 덮으므로, `place` id 집합이 같은지 해시로 확인한 뒤 `place_chunk`만 `COPY`로 내보내 EC2 에서 임시 테이블 → `INSERT ... ON CONFLICT DO NOTHING`(없는 청크) + `content_hash`가 같은 행만 `UPDATE`(임베딩)로 합친다(`change-log.md` 2026-09-19).

- **[2026-09-20 밤 실행 기록] EC2 에서 `git fetch origin` 이 실패했는데 이어 쓴 `git reset --hard origin/develop` 가 성공해 낡은 로컬 ref(PR #57)로 후퇴했다.** fetch 실패가 reset 을 막지 않는다. reflog(`git reflog`)로 이전 커밋(`cfeecc6`)에 되돌렸고 컨테이너 재기동 전이라 서비스 영향은 없었다. **EC2 에서는 `git reset --hard origin/...` 를 쓰지 않는다 — 위 번들 절차만 쓴다**(`git bundle create x.bundle <서버 커밋>..develop` → `scp` → `git fetch ~/x.bundle develop:refs/bundle/x && git reset --hard refs/bundle/x`).
- **api 는 코드가 이미지에 들어간다**(`Dockerfile` 의 `COPY . .`, 볼륨 마운트는 `.env` 뿐) — `restart api` 로는 새 코드가 안 올라간다. **`build api` → `up -d api`.** 웹은 `web-build/` 를 마운트하므로 `rsync` 후 `restart web` 이면 된다.
- **배포 전 `web-build/` 전수 grep**: `grep -rl '한국관광공사\|한국관광데이터랩' web-build` 이 **`DATA_ATTRIBUTION`(`출처: ⓒ한국관광공사`) 문맥을 빼고** 0건이어야 한다(2026-09-27 CLAUDE.md 정책 변경 — `CLAUDE.md` 확정 사항 절 참고). 공사 지칭이 pre-rendered `.html`·`.rsc` 에 박히므로 소스만 고치고 옛 빌드를 두면 라이브에 남는다(2026-09-20 18:37 빌드가 그랬다). `apps/web/.next` 의 `*.map` 은 배포되지 않는다. `.dylib` 같은 바이너리 안의 우연한 바이트열(`KTO`)은 무시한다.
- **시드 이관 실행 순서(실행함):** `pg_dump` 백업(`~/backup-pre-compliance-20260920-1235.sql.gz`, 41MB) → 코드 갱신 → `build api` → `up -d api` → `docker compose exec -T api python -m app.seeds`(`KTO`→`DEMO` 이관, `openapi` 생성, 옛 `kto_*` 삭제 — **기획을 가진 계정은 RESTRICT 라 건너뛴다**). `kto_ops` 는 확정 기획 2건이 있어 남았고, 사용자 승인 후 그 기획 2건(편집이력 6건은 CASCADE)과 계정을 SQL 로 삭제했다. 원격 DB 를 직접 수정하는 명령은 자동 권한 분류기가 막을 수 있어 사용자 확인을 받는다.
- **`evidence` 는 다형 소유(`owner_type`+`owner_id`)라 FK CASCADE 가 없다** — 기획을 지워도 근거 행이 고아로 남는다(2026-09-20 삭제 뒤 198행). 화면에 나오지 않아 두었다.
- **[2026-09-21 배포 기록] 배포 순서와 함정.** ① `pg_dump` 백업(`~/backup/db-pre-deploy5-2026-09-20-1657.sql.gz`, 41MB) → ② `git bundle create x.bundle <서버 커밋>..develop` → `scp` → 서버에서 `git fetch /tmp/x.bundle develop && git merge --ff-only FETCH_HEAD` → ③ `build api`(t3.micro 에서 몇 분, 메모리 여유 40MB 라 배치·다른 빌드와 겹치지 않게) → `up -d api` → `/api/health`·컨테이너 안 코드 `grep` → ④ 프론트 빌드·`rsync`·`restart web`. 마이그레이션은 없었다.
- **`web-build/.next/cache` 빈 폴더가 있어야 web 이 뜬다(2026-10-06).** `docker-compose.demo.yml` 의 web 이 `/app` 을 읽기 전용으로 마운트해 next/image 캐시 쓰기가 `mkdir ENOENT` 로 실패하던 것을 `tmpfs: /app/.next/cache` 로 풀었는데, 그 마운트 지점이 호스트 `web-build` 안에 **미리 있어야** 한다(없으면 컨테이너 생성이 `read-only file system` 으로 실패 — 실측). `deploy-web.sh` 는 빌드 뒤·재시작 전에 만들어 준다. **스크립트 없이 수동 배포할 때는 `rsync --delete` 뒤 `restart web` 앞에 `mkdir -p web-build/.next/cache` 를 직접 넣을 것** — rsync 가 빈 폴더를 지우면 재시작이 실패한다.
- **로컬 `next dev` 가 켜져 있으면 `deploy-web.sh` 를 쓰지 않는다** — 빌드가 `apps/web/.next` 를 덮어 개발 서버가 죽는다. 대신 `git archive develop apps/web | tar -x -C <임시폴더>` → `node_modules` 를 `cp -Rc` → `NEXT_PUBLIC_API_BASE_URL="" NEXT_PUBLIC_DATA_SOURCE=api npm run build` → `.next/standalone` 조립 → **`web-build` 전수 grep(`한국관광공사|KTO|관광공사`, `localhost:8000`) — `DATA_ATTRIBUTION` 문맥 제외 0건 확인** → `rsync --delete` → `restart web`. 커밋된 것만 빌드에 들어가므로 작업 폴더의 미커밋 수정도 안 딸려 간다. 서버 `web-build` 는 미리 `web-build.prev` 로 복사해 롤백용으로 둔다.
- **로컬에서 수집한 소개문 청크를 EC2 로 병합하는 법(실행함, +787행).** `place` 의 `id`·`content_id` 해시(`md5(string_agg(id::text, ',' order by id))`)가 양쪽에서 **같은지 먼저 확인**한다(같았다 — 5,296곳). 로컬에서 `\copy (select … from place_chunk where source_api='A1:detailCommon2' …) to stdout with csv` → 서버 psql 한 세션에서 `create temp table t` → `copy t from stdin with csv` → 드라이런(`rollback`)으로 «서버에 없는 행 수·같은 키인데 해시가 다른 행·id 충돌» 확인 → `insert … where not exists (…)` → `commit`. **`ON CONFLICT DO NOTHING` 은 못 쓴다** — 유니크 키 `(place_id, chunk_type, theme, source_api, chunk_index)` 의 `theme` 이 NULL 이라 NULL 은 서로 다른 값으로 취급돼 충돌이 안 잡힌다 → `theme is not distinct from`. 임베딩·`embedded_content_hash` 는 넣지 않는다(NULL) — 소개문 문장에는 필요 없고 서버 배치가 채운다.
- **저장된 문구는 코드를 고쳐도 안 바뀐다** — `opportunity_card.reason`(생성 시 저장)과 기획의 추천 이유(`CourseEvidence.reason`, 기획 생성 시 저장)가 그렇다. 문구를 고치는 PR 은 **배포할 때 저장된 값도 SQL 로 갱신**하고(카드 8건 `replace`) 기획은 다시 만들어야 한다. 텍스트 열 전수 검사는 `information_schema.columns` + `query_to_xml` 로 한 번에 돌릴 수 있다(공사 지칭 검사에 썼다).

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
| 주기 | 매일 **04:00 KST** (트래픽 없는 시간). **EC2 서버 시간대가 UTC라 crontab 은 `0 19 * * *`** 로 적는다 — `0 4 * * *`로 적으면 한국 시간 낮 13:00 에 돈다(2026-09-20 실제로 그렇게 등록돼 있어 고침) |
| 대상 | `COLLECT_TARGET_REGIONS` 지역만 |
| 한도 | **API별로** `DAILY_API_CALL_BUDGET` 80% 도달 시 해당 API 수집만 중단 (전역 중단 아님) |
| 실패 | 재시도 3회(2s→4s→8s) 후 다음 대상 진행. **배치 전체 중단 금지** (F-D1) |
| 멱등성 | `(region_id, metric_type, base_date, target_date)` upsert |

> **`app.jobs.collect` 모듈은 구현 완료됐다** [2026-08-24, TTJ016]. 수집기 6종
> (`app.metrics.collect_visitor`·`collect_concentration`·`collect_demand`,
> `app.places.collect_places`·`collect_themes`·`collect_media`) + `app.metrics.derive_metrics`
> 를 이 한 진입점이 순서대로 부른다. 실제 배치 대상 지역(`51110`·`12720`)으로 전량 실행
> 검증 완료 — 7개 job 전부 `success`, 총 소요 약 52초. 두 번째 연속 실행에서는 `daily`
> 셋만 다시 돌고 `monthly`·`weekly` 넷은 주기 게이팅으로 건너뛰는 것까지 실측 확인했다.
> 갱신 주기·job 레벨 재시도·`JOB_RUN` 테이블 설계는 `functional-spec.md` F-D5,
> `data-model.md` JOB_RUN 절 참고. **아래 cron 항목은 이제 실제로 이 명령을 그대로 쓸 수
> 있다** — 다만 EC2 crontab 자체는 아직 등록 전이다(배포 시점 작업, 지금까지는 로컬
> docker compose 로 수동 실행해 검증했다).
>
> **`app.jobs.opportunity`(cron 두 번째 줄)는 2026-09-19에 만들었다** — `generate_cards()`를
> `JOB_RUN`(`job_name=opportunity_cards`)에 성공/실패로 남기며 실행한다. 로컬 DB 복제본에서 실행해
> `opportunity_card.computed_at` 갱신과 `job_run` 성공 행을 확인했다. 이전에는 호출부가 스크립트뿐이라
> `review_by`(+30일)가 지나도 카드가 갱신되지 않았다. EC2 crontab 등록은 배포 시점 작업이다.

> **[2026-09-20 변경] 카드 재계산과 청킹·임베딩 유지를 `app.jobs.collect` 안 job 으로 통합했다.** 수집 → `derive_metrics` →
> `opportunity_cards`(기회 카드 재계산, 기준 미달 카드 삭제) → `cleanup_auth` → `embed_chunks`(새·변경 청크를 하루
> `EMBEDDING_JOB_DAILY_CAP`(300)건까지 임베딩, 배치 사이 62초 대기) 순서로 한 번에 돈다. 그래서 **아래 두 번째 crontab 줄
> (`app.jobs.opportunity`)은 등록하지 않는다**(중복 실행). 실제 EC2 crontab 은 `app.jobs.collect` 한 줄(`0 4 * * *`, 서버 시간
> UTC = 13:00 KST)뿐이고 이 줄만으로 전부 돈다. `collect_demand`·`collect_places`는 `monthly`에서 `weekly`로 바꿨다 —
> 공개 전에 돈 실행이 "성공(0건)"으로 기록돼 한 달 치를 영영 놓치던 문제 때문이다(수요 지표는 전달과 그 이전 달을 함께
> 요청). 끄는 스위치: 서버 `.env`의 `OPPORTUNITY_JOB_ENABLED=false`(카드 자동 재계산), `EMBEDDING_JOB_DAILY_CAP=0`(자동 임베딩).

```cron
0  3 * * * cd /home/ubuntu/tteuljido-api && /usr/bin/docker compose exec -T api python -m app.jobs.collect  >> /var/log/tteuljido-collect.log 2>&1
30 3 * * * cd /home/ubuntu/tteuljido-api && /usr/bin/docker compose exec -T api python -m app.jobs.opportunity >> /var/log/tteuljido-opportunity.log 2>&1
```

> **메모리 경합 주의 (4-1).** 프론트가 같은 호스트에 올라오면서 상시 여유가 ~400MB로 줄었다. 배치는 반드시 새벽에만 돌리고, **시연 직전에 수동 실행하지 않는다.** 임베딩 갱신(TTJ027)이 무거우면 수집과 임베딩을 다른 시각으로 쪼갠다.

### 7-2. 기회 카드 재계산

요구사항 4.3 확정: **백그라운드 주기 갱신 + 캐시 읽기 전용.** 수집 배치 직후 실행(2026-09-20부터 `app.jobs.collect` 안 `opportunity_cards` job). 사용자 요청은 항상 캐시만 읽으므로 응답속도가 배치 타이밍에 좌우되지 않는다.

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
| 세션 저장 | **DB 테이블 `app_session`** — 토큰은 256비트 난수(`secrets.token_urlsafe(32)`)이고 **sha256 해시로만 저장**한다. 서명 쿠키가 아니므로 `SESSION_SECRET` 같은 비밀키를 쓰지 않는다 [2026-08-19 코드 확인, `app/auth/security.py`] |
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

> **심사 시연용 계정은 시드에 포함한다** — 조직 `DEMO`(관광기획센터)의 공개 계정 `openapi`(공지 지정 형식, `must_change_password=False`)와 직원 5명(2026-09-20 갱신, 이전에는 `KTO` 직원 6명·그 전엔 곡성군청·춘천투어). **직원 계정**의 초기 비밀번호는 `SEED_ADMIN_PASSWORD`, 첫 로그인 때 변경한다. `openapi` 의 값은 제출 서류에 공개되는 자격증명이라 코드(`DEMO_PASSWORD`)에 둔다 — 직원 계정과 비밀번호를 공유하지 않는다.
>
> ⚠️ **[체험 계정] 버튼은 만들지 않기로 뒤집혔다** [2026-08-19 코드 확인, `app/login/page.tsx`].
> 원래 이 문단은 "버튼이 그 계정으로 실제 로그인시킨다"였는데, **그 버튼이 동작하려면 비밀번호를
> 프론트 번들에 박아야 하고 번들은 누구나 꺼내볼 수 있다.** 시연 편의를 위해 시연 계정 비밀번호를
> 공개하는 셈이라 뺐다. 심사위원은 PT 자료의 자격증명을 직접 입력한다.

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
| LLM | `LLM_DAILY_CALL_BUDGET` | 300회/일 (키는 있고, 강제 로직은 생성 엔드포인트와 함께) |
| LLM | `LLM_DAILY_COST_ALERT_USD` | $5/일 (**키 미구현** — 5-1) |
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
- [ ] `https://<도메인>/api/health` 응답 200, `https://<도메인>/api/docs` 는 404 (demo 에서 문서 비공개)
- [ ] 브라우저 Network 탭에서 `/api/*` 호출 200 (상대경로로 나가는지 확인)
- [ ] 인증서 만료일 30일 이상 남음
- [ ] 디스크 여유 5GB 이상 (`df -h`)
- [ ] 스왑 활성 + 사용량 낮음 (`free -h`)
- [ ] 4개 컨테이너 전부 `Up` (`docker compose ps`)

**프론트**
- [ ] `web-build`가 최신 커밋 기준으로 빌드됨
- [ ] CSS·이미지 404 없음 (개발자도구 Console 확인)
- [ ] demo 빌드에 `NEXT_PUBLIC_API_BASE_URL`이 박혀 있지 않음 (번들 검색)
- [ ] **demo 빌드에 `NEXT_PUBLIC_DATA_SOURCE=api`가 박혀 있음** — 없으면 화면이 mock을 보여준다 (5-2)
- [ ] **[체험 계정] 버튼이 없는 것이 정상** — 비밀번호를 프론트 번들에 박아야 동작해서 뺐다 (`app/login/page.tsx`). 시연 계정 자격증명은 PT 자료로 전달한다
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
- [ ] **심사용 공개 계정(`openapi`)으로 실제 로그인 확인** — 이 계정은 `must_change_password=False` 라 비밀번호 변경 화면이 뜨지 않아야 한다(뜨면 시드가 안 돈 것)
- [ ] 로그인 화면에 **[체험 계정] 버튼이 없는지** 확인 (있으면 번들에 비밀번호가 박힌 것 — 8-3)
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
