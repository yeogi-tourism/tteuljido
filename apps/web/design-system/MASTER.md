# 뜰지도 디자인 시스템 — MASTER

Global Source of Truth. 페이지 작업 전 이 파일 먼저 읽을 것.
`design-system/pages/<page>.md` 가 있으면 **그 파일이 이 문서를 덮어씀**. 없으면 이 문서만 따름.

- 토큰 실체: `design-system/tokens.css` — 전부 `--tj-` 접두. 컴포넌트에서 raw hex 금지
- Tailwind 매핑: `app/globals.css` 의 `@theme inline` 이 `--tj-*` → `--color-*` 로 연결.
  접두사를 나눈 이유: Tailwind v4 테마 네임스페이스가 `--color-*` 라, 토큰을 같은 이름으로 두면 `var()` 자기참조로 깨진다.
  유틸명: `bg-surface` `text-fg` `text-fg-muted` `border-line` `bg-primary-subtle` `text-warning-text` `bg-evidence-bg` 등.
- 화면 명세: `../../../docs/spec/screen-design.md` (복사본 만들지 말 것)
- API 계약: `../../../docs/spec/api-contract.md`
- 생성: 2026-08-10, `ui-ux-pro-max --design-system --variance 4 --motion 4 --density 8`

---

## 1. 방향

| 항목 | 값 |
|---|---|
| Pattern | Real-Time / Operations — 지표 먼저, 신뢰 신호 강조 |
| Style | Data-Dense Dashboard (light/dark 둘 다 Full) |
| Variance | 4/10 — Balanced / Modern |
| Motion | 4/10 — Standard |
| Density | 8/10 — Dense. 단, S7 홍보는 `pages/promo.md` 로 완화 |

**S1 지도 진입.** 화면설계서 S1 에는 지도가 없지만(진입 카드 2장만) 원 기획 의도에 있었고, "지도로 골라 들어간다"가 이 제품의 첫 동작으로 맞아 추가함. 실제 행정경계 SVG 대신 **도식 타일맵**(`lib/regionMapLayout.ts`) — 지형 정확도가 필요한 화면은 S6 코스 지도이고, 거기서 실제 지도 SDK 를 붙인다. 타일에는 기회 건수를 숫자로 직접 쓴다(색만으로 구분 금지).

핵심 성격: **근거 있는 데이터 도구**. 화면설계서가 모든 추천에 `EvidenceBadge`, 모든 지표에 `asOf`, 미확정 정보에 "확인 필요"를 요구함 → 시각적으로 화려함보다 *출처가 보이는 것*이 이 제품의 디자인 목표.

## 2. 스킬 출력에서 바꾼 것 (deviation log)

| 항목 | 스킬 제안 | 확정값 | 이유 |
|---|---|---|---|
| 폰트 | Fira Code / Fira Sans | Pretendard + JetBrains Mono | Fira 계열 한글 글리프 없음. 100% 한글 UI라 전부 fallback 렌더됨 |
| 본문색 | `#1E3A8A` (파랑) | `#0B2530` (2차) | 채도 높은 본문색은 긴 한글 가독성 저하. 15.89:1 확보 |
| 보더 | `#DBEAFE` | `#DCEAEF` / `#BFD9E1` (2차) | 원안 보더는 배경 대비 1.2:1, 밀집 테이블에서 경계 소실 |
| Accent | `#D97706` = CTA | CTA는 primary, `#D97706`은 warning 전용 | 한 색이 CTA와 경고 두 의미 겸하면 의미 충돌 |
| Warning 텍스트 | `#D97706` | `#B45309` | `#D97706`은 흰 배경 3.18:1 — 작은 글자 AA 미달 |
| Motion easing | `back.out(1.4)` | `power2.out`, stagger 0.04 | 스킬 자체 Don't: 밀집 데이터 테이블에 overshoot 금지 |
| 도메인 토큰 | 없음 | evidence / unverified / asof 추가 | 화면설계서 전역 컴포넌트 3종 요구 |
| 팔레트 전체 | 블루 `#1E40AF` 계열 | 아쿠아/틸 `#0E7490` 계열 (2차 개정) | 여행 제품인데 관공서 대시보드로 읽힘. 3장 참고 |
| 다크모드 | OS 자동 추종 | 라이트 고정, 명시적 opt-in | 첫인상이 어두우면 제품 성격과 어긋남 |
| S1 경로 | `screen-design.md`: S1 = `/` | 랜딩 = `/`, 앱 홈 S1 = `/home` | 처음 방문자(심사위원)와 반복 사용자(실무자)의 요구가 반대. 한 화면에 넣으면 둘 다 손해 |
| 내비게이션 | 화면설계서에 없음 | 앱 전 화면 사이드바(≥1024) / 하단탭(<1024). 랜딩은 없음 | 화면 8개 중 절반이 URL 직접 진입 불가였음 |
| 집중률 표시 | `concentration30d` 값만 | `forecast?: boolean` 추가해 예측 구간 구분 | A3는 "예측" API. 실측처럼 그리면 TTJ048 위반. **백엔드 합의 필요** |
| 근거 완전성 | 없음 | 기획별 % 지표 신설 (`lib/evidenceCoverage.ts`) | 심사기준 "데이터 활용 적절성"을 숫자로. 지금은 프론트 계산, 백엔드로 옮길 것 |

