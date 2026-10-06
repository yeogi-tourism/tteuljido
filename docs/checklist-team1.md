# 팀원1 작업 체크리스트 — 데이터 · RAG · 선제형

> **⚠️ 이력 문서다 (2026-09-20 표기).** 아래 체크 상태와 지역·계정 예시(곡성·춘천, `GOKSEONG` 등)는 그 시점의 작업 기록이며
> **현재 기능·시연 데이터와 다를 수 있다.** 현재 상태는 `spec/` 정본, `README.md`, 날짜별 이력은 `change-log.md` 를 본다.
> (시연 조직은 `DEMO` 관광기획센터(옛 `KTO`), 기본 지역 수영구, 카드 기준 55점, 자동 배치 확장 — 2026-09-20 `change-log.md`)


> **이 문서의 용도.** 팀원1이 무엇을 어떤 순서로 만드는지, 지금 어디까지 왔는지를 관리하는 실행용 문서다.
> **"왜 그렇게 설계했는지"는 여기 쓰지 않는다** — `data-model.md`(DB) · `backend-structure.md`(폴더) · `external-api-spec.md`(공공API)를 본다.
> 담당 구분의 근거는 `requirements.md` 1장 각 항목의 "담당" 표기다.
>
> 짝 문서: `checklist-team2.md` · 문서 전체 안내: `README.md`
> 최종 갱신: 2026-09-19

---

## 문서에 나오는 기호 읽는 법

처음 보는 사람이 가장 막히는 부분이라 먼저 정리한다.

| 기호 | 뜻 | 정의된 곳 |
|---|---|---|
| **TTJ001~071** | 요구사항 번호. "무엇을 만들어야 하는가 + 완료 조건" (067~071은 2026-08-14 신설된 계정·권한) | `requirements.md` 1장 |
| **P0~P10** | **이 문서에서만 쓰는 작업 단계(Phase) 번호.** "몇 번째로 만드나"를 뜻하며 요구사항 번호와 무관하다. P0은 아래 1장, P1~P10은 4장. 팀원2 문서는 같은 역할로 Q1~Q9를 쓴다 | 1장 · 4장 |
| **A1~A16** | 한국관광공사가 제공하는 **공공API 하나하나에 붙인 번호** | `external-api-spec.md` 1장 (아래에 요약) |
| **S1~S7** | 화면 번호 (S1 홈, S2 트렌드 레이더 …) | `screen-design.md` |
| **F-D1, F-O1 …** | 계산식·판정 규칙 번호 (D=데이터, O=기회감지, R=RAG, P=상품생성, E=편집, G=결과물, Q=품질) | `functional-spec.md` |
| **T-U, T-I, T-S …** | 테스트 케이스 번호 | `test-plan.md` |

### A1~A16 — 우리가 쓰는 공공API 목록

전부 한국관광공사 API이고, **전부 팀원1이 호출한다.** 상세(주소·응답 필드)는 `external-api-spec.md` 1장.

**「포털 정식 명칭」은 신청하는 곳인 공공데이터포털(`data.go.kr`) 등록명이다.**
한국관광콘텐츠랩은 같은 API를 `_GW` 없이 표시하므로 두 사이트의 이름이 다르다 — 기능 차이는 없다.
**콘텐츠랩 OpenAPI 목록의 「공공데이터포털 활용 신청」 버튼이 포털 ID 페이지로 직결**되므로,
이름을 검색하는 것보다 그 버튼으로 신청하는 편이 확실하다.

| 번호 | 포털 정식 명칭 | 포털 ID | 여기서 얻는 것 | 관련 작업 |
|---|---|---|---|---|
| **A1** | `한국관광공사_국문 관광정보 서비스_GW` | `15101578` | 관광지 기본정보·상세·사진 (**가장 기본이 되는 장소 목록**) | TTJ009~011, 013 |
| **A2** | `한국관광공사_빅데이터_지역별 방문자수_GW` | `15101972` | 지역별 방문자 수 | TTJ006 |
| **A3** | `한국관광공사_관광지 집중률 방문자 추이 예측 정보` | `15128555` | 앞으로 30일간 어느 관광지가 붐빌지 예측값 | TTJ008 |
| **A4** | `한국관광공사_기초지자체 중심 관광지 정보` | `15128559` | 시군구별 대표 관광지 100위 | TTJ009 |
| **A5** | `한국관광공사_관광지별 연관 관광지 정보` | `15128560` | 어떤 관광지와 함께 방문되는지 (관광·음식·숙박별 50위) | TTJ009, 021 |
| **A6** | `한국관광공사_무장애 여행 정보` | `15101897` | `무장애` 테마 태그 | TTJ010 |
| **A7** | `한국관광공사_고캠핑 정보 조회서비스_GW` | `15101933` | `캠핑` 테마 태그 | TTJ010 |
| **A8** | `한국관광공사_두루누비 정보 서비스_GW` | `15101974` | `걷기` 테마 태그 (코리아둘레길 284코스) | TTJ010 |
| **A9** | `한국관광공사_관광사진 정보_GW` | `15101914` | 홍보물에 쓸 사진 후보 | TTJ011, 055 |
| **A10** | `한국관광공사_영문 관광정보서비스_GW` | `15101753` | 다국어 콘텐츠 매칭 | TTJ011, 056 |
| **A11** | `한국관광공사_웰니스관광정보` | `15144030` | `웰니스` 테마 태그 (힐링·명상·뷰티·스파·자연치유·푸드·스테이) | TTJ010 |
| **A12** | `한국관광공사_관광공모전(사진) 수상작 정보` | `15145706` | 사진 후보 (포토코리아 수상작) | TTJ055 |
| **A13** | `한국관광공사_지역별 관광 자원 수요` | `15152138` | 관광 서비스 수요·문화 자원 수요·검색량 | TTJ007 |
| **A14** | `한국관광공사_지역별 관광 수요 강도` | `15151868` | 관광 체류 강도·관광 소비 강도 | TTJ007 |
| **A15** | `한국관광공사_지역별 관광 다양성` | `15151365` | 관광객·관광 소비·국제적 다양성 | TTJ007 |
| **A16** | `한국관광공사_반려동물_동반여행_서비스` | `15135102` | `반려동물` 테마 태그 (관광지·문화시설·축제·숙박·음식점·레포츠·쇼핑 7유형) | TTJ010, 028 |

> **2026-08-16에 콘텐츠랩 26건을 전수 대조했다.** 미확인이던 A3·A11·A12가 전부 실재함을 확인했고,
> 그 과정에서 **A13~A15가 누락돼 있었다는 걸 발견했다.** 이 셋은 F-O1 기회 점수 가중치의 0.55를 담당하며,
> 없으면 기회 카드가 한 장도 안 만들어진다 — **최우선 신청 대상.** 자세한 경위는 `external-api-spec.md` 1장.

---

## 0. 지금 상태

### 2026-10-06 (추가) — 운영 로그 오류 2건 정리(이슈 #127)

web 이미지 캐시 ENOENT는 `tmpfs`로, api 재시작 직후 UUID 500은 기동 워밍업(방어책, 원인 미확정)으로 처리했다. 상세는 `change-log.md` 마지막 항목. **웹 배포 때 `web-build/.next/cache` 빈 폴더가 반드시 있어야 한다**(`deployment-spec.md` 6-2).
**배포 완료(2026-10-06, 커밋 `6663d2b`로 EC2 api·web 반영).** 배포 후 라이브에서 로그인·주요 화면을 둘러본 5분간 web 오류 로그 0건·이미지 캐시 파일 생성 확인, api 5xx 0건(200 37건). UUID 500은 워밍업이 들어갔지만 재현이 안 돼서 **효과는 다음 api 재시작 뒤 로그로만 확인**할 수 있다.

### 2026-10-06 — 확정 차단 복구 + 경고 확인 체크박스 한 번으로 통합(이슈 #124)

서버의 확정 차단(F-E3)을 다시 켜고, 장소마다 14번 체크하던 경고 확인을 **확정 창의 체크박스 한 번**으로 바꿨다. 상세·검증은 `change-log.md` 2026-10-06 항목, 명세는 `functional-spec.md` F-E3. **배포 완료(2026-10-06, develop 머지 직전 브랜치 커밋 `f63839c`로 EC2 api·web 반영, DB 백업 후).** 라이브 로그인 후 확정된 기획의 일정 검증 창에서 장소별 체크박스가 사라진 것을 확인했고, 배포 후 api 5xx 0건. 확정 체크박스 흐름 자체(체크 → 확정 → 홍보 화면)는 로컬 화면에서만 눌러 봤다 — 운영 기획을 건드리지 않으려고 라이브에서 확정을 새로 누르지는 않았다.

### 2026-10-04 (추가) — tests/proposals 기존 실패 14건 정리(이슈 #124)

테스트만 고쳤고 코드·배포 변경은 없다(상세 `change-log.md` 2026-10-04 마지막 항목). 13건은 낡은 테스트라 현행 계약에 맞췄다. **남은 1건은 결정이 필요하다 — 확정 차단(F-E3)이 `service.py`에서 `if False and`로 꺼져 있고**, 복구하면 확정이 «경고 14개 체크» 단계를 거쳐야 한다. 그래서 `xfail(strict)`로 두고 #124를 열어 둔다.

### 2026-10-04 — 기회 카드 0장 복구(이슈 #122, PR #123): 방문자 증감률 기준월 수정 + 2025-09·10 방문자 수집

**EC2에 반영 완료(마이그레이션·프론트 변경 없음).** 홈 «지금 뜨는 지역» 지도가 비어 있던 원인은 방문자 증감률 기준월이 비교 불가 월(2026-09, 3일치)로 잡혀 전 지역 `no_data` → 게이트 통과 0곳 → 카드 0장이었다. 상세·근거는 `change-log.md` 2026-10-04 항목.

- 기준월 = 전년 동월과 겹치는 날이 7일 이상인 가장 최근 달(`VISITOR_CHANGE_MIN_SHARED_DAYS`). 지금은 2026-08, **2026-09가 7일 이상 쌓이면 자동으로 9월로 넘어간다**(2025-09·10 수집 완료).
- EC2 현황: 카드 27장(9개 시도), 게이트 통과 79곳. 라이브 홈 지도·트렌드 레이더 확인.
- **남은 것:** ① 재시작 직후 첫 동시 요청 2건의 `cannot adapt type 'UUID'` 500 — 원인 미확정, 재발하면 기동 시 워밍업을 검토. ② 전체 스위트의 기존 실패 14건(`tests/proposals/*`)은 이 작업과 무관하게 남아 있다.

### 2026-09-29 — Caddy 접속 로그 활성화(PR #119), 단일 파일 bind mount inode 고정 문제 발견·수정, 임베딩 백로그 재확인

**최신 배포는 develop `63675ce`다.** 사용자가 "AWS에서 누가 접속했는지 알 수 있냐"고 물어 확인하다가 접속 로그 자체가 없던 걸 발견해 켰다. 상세·판단 근거는 `change-log.md` 2026-09-29 항목 2개.