## 3. 색

2026-08-10 2차 개정 — **아쿠아/틸 계열로 전면 교체.** 1차(네이비 #1E40AF)는 "관공서 대시보드" 느낌이 강하고 다크모드가 OS를 자동으로 따라가면서 첫인상이 어두웠다. 이 제품은 담당자가 *여행 기획을 하고 싶어지는* 화면이어야 한다는 피드백 반영.

전체 값은 `tokens.css`. 요약:

- **Primary** `#0E7490` (틸) — 흰 배경 5.36:1. CTA, 링크, 선택 상태, EvidenceBadge
- **Background** `#EEF5F8` (연한 아쿠아 틴트) / Surface `#FFFFFF` — 카드 대비 1.10, 보더 `#D3E3EA`/`#A9C7D3`(1.32)
- **Accent** `--tj-accent` `#E8894A` · `-ink` `#9A4A1E`(텍스트, `-bg` 위 5.26:1) · `-bg` `#FBE9D7` — 따뜻한 포인트. 점수 칩·"데이터 추천" 뱃지·랜딩 태그에만, 화면당 1~2곳
- **Foreground** `#0B2530` 15.89:1 · muted `#43616E` 6.62:1 · subtle `#55707C` 5.26:1
- **Status** success `#1A7F5A` / warning `#D97706`(아이콘·보더) + `#B45309`(텍스트) / danger `#D02020`
- **도메인** `--tj-evidence`(인디고 `#3B4FD8`, 배경 `#EAEDFF`) — 링크·버튼(틸)과 구별되는 근거 전용색 · `--tj-unverified` `#43616E`(확인 필요, 회색 고정) · `--tj-asof` `#55707C`
- **장식 전용** `--tj-aqua-100~400`, `--tj-sand-100` — 히어로 그라디언트·타일 농도용. **텍스트에 쓰지 말 것** (aqua-400 은 흰 배경 2.43:1)
- **Chart** `--tj-chart-1..6` — 1번만 틸, 나머지는 색상환에서 벌려 놓음(2번은 경고색과 겹치지 않는 청회색 `#7C8DB5`). 색만으로 계열 구분 금지
- **홍보 스튜디오** `--studio-*` 는 raw hex 가 아니라 `--tj-*` 를 참조한다. 카드뉴스 PNG 캔버스는 `getComputedStyle` 로 토큰을 읽고, `lib/exportPptx.ts` 는 토큰과 같은 hex 를 수동 동기화한다
- 반투명(`border-primary/30`, `bg-surface/80`)은 컴파일 결과가 `color-mix()` 라 정상 동작한다 — 별도 토큰 불필요

대비 검증 완료 — 흰 배경 / 앱 배경(`#F2FAFC`) 기준, 텍스트용은 전부 AA 통과:
primary 5.36/4.86 · foreground 15.89/14.42 · muted 6.62/6.00 · subtle·asof 5.26/4.77 · success 4.97/4.51 · warning-text 5.02(warning-bg 위 4.84) · danger 5.37/4.87(danger-bg 위 4.91) · evidence 6.37(evidence-bg 위 5.48) · accent-ink 6.23(accent-bg 위 5.26). 2026-09-19 A안 적용 후 재측정(흰 배경 / 앱 배경 `#EEF5F8`) — 텍스트용은 전부 AA 통과. 카드/배경 1.10, 보더 1.19(배경 위)·1.32(흰 배경 위), 강한 보더 1.78. chart-2 `#7C8DB5` 는 그래픽 요소라 3:1(3.32) 기준.

**다크 팔레트는 없다.** 토글 계획이 없어 2026-09-19 `tokens.css` 에서 제거했다. 다시 필요하면 그때 새로 설계한다.

2026-09-19 — 디자인 점검 리포트 A안 적용(틸 유지 · 근거 인디고 · 살구 accent · 배경·보더 대비 상향).

## 4. 타이포

- Sans: **Pretendard Variable** (한글). Mono: **JetBrains Mono** (숫자·코드)
- 대시보드 기본 14px, 산문 16px. **모바일 본문은 16px 미만 금지** (iOS 자동 확대 유발)
- 13px은 데스크톱 테이블 셀에만
- 한글 본문 line-height 1.7 (`--leading-relaxed`)
- 지표·가격·소요시간·날짜는 `font-variant-numeric: tabular-nums` — S2 레이더/S5 후보비교 자릿수 흔들림 방지
- 위계는 weight로: 제목 600–700, 본문 400, 라벨 500

## 5. 간격 · 레이아웃

- 4/8 리듬: `--space-1..7` = 4·8·12·16·24·32·48
- 컨테이너 max 1440, 헤더 56px 고정 → 본문 상단 패딩 확보
- z-index는 `--z-*` 스케일만 사용 (임의값 금지)
- breakpoint: 375 / 768 / 1024 / 1440. ≥1024는 사이드바, 그 아래는 상단 nav
- 모바일 가로 스크롤 금지. 넓은 테이블·차트는 자기 컨테이너 안에서 `overflow-x: auto`

## 6. 모션

- micro 120–200ms, 전환 320ms 상한. `--ease-out` 진입 / `--ease-in` 이탈
- 리스트·그리드 등장: stagger 0.04, `power2.out`, opacity+translateY만
- `transform`/`opacity`만 애니메이트. width/height/top/left 금지
- `prefers-reduced-motion` 은 tokens.css에서 전역 처리됨

## 7. 상태 4종 — 데이터 영역마다 필수

화면설계서 공통규칙. 컴포넌트 작성 시 4개 다 구현하기 전엔 완료 아님.

| 상태 | 구현 |
|---|---|
| 로딩 | 스켈레톤(스피너 아님). 3초 초과 시 "관광데이터 조회 중" 문구 추가 |
| 빈값 | "해당 조건의 데이터가 없습니다" + 조건 완화 안내. **빈 배열 ≠ 에러** |
| 에러 | 에러코드별 문구 + 재시도 버튼. `role="alert"` |
| 정상 | — |

에러 문구는 `api-contract.md` 0장 매핑 그대로: `VALIDATION_FAILED`(필드 인라인) / `UPSTREAM_API_ERROR` / `LLM_GENERATION_FAILED` / `NOT_FOUND`.

## 8. 컴포넌트 규칙

- 아이콘: **Phosphor** (`@phosphor-icons/react`) 단일 세트. 이모지 금지, 스트로크 굵기 통일
- 화면당 primary CTA 1개. 나머지는 시각적으로 하위
- 터치 타깃 ≥44px. 모바일 입력 높이 ≥44px
- 폼: 보이는 라벨(placeholder 대체 금지), 에러는 해당 필드 아래, blur 시 검증
- 파괴적 액션은 danger 색 + 일반 액션과 공간 분리
- 토스트 3–5초 자동 소멸, 포커스 뺏지 말 것, `aria-live="polite"`

## 9. 하지 말 것

- 장식용 그라디언트·그림자로 데이터 가리기
- 필터 없는 데이터 뷰
- 색만으로 의미 전달 (아이콘/텍스트 병행)
- 컴포넌트에 raw hex
- 확정 표현으로 미검증 정보 쓰기 (운영시간·요금·예약·이동시간 → 반드시 "확인 필요")

## 10. 납품 전 체크

- [ ] 라이트/다크 둘 다 실제로 열어봄
- [ ] 375px, landscape 확인
- [ ] 키보드만으로 전 플로우 통과, focus ring 보임
- [ ] reduced-motion 켜고 확인
- [ ] 모든 데이터 영역 4상태 구현
- [ ] EvidenceBadge / asOf / "확인 필요" 누락 없음