- `Caddyfile`에 `log { format json }` 추가 — IP·시각·요청 경로·상태코드만 남고 요청 본문(비밀번호)은 안 남는다. `docker compose -f docker-compose.demo.yml logs caddy`로 본다.
- **⚠ 배포 함정 발견:** `caddy` 컨테이너가 12일간 재생성 안 된 상태였는데, `docker-compose.demo.yml`의 `Caddyfile` 단일 파일 bind mount는 **컨테이너 생성 시점 inode에 고정**돼 `git merge`로 파일이 바뀌어도 `caddy reload`로는 안 잡힌다("config is unchanged"만 뜸). 그 12일 사이의 `Caddyfile` 변경(PR #104 업로드 용량 제한 등)이 실제로는 미반영이었을 가능성 — 이번에 `up -d --force-recreate caddy`로 재생성해 해결. **앞으로 `Caddyfile` 고치는 배포는 `reload`가 아니라 `--force-recreate`를 써야 한다** — `deployment-spec.md` 배포 절차 문서는 아직 `reload`로 적혀 있어 다음 세션에 고칠 것.
- 임베딩 백로그: 09-28 방치 결정대로 매일 300건씩 정상 소화 중(청크 10,079 중 완료 4,938, 전날보다 +382). 재확인만 했고 조치 없음.

### 2026-09-27 배포 완료 — 팀원 PR #114·#115(기획 삭제·출처 표기) + 배치 매퍼 버그 수정(PR #116)

**최신 배포는 develop `f78ecfd`다.** 팀원 PR #114(기획 삭제)·#115(`DataAttribution` 출처 표기, 카페 스케줄 버그 2건)를 확인 후 배포했고, 그 과정에서 발견한 배치 버그(PR #116)도 같이 올렸다.

- **공모전 공지 재확인(사용자 확인) — `CLAUDE.md` 정책 갱신:** «공사 지칭 금지»는 "공사가 만든 서비스처럼 보이는 것"을 막는 규정이지 출처 명시를 막는 게 아니다. **`출처: ⓒ한국관광공사` 형식의 텍스트 표기는 오히려 필수** — 팀원 PR #115의 `DataAttribution` 컴포넌트(전역 푸터·근거 모달·기획서·PPTX 9곳)가 이 형식 그대로라 그대로 배포. `web-build` grep 기준도 "0건"에서 "`DATA_ATTRIBUTION` 제외 0건"으로 바뀜(`deployment-spec.md` 6-2 grep 문구는 아직 안 고침 — 다음 세션 숙제).
- **배치 버그 발견·수정:** `opportunity_cards`가 2026-09-20부터 매일 `Mapper[Proposal(proposal)]` 설정 실패로 죽고 있었고(`relationship("AppUser"/"Region")` 문자열 참조가 두 클래스를 안 거치는 배치 프로세스에서 못 찾음), 그 뒤에 오는 `cleanup_auth`·`embed_chunks`(daily)까지 같이 죽어 **`embed_chunks`는 한 번도 실행된 적이 없었다** — 청크 58%(5,817/10,074)가 임베딩 누락. `proposals/models.py`에 import 2줄로 수정, EC2 배포 직후 수동으로 `python -m app.jobs.collect` 1회 실행해 정상 동작 확인 — 실행 중 `chunksEmbedded` 4,257→4,496로 실제로 올라가는 것 확인(백로그 소화는 일일 상한 때문에 며칠 더 걸림).
- **검증:** `/api/health` 200(`chunks:10074, chunksEmbedded:4496`), `/` 307→`/login`, `/login` 200, EC2 컨테이너 내 `configure_mappers()` 재현 테스트 통과.
- **대회 일정 확인:** change-log의 "제출 마감(9/21)"과 달리 공고문(6p) 공식 일정은 1차·최종심사가 **10월 중**, 시상식 11월 중 — 아직 안 끝났다. 자동 배치는 계속 켜 둘 것.
- **브라우저 E2E(같은 세션에서 이어서 진행, `agent-browser`로 실제 확인):** `openapi` 로그인 → 로그인 페이지·홈 화면 하단 푸터, 근거 뱃지 모달("기관 출처" 행), 확정 기획서 문서("데이터 출처" 절) 4곳 전부 `출처: ⓒ한국관광공사` 정상 노출 확인. 장소 소개문 원문에도 그 문구가 섞여 나오지 않는 것 확인. 이 과정에서 모달 라벨이 "기관 출처: 출처: ⓒ한국관광공사"로 겹쳐 보이는 카피 문제를 발견해 `EvidenceModal`·`PlaceExplanation`·`SourceTrust`의 라벨을 "제공 기관"으로 고치고 PR #118로 배포까지 끝냄(develop 최신 `0a73ead`, 서버 git도 동기화 완료). **기획 삭제 버튼(PR #114) 자체는 화면에서 클릭까지는 안 해봤다** — 다음 세션 확인 필요.
- **임베딩 백로그(2026-09-28 기준):** 10,074개 중 5,518개 미임베딩. 일일 상한 300건이라 완전 소진까지 약 18~19일(10월 중순) — 사용자 확인 결과 "급하지 않으니 그냥 둔다"로 결정, 수동 촉진 안 함.

### 2026-09-21 오전 갱신 2 — develop `d5ce80b` 배포 완료 (캠핑·상세 청킹·2박 3일 수정·로그인 직행)

**최신 배포는 `d5ce80b`이다.** 아래 `acc5198` 항목 이후 PR #109·#110·#111·#112 와 팀원 #108 이 더해졌다. 운영 서버에서 수영구·해운대 2박 3일이 9/9 성공한다(`change-log.md` 2026-09-21 마지막 항목). **⚠ Gemini 임베딩 일일 한도가 소진돼 16:00 KST 부근까지 서버 검색이 키워드로만 돈다**(기획 생성은 됨) — 그때까지 임베딩을 더 쓰지 않는다.

### 2026-09-21 오전 갱신 — develop `acc5198` 배포 완료

**최신 배포는 `acc5198`이다.** 아래 «새벽» 항목의 `c5fb410` 이후 PR #104(추천 이유·모달)·#105(RAG 역할 보충 — 수영구·해운대·종로가 카탈로그 폴백되던 문제)가 더해졌다. 아래 «남은 일 1번(브라우저 확인)»은 새 기획을 만들며 하면 된다 — 기획 상세 맨 위에 «정밀 검색 근거를 만들 수 없어…» 폴백 배너가 없고, 근거 모달에 «요청하신 … 테마로 확인된 장소입니다»·«N일차 … 일정입니다» 같은 새 추천 이유가 나오는지 본다(`change-log.md` 2026-09-21 마지막 항목).

### 2026-09-21 새벽 인수인계 — 배포 완료, 브라우저 확인·PDF 수정이 남았다

**배포됨:** develop `c5fb410` → EC2 (api 재빌드·`web-build` 교체·소개문 청크 +787 병합·카드 근거 8건 갱신). 라이브 `/` `/login` 200, `/api/health` ok(청크 7,112·임베딩 3,703), `web-build` 공사 지칭 0건. 상세·근거는 `change-log.md` 2026-09-21 마지막 항목, 배포 절차·함정은 `deployment-spec.md` 6-2.

**남은 일 — 순서대로:**
1. **브라우저로 직접 확인(아직 아무도 안 봤다)** — `openapi` 로 로그인 → 수영구 기획을 **새로 만들어**(옛 기획은 옛 추천 이유가 저장돼 있다) ① 문서·홍보물에 «⚠️ API에 확인된 장소 설명이 없습니다»가 없는지 ② 근거 모달 «추천 이유»에 «리랭킹 점수»·«충족도» 숫자가 없는지 ③ 일정 미리보기에 장소마다 «▲ 확인 필요» 알약이 없고 하단 안내 한 줄만 있는지 ④ 코스 편집의 «장소 설명 · 선정 근거» 정보 출처가 «공공 관광데이터…»인지 ⑤ 홍보물 카드뉴스 사진. 옛 문서 스크린샷은 전부 새로 찍는다.
2. **기능설명서 PDF 수정** — 09-20 밤 목록(서비스명 `?`·API 13→15개·16쪽 지역표·18·19쪽)에 더해 **«1페이지 요약»·«개조식 보고서» 서술을 뺀다**(3·7·11쪽 — 기획서와 내용이 같아 삭제 확정, 아래 결정). 보도자료 채널 서술도 현재 서비스(인스타·블로그·문자)에 맞춘다. «모든 장소 설명이 공공API 소개문에서 나온다»고 쓰지 말 것 — 소개문이 없는 장소는 주소·종류 문장이다.
3. **팀원에게 물을 것** — 홍보 채널 «보도자료»를 일부러 뺀 건지(중복이 아니라서 되살릴지). 그리고 «공사 지칭 금지»가 `CLAUDE.md` 확정 사항이라는 것(PR #84·#92 로 두 번 재유입됨, `change-log.md` 2026-09-21).
4-a. **(완료 09-21 02:40)** EC2 청크·임베딩을 로컬과 병합(10,027·3,979)했고 팀원용 `backup/fullDump.dump`(40MB, 계정·기획 데이터 제외)를 만들었다 — 전달만 하면 된다. 복원은 `pg_restore`(`change-log.md` 2026-09-21 마지막 항목). `.env`(키)는 별도 안전한 경로로.
4. **소개문 수집 이어서(선택)** — 로컬은 해운대·중구·수영구·종로·광주 동구와 기회 카드 근거 장소 235곳까지 채웠다. 남은 큰 지역: 서귀포 496·경주 381·거제 287·여수 252·유성 165·완산 150·해운대 완료·인천 109… 콜 수는 하루 A1 정지선 800 이하로(로컬·EC2 가 같은 키를 쓴다). 로컬에서 `python -m app.rag.collect_chunks --regions <코드> --details` → EC2 병합 절차는 `deployment-spec.md` 6-2 «로컬에서 수집한 소개문 청크를 EC2 로 병합하는 법».

**결정(2026-09-21):** 문서 종류 «1페이지 요약»·«개조식 보고서» 삭제 **유지** — `full` 과 같은 섹션을 소제목만 바꿔 조립한 것이라 내용이 중복이었고, 되살리기보다 PDF 를 고치는 게 마감 안에 안전하다.

**정리해도 되는 것:** `git stash list` 의 `stash@{0}`(옛 소개문 건너뛰기·폴백 시도 — 팀원 #92·내 #100 으로 대체됨). `stash@{1}` 은 다른 브랜치 작업이라 그대로 둔다. 로컬 `apps/api/.env.example` 의 미커밋 주석 한 줄(로컬 개발용 기본 비밀번호 설명)은 사용자 수정이다.

### 2026-09-20 밤 인수인계 — 공모전 1차 제출(마감 09-21 16:00) 직전

**코드·배포는 끝났다.** develop `65db1ff`(PR #81·#82·#83)까지 EC2 에 반영(api 재빌드, `web-build` 교체, 시드 이관). 라이브 `/` `/login` `/home` `/dashboard` `/org` `/proposals` 의 «한국관광공사»·«한국관광데이터랩» 0건, `openapi`/`2026openapi!` API 로그인 200(`mustChangePassword:false`). 근거·판단은 `change-log.md` 2026-09-20 마지막 항목 4개.

**남은 일 — 사람이 해야 한다(순서대로):**
1. `openapi` 로 **브라우저 로그인** — API 로그인만 확인했다. 홈이 수영구로 열리고 기회 카드가 뜨는지, 비밀번호 변경 화면으로 튕기지 않는지.
2. **기획 2건 만들어 확정** — ①수영구·선제형(방문 분산형 카드→기획, 필수 장소 `광안리해수욕장·민락수변공원·F1963·밀락더마켓·부산광안대교`) ②해운대구·제안형(필수 장소 `해운대해수욕장·동백섬·누리마루 APEC하우스·청사포·더베이101`). 확정 뒤 **홍보물의 «사진 출처와 사용 후보»·«다국어 소개문»을 펼쳐 실제로 뜨는지 확인**한 다음 스크린샷.
3. **기능설명서 PDF 수정**(코드 아님) — 표지 서비스명의 `?` 제거(콘텐츠랩 입력값과 글자 단위 일치: `뜰지도 — 관광데이터 기반 AI 여행상품 기획 지원 서비스`), 3쪽 «요청형»→«제안형», **API 13→15개**(A9 관광사진·A10 영문 관광정보 추가, **A12 제외**), 16쪽 지역표(세종 삭제 — 수집 안 함, 수원·청주·천안·전주는 구 단위 팔달·상당·동남·완산), 12·13쪽 스크린샷 **전부 재촬영**(옛 화면에 공사 지칭이 찍혀 있다), 13쪽 라벨을 4개로 분리, **18·19쪽 전면 재작성**(현재 내용은 다른 서비스 — 등록 기능·날씨/교통 모니터링·개인 이용자·특산품 판매는 구현돼 있지 않다). 기능설명서는 **공식 양식과 대조**할 것(양식 미준수는 심사 제외 사유) — 아직 대조하지 않았다.
4. **콘텐츠랩 입력** — 서비스명(위와 동일), 인증키(인코딩·디코딩, EC2 가 쓰는 키와 같은지), 팀원 전원 회원가입·최종 팀원, 서비스 URL `https://tteuljido.duckdns.org`, 테스트 계정은 «별도 계정»으로 `openapi`/`2026openapi!`.
5. **팀원에게 청킹·임베딩 전달** — `backup/` 는 git 에 없다(README «데이터 적재» A). 로컬 청크 9,239·임베딩 3,979, EC2 청크 6,325·임베딩 3,703으로 **로컬이 청킹·임베딩은 더 많고 EC2 가 `place_media`(19,515 vs 7,452)는 더 많다** — 어느 한쪽 덤프가 전부를 담지 않는다. 계정·기획·로그 테이블은 제외하고 내보낸다(비밀번호 해시 포함). `apps/api/.env`(키)는 메신저 평문이 아니라 별도 안전한 경로로.

**⚠ (2026-09-21 결정됨 — 위 새 항목 참고: 요약·개조식 삭제 유지, PDF 수정. 보도자료만 팀원 확인 필요) 결정 필요(최우선) — 기능설명서가 서비스와 어긋난다.** 팀원 PR #84(`feat/promo-studio-current`, EC2 에 09-21 배포됨)가 **문서 종류를 `full`(기획서) 하나로 줄였다**(`DocumentType = Literal["full"]`, 프론트 탭도 기획서·일정표·홍보 콘텐츠뿐) — 기능설명서 3·7·11쪽의 **«1페이지 요약»·«개조식(상급자) 보고서»가 현재 서비스에 없다.** 홍보 채널에서도 **«보도자료»가 빠졌다**(인스타그램 1200·블로그 3000·문자 45, `config.py` `PROMO_CHANNELS`). 카드뉴스는 이미지 필드(`imageUrl`·`imageMediaId`)가 새로 생겼다. 나는 이 변경을 리뷰·화면 확인하지 못했다. **둘 중 하나로 정한다:** (A) PDF 에서 요약·보고서·보도자료 서술을 빼 현재 서비스에 맞춘다(허위 기재를 피하려면 안전) / (B) 팀원에게 그 기능을 되살려 달라고 한다(마감 09-21 16:00 이라 빠듯). **먼저 팀원이 일부러 뺀 건지 묻는다.** 또 그 PR 이 «한국관광공사 공식 관광정보» 문구를 문서 생성기·코스 스토리에 다시 넣어 PR #86 으로 지웠다 — 팀원이 `CLAUDE.md` 확정 사항의 «화면 문자열 공사 지칭 금지»를 알아야 같은 일이 반복되지 않는다.

**열린 문제(급하지 않음):** ① 04:00 KST 배치(`0 19 * * *` UTC)가 기회 카드를 매일 재계산하고 임계치 미달 카드는 지운다 — 스크린샷의 카드와 심사 때 카드가 다를 수 있다(끄려면 서버 `.env` 에 `OPPORTUNITY_JOB_ENABLED=false` 후 api 재시작). ② 구글 `gemini-3.5-flash-lite` 무료 티어의 정확한 RPD·RPM 은 공식 문서에 없고 AI Studio 대시보드에만 있다 — 확인 필요(오늘 EC2 호출 39건·오류 0, 앱 상한 300). ③ `seeds.py` 의 `_LEGACY_ORG_CODES`·`_LEGACY_LOGIN_IDS` 는 이관이 끝나 필요 없다 — 지워도 된다. ④ DEMO 조직에 기획이 0건이다(2번에서 채운다). ⑤ EC2 `evidence` 에 삭제된 기획의 고아 198행(화면에 안 나옴). ⑥ 공공API 원문 텍스트(사업자 소개문 등)에 «한국관광공사»가 섞인 장소가 있다(소개문 청크 9건) — 데이터 내용이라 걸러내지 않았다.


| 영역 | 상태 |
|---|---|
| 프론트 (`apps/web`) | **이 줄은 낡은 정보였다 — 2026-09-17 확인 시 이미 실 API 연동 완료 상태.** `grep -rln "mocks/" apps/web/app apps/web/components`가 빈 결과(실측). `frontend-progress.md`에 이미 "팀원1 도메인은 실 API에 붙었다"(09-07) 기록돼 있었는데 이 표만 안 고쳐져 있었다 — 상세는 `frontend-progress.md` |
| 배포 | **가동 중, 최신 반영 — 2026-09-19 재배포.** EC2 `43.202.243.90`(`tteuljido.duckdns.org`)에 develop `9298c02`(PR #60~#63) 반영 완료: api 이미지 재빌드, 마이그레이션 `20260919_1200`까지 적용, Caddy reload, `web-build` 교체(이전본 `web-build.prev` 보관). 검증: `/api/health` 200(`env=demo`), `/api/docs` 404, `/`·`/login` 200, 컨테이너 4개 정상. **EC2 임베딩도 로컬과 같은 상태로 병합**(청크 6,274·임베딩 3,056 = 49%, `change-log.md` 2026-09-19 마지막 두 항목). **EC2 는 GitHub 접근이 안 되므로 코드는 `git bundle`로 전송한다**(`deployment-spec.md` 6-2 「실제 배포 시 함정」). **남은 것:** 시연 계정 `gs_ops`/`cc_ops` 시드(demo compose 는 시드를 안 돌린다 — 실행 여부 미정), EC2 crontab(수집 `app.jobs.collect` 03:00·`app.jobs.opportunity` 03:30) 미등록, 나머지 임베딩 3,218청크(Gemini 일일 한도, KST 09:00 이후 로컬에서 생성 → 병합 이관) |
| 백엔드 (`apps/api`) | **P1·P1-A·P2·P3·P4 완료, P5는 팀원1 몫 전부 완료(TTJ017~025 전부, TTJ024는 팀원1 몫만), 🎉 P6 전체 완료(TTJ026~**TTJ033** 전부, 2026-09-03) — **🎉 P7(TTJ055·TTJ056·TTJ061) 전체 완료(2026-09-04)**: TTJ055(관광사진 후보 매칭, 브랜치 `feat/p7-ttj055-photo-matching`)·TTJ056(공식 다국어 정보 매칭, 브랜치 `feat/p7-ttj056-lang-matching`, TTJ055 위 스택)·TTJ061(RAG 검색 품질 평가, 브랜치 `feat/p7-ttj061-rag-eval`) — `app/rag/evaluation.py`+`scripts/rag_eval.py`+`apps/api/evals/rag_eval_baseline.json`, 새 테이블 없음·런타임 경로 아님. **PR #31(TTJ055)·#33(TTJ056) 머지 완료. PR #34(TTJ061)는 rebase로 conflict 해소, 머지는 사용자 몫.** `config`·`db`·`exceptions`·`main`·`auth`·`tour_api`·**`rag/evidence`**(F-R6 근거 패키지 조립 — TTJ031로 실구현 완료, mock 아님)·**`rag/verification`**(F-R7 생성 장소 존재 검증 — TTJ032, 생성 **후** 호출이라 `evidence.py`와 파일을 나눴다)·**`rag/attribution`**(TTJ033 장소별 출처 표시 — 검증 **후** 호출, DB를 모르는 순수 함수. 화면 M1 근거 상세 모달의 여섯 줄과 1:1)·`rag/chunking`·`rag/embedding`·**`rag/search`**(F-R3 필터+F-R4 하이브리드검색+F-R5 리랭킹 진입점)·**`rag/rerank`**(F-R5 4항목 가중합, 순수함수)·`regions`·`metrics`·`places`·`jobs`·`trends`·**`opportunities`** 동작. `shared/llm/`도 완료(생성+임베딩 둘 다, 아래 LLM 행) — TTJ020이 생성 첫 실사용(`generate()` 호출 실측 확인), TTJ021은 LLM 미사용(순수 규칙 기반), TTJ022는 `reason`에 LLM 텍스트를 아예 인용하지 않음(카드 생성 자체는 LLM 실패와 무관하게 동작, 실측 확인), TTJ027이 임베딩 첫 실사용. 도메인 라우터는 `auth`·`org`·`regions`·`trends`·**`opportunities`**(`GET /api/opportunities`+`POST /{id}/read`(TTJ025)+`POST /{id}/to-proposal`(TTJ024), 엔드포인트 3개 전부 등록 완료) 등록됨 — `proposals`·`documents`는 아직 빈 파일(TTJ024도 `POST /api/proposals`가 `sourceCardId`를 받는 쪽은 팀원2 몫으로 남아 있음). `OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE`(TTJ022)·`NOTIFICATION`(TTJ025)·**`PLACE_CHUNK`**(TTJ026, 이번 브랜치 rebase로 develop에 합류·TTJ027이 `embedding` 컬럼 확정)·**`RERANK_LOG`**(TTJ030) 테이블 — DB 테이블 총 21개(아래 DB 행). **`PLACE.data_completeness`가 그동안 전량 NULL이었던 것을 TTJ030이 발견·적재**(`places/{completeness,compute_completeness}.py` 신설). **TTJ031로 팀원1↔팀원2 RAG 경계가 실데이터로 이어졌다** — `app/proposals/service.py::get_evidence_package`가 mock 대신 실구현을 부르며 **호출부 수정 0줄**(실측 확인). **TTJ055로 `PLACE_MEDIA.relevance_verified`가 처음 채워졌다**(`places/{media_relevance,media_matching,verify_media}.py` 신설 — 판정 기준을 이번에 정의, 새 컬럼·마이그레이션 없음). **TTJ056이 그 판정을 다국어(A10)에 재사용했다**(`places/lang_content.py` 신설 — 새 판정 로직 없음, 배치 집계보다 쿼리 시점 재매칭이 실측 3건 더 찾음). TTJ031·TTJ032·TTJ033·TTJ055·TTJ056·TTJ061 여섯 다 새 테이블 없음 — **`LLM_RUN_LOG`는 TTJ064 소유라 만들지 않았고**, 결과를 그 테이블 jsonb에 바로 넣을 모양(`log_payload()`)으로 돌려주는 데서 그쳤다(`RERANK_LOG`까지 셋이 같은 방식이라 TTJ064가 한 번에 이어 붙이면 된다). 🚨 **TTJ032가 TTJ013 회귀를 발견했다 — 재수집(`collect_places`)이 병합을 되돌려 흡수됐던 `PLACE` 행 2개가 되살아나 있다**(`data-model.md` PLACE절, `places/` 소유라 미수정). **TTJ033이 그 회귀를 «같은 이름·다른 `contentId`»로 실제 재현**했고, 임의로 합치지 않고 `duplicateNames`로 드러내는 쪽을 택했다(합치면 동일성 판정 규칙이 `verification.py`와 두 벌이 된다) |
| 하네스 | **2026-09-04 재구성.** `CLAUDE.md` 763줄(130KB)→**108줄** — 변경 이력 41+행을 **`docs/change-log.md`**로 이관(세션 시작 시 필수 읽기 아님, `/catchup`이 최근 날짜 2개만 뽑아 읽음). Agent 위임 원칙 신설(기본 Main 직접 처리, subagent는 예외 기준 충족 시만, 모델 기본 sonnet·opus는 Main이 판단 못 좁힌 경우만). **PR #30(누락된 후속 커밋 3개) 아직 미머지** — `/catchup` 관련 다음 세션은 이것부터 머지 확인 |
| DB | **구축 완료.** PostgreSQL + pgvector, Alembic 마이그레이션 **16개** 적용됨(이 브랜치, P5 머지분 13개+P6분 3개 합산). 테이블 21개(TTJ027은 새 테이블 없이 `place_chunk`에 컬럼만 추가) — `organization`·`app_user`·`app_session`·`login_attempt`·`region`·`region_alias`·`region_legacy_code`·`api_fetch_log`·`metric_snapshot`·`place`·`place_hub`·`place_relation`·`place_theme`·`place_media`·`place_match_log`·`job_run`·`opportunity_card`·`opportunity_place`·`notification`·`place_chunk`·**`rerank_log`**. [2026-08-28 TTJ022가 12번째(`opportunity_card`/`opportunity_place`). 2026-08-29 TTJ025가 13번째(`notification`). **2026-09-01 TTJ026이 14번째**(`place_chunk`, `CREATE EXTENSION vector` 이번에 처음 활성화). **2026-09-01 TTJ027이 15번째**(`place_chunk.embedding`을 `vector(768)`로 확정 + `embedded_content_hash`·`deleted_at` 컬럼 + HNSW 부분 인덱스) — 이 브랜치(`feat/p6-ttj026-chunking`)를 P5 머지 후 `develop`(PR #23) 위로 rebase하면서 마이그레이션 체인을 job_run→opportunity_card→notification→place_chunk→embedding_dim 순으로 다시 이어붙였다. **2026-09-02 TTJ030이 16번째**(`rerank_log`) — autogenerate가 함께 제안한 `ix_place_merged_from_ids` DROP은 삭제했다(모델에 선언 안 된 손수 만든 GIN 인덱스일 뿐 실제로 쓰인다)] |
| REGION | **269개 시군구 실시간 시드 완료** (2026-08-18, `ldongCode2` API). 광주·전남이 `전남광주통합특별시`(코드 `12`)로 통합된 걸 이때 발견 — 곡성 데모 코드 `46720`→`12720`. **별칭에 시도 17종 약칭 추가**(2026-08-19, A8이 약칭만 쓰기 때문 — TTJ010). **옛 코드 대응표(`region_legacy_code`) 27건 시드 완료**(2026-08-24, TTJ014 — `app/regions/seed_legacy_codes.py`) |
| 공공API | **대상 16종(A1~A16) 확정·포털 ID 확보**(2026-08-16) + **매뉴얼 16종 반영**(2026-08-17) + **첫 연동 점검 완료**(2026-08-17, Decoding 키 확정). `API_REGISTRY` 확정. **수집: 16종 전량 완료(TTJ006~011, 2026-08-19).** **2026-08-24부터 `app.jobs.collect`로 스케줄 실행**(아래 TTJ016 행) |
| 전처리·스케줄링 (P4) | **TTJ013·TTJ015·TTJ014·TTJ016 전부 완료 — P4 종료.** TTJ013(2026-08-19): `PLACE` 중복 2쌍 병합 + 미매칭 FK 606건 신규 연결. TTJ015(2026-08-20): 파생지표 5종 계산·저장. **TTJ014(2026-08-24)**: 결측 3유형 처리 — `visitor_change_rate` `no_data` 35→**8**. **TTJ016(2026-08-24)**: `app/jobs/{models,collect}.py` — 6개 수집기 + `derive_metrics`를 갱신 주기별(일간/주간/월간)로 묶는 진입점 `python -m app.jobs.collect` 완성, `JOB_RUN` 테이블로 job 단위 성공/실패·마지막 성공 시각 기록. 실제 배치 대상 지역으로 전량 실행 검증(7개 job 전부 success, 약 52초) + 주기 게이팅 재실행 검증. 착수 전 `derive_theme_fit` 중복 누적 버그(706행) 선결 완료. 상세는 아래 TTJ016 체크박스, `docs/spec/functional-spec.md` F-D5 |
| LLM | **Google Gemini 확정, 완료** (2026-08-18, 생성). `shared/llm/`(base·factory·mock·gemini provider) + 실키 스모크 테스트 성공. `LLM_PROVIDER=mock`이 기본값이라 팀원2는 키 없이도 개발 가능. **2026-09-01 임베딩도 같은 폴더에 추가**(TTJ027) — `EmbeddingClient`(base.py 별도 Protocol)·`MockEmbeddingProvider`·`GeminiEmbeddingProvider`, 프로바이더 선택은 `LLM_PROVIDER` 재사용(별도 스위치 없음). 모델 `gemini-embedding-2`(768차원), 실키로 594청크 전량 임베딩 검증 완료 |
| P5 (선제형 기획 API) | **TTJ017·TTJ018·정규화 방식 결정·TTJ019·TTJ020·TTJ021·TTJ022·TTJ023·TTJ025 완료(2026-08-27~29), TTJ024 팀원1 몫 완료(2026-09-01, `POST /{id}/to-proposal` — 카드→`conditions` 변환. `POST /api/proposals`의 `sourceCardId` 수신은 팀원2 몫으로 남음).** `app/trends/{router,service,schema}.py` — `GET /api/trends?regionCode=`·`GET /api/trends/compare?regionCodes=`. **`app/opportunities/{models,scoring,service,themes,distribution,cards,router,schema}.py`**(TTJ019~023) — F-O1 점수 산출 + F-O2 테마 후보 추론 + F-O3 방문 분산 기회 + F-O4 카드 생성(`OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE` 실제 테이블, `generate_cards()`가 upsert) + **`GET /api/opportunities?regionCode=&theme=&format=&minScore=&unreadOnly=&sortBy=`**(TTJ023, 읽기 전용 — 재계산 없음). 정규화는 F-O1~O3 셋 다(`derive.py` 저장값·`trends` 비교화면·`opportunities` 점수) 같은 `derive.percentile_rank()` 하나로 통일 — 단 F-O3는 절대값 임계치(`CONCENTRATION_RISK_THRESHOLD=1.3`)라 정규화 자체가 필요 없다. `app/metrics/service.py::latest_snapshot()`·`national_values()`(2026-08-27, `trends/service.py`에서 이동)를 `trends`·`opportunities`가 공용으로 씀. 실제 DB(로컬 `tteuljido_pgdata` 볼륨)로 실측 검증 완료 — TTJ019는 269개 지역 전량 재현성·경계값·분포까지 확인(`scripts/opportunity_score_smoke.py`), TTJ020은 춘천·곡성 대상 완료 기준·게이팅·재현성 확인(`scripts/theme_candidate_smoke.py`, mock LLM로 근거 필터링까지 검증, 실키(Gemini)도 최소 1건 완전 성공(그라운딩까지 확인) — 나머지는 max_tokens 1건·429 다수·401 1건, 원인은 아래 참고), TTJ021은 춘천·곡성 대상 재현성·게이팅·완료기준(중심·연관 관계 표시) 확인(`scripts/dispersion_opportunity_smoke.py`), TTJ022는 F-O1 게이트(춘천 카드 4장·곡성 카드 0장)·완료기준(reason 근거범위 자동대조)·재현성·재알림 판정·스테일 삭제·실키 LLM 전량 실패 시에도 카드 생성 유지를 전부 실측 확인(`scripts/opportunity_card_smoke.py`), **TTJ023은 "지역코드 없으면 404"(trends 원칙)를 그대로 가져오지 않고 목록 필터로 재해석해 게이트 미달·존재하지 않는 지역코드 둘 다 빈 배열임을 `FastAPI TestClient`로 확인**. 상세는 아래 TTJ017~023 체크박스와 "정규화 방식 확정" 절 |

담당 항목 수: **팀원1 단독 31개** · 두 사람 공동 7개(TTJ001, 024, 031, 047, 058, 064, 066) · 팀원2 단독 29개.

**2026-09-14~15 세션 — 기획 만들기 화면(팀원2 영역) 개선 + 데이터 확장 (사용자=팀원1),
브랜치 `feat/proposal-new-ux-integration`(PR #51·53·54 머지 완료, PR #55는 아직 OPEN —
이번 커밋들도 그 PR에 실림, 머지는 사용자 확인 필요).**
Gemini 모델 `gemini-3.7-flash`→`gemini-3.5-flash-lite` 전환 + 429 `retryAfterSec` +
조건 입력 폼 상시노출/병합/`extraNote` + "조건 분석"(자연어 파싱) 기능 자체 제거(선택형
폼이면 충분, 문장 치는 게 더 느리다는 실사용 판단) + 지역 비교(S3) 재요청 안 되던 버그 +
파생지표 근거 문구를 수식에서 사람 문장으로 교체. **데이터 수집 범위에 서울 강남구
(11680) 추가**(춘천·곡성 2곳→3곳, 전국 확장은 임베딩 쿼터 때문에 보류) — 실행 절차와
"`compute_completeness` 필수", "`.env` 바꾸면 `--force-recreate` 필요(`restart`로는
안 됨)" 두 가지 새로 발견한 함정은 `change-log.md` 2026-09-15 항목 참고. 상세 근거는
`change-log.md` 2026-09-14·15 항목 전부.

**2026-09-16~17 세션 — 데이터 수집 지역 3곳→19곳 확장, 청킹 진행 중(A1 쿼터로 며칠에
나눠 진행).** 팀원1이 같은 작업 디렉토리에서 세션 두 개를 동시에 돌려 지역 확장을
각자 진행하다 서로의 uncommitted diff를 발견 — 한쪽은 부산 대표로 해운대구(26350),
다른 쪽은 수영구(26500)를 골랐고, 두 세션 다 이미 A1 쿼터를 써서 두 지역 다 DB에
place 데이터가 있어 **둘 다 유지, 19개 지역 전부로 병합 확정**. 수원·청주·천안·전주는
"시" 상위코드가 A1 0건이라 하위 구 코드로 교정(수원→팔달구 41115, 청주→상당구 43111,
천안→동남구 44131, 전주→완산구 52111), 세종(36110)은 A1 0건이라 제외.

**확정 19개**: 51110 춘천·12720 곡성·11680 강남구·26350 해운대구·26500 수영구·
11110 종로구·27110 대구중구·28125 제물포구·12210 광주동구·30200 유성구·31170 울산동구·
41115 수원팔달구·43111 청주상당구·44131 천안동남구·52111 전주완산구·12130 여수시·
47130 경주시·48310 거제시·50130 서귀포시. `config.py`·`.env` 둘 다 이 값으로 반영·
컨테이너 재생성 완료(실측 확인, `docker compose exec api env`로 대조).

**진행 상태 — `collect_places`·`collect_themes`·`compute_completeness`는 19곳
전부 완료**(`place` 총 5,296건). `collect_chunks`(청킹)는 소개문 청크마다 A1
`detailCommon2` 1콜을 쓰는 구조라 **하루 800건 정지선에 매일 걸린다** — 09-16·17
이틀 다 800건 근처에서 `QuotaExceededError`로 중단(재실행은 idempotent, 이미 만든
청크는 건너뜀). 09-17 기준 지역별 청크 수(실측): 종로구 204·강남구 487(완료)·
여수시 169·광주동구 32·곡성군 117(완료)·해운대구 70·수영구 29·대구중구 31·
제물포구 51·유성구 106·울산동구 22·수원팔달구 58·청주상당구 36·천안동남구 57·
경주시 203·거제시 148·서귀포시 267·춘천시 477(완료)·전주완산구 120 — 5,296건
대비 아직 다수 미완, **하루 800건 페이스로 최소 3~4일 더 필요**.

**다음 세션이 바로 이어갈 것**: A1 쿼터 복구 후 `docker compose exec api python -m
app.rag.collect_chunks --regions 26350,26500,11110,27110,28125,12210,30200,31170,
41115,43111,44131,52111,12130,47130,48310,50130` 그대로 재실행(끝난 지역은 자동
스킵) → 19곳 전부 완료되면 `rag.collect_embeddings`로 넘어갈 것(임베딩은 분당
쿼터라 청킹과 별개 제약, 강남구 확장 때처럼 재시도 루프 필요할 수 있음). **`.env`
반영은 사용자가 "완료함"이라고 답해도 `docker compose exec api env | grep
COLLECT_TARGET_REGIONS`로 컨테이너 안 실제 값을 재확인하기 전엔 믿지 말 것** —
이번에 두 번이나 반영 안 된 채로 "완료함" 응답을 받은 적이 있었다. 상세 근거는
`change-log.md` 2026-09-16·17 항목 전부.

**2026-09-19 세션 — 백엔드 점검 리포트(`../리포트/backend-report.md`) 수정 (작업 1·2·3·4·5 + SEC-03·SEC-04·OPS-01).**
BUG-01(확정 시 미확인 경고 차단)·SEC-01(로그인 잠금 IP 단위 + 관리자 unlock + 시연 계정 `gs_ops`/`cc_ops`)·
DOC-01(요청형 근거 RAG 우선 + 카탈로그 폴백 + F-R7 검증 연결)·DOC-02(홍보물 채널 설정화·사진·다국어·`validation`,
문서·홍보물은 **LLM 미사용 최종 결정**)·DOC-05+UX-01(추천 이유 규칙 기반 한국어·근거 표시 정리)·SEC-03(입력 상한)·
SEC-04(demo 문서 비공개)·OPS-01(`app.jobs.opportunity`). 마이그레이션 head `20260919_1000`(`login_attempt.client_ip`).
로컬 DB 복제본(`tteuljido_verify`)으로 검증, 프론트(`apps/web`) 변경 필요분(`CourseStory.tsx:22`·`EvidenceModal`
기술 정보 행)은 다른 세션 몫 — 상세는 `change-log.md` 2026-09-19 항목들. **미완: 임베딩 3,218청크(일일 1,000건 쿼터
소진 — UTC 자정(KST 09:00) 이후 `docker exec tteuljido-api-1 python -m app.rag.collect_embeddings` 재실행)**,
**Gemini 실키 생성 경로 미검증**(mock 으로만 확인), **로컬 개발 DB 는 마이그레이션 `20260915_1600`~`20260919_1000` 미적용**
(검증 복제본에만 적용 — `alembic upgrade head` 필요).
#### 백엔드 점검 리포트(`../리포트/backend-report.md`, 2026-09-19) 처리 현황 — 이 표가 정본

리포트 파일 자체는 읽기 전용 산출물이라 고치지 않는다. 처리 근거는 `change-log.md` 2026-09-19 항목들, 변경은 PR #61(High·Medium)과 후속 PR(나머지 Medium·Low).

| 구분 | 이슈 | 상태 | 비고 |
|---|---|---|---|
| High | BUG-01 · SEC-01 · DOC-01 · DOC-02 | ✅ 완료 | |
| Medium | SEC-02 · SEC-03 · SEC-04 · SEC-05 · OPS-01 · OPS-02 · OPS-03 · OPS-04 · DOC-03 · DOC-04 · DOC-05 | ✅ 완료 | SEC-05: `login_attempt.updated_at`(20260919_1100)로 30일 정리·IP 단위 상한까지 구현 |
| Medium | OPS-05 | ⚠️ 설정만 | `QUOTA_RESET_TZ`(기본 UTC). 포털이 KST 자정에 리셋하는지 **확인 필요** — 확인되면 `Asia/Seoul`로 |
| Medium | UX-01 | ⚠️ 백엔드만 | `CourseStory.tsx:22`·`EvidenceModal` 기술 정보 행은 프론트 세션 몫 |
| Low | QUAL-01 · QUAL-02 · QUAL-03 · QUAL-04 · BUG-02 · BUG-03 · SEC-06 · SEC-07 · OPS-06 · OPS-07 · DEP-01 | ✅ 완료 | QUAL-02 중 `rag/attribution·coverage` 런타임 연결은 7장(7-5) 몫으로 남김. DEP-01: starlette 0.41.3 취약점 7건 → fastapi 0.141.1/starlette 1.6.0 상향(테스트·실서버 확인) |
| 4장 개선 포인트 | #2 `/api/health` 확장 | ✅ 완료 | `data`·`keys` 필드 |
| 7장 | 추가 기능 제안 7-1~7-6 | ⏸ 보류 | 사용자 지시로 이번 범위에서 제외 |
| 리포트 밖 | 임베딩 3,218청크 | ⏳ 진행 중 | Gemini 일일 1,000건 쿼터 — UTC 자정(KST 09:00) 이후 `docker exec tteuljido-api-1 python -m app.rag.collect_embeddings` 재실행 |

**배포 전 필수:** `alembic upgrade head`(마이그레이션 `20260915_1600`~`20260919_1200`), `pip install -r requirements.txt`(fastapi/starlette 상향 반영 — 로컬 `.venv` 재설치).

🎉 **P5~P7 전부 완료·머지됨**(PR #31·#33·#34).
**P9 "근거 완전성 % 서버 이관" 완료·머지됨**(PR #38) — `app/rag/coverage.py` 신규,
상세는 P9 절 체크박스·`functional-spec.md` F-R10. **남은 건 팀원2가 그 함수를
`proposals/`·`documents/`에 연결하는 것과 프론트 `evidenceCoverage.ts` 제거**(이슈
#11에 댓글로 인계 완료). PR #35(프론트 실제 API 연결)도 머지 완료.

**TTJ066(응답시간 기준) 완료·머지됨**(PR #40) — 대시보드·RAG 검색 실측 결과 둘 다
이미 F-Q4 목표 안이라 새 코드(캐싱·K 축소)는 추가하지 않았고, `gemini_provider.py`에
없던 타임아웃만 추가했다(`TIMEOUT_GENERATION_SEC`·`EMBEDDING_TIMEOUT_SEC` 신설).
상세는 아래 TTJ066 체크박스·`functional-spec.md` F-Q4. **팀원2 몫(상품 3안 생성·
문서 생성 응답시간)은 미착수.**

**문서 정리 완료·머지됨**(PR #41, 2026-09-10) — `change-log.md`(159KB→27KB)·
`backend-structure.md`(날짜별 이력 블록 제거)·`functional-spec.md`(2208줄→938줄)
세 문서가 같은 내용을 반복 서술하던 걸 역할별로 분리했다(정본=지금 사실만, 판단
서사는 change-log 한 줄로). **이 0장 표(특히 "백엔드" 행)에도 같은 문제가 남아
있다** — TTJ별 서술이 계속 누적돼 한 셀이 지나치게 길다. 다음에 여유 있을 때
같은 기준으로 정리할 만하다(사용자가 명시적으로 요청한 적은 아직 없음 — 먼저
확인하고 진행할 것).

⚠️ **막힌 것 — 사람이 해야 함**: `apps/api/.env.example`에 `TIMEOUT_GENERATION_SEC`·
`EMBEDDING_TIMEOUT_SEC` 두 줄이 안 채워져 있다(`LLM_API_KEY` 근처). 이 파일은
`.env*` 패턴이라 Claude 세션 권한(subagent·Main 둘 다)이 접근을 막아 손을 못 댔다
— 둘 다 `app/config.py`에 기본값이 있어 동작엔 지장 없지만, 다음에 사람이 직접
두 줄 추가할 것.

**다음 세션이 고를 만한 것**: 남은 백엔드 항목(TTJ001·TTJ047·TTJ058·TTJ064)은
전부 P8(팀원2와 합의 필요) — TTJ064는 특히 `LLM_RUN_LOG`가 팀원2 테이블(`PROPOSAL`·
`PROMPT_TEMPLATE`)에 FK를 걸어야 해서 혼자 못 만든다(이번 세션에 확인). P10(배포
접근 제한)은 마감(2026-09-21로 사용자 확인) 전 필요 — 착수 가능.

**TTJ061이 다음 세션(TTJ062·063 프롬프트/가중치 튜닝)에 넘긴 숙제 둘 — 둘 다 수치가 있다.**
① **키워드(FTS) 채널이 사실상 죽어 있다** — 21문항 중 19문항 0건. 원인은 조사 결합
(TTJ029가 본 것)만이 아니라 `plainto_tsquery`가 토큰을 **AND**로 묶는 것이다
(`'무장애'` 단독 133청크 → `'무장애 관광지'` 0건, 실측). 형태소 분석기 도입이나
`OR`(`to_tsquery`) 전환을 검토할 자리. ② **정답을 맞혀도 그 테마의 근거를 못 물고 온다** —
춘천(477청크) 질문은 `evidenceThemeHit`이 전부 0.0이고(청크 340/477이 소개문이라 벡터
상위 30을 소개문이 채운다) 필터로 풀이 좁아지면 0.43→0.81→1.00으로 오른다. 채널당 K를
늘릴지, 장소당 테마 청크를 보장할지가 선택지. **바꾼 뒤 `scripts/rag_eval.py`를 그대로
돌리면 베이스라인 대비 증감이 출력된다**(베이스라인: rerank P@5 0.575 · 조건 위반률 0.000).
P6이 남긴 미결 셋(TTJ013 병합 회귀 · `RerankComponents.reasons`가 F-R6에서 버려지는 것 ·
`LLM_RUN_LOG` 부재)은 아래 P6 절 머리에 정리해 뒀다.

**(아래는 직전 상태 기록)** TTJ017~025 전부
완료(2026-08-27~2026-09-01) — TTJ024(아이디어로 상품 만들기)도 **팀원1 몫
(`POST /api/opportunities/{id}/to-proposal`, 카드 → `conditions` 사전 채움 변환)이
2026-09-01에 완료됐다.** `app/opportunities/{router,service,schema}.py`가 응답에
`sourceCardId`(카드 id, `conditions`와 별도 필드)·`conditions`(2장 스키마와 동일
shape — `theme`은 F-O2 카드만 `[card.theme]`, `period`/`target`은 항상 `null`+
`unresolvedFields`, `mustInclude`/`mustExclude`는 항상 `[]`, 근거는 `sourceCardId`로만
유지)·`sourceCard`(화면 배너용 참고정보)를 담는다 — 판단 근거 전문은
`functional-spec.md` F-O4 "TTJ024 구현" 절.

**남은 건 팀원2 몫뿐이다** — `POST /api/proposals`(`app/proposals/router.py`, 여전히
빈 파일)가 이 응답의 `sourceCardId`를 요청 바디 어느 자리로 받아 `PROPOSAL.
source_card_id`(FK, `data-model.md`)에 채울지 결정하는 것. 팀원1은 임의로
`app/proposals/`에 손대지 않았다 — `api-contract.md`·`functional-spec.md`에 "팀원2
확인 필요"로 명시해 뒀다.

TTJ025(2026-08-29)가 `NOTIFICATION` 테이블·알림 적재(`generate_cards()`와 같은
트랜잭션)·`POST /api/opportunities/{id}/read`를 완성했다 — 상세는
`functional-spec.md` F-O4 "TTJ025 구현" 절과 TTJ025 체크박스. TTJ019(2026-08-27)가 F-O1 점수 산출 로직
(`app/opportunities/scoring.py`·`service.py`)을 완성하고 전국 269개 지역 실측까지 마쳤다
— **248곳이 점수 `ok`(74곳이 임계치 60 이상), 21곳 `no_data`**, `concentration_risk`는
269곳 전부에서 제외됨(전국 표본 1곳, TTJ018이 예고한 그대로 재현). TTJ020(같은 세션
연속 작업, 2026-08-27)이 F-O2 테마 후보 추론(`app/opportunities/themes.py`·`service.py`
확장)을 완성했다 — 선정(1~3단계)은 이미 계산된 `theme_fit`(TTJ015)을 정렬하는 순수
함수라 새로 판단할 게 없었고, 새로 짠 건 LLM 근거 전달·검증뿐이다. 실측(춘천·곡성):
춘천은 무장애(126곳)·반려동물(75곳)·캠핑(49곳) 3개 후보, 곡성은 무장애(22곳)·캠핑(18곳)
2개뿐 — **곡성은 반려동물·웰니스·걷기 3개 테마가 `PLACE_THEME` 자체에 행이 0건이라
애초에 계산 대상이 되지 못한다**(이번에 처음 확인, 걷기 0건만 기존에 알려져 있었음).
상세는 아래 TTJ020 체크박스, `functional-spec.md` F-O2 "구현 정정" 절. ~~`OPPORTUNITY_CARD`
테이블은 아직 없다~~ → **TTJ022(2026-08-28)가 만들었다.** TTJ020이 TTJ019 점수와
독립적으로 계산한 것을 TTJ022가 F-O1을 "카드 생성 자체의 게이트"로, F-O2 후보 1건을
"카드 1장"으로 결합했다 — 상세는 아래 TTJ022 체크박스.

**TTJ021(방문 분산 기회, 같은 세션 연속 작업, 2026-08-27)이 F-O3를 완성했다** —
`app/opportunities/distribution.py`(순수, 중심·연관 선정) + `service.py::
get_dispersion_opportunities()`. LLM 미사용(F-O3는 전부 정렬·필터). **F-O3 원문의
1·3단계가 전제하는 "장소 단위 집중률"이 우리 데이터에 없어서** — `concentration_risk`
는 지역 단위로만 저장되고 A3 원본조차 관광지 식별자가 이름뿐이라 A4·A5(Tmap 코드)와
조인할 방법이 없다 — **1단계는 지역 단위 절대값 게이팅으로, 3단계 "median 이하"는
"연관 장소가 PLACE_HUB에 이미 올라 있지 않음"(대체 신호)으로 바꿨다.** 실측(춘천·곡성):
춘천(`concentration_risk=1.5657 ≥ 1.3`) 통과, 곡성(`no_data`) 게이팅. 춘천은
`PLACE_HUB`∩`PLACE_RELATION` 중심 25곳 전부가 분산 후보를 냈다(완료 기준인 "중심·연관
관계 표시" 충족, 재현성도 확인). **`hub_tats_cd`(A4)·`center_tats_cd`(A5)가 같은
Tmap POI 코드 공간임을 실측으로 새로 확인**했다 — A1↔A4/A5의 25% 매칭 상한이 여기엔
적용되지 않는다(원본 코드로 직접 JOIN). 부수 발견 하나: 연관 장소 "카페감자밭"이
춘천 25개 중심 중 20곳에 공통 등장한다(대체 신호로는 안 걸러짐) — ~~카드 생성(TTJ022)이
반복 등장 연관 장소를 어떻게 다룰지는 정하지 않고 남겼다~~ → **TTJ022(2026-08-28)가
결정했다**: 같은 장소가 여러 중심에 걸쳐 나오면 병합하고 가장 좋은 `rank`만 남긴다
(춘천 분산 카드 실측: 병합 전 연관 50행→병합 후 24행). 상세는 아래 TTJ021 체크박스,
`functional-spec.md` F-O3 "구현 정정" 절.

**LLM 실사용 첫 사례이자 알게 된 것**: TTJ020이 `shared/llm/` 완성(2026-08-18) 이후
도메인 코드에서 `get_llm_client().generate()`를 실제로 호출하는 첫 지점이다(TTJ019는
LLM을 쓰지 않는 순수 계산). `LLM_PROVIDER=gemini`(실키)로 여러 차례 호출해 본 결과
**최소 1건은 완전히 성공**했다(춘천 무장애 — `status="ok"`, `stop_reason="complete"`,
`pitch`가 남이섬·소양강댐·구곡폭포를 언급하는 정상 문장, `used_place_names`가 그 셋과
정확히 일치하고 `dropped_place_names=[]`) — 프롬프트 조립부터 스키마 강제·파싱·근거
필터링까지 파이프라인 전체가 실키로도 의도대로 동작함을 확인했다. 나머지 다수 호출은
`status="llm_failed"`로 끝났는데, 원인은 뭉뚱그려 "네트워크 불안정"이 아니라 `--region`
상세 로그로 셋을 구체적으로 확인했다: ① `stop_reason="max_tokens"` 1건(`THEME_PITCH_
MAX_OUTPUT_TOKENS`=400이 구조화 출력엔 간혹 빠듯했을 가능성), ② 무료 티어 `429 quota
exceeded`(분당 20건 한도) 다수, ③ `401 인증 자격 누락` 1건. **②가 이렇게 많이 뜬 건
이 모듈 설계 문제가 아니라 이번 세션 운영상 우연이었다** — 절전으로 끊긴 이전 시도의
좀비 프로세스 2개가 같은 API 키로 이 실행과 동시에 계속 호출하고 있었던 게 원인으로
보인다(무료 티어 분당 한도를 여러 프로세스가 나눠 쓰면 정상 순차 호출로도 쉽게 소진).
애초에 걱정했던 "타임아웃 없는 무한 대기"(`gemini_provider.py`가 `genai.Client` 호출에
타임아웃을 안 걸어 둔 것 — 좀비 프로세스 자체가 그 증거)도 사실이지만, 실패 대부분의
직접 원인은 429였다. **이번 세션에서는 고치지 않았다** — `shared/llm/`은 여러 도메인이
같이 쓰는 공용 모듈이라 여기서 임의로 바꾸면 영향 범위가 이 작업(TTJ020) 밖으로 번진다. 다음에
LLM을 실사용하는 세션(TTJ037 상품 후보 생성 등)이 실키로 넘어갈 때 먼저 마주칠
문제이니 그때 ① `gemini_provider.py`에 명시적 타임아웃 추가, ② `THEME_PITCH_MAX_
OUTPUT_TOKENS` 상향(예: 800) 검토, ③ 동시에 같은 키로 여러 프로세스를 돌리지 않는
운영 규칙을 함께 검토할 것.

TTJ018(2026-08-24)에서 실측한 결과 min-max 정규화를 지역별 반복 호출에 얹는 구조는
예견대로 그대로 맞았지만, min-max 자체의 붕괴가 비교 화면(S3)에서 **더 구체적으로**
재현됐다 — 아래 TTJ018 체크박스 참고. 그 근거로 **2026-08-27 세션이
`functional-spec.md` 10장 미확정 #1을 백분위 순위(percentile rank)로 확정하고
`app/metrics/derive.py`·`derive_metrics.py`·`app/trends/service.py` 세 파일을 전부
고쳐 구현·재계산·재검증까지 마쳤다** — 상세는 아래 "정규화 방식 확정" 절.

✅ **정규화 방식 확정 (2026-08-27) — min-max → 백분위 순위, `functional-spec.md` 10장
미확정 #1 해결.** TTJ018까지 쌓인 실측 근거(아래 문단들 참고: `demand_score` 중앙값이
100점 만점에 14.35, 256곳 중 180곳이 20점 미만이던 것 / `diversity_gap`이 반대쪽 끝에서
같은 패턴으로 뭉치던 것 / `concentration_risk`가 표본 1곳이라 늘 50.0이 나오던 것)를 근거로
**백분위 순위**로 결정했다 — 값의 절대 크기가 아니라 순위만 보므로 A15 극단 이상치(서울
중구 442.98 vs 최솟값 65.72) 하나가 나머지 정규화 간격을 짓누르지 못한다.
`app/metrics/derive.py::minmax_norm()`을 `percentile_rank(value, population)`으로
바꿨다(표본 2곳 미만이면 **`None`** — 옛 `hi<=lo` 분기의 50.0 고정 반환은 "비교 기준
없음"을 "보통"으로 오인시키는 오류였다). **적용은 두 갈래**: ① `derive.demand_score()`·
`derive.diversity_gap()` — `METRIC_SNAPSHOT` 저장값 자체를 바꾸므로 F-O1 가중합산에
그대로 영향, `derive_metrics.py::derive_demand_metrics`의 `(lo, hi)` 튜플을 그룹별 전국
값 리스트(`pool`)로 교체. ② `app/trends/service.py::compare_regions()`의 화면 표시용
`normalized`(TTJ018) — `_national_range()`(min/max/count)를 `_national_values()`(값
리스트 전체)로 교체. **재계산 후 실측**: `demand_score` 저장값 중앙값 14.35→**49.51**,
20점 미만 지역 180→**41**곳(256곳 중). `diversity_gap`은 −0.95~0.05(붕괴 상태)에서
**−0.50~0.50**로, p10/p25/p50/p75/p90이 −0.40/−0.25/0.00/0.25/0.40으로 고르게
펼쳐짐(실측: 로컬 DB `docker compose exec db psql` 분위수 쿼리). `concentration_risk`
(전국 표본 1곳)는 비교 화면에서 `normalized: null`로 나옴을 `FastAPI TestClient`로 확인
(200 응답, 4개 지역 400, 없는 지역코드 404도 재확인). 상세 근거·수식·검증 절차는
`functional-spec.md` F-D4 "정정 4"·10장 "확정된 항목", `docs/spec/api-contract.md`
compare 절, 구현은 `app/metrics/derive.py::percentile_rank()`.

⚠️ **(과거 상태, 해결됨) min-max 정규화가 실데이터에서 사실상 붕괴했었다** — 위 결정으로
해결됨. 기록만 남긴다: `demand_score` 중앙값이 100점 만점에 **14.35**, 256곳 중
**180곳이 20점 미만**이었다. `diversity_gap`은 절반이 사실상 0(min −0.95 / 중앙값 0.00 /
max 0.05). 원인은 A15 `33`(국제 다양성)의 극단 이상치 — 서울 중구 `442.98`·강남구
`340.70`·인천 영종구(공항) `331.00` vs 전국 최솟값 `65.72`. 한 지역이 정규화 범위 대부분을
혼자 먹어 나머지가 하단에 뭉쳤다. **F-D4에 적힌 min-max 그대로 구현하고 수치만 남겼었다**
— 백분위·로버스트 스케일로 바꾸는 건 F-O1 점수 체계 전체에 영향을 주는 결정이라
TTJ015에서 임의로 바꾸지 않았고, TTJ018(비교 화면)도 같은 원칙으로 임의로 바꾸지 않았다.
**TTJ018 실측(2026-08-24)**: 중위권 3개 지역(청주 청원구·담양군·오산시, `demand_score`
14.36/14.33/14.29로 서로 다름)의 비교 화면 정규화값이 **14.06/14.03/13.98**로 사실상
겹쳤다 — "비교"라는 화면 목적 자체가 무력화되는 걸 실측으로 확인. `diversity_gap`도 같은
세 지역에서 정규화값 **94.95/97.95/94.93**로 반대쪽 끝에서 같은 패턴이 재현됐다(당시
신규 발견 — F-D4 각주는 하단 붕괴만 언급했었다).

**TTJ023(2026-08-28)이 `GET /api/opportunities`를 열어 P5의 마지막 조회 엔드포인트를
완성했다** — `app/opportunities/{router,service,schema}.py`(전에 빈 파일이던 것을 채움).
새 판단 둘. ① **`regionCode`는 `trends`(TTJ017)처럼 지역 1곳을 단수 리소스로 조회하는
경로 파라미터가 아니라 `theme`/`format`/`minScore`와 같은 층위의 목록 필터다** — 그래서
없는 지역코드도 404가 아니라 빈 배열이다. 실측(로컬 DB, `FastAPI TestClient`): F-O1
게이트 미달 지역(곡성 `12720`)과 `REGION`에 아예 없는 코드(`99999`) 둘 다
`200 {"cards": []}`로 API 계약상 구분되지 않는다 — `screen-design.md` S2가 이미
준비해 둔 "기회 카드 0건" 빈 상태이고, 곡성이 그 상태를 실제로 시연하는 지역이 된다.
② **`sortBy` 쿼리 파라미터를 새로 추가했다**(`api-contract.md` 정본 예시엔 없던 것) —
완료 기준 "정렬이 가능하다"를 만족하려면 서버가 선택지를 줘야 해서, `data-model.md`
7장 인덱스 `(region_id, theme, score DESC)`를 근거로 `score`(기본값)·`reviewBy` 둘만
허용했다. 그 밖에 응답에 `regionName`·`computedAt`·`pitch`/`pitchStatus`(TTJ022가
컬럼만 만들고 노출 여부를 이 세션 몫으로 남겨 둔 것)를 추가했고, `evidencePlaces`는
`OpportunityPlace` 관계에 `order_by`가 없어(`models.py`) 서비스 레이어에서 중심 먼저·
`rank` 오름차순으로 명시적으로 정렬해 돌려준다. 로컬 venv(`apps/api/.venv`, 이번 세션에
새로 생성 — 이전 세션이 남긴 게 없었다)로 서비스 함수·`FastAPI TestClient` HTTP 계층
(200/400/401/403) 전부 실측 확인. 상세는 위 TTJ023 체크박스, `functional-spec.md`
F-O4 "TTJ023 구현" 절.

**TTJ013이 남긴 교훈 — "ID가 안 붙는다"에서 "연결할 수 없다"를 도출하지 말 것.**
P3는 "필드 이름이 같다고 같은 ID 공간이 아니다"를 세 번(A7·A10·A12) 확인하고 끝났는데,
그 결론을 **너무 멀리 밀어붙인 자리**가 TTJ013에서 드러났다. `PLACE_THEME` 문서는 A7을
"구조적으로 영원히 NULL"이라고 못 박아 뒀지만, A1이 고캠핑장을 숙박(32)으로 담고 있어
**이름으로는 21곳이 붙었다.** ID가 없으면 이름이 남는다 — 다음 API도 같다.

**그리고 좌표를 매칭 근거로 쓰지 말 것.** 최근접 장소가 0.8 m 거리에서도 남남이고
(도심은 한 건물에 시설이 겹친다), 같은 곳인데 4 km 떨어진 쌍도 있다. 좌표는 **기록과
거부**에만 쓴다 (`app/places/matching.py`).

**TTJ013 이후 문서 정리 세션(2026-08-19, 같은 날 이어서 진행) — 코드 작업은 없고 문서만.**
1. **경로 재구성**: 설계 정본 10개(`api-contract`·`backend-structure`·`frontend-structure`·
   `data-model`·`deployment-spec`·`external-api-spec`·`functional-spec`·`prompt-spec`·
   `screen-design`·`test-plan`)를 `docs/spec/`로 옮겼다. 이 체크리스트·`requirements.md`·
   `team-conventions.md`는 안 옮겼다 — 세션마다 최우선으로 읽는 파일이라 경로 안정성이
   접근성보다 중요하다고 판단. **앞으로 이 파일에서 스펙 문서를 인용할 땐 `docs/spec/` 접두어를 붙일 것.**
2. **내용 감사** — 문서가 "구현 안 됨"이 아니라 "사실과 다른 것"만 골라 고쳤다. 제일 위험했던
   3건: `SESSION_SECRET`(존재하지 않는 env var를 3개 문서가 필수라고 지시 — 실제 인증은
   DB 세션 테이블), `TOUR_API_MOCK`(존재하지 않는 스위치를 `test-plan.md`가 재사용하라고
   지시), `[체험 계정]` 버튼(보안상 이미 뺐는데 3개 문서가 만들라고 지시). 전부 지금 고쳐
   놨으니 **이 항목들은 더 이상 안 막혀 있다** — 다만 다음에 배포·테스트 손대는 사람은
   `deployment-spec.md`·`test-plan.md`를 예전 기억으로 짐작하지 말고 다시 읽을 것.
   `data-model.md`에 `APP_SESSION`·`LOGIN_ATTEMPT` 테이블이 아예 빠져 있던 것도 이번에
   채웠다. 자세한 근거는 `docs/change-log.md`.

⚠️ **미해결로 남은 것 (P4 이후 대상, 지금 막고 있는 건 없음)**
- **TTJ032(생성 장소 검증)는 `PLACE.merged_from_ids`도 함께 조회해야 한다** *(2026-08-19 TTJ013에서 생김)*.
  병합으로 사라진 `content_id`를 "존재하지 않는 장소"로 판정하면 실재하는 장소를 거부하게 된다.
  GIN 인덱스는 걸어 뒀다 — `select 1 from place where merged_from_ids @> '["2787559"]'`
- **수집기(`collect_*.py`)가 아직 정확 일치 하나만 쓴다** — 판정기는 `places/matching.py`로 분리해 뒀으니,
  다음에 수집을 다시 돌릴 때 갈아끼우면 TTJ013을 따로 돌릴 필요가 줄어든다. 지금은 수집 후 `dedupe.py`를
  한 번 더 돌리는 것으로 같은 결과가 되므로 급하지 않다
- `GET /api/regions`의 "수집된 지역만 노출" 필터 — P3가 끝나 이제 판단 근거가 생겼다(P2 마지막 항목)
- ~~`InMemoryQuotaTracker` → `API_FETCH_LOG` 집계 교체~~ — **해결 (2026-09-12)**.
  `fetch_log.py::DbQuotaTracker`를 새로 추가해 `used_today()`가 `API_FETCH_LOG`에서
  `source_api LIKE '{api}:%'` AND 오늘(UTC 자정 이후) 조건으로 집계하도록 바꿨다.
  `record()`는 일부러 no-op — 실제 기록은 이미 `record_fetch()`가 해서 중복 집계를
  막기 위해서다. `TourApiClient()` 생성부 8곳(수집기 7개 + `regions/seed.py`)을
  `TourApiClient(quota=DbQuotaTracker(db))`로 교체했고, `regions/seed.py`의
  `fetch_provinces`·`fetch_sigungu`가 `record_fetch`를 안 남기던 것도 함께 고쳐서
  지역 시드 호출분도 집계에 잡히게 했다. 재시도 단위 정밀 카운트는 포기했다 —
  `api_fetch_log`가 `call()` 1회당 최종 결과 1행만 남기는 구조라 재시도로 소모된
  포털 쪽 실제 호출 수를 다 못 세지만, 정지선(`API_BUDGET_STOP_RATIO`)이 이미 20%
  마진을 두고 있어 허용 범위로 판단. `InMemoryQuotaTracker`는 DB 없는 테스트용
  폴백으로 남겼다. 로컬 PostgreSQL로 오늘/어제 구분·API별 합산·프로세스 재시작
  시뮬레이션을 검증했다(`tests/shared/test_fetch_log_quota.py`, 5건 통과)
- ~~**`derive_theme_fit`이 매일 새 행을 쌓는다**~~ — **해결 (2026-08-24, TTJ016 착수 전 최우선 처리)**.
  `derive_theme_fit`이 매 실행마다 기존 `theme_fit:%` 행을 전량 삭제하고 다시 쓰도록 고쳤다
  (`app/metrics/derive_metrics.py`). 이 배치는 항상 `PLACE_THEME` 전체를 다시 읽어 전량
  재계산하므로 삭제-재적재해도 정보 손실이 없다. 고친 직후 실행에서 기존 중복 706행이
  353행으로 자동 정리됐고(별도 정리 스크립트 없이 해결), 같은 날 재실행·`app.jobs.collect`
  실행에서도 353행으로 유지되는 것을 실측 확인했다. 상세는 `functional-spec.md` F-D4 정정 각주
- 프론트 지도·mock이 광주·전남 통합(코드 `12`)을 반영 못 해 곡성 등 27개 시군구 카드가 안 뜨는 문제
  (`docs/frontend-progress.md`, 2026-08-18 커밋 `d6c5629`). 프론트 담당 작업이라 손대지 않았다

**2026-09-12 실키 연동 점검** — 사용자가 채운 실키(`TOUR_API_SERVICE_KEY`·`LLM_API_KEY`, Gemini는
`AQ.` 접두 신형식도 정상 키임을 웹검색으로 확인)로 로컬 스택을 직접 띄워 GOKSEONG·CHUNCHEON 두
조직 로그인 포함 8개 엔드포인트(`health`·`auth/login`·`auth/me`·`org/members`·`regions`·`trends`·
`trends/compare`·`opportunities`·`opportunities/{id}/to-proposal`)와 프론트 `npm run build`를 실측
통과시켰다. 부수 발견 2건:
- **CHUNCHEON admin 로컬 비밀번호가 유실 상태였다** — 시드는 멱등이라 새 `SEED_ADMIN_PASSWORD` 값이
  기존 계정에 소급 적용 안 됨. `admin123`으로 DB 직접 재설정(로컬 전용, 앱 코드 변경 없음) — GOKSEONG과
  동일 비번으로 맞춰 둠
- **TTJ001 체크박스가 stale이었다** — "백엔드 연결 대기"로 남아 있었으나 `/home` 화면 컴포넌트가
  이미 P9(PR #35)에서 실API로 연결 끝난 상태였다(코드 확인). 아래 TTJ001 항목에 반영

**2026-09-12 수집 job 재실행 → `visitor_change_rate` 전체 `no_data` 발견·복구** — 데모 데이터를
갱신해보려고 `python -m app.jobs.collect`를 실키로 재실행했더니, 기준월이 7월→8월로 넘어가며
269개 전 지역의 `visitor_change_rate`가 `no_data`로 떨어졌다. **원인은 이번 실행이 아니라
원래 있던 구조적 결함** — `collect_visitor`가 올해 쪽 날짜만 자동 전진시키고 전년 동월(2025-08)은
스케줄러가 절대 안 채워서, 지금까지 초기 개발 테스트 때 남은 2025-07 3일치로 근근이 버텨온
것뿐이었다(기준월이 바뀌는 순간 언제든 터질 잠재 결함, 실측 없이 방치돼 있었음). `collect_visitor.run(2025-08-01, 2025-08-31)` 수동 백필(공공API 재조회, 조작 아님) + `derive_metrics` 재계산으로
261/269 `ok` 복구(나머지 8곳은 인천·화성 재획정으로 원래 영구 매핑 불가). **매달 반복될 패턴이라
재발 시 대응 절차를 `functional-spec.md` F-D3-2에 남김** — 자동 백필은 아직 안 함, 다음에
같은 문제 생기면 그 문서의 절차를 그대로 따라 하면 됨.

**2026-09-12 GOKSEONG admin 비번도 한 차례 꼬임 — 최종 로컬 상태 기록.** 사용자가 조직 관리
화면(`/org`)에서 직원 행의 "비밀번호 초기화"(열쇠 아이콘) 버튼을 실수로 눌러 GOKSEONG admin
비번이 임의 임시값으로 바뀌었다(그 값은 서버가 암호화 저장이라 한 번 화면 닫으면 복구 불가 —
UI 자체가 의도한 동작, 버그 아님). 사용자가 첫 로그인 시 강제되는 비번 변경 절차로 다시
`admin123`으로 맞춰 재로그인 확인 완료. **로컬 개발 DB의 현재 상태: GOKSEONG·CHUNCHEON 두
조직 다 `admin`/`admin123`** — 다음 세션이 로그인 테스트할 때 이걸로 바로 되고, 안 되면
이 문서의 DB 직접 재설정 절차(위 "CHUNCHEON admin 로컬 비밀번호" 항목 참고)를 반복하면 된다.
**이 값을 코드나 스펙 문서에 박아두지 않는다** — 로컬 DB 상태일 뿐 정본 사실이 아니라서(`SEED_ADMIN_PASSWORD`
기본값 없음 원칙과 별개), 여기 세션 기록에만 남긴다.

**2026-09-12 지역 셀렉터에 검색 자동완성 추가**(PR #47) — 사용자 피드백("269개 지역 스크롤로
고르기 불편") 반영. `apps/web/components/ui/RegionSelector.tsx` 한 파일을 네이티브 `<select>`에서
검색 콤보박스로 재작성(시도·시군구 부분일치 필터, 방향키/Enter/Esc, 접근성 마크업). 헤더·지역비교·
조건입력폼 등 4곳이 공유하는 컴포넌트라 이 파일 하나로 전체 반영. "춘천"·"강남"·"전남"(27건)·
결과없음 케이스 브라우저 실측 확인. TTJ 번호 없는 일반 UX 개선이라 체크리스트 항목은 안 만들고
change-log에만 기록.

별개로 `docs/frontend-progress.md`(다른 세션이 2026-08-18 커밋 `d6c5629`에서 기록)에 따르면
**프론트 지도·mock이 광주·전남 통합(코드 `12`)을 반영 못 해** 곡성 등 27개 시군구 카드가
지도에 안 뜨는 문제가 있다. 수정은 아직 안 됐다 — TTJ009와 안 겹치려고 기록만 해둔 상태.

**2026-09-18 세션 — 상품생성 실패 버그 수정(거제시 캠핑 카드 재현) + 죽은 코드 제거,
로컬에만 적용·미배포·미커밋(브랜치 `feat/region-expansion-and-deploy-start`, 현재
`develop` merge 커밋 `9821566` 위에 uncommitted).**

- **버그**: 기회카드에서 "이 아이디어로 상품" 클릭 시 상품 생성 실패
  ("검색 질의에 맞는 관광정보를 찾지 못했습니다"). 근본 원인은
  `apps/api/app/proposals/schema.py::Conditions.validate_period()`가
  `self.flags.lodging = self.nights > 0`로 **사용자 체크 여부와 무관하게** 1박
  이상이면 무조건 숙박 플래그를 강제로 켰던 것 — 이 플래그가 그대로
  `service.py::build_evidence_request()`의 RAG 검색 `categories`/검색어에
  들어가 "숙박" 쪽으로 편향되고, 필수 장소(mustPlaces)가 다른 카테고리(예:
  음식점)면 검색이 0건이 되는 구조였다. develop 머지로 들어온 팀원 코드라
  임의로 고치지 않고 사용자에게 원인 설명 후 승인받아 수정.
  **수정**: 강제 덮어쓰기 줄 삭제, `flags.lodging`은 사용자가 체크한 값
  그대로 둔다. 대신 "숙박 장소가 실제로 필요한가"를 판단하던 두 곳
  (`candidate_generation.py`의 후보 검증 두 군데)은 `conditions.nights > 0`을
  OR 조건으로 추가해 다박 여행 시 숙박 미포함 검증이 계속 걸리도록 유지
  (`course_editing.py`는 이미 이 패턴이었다 — 그걸 기준으로 맞춤).
  **실측 검증**: 실제 로컬 DB로 거제시(48310)·2박3일·무장애·필수장소="바릇"
  (음식점)·제외장소="앵산" 조건 재현 — 수정 전 categories가 `['숙박']`으로
  강제됐던 것이 수정 후 `[]`로, 검색어에서 "숙박 포함"이 사라짐 →
  `get_evidence_package()` 실호출 결과 160개 장소 반환 + 필수장소 "바릇" 포함
  확인(수정 전엔 이 흐름이 0건으로 막혔을 것으로 추정됨).
- **죽은 코드**: `candidate_planning.py::_make_schedulable()`(하루 음식점 상한
  초과 시 다른 카테고리로 "대체"하려던 함수)가 정의만 되고 `plan_candidate()`
  어디서도 호출되지 않는 죽은 코드였다 — 실제로는
  `candidate_rules.py::select_places_for_candidate()`의 역할별 상한
  (`limits`)이 이미 선택 단계에서 상한 초과분을 걸러내고 있어 같은 문제를
  대체 없이 해결하고 있었다(실험으로 확인). 함수 삭제, 이 함수를 전제로 짜여
  있던 테스트
  `test_candidate_generation.py::test_planning_replaces_food_over_daily_limit_without_another_llm_call`을
  `test_planning_excludes_food_over_daily_limit_without_another_llm_call`로
  이름과 단언을 실제 동작(치환이 아니라 배제)에 맞게 재작성.
- **테스트**: `apps/api` 전체 114개 중 관련 항목 전부 통과(108 passed, 6
  skipped). **무관한 사전 존재 실패 1건 발견**:
  `test_storage_service.py::test_confirm_rejects_theme_failure_and_unacknowledged_warnings`
  — 오늘 수정 전 develop 머지본에도 이미 실패하던 것(`git stash`로 대조
  확인). 오늘 스코프 밖이라 손 안 댐, 팀원 확인 필요.
- **로컬 admin 비번 재확인**: EC2 덤프를 로컬로 복원한 이후 로컬 DB의 admin
  해시가 이 문서 위쪽(2026-09-12 기록, `admin123`)과 달라져 있었다(로그인
  401 실측 확인). `hash_password('admin123')`로 재해시해 GOKSEONG·CHUNCHEON
  두 admin 계정 모두 DB 직접 UPDATE, curl로 200 재확인 완료. **현재 로컬
  로그인은 다시 GOKSEONG/CHUNCHEON 둘 다 `admin`/`admin123`.**
- **다음 세션이 이어갈 것**: ① 청킹 재개(A1 쿼터, 아래 2026-09-16~17 항목
  참고, 남은 지역 16곳·약 562건) → 완료되면 `rag.collect_embeddings` ②
  develop 머지 + 오늘 수정분을 EC2에 재배포(EC2엔 아직 병합 전 상태만
  배포돼 있음) ③ 위 사전 존재 pytest 실패 1건(`test_storage_service.py`)
  팀원과 확인 ④ image-size 취약점(아래 dependabot 항목) 업스트림 패치 나왔는지
  주기적으로 `npm audit` 재확인.

**2026-09-18 (같은 세션, 이어서) — GitHub dependabot 취약점 대응**: 위 커밋
푸시 직후 GitHub이 default 브랜치에 취약점 7건(critical 2·high 4·moderate 1)을
알려와 바로 처리. `next` 16.3.0→16.3.5(critical 2건+high 1건(sharp) 해결),
`js-yaml`은 eslint 개발 의존성이라 `package.json`에 `overrides`로 4.3.2
강제 고정(high 1건 해결), `pytest` 8.3.5→9.0.3(medium 1건 해결, 전체
테스트 재실행해 호환성 확인). **image-size 관련 high 2건은 업스트림에
패치 자체가 없어(`first_patched_version: null`) 못 고쳤다** — `pptxgenjs`가
내부에 물고 있는 버전이라 우리 쪽에서 직접 손댈 수 없음, 다음에 나올 때까지
대기. 상세 근거는 `change-log.md` 2026-09-18 두 번째 항목.

**2026-09-18~19 세션 — 지역 선택 버그 8개 커밋 + EC2 배포 상태 실측 재확인
+ 운영계정 신청 착수 + 임베딩 재개.**

- **지역 선택 버그 다수, 근본 원인은 하나**: 지도·기회알림 클릭이 틀린
  지역으로 이동, 헤더·대시보드에 지역 셀렉터가 중복, 조직(춘천/곡성) 로그인
  시 관할 지역이 자동 선택 안 됨, 새로고침 없이 조직 전환 시 지역이 안
  바뀜, 로그인 화면에서 미인증 API 호출로 런타임 에러 — 콘솔 디버그 로그로
  추적한 결과 **`apps/web/lib/api/regions.ts::getActualRegions()`의 통합
  특별시 필터가 곡성군(`12720`)을 빠뜨려 전 지역 선택기에서 곡성군 자체가
  사라져 있던 게 여러 증상의 공통 원인**이었다(곡성은 춘천과 함께 이
  프로젝트의 원래 데모 대상 지역). 필터에 `12720` 추가, `mockRegions`에도
  곡성군 항목 추가. 그 외 개별 수정: 지도 클릭은 시도의 "첫 지역"이 아니라
  그 시도 안에서 기회 카드가 가장 많은 시군구로 이동하도록
  (`KoreaMap.tsx`), 헤더의 `<RegionSelector />` 완전 제거 및
  `RegionSelector.tsx` 파일 삭제(대시보드·기획만들기 각자 자체 선택기 보유),
  트렌드 레이더·기획만들기 지역 선택 UI를 검색 콤보 대신 광역/기초 2단
  `<select>`로 통일(사용자 명시 요구 — "서울로 이전에는 서울 선택만 하면
  됬었잖아 그렇게 하고 싶다고"), `regionContext.tsx`에 조직별 sessionStorage
  키 분리(`tj:region:{orgCode}`) 및 조직 전환 가드 버그 수정(`current !==
  DEFAULT_LDONG` 조건이 이전 조직 값을 "이미 정해진 값"으로 오판해 새 조직
  기본값 적용을 막던 것 — 제거), `getRegions()`를 `orgCode` 존재 시에만
  호출하고 `UNAUTHENTICATED` 방어 catch 추가(로그인 화면 크래시 수정). 총
  8개 커밋(`ba42262`~`27b3e46`). TTJ 번호 없는 버그 수정이라 체크리스트
  항목은 안 만들고 이 기록과 `change-log.md`에만 남긴다.
- **EC2 배포 상태 재확인**: 문서(위 배포 행)는 "Elastic IP 할당 필요"로
  낡아 있었으나 SSH 실접속으로 확인한 결과 Elastic IP·DuckDNS·컨테이너 4개
  전부 이미 정상 가동 중이었다(위 배포 행에 반영). EC2에는 오늘 커밋들이
  아직 안 올라가 있어 재배포 필요.
- **운영계정(A1 국문관광정보·A3 집중률예측) 신청 착수**: data.go.kr에서
  개발계정→운영계정(트래픽 증설) 신청 폼 작성 진행 — 서비스명·설명·기능
  설명·썸네일까지 채움. **주최측 공지 메일 확인 결과 운영계정 전환은
  심사와 무관한 선택 사항이고, 전환 안 해도 개발계정으로 심사 제출해도
  불이익 없음** — 다만 트래픽 늘려두면 이후 남은 수집·재현이 편해 계속
  진행 중. **실제 제출("활용 신청하기" 클릭) 완료 여부는 미확인** — 이후
  대화가 다른 작업으로 넘어가 사용자가 직접 마무리했는지 다음 세션에서
  확인 필요.
- **임베딩 재개 및 일일 쿼터 첫 실측**: 청킹은 19개 수집 대상 지역
  100% 완료(DB `place_chunk` 대 `place` 카운트 비교로 확인). 임베딩은
  3056/6274(약 49%) 진행 중 멈춤 — 원인은 **Gemini 임베딩 무료 티어에
  일일 쿼터 1000건이 있다는 것을 오늘 처음 실측**
  (`EmbedContentRequestsPerDayPerProjectPerModel-FreeTier`, 분당 100건
  쿼터와는 별개). 기존 `external-api-spec.md`엔 "일일 한도 없음"으로
  잘못 기록돼 있었다 — 정본 문서 정정 필요(다음 세션 P0). 오늘 쿼터
  소진으로 백그라운드 루프(`embed_loop.sh`) 정지, **내일 쿼터 리셋 후
  남은 3218개 청크 재개**.
- **처리 완료(2026-09-20)**: `.claude/worktrees/`의 이전 세션 worktree 2개
  (`agent-a075ab6bd270dcdf1`, `agent-ab6ba9374da4d7832`)는 삭제했다. base가
  `9446e9f`(09-15)인 옛 uncommitted 변경(TTJ024/카드→3안생성 관련)이었고,
  그 기능은 develop에 이미 구현돼 있어(카드 경로로 유성구·대구 중구 3안 생성 확인)
  살릴 이유가 없었다. 브랜치 `worktree-agent-*`도 함께 삭제.

**2026-09-19 세션 — 프론트 디자인·UX 다듬기(브랜치 `feat/web-design-polish`, PR #65,
작업용 worktree는 작업 후 삭제, 사용자=팀원1).** `리포트/work-order.md`
T1~T26 + N1·N2·N6 반영: 팔레트 A안(근거=인디고·살구 accent), 합니다체·"기획" 용어 통일,
기간 칩, 토스트, 문서 5탭, 출처 신뢰 마크, 지표 카드 백분위 막대·카운트업 등. **실화면으로
끝까지 눌러 보다 찾아 고친 것 2건**: 확정 거부 사유(`conflicts`)가 화면에 안 보이던 것,
미확인 경고 확인(`acknowledgedWarningIds`) UI가 없어 어떤 기획도 확정할 수 없던 것("확정 전
확인" 모달 추가). **시연 지역은 기회 카드 있는 곳 기준으로**(춘천·곡성은 카드 0장) — 거제·
유성구·대구 중구·수영구, 랜딩 예시·기본 지역을 유성구로. 백엔드 몫: 시연 계정 관할 지역
시드, 곡성 1박 2일 생성 실패(숙박 3곳), 유성구 캠핑 카드의 근거-생성 조건 불일치,
`CourseItem.lat/lng`·`promo.photos[].url`. **로컬 DB에 `alembic upgrade head` 적용**(3개
리비전, `login_attempt.client_ip` 누락으로 로그인 500이었음). 상세는 `change-log.md`
2026-09-19 항목과 `리포트/work-report.md`.

---

## 1. P0 · 코드보다 먼저 해야 할 일 — 공공API 신청

승인까지 시간이 걸리기 때문에, 이게 늦으면 뒤의 모든 일정이 함께 밀린다.
`external-api-spec.md` 8장과 같은 목록이며, **진행 상태는 여기서 관리한다.**

- [x] ~~공공데이터포털(`data.go.kr`)에 팀 대표 계정으로 가입~~ — 2026-08-17 완료
- [x] **콘텐츠랩 26건 전수 대조 (2026-08-16)** — 미확인 A3·A11·A12 실재 확인 + **누락 A13~A16 발견** + 명칭 오기 4건 정정. 전 항목 포털 ID·정식 명칭 확보
- [x] ~~**A13·A14·A15 활용신청 — 최우선**~~ — 2026-08-17 완료
- [x] ~~**A1~A12·A16 활용신청**~~ — 2026-08-17 완료
- [x] **공식 활용매뉴얼 16종 확보·반영 (2026-08-17)** — 추출본 `docs/reference/tourapi-guides/`. `external-api-spec.md` 1-2·3·4·5·7·10장 갱신, `API_REGISTRY` 16종 경로·오퍼레이션 채움. **[추정] 항목 소멸**
- [x] ~~운영계정 트래픽 증설 신청~~ — **2026-09-12 불필요로 재분류.** 이 항목은 "전국 지역을 다 수집하면 A3(집중률 예측)가 한도 절반을 먹는다"는 걱정이었는데, `COLLECT_TARGET_REGIONS`가 데모 범위(춘천·곡성 2곳)로 확정되면서 전국 수집 자체를 안 한다 — 2개 지역 호출량은 개발계정 한도(API당 하루 1,000건)에 한참 못 미친다. 전국 확장 계획이 생기면 그때 다시 검토
- [x] ~~**첫 연동 점검 실행**~~ — 2026-08-17 완료. Decoding 키 확정, 실측 6/6건 확정(`external-api-spec.md` 10장 반영).
      부수 발견: `{지표}IxCd` 생략 시 조용히 0건(4장 경고 추가), A14·A15 응답의 `signguCd="0"` 집계행 필터 필요
- [x] ~~개발용·운영용 인증키를 따로 발급~~ — **2026-09-12 불필요로 재분류.** 공모전 데모 범위에선 정식 서비스 오픈이 아니라 개발계정 키 하나로 충분 — 위 항목과 같은 이유(2개 지역만 수집)로 운영계정 전환 자체가 필요 없다. 실제 서비스로 출시할 계획이 생기면 그때 신청
- [x] 한국관광 콘텐츠랩(`api.visitkorea.or.kr`) 회원가입 — **공모전 접수 조건**. 2026-09-12 완료 확인(사용자)
- [x] `COLLECT_TARGET_REGIONS`(수집 대상 지역) 최초값 결정 — `51110,12720`(춘천·곡성) 2026-08-18 확정, `config.py` 기본값으로 이미 반영돼 있었다. 2026-09-12 `.env`에도 같은 값으로 채워진 것 확인

---

## 2. 팀원2 영역 — 손대지 않는다

작업 중 아래 경로가 나오면 멈추고 팀원2와 합의한다. **목록일 뿐 내 할 일이 아니다.**
팀원2가 무엇을 언제 하는지는 `checklist-team2.md`에 있다(내가 만든 **초안**이라 순서는 담당자가 바꿔도 된다).

| 경로 | 소유 |
|---|---|
| `apps/api/app/proposals/` | 팀원2 (TTJ034~049) |
| `apps/api/app/documents/` | 팀원2 (TTJ050~057) |
| `apps/web/app/proposals/`, `apps/web/app/promo/` | 팀원2 |
| `apps/web/components/proposals/`, `apps/web/components/documents/` | 팀원2 |
| `docs/spec/prompt-spec.md` | 팀원2 |

**내 소유:** `apps/api/app/{trends,opportunities,rag}/`, `apps/api/app/shared/`, `apps/web/app/dashboard/`, `apps/web/components/dashboard/`, `docs/spec/external-api-spec.md`

**공용 (수정 전 통보):** `apps/api/app/main.py`, `config.py`, `apps/web/app/home/`, `apps/web/components/ui/`, `apps/web/lib/`, `docs/spec/api-contract.md`, `docs/spec/data-model.md`

---

## 3. 두 사람이 공유하는 지점 — 혼자 바꾸면 안 되는 것

| 대상 | 관계 |
|---|---|
| `app/rag/evidence.py` 함수 시그니처 | 내가 만들고 팀원2가 쓴다. **팀원2가 아는 유일한 RAG 창구** |
| `app/shared/evidence_schema.py` | 공통 근거(Evidence) 객체 (`api-contract.md` 0장) |
| `app/shared/llm/base.py` | LLM 추상 인터페이스. 구현은 각자, 인터페이스는 공용 |
| `PLACE` / `PLACE_THEME` / `PLACE_MEDIA` 테이블 | 내가 채우고 팀원2가 읽는다 |
| `docs/spec/api-contract.md` 2장 요청/응답 | 팀원2가 쓰지만 내 데이터가 들어간다 |

> 팀원2는 공공API를 직접 호출하지 않는다. 이 경계가 무너지면 **"AI가 지어낸 장소 금지"**(TTJ032·TTJ058)를 보장할 수 없고, 이는 심사기준 "데이터 활용 적절성"과 직결된다.

### 내가 넘겨줘야 하는 것 — 순서가 중요하다

팀원2의 진행이 나 때문에 멈추지 않게 하는 표. `checklist-team2.md` 2장과 같은 내용이다.

| 넘기는 것 | 언제 | 없으면 팀원2가 막히는 것 |
|---|---|---|
| ~~**`rag/evidence.py` 함수 시그니처**~~ **→ 2026-08-16 완료** | — | ~~TTJ037~040~~ **해제됨.** `build_evidence_package()` + 같은 타입의 `build_mock_evidence_package()` 제공. 팀원2는 지금 바로 착수 가능 |
| ~~`PLACE` 스키마~~ **→ 2026-08-18 완료** (실데이터 435건) / ~~`PLACE_THEME` 스키마~~ **→ 2026-08-19 완료** (`app/places/models.py`, 실데이터 3,626행 · 5테마) | ~~P3 (TTJ010)~~ | TTJ038, 045, 047 — **둘 다 해제됨** |
| 근거 패키지 실데이터 | P6 완료 시 | TTJ037~040 실측 (그전까지는 mock) |
| `POST /api/opportunities/{id}/to-proposal` 응답 | P5 | TTJ024 |
| 사진·다국어 매칭 (TTJ055, 056) | P7 | TTJ053-1, 054의 이미지·다국어. **원본 데이터는 2026-08-19에 `PLACE_MEDIA`로 들어왔다**(TTJ011) — 남은 건 "관련성 확인"(`relevance_verified`)이고 그게 TTJ055다 |
| `app/rag/coverage.py::compute_evidence_coverage()` | **2026-09-10 완료** (PR #38 머지) | 이슈 #11(P9) "근거 완전성 % 서버 이관". `CourseItem` 리스트를 `CourseItemEvidenceStatus`(`hasEvidence`·`hasUnverified` 두 필드)로 매핑해 넘기면 `EvidenceCoverage`를 돌려준다 — **저장은 안 하니 문서 생성 API가 그 값을 문서 레코드에 함께 커밋할 것.** 연결 후 `apps/web/lib/evidenceCoverage.ts`(프론트 계산)와 그 호출부 제거. 상세: `functional-spec.md` F-R10 |

> **`evidence.py` 시그니처 하나가 병목이다.** 이것만 먼저 합의하면 팀원2는 내 진행과 무관하게
> TTJ034~042를 끝까지 만들 수 있다. **구현보다 함수 정의를 먼저 내놓을 것.**

---

## 4. 체크리스트

단계(P1~P10)는 **만드는 순서**다. 앞 단계가 없으면 뒤 단계가 동작하지 않는다.

### P1 · 기반 골격

TTJ 번호가 없는 항목은 요구사항에는 없지만, 없으면 아래가 전부 안 돌아가는 것들이다.

- [x] `requirements.txt` 작성 (fastapi, uvicorn, httpx, pydantic-settings, sqlalchemy, alembic, psycopg, pgvector)
- [x] `docker-compose.yml` 작성 — 이미지 `pgvector/pgvector:pg16` (`deployment-spec.md` 4-3)
- [x] `app/shared/db.py` — DB 세션·엔진
- [x] Alembic 초기화 + 첫 마이그레이션
- [x] `app/main.py` — 라우터 등록, CORS (`backend-structure.md` 라우터 등록 절 그대로)
- [x] `app/shared/exceptions.py` — 공통 에러 응답 (`api-contract.md` 0장)
- [x] **TTJ005 · API 인증키 및 환경설정** — `config.py`, `.env.example` 완료 (2026-08-17). 실키 연결 테스트만 남음.
      완료 기준: 개발·운영 키가 분리되고 연결 테스트 성공, **클라이언트·로그 어디에도 키가 노출되지 않음**
- [x] **`app/shared/tour_api.py` — 2026-08-16 완료.** 공공API 호출 유일 창구.
      `_type=json` 자동 부착, Decoding 키 사용, 오류코드 03/05/22/23/30~32 분기,
      지수 백오프(2s→4s→8s), **API별 예산 카운터**, 1건 응답의 객체/리스트 정규화.
      **2026-08-17: 16종 경로·오퍼레이션 전량 실측 반영 완료.** 등록되지 않은 오퍼레이션은
      `UnknownOperationError` 로 막힌다 — 폐기 예정인 `areaCode2`·`categoryCode2` 도 여기서 걸러진다
- [~] **API별** 일일 호출 카운터 — 인터페이스(`QuotaTracker`)와 임시 구현(`InMemoryQuotaTracker`)은 2026-08-16 완료.
      **P3에서 `API_FETCH_LOG` 집계 구현으로 교체한다** — 지금 것은 프로세스 재시작 시 0으로 돌아간다.
      한도가 API별이므로 카운터도 API별이다. 전역 단일 카운터면 가용량 16,000 중 800에서 전체가 멈춘다.
      한도를 다 쓰면 **다음 날까지 복구가 안 되므로** 사후 대응이 불가능하다

### P1-A · 계정·권한 (2026-08-14 추가)

인증은 `app/shared/`에 들어가는 **횡단 관심사**라 팀원1이 소유한다. 다만 팀원2를 포함한 **모든 라우터가 로그인 검사를 통과해야 하므로, 이게 늦으면 나중에 전 라우터를 다시 손대게 된다.** P1과 함께 끝내는 게 싸다.
설계 배경은 `requirements.md` 5장, 규칙은 `functional-spec.md` F-A1~A4.

> **⚠️ 2026-08-18 정정 — 아래 9개 전부 실제로는 완료 상태였다.** 이슈 #3(P1-A)가 이미 2026-08-17
> CLOSED, PR #13 MERGED였는데 이 체크박스들만 `[ ]`로 안 바뀐 채 남아있었다 — "0장 지금 상태"
> 표만 갱신되고 4장 체크박스는 놓친 케이스. `/catchup`으로 재확인해 코드까지 직접 대조 후 정정.
> 다음부턴 PR 머지 시 표뿐 아니라 4장 체크박스도 같이 갱신할 것.

- [x] **TTJ067 · 회사 등록 및 코드 발급** — `ORGANIZATION` 테이블 + 시드 스크립트.
      화면은 안 만든다. 곡성군청·춘천투어 2개를 심사용으로 시드. 완료 기준: 발급된 코드로 로그인 가능
      (`app/auth/models.py::Organization`, `app/seeds.py`)
- [x] **TTJ068 · 로그인/로그아웃** — `APP_USER` 테이블, `POST /api/auth/login|logout`, `GET /api/auth/me`.
      **HttpOnly 쿠키 세션**(localStorage 금지). 완료 기준: 미로그인 요청이 전 기능 API에서 401
      (`app/auth/router.py` 3개 엔드포인트 확인)
- [x] **TTJ070 · 비밀번호 변경** — 해시 저장, 임시 비밀번호 상태에서 강제 변경.
      완료 기준: 저장값에서 원문 복원 불가 (`app/auth/service.py::change_password`, bcrypt 해시)
- [x] **TTJ071 · 회사 단위 격리** — 조회 헬퍼 한 곳에 `org_id` 조건을 모은다.
      완료 기준: 타 회사 리소스 ID로 요청 시 **404**(403 아님 — 존재 여부를 알려주지 않는다)
      (`app/auth/service.py::_get_member` — 코드에 "403이 아니라 404" 주석까지 있음)
- [x] **TTJ069 · 직원 계정 관리** — `GET/POST/PATCH /api/org/members`, 비번 초기화.
      **관리자 아닌 요청은 서버가 403.** 메뉴 숨김은 방어가 아니다 (`org_router` 4개 엔드포인트 확인)
- [x] 인증 미들웨어 — 라우터는 `current_user` 주입만 받게. **도메인 라우터에 인증 코드를 흩뿌리지 말 것**
      (`app/auth/deps.py::CurrentUser/CurrentAdmin`)
- [x] 로그인 실패 응답 시간 균일화 + 연속 실패 잠금 (F-A1)
      (`security.py::waste_password_time`, `service.py`의 `LoginAttempt.failed_count`/`locked_until`)
- [x] 프론트 S0 로그인 / S0-1 비밀번호 변경 / S8 조직 관리 화면
      (`apps/web/app/login`, `apps/web/app/password`, `apps/web/app/org` 존재 확인 — 내용 상세까진 미검토)
- [x] `lib/sessionContext.tsx` 를 서버 세션 기반으로 교체 — 지금은 localStorage라 인증이 아니다
      (파일 내 주석이 "이전 구현은 localStorage" 로 과거형 서술 — 교체 완료로 판단)

### P2 · 지역 마스터 (수집보다 먼저)

`requirements.md`상 TTJ012는 "전처리"로 분류돼 있지만, `REGION` 테이블이 없으면 수집한 데이터를 저장할 곳이 없다. 그래서 순서를 앞으로 당긴다.

- [x] **TTJ012 · 지역코드 정규화** — `REGION`, `REGION_ALIAS` 테이블. **완료 2026-08-18.**
      `apps/api/app/regions/models.py` (마이그레이션 `20260818_0349_region_and_region_alias_tables.py`).
      **`REGION.ldong_code`(법정동 시군구 5자리)를 정본으로 둔다.** A방식 API는 `[:2]`/`[2:]`로 쪼개 보내고,
      B방식 API는 `[:2]`/그대로 보낸다 (`external-api-spec.md` 5장).
      완료 기준: 표기가 달라도("강원도"/"강원특별자치도") 같은 지역으로 집계됨 —
      `app/regions/service.py::resolve_by_name()` 로 검증 완료 (구·신 명칭 둘 다 같은 region 반환)
- [x] ~~A1~A5가 같은 지역코드 체계를 쓰는지 실측~~ — **2026-08-17 매뉴얼로 확인.** 전부 법정동 코드이고
      **자릿수 쪼개는 방식만 두 가지**다. 변환표는 필요 없고 슬라이싱으로 해결된다 (`external-api-spec.md` 5장)
- [x] **`REGION_ALIAS` 시드는 A7·A8용이 핵심** — 이 둘만 지역을 코드가 아니라 이름 문자열로 준다
      (`doNm`·`sigunguNm`·`sigun`). 구·신 명칭("강원도"/"강원특별자치도", "전라북도"/"전북특별자치도") 양쪽을 다 넣었다.
      **완료 2026-08-18** — `app/regions/seed.py::_seed_province_aliases()`. 실측 결과 이 둘 외에
      제주는 개명 이력이 없어(원래부터 "제주특별자치도") 별칭 대상에서 빠진다
- [x] **`REGION` 초기 시드는 `ldongCode2` API 실시간 호출로 한다 [2026-08-18 결정 — 탈락 리스크 회피].**
      동봉 xlsx(`한국관광공사_TourAPI_관광지_시군구_코드정보_v1.0.xlsx`)로 파싱하는 안을 검토했으나,
      공모전 설명회에서 「맞춤형 데이터 다운로드로 받은 정보는 OpenAPI 활용으로 인정 안 함」이 명시됨.
      이 xlsx는 포털의 '맞춤형 데이터 다운로드' 기능으로 받은 게 아니라 매뉴얼 ZIP 부록이라 성격은 다르지만,
      심사에서 구분해줄지 확신할 수 없다 — 애매하게 둘 이유가 없으므로 **전 구간을 실시간 API 호출로 통일**한다.
      `ldongCode2`는 이미 등록돼 있고(A1) 인증키 판별 때도 호출 성공했다. 값 대조용으로만 xlsx를 참고한다.
      **완료 2026-08-18** — `app/regions/seed.py`, 총 269개 region(시도 16 + 세종 자체 1) 실적재.
      ⚠️ **실측으로 드러난 것 — 문서·xlsx의 "17개 시도" 가정이 이미 깨져 있다.**
      실시간 응답에서 **광주광역시·전라남도가 `전남광주통합특별시`(코드 `12`) 하나로 합쳐져 있다** —
      xlsx나 기존 문서 어디에도 없는 최신 행정 개편이 라이브 데이터에만 반영된 상태.
      곡성군은 이제 `46720`이 아니라 **`12720`**(`전남광주통합특별시` 소속)이다.
      `app/seeds.py`의 곡성군청 데모 조직이 쓰는 `ldong_code: "46720"`은 더 이상 `REGION`에 존재하지
      않는 값이 됐다 — **별도로 사람 판단이 필요해 손대지 않고 남겨뒀다** (아래 "미해결" 참고).
      부수적으로 세종특별자치시는 시군구가 없어 시도 목록 단계에서 이미 완성된 5자리 코드(`36110`)로
      오는 특이 케이스였다 — `seed.py::_is_self_contained()` 로 자릿수 판별해 처리
- [~] **TTJ002 · 지역 선택** — `GET /api/regions`. **부분 완료 2026-08-18** —
      `app/regions/router.py`, 엔드포인트는 동작(로그인 필요, 269개 반환 확인).
      완료 기준: 선택한 지역코드가 이후 모든 조회 조건에 유지됨 — 프론트 연동 전이라 미검증(P9 대상).
      **"수집된 지역만 노출한다"는 아직 구현 안 함** — 판단 근거인 `PLACE`/`METRIC_SNAPSHOT`이 P3~P4에서
      만들어지므로, 지금 필터를 걸면 결과가 항상 빈 배열이 된다. `service.py::list_regions()`에
      TODO로 명시하고 지금은 REGION 마스터 전체를 반환한다

> **해결 (2026-08-18):** 곡성군청 데모 조직은 그대로 두고 코드만 `46720` → `12720`으로 갱신.
> 지역 자체를 바꾸는 안(서울 구 등)은 검토 후 기각 — `REGION`은 회사에 매이지 않는 공용 데이터라
> `GET /api/regions`가 이미 269개 전 지역을 반환하고, `org.ldong_code`는 로그인 직후 셀렉터
> **초기값일 뿐 제약이 아니다**(`data-model.md` 83행) — "실제 서비스처럼 아무 지역이나 눌러서 뜨는"
> 동작은 이미 그렇게 돼 있었다. 반영: `apps/api/app/seeds.py`, `team-conventions.md` 4장,
> `deployment-spec.md`(`COLLECT_TARGET_REGIONS`). **반영 안 함(낮은 우선순위, 필요해지면 그때 고침):**
> `external-api-spec.md`(옛 "17개 시도" 서술), `docs/requirements.md`·`test-plan.md`·`screen-design.md`·
> `api-contract.md`의 예시값, 프론트 `apps/web/lib/mocks/*.ts`·`lib/api/regions.ts`(아직 mock 단계,
> P9에서 실제 API로 교체될 때 자연히 정리됨), `koreaProvinces.ts`(시도 17→16 매핑 — 프론트 담당 작업).

### P3 · 공공API 수집

전부 `METRIC_SNAPSHOT`의 유니크 키 `(지역, 지표종류, 기준일, 대상일)`로 중복을 막는다. 이미 `ok` 상태로 저장돼 있으면 호출 자체를 건너뛴다.

> **매뉴얼 실측으로 드러난 것 (2026-08-17)** — 아래 항목들의 난이도가 예상과 다르다.
> A2는 훨씬 쉽고(전국이 한 번에 온다), A3는 훨씬 까다롭다(소급 불가 + 기준일을 우리가 채워야 함).
> **장소 ID가 API마다 다르다**는 게 P3~P4 전체를 관통하는 문제다 — A1은 숫자 `contentId`,
> A4·A5는 32자리 해시, A3·A9는 아예 이름 문자열뿐이다.

- [x] **TTJ006 · 지역별 방문자 수 수집** (A2) — 원본 응답과 수집 시각도 함께 저장. **완료 2026-08-18.**
      `app/shared/fetch_log.py`(API_FETCH_LOG 공용) · `app/metrics/models.py`(METRIC_SNAPSHOT) ·
      `app/metrics/collect_visitor.py`. 완료 기준: 재실행해도 중복 없이 최신값 반영 —
      같은 날짜 재실행 시 "이미 수집됨, 건너뜀" 확인, DB 직접 조회로 값 일치 확인
      - **지역 파라미터가 없다.** `startYmd`·`endYmd`만 받고 전국이 통째로 온다 → 지역 필터는 우리 쪽에서
      - `touDivCd` 1=현지인/2=외지인/3=외국인이 **각각 별도 행**이다. F-D4는 **외지인(2)** 기준.
        **`METRIC_SNAPSHOT`엔 이 구분을 담을 컬럼이 없어 외지인만 저장** — 현지인·외국인 원본은
        버리지 않고 `API_FETCH_LOG.raw_response`에 전량 보존(`collect_visitor.py` 설계 결정 1~2)
      - `touNum`이 **소수**로 온다 (`4828435.5`) — 정수 컬럼에 넣으면 잘린다. `Decimal(str(touNum))`로
        받아 저장(문자열 경유로 부동소수점 오차 회피)
      - ⚠️ **실측(2026-08-18): A2도 P2에서 전남·광주 통합을 반영한 코드(`signguCode` 12xxx)를 쓴다.**
        A1(`ldongCode2`)과 같은 체계 — `REGION.ldong_code`와 무변환 직접 매칭됨(269개 전량 확인,
        매칭 실패 0건). 서비스가 달라도 코드 체계가 같은지는 매번 실측 확인이 필요했던 사례
      - ⚠️ **데이터 발행 지연 실측: 2026-08-18 기준 `20260715`까지 있고 `20260720`부턴 없음**
        (약 한 달 안팎). 스크립트는 날짜를 자동 추정하지 않고 `--start`/`--end` 필수 인자로 받음 —
        틀린 추정으로 빈 호출을 반복하는 것보다 명시가 낫다는 판단(TTJ016에서 배치 주기로 정리)
- [x] **TTJ007 · 관광 수요 지표 수집** (**A13·A14·A15** — A2 아님) — 수요·강도·다양성 3종. **완료 2026-08-18.**
      `app/metrics/collect_demand.py` — 7개 오퍼레이션 × 16개 시도(전남·광주 통합 반영) 전량 실행 확인.
      완료 기준: 세 지표를 같은 화면에서 비교 가능 — 7개 원본 지표가 지역별로 저장됐고(대시보드는 P5),
      **하나로 합치는 가중식은 아직 없음**(TTJ015 몫으로 명시적으로 미룸, 아래 참고)
      - 셋의 요청·응답 구조가 **동일**하다(`baseYm`+`areaCd`+`{지표}IxCd`) → **수집기 하나로 7개 오퍼레이션을 돌린다**
      - ⚠️ **실측(2026-08-18): "전체" 코드(11/12/21/22/31/32/33)를 넣으면 하위 지표 나열이 아니라
        이미 계산된 지표 값 1건이 온다.** 그래서 "하위 지표 다 받아 우리가 가중합산"은 애초에 필요
        없다 — `metric_type`을 이 7개 코드값 그대로 써서 원본을 그대로 저장한다. `data-model.md`의
        `demand`/`demand_intensity`/`diversity`라는 이름은 A13(11+12)·A14(21+22)·A15(31+32+33)를
        하나로 합친 이름인데, 지금은 그 합산을 안 하므로(TTJ015가 할 일) 아직 안 붙인다 — 미리 붙이면
        서로 다른 값이 같은 이름 아래 유니크 키를 다퉈서 덮어써진다
      - ⚠️ **A14·A15 응답엔 `signguCd="0"` 시도 전체 집계행이 섞인다(A13엔 없음)** — 저장 전 걸러낸다
      - ⚠️ **실측: `areaTarSvcDemList`(A13 첫 오퍼레이션) 하나만 데이터 정합성이 낮다.** 인천에서
        신·구 행정구역이 동시에 온다(옛 중구·동구·서구 + 새 제물포구·서해구·검단구, 총 14행 —
        `REGION`엔 신 체계 11개뿐). 전남·광주에선 이 오퍼레이션만 0건. 다른 6개 오퍼레이션은
        전부 깨끗하다 — 원인은 매뉴얼에 없고 실측으로만 드러남(`collect_demand.py` 설계 결정 7)
      - ⚠️ **경기(`areaCd=41`)는 `REGION` 55개 중 47개만 옴(매 호출 재현)** — 이런 지역은 "이미
        수집됨" 판정을 못 받아 재실행마다 다시 불린다. 데이터 손실은 없음(같은 값 upsert), 스킵
        최적화만 안 됨(`collect_demand.py` 설계 결정 6)
- [x] **TTJ008 · 30일 집중률 예측 수집** (A3) — **"언제 기준으로 예측했는지"와 "언제를 예측한 것인지"를 반드시 분리 저장.**
      **완료 2026-08-18.** `app/metrics/collect_concentration.py` — `COLLECT_TARGET_REGIONS`(춘천
      `51110`)로 실호출 검증: 27일치 반영, `base_date` 전량 오늘 날짜로 일치 확인. 곡성(`12720`)은
      관측 대상 관광지가 0곳이라 `0일치`(정상 — 소규모 군은 KT 집계 대상에서 아예 빠지는 경우가 있음).
      프론트가 `forecast: boolean` 필드를 기다리는 중 (`frontend-progress.md` 합의 필요 1번) — **아직
      해소 안 함**, GET 엔드포인트(P5) 만들 때 `base_date != target_date`로 유도 가능(추가 컬럼 불필요).
      완료 기준: 기준일 이후 30일을 날짜순 조회 — DB 직접 조회로 확인
      - ⚠️ **응답의 `baseYmd`는 예측 대상일(`target_date`)이다.** 예측 기준일은 API가 주지 않으므로
        **우리가 호출 시각으로 채운다.** 둘을 바꿔 넣으면 예측 데이터가 통째로 무의미해진다
      - ⚠️ **기간 파라미터가 없어 과거 소급이 불가능하다.** 배치를 하루 거르면 그날 예측은 영영 못 받는다
        → TTJ016 재시도에서 **A3를 최우선**으로 둘 것
      - ⚠️ **응답은 지역이 아니라 관광지 단위다** (춘천시 관광지 60곳 × 27일 = 1,620행). `METRIC_SNAPSHOT`은
        지역 단위라 관광지별 원본을 **평균으로 축약**해 저장한다 — 최댓값 등 다른 축약은 "무엇이
        위험한가"라는 판단이 들어가 TTJ015(`concentration_risk`)의 몫으로 미룬다. 관광지별 원본은
        버리지 않고 `API_FETCH_LOG.raw_response`에 보존(`collect_concentration.py` 설계 결정 2)
      - `.env`의 `COLLECT_TARGET_REGIONS`가 옛 곡성 코드(`46720`)로 남아있던 걸 발견 — 실행 중 값이
        `REGION`에 없어 자동으로 건너뛰어짐(에러 아님). `51110,12720`로 갱신 필요(사용자 조치)
      - ⚠️ 한도의 절반을 먹는 유일한 API → **`COLLECT_TARGET_REGIONS` 제한이 필수**
- [x] **TTJ009 · 중심·연관 관광지 수집** (A1·A4·A5) — `PLACE`, **`PLACE_HUB`**, `PLACE_RELATION`. **완료 2026-08-18.**
      `app/places/{models,naming,collect_places}.py` (마이그레이션 `20260818_0841_place_place_hub_place_relation_tables.py`).
      춘천(`51110`)·곡성(`12720`) 실호출 검증: PLACE 435 · PLACE_HUB 100 · PLACE_RELATION 1,566행.
      완료 기준(중심 관광지에서 연관 후보 역추적) — DB 직접 조회로 확인
      (`place_relation` → `center_place_id`/`center_tats_cd` 양방향, 순위·유형·연관 지역 함께 반환)
      - **A5는 시군구 1콜로 그 지역 연관관계 전체를 준다** (춘천 1,398행). 관광지마다 부르지 말 것.
        A4도 1콜(100행) — 둘 다 `numOfRows`만 키우면 페이징이 필요 없다
      - 갱신이 **월 1회(매월 8일)**다 — 배치 주기를 여기 맞춘다
      - ⚠️ **실측(2026-08-18): 최신 `baseYm`은 호출 시점의 "전달"이다.** 2026-08-18(갱신일 지난 뒤)에
        `202608`은 오류 없이 0건, `202607`이 최신. **"이번 달"을 자동 추정하면 매번 빈 응답**을 받는다 —
        TTJ006·007과 같은 이유로 `--base-ym`을 필수 인자로 받는다
      - ⚠️ **실측: `rlteRank`는 유형별이 아니라 중심별 통합 순위다.** 포털 설명("관광·음식·숙박별 50위")과
        다르다 — 중심 하나당 1~50이 유형과 무관하게 유일하다(춘천 1,398행에서 중복 0건)
      - ⚠️ **실측: 곡성군은 A4가 0건인데 A5는 168행이다.** 소규모 군은 중심 관광지 100위 집계 대상이
        아니다 — **A4로 중심을 정하면 소규모 지역의 연관 관계가 통째로 사라진다.** 그래서 A4는
        `PLACE_HUB`로 따로 두고 A5와 합치지 않는다 (춘천에서도 교집합이 25/100뿐)
      - ⚠️ **실측: 연관 관광지가 타 시군구인 비율이 크다** (춘천 118/1,398, **곡성 101/168 = 60%**).
        `related_region_id`를 버리면 TTJ021 방문 분산 제안이 지역 경계에 갇힌다
      - `hubTatsCd`/`tAtsCd`는 32자리 해시로 A1 `contentId`와 **조인되지 않는다** → 명칭 매칭 필요.
        ⚠️ **실측: 매칭률이 25% 언저리에서 멈춘다**(춘천 연관 93/417, A4 중심 35/100). 정규화를 강화해도
        +9 수준 — A1(춘천 421건)에 그 장소(동네 식당·카페·터미널)가 애초에 없는 **커버리지 차이**다.
        그래서 `place_id` 계열 FK는 **nullable**로 두고 원본 코드·명칭을 함께 저장한다.
        NOT NULL이면 데이터의 3/4가 적재 단계에서 사라진다 (TTJ013에서 매칭이 좋아지면 UPDATE로 채움)
      - ⚠️ **A1은 페이징이 필요하다** — 시군구별 편차가 크다(곡성 103 / 춘천 421 / **강남구 1,131**).
        `arrange=A`(제목순) 고정으로 페이지 간 정렬이 흔들리지 않게 한다
      - A1의 15(축제)·25(여행코스)·38(쇼핑)은 `PLACE.category` enum에 대응값이 없어 **미적재**
        (춘천 83건·곡성 6건). 버린 게 아니라 `API_FETCH_LOG.raw_response`에 원본이 남는다
- [x] **TTJ010 · 테마 관광정보 수집** (A6·A7·A8·A11·**A16**) — `PLACE_THEME`. **완료 2026-08-19.**
      `app/places/models.py::PlaceTheme` · `app/places/collect_themes.py`
      (마이그레이션 `20260819_0346_place_theme_table.py`). 완료 기준(모든 테마 태그가 최소
      1개 출처와 연결됨) — 스크립트 말미의 자동 점검으로 확인: 무장애 148(A6) · 캠핑 3,090(A7) ·
      걷기 144(A8) · 웰니스 169(A11) · 반려동물 75(A16), **출처 없는 행 0**
      - ⚠️ **실측: 다섯을 한 덩어리로 다루면 안 된다. 장소 식별 방식이 정반대인 두 부류다.**
        A6·A11·A16은 A1과 **같은 `contentId`**라 명칭 매칭이 아예 필요 없고(춘천 A6 112/126 ·
        곡성 21/22 · A16 22/75), **못 붙은 행은 전부 `PLACE`가 안 담는 관광타입(38 쇼핑)과
        정확히 일치**한다 — TTJ009의 25% 상한 문제가 재현되지 않는다
      - ⚠️ **실측: A7의 `contentId`는 이름만 같고 A1과 겹치지 않는다** (고캠핑 자체 일련번호,
        3,090건 전량 미매칭). 이전 세션이 남긴 힌트("A6~A16의 contentId를 그대로 붙일 수 있다")가
        **A7에서만 틀렸다** — 필드명이 같다고 조인하면 오류 없이 0건이 된다
      - ⚠️ **실측: A8 `sigun`은 2글자 약칭이라(`강원 고성군`) 별칭 없이 144개 전부 실패(0/144).**
        A7 `doNm`은 구·신 명칭이 **한 데이터셋에 혼재**한다(춘천 `강원도` 35 + `강원특별자치도` 14).
        `app/regions/seed.py`에 시도 17종 약칭을 추가해 A8 **144/144** · A7 **3,049/3,090**.
        별칭만 다시 심으려면 `python -m app.regions.seed --aliases-only`(API 호출 없음)
      - ⚠️ **실측: A11 `langDivCd`를 빼면 400이 아니라 조용히 0건이다** — 이 체크리스트와
        `external-api-spec.md`에 "빠뜨리면 400"으로 적혀 있던 것을 정정했다. A13 `{지표}IxCd`와
        같은 함정. `wellnessThemaCd`는 매뉴얼에 값 목록이 **있고** 7종 전부 실응답에 나온다
        (`EX050100`~`EX050700`) — 포털 소개문("힐링·명상·뷰티·스파·자연치유·푸드·스테이")과 다르다
      - ⚠️ **A7·A8·A11은 `COLLECT_TARGET_REGIONS`를 무시하고 전국을 적재한다.** 셋 다 지역
        파라미터가 없어 전국을 받아 거르는 구조라 버려도 호출 수가 같고, **춘천·곡성엔 두루누비
        코스가 0건**이라 대상 지역만 저장하면 `걷기` 테마가 한 행도 안 생긴다(완료 기준 미달)
      - A16은 **곡성 0건**이고 춘천도 75건 중 53건이 쇼핑(38)이다. `detailPetTour2`(동반 조건)는
        장소당 1콜이라 기본 비활성 — 필요할 때 `--pet-detail`
      - A8 코스는 144건·전부 걷기길이고(포털의 "284코스"와 다름) **좌표가 없다**(GPX 경로만)
- [x] **TTJ011 · 사진·다국어 정보 수집** (A9·A10·A12) — `PLACE_MEDIA`. **완료 2026-08-19.**
      `app/places/models.py::PlaceMedia` · `app/places/collect_media.py`
      (마이그레이션 `20260819_0506_place_media_table.py`). 완료 기준(상품 장소와 일치하는
      콘텐츠 후보를 조회할 수 있음) — 스크립트 말미의 자동 점검으로 확인: 사진 7,059(A9) ·
      수상작 95(A12) · 다국어 107(A10), **출처 없는 행 0**. 대상 지역 장소 중 미디어 후보를
      가진 곳은 춘천 30/338 · 곡성 7/97 (유명 장소에만 공식 사진이 있다 — 정상)
      - ⚠️ **실측: 셋 다 `PLACE`에 ID로 안 붙는다. 이름이 유일한 연결 수단이다.**
        A9는 장소 ID 자체가 없고(`galContentId`는 사진 ID), **A12 `contentId`(`"ZXTDwv"`)와
        A10 `contentid`(숫자)는 A1과 별도 ID 공간**이다(교집합 0)
      - 🚨 **실측: A10이 "국문과 같은 `contentId` 체계"라는 기존 기록이 틀렸다.**
        `external-api-spec.md` 4·5·6장과 이 문서가 그렇게 적고 있었지만, 청평사(춘천)가
        A1 `125762` / A10 `264164`이고 춘천 전량 교집합이 **0**이다. 교차 `detailCommon2`도
        양방향 0건인데 **자기 서비스 ID로는 정상 응답하는 대조군을 함께 확인**했다 —
        그게 없으면 "호출이 잘못됐다"와 구분되지 않는다. **A7 고캠핑 함정의 재발**이고,
        이번엔 정본 문서까지 같은 오해를 담고 있어 더 위험했다. 대신 **영문 제목 괄호 안
        국문명**으로 매칭한다(`naming.korean_in_parens`, 춘천 28/100 · 곡성 4/7이며 못 붙는
        쪽은 대부분 `PLACE`가 안 담는 관광타입 — 춘천 100건 중 쇼핑 62 + 축제 2)
      - ⚠️ **실측: A9는 목록과 검색이 사실상 다른 집합이라 둘 다 불러야 한다.**
        `galleryList1`은 제목으로 그룹화된 대표 사진(전국 6,118)이고 `gallerySearchList1`은
        그룹화 전 원본인데, **춘천 검색 709건 중 목록에 있는 건 35건뿐**이다(곡성 280중 13).
        전국 목록만 받으면 대상 지역 사진의 95%를 잃는다
      - ⚠️ **실측: 검색어는 시군구명이 아니라 접미사를 뗀 형태여야 한다** — `"곡성"` 280건 vs
        `"곡성군"` **82건**. 처음에 `sigungu_name`을 그대로 넘겼다가 곡성 사진 70%를 놓쳤다
      - ⚠️ **실측: A9 촬영장소는 시군구 접미사가 생략된 표기가 섞인다**(`"강원도 춘천"`).
        TTJ010에서 A8이 **시도**를 약칭으로 쓴 것과 같은 문제가 **시군구**에서 재발했다.
        이번엔 별칭 테이블을 늘리지 않고 `regions/service.py::RegionNameIndex`(정확 일치 →
        접미사 생략형)로 풀었다 — 시군구 269개 × 표기 변형을 데이터로 쌓을 일이 아니다
      - ⚠️ **실측: A9는 `cpyrhtDivCd`(저작권 구분) 필드가 아예 없다**(6,118건 전량).
        `external-api-spec.md` 6장의 "A9도 필수 저장"을 정정했다. A12·A10은 준다.
        **없는 값을 `Type3`로 채우지 않는다** — 원본에 없던 값이 근거처럼 보이게 된다
      - ⚠️ **실측: A12 키워드 필드는 `koKeyWord`(대문자 W)**다. 매뉴얼 응답표는 `koKeyword`로
        적어놨고 JSON 샘플만 대문자다 — 표를 믿었으면 오류 없이 항상 NULL이 됐을 자리
      - ⚠️ **A9·A12는 전국 적재, A10만 `COLLECT_TARGET_REGIONS`를 지킨다.** 앞의 둘은 지역으로
        좁힐 수단이 없거나(A9) 시도 2자리뿐(A12)이고 총량이 작다(6,118 / 95). **A12는
        춘천·곡성 수상작이 0건**이라 대상 지역만 담으면 `award_photo`가 한 행도 안 생긴다
      - `relevance_verified`는 **전부 false이고 true로 만드는 경로가 없다** — 셋 다 이름으로만
        붙으므로 수집 단계에서 관련성을 확정할 근거가 없다. TTJ055가 판정한다
      - A10 영문 개요(`detailCommon2`)는 장소당 1콜이라 기본 비활성 — `--eng-overview`
        (검증 실행에서는 켜서 107건 전량 적재했다)

### P4 · 전처리

- [x] **TTJ013 · 관광지 중복 제거** — `PLACE_MATCH_LOG` 신설. **완료 2026-08-19.**
      `app/places/matching.py`(판정기) · `app/places/dedupe.py`(배치)
      (마이그레이션 `20260819_0634_place_match_log_and_match_method_columns.py`).
      완료 기준(병합 내역 추적 가능) — 첫 실행에서 `PLACE_MATCH_LOG` **608행**
      (`merge` 2 + `link` 606), `run_id` 하나로 배치 전체를 조회 가능.
      실행: `docker compose run --rm api python -m app.places.dedupe [--dry-run]`
      - ⚠️ **한 요구사항 안에 성격이 다른 두 작업이 들어 있었다.** "중복 제거"라는 이름과
        달리 **`PLACE` 자체의 중복은 435행 중 2쌍뿐**이고(`content_id`가 이미 UNIQUE라
        F-D3 1번은 구조적으로 0건), 실제 무게는 **P3가 남긴 미매칭 FK 9,867건**에 있었다.
        체크리스트 0장이 예상한 그대로다
      - 📈 **재매칭 결과** — 중심 관광지 `PLACE_HUB` 36→45/100 · `PLACE_RELATION` 중심
        1,088→1,347/1,566(69.5→86.0%) · 연관 559→713/1,566(35.7→45.5%) ·
        `PLACE_THEME` 158→179 · `PLACE_MEDIA` 507→670
      - ⚠️ **실측: TTJ009의 "25% 매칭 상한"은 커버리지 차이만이 아니었다.** 올라간 몫의
        대부분이 **괄호 주석**(`청평사` ↔ `청평사(춘천)`, `보문각/[중식]` ↔ `[백년가게]보문각`)과
        **지역명 접두**(`춘천수변공원` ↔ `춘천시 수변공원`)다 — 즉 **표기 차이인데 수집기가
        정확 일치 하나만 보고 있었다.** 남은 미매칭은 여전히 A1에 없는 장소들이다
      - 🚨 **실측: TTJ010의 "A7은 구조적으로 영원히 NULL"이 틀렸다.** ID 공간이 다른 건
        맞지만 **이름으로는 붙는다** — A1이 고캠핑장을 `contentTypeId=32`(숙박)로 담고 있어
        캠핑장 21곳이 연결됐다(`청평사 국민여가 캠핑장` 등, 좌표 대조 0~232 m).
        "ID가 안 붙는다"에서 "연결할 수 없다"를 도출한 게 오류였다. **A8은 여전히 0**이다
        (장소가 아니라 코스고 좌표도 없다)
      - 🚨 **실측: 좌표는 매칭을 만들면 안 된다 — 기록·거부만 시킨다.** 미매칭 중심 관광지의
        **최근접 `PLACE`가 0.8 m 떨어져 있어도 남남**이었고(`KT&G상상마당/춘천아트센터` →
        `댄싱카페인`), `PLACE` 435행 중 **18행이 좌표가 완전히 같다**(남이섬 한 좌표에
        `남이섬`·`아일래나라운지`·`스윙까페&베이커리`). 반대로 같은 곳인데 **4,060 m**
        떨어진 쌍도 있다(`용화산자연휴양림` ↔ `국립 용화산자연휴양림`) — 좌표를 필수
        조건으로 걸면 참 매칭이 떨어진다. 그래서 5 km 초과 거부 + 로그 기록으로만 쓴다
      - ⚠️ **실측: 부분문자열 포함은 쓸 수 없고 어절 토큰 포함이어야 한다.**
        문자열 포함으로 하면 `김유정역/폐역`(기차역) → `김유정역닭갈비`(음식점)가 125 m
        거리라 좌표로도 못 걸린다. 토큰이면 `김유정역닭갈비`는 통째로 한 토큰이라 걸러진다.
        **게다가 방향에 따라 요구 길이가 다르다** — `PLACE ⊆ 출처`(`짚와이어_남이섬` →
        `남이섬`)는 3자로 충분하지만 `출처 ⊆ PLACE`는 4자를 요구해야 한다
        (3자 허용 시 `닭갈비`·`막국수` 사진이 아무 가게에나 붙는다 — 실측 66건 중 49건)
      - ⚠️ **실측: F-D3의 "필드 충돌은 `last_fetched_at` 최신인 쪽" 규칙은 실효가 없다.**
        같은 배치로 받으면 **마이크로초 차이**다(`08:41:57.045375`/`.045567`) — "최신"이
        아니라 적재 순서라 승자가 사실상 무작위가 된다. **`modified_time` 내림차순 →
        `content_id` 오름차순**으로 정정했다(`functional-spec.md` F-D3 갱신)
      - ⚠️ **병합은 FK를 먼저 옮기고 나서 삭제한다.** `place_id` 계열이 전부
        `ondelete=SET NULL`이라 순서를 반대로 하면 **에러 없이 링크만 조용히 사라진다.**
        실측에서 실제로 `place_theme` 1행이 그 경로였다(`PLACE_MATCH_LOG.detail.repointed_fk`)
      - 흡수된 `content_id`는 `PLACE.merged_from_ids`에 남고 **GIN 인덱스**가 걸려 있다 —
        **TTJ032는 이 컬럼도 함께 봐야 한다.** 안 보면 병합된 ID가 "존재하지 않는 장소"로
        판정돼 실재하는 장소를 거부하게 된다
      - 재실행 안전(2회차 실측: 병합 0 · 신규 연결 0 · 로그 0행). `--dry-run`은 아무것도 쓰지 않는다
- [x] **TTJ014 · 결측값 및 최신성 처리** — `정보없음` / `이용불가` / `수집실패`를 구분한다.
      완료 기준: **확인되지 않은 정보를 AI가 확정값으로 쓰지 않음.** **완료 2026-08-24.**
      - **유형 1(행정구역 개편, `visitor_change_rate` `no_data`) — 35건 → 8건으로 감소.**
        27곳(전남+광주 통합)은 시군구 단위가 유지된 진짜 1:1 리네임이라
        `REGION_LEGACY_CODE`(신규 테이블, `region`·`legacy_ldong_code`·`legacy_name`·`note`)
        + `app/regions/legacy_codes.py`(코드가 아니라 **이름**으로 만든 하드코딩 대응표)로
        매핑했다. 옛 코드로 온 2025-07 원본은 이미 `API_FETCH_LOG.raw_response`에 보존돼
        있어 **공공API를 다시 부르지 않고** `backfill_legacy_visitor.py`로 재반영 —
        1,509→1,590행(27곳×3일), 재계산 후 `visitor_change_rate` `ok` 234→261.
        나머지 화성 분구(1→4)·인천 재획정(3→4) **8곳은 구조적으로 영구 매핑 불가**
        (경계 자체가 바뀌어 옛 값을 나눌 근거가 없음) — `no_data`로 남기되
        `STRUCTURAL_REORG_UNMAPPABLE`로 "아직 안 모임"과 다른 사유 문장을 붙였다.
      - **유형 2(`PLACE` 미수집 지역의 `theme_fit`, `unavailable` 347건) — 그대로 둔다.**
        `PLACE` 수집을 전국으로 넓히는 대신(데모 범위·API 일일 한도 감안 비현실적)
        **테마 화면 노출을 수집 지역(`COLLECT_TARGET_REGIONS`)으로 제한**하는 쪽으로 결정.
        `app/metrics/service.py::is_place_collected()`. `unavailable` 347건은 고쳐야 할
        결측이 아니라 정확한 신호라 값을 안 건드렸다.
      - **유형 3(모니터링 관광지 없는 지역의 집중률, 곡성 등) — 행 자체가 없던 문제를 고쳤다.**
        원래 곡성은 `concentration_30d`·`concentration_risk` 둘 다 **행이 하나도 없었다**
        (`no_data` 상태조차 없음). `collect_concentration.py`가 A3 응답이 비었을 때
        (`resultCode` NO_DATA든, 정상 코드에 빈 배열이든 — 실측으로 둘 다 나옴)
        `no_data` 행(`value=NULL`)을 쓰도록 고쳤다. 재실행 결과 곡성
        `concentration_risk` 0행 → `no_data` 1행, `derive_concentration_risk`가 자동으로
        따라와 대상 지역 1개 → 2개(춘천 `ok` + 곡성 `no_data`).
      - **API 응답 정규화**: `app/metrics/service.py::to_api_metric()` — `status`/`statusLabel`
        (정상/정보없음/이용불가/수집실패)/`value`/`asOf`/`ageDays`/`freshness`/
        `freshnessScore`/`note` 로 통일. `status != "ok"`면 `value`는 항상 `null`(R4).
        **최신성 점수는 이번에 처음 정의**(`requirements.md`엔 요구만 있고 식이 없었다) —
        `ageDays = 오늘 − base_date`(⚠️ `target_date` 아님 — 예측형 지표는 그게 미래라
        음수가 나온다, 실측), `freshnessScore = clamp(1 − ageDays/45, 0, 1)`, 임계값은
        `app/config.py`. 상세 근거·JSON 예시는 `docs/spec/functional-spec.md` F-D3-2.
      - **부수 발견(고치지 않음, 다음 세션 참고)**: `derive_theme_fit`이 `base_date=target_date=오늘`을
        키로 써서, 배치를 다른 날 다시 돌리면 upsert가 아니라 **새 행이 또 쌓인다**
        (실측: 2026-08-20 353행 + 2026-08-24 353행, 총 706행 — 이번 재실행으로 직접 확인).
        `PLACE_THEME`에 날짜 차원이 없어 나온 설계라 TTJ015 때는 안 드러났는데, 스케줄링이
        들어가는 TTJ016에서 반드시 짚어야 한다 — 지금처럼 두면 매일 350여 행씩 무한히 쌓인다.
- [x] **TTJ015 · 파생지표 계산** — 증감률·수요종합·다양성보완도·집중위험도·테마적합도. **완료 2026-08-20.**
      `app/metrics/derive.py`(순수 계산·DB 모름) · `app/metrics/derive_metrics.py`(배치)
      (마이그레이션 `20260820_0600_metric_snapshot_fetch_log_nullable.py`).
      완료 기준(모든 파생지표에 산출 근거 표시) — `METRIC_SNAPSHOT.formula`에 **값이 대입된
      식 문자열**을 전 행에 저장. 첫 실행 **1,135행**(`ok` 753 · `no_data` 35 · `unavailable` 347).
      실행: `docker compose run --rm api python -m app.metrics.derive_metrics [--dry-run]`
      - 🚨 **F-D4 계산식 3개가 실측과 어긋나 정정했다** (`functional-spec.md` F-D4 갱신)
        1. **`concentration_risk`의 분모 "과거 90일 평균"은 만들 데이터가 없다.**
           A3는 기간 파라미터가 없고 응답이 **호출한 날부터 앞으로 27~30일**뿐이다
           (`API_FETCH_LOG` 원본 실측 — `baseYmd` 최솟값 = 호출일). TTJ016으로 매일 모아도
           쌓이는 건 "과거의 관측치"가 아니라 **"과거에 했던 예측"**이고 90일을 채우는 데
           90일이 걸린다 → 공모전 일정 안에선 영구 `no_data`, F-O1 가중치 0.15가 통째로 죽는다.
           **같은 예측창의 평균**을 기준선으로 바꿨다(의미·임계값 1.3은 유지, 어느 기준선을
           썼는지 `formula`에 명기). 춘천 실측 `max 69.16 / 평균 43.09 = 1.605배`
        2. **`diversity_gap`은 문서 안에서 서로 모순이었다** — 식은 `norm − norm`(0~100 스케일)
           인데 범위는 `−1~1`. 범위 쪽을 살려 `/100`을 넣었다
        3. **"커버리지 보정"이 정의돼 있지 않았다.** 분자(`PLACE_THEME` 3,626행, 테마 API라
           전국)와 분모(`PLACE` 433행, 데모 2개 지역)가 **다른 모집단**이고 테마행
           **3,447행이 `place_id IS NULL`**(TTJ013 재매칭 후에도)이다 — 실재하지만 `PLACE`에
           없는 장소들. **그 장소들을 분모에 더하는 것**으로 정의했다(분자 ⊆ 분모라 0~1 보장).
           보정 없이 나누면 춘천 `반려동물`이 75/336인데 그중 53곳은 애초에 분모에 없다
      - ⚠️ **`metric_snapshot.fetch_log_id`를 nullable로 풀었다.** 파생은 공공API를 안 부르니
        가리킬 수집 이력이 없다. `NOT NULL`을 유지하려면 아무 로그나 붙이거나 가짜 로그를
        만들어야 하는데 둘 다 "이 값이 저 호출에서 나왔다"는 거짓말이 DB에 남는다 —
        파생의 출처는 `formula`가 대신한다
      - ⚠️ **`theme_fit`만 `metric_type`이 `theme_fit:{테마명}`이다.** 이 테이블엔 테마 차원이
        없는데 F-O2가 "테마별 상위 3개"를 요구한다. `PLACE_THEME.theme`가 varchar(10)이라
        접두어를 붙여도 varchar(32)에 들어간다. 조회는 `metric_type LIKE 'theme_fit:%'`
      - ⚠️ **`--dry-run`에서만 통과하고 실행에서 터지는 함정이 있었다.**
        `ApiFetchLog`를 import 하지 않으면 flush 시점에 `NoReferencedTableError`가 난다
        (메타데이터에 FK 대상 테이블이 없으면 SQLAlchemy가 INSERT 순서를 못 정한다).
        `--dry-run`은 flush를 안 해서 조용히 성공한다 — 배치를 새로 만들 때 재발 주의
      - **계산 실패도 행으로 남긴다**(`status` + 사유를 담은 `formula`). 행이 없으면 화면이
        "지표 없는 지역"과 "아직 계산 안 한 지역"을 구분 못 한다 → **TTJ014의 입력이 된다**
      - 재실행 안전(upsert, 유니크 키 그대로). 공공API를 한 번도 부르지 않아 호출 한도와 무관
      - ⚠️ **A2 2025-07 데이터 3일치를 추가 수집했다**(증감률 검증용, 실호출 3콜).
        그 과정에서 **행정구역 개편이 전년 비교를 끊는다**는 걸 발견 — 0장 ⚠️ 항목 참고
- [x] **TTJ016 · 수집 작업 스케줄링** — 갱신 주기별 배치, 실패 시 재시도, 마지막 성공 시각 기록.
      **완료 2026-08-24 — P4 전체 완료.** `app/jobs/{models,collect}.py`(마이그레이션
      `20260824_0900_job_run_table.py`, `JOB_RUN` 테이블). 진입점
      `python -m app.jobs.collect`(`deployment-spec.md` 7-1 cron 목표 형태 그대로).
      착수 전 최우선 과제였던 `derive_theme_fit` 중복 누적 버그부터 고쳤다(위 116행
      "미해결로 남은 것" 참고 — 706행이 353행으로 정리됨).
      완료 기준("실패 건을 로그에서 확인 가능") 충족 근거: `JOB_RUN.status='failed'`로 조회
      가능(쿼리는 `functional-spec.md` F-D5). **실제 배치 대상 지역(`51110`·`12720`)으로
      전량 실행 검증** — 7개 job(`collect_concentration`·`collect_visitor`·`collect_demand`·
      `collect_places`·`collect_themes`·`collect_media`·`derive_metrics`) 전부 `success`,
      총 소요 약 52초. 이어서 재시도/한도초과/영구실패 3가지 실패 시나리오를 목(mock)
      함수로 주입해 재시도 횟수·즉시실패·최종실패가 설계대로 동작함을 확인, 주기 게이팅
      (일간/주간/월간)도 가짜 `JOB_RUN` 행으로 검증. 이어 같은 날 두 번째로 실제 재실행 —
      `daily` 셋만 다시 돌고 `monthly`·`weekly` 넷은 전부 건너뛰는 것까지 실측 확인.
      상세 설계·주기표·실측 근거는 `functional-spec.md` F-D5, 테이블 정의는
      `data-model.md` JOB_RUN 절. 이 실행으로 `collect_visitor`의 마지막 확보일이
      2026-07-15 안팎→**2026-07-25**로 전진(2026-07-26 이후는 여전히 `no_data`, 약 1개월
      지연 재현), `visitor_change_rate` `no_data`는 여전히 8(구조적 영구 결측만 남음,
      TTJ014 수치 그대로 유지 확인)

### P5 · 선제형 기획 API

"사용자가 요청하기 전에 시스템이 먼저 기회를 찾아 보여주는" 쪽 기능이다.

- [x] **TTJ017 · 지역 현황 대시보드** — `GET /api/trends`. 지표마다 **기준일과 출처 표시**. 완료 기준: 지역을 바꾸면 전 지표가 함께 갱신.
      **완료 2026-08-24.** `app/trends/{router,service,schema}.py` + `main.py` 등록 (신규 파일, 마이그레이션 없음
      — 새 테이블 없이 기존 `MetricSnapshot`만 읽는다). 요청대로 `app/metrics/service.py::to_api_metric()`(TTJ014)을
      그대로 재사용했다 — 안 맞는 부분이 없어 고칠 것이 없었다. 이 라우터가 새로 짠 로직은 "4개 파생지표
      (`visitor_change_rate`·`demand_score`·`diversity_gap`·`concentration_risk`) 중 지역별로 **가장 최근 계산된 행 하나씩
      골라 `to_api_metric()`에 넘기는 것**뿐이다.
      - ⚠️ **"최근"의 정렬 기준은 `target_date`가 아니라 `base_date`다.** `concentration_risk`는 예측형이라 매일
        재계산될 때마다 `target_date`(예측창 마지막 날)가 미래로 계속 밀린다 — "방금 계산됐는가"를 물으려면
        계산 시점인 `base_date`로 정렬해야 한다(실측: 춘천 `51110`에 `base_date=2026-08-18`와 `2026-08-24` 두 행이
        같이 있었고, `base_date desc`로 골라야 `2026-08-24`/`value=1.5657`이 나온다 — `target_date`로만 정렬했으면
        두 행의 `target_date`가 같아서(둘 다 `2026-09-13`) 어느 쪽이 뽑힐지 정렬이 보장 못 했을 것).
      - 지역코드가 `REGION`에 없으면 `404 NOT_FOUND` — `no_data` 4개로 조용히 응답하면 "이 지역은 데이터가
        없다"와 "지역코드 자체가 틀렸다"를 프론트가 구분 못 한다. 쿼리파라미터 누락은 `400 VALIDATION_FAILED`
        (`field: "regionCode"`, 기존 `exceptions.py` 핸들러가 그대로 처리 — 새로 만들 것 없음).
      - **실행 중인 로컬 DB(`docker compose up -d db`, 기존 `tteuljido_pgdata` 볼륨)에 대고 실제 검증했다** —
        춘천(`51110`): `visitorTrend` `stale`/10.16%, `concentrationRisk` `fresh`/1.5657. 종로구(`11110`, A3
        미수집 지역)는 `visitorTrend`·`demandScore`·`diversityGap`은 `ok`인데 `concentrationRisk`만 `no_data`로
        조용히 갈리는 것도 확인 — api-contract.md 예시와 동일 shape. `FastAPI TestClient` + `get_active_user`
        오버라이드로 HTTP 계층(쿼리 alias `regionCode`, 에러 봉투, `response_model` 검증)까지 200/404/400
        3가지 다 실측
      - `org_id` 격리 없음 — `METRIC_SNAPSHOT`도 `REGION`처럼 회사 소유가 아니라 전 회사 공용 데이터
        (`regions/router.py`와 동일 판단)
- [x] **TTJ018 · 비교 지역 분석** — `GET /api/trends/compare`, 최대 3개. 정규화 방식을 도움말로 제공
      **완료 2026-08-24.** `app/trends/service.py::compare_regions()` — 예견된 구조 그대로였다: `get_trends()`를
      지역별 반복 호출 + `derive.minmax_norm()`으로 지표별 `normalized`(0~100) 필드를 얹는다. 새 테이블·마이그레이션
      없음. `regionCodes`는 쉼표구분 단일 쿼리파라미터(`?regionCodes=51110,12720,11140`), 1~3개(0개·4개 이상은
      `400 VALIDATION_FAILED field:regionCodes`), 지역코드 하나라도 없으면 `get_trends()`가 그대로 `404`를 던진다
      (TTJ017과 동일 판단 재사용).
      - **"정규화 방식을 도움말로 제공" 완료 기준**을 응답 필드 `normalizationNote`(정규화 방식 설명)·
        `comparisonBasis`(비교 기준 설명)·`normalizationRanges`(지표별 전국 표본수·최솟값·최댓값, 도움말의 근거
        데이터)로 충족했다 — 이게 있어야 아래 붕괴 현상이 "버그"가 아니라 "이해 가능한 정보"로 화면에 뜬다.
      - ⚠️ **실측으로 min-max 붕괴가 비교 화면에서 그대로 재현됐다 — TTJ019 결정에 쓸 근거 추가.** 중위권
        3개 지역(청주 청원구 `43114` 14.36 / 담양군 `12710` 14.33 / 오산시 `41370` 14.29, 셋 다 전국 `demand_score`
        중앙값 14.35 부근)을 비교하면 `normalized` 값이 **14.06 / 14.03 / 13.98**로 나온다 — 막대그래프로 그리면
        세 지역이 사실상 한 줄로 겹친다. 세 지역은 실제로는 서로 다른 지역인데 비교 화면이 "차이가 없다"고
        보여주는 셈 — TTJ017 때 확인한 "중앙값 14.35" 문제가 **정적 조회 화면(단일 지역)에선 안 보이던 형태로
        비교 화면(다지역 대조)에서 새로 드러난 것**이다(같은 원인, 다른 증상: 단일 화면은 "이 지역 낮다"만
        보이지만 비교 화면은 "다른데 똑같아 보인다"가 보인다).
      - ⚠️ **같은 원인(A15 극단 이상치)이 `diversity_gap`에서도 반대쪽 끝에서 같은 방식으로 재현됨(신규 발견,
        F-D4 각주엔 없던 관찰).** 위 세 지역의 `diversity_gap` 원본은 각각 `+0.0012`/`+0.0312`/`+0.0010`으로
        전국 중앙값(`0.00`) 근처에 몰려 있는데, `normalized`는 **94.95 / 97.95 / 94.93**로 역시 거의 겹친다 —
        원인은 전국 범위(`-0.9483~0.0517`)가 서울 중구 등 극단 이상치 하나(`-0.9483`)에 끌려가 있어, "평범한"
        값들이 전부 범위 상단(0에 가까운 쪽)에 뭉치기 때문이다. **min-max 붕괴는 분포 하단만이 아니라 이상치가
        끄는 반대쪽 끝에서도 대칭적으로 일어난다** — TTJ019가 대체 정규화를 고를 때 "낮은 쪽만 손보면 된다"고
        가정하면 안 된다.
      - ⚠️ **`concentration_risk`는 다른 종류의 문제 — 전국 표본이 1곳뿐이다(신규 발견).** A3가
        `COLLECT_TARGET_REGIONS`(현재 춘천 1곳)만 수집해서(TTJ008), `_national_range()`가 찾는 "전국 `ok`
        스냅샷"이 1건뿐이다. `minmax_norm()`은 `hi<=lo`일 때 50.0을 반환하는 기존 규칙대로 동작해 **모든
        `concentration_risk normalized`가 값과 무관하게 50.0으로 나온다** — 이건 "보통"이 아니라 "비교 기준
        자체가 없다"는 뜻이라 `normalizationRanges[].nationalCount`로 그대로 노출했다(`nationalCount:1`이면
        `normalized`를 믿지 말라는 신호). A3 수집 대상 지역을 넓히지 않는 한 이 지표는 비교 화면에서 항상
        이렇다 — **TTJ019가 F-O1 가중합산에 `concentration_risk`를 쓸 때도 같은 제약이 적용된다.**
      - `FastAPI TestClient` + `get_active_user`/`get_db` 오버라이드로 HTTP 계층까지 실측: 3개 지역 정상 비교
        `200`, 4개 지역 `400`(`field:regionCodes`), `regionCodes` 누락 `400`(FastAPI 자체 검증 핸들러가 처리,
        새 코드 불필요), 존재하지 않는 코드 `404 NOT_FOUND`.
      - 전국 분포(`_national_range()`)는 **매 요청마다 SQL로 재계산**한다(캐시 없음) — `metric_snapshot`이
        지역당 4종 × 269개뿐이라 윈도우함수 쿼리 4개가 요청당 수십 ms 수준(실측 체감상 무시 가능). 지표·지역
        수가 지금보다 훨씬 커지면 재검토 대상.
- [x] **TTJ019 · 기회 시그널 산출** (2026-08-27) — 임계치·가중치는 설정값으로. 완료 기준: **같은 입력에는 항상 같은 점수와 설명**(재현성) ✅
      **구현**: `app/opportunities/scoring.py`(F-O1 점수식 — DB 비의존 순수 함수) +
      `app/opportunities/service.py`(`MetricSnapshot` 조회 → `scoring.py` 호출). 가중치·임계치는
      전부 `app/config.py`(`OPPORTUNITY_WEIGHT_VISITOR`/`_DEMAND`/`_DIVERSITY`/`_CONCENTRATION`,
      `OPPORTUNITY_SCORE_THRESHOLD`) — 하드코딩 없음. `norm()`은 `app/metrics/derive.py::
      percentile_rank()`를 그대로 재사용(TTJ018 비교 화면과 같은 정규화, F-D4 원칙 유지) —
      이 재사용을 위해 `trends/service.py`의 `_latest_snapshot()`·`_national_values()`를
      `app/metrics/service.py::latest_snapshot()`·`national_values()`로 옮기고 `trends/`가
      그걸 가져다 쓰게 리팩터링했다(trends·opportunities 공용화, 동작은 변경 없음 — 리팩터링
      후 `/api/trends`·`/api/trends/compare` 재검증 완료).

      **결정 1 — `concentration_risk`는 조건부 제외.** TTJ018이 예고한 대로 이번에 결정했다:
      계산 가능하면(전국 표본 ≥2) 가중합에 포함, 아니면 그 성분만 빼고 나머지 가중치를
      1.0으로 재정규화한다(`derive.demand_score()`의 하위 그룹 재정규화와 같은 패턴) —
      "그대로 반영"(0으로 위장)도 "완전 제외"(A3 수집 범위가 넓어져도 코드를 다시 고쳐야
      함)도 아닌 자기 치유형 선택. **필수 3개(`visitor_change_rate`·`demand_score`·
      `diversity_gap`)에는 적용 안 함** — 결측이면 점수 자체를 만들지 않는다(F-O1 원문
      "0점 처리 아님"). 상세 근거는 `app/opportunities/scoring.py` 모듈 docstring.

      **결정 2 — "결측" 판정은 `fetch_failed` 문자열이 아니라 `status != "ok"` 전체.**
      F-O1 원문의 "`fetch_failed`면 카드를 만들지 않는다"는 실측 결과 이 네 파생지표
      계층에서 **결코 관측되지 않는 조건**이었다(`fetch_failed`는 원본 수집 실패에만
      나오고, 파생 계산은 `no_data`/`unavailable`로만 남는다) — `no_data`·`unavailable`·
      `fetch_failed` 셋 다 "결측"으로 묶어 처리(`metrics/service.py::to_api_metric()`이
      이미 세운 원칙과 동일).

      **실측 검증(로컬 DB `tteuljido_pgdata`, `scripts/opportunity_score_smoke.py`, 전국
      269개 지역)**: 재현성(전 지역 점수 2회 계산 완전 일치) ✅, 임계치 경계값(59/60/61 →
      False/True/True, `>=` 정확 동작) ✅. **`concentration_risk`는 269곳 전부에서 제외됨**
      (전국 표본 1곳 — TTJ018 예측 재현). 춘천은 `concentration_risk` 자체는 `ok`(값
      1.5657)인데도 제외됐다 — "지표 결측"이 아니라 "전국 표본 부족"이 사유로 구분되어
      기록됨(`score_inputs.excluded`). 269곳 중 **248곳 `ok` / 21곳 `no_data`**(대부분
      인천 재획정 등 TTJ014가 이미 기록한 구조적 결측), **74곳이 임계치(60) 이상**. 최고점
      태안군(`44825`, 84.43). 상세는 `functional-spec.md` F-O1 "구현 정정" 절.
- [x] **TTJ020 · 상품 테마 후보 추론** (2026-08-27) — LLM에는 검색된 테마 근거만 전달. 완료 기준: 모든 테마에 근거 장소가 1곳 이상 ✅
      **구현**: `app/opportunities/themes.py`(F-O2 순수 함수 + LLM 프롬프트 조립, DB 비의존) +
      `app/opportunities/service.py`(TTJ020 확장분 — `PLACE_THEME` 집계·근거 조회·LLM 호출을 감쌈).
      1~3단계(집계·최소장소수 필터·상위 3개 선정)는 이미 저장된 `theme_fit:{테마}` 스냅샷(TTJ015)을
      정렬하는 결정적 로직이라 새로 판단할 게 없었다 — 새로 짠 건 4단계(LLM 근거 전달·검증)뿐.
      `THEME_MIN_PLACES`(3)·`THEME_CANDIDATE_LIMIT`(3, 신설)·`THEME_EVIDENCE_LIMIT`(15, 신설,
      프롬프트에 넣을 테마당 근거 상한)는 전부 `config.py` — 하드코딩 없음.

      **지역 게이팅**: `metrics/service.py::is_place_collected()`를 그대로 재사용 —
      `api-contract.md`가 이미 "테마 화면은 PLACE 수집 대상(춘천·곡성)으로 제한"이라고
      명시해 둔 정책(TTJ014)을 새로 정하지 않고 그대로 따랐다. `PLACE` 미수집 지역은
      `theme_fit`이 항상 `unavailable`이라 순위를 매길 수 없다.

      **LLM 근거 검증**: `usedPlaceNames`의 JSON Schema를 `enum: [evidence 이름 목록]`으로
      만들어 **스키마 자체가 evidence 밖 이름을 낼 수 없게** 구조적으로 막았다 — 자유
      문자열을 받은 뒤 사후 검증하는 것보다 강한 방어다. `parse_theme_pitch_result()`의
      후처리 필터(evidence 밖 이름 제거)는 그 위에 얹는 방어 한 겹(느슨한 스키마 해석·
      폴백 경로 대비). **한계**: `pitch` 자유 텍스트 문장 안에 근거 밖 장소명이 섞이는
      것은 이 방어선 밖 — 문장 단위 전수 대조(F-Q1)는 TTJ058 몫이라 새로 만들지 않았다.

      **재현성 경계**: TTJ019(F-O1)의 "같은 입력엔 항상 같은 점수"와 달리, 이 도메인은
      결정적 부분(테마·순위·근거 장소 목록, `select_theme_candidates()`)과 비결정 부분
      (`pitch` LLM 텍스트)이 분리돼 있다 — **완료 기준("근거 장소 1곳 이상")은 전자만으로
      이미 충족**되고 LLM 성패와 무관하다(`themes.py` 모듈 docstring "결정 5"). 이 경계
      구분 자체가 재현성 요구를 결정적 계산에만 거는 TTJ019 전례를 따른 것.

      **실측 검증**(로컬 DB `tteuljido_pgdata`, `scripts/theme_candidate_smoke.py`,
      `PLACE` 수집 대상 2곳): 완료 기준 충족 확인(춘천 3후보·곡성 2후보, 전부 근거
      ≥1곳 — 실제로는 `THEME_MIN_PLACES` 이상), 지역 게이팅 확인(종로구 `11110`
      gated=True), 결정적 부분 재현성 확인(두 지역 모두 두 번 계산 결과 완전 일치).
      **곡성은 반려동물·웰니스·걷기 3개 테마가 `PLACE_THEME`에 행 자체가 0건**이라
      애초에 계산 대상이 되지 못함을 이번에 처음 확인(걷기 0건만 기존 문서에 있었음,
      `test-plan.md` 9-3장) — 곡성 F-O2 후보는 구조적으로 최대 2개까지만 나온다.
      춘천 웰니스는 검증 장소 3곳(`THEME_MIN_PLACES` 경계값과 정확히 같음)으로 후보
      자격은 얻지만 `theme_fit=0.0089`(최하위)라 상위 3개 밖으로 밀림 — "탈락"과
      "애초에 대상 아님"이 다른 사유로 구분됨을 확인.

      **LLM 호출**: mock 프로바이더로 근거 필터링 로직 결정적 검증 완료(3개 테마 전부
      `status="ok"`, `dropped_place_names=[]` — `enum` 스키마 제약 예측 그대로). 실키
      (`LLM_PROVIDER=gemini`)로도 여러 차례 호출했고 **최소 1건은 완전히 성공**했다
      (춘천 무장애 — `status="ok"`, `stop_reason="complete"`, `pitch`="춘천시는 남이섬,
      소양강댐, 구곡폭포 등 다양한 자연 및 관광 자원을 보유하고 있어 무장애 여행
      코스로 연계하기에 적합합니다...", `used_place_names=["남이섬","소양강댐",
      "구곡폭포"]` — 전부 evidence 목록에 실제로 있는 이름, `dropped_place_names=[]`)
      — 프롬프트 조립→스키마 강제→파싱→근거 필터링 파이프라인 전체가 실키로도 의도한
      대로 동작함을 실증했다. 나머지 다수 호출은 `status="llm_failed"`로 끝났는데,
      `--region` 상세 로그로 원인을 셋으로 구체화했다: ① `stop_reason="max_tokens"`
      1건(`THEME_PITCH_MAX_OUTPUT_TOKENS`=400이 부족했을 가능성), ② 무료 티어 `429
      quota exceeded`(분당 20건 한도) 다수, ③ `401` 인증 오류 1건. **②가 유독 많이 뜬
      건 이 모듈 설계 문제가 아니라 이번 세션 운영상 우연**이었다 — 절전으로 끊긴 이전
      시도의 좀비 프로세스 2개가 같은 API 키로 이 실행과 동시에 계속 호출하고 있었던
      게 원인으로 보인다(무료 티어 분당 한도를 여러 프로세스가 나눠 쓰면 정상 순차
      호출로도 쉽게 소진). `parse_theme_pitch_result()`는 설계한 대로 `stop_reason !=
      "complete"`를 전부 `status="llm_failed"`로 정확히 분류했다 — 성공·실패 모두 이
      모듈이 의도대로 동작한 결과다. TTJ020이 `shared/llm/`(2026-08-18 완성)을 도메인
      코드에서 실사용하는 첫 사례이고,
      `gemini_provider.py`에 명시적 타임아웃이 없다는 것도 이번에 처음 드러났다(좀비
      프로세스가 무기한 대기했던 게 그 증거, TTJ019는 LLM을 안 써서 안 겪음) — 이
      세션에서는 고치지 않았다(공용 모듈 영향 범위가 이 작업 밖으로 번짐). 다음에
      LLM을 실사용하는 세션(TTJ037 등)이 실키로 넘어갈 때 ① `gemini_provider.py`
      타임아웃 추가, ② `THEME_PITCH_MAX_OUTPUT_TOKENS` 상향(예: 800), ③ 동시에 같은
      키로 여러 프로세스를 돌리지 않는 운영 규칙을 함께 검토할 것.
      상세는 `functional-spec.md` F-O2 "구현 정정" 절, `scripts/theme_candidate_smoke.py`.
- [x] **TTJ021 · 방문 분산 기회 감지** — `PLACE_RELATION` 활용. 완료 기준: 분산 제안에 중심·연관 관계 표시.
      **완료 2026-08-27.** `app/opportunities/distribution.py`(순수, F-O3 1~3단계 선정)·
      `service.py::get_dispersion_opportunities()`(1지역 조회). LLM 미사용(F-O3는 전부
      정렬·필터, 자유 텍스트 생성이 없음). 실측(로컬 DB, 춘천·곡성, `scripts/
      dispersion_opportunity_smoke.py`): 재현성·게이팅 확인 — 춘천(`concentration_risk
      =1.5657 ≥ 1.3`) 통과, 곡성(`concentration_risk` no_data) `gated=True`. 춘천은
      `PLACE_HUB`∩`PLACE_RELATION` 중심 25곳 전부가 분산 후보(중심·연관 장소명·rank·
      관계유형)를 1건 이상 반환, 완료 기준(중심·연관 관계 표시) 충족.
      - ⚠️ **F-O3 원문 1·3단계는 장소 단위 집중률을 전제하지만 우리 데이터엔 없다** —
        `concentration_risk`는 지역 단위로만 저장되고(TTJ008), A3 원본조차 관광지
        식별자가 이름뿐이라 A4·A5(Tmap 코드)와 조인할 방법이 없다. **1단계는 지역
        단위 절대값 게이팅**(`concentration_risk >= 1.3`, 백분위 아님 — F-O1이 겪은
        "전국 표본 부족" 문제가 애초에 없다)으로, **3단계 "median 이하"는 "연관 장소가
        `PLACE_HUB`에 이미 올라 있지 않음"**(대체 신호, 완전한 대체 아님)으로 바꿨다.
        상세 근거·한계는 `functional-spec.md` F-O3 "구현 정정" 절.
      - ⚠️ **"중심 관광지"는 `PLACE_HUB`가 아니라 `PLACE_RELATION.center`로 잡았다** —
        완료 기준이 "`PLACE_RELATION` 활용"이라고 명시했고, `PLACE_HUB`만 쓰면 TTJ009가
        이미 잡아 둔 함정(곡성군 `PLACE_HUB` 0건)이 재현된다. `PLACE_HUB`가 있으면
        교집합으로 좁히고(춘천 25곳), 0건인 지역만 `PLACE_RELATION` 전체로 폴백한다.
      - ✅ **`hub_tats_cd`(A4)와 `center_tats_cd`(A5)는 명칭 매칭이 필요 없다** — 실측
        (로컬 DB 직접 JOIN)으로 확인, 같은 Tmap POI 코드 공간이라 원본 코드로 바로
        교집합(춘천 25곳, `data-model.md` 기존 값과 일치) — A1↔A4/A5의 25% 매칭 상한이
        여기엔 적용 안 됨. **`place_id`(A1) 매칭 여부는 이 기능을 막지 않는다** — 관계
        자체가 A5 원본 필드(`center_tats_cd`·`related_tats_cd`·이름)만으로 성립한다.
      - ⚠️ **부수 발견: 연관 장소 "카페감자밭"이 춘천 25개 중심 중 20곳의 후보에
        공통 등장한다**(`PLACE_HUB`엔 없어 대체 신호로 걸러지지 않음) — "median 이하"
        대체 신호의 한계가 실측으로 드러난 사례. 카드 생성(TTJ022)이 여러 중심에 반복
        등장하는 연관 장소를 어떻게 다룰지는 정하지 않고 다음 세션에 남김.
      - ⚠️ **`PLACE_HUB.base_ym`이 아직 전 지역 `202607` 한 달치뿐**이라(TTJ009 이후
        재수집 없음) 그 스키마 주석에 적혀 있던 "순위 변동이 TTJ021 입력"은 이번엔 쓸
        수 없었다 — 2개월치가 쌓이면(TTJ016 월간 스케줄) 재검토 가능.
      - `GET /api/opportunities` 미노출은 TTJ019·020과 동일(TTJ023 몫). **F-O3는 지역
        단위로만 게이팅되고 TTJ019의 `compute_all_scores()` 같은 "전 지역 일괄" 진입점이
        아직 없다** — 필요해지면 TTJ022가 같은 패턴으로 추가.
- [x] **TTJ022 · 기회 카드 생성** (2026-08-28) — `OPPORTUNITY_CARD`, `OPPORTUNITY_PLACE`. 카드 설명이 근거 데이터 범위를 벗어나지 않을 것 ✅
      **구현**: `app/opportunities/models.py`(신규 테이블 2개, 마이그레이션
      `20260828_0200_opportunity_card_and_place_tables.py`) + `cards.py`(F-O4 조립 —
      DB 비의존 순수 함수) + `service.py::generate_cards()`(F-O1 게이트 판정→F-O2·F-O3
      호출→`cards.py` 조립→`dedup_key` upsert+스테일 삭제).

      **판단 1 — TTJ019·020·021을 어떻게 합칠지(체크리스트가 미리 남긴 질문).** F-O1
      원문 "카드 생성 임계치: score ≥ 60"을 문(門)으로 해석했다 — 전 지역 F-O1 점수를
      먼저 계산해 `status=="ok" and above_threshold`인 지역에서만 F-O2·F-O3를 호출해
      카드를 채운다. F-O2·F-O3는 TTJ020·021이 이미 F-O1과 독립적으로 계산하도록 설계해
      뒀으므로 새 결합 로직이 필요 없었다 — F-O1은 게이트, F-O2·F-O3는 그 문을 연 뒤의
      내용물. 카드 종류(`product_format`)는 `PROPOSAL_CANDIDATE.type`의 기존 값을 재사용
      (`체류시간 연장형`=F-O2, `방문 분산형`=F-O3, `theme`은 F-O3 카드만 `NULL`).

      **판단 2 — `OPPORTUNITY_PLACE.role`은 F-O2 카드도 `중심 관광지`/`연관 관광지`
      두 값만 쓴다.** `screen-design.md` S2 목업이 테마 카드에도 "남이섬(중심) 외
      2곳"처럼 중심/연관 구분을 요구해서 — F-O2 근거 장소는 원래 평평한 목록인데,
      그 지역 `PLACE_HUB` 매칭 여부(F-O3가 이미 검증해 둔 신호)로 나눴다. 매칭이
      하나도 없으면 첫 장소를 중심으로 대체(`score_inputs.theme.centerBasis`에 투명하게
      기록).

      **판단 3 — F-O3 카드는 지역당 1장, 중심 상한(`OPPORTUNITY_DISPERSION_HUBS_PER_CARD`,
      10)만.** `dedup_key` 공식에 중심 구분이 없어서(F-O4 원문 그대로) 중심이 25곳까지
      나오는 지역(춘천)도 카드 1장이어야 한다 — `hub_rank` 있는 것부터 상한만큼만 담고
      나머지는 `reason`에 총량으로만 언급.

      **판단 4 — TTJ021이 남긴 반복 등장 연관 장소 문제를 여기서 결정했다.** "카페감자밭"이
      춘천 25개 중심 중 20곳에 공통 등장하는 문제(TTJ021 부수 발견) — 같은 장소가 여러
      중심에 걸쳐 나오면 병합하고 가장 좋은 `rank`만 남긴다(`cards.py::_dedupe_related()`).
      실측: 춘천 분산 카드 근거 장소가 병합 전 60행(연관 50, 중복 포함)→병합 후 34행
      (서로 다른 연관 24)으로 줄었다.

      **판단 5 — `reason`은 전부 규칙 기반, F-O2의 LLM `pitch`를 인용하지 않는다.**
      F-Q1(문장 내부 환각 검증)이 아직 없어(TTJ058 몫) `pitch`를 `reason`에 섞으면
      "근거 범위를 벗어나지 않을 것"을 지금 증명할 방법이 없다 — `pitch`/`pitch_status`
      컬럼으로 별도 보존만 한다. **실측이 이 분리의 실효성을 증명했다**: 실키
      (`LLM_PROVIDER=gemini`)로 카드 생성을 돌렸더니 무료 티어 분당 한도(`limit: 5`)에
      막혀 테마 3건 전부 `pitch_status="llm_failed"`(429/500)로 끝났는데도 카드 4장이
      전부 정상 생성되고 `reason`은 여전히 근거 범위 안이었다.

      **스키마 확장(정본 대비)**: `OPPORTUNITY_CARD`에 `pitch`/`pitch_status`,
      `OPPORTUNITY_PLACE`에 `place_name`/`source_api`/`rank` 추가 — 근거는
      `data-model.md` 해당 절(요지: `place_id` 매칭 상한이 최대 75%까지 낮다는 게
      TTJ009·013으로 이미 실측돼 있어 NOT NULL로는 근거 대부분이 사라진다).

      **캐시 정책 실동작 확인**: `generate_cards()`는 매 실행마다 전 지역을 다시
      계산해 `dedup_key`로 upsert하고, 이번 실행에서 재생성되지 않은 기존 카드는
      삭제한다 — 실측(`OPPORTUNITY_SCORE_THRESHOLD`를 999로 임시 상향해 전 지역
      게이트를 닫으면 기존 카드 4장이 전부 `deleted_stale`로 삭제됨) 확인. F-O4
      "±10 재알림" 판정(`cards.score_delta_triggers_renotify()`)도 구현했지만
      `NOTIFICATION` 테이블(TTJ025)이 없어 알림 행은 안 만든다 — `CardUpsertResult.
      renotify`로 결과만 남겨 TTJ025가 그대로 읽게 했다.

      **실측 검증(2026-08-28, 로컬 DB `tteuljido_pgdata`, `scripts/opportunity_card_smoke.py`)**:
      F-O1 게이트 확인 — 춘천(`51110`, score 62.43≥60) 카드 4장(테마 3+분산 1), 곡성
      (`12720`, score 58.7<60) 카드 **0장**(F-O2 후보가 이미 계산돼 있어도 게이트
      탈락이면 카드가 안 생긴다 — `screen-design.md` S2의 "기회 카드 0건" 빈 상태를
      실제로 시연 가능한 지역이 됨). 완료 기준(reason 숫자 전수가 score_inputs — 문자열
      리프 포함 — 안에서만 나오는지 자동 대조) 카드 4장 전부 통과. 재현성(두 번 연속
      실행, 카드 내용 완전 일치, 2차는 전부 `updated`) 확인. 재알림 판정 경계값
      (9.99/10.0/10.01, 신규 카드는 항상 `True`) 확인. `role` 두 값만 사용·분산 카드
      중심 상한 준수·`place_id NULL` 허용(A7·A8류 미매칭 포함, 곡성 캠핑 카드는 15곳
      전부 미매칭) 확인. 스테일 카드 삭제 확인. **실키 LLM 실패(전량 429/500)에도
      카드 생성이 막히지 않음을 확인**(위 판단 5). `OPPORTUNITY_PLACE` 고아 행 0건
      (`ON DELETE CASCADE` 정상 동작) 확인. 마이그레이션 적용 후 테이블 18개(기존
      16개 + 이번 2개) 확인.

      상세는 `functional-spec.md` F-O4 "구현 정정" 절, `data-model.md`
      `OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE` 절.
- [x] **TTJ023 · 기회 카드 목록 및 필터** (2026-08-28) — `GET /api/opportunities`. 필터 초기화·정렬 제공 ✅
      **구현**: `app/opportunities/{router,service,schema}.py`(전에 빈 파일이었던 것을 채움) +
      `main.py`에 등록. `trends/router.py`(TTJ017)와 동일 패턴 — 로그인만 확인, `org_id`
      격리 없음, **읽기 전용**(TTJ022가 채운 `OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE`를 조회·
      필터·정렬만 함, 재계산 없음).

      **판단 1 — `regionCode`는 지역 1곳을 조회하는 경로 파라미터가 아니라 목록 필터 중
      하나다, 그래서 없는 지역코드도 404가 아니라 빈 배열이다.** 지시사항이 미리 경고해 둔
      부분 — `trends`의 "지역코드 없으면 404"(TTJ017)는 지역 1곳을 **단수 리소스로 조회**
      하는 엔드포인트라 잘못된 코드와 "그 지역은 데이터 없음"을 구분해야 했지만, 여기는
      처음부터 **목록을 필터링**하는 엔드포인트라 `regionCode`가 `theme`/`format`/`minScore`
      와 같은 층위다. 실측(로컬 DB): F-O1 게이트 미달 지역(곡성 `12720`, score 58.7<60)과
      `REGION`에 아예 없는 코드(`99999`) 둘 다 `200 {"cards": []}` — API 계약상 두 경우가
      구분되지 않는다. 이게 `screen-design.md` S2가 이미 준비해 둔 "기회 카드 0건" 빈
      상태이고, 곡성이 그 상태를 실제로 시연하는 지역이 된다(TTJ022가 이미 확인해 둔 것을
      HTTP 계층에서 재확인).

      **판단 2 — `sortBy` 쿼리 파라미터를 새로 추가했다**(`api-contract.md` 정본 예시엔
      없던 것). 완료 기준 "필터 초기화와 정렬이 가능하다"에서 "필터 초기화"는 프론트
      UX 동작(모든 필터가 선택값이라 쿼리 없이 재호출하면 그대로 전체 목록)이라 서버가
      따로 만들 게 없었지만, "정렬"은 서버가 선택지를 줘야 한다 — `data-model.md` 7장
      인덱스 `(region_id, theme, score DESC)`를 근거로 `sortBy=score`(기본값, 점수
      내림차순)와 `sortBy=reviewBy`(검토 시기 오름차순) 둘만 허용, 그 외는
      `400 VALIDATION_FAILED`.

      **`evidencePlaces`는 저장 순서를 믿지 않고 서비스 레이어에서 명시적으로 정렬한다**
      (`role="중심 관광지"` 먼저, 그 안에서 `rank` 오름차순) — `OpportunityPlace` 관계에
      `order_by`가 없어(`models.py`) DB가 돌려주는 순서가 삽입 순서와 다를 수 있는데,
      `screen-design.md` S2 목업이 "남이섬(중심) 외 2곳"처럼 중심이 먼저 나오는 걸 전제한다.

      **응답에 정본 예시(`api-contract.md`)엔 없던 필드 넷을 추가했다**: `regionName`
      (문자열 파싱 없이 지역명 표시), `computedAt`("최신 카드" 구분의 근거), `pitch`/
      `pitchStatus`(TTJ022가 노출 여부를 이 세션 몫으로 남겨 둔 것 — `pitchStatus != "ok"`
      면 `pitch`는 항상 `null`로 내려 "참고용 LLM 설명"과 "검증된 `reason`"을 프론트가
      구분하게 했다).

      **실측 검증(2026-08-28, 로컬 venv(`apps/api/.venv`, 새로 생성 — 이전 세션이 남긴
      venv가 없었다) + 로컬 DB `tteuljido_pgdata`, 서비스 함수 직접 호출 + `FastAPI
      TestClient` HTTP 계층)**: 필터 없음(춘천 카드 4장, score desc) · `regionCode=51110`
      (4장) · `regionCode=12720`(빈 배열) · `regionCode=99999`(빈 배열) · `theme=무장애`
      (1장) · `theme=웰니스`(빈 배열, 춘천엔 없음) · `format=방문 분산형`(1장) ·
      `minScore=100`(빈 배열) · `unreadOnly=true`(카드 1건에 임시로 `read_at`을 채워 그것만
      제외되는지 확인 후 원복) · `sortBy=reviewBy`(정상) · `sortBy=bogus`(`400
      VALIDATION_FAILED`) · 미로그인(`401 UNAUTHENTICATED`) · 임시 비밀번호 상태(`403
      PASSWORD_CHANGE_REQUIRED`, 테스트 후 원복) 전부 기대대로 응답. `evidencePlaces`가
      중심 먼저·`rank` 오름차순으로 나오는 것도 확인.

      상세는 `functional-spec.md` F-O4 "TTJ023 구현" 절, `api-contract.md`
      `/api/opportunities` 절.
- [x] **TTJ025 · 신규 기회 알림** — `NOTIFICATION` 신설(2026-08-29). 같은 조건 중복
      알림 방지(`dedup_key` UNIQUE, sha256(카드 dedup_key:reason:score)), 읽음 처리
      (`POST /api/opportunities/{card_id}/read`, 204). `app/opportunities/
      {models,notifications,service,router,schema}.py`, 마이그레이션 13번째
      (`20260829_0300_notification_table.py`). 알림 적재는 `generate_cards()`(TTJ022)와
      같은 트랜잭션 — 별도 호출부 없음. 실측(로컬 DB, `scripts/notification_smoke.py`)
      6개 항목 전부 통과 — 알림 이력 없는 기존 카드가 신규 알림 대상이 되는 것(결정 4),
      재실행 무증가, F-O4 ±10 재알림 시 읽음→미읽음 복귀, 중복 방지, 읽음 멱등성,
      HTTP 204/404/400/401. 상세는 `functional-spec.md` F-O4 "TTJ025 구현" 절.

### P6 · RAG 검색 (팀원1이 만들고 팀원2가 사용) — ✅ **완료 (2026-09-03)**

> **RAG란** — AI에게 답을 지어내게 하는 대신, 우리 DB에서 실제 관광지 정보를 먼저 검색해 그것만 근거로 주는 방식이다. 이 서비스가 "AI가 지어낸 장소"를 막는 핵심 장치다.

**P6 전체 종료 (TTJ026~TTJ033, 이 브랜치 `feat/p6-ttj026-chunking`).**
F-R1→F-R2→F-R3→F-R4→F-R5→F-R6→F-R7→(TTJ033 출처 표시) 전 구간이 실데이터로 동작하고,
**팀원2의 진입점(`proposals/service.py::get_evidence_package`)이 이미 붙어 있다**
(mock 교체 시 호출부 수정 0줄이었음을 실측 확인).

**다음 세션이 바로 이어갈 것**: ✅ **TTJ055(관광사진 후보 매칭) 완료**(2026-09-04, 브랜치
`feat/p7-ttj055-photo-matching`) — **PR은 올라와 있고 머지는 사용자 몫이다.** 다음 세션은
먼저 그 PR 머지 여부를 확인할 것(`gh pr list`).

그 다음은 **TTJ056(공식 다국어 정보 매칭) · ~~TTJ061(RAG 검색 품질 평가)~~** — 아래 P7 절.
**TTJ061은 2026-09-04 완료**(브랜치 `feat/p7-ttj061-rag-eval`, PR만 올림 — 머지는 사용자).
**TTJ056은 TTJ055가
깔아 둔 것을 그대로 이어받으면 된다** — `relevance_verified` 판정 규칙이 A10에도 그대로
적용돼 이미 32건이 확인 처리돼 있고(`media_relevance.judge_relevance()`), 후보 목록만
`PHOTO_MEDIA_TYPES`에서 `multilingual`을 뺀 상태라 그 축만 추가하면 된다. TTJ055가 남긴
사실 둘도 TTJ056 입력이다: ① A10 107건 중 `place_id`가 붙은 건 32건뿐이고 나머지 75건은
**`PLACE`가 안 담는 관광타입**(쇼핑·축제)이다 — "미제공"으로 표시할 대상과 "우리가 안 담는
유형"을 구분해야 한다. ② A10 `alias_name` 매칭 3건이 재수집으로 되돌려져 있다(아래 ① 회귀).

**P6이 다음 작업 앞으로 남긴 것 셋.**
① 🚨 **TTJ013 회귀 — 재수집(`collect_places`)이 병합을 되돌린다.** 흡수됐어야 할
`PLACE` 행 2개(`2787559`·`3353336`)가 되살아나 있다(`data-model.md` PLACE절). TTJ032가
발견하고 TTJ033이 «같은 이름·다른 `contentId`»로 실제 재현했다(`duplicateNames`).
**`places/`(TTJ013·016) 소유라 P6에서 고치지 않았다** — 고칠 세션은 `dedupe.py` 재실행이
아니라 «재수집이 병합을 덮어쓰지 않게» 하는 쪽을 봐야 한다.
② **`RerankComponents.reasons`(F-R5가 채점하며 만든 근거 문구)가 F-R6 조립에서 버려진다** —
`EvidencePlace`에 그 필드가 없어 TTJ033의 「추천 이유」가 «순위와 점수»까지만 말하고
«그 점수가 어느 성분에서 왔는지»는 말하지 못한다. `rag/schema.py`는 팀원2와의 계약이라
단독으로 필드를 늘리지 않았다 — 필요해지면 합의 후 추가.
③ **`LLM_RUN_LOG`(TTJ064)가 아직 없다.** TTJ030(`RERANK_LOG`)·TTJ032·TTJ033이 전부
`log_payload()`로 «그 테이블 jsonb에 그대로 넣을 모양»만 돌려주고 저장은 호출부에 미뤄 뒀다
— TTJ064가 만들 때 그 셋을 한 번에 이어 붙이면 된다.

    stmt        = apply_hard_filters(db, request)          # F-R3, 실행 안 함(Select)
    matches     = hybrid_search(db, request, top_k=None)   # F-R4 -> list[SearchMatch]
    ranked      = rerank(db, request, matches)             # F-R5 -> list[RerankedMatch]
    package     = build_evidence_package(db, request)      # F-R6 -> EvidencePackage | EvidenceUnavailable
    verified    = verify_generated_places(db, refs, request=request, package=package)  # F-R7
    attribution = attribute_places(verified, package, request=request)                 # TTJ033

**TTJ031이 TTJ032 앞으로 남겼던 것 넷 (전부 처리됨, 기록으로 남긴다).**
① **`RERANK_LOG` 커밋 문제는 해결됐다** — `evidence.py::_persist_rerank_log()`가
독립 세션(`SessionLocal()`)에서 즉시 커밋한다. **호출부는 로그를 위해 아무것도
커밋할 필요가 없다.** F-R6 경로는 `rerank(persist_log=False)`로 부르므로 이중 기록도
없다(`rerank()`의 `flush()` 분기는 단독 호출·검증 스크립트용으로만 남아 있다).
② 🚨 **`PLACE.category`(DB 실측 4종)를 계약 타입 `PlaceCategory`(7종)에 그대로 넣으면
pydantic이 요청을 죽인다.** TTJ030이 발견한 어휘 불일치의 **반대 방향**이고, 이쪽은
조용한 0건이 아니라 예외다. 되돌릴 땐 **`PLACE.content_type_id`**를 쓸 것
(`evidence.py::CATEGORY_BY_CONTENT_TYPE`) — `PLACE.category` 역매핑은 «문화시설»
(contenttypeid 14, 35행)이 «관광지»로 접혀 있어 영원히 못 살린다. TTJ032가 LLM 응답의
장소를 `PLACE`로 되찾을 때 같은 함정을 만난다.
③ **`EvidenceUnavailable.reason` 중 `fetch_failed`는 F-R6 경로에서 발생하지 않는다**
(실측) — 공공API를 한 번도 부르지 않고, 유일한 외부 호출인 쿼리 임베딩은 실패해도
«벡터 채널 없음»으로 흡수된다. TTJ019가 F-O1에서 찾은 «결코 발동하지 않는 죽은
차단 조건»과 같은 구조다. 값 자체는 계약에 남겨 뒀다(팀원2 경로에서 쓰일 수 있다).
④ **`TTJ032`가 대조할 기준은 `EvidencePackage.places`와 `evidenceIds`**이고,
`evidenceId`는 무작위가 아니라 **`ev-chunk-<PLACE_CHUNK.id>`**(출처 API별 대표 청크)
· `ev-metric-<PLACE.id>-concentration` 형식이다 — 그 문자열로 원본 행을 바로 되짚을
수 있게 만들어 뒀다. **`PLACE.merged_from_ids`도 함께 봐야 한다**(TTJ013 병합으로
사라진 `content_id`를 «없는 장소»로 판정하면 실재하는 장소를 거부한다 —
`places/models.py` 주석).

**TTJ030이 남긴 실측 경고 둘 (TTJ031이 물려받아 처리함, TTJ061도 해당).**
🚨 **A1 원본에 지리적으로 불가능한 좌표가 있다** — 춘천 의암수력발전소(contentId
`2465230`) lat 19.694 / lng 117.993(남중국해). **`lat`/`lng`가 435/435로 «채워져»
있어 널 검사로는 절대 안 걸린다.** 좌표를 쓰는 코드는 반드시
`places/matching.py::usable_coords()`를 거칠 것(값 자체는 고치지 않는다 — R2).
TTJ031은 이 장소를 **근거 패키지에서 아예 뺀다** — 계약(`EvidencePlace.lat`/`lng`)이
필수 `float`이라 «좌표 없음»을 표현할 자리가 없어 셋 중 남는 선택이 그것뿐이었다
(계약을 `float | None`으로 바꾸는 게 옳은 장기 해법이지만 팀원2와의 합의 사항이라
단독으로 안 바꿨다). 즉 **이 장소는 상품 생성 후보에 영원히 안 나온다.**
🚨 **`EvidenceRequest.categories`(계약 타입)와 `PLACE.category`(DB 실측값)는 다른
어휘다** — `음식점`≠`음식`, `레포츠`≠`체험`, `문화시설`은 `관광지`로 접혀 있고
`축제공연행사`·`쇼핑`은 아예 미적재. 문자열 그대로 비교하면 **오류 없이 0건**이 된다.
`rag/rerank.py::REQUEST_CATEGORY_TO_PLACE`가 유일한 대응표이니 그것만 쓸 것.

**PostgreSQL FTS `simple` 설정이 조사 붙은 한국어 질의에 취약**하다는 TTJ029 실측은
그대로 유효하다(`functional-spec.md` F-R4 판단 2) — 키워드 채널 기여가 0이어도 벡터
채널만으로 결과가 있는 게 정상이지 결함이 아니다. TTJ030 조건적합도는 이 영향을 받지
않는다(질의 문자열을 안 보고 구조화된 `themes`/`categories`만 본다).
**병합 유의사항**: 이 브랜치는 `develop`에서 갈라져 P5(TTJ019~025, `feat/p5-normalization-
percentile` 브랜치)와 독립적으로 작업했다 — 이 문서·`data-model.md`·`functional-
spec.md`·`CLAUDE.md`의 TTJ026~029 관련 서술은 P5 브랜치 병합 시 함께 병합해야 한다
(마이그레이션 체인은 이 브랜치의 12·13번째(`place_chunk` 생성 + 컬럼·인덱스 추가)와
P5의 13번째(`notification`)를 순서대로 이어붙여야 함 — 어느 쪽이 먼저 병합되든 나중
브랜치의 `down_revision`을 다시 잡아야 한다).

- [x] **TTJ026 · 관광정보 청킹** — `PLACE_CHUNK`. 조각마다 콘텐츠ID·지역·유형·언어·출처·조회일 기록. 완료 기준: 원본 복원 가능
      **완료 2026-09-01** (브랜치 `feat/p6-ttj026-chunking`, `develop` 기준 — P5(TTJ019~025)는 이 브랜치엔 아직 없다, 별도 브랜치에서 병행 진행 중).
      `app/rag/{chunking,models,collect_chunks}.py` 신규. `chunking.py`는 DB를 모르는 순수 함수만(`chunk_text`·`build_overview_chunks`·`build_theme_detail_text`·`build_theme_chunks`), `collect_chunks.py`가 배치 진입점(`python -m app.rag.collect_chunks`).
      마이그레이션 12번째(`20260901_0200_place_chunk_table.py`, 테이블 16→17개) — `CREATE EXTENSION vector` 이번에 처음 활성화(`pgvector==0.3.6`은 진작부터 있었으나 확장 자체는 미실행 상태였다, 실측 확인).
      **입력 소스 실측 판단**: `PLACE`엔 소개문이 없다(`collect_places.py`는 `areaBasedList2`만 부르고 `detailCommon2`는 `API_REGISTRY`에 등록만 돼 있었을 뿐 한 번도 호출된 적이 없었다) — 이 세션이 A1 `detailCommon2`를 처음 호출해 `overview`를 받았다. 테마 상세정보는 `PLACE_THEME.detail`을 재사용(API 재호출 없음), 서술형 필드가 있는 A7·A8·A16과 구조화 코드뿐인 A6·A11을 구분해서 다뤘다(상세 근거표는 `functional-spec.md` F-R1 구현 정정 1 — 2026-09-03에 `chunking.py` 모듈 docstring에서 이관).
      **lang 스코프**: 국문(A1 국문 관광정보 + 국문 테마 API 5종)만. A9·A10·A12(다국어)는 이번 세션 범위 밖으로 명시적으로 남겼다(TTJ056 몫).
      실측 검증(로컬 DB, 춘천·곡성 435곳 전량, `python -m app.rag.collect_chunks`): 소개문 청크 436건(432곳 1청크 · 4곳 2청크 · 3곳 `no_data`) + 테마 청크 158건 = 594청크, 전부 `content_id`로 원본 `PLACE` 역추적 확인(완료 기준), 크기분포 최소 24자·최대 796자(800 상한 안), 재실행 2회 idempotent 확인(중복 생성 0건).
      DB/Alembic 불일치 발견·수정: 이 브랜치로 전환되기 전 로컬 DB 볼륨이 `feat/p5-normalization-percentile`의 마이그레이션(13개, `notification` 테이블까지)으로 이미 진행돼 있어 `alembic_version`이 이 브랜치의 마이그레이션 파일에 없는 리비전을 가리키고 있었다 — `UPDATE alembic_version SET version_num='385cac0a66d3'`로 이 브랜치의 head(TTJ016 `job_run`)까지만 되돌려 수정(데이터는 손대지 않음, opportunity_card 등 이 브랜치가 모르는 테이블은 그대로 남아 있으나 무해함). 여러 브랜치가 같은 로컬 DB 볼륨을 공유할 때 재발할 수 있는 상황이라 여기 남긴다.
- [x] **TTJ027 · 벡터 임베딩 생성** — pgvector 사용, **바뀐 것만 다시 계산**. 완료 기준: 같은 내용의 중복 벡터 없음
      **완료 2026-09-01.** `app/rag/embedding.py`(순수 함수: `needs_embedding`·`batched`) +
      `app/rag/collect_embeddings.py`(배치 진입점, `python -m app.rag.collect_embeddings`).
      `shared/llm/`에 `EmbeddingClient` 계약(`base.py`, `LLMClient`와 별도 Protocol) +
      `MockEmbeddingProvider`(mock_provider.py)·`GeminiEmbeddingProvider`(gemini_provider.py)
      추가, `factory.py::get_embedding_client()`가 `LLM_PROVIDER`를 그대로 재사용(별도
      스위치 없음). 마이그레이션 13번째(`39f2007a8177`) — `embedding`을 `vector(768)`로
      확정, `embedded_content_hash`·`deleted_at` 컬럼 추가, HNSW 부분 인덱스
      (`WHERE deleted_at IS NULL`) 생성.
      **모델 선택 실측(2026-09-01)**: `text-embedding-004`는 2026-01-14 종료(Google
      공식 릴리스노트) — 현재 모델은 `gemini-embedding-2`(기본 3072차원, MRL로 768까지
      축소 확정, 실측 확인). API 키는 기존 `LLM_API_KEY` 재사용(별도 키 불필요, 실측
      확인). **SDK 함정 실측**: `embed_content(contents=[str, str, ...])`는 텍스트별
      벡터가 아니라 뭉친 벡터 1개를 준다 — `types.Content`로 감싸야 텍스트별 벡터가
      나온다(몰랐으면 594청크가 청크 1개짜리로 조용히 뭉개졌을 것).
      **증분 갱신**: `content_hash`(현재 내용 해시)만으로는 판정 불가 — `collect_
      chunks.py`가 내용 변경 시 이 값을 즉시 덮어써서, "임베딩 시점의" 해시를
      `embedded_content_hash`로 별도 저장해야 비교가 성립한다.
      **소프트 삭제**: "이전엔 있었는데 이번엔 안 생긴" 테마 청크를 `collect_chunks.py`
      재실행 시 touched-id 집합으로 식별해 `deleted_at` 설정(TTJ027이 `collect_
      chunks.py`에 추가). overview 청크는 재검증 자체를 안 해 이 판정 대상이 아님
      (한계로 남김). `PLACE` 자체 삭제(TTJ013 병합)는 `ON DELETE CASCADE`로 이미
      하드 삭제되므로 대상 없음.
      **쿼터 실측**: `embed_content_free_tier_requests`가 분당 100건(**배치 안 항목
      수** 기준, HTTP 호출 수 아님) — 재시도 루프 대신 재실행(idempotent)으로 해결.
      실측: 150개 강제 재임베딩 중 80건 성공+70건 429 실패 → 1분 뒤 재실행에서
      70건 전량 성공.
      **최종 검증(로컬 DB, 594청크 전량)**: 최초 실행 594건 전량 임베딩(mock·실키
      둘 다 검증), 재실행 시 API 호출 0건(전량 스킵), 내용 1건 변경 후 UPDATE(행 수
      594 불변), 테마 청크 매칭 해제 시뮬레이션 후 소프트 삭제 + 재연결 시 revival
      전부 확인. 상세는 `functional-spec.md` F-R2, `data-model.md` PLACE_CHUNK절.
- [x] **TTJ028 · 메타데이터 필터 검색** — 필수 조건과 선호 조건을 구분.
      완료 기준: **필수 조건을 어긴 장소가 결과에 아예 없음** (SQL 조인 제약으로 보장)
      **완료 2026-09-01.** `app/rag/search.py`(신규) — `apply_hard_filters(db,
      EvidenceRequest) -> Select`(실행하지 않고 필터가 걸린 `Select`만 반환,
      TTJ029가 이어 걸도록) + `filter_chunks(...)`(실행까지 하는 편의 함수, 검증용).
      필수(hard) 필터 넷 전부 `PLACE_CHUNK`에 직접 건다 — 지역·언어는 청크 자체에
      비정규화된 `region_id`·`lang` 컬럼으로 `place` 조인 없이, 반려동물·무장애는
      `PLACE_THEME.verified=true`에 대한 **EXISTS 상관 서브쿼리**로(`PLACE_CHUNK`엔
      검증 여부가 없어서 — 아래 판단 참고). 테마·관광 유형(선호 soft 조건)은 배제하지
      않고 그대로 둔다(F-R5/TTJ030 가산점 몫).
      **핵심 판단 — 필터는 청크 단위가 아니라 장소 단위다.** 같은 장소가 소개문
      청크 1개 + 테마 청크 여러 개를 가질 수 있는데, 청크 자신의 `theme` 컬럼(테마
      청크만 값이 있고 소개문 청크는 항상 NULL)으로 비교하면 소개문 청크를 절대
      못 거른다 — `EXISTS(PLACE_THEME WHERE place_id = 이 청크의 place_id AND
      theme = ... AND verified)`로 장소 단위 EXISTS를 걸어야 그 장소의 모든 청크가
      함께 걸러진다. **실측으로 확인한 것**: ① `collect_chunks.py`가 테마 청크를
      만들 때 `verified`로 거르지 않는다(`PlaceTheme.place_id == place.id`만 봄) —
      즉 청크 존재 자체가 검증을 보장하지 않는다. ② 지금 이 DB는 `PLACE_THEME.
      verified`가 전량 `true`(로컬 DB 전수 확인, `verified=false` 0건)라 이 필터가
      "검증됐는지"와 "테마 태그가 있는지"를 사실상 구분 못 하지만, 조건은 그대로
      둔다(TTJ038 추론 태깅이 `false` 행을 만들기 시작하면 그 즉시 걸러야 함).
      ③ `lang` 필터는 `PLACE_CHUNK.lang`이 지금 전량 `"ko"`라 항상 자명하게 통과
      (`DISTINCT lang` 실측 확인) — 지우지 않고 TTJ056(다국어) 대비 유지. ④ 지역
      코드가 `REGION`에 없으면 예외 대신 빈 `Select`(`WHERE false()`)를 돌려준다 —
      TTJ023이 목록 필터에서 404 대신 빈 배열을 택한 것과 같은 원칙("왜 0건인지"
      판정은 TTJ031 몫으로 위임).
      **실측 검증**(로컬 DB `tteuljido_pgdata`, 594청크 전량, `scripts/
      hard_filter_smoke.py`): 지역 필터(춘천 477건 전량 춘천 소속, 존재하지 않는
      코드 `99999`는 예외 없이 0건) · lang 분포 `{"ko"}` 1개뿐 · **반려동물 필터
      통과 56건(22개 장소) 전부 검증된 태그 보유, 위반 0건** — 필터 없이는 나왔다가
      빠진 314개 장소 중 실제 미검증 장소가 포함됨을 확인(필터가 실제로 뭔가를
      배제했음을 증명, 우연히 0건이 아님) · **무장애도 동일 패턴**(238건/112개 장소,
      위반 0건, 배제된 224개 중 미검증 장소 포함 확인) · 둘 다 요구(교집합) 34건/11개
      장소 전부 두 조건 동시 충족. 생성된 SQL을 직접 출력해 EXISTS가 진짜 SQL
      `WHERE`로 컴파일됨을 확인(애플리케이션 레벨 우회 아님).
      한계: `evidence.py::build_evidence_package`는 여전히 `NotImplementedError` —
      이번 세션은 필터 함수만 만들고 그 자체를 검증했다(지시된 스코프 그대로).
- [x] **TTJ029 · 하이브리드 검색** — 키워드 + 벡터 검색을 결합하고 중심·연관 점수 반영. `PLACE_CHUNK.embedding`에 HNSW 인덱스
      **완료 2026-09-01.** `app/rag/search.py::hybrid_search(db, EvidenceRequest,
      *, top_k=None) -> list[SearchMatch]`(신규, `filter_chunks`·
      `apply_hard_filters` 아래에 추가) + `SearchMatch`(`chunk`·`keyword_rank`·
      `vector_rank`·`rrf_score`·`relation_bonus`·`final_score`·`match_reasons`).
      새 테이블·컬럼 없음 — 마이그레이션 추가 없이 기존 `PLACE_CHUNK.embedding`
      (TTJ027, HNSW 인덱스 이미 있음)·`PLACE_RELATION`(TTJ009·013)만 사용.
      `config.py`에 `RRF_K`(60)·`HYBRID_SEARCH_TOP_K`(30, 채널당)·
      `HYBRID_SEARCH_CENTRAL_BONUS`(0.10)·`HYBRID_SEARCH_RELATED_BONUS`(0.05) 신설.
      **판단 1(쿼리 임베딩)**: `EmbeddingClient.embed(texts: list[str])`가 이미
      "목록"을 받게 설계돼 있어 `[query]`(길이 1)로 그대로 재사용 — 새 프로토콜
      불필요, `search.py::_embed_query()`가 결과를 벡터 하나/`None`으로 얇게 감쌈.
      **판단 2(FTS 한계, 실측)**: `to_tsvector('simple', content)`는 조사가 붙은
      자연어 질의에 취약하다 — `plainto_tsquery('simple', '반려동물과 함께 걷기
      좋은 곳')`가 본문에 조사 없는 `'반려동물'`이 33건 있음에도 **0건**을
      반환(조사 결합 토큰이 본문 토큰과 안 맞음). 조사 없는 명사구(`'남이섬'`·
      `'카페 체험'`)는 정상 매칭. 형태소 분석기 신규 설치는 스코프 밖이라 한계로
      남기고, RRF 결합 안에서 벡터 채널이 그 빈틈을 메우는 것으로 완료 기준을
      충족(실측: 질의 1이 키워드 0건이어도 벡터 30건으로 결과가 채워짐).
      **판단 3(관계 가산점)**: `PLACE_CHUNK.place_id`(NOT NULL)로 `PLACE_RELATION.
      center_place_id`/`related_place_id`(TTJ009가 이미 채운 NULLABLE FK)와 직접
      조인 — 새 명칭 매칭 불필요. 매칭률 실측: `PLACE_CHUNK` 커버 장소 432곳 중
      39곳(9%) 중심, 134곳(31%) 연관, 안 붙는 나머지는 가산점 0.0(배제 아님).
      중심·연관 동시 해당 시 중심 우선(고정값이 항상 큼), 연관으로 여러 중심에
      걸리면 최선(최소) rank 하나만 반영(합산 안 함 — TTJ021이 실측한 "카페감자밭"
      반복 등장 편중이 검색 순위에도 재현되는 것을 막기 위함).
      **판단 4(query 없음)**: 키워드·벡터 채널 스킵, 하드 필터 통과분을 `id`
      오름차순(결정적)으로 `top_k*2`개까지 반환(`rrf_score=0.0`, 관계 가산점은
      적용) — 완전히 빈 리스트를 주지 않아 TTJ031이 질의 유무와 무관하게 항상
      호출 가능.
      실측 검증(로컬 DB, 594청크, `scripts/hybrid_search_smoke.py`): ①질의
      `"반려동물과 함께 걷기 좋은 곳"` → 키워드 0건·벡터 30건, 결과 안 빔(판단 2
      재현) ②질의 `"카페 체험"` → 키워드 2건·벡터 30건, 두 채널 다 0건 아님(RRF가
      실제로 두 결과를 섞음) ③관계 가산점이 순위를 바꾸는 사례 확인 — 질의
      `"산책"`(top_k=60)에서 RRF만 4위였던 문서가 최종 1위로(중심 가산점 +0.10),
      질의 `"카페 체험"`에서 RRF만 28위였던 문서가 최종 1위로(연관 1위 가산점
      +0.05) 이동 ④상위 결과 전부 `match_reasons` 비어있지 않음 ⑤`query=None`
      폴백 결정적(2회 호출 동일 순서), `rrf_score` 전부 0.0 ⑥`regionCode=99999`
      → 예외 없이 빈 결과 ⑦F-R3 필터가 하이브리드 검색에도 유지됨을 별도 확인
      (`barrierFree=True` + 질의 조합 32건 전부 위반 0건, `hard_filter_smoke.py`
      재실행으로 기존 TTJ028 회귀도 없음을 확인).
      상세는 `functional-spec.md` F-R4, `data-model.md` PLACE_CHUNK절.
- [x] **TTJ030 · 검색 결과 리랭킹** — 가중치는 설정값. 완료 기준: 순서 평가 로그 저장
      **완료 2026-09-02** (브랜치 `feat/p6-ttj026-chunking`). `app/rag/rerank.py` 신규
      (F-R5 4항목 가중합, DB 모르는 순수 함수) + `app/rag/search.py::rerank(db, request,
      matches, *, persist_log=None) -> list[RerankedMatch]`(DB 조회·정렬·로그 기록).
      `RERANK_LOG` 신설(마이그레이션 16번째 `20260902_1745_rerank_log_table.py`,
      테이블 20→21개). 가중치는 `config.py::RERANK_WEIGHT_CONDITION/_THEME/
      _CONNECTIVITY/_COMPLETENESS`(0.40/0.25/0.20/0.15) 개별 스칼라 — 딕셔너리 하나면
      `.env` 한 줄에 JSON을 넣어야 해 가중치 하나만 바꿔 재실험하기 어렵다.
      `SearchMatch.final_score`(RRF)를 입력으로 쓰지 않는다(TTJ029가 남긴 제약 그대로) —
      로그에 `searchFinalScore`로 나란히 남겨 두 순위를 비교만 한다.

      **이번 세션이 새로 정의한 것 넷** — F-R5 원문은 식만 있고 각 항목이 무엇을
      재는지 정의된 적이 없었다.
      ① **`theme_fit`을 지역 지표(F-D4) 재사용이 아니라 장소 단위로 새로 정의**했다.
      `regionCode`가 F-R3 필수 필터라 한 번의 리랭킹 후보는 전원 같은 지역 → 지역
      지표를 붙이면 전원이 같은 값 → **0.25 가중치가 통째로 죽는다.** 대신 「그 장소의
      검증된 테마 태그 종류 수 ÷ 전체 5종」, **요청 테마와 무관하게** 계산(요청 테마
      일치는 조건적합도 0.40이 이미 재고, 또 재면 같은 사실이 0.65로 두 번 계산된다).
      결과적으로 네 항목이 «0.40 요청 적합 + 0.60 상품화 적합»으로 갈린다.
      ② 🚨 **`EvidenceRequest.categories`와 `PLACE.category`가 다른 어휘**임을 실측으로
      발견해 명시적 대응표(`REQUEST_CATEGORY_TO_PLACE`)로 풀었다 — 계약 타입은
      관광지·문화시설·축제공연행사·숙박·음식점·레포츠·쇼핑인데 DB 실측값은 관광지
      186·음식 147·체험 75·숙박 27뿐이다(`collect_places.py`가 A1 관광타입을 4종으로
      접는다). **`categories=["음식점"]`을 문자열 그대로 비교했다면 오류 없이 영원히
      0건**이었다(실측 확인: 대응표 적용 시 13건). `축제공연행사`·`쇼핑`은 대응값이
      없다(15·38 미적재) — 있는 척하지 않고 «충족 불가» + 사유 명시.
      ③ **연결성은 후보 집합 상대값**, 정규화는 `derive.percentile_rank()` 재사용
      (2026-08-27 결정 그대로 — 새 정규화를 또 만들면 "계층마다 다른 정규화" 재발).
      거리는 **장소 단위**(한 장소의 여러 청크를 각각 세면 거리 0인 쌍이 중복된다).
      ④ **`data_completeness` 원천이 비어 있었다** — 컬럼은 2026-08-18부터 있는데 값을
      쓰는 코드가 한 곳도 없어 435행 전량 NULL. 세 선택지 중 **"계산해 컬럼에 적재"**를
      택하고(`places/completeness.py` 순수 함수 + `python -m app.places.compute_completeness`
      배치, 공공API 호출 0회) 계산식을 처음 정의했다.

      🚨 **A1 원본에 지리적으로 불가능한 좌표가 있다(신규 실측).** 춘천 **의암수력
      발전소**(contentId `2465230`)가 lat 19.694 / lng 117.993(남중국해)으로 온다 —
      주소는 정상적으로 춘천시다. **`lat`/`lng`가 435/435로 «채워져» 있어 널 검사로는
      절대 안 걸린다.** 값을 고치지 않고(R2) 쓰는 시점에만 배제한다
      (`places/matching.py::usable_coords()`, 범위는 `config.py::GEO_*`).
      **실측으로 배제의 근거를 수치화**했다 — 춘천 표본 40곳 평균 직선거리 2.0 km가
      이 한 행을 포함하면 **57.8 km(28.8배)**로 뛴다.

      🚨 **`tel`은 완결성 분모에서 뺐다** — `PLACE.tel`이 0/435인데, TTJ026이 이미
      부르는 `detailCommon2` 원본 446건을 열어 보니 **`tel` 키는 있는데 값이 전량 빈
      문자열**이었다(수집 경로 문제가 아니라 이 지역 A1 데이터에 전화번호가 없다).
      모두가 똑같이 못 채우는 필드를 분모에 넣으면 «아무도 1.0에 도달할 수 없는 척도»가
      된다. 같은 이유로 `first_image`·`cpyrht_div_cd`는 한 항목(실측 완전 동치 —
      둘 다 있음 329 / 둘 다 없음 106 / **엇갈림 0**). 최종 7항목 동일 가중, 실행 결과
      435행 전량 적재 `1.000×47 / 0.857×288 / 0.714×100`.

      ⚠️ **잠복 버그 하나 고침** — `places/models.py`의 다섯 테이블이 `api_fetch_log.id`를
      FK로 거는데 그 모델이 어디서도 import되지 않으면 flush 시 `NoReferencedTableError`.
      `collect_*.py`는 항상 함께 import해 안 드러났지만 **`PLACE`를 읽기만 하는 코드**가
      flush하면 터진다(이번 세션에 두 번 재현). **`--dry-run`은 flush를 안 해 조용히
      통과하고 실제 실행에서만 터지는** 유형(TTJ015가 겪은 것과 같음) — FK를 선언한
      `places/models.py`에서 한 번에 잡았다. 안 고쳤으면 TTJ031이 요청 핸들러에서
      터졌을 것.

      **실측 검증(로컬 DB, `scripts/rerank_smoke.py`, 28항목 전부 통과)**: ①리랭킹이
      검색 순서를 실제로 바꿈(질의 `"산책"` 춘천 — 검색 1위 '의암호스카이워크' → 리랭킹
      1위 '킹카누 나루터', 그 문서는 **검색에선 31위**) ②어휘 대응표(`음식점` 13건 vs
      문자열 비교 0건) ③미적재 유형 요청 전원 미충족+사유 ④선호 조건 없음 → 전원 1.0
      ⑤좌표 오류 행(춘천 전량 477후보) 연결성 제외 + 가중치 재정규화(`condition 0.5 /
      theme 0.3125 / completeness 0.1875`, 합 1.0) ⑥연결성 324종(0.000~1.000, 상수
      아님) ⑦`data_completeness` NULL이면 0이 아니라 성분 제외 ⑧재현성(2회 순서·점수
      완전 일치) ⑨`RERANK_LOG`에 순서 1..N·4항목 점수·**가중치 스냅샷**·요청 스냅샷·
      근거 문구 저장 ⑩가중치를 바꾸면 순서가 실제로 바뀜 ⑪곡성 34후보 전원 네 성분
      계산됨. TTJ028·TTJ029 스모크 재실행으로 회귀 없음 확인.
      **커밋 전 `/code-review`로 잡아 고친 것 셋** — 셋 다 «계산 불가를 중간값·미충족
      으로 위장하지 않는다»는 기존 원칙을 새 코드에서 어긴 자리다. ①연결성이 좌표
      장소 **정확히 2곳**일 때 항상 0.5(두 평균거리가 같은 쌍 하나라 동률) — 2026-08-27
      에 min-max `hi<=lo → 50.0`을 `None`으로 바꾼 바로 그 실수의 재현이라
      **`inverse` 전원 동률이면 `None`**으로 정정. ②미적재 유형만 요청하면
      (`쇼핑`·`축제공연행사`) 조건적합도가 0.0으로 깎여 «우리가 안 담는다»가 «이
      장소가 나쁘다»로 둔갑 — 평가 불가로 조건에서 빼고 남는 조건이 없으면 성분
      자체를 제외. ③`CompletenessInput`이 `lat`/`lng`와 `coords_usable`을 둘 다 받아,
      좌표만 넘기고 판정 불리언을 빠뜨리면 오류 없이 −0.143 점수가 나오던 것 — 좌표
      원본을 안 받게 해 실수를 불가능하게 만듦. 셋 다 회귀 검증 추가(스모크 34항목).
      **고치지 않고 기록만 한 것**: `PlaceMatchIndex._finish`의 좌표 거부 경로는 `None`을
      돌려주고 카운터만 올려 `PLACE_MATCH_LOG` 행을 안 남긴다 → 좌표가 깨진 의암수력
      발전소는 **정확 명칭 일치가 아닌 모든 A4·A5 매칭이 조용히 거부**되고 그 사실이
      어디에도 안 남는다. `usable_coords()`를 그 경로에 적용하면 사라지지만 `dedupe.py`가
      병합(파괴적)을 하는 배치라 재검증이 필요해 TTJ030 범위 밖으로 남겼다.
      상세는 `functional-spec.md` F-R5 "TTJ030 구현 정정", `data-model.md` RERANK_LOG절.
      **다음은 TTJ031(F-R6 근거 패키지 조립)** — P8 절의 «TTJ031 · LLM 컨텍스트 구성»과
      같은 작업이다(팀원2와의 계약 지점이라 그 절에 있다).
- [x] **TTJ032 · 생성 장소 존재 검증** — AI가 답한 장소를 콘텐츠ID 또는 정규화 명칭으로 원본 DB와 대조.
      완료 기준: **존재하지 않는 장소가 최종 일정에 저장되지 않음**
      **완료 2026-09-03** (브랜치 `feat/p6-ttj026-chunking`). `app/rag/verification.py` 신규
      (`verify_generated_places(db, [GeneratedPlaceRef...], request=, package=) ->
      PlaceVerificationResult`) + `app/rag/schema.py`에 F-R7 타입 5종 **추가**(기존 정의 불변).
      **새 테이블·마이그레이션 없음.**
      **`evidence.py`가 아니라 별도 파일**로 뒀다 — 의존이 한쪽(검증→조립)으로만 흐르고
      호출 시점이 반대(생성 전 ↔ 후)다. re-export로 한 파일처럼 보이게 하면 순환 import를
      규칙으로 아슬아슬하게 피하는 구조가 된다. 팀원2 표면은 두 모듈 합쳐 함수 셋.
      **`get_replacement_candidates`를 재사용했다** — F-R7 4단계는 **존재하지 않는** 장소를
      대체하므로 유형을 얻을 `PLACE` 행이 없어, «유형+제외목록»만 받는
      `get_replacement_candidates_by_category`를 갈라내 F-E1과 공유한다(기존 시그니처 불변,
      `evidence_smoke.py` 재실행으로 회귀 없음 확인).
      **`LLM_RUN_LOG`는 안 만들었다**(TTJ064 소유) — `log_payload()`가 그 테이블 jsonb에
      그대로 넣을 모양을 돌려주고 영속화는 호출부 책임(TTJ030이 `RERANK_LOG`를 넘긴 방식).
      🚨 **실측으로 TTJ013 회귀를 발견했다 — 재수집이 병합을 되돌린다**: 병합으로 지워졌어야 할
      `2787559`·`3353336`이 `created_at` 2026-08-24(TTJ016 스케줄러 실행일)로 되살아나 있다
      (병합은 2026-08-19). `merged_from_ids`엔 기록만 남았다. 그래서 `PLACE`의
      `name_normalized` 중복 2쌍이 부활했고, 병합 이력 조회 분기가 «죽은 코드»처럼 보인다
      (1단계에서 그냥 걸리기 때문 — 이력을 봐서가 아니라 병합이 무효라서다).
      **`places/`(TTJ013·016) 소유라 고치지 않았다** — `data-model.md` PLACE절에 남겼다.
      실측(로컬 DB, 춘천·곡성, `scripts/place_verification_smoke.py` **20항목 전부 통과**):
      4상태(`ok`/`corrected`/`replaced`/`removed`) · 병합 옛 ID 인식 + 그 분기 격리 검증
      (트랜잭션 롤백으로 가짜 옛 ID 주입) · 근거 패키지 밖 장소는 `out_of_evidence`로 별도
      제거(`package` 없이 부르면 F-R7 원문대로 통과) · 동명 병합 쌍은 대표 선택 ·
      **타 지역 동명 장소로 보정되지 않음**(곡성 요청에 춘천 «의암공원») · 유형 모르면
      대체 안 함 · 대체 후보가 기존·다른 대체와 안 겹침(2패스) · 재현성 · 완료 기준.
      상세는 `functional-spec.md` F-R7 "TTJ032 구현 정정".
      **다음은 TTJ033(장소별 출처 표시)** — P6 마지막 항목이다.
- [x] **TTJ033 · 장소별 출처 표시** — 추천 이유·사용 API·조회일·확인 필요사항. 완료 기준: 모든 추천 장소에 출처 1개 이상
      *(2026-09-03 완료 — **P6 전체 종료**)* `app/rag/attribution.py`(신규, `attribute_places`,
      **DB를 모르는 순수 함수만**) + `app/rag/schema.py`(TTJ033 타입 6종 **추가**, 기존 정의 불변).
      새 테이블·마이그레이션 없음. 검증 `scripts/place_attribution_smoke.py`.
      **이 항목은 `functional-spec.md`에 원래 스펙이 없었다** — 체크리스트 한 줄이 전부라
      완료 기준을 이번 세션이 정의했고, 출력 형태는 `screen-design.md` M1(근거 상세 모달)의
      여섯 줄(추천 이유/사용 API/조회일/테마 조건 ☑☐/확인 필요/원본 요약)에 1:1로 맞췄다.
      **새로 만든 값은 «추천 이유» 하나뿐**이다 — TTJ032가 예고한 대로 나머지는 이미
      `EvidencePlace`에 다 있었다. 이유는 **규칙 기반 조립만**(LLM 문장 인용 없음,
      `opportunities/cards.py`와 같은 원칙)이고 신호 다섯(테마 태그·중심 관광지 A4·분산
      후보 F-O3·리랭킹 순위·데이터 충족도)은 전부 이미 계산된 값이다. **`concentrationRisk`는
      이유에서 뺐다** — 지역 단위라 후보 전원 동률이라 이 장소가 선택된 근거가 못 된다
      (A3 근거는 「사용 API」에 그대로 남는다). 🚨 **`replaced` 항목은 `verdict.replacement`의
      근거만 쓴다** — 원래 LLM이 말한 장소의 근거를 붙이면 «존재하지 않는 장소의 근거»를
      실재 장소의 추천 이유로 다는 것이라 에러 없이 거짓말이 된다. 완료 기준은 «출처가 0이면
      애초에 `PlaceAttribution`이 못 된다»(`sources` `min_length=1`)로 구현했고, 못 붙은
      항목은 `unattributed`에 사유와 함께 남는다. TTJ013 병합 회귀 중복은 **합치지 않고
      `duplicateNames`로 드러낸다**(합치면 동일성 판정 규칙이 `verification.py`와 두 벌이 된다).
      실측(로컬 DB, 춘천, **26항목 전부 통과**): ok/corrected 출처가 원 장소 근거와 정확히 일치 ·
      **replaced 출처가 원래 장소 근거와 `evidenceId` 교집합 0**(근거 패키지 밖 실재 장소로
      교차 확인) · removed는 표시 대상에서 빠짐 · 표시 장소 전부 출처 ≥1 · 「확인 필요」 전
      장소 최소 1건 · 이유 5개 신호 전부 실데이터에서 발생 · `unattributed`·`duplicateNames`
      재현 · 재현성(**이유 문장까지 2회 동일**). TTJ032 회귀 없음도 재실행 확인(21항목 통과).
      상세는 `functional-spec.md` F-R8 "TTJ033".

### P7 · 매칭 · 품질

- [x] **TTJ055 · 관광사진 후보 매칭** — 완료 기준: **관련성이 확인되지 않은 사진은 자동 선택하지 않음**.
      **완료 2026-09-04** (브랜치 `feat/p7-ttj055-photo-matching`).
      `app/places/media_relevance.py`(순수 판정) · `media_matching.py`(후보 조회, 팀원2 진입점) ·
      `verify_media.py`(배치 `python -m app.places.verify_media`). **새 컬럼·마이그레이션 없음** —
      `relevance_verified`가 이미 있었고 판정 입력(`match_method`·`region_id`·`place_id`)도 전부 있었다.
      상세는 `functional-spec.md` F-G3 "구현 정정".
      - **판정 기준을 이번에 처음 정의했다** — 원문엔 "관련성이 확인된"만 있고 방법이 없었다.
        세 조건을 **모두** 채울 때만 `true`: ① 사진 **제목**(A9) 또는 **촬영지 선언**(A12)에서
        걸릴 것(검색 키워드는 안 됨) ② 명칭이 `exact_name`/`alias_name` — 이름이 **같은** 것
        (`token_subset`·`similarity`는 겹치는 것일 뿐) ③ 출처 자신의 촬영 시군구가 장소 시군구와 일치
      - ⚠️ **`place_id`가 붙었다는 사실만으로는 «검증»이 아니다.** 링크를 만든 주체가 둘이고
        (TTJ011 수집기 = 정확 일치 · TTJ013 재매칭 = 4단계 전부) 강도가 다르다. 그래서 배치는
        저장된 `place_id`를 믿지 않고 **출처 필드로 다시 찾아 같은 장소가 나올 때만** 확인한다.
        실측상 현재 링크 507행은 전부 재산출과 일치(불일치 0)했다 — 지금은 아무것도 뒤집지 않지만,
        느슨한 단계를 쓰는 `dedupe.py`가 링크를 채우는 순간 의미가 생긴다
      - ⚠️ **실측: 키워드 경로는 후보를 넓히지만 «확인»은 될 수 없다.** 사진 **'물의정원'**의
        키워드에 `물레길`, **'춘천 벚꽃'**의 키워드에 `소양강댐 입구`, **'류홍쥔세계민족악기전시관'**의
        키워드에 `남이섬 노래박물관`(**제목과 다른 건물**)이 있다. 키워드는 "그 근처에서 찍혔다"까지만
        말한다. 그래도 버리지 않은 이유는 **제목으로는 후보가 0건이던 장소 6곳**(물레길·의암호·
        공지천유원지·소양호·소양강처녀상·강촌레일파크)이 이 경로로만 후보를 갖기 때문
      - 🚨 **실측: "A12는 촬영지 문자열뿐(구조화 매칭 없음)"이라는 기존 기록이 틀렸다.**
        95건 **전량**이 `"{시도} {시군구} {읍면동}, {장소명}"`으로 파싱되고 지역도 95/95 해석된다
        (`collect_media.py`가 이미 `partition(",")`로 하고 있었다). 후보 0건인 진짜 이유는 파싱이
        아니라 **커버리지** — 춘천·곡성 수상작이 0건이고 `PLACE`가 그 두 곳뿐이라 붙일 상대가 없다.
        코드는 A12 경로를 그대로 두고 "지금 실행되지 않을 뿐"임을 명시했다(억지 매칭 안 함 ≠ 수단 없음)
      - 🚨 **실측: TTJ013 회귀가 `PLACE_MEDIA`에서도 재현된다.** `PLACE_MATCH_LOG`에 TTJ013이
        남긴 `place_media` 링크 **163건**(`alias_name` 144 · `token_subset` 19)이 있는데 그 행들의
        `place_id`가 **지금 전부 NULL**이다 — `collect_media.Upserter`가 갱신 시 `place_id`·
        `match_method`·`relevance_verified`를 통째로 덮어쓴다. 그래서 배치는 507건을 확인하는데
        후보 조회는 617건을 확인한다(차이 142 = 되돌려진 `alias_name`). **고치지 않았다** — FK를
        다시 쓰는 건 `PLACE_MATCH_LOG` 기록이 따라와야 하는 `dedupe.py`의 계약이다. 배치가
        `⚠️ … 145건` 으로 세어 보고하고 `dedupe.py`를 가리킨다
      - **배치로 저장하되 조회는 저장값을 읽지 않는다** — 위 회귀 때문에 `collect_media`가 이
        컬럼도 `False`로 되돌린다. 후보 조회는 매 호출 재판정하므로 배치가 밀려도 화면이 조용히
        틀리지 않고, 되돌려진 상태에선 "확인된 사진 없음"(안전한 방향)으로 떨어진다
      - **실측 (로컬 DB, 춘천·곡성 435곳 · `PLACE_MEDIA` 7,261행, `scripts/photo_matching_smoke.py`)**:
        후보 714건/29곳(확인 617·미확인 97) · 확인된 사진이 있는 장소 20곳 · **미확인 사진이 자동
        선택된 사례 0곳(완료 조건 충족)** · 확인·미확인이 섞여 나온 장소 14곳(후보로는 제시되고
        자동 선택만 안 됨) · 후보는 있는데 전부 미확인이라 자동 선택이 없는 장소 9곳 · 2회 호출
        결과 완전 일치(재현성) · 배치 재실행 변경 0건(멱등)
- [x] **TTJ056 · 공식 다국어 정보 매칭** — 정보가 없는 언어는 "미제공"으로 표시. 완료 기준: 한국어 장소 ↔ 다국어 콘텐츠 ID 매칭 검증
      **완료 2026-09-04** (브랜치 `feat/p7-ttj056-lang-matching`, `feat/p7-ttj055-photo-matching` 위에서 작업 — TTJ055 PR #31 미머지 상태라 그 브랜치를 베이스로 삼음).
      `app/places/lang_content.py`(신규) — `media_relevance.judge_relevance()`·`media_matching.resolve_media_matches()`(둘 다 TTJ055)를 그대로 재사용, 새 판정 로직·새 컬럼 없음.
      상세는 `functional-spec.md` F-G3 "구현 정정 — 다국어 쪽".
      - **실제 언어 범위는 실측대로 "en"(A10) 하나뿐** — `PLACE_MEDIA.lang` `DISTINCT`가 `{"en"}`뿐(A9·A12는 `lang=NULL`). `SUPPORTED_LANGS={"en":"A10"}` 표 하나로 그 외 언어는 항상 "미제공"
      - **TTJ055의 판정 기준(이름 일치+지역 일치)이 다국어에도 그대로 성립함을 확인** — A10은 `shot_location`·`keywords`가 없어 `title` 경로로만 후보가 나오고, F-G3 구현 정정 5가 이미 A10의 위치 교차검증을 실측해 뒀다
      - **반환 shape은 새로 설계** — 사진은 사람이 고르는 목록이라 후보 배열이지만, 다국어 본문은 그대로 쓰는 목적이라 `LangContent` 단일 값(`available=false`면 콘텐츠 필드 전부 `null`)
      - **"임의 번역 생성 금지"는 이 함수가 LLM을 호출하지 않는다는 사실 자체가 보장** — 다만 호출부가 "미제공"을 받고 LLM에 번역을 새로 요청하면 이 보장이 깨진다는 점을 문서로 남김(코드로는 못 막음, 팀원2 책임)
      - 🚨 **실측: TTJ013 회귀가 A10에서도 재현, 배치 집계(32건)보다 쿼리 시점 재매칭이 3건 더 찾음** — `verify_media.py`는 저장된 `place_id`가 재산출과 일치하는지만 보지만, `lang_content_for_places()`는 사진처럼 대상 지역 전체를 매 호출 재탐색(35건). 차이 3건 중 2건은 `PLACE_MATCH_LOG`에 이미 있던 `alias_name` 링크가 재수집으로 `NULL`이 된 것, 1건은 신규 발견. `dedupe.py` 계약이라 고치지 않음(TTJ055와 같은 판단)
      - **다국어 개요 본문(`overview`)은 지금 전량 비어 있다** — `--eng-overview` 배치가 이 DB에 한 번도 실행된 적 없음(실측 0/107). 구조는 지원하지만 데이터가 없을 뿐 — 실행은 TTJ056 범위 밖으로 남김
      - **실측 (로컬 DB, 춘천·곡성 435곳 · 다국어 107행, `scripts/lang_content_smoke.py`)**: `available=true` 35곳(32 exact_name·3 alias_name) · 후보 없음 400곳 · 후보는 있으나 미검증 0곳 · 미지원 언어("zh") 전량 미제공 · `PLACE`에 없는 content_id는 `None`(장소 자체 없음과 "미제공" 구분) · 재현성 확인
- [x] **TTJ061 · RAG 검색 품질 평가** — 지역·테마별 평가 질문과 정답 장소 세트를 만들고 Precision@K·근거 적합도·조건 위반률 측정.
      완료 기준: 처음 측정값 대비 개선 기록
      **완료 2026-09-04** (브랜치 `feat/p7-ttj061-rag-eval`). `app/rag/evaluation.py`(평가셋 21문항 +
      지표) · `scripts/rag_eval.py`(실행·스냅샷·베이스라인 대조) · `apps/api/evals/rag_eval_baseline.json`
      (커밋 대상). 새 테이블·마이그레이션 없고 `RERANK_LOG`에 쓰지 않는다(`persist_log=False`).
      **베이스라인(첫 측정, 청크 594·장소 435·질문 21, 3회 실행 완전 일치): rerank Precision@5 0.575
      (search 0.450) · @10 0.469 · @30 0.364 · 근거적합도(evidenceThemeHit)@5 0.138 ·
      조건 위반률 0.000(0/556).** 완료 기준의 "개선"은 이번이 첫 측정이라 **이 값 자체가 비교
      기준**이고, 다음 세션이 같은 스크립트를 돌리면 증감이 출력된다 — 억지로 개선을 만들려고
      검색 코드는 손대지 않았다. 실측으로 드러난 것 셋(상세 `functional-spec.md` F-R9):
      ① **키워드(FTS) 채널이 21문항 중 19문항에서 0건** — 조사 문제(TTJ029)가 아니라
      `plainto_tsquery`가 토큰을 **AND**로 묶기 때문(`'무장애'` 단독 133청크 → `'무장애 관광지'` 0건).
      지금 RRF는 사실상 벡터 단독. ② **정답을 맞혀도 그 테마의 근거 청크를 못 물고 온다** —
      후보 풀이 넓은 질문(춘천 477청크)은 `evidenceThemeHit` 전부 0.0(춘천 청크 340/477이 소개문이라
      벡터 상위 30을 소개문이 채운다). 필터로 풀이 좁아지면 0.43→0.81→1.00으로 올라간다.
      ③ 정답 3곳뿐인 웰니스는 4문항 전부 Precision 0.000. ②③은 TTJ062·063 튜닝 대상으로 남김.

### P8 · 공동 작업 (팀원2와 합의 필요)

- [x] **TTJ031 · LLM 컨텍스트 구성** — `rag/evidence.py`. **두 사람의 계약 지점. 시그니처를 먼저 합의하고 착수**
      **완료 2026-09-02** (브랜치 `feat/p6-ttj026-chunking`). `build_evidence_package` ·
      `get_replacement_candidates`(F-E1/TTJ045 몫도 같은 파일이라 함께) 구현 — 새 테이블·
      마이그레이션 없음, **`rag/schema.py`(계약)는 한 글자도 안 바꿨다.** 검증
      `scripts/evidence_smoke.py`(9개 절, 실패 0). 상세는 `functional-spec.md` F-R6
      "TTJ031 구현 정정" ①~⑪ · `data-model.md` RERANK_LOG절.

      **이번 세션이 정한 것 넷.**
      ① **`RERANK_LOG` 커밋 책임**(TTJ030이 Warning으로 넘긴 결정) → «별도 세션 즉시
      커밋». 「호출부가 커밋」을 안 고른 이유가 실측으로 확인됐다 — 팀원2 호출부
      (`proposals/service.py::get_evidence_package`)는 로그를 위해 **아무것도 커밋하지
      않는다.** 그쪽 세션엔 미확정 도메인 쓰기가 있어 우리가 커밋하면 «읽기 함수가 남의
      반쯤 만든 기획을 확정»시킨다. F-R6 경로는 `rerank(persist_log=False)`로 부르므로
      이중 기록도 없다.
      ② 🚨 **`EvidencePlace.category`를 `PLACE.category`로 채웠으면 요청이 죽었다** —
      TTJ030 대응표의 **반대 방향**이고, 이쪽은 조용한 0건이 아니라 pydantic 예외다
      («음식»·«체험»이 계약 타입에 없다). `PLACE.content_type_id`(원본 보존 컬럼)로
      되돌린다 — `PLACE.category` 역매핑은 «문화시설»(14, 35행)을 영원히 못 살린다.
      ③ **좌표를 못 쓰는 장소는 뺀다** — 계약의 `lat`/`lng`가 필수 float이라 «좌표
      없음»을 표현할 자리가 없다. 죽은 코드가 아님을 실측으로 확인(질의
      `"의암수력발전소"`로 후보에 넣으면 패키지에선 경고와 함께 빠진다).
      ④ **«지역 없음»과 «지역 미수집»은 둘 다 `region_not_collected`**, 구분은
      `message`로. `no_match`의 `unmetConditions`는 **조건을 하나씩 풀어 보고** 가린다.

      **팀원2에게 넘기는 사실 둘.** ⓐ `concentrationRisk`는 지역 단위라 한 패키지의
      후보 **전원이 같은 값**이다 — F-P2의 «집중률 상위 장소 1곳 제한»은 이 값으로 장소를
      가릴 수 없다. 장소 단위 구분은 `isCentralPlace`/`isDispersionCandidate`로 (실측:
      (F,F) 73 · (T,F) 23 · (F,T) 4, (T,T)는 F-O3 결정 3 때문에 구조적으로 0).
      ⓑ mock과 달리 **`constraints`가 빈 장소는 현재 나오지 않는다** — 운영시간·휴무일·
      연락처를 한 번도 수집한 적이 없어(`detailIntro2` 미호출) 모든 장소에 최소 1건이
      붙는다. 팀원2의 «확인사항 없음» 렌더링 분기는 지금 도달 불가.

      **통합 확인**: 팀원2 진입점에 mock 대신 이 구현을 물려 **호출부 수정 0줄로** 동작
      (춘천 18곳·근거 36건, 그쪽 `_validate_evidence_package` 통과). 기존 단위 테스트 13건
      통과, TTJ028·029·030 스모크 전량 회귀 없음.
- [x] **TTJ001 · 메인 대시보드 조회** — **stale 체크박스 정정(2026-09-12).** "백엔드 연결 대기"로
      남아 있었으나 실제로는 P9(PR #35)에서 이미 끝나 있었다 — `/home`이 쓰는
      `OpportunityAlerts`·`KoreaMap`·`ProposalTable`이 전부 `lib/api/{opportunities,proposals}.ts`를
      호출하고, 그 파일들은 P9 때 실API 연결로 바뀌었다(코드 확인). 실키로 라이브 재확인도 완료
- [x] **TTJ024 · 아이디어로 상품 만들기** — `POST /api/opportunities/{id}/to-proposal`. 내가 근거를 넘기고 팀원2가 받는다.
      완료 기준: 선제형에서 찾은 근거가 최종 상품까지 유지됨
      **팀원1 몫 완료 2026-09-01** (`app/opportunities/{router,service,schema}.py`) — `app/proposals/`(팀원2 몫,
      `POST /api/proposals`가 `sourceCardId`를 어떻게 받을지)는 여전히 미착수, 체크는 팀원1 범위 완료 기준으로
      처리했다. 상세는 `functional-spec.md` F-O4 "TTJ024 구현" 절 · `api-contract.md` 해당 절.
- [ ] **TTJ047 · 테마 조건 재검증** — 검증 로직은 내 `PLACE_THEME`, 호출 시점은 팀원2의 코스 편집 화면
- [x] **TTJ058 · 근거 없는 문장 탐지** — 근거 ID 대조는 내 쪽, 문장 생성은 팀원2
      **1차 규칙 기반 구현 완료 2026-09-19** — 추천 이유를 `attribution.build_reasons()`로 채우고 핵심 3필드 수치 검사(`quality.mask_unsupported_numbers`)를 적용. 문장 단위 3분류·고유명사 대조는 미구현(`functional-spec.md` F-Q1 참고)
- [ ] **TTJ064 · AI 실행 로그** — `LLM_RUN_LOG`. **API 키·개인정보 마스킹 필수**
- [x] **TTJ066 · 응답시간 기준** — 목표 응답시간을 정하고, 오래 걸리는 작업은 진행 상태를 보여줄 것
      **팀원1 몫 완료 2026-09-10** (브랜치 `feat/p8-ttj066-response-time`) — 대시보드
      조회(`trends/`·`opportunities/`)·RAG 검색(`rag/search.py`·`evidence.py`) 실측
      결과 둘 다 이미 F-Q4 목표(2초/3초) 안(대시보드 0.05초 이내, RAG 검색 실키 임베딩
      포함 1초 이내)이라 캐싱·K 축소 코드는 추가하지 않았다. `gemini_provider.py`에
      없던 타임아웃(`TIMEOUT_GENERATION_SEC=30`/`EMBEDDING_TIMEOUT_SEC=10`, 신설)을
      추가해 "타임아웃 시 재시도 또는 오류 안내" 완료 조건이 실제로 성립하게 했다.
      **상품 3안 생성·문서 생성 응답시간(팀원2 몫)은 손대지 않았다** — `app/proposals/`·
      `app/documents/`는 이번에도 건드리지 않음. 상세는 `functional-spec.md` F-Q4
      "구현 정정" 절.

### P9 · 프론트 연동 (백엔드가 나온 뒤)

- [x] `apps/web/lib/api/*.ts`의 `USE_MOCK` 분기 제거 (내 담당: trends, opportunities, regions)
      **PR #35(2026-09-09)로 실경로 매핑 완료 — 분기 자체는 의도적으로 안 지웠다.**
      화면 검토용으로 `mocks/{trends,opportunities}.ts`를 남겨 두는 게
      `frontend-progress.md`의 기존 결정이라, 항목 취지(실 API로 정상 동작)는
      충족됐다고 보고 체크. **데모 전 필수**: `.env.local`에
      `NEXT_PUBLIC_DATA_SOURCE=api` 설정 확인(미설정=mock, 경고 없음).
- [x] `GET /api/health` 추가 — 공공API 연결 상태 (정상 / 캐시 표시 중 / 끊김)
      **엔드포인트는 이미 있었다**(`apps/api/app/main.py`) — "추가"가 아니라
      PR #35에서 프론트 필드 매핑만 고쳤다(`{status,env}` ↔ `{state,checkedAt}`
      불일치). degraded(캐시 표시 중) 구분은 서버가 근거를 안 줘서 ok/down
      둘로만 매핑 — 필요해지면 별도 항목
- [x] "근거 완전성 %" 계산을 프론트(`lib/evidenceCoverage.ts`)에서 서버로 이관 — 문서 생성 시점의 값이 고정돼야 하기 때문
      **팀원1 몫 완료 2026-09-10** (브랜치 `feat/p9-evidence-coverage`) — `app/rag/coverage.py`
      신규(`compute_evidence_coverage()`, DB를 모르는 순수 함수) + `rag/schema.py`에
      `CourseItemEvidenceStatus`·`EvidenceCoverage` 타입 2종 **추가**(기존 정의 불변).
      새 테이블·마이그레이션 없음. 상세는 `functional-spec.md` F-R10.
      검증: `scripts/evidence_coverage_smoke.py`(순수 함수라 DB 불필요, 5항목 전부 통과).
      **남은 건 팀원2 몫** — `app/proposals/`·`app/documents/`에서 이 함수를 호출해
      문서 생성 응답/저장에 연결하고, 연결 후 `apps/web/lib/evidenceCoverage.ts`와 그걸
      쓰는 프론트 계산 로직을 제거하는 것(P9 나머지 두 항목과 함께).

### P10 · 배포 접근 제한

**로그인(`/login`)과는 다른 문제다.** 로그인은 개인화용이고, 이건 외부인 차단용이다.
`deployment-spec.md` 12장이 미결로 남겨둔 항목 — 443 포트가 `0.0.0.0/0`이라 **URL만 알면 누구나** LLM 생성 API를 호출할 수 있고, 공공API 하루 1,000건 한도와 LLM 토큰 비용이 그대로 노출된다.

- [ ] Caddy basic auth — 심사 기간 중 접근 제한. 심사 일정 확정 후 결정
- [ ] 생성 계열 엔드포인트에 호출 빈도 제한 — 로그인을 넣더라도 이게 없으면 남용은 그대로다

---

## 5. 진행 요약

| 단계 | 항목 수 | 완료 | 포함 요구사항 |
|---|---|---|---|
| P0 공공API 활용신청 | 8 | **8**(2026-09-12, 2건은 데모 범위상 불필요로 재분류) | — (1장, 코드보다 선행) |
| P1 기반 골격 | 9 | 8 (+1 부분) | TTJ005 |
| P1-A 계정·권한 | 9 | 9 | TTJ067~071 |
| P2 지역 마스터 | 5 | 4 (+1 부분) | TTJ002, 012 |
| P3 공공API 수집 | 6 | **6** | TTJ006~011 |
| P4 전처리 | 4 | **1** | TTJ013~016 |
| P5 선제형 기획 | 8 | **7** | TTJ017~023, 025 |
| P6 RAG 검색 | 7 | **4** | TTJ026~030, 032, 033 |
| P7 매칭·품질 | 3 | **1** | TTJ055, 056, 061 |
| P8 공동 작업 | 7 | 1 (팀원1 몫만, TTJ024) | 합의 선행 |
| P9 프론트 연동 | 3 | **3**(팀원1 몫. proposals/documents 저장 연결은 팀원2 몫으로 별도 남음, 이슈 #11) | 백엔드 이후 |
| P10 배포 접근 제한 | 2 | 0 | 로그인과 별개 문제 |

작업이 끝나면 **위 체크박스와 이 표를 함께 갱신한다.**

---

## 6. 결정 기록

같은 논의를 반복하지 않기 위해 이 문서를 진행하며 내린 결정을 남긴다.

| 날짜 | 결정 | 이유 |
|---|---|---|
| 08-14 | TTJ012(지역코드 정규화)를 수집보다 먼저 | `REGION` 테이블 없이는 수집 데이터를 연결할 대상이 없다. 요구사항의 분류와 실제 실행 순서가 다른 경우 |
| 08-14 | 팀원2 영역은 실행 항목이 아니라 "금지선 목록"으로만 관리 | 남의 할 일을 내가 정의하면 나중에 충돌한다 |
| 08-14 | 로그인은 화면만 만들고 실제 인증은 안 함 | 인증은 담당자별 폴더 소유를 가로지르는 유일한 횡단 관심사다. 넣으면 팀원2의 모든 엔드포인트 계약이 함께 바뀐다. 상세는 `frontend-progress.md` 결정 기록 |
| 08-14 | 배포 접근 제한(P10)을 로그인과 분리 | 필요한 건 사용자 신원 확인이 아니라 외부인 차단이다. Caddy basic auth + 호출 제한이 정답이고 훨씬 싸다 |
| 08-14 | **위 "로그인은 화면만" 결정을 뒤집고 실제 계정 체계 도입 (P1-A)** | 기관·담당자를 자유 텍스트로 받으면 표기가 흔들려 TTJ003·TTJ049가 동작하지 않는다. 지역명에 `REGION_ALIAS`를 둔 것과 같은 문제를 사람에만 적용하지 않았다. 백엔드가 0줄인 지금이 가장 싸다 — 상세는 `requirements.md` 5장 |
| 08-14 | 결재·승인 워크플로는 넣지 않음 | 지자체는 온나라에서 이미 결재한다(이중 결재). 우리 승인은 법적 효력이 없고, **승인 전에도 PDF로 뽑아 갈 수 있어 절차가 우회된다.** 막으면 초안 공유라는 정상 사용까지 막힌다 |
