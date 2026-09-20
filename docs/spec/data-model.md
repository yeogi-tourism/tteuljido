# 데이터 모델 / ERD (뜰지도)

> **저장소: PostgreSQL + pgvector 단일 구성** (2026-08-09 확정, 6장 참고). 나머지 미확정 항목도 6장에.
> ~~`backend-structure.md`가 "DB 확정 전이라 `model.py` 없음"으로 남겨둔 부분을 채운다~~ →
> **그 문구는 사라졌다** (2026-08-19). DB는 구축까지 끝났고 마이그레이션도 적용돼 있다.
> 이 문서는 이제 **실제 스키마의 정본**이며, 어긋나면 문서를 먼저 고치고 마이그레이션을 만든다.
> 근거: `docs/requirements.md` TTJ001~071, `docs/spec/api-contract.md`, `docs/spec/screen-design.md`.
> 작성일 2026-08-09.

---

## 0. 저장소 구성

| 저장소 | 담는 것 | 이유 |
|---|---|---|
| **PostgreSQL + pgvector** | 아래 ERD 전체 + 청크 임베딩 벡터 | 관계 조회(장소↔테마↔근거)가 핵심. 메타필터+벡터검색을 한 쿼리로 (TTJ028) |
| **파일/오브젝트** | 없음 | PDF는 브라우저 인쇄, 사진은 공공API URL 참조만 (4.3 결정) |

> 외부 벡터DB 도입 안 함 — 근거는 6장 ①. 배포 단위는 API 서버 + PostgreSQL 둘뿐.

---

## 1. ERD — 전체

```mermaid
erDiagram
    ORGANIZATION ||--o{ APP_USER : "소속"
    ORGANIZATION ||--o{ PROPOSAL : "회사 데이터"
    APP_USER ||--o{ APP_SESSION : "로그인 세션"
    APP_USER ||--o{ PROPOSAL : "작성자"
    APP_USER ||--o{ PROPOSAL_VERSION : "변경자"

    REGION ||--o{ REGION_ALIAS : "표기 통합"
    REGION ||--o{ REGION_LEGACY_CODE : "옛 코드 대응 (TTJ014)"
    REGION ||--o{ PLACE : "속함"
    REGION ||--o{ PLACE_HUB : "중심 관광지 순위"
    REGION ||--o{ PLACE_RELATION : "연관 조회 지역"
    REGION |o--o{ PLACE_THEME : "테마 태그 지역"
    REGION ||--o{ METRIC_SNAPSHOT : "측정 대상"
    REGION ||--o{ OPPORTUNITY_CARD : "대상 지역"
    REGION ||--o{ PROPOSAL : "대상 지역"

    PLACE |o--o{ PLACE_THEME : "테마 태그 (A7·A8은 장소가 없어 NULL)"
    PLACE ||--o{ PLACE_CHUNK : "청킹"
    PLACE |o--o{ PLACE_RELATION : "중심-연관 (매칭된 것만)"
    PLACE |o--o{ PLACE_HUB : "중심 순위 (매칭된 것만)"
    PLACE ||--o{ COURSE_ITEM : "일정에 배치"
    PLACE ||--o{ OPPORTUNITY_PLACE : "근거 장소"
    PLACE ||--o{ PLACE_MEDIA : "사진·다국어"
    PLACE |o--o{ PLACE_MATCH_LOG : "병합·재매칭 내역 (TTJ013)"

    API_FETCH_LOG |o--o{ METRIC_SNAPSHOT : "수집 출처 (파생지표는 없음)"
    API_FETCH_LOG ||--o{ EVIDENCE : "근거 출처"

    OPPORTUNITY_CARD ||--o{ OPPORTUNITY_PLACE : "근거"
    OPPORTUNITY_CARD ||--o{ NOTIFICATION : "알림"
    OPPORTUNITY_CARD ||--o| PROPOSAL : "상품으로 전환"

    PROPOSAL ||--o{ PROPOSAL_CANDIDATE : "3안"
    PROPOSAL ||--o{ PROPOSAL_VERSION : "수정 이력"
    PROPOSAL ||--o{ DOCUMENT : "문서 생성"
    PROPOSAL ||--o| PROMO_CONTENT : "홍보물"

    PROPOSAL_CANDIDATE ||--o{ COURSE_ITEM : "일정"

    COURSE_ITEM ||--o{ EVIDENCE : "장소 근거"
    OPPORTUNITY_PLACE ||--o{ EVIDENCE : "지표 근거"

    PROMPT_TEMPLATE ||--o{ LLM_RUN_LOG : "사용 버전"
    PROPOSAL ||--o{ LLM_RUN_LOG : "생성 요청"
```

> 관계선이 많아 보이지만 실제 축은 4개다: **계정(팀원1)** / **지역·장소 마스터(팀원1)** / **기회카드(팀원1)** / **기획·문서(팀원2)**.
> `EVIDENCE`와 `API_FETCH_LOG`가 두 축을 가로지르는 공용 축이고, `ORGANIZATION`은 기획·문서 전체를 회사 단위로 가른다.

---

## 1-A. 엔티티 정의 — 계정 *(2026-08-14 신설)*

TTJ067~071. 근거와 제외 항목은 `requirements.md` 5장.
**테이블명을 `USER`가 아니라 `APP_USER`로 둔다** — `user`는 PostgreSQL 예약어라 매 쿼리에 따옴표가 필요해진다.

### ORGANIZATION — 회사 (계약 단위)
TTJ067. **운영자가 시드로 등록한다. 생성 API 없음.**

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` | PK | |
| `code` | varchar UQ | **회사코드** (`DEMO`). 로그인 시 대소문자 무시 → **저장·비교 모두 대문자로 정규화** |
| `name` | varchar | 한국관광공사 |
| `org_type` | enum | `gov` `dmo` `agency` `durae` — 산출물 기본 묶음이 갈린다 (`requirements.md` 4.2) |
| `ldong_code` | varchar(5) | 관할 지역 — **법정동 시군구 5자리** (예: `26500` 수영구 — 시연 조직 `DEMO`의 기본 지역). 로그인 직후 지역 셀렉터 **초기값일 뿐 제약 아님** — `REGION`은 공용 데이터라 `GET /api/regions`로 아무 지역이나 고를 수 있다 (TTJ002) |
| `status` | enum | `active` `suspended` |
| `created_at` | timestamptz | |

### APP_USER — 직원 계정
TTJ068~070.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `org_id` | PK / FK | |
| `login_id` | varchar | **회사 안에서만 유일** — 유니크는 `(org_id, login_id)` |
| `password_hash` | varchar | **해시만 저장. 원문·복호화 가능 형태 금지** (TTJ070) |
| `name` | varchar | 표시명 |
| `department` | varchar | 관광진흥과 — **회사가 아니라 사람에 붙는다** (같은 군청의 타 부서를 별개 회사로 만들지 않기 위해) |
| `title` | varchar | 과장·주임 — **표시용 직함. 권한이 아니다** |
| `role` | enum | `admin` `member` 2개뿐 |
| `status` | enum | `active` `suspended` |
| `must_change_password` | bool | 임시 비밀번호 상태. **true면 비밀번호 변경 외 모든 기능이 403** |
| `last_login_at` | timestamptz null | |
| `created_at` | timestamptz | |

유니크: `(org_id, login_id)` → 회사가 다르면 같은 아이디(예: `admin`)가 공존할 수 있다

> **문서 발신 명의는 저장하지 않고 조합한다.** `ORGANIZATION.name` + `APP_USER.department` + `title` + `name`
> → "한국관광공사 지역균형관광팀 과장 정○○". 별도 컬럼으로 굳히면 직급이 바뀔 때 과거 문서와 어긋난다.

> **비밀번호 해시는 어떤 조회 API로도 나가지 않는다.** 스키마 정의 단계에서 응답 모델을 분리해 둘 것 —
> ORM 객체를 그대로 반환하는 실수가 이 필드에서 가장 치명적이다.

### APP_SESSION — 로그인 세션 *(2026-08-19 문서 반영 — 구현은 진작 있었다)*
TTJ068, F-A2.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `token_hash` | varchar(64) **PK** | 토큰 **원문을 저장하지 않는다.** `secrets.token_urlsafe(32)`(256비트 난수)의 sha256 |
| `user_id` | FK → `APP_USER` (idx) | `ondelete=CASCADE` |
| `created_at` / `expires_at` | timestamptz | 유효기간 12시간 (`SESSION_TTL_HOURS`) |

> **서명 쿠키가 아니라 서버측 테이블인 이유는 회수 가능성이다.** 계정을 중지시키면 기존 세션도 즉시
> 끊어야 하는데(T-A-13), 서명 쿠키는 만료 전까지 회수할 방법이 없다. **그래서 `SESSION_SECRET` 같은
> 서명 키가 이 서비스에는 존재하지 않는다** — 여러 문서가 한동안 그 환경변수를 실재하는 것처럼
> 적고 있었다(2026-08-19 일괄 정정).
>
> 해시로 저장하는 이유는 비밀번호와 같다 — DB가 새도 그 값으로는 로그인할 수 없다. 다만 매 요청
> 조회하므로 bcrypt는 너무 느리고, 토큰 자체가 난수라 sha256으로 충분하다.

### LOGIN_ATTEMPT — 연속 실패 잠금 *(2026-08-19 문서 반영)*
F-A1.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` | PK | |
| `org_code` / `login_id` | varchar | 유니크 `(org_code, login_id, client_ip)` — 잠금은 IP 단위 [2026-09-19] |
| `updated_at` | timestamptz | 마지막 실패 시각. 30일 넘은 행 정리·IP 단위 상한(`LOGIN_IP_MAX_ACCOUNTS`)에 쓴다. 마이그레이션 `20260919_1100` |
| `client_ip` | varchar(45) | 접속 IP(기본 빈 문자열). 마이그레이션 `20260919_1000` |
| `failed_count` | int | `LOGIN_LOCK_THRESHOLD`(10) 도달 시 잠금 |
| `locked_until` | timestamptz null | `LOGIN_LOCK_MINUTES`(10) 뒤 해제 |

> **계정이 없어도 행을 만든다.** 존재하는 계정만 잠기면 "잠겼다"는 사실 자체가 계정 존재를 알려준다.
> 그래서 `APP_USER`를 FK로 걸지 않고 `(org_code, login_id)` 문자열 쌍으로 센다.

---

## 2. 엔티티 정의 — 팀원1 (데이터·RAG 축)

### REGION — 지역 마스터
TTJ002, TTJ012. **법정동 코드 그대로 사용, 자체 코드 안 만듦.**

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` | PK | |
| `ldong_code` | varchar(5) UQ | **법정동 시군구 5자리** (`51110`). 정본 |
| `area_name` | varchar | 강원특별자치도 |
| `sigungu_name` | varchar | 춘천시 |

유니크: `ldong_code`

**시도 코드는 컬럼으로 두지 않는다** — `ldong_code[:2]` 가 곧 시도(`51`)다.
파생값을 컬럼으로 굳히면 둘이 어긋날 수 있는 경로가 생긴다.

> **2026-08-17 변경.** 구 한국관광공사 코드(`area_code=32`, `sigungu_code=1`)를 버렸다.
> 그 체계는 A1 v4.4 에서 코드표(`areaCode2`)가 삭제됐고, **A2·A3·A4·A5·A13·A14·A15 는 애초에 받지 않는다** —
> F-O1 기회 점수의 입력 네 개가 전부 그 7종에서 나온다. 자세한 경위는 `external-api-spec.md` 5장.
>
> 호출 시 변환은 슬라이싱뿐이다:
> `lDongRegnCd = ldong_code[:2]` · `lDongSignguCd = ldong_code[2:]` (A1 계열) /
> `areaCd = ldong_code[:2]` · `signguCd = ldong_code` (지표 계열)

### REGION_ALIAS — 지역 표기 별칭
TTJ012. API마다 다른 표기("강원도"/"강원특별자치도"/"강원")를 하나로 흡수.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `region_id` | PK / FK | |
| `alias` | varchar | 원본 표기 |
| `source_api` | varchar | 어느 API에서 온 표기인지 (`A7`/`A8`) |

> **별칭에 구·신 명칭만 넣으면 A8이 통째로 안 붙는다** [실측 2026-08-19, TTJ010].
> A8 `sigun`은 **2글자 약칭**(`강원 고성군`)이라 144개 코스 전부 매칭 실패였고, A7 `doNm`은
> 구·신이 **한 데이터셋에 혼재**한다(춘천 캠핑장 `강원도` 35 + `강원특별자치도` 14).
> 시도 17종의 약칭을 추가해 A8 144/144 · A7 3,049/3,090이 됐다. 광주·전남 통합 때문에
> `광주`·`광주광역시`·`전남`·`전라남도`가 모두 `전남광주통합특별시`로 모인다 —
> 매칭은 시도+시군구명을 함께 보므로 오매칭은 나지 않는다.

### REGION_LEGACY_CODE — 옛 지역코드 대응표
TTJ014. 2026년 행정구역 개편(전남+광주 통합) 이전 옛 법정동코드 → 현재 `REGION`.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` | PK | |
| `legacy_ldong_code` | varchar(5) UQ | 옛 법정동코드(`46720`) |
| `legacy_name` | varchar | 옛 시군구명(수집 원본에서 그대로 옮김) |
| `region_id` | FK | 현재 `REGION` |
| `note` | varchar | 매핑 사유 |

유니크: `legacy_ldong_code`. **27건뿐이다** — 전남 22개 시군구(46xxx) + 광주 5개 구(29xxx),
시군구 "단위" 자체가 유지된 채 상위 시도만 바뀐 진짜 1:1 리네임만 담는다.

> **화성시 분구(옛 1개→새 4개)·인천 구역 재획정(옛 3개→새 4개)은 여기 없다.** 경계 자체가
> 바뀌어 옛 지역 하나의 값을 새 지역 여러 개로 나눌 근거가 없다 — 매핑을 시도하는 것 자체가
> 근거 없는 값을 만드는 길이라(R2) 이 표에 넣지 않았다. 이 8곳은 `app/regions/legacy_codes.py`의
> `STRUCTURAL_REORG_UNMAPPABLE`에 사유만 남고, `visitor_change_rate`는 영구 `no_data`다.
>
> **코드가 아니라 이름으로 만든 표다.** TTJ015가 이미 실측 확인했듯 코드 접미어 보존은
> 우연이다 — 곡성 `46720`→`12720`은 뒤 3자리가 같지만 광양 `46230`→`12190`, 고흥
> `46770`→`12740`은 다르다. `app/regions/legacy_codes.py`가 실제 대응 표(하드코딩, 역사적
> 사실이라 재조회 불필요) + 근거(2025-07 `API_FETCH_LOG.raw_response` 원본에서 옛
> `signguCode`/`signguNm` 직접 대조, 2026-08-24 실측)를 담는다.
>
> 용도는 **과거 옛 코드 데이터의 지역 재귀속 하나뿐**이다 — `REGION_ALIAS`(현재도 쓰이는
> 이름 표기 차이 흡수)와 헷갈리지 않게 별도 테이블로 뒀다.

### PLACE — 관광지 마스터
TTJ009~011, TTJ013. `content_id`가 중복 제거 1순위 기준. **A1(국문 관광정보) 전용이다** — 아래 참고.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `region_id` / `fetch_log_id` | PK / FK | |
| `content_id` | varchar(20) UQ **NOT NULL** | 공공API 콘텐츠 ID — **LLM 생성 장소 검증 키** (TTJ032) |
| `content_type_id` | varchar(4) | 원본 보존 (12/14/28/32/39) |
| `category` | enum | `관광지`(12·14) `음식`(39) `숙박`(32) `체험`(28) |
| `name` / `name_normalized` | varchar(200) | 정규화 규칙은 `app/places/naming.py`. A4·A5 매칭 키이자 유사도 중복제거 보조 기준 |
| `addr1` / `addr2` / `tel` | varchar null | |
| `lat` / `lng` | numeric(12,8) | `mapy` / `mapx`. 직선거리 계산용 (TTJ040) |
| `first_image` / `cpyrht_div_cd` | varchar null | 목록이 주는 **대표 이미지 1장**과 그 저작권 구분. 사진 세트 전체는 `PLACE_MEDIA`(TTJ011) |
| `lcls_systm1~3` | varchar null | 신분류체계. 구 `cat1~3`은 26년 폐기 예정이라 저장 안 함 |
| `modified_time` | varchar(14) | 원본 문자열 그대로 — TTJ016 증분 갱신(`areaBasedSyncList2`)에 되돌려 보낼 값 |
| `merged_from_ids` | jsonb | 병합으로 흡수된 쪽의 `content_id` 목록 (TTJ013). **GIN 인덱스가 걸려 있고 TTJ032가 이 컬럼도 함께 봐야 한다** — 병합된 ID를 "존재하지 않는 장소"로 판정하면 실재하는 장소를 거부하게 된다. 🚨 **다만 실측(TTJ032, 2026-09-03)으로 재수집이 병합을 되돌린다는 것이 드러났다** — 아래 참고 |

> 🚨 **[TTJ032 실측 2026-09-03] 재수집이 TTJ013 병합을 조용히 되돌린다.**
> `dedupe.py`는 흡수된 행을 실제로 `db.delete()` 하지만, 그 뒤 `collect_places`가
> 다시 돌면 A1이 같은 `contentId`를 다시 주므로 **행이 재삽입된다** — 대표 쪽
> `merged_from_ids`엔 병합 기록만 남은 채로. 실측: `2787559`·`3353336` 두 행이
> `created_at` **2026-08-24**(TTJ016 스케줄러 실행일)로 살아 있다. 병합은
> 2026-08-19였다.
>
> **드러나는 증상 두 가지.** ①`PLACE` 중복이 되살아난다(435행 중 `name_normalized`
> 중복 2쌍 = 정확히 이 두 쌍). ②TTJ032의 병합 이력 조회 분기가 «죽은 코드»처럼
> 보인다 — 옛 ID가 1단계(`content_id` 직접 조회)에서 그냥 걸리기 때문인데, 그건
> 병합 이력을 봐서가 아니라 병합이 무효라서다.
>
> 고치려면 `collect_places`가 «이 `content_id`는 이미 병합으로 흡수됐다»를 보고
> 재삽입을 건너뛰거나, 매 수집 후 `dedupe`를 다시 돌려야 한다(`app/jobs/collect.py`
> 순서 문제). **`places/`(TTJ013·016) 소유라 TTJ032에서 고치지 않았다.**
| `data_completeness` | numeric | 결측 정도 (TTJ014) |
| `last_fetched_at` | timestamptz | 최신성 점수 산출 입력 + 같은 날 재수집 스킵 판정 |

> **`content_id`가 NOT NULL인 것이 이 테이블의 존재 이유다** [2026-08-18].
> A4·A5(티맵 내비 데이터)의 장소는 여기 들어오지 않는다. `PLACE`에 있다 = A1에 실재한다가
> 성립해야 TTJ032(생성 장소 검증)가 보장된다. 15(축제)·25(여행코스)·38(쇼핑)도 category enum에
> 대응값이 없어 적재하지 않는다 — 원본은 `API_FETCH_LOG.raw_response`에 남는다.

### PLACE_HUB — 시군구 중심 관광지 순위 (A4)
TTJ009, TTJ021. **2026-08-18 신설.** `baseYm` 기준 그 시군구의 중심 관광지 1~100위.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `region_id` / `fetch_log_id` | PK / FK | |
| `place_id` | FK **null 허용** | 명칭 매칭 성공 시에만. 수집 직후 36/100 → **TTJ013 재매칭 후 45/100** |
| `match_method` | varchar(20) null | *2026-08-19 추가 (TTJ013).* 무엇으로 붙였는지 — `exact_name`·`alias_name`·`token_subset`·`similarity`. NULL이면 못 붙인 것 |
| `base_ym` | varchar(6) | 유니크 키에 포함 — **덮어쓰지 않고 달마다 쌓는다.** 순위 변동이 TTJ021 입력 |
| `hub_tats_cd` | varchar(32) | 티맵 POI 코드. 이 테이블의 사실상 식별자 |
| `hub_name` / `hub_name_normalized` | varchar(200) | |
| `hub_rank` | int | 1~100 |
| `lcls_name` / `mcls_name` | varchar null | `관광지`/`숙박` · `문화관광`·`레저스포츠` 등 |
| `lat` / `lng` | numeric null | `mapY` / `mapX` |

유니크: `(base_ym, region_id, hub_tats_cd)`

> **A5와 합치지 않는 이유** — A4 중심 100곳과 A5 중심 40곳의 교집합이 25곳뿐이고(춘천),
> **곡성군은 A4가 0건인데 A5는 168행**이다. A4를 중심의 정의로 삼으면 소규모 지역의 연관
> 관계가 통째로 사라진다 (`external-api-spec.md` A4·A5 실측 절).

### PLACE_THEME — 장소 테마 태그
TTJ010, TTJ028. 장소:테마 = 다:다. **구현 완료 2026-08-19** (`app/places/models.py::PlaceTheme`,
마이그레이션 `20260819_0346_place_theme_table.py`).

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `fetch_log_id` | PK / FK | |
| `region_id` | FK **null 허용** | A7의 `sigunguNm` 결손 41/3,090 (세종 읍면동 표기 포함) |
| `place_id` | FK **null 허용** | A6·A11·A16은 `contentId` 직결, A8은 항상 NULL(코스라 장소가 없다). **A7은 "항상 NULL"이 아니었다** — 아래 |
| `match_method` | varchar(20) null | *2026-08-19 추가 (TTJ013).* `content_id`(A6·A11·A16 직결) 또는 재매칭 규칙명 |
| `theme` | enum | `웰니스` `반려동물` `무장애` `걷기` `캠핑` |
| `source_api` | varchar(4) | `A6`/`A7`/`A8`/`A11`/`A16`. **테마마다 출처 필수** — 미확인 테마는 행 자체를 만들지 않음 (TTJ020, 038) |
| `source_content_id` | varchar(40) | A6·A11·A16=`contentId` · A7=고캠핑 자체 ID · A8=`crsIdx`(코스) |
| `source_name` / `source_name_normalized` | varchar(200) | A7·A8은 `PLACE`가 없으므로 **이 이름이 정본**이다 |
| `source_area_name` / `source_sigungu_name` | varchar(50) null | A7·A8의 원본 지역 표기 (매칭 실패해도 보존) |
| `sub_theme_code` / `sub_theme_name` | varchar null | A11 `wellnessThemaCd`(EX0501~0507) · A8 `brdDiv`(DNWW/DNBW) · A7 업종 · A16 `acmpyTypeCd` |
| `detail` | JSONB null | 출처별 고유 속성(A7 업종·입지·반려동물출입, A8 거리·난이도·GPX, A16 동반 조건). 컬럼으로 펴면 다섯 출처의 합집합이 되어 대부분 NULL이 된다 |
| `lat` / `lng` | numeric null | **A8은 좌표를 주지 않는다**(GPX 경로만) |
| `verified` | bool | false면 상품 생성에 사용 금지. **지금은 전부 true** — 추론 태깅 경로가 없다 |

유니크: `(theme, source_api, source_content_id)` — 같은 장소가 여러 테마를 가질 수 있어
장소가 아니라 (테마, 출처, 출처 식별자)로 잡는다 (실측: 춘천 남이섬·강아지숲 등이 `무장애`+`반려동물`).

> **`place_id`가 nullable인 이유가 `PLACE_RELATION`과 다르다** [실측 2026-08-19].
> A4·A5는 명칭 매칭률 25%가 상한이라 nullable이었지만, **A6·A11·A16은 A1과 같은
> `contentId`라 명칭 매칭 자체가 필요 없다.** 못 붙는 행은 전부 `PLACE`가 애초에 안 담는
> 관광타입이다 — 춘천 A6 미매칭 14건 = `contenttypeid=38`(쇼핑) 14건과 정확히 일치.
> 반면 **A7은 같은 이름의 `contentId`를 주지만 A1과 겹치지 않는 별도 ID 공간**이고
> (3,090건 전량 미매칭) **A8은 장소가 아니라 코스**라, 이 둘은 구조적으로 영원히 NULL이다.
> 그래서 A7·A8 행은 `source_name`·`lat`/`lng`·`detail`만으로 스스로 완결되게 저장한다.

> 🚨 **"A7은 구조적으로 영원히 NULL"은 틀렸다** [실측 2026-08-19, TTJ013].
> ID가 안 붙는 것은 맞지만 **이름으로는 붙는다.** A1은 고캠핑장을 `contentTypeId=32`(숙박)로
> 담고 있어서, TTJ013 재매칭이 **A7 캠핑장 21곳을 `PLACE`에 연결**했다(`청평사 국민여가
> 캠핑장`·`도림사오토캠핑리조트` 등, 좌표 대조 0~232 m). ID 공간이 다르다는 사실에서
> "그러므로 연결할 수 없다"를 도출한 것이 오류였다 — **ID가 없으면 이름이 남는다.**
> 반대로 A8은 여전히 구조적으로 0이다(장소가 아니라 코스이고 좌표도 없다).

> **A7·A8·A11은 `COLLECT_TARGET_REGIONS`를 무시하고 전국을 적재한다.** 셋 다 지역
> 파라미터가 없어 전국을 받아 거르는 구조라 **버려도 호출 수가 같고**, 총량도 작다
> (3,090 / 144 / 169). 결정적인 이유는 따로 있다 — **춘천·곡성엔 두루누비 코스가 0건**이라
> 대상 지역만 저장하면 `걷기` 테마가 한 행도 안 생겨 TTJ010 완료 기준을 못 맞춘다.

### PLACE_RELATION — 중심·연관 관광지 (A5)
TTJ009, TTJ021. **방향이 있다** — `center` → `related`이고 역은 성립하지 않는다.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `region_id` / `fetch_log_id` | PK / FK | `region_id` = 중심 관광지가 속한 시군구(=조회한 지역) |
| `base_ym` | varchar(6) | 유니크 키 포함 — 달마다 쌓는다 |
| `center_tats_cd` / `center_name` / `center_name_normalized` | varchar | **원본이 정본.** 인덱스가 걸려 있어 PLACE 매칭과 무관하게 역추적된다 |
| `center_place_id` / `center_match_method` | FK **null 허용** / varchar(20) null | 명칭 매칭 성공 시에만. 수집 직후 1,088/1,566 → **TTJ013 후 1,347/1,566** |
| `related_tats_cd` / `related_name` / `related_name_normalized` | varchar | |
| `related_place_id` / `related_match_method` | FK **null 허용** / varchar(20) null | 〃 559/1,566 → **713/1,566** |
| `related_region_id` / `related_signgu_cd` | FK null / varchar(5) | **연관이 타 시군구인 경우가 많다** — 춘천 118/1,398, **곡성 101/168(60%)** |
| `rank` | int | 1~50. **유형별이 아니라 중심별 통합 순위다** [실측 2026-08-18] |
| `relation_type` | enum | `관광지` `음식` `숙박` — A5 `rlteCtgryLclsNm` 실측값 [확정 2026-08-17]. `관광` 아님 |
| `category_mid` / `category_small` | varchar null | `rlteCtgryMclsNm` / `rlteCtgrySclsNm` |

유니크: `(base_ym, center_tats_cd, related_tats_cd)`

> **`center_place_id`·`related_place_id`가 nullable인 것은 설계다** [2026-08-18 실측 근거].
> A1(`contentId`)과 A5(32자리 해시)는 조인되지 않아 명칭 매칭에 의존하는데 **매칭률이
> 25% 언저리에서 멈춘다**(춘천 연관 93/417). 정규화 문제가 아니라 A1에 그 장소(동네 식당·
> 카페·버스터미널)가 애초에 없는 것이다. NOT NULL로 잡으면 데이터의 3/4가 적재 단계에서
> 사라지므로, **원본 코드·명칭을 함께 저장하고 FK는 붙는 것만 붙인다.** 매칭 로직이
> 좋아지면(TTJ013) 재수집 없이 UPDATE로 채운다.
>
> **그 UPDATE를 2026-08-19에 실제로 돌렸다 (TTJ013).** 중심 69.5%→86.0%, 연관
> 35.7%→45.5%. 올라간 몫의 대부분은 **`(춘천)`·`[백년가게]` 같은 괄호 주석**과
> **지역명 접두**였다 — `청평사`↔`청평사(춘천)`, `춘천수변공원`↔`춘천시 수변공원`.
> 즉 25% 상한의 일부는 커버리지 차이가 아니라 **표기 차이였고, 수집기가 정확 일치
> 하나만 보고 있었다.** 남은 미매칭(연관 853건)은 여전히 A1에 없는 장소들이다.

### PLACE_MEDIA — 사진·다국어
TTJ011, TTJ055, TTJ056. **구현 완료 2026-08-19** (`app/places/models.py::PlaceMedia`,
마이그레이션 `20260819_0506_place_media_table.py`).

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `fetch_log_id` | PK / FK | |
| `region_id` | FK **null 허용** | A9 촬영장소가 `"경북"`처럼 시도만 적힌 행이 있다 |
| `place_id` | FK **null 허용** | **셋 다 이름 매칭이다** — ID로 붙는 출처가 하나도 없다 (아래) |
| `media_type` | enum | `photo`(A9) `award_photo`(A12) `multilingual`(A10) |
| `source_api` | varchar(4) | `A9`/`A12`/`A10`. **출처 없이 만들어지는 행은 없다** |
| `source_content_id` | varchar(40) | A9=`galContentId`(사진 ID) · A12=`contentId`(`"ZXTDwv"` 6자리) · A10=`contentid`(숫자, **A1과 무관**) |
| `lang` | varchar(5) null | `multilingual`만 (`en`). 언어마다 서비스가 달라 `source_api`가 갈린다 |
| `title` / `title_normalized` | varchar(300) | A10은 **영문 제목 괄호 안 국문명**이 여기 들어간다 |
| `title_en` | varchar(300) null | A12 `enTitle` · A10 영문 원제 |
| `url` / `thumb_url` | varchar(500) null | A9 `galWebImageUrl` · A12 `orgImage`/`thumbImage` · A10 `firstimage` |
| `source` | varchar(200) null | 촬영자 (A9 `galPhotographer` · A12 `koCmanNm`). TTJ055 출처 표시 요건 |
| `shot_location` / `shot_location_en` | varchar null | A9 `galPhotographyLocation` · A12 `koFilmst`/`enFilmst` · A10 `addr1` |
| `shot_month` | varchar(6) null | `YYYYMM` |
| `keywords` / `keywords_en` | text null | 원문 그대로(쉼표 구분). A12는 **`koKeyWord`(대문자 W)**가 실제 필드명 |
| `cpyrht_div_cd` | varchar(10) null | `Type3`는 크롭·합성 금지. **A9는 이 필드가 없어 항상 NULL** |
| `source_area_name` / `source_sigungu_name` | varchar(50) null | 지역 매칭 실패해도 원본 표기 보존 |
| `match_method` | varchar(20) null | **값이 두 계열 섞인다(의도적).** TTJ011 수집기 = 어느 **필드**로 붙였나(`title`/`korean_in_parens`/`shot_location`) · TTJ013 재매칭 = 어느 **규칙**으로 붙였나(`exact_name`/`alias_name`/`token_subset`/`similarity`). 한쪽으로 통일하면 반대쪽 정보가 사라진다 |
| `relevance_verified` | bool | 자동 선택 가능 여부. **TTJ055가 판정 기준과 채우는 배치를 만들었다**(2026-09-04, `app/places/verify_media.py`) — 「제목·촬영지 경로 + 명칭 완전일치(`exact_name`/`alias_name`) + 출처 촬영지역 일치」 셋을 다 채울 때만 `true`. 실측 507/7,261행. **`collect_media` 재수집이 이 값을 `False`로 되돌리므로 수집 뒤 배치를 다시 돌려야 한다** |
| `detail` | JSONB null | 출처별 고유 속성(A12 수상내역, A10 영문 개요·관광타입 등) |

유니크: `(media_type, source_api, source_content_id)` — `PLACE_THEME`과 같은 형태다.
같은 사진이 여러 출처에 실릴 수 있어(A9 갤러리에 공모전 수상작이 섞여 온다) 장소가 아니라
(종류, 출처, 출처 식별자)로 잡는다.

> **`place_id`가 nullable인 이유가 `PLACE_THEME`과 또 다르다** [실측 2026-08-19].
> `PLACE_THEME`은 A6·A11·A16이 A1과 같은 `contentId`라 ID 직결이었지만, **여기는 셋 다
> ID로 안 붙는다.** A9는 장소 ID 자체가 없고(`galContentId`는 사진 ID), A12 `contentId`와
> **A10 `contentid`는 A1과 별도 ID 공간**이다. A10은 매뉴얼과 `external-api-spec.md`가
> "국문과 같은 체계"라고 적고 있었으나 실측 교집합이 0이다 — 청평사(춘천)가 A1 `125762`,
> A10 `264164`. **A7 고캠핑 함정의 재발이며, 이번엔 정본 문서까지 같은 오해를 담고 있었다.**
>
> 그래서 `place_id`는 **확정이 아니라 후보 링크**다. 무엇으로 붙였는지를 `match_method`에
> 남기고, "이 사진이 정말 그 장소의 것인가"는 `relevance_verified`가 따로 들고 있다 —
> **TTJ055의 "관련성 미확인 사진 자동 선택 금지"가 정책이 아니라 이 스키마의 기본값이다.**

> 🚨 **`place_id`도 재수집이 되돌린다** [실측 2026-09-04]. TTJ032가 `PLACE` 병합에서
> 발견한 회귀가 이 FK에서도 일어난다 — `PLACE_MATCH_LOG`에 TTJ013이 남긴 `place_media`
> 링크 **163건**(`alias_name` 144 · `token_subset` 19)이 기록돼 있는데 그 행들의
> `place_id`는 지금 전부 NULL이다. `collect_media.Upserter`가 갱신 시 `place_id`·
> `match_method`·`relevance_verified`를 통째로 덮어쓰기 때문이다. **고치지 않았다** —
> FK를 다시 쓰는 건 `PLACE_MATCH_LOG` 기록이 따라와야 하는 `dedupe.py`의 계약이고,
> TTJ055의 후보 조회는 저장된 `place_id`를 읽지 않고 출처 필드로 매번 다시 찾으므로
> 이 상태에서도 조용히 틀리지 않는다(`functional-spec.md` F-G3 구현 정정 8).

> **A9·A12는 `COLLECT_TARGET_REGIONS`를 무시하고 전국을 적재한다. A10은 지킨다.**
> A9는 지역 파라미터가 아예 없고 A12는 시도 2자리뿐이며, 전국 총량이 6,118건(7콜)·95건(1콜)이라
> 받아놓고 버려도 호출 수가 같다. 게다가 **A12는 춘천·곡성 수상작이 0건**이라 대상 지역만
> 저장하면 `award_photo`가 한 행도 안 생긴다 — A7·A8·A11 때와 같은 판단이다.

### PLACE_MATCH_LOG — 병합·재매칭 내역
TTJ013. **2026-08-19 신설** (`app/places/models.py::PlaceMatchLog`,
마이그레이션 `20260819_0634_place_match_log_and_match_method_columns.py`).
TTJ013의 완료 기준 "**병합 내역을 추적할 수 있다**"가 이 테이블이다.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `run_id` | PK / uuid | `run_id` = `python -m app.places.dedupe` 한 번의 실행. "이번 배치가 무엇을 바꿨나"를 이걸로 뽑는다 |
| `action` | enum | `merge`(PLACE 행을 지웠다) / `link`(비어 있던 FK를 채웠다) |
| `target_table` / `target_id` | varchar / uuid | 고쳐진 행. **`target_id`에 FK를 걸지 않는다** — `merge` 행은 방금 삭제한 `PLACE`를 가리키므로 FK를 걸면 가장 보존해야 할 기록이 함께 사라진다 |
| `target_field` | varchar null | `link`일 때 채운 컬럼 (`place_id`/`center_place_id`/`related_place_id`) |
| `target_source_id` / `target_name` | varchar null | 원본 식별자(`content_id`·`hub_tats_cd`·`source_content_id`)와 이름. **삭제 후에도 원본 ID로 추적**하기 위한 자리 (요구사항 "원본 ID 보존") |
| `place_id` / `place_content_id` / `place_name` | FK null / varchar null | 붙은(=`link`) 또는 살아남은(=`merge`) `PLACE`. `place_id`는 `SET NULL`이라 콘텐츠 ID를 문자열로 함께 둔다 |
| `method` / `score` | varchar / numeric null | 판정 규칙과 점수 (`app/places/matching.py`) |
| `distance_m` | numeric null | 두 좌표의 직선거리. **매칭을 만들지는 않고 기록·거부만 한다** |
| `detail` | JSONB null | `merge`일 때 흡수한 필드·유지한 충돌 필드·재지정한 FK 수 |

> **`action`이 둘인 이유** — 이름은 "중복 제거"지만 실제로 하는 일이 둘이고, 둘 다
> **되돌리려면 근거가 필요한 파괴적 변경**이다. `merge`는 행을 지우고, `link`는 FK를 쓴다.
> 첫 실행(2026-08-19) 결과는 `merge` 2행 + `link` 606행이다.

### PLACE_CHUNK — RAG 청크
TTJ026·TTJ027 둘 다 완료(2026-09-01). 벡터는 pgvector 컬럼(결정 ② 확정, 외부 벡터DB 안 씀).

**실제 구현은 이 절의 초안보다 컬럼이 늘었다** — `place_id` 외에 `content_id`·
`region_id`·`category`(전부 `place`로부터 비정규화)와 `chunk_type`·`theme`·
`chunk_index`(F-R1 원문엔 없던 축)를 더 둔다. 근거는 `app/rag/models.py::PlaceChunk`
docstring: ① `content_id`/`region_id`/`category`는 `place_id` FK로 조인해도 얻을 수
있지만, F-R3(TTJ028) 필수(hard) 필터가 정확히 `region_id`라 검색 경로마다 `place`
조인을 강제하지 않기 위해 청크 자체에 뒀다. ② `chunk_type`(`overview`|`theme`)·
`theme`·`chunk_index`가 없으면 "이 청크가 소개문인지 테마 설명인지"를 텍스트 내용을
보고 추측해야 한다 — F-R1이 "소개문 + 테마 상세정보"를 한 문장으로 뭉뚱그려 적었지만
실제로는 출처(A1 개요 vs A6~A16 테마)도 신선도(overview는 정적, 테마는 행마다
`last_fetched_at`이 다르다)도 다른 콘텐츠다.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` | PK | |
| `place_id` | FK, **NOT NULL** | `PLACE`↔`PLACE_HUB` 등과 달리 매칭 문제가 없다 — 청크 원문 자체가 `PLACE.content_id`로 호출한 결과이거나(overview), 이미 `place_id`가 채워진 `PLACE_THEME` 행에서만 만든다(theme) |
| `content_id` | varchar(20) | `place.content_id` 비정규화 스냅샷 — 조인 없이 원본 복원 |
| `region_id` | FK | `place.region_id` 비정규화 — F-R3 필수 필터 성능 |
| `category` | varchar(8) | `place.category` 비정규화 |
| `chunk_type` | varchar(10) | `overview`(A1 개요) \| `theme`(테마 상세정보) |
| `theme` | varchar(10) null | `chunk_type == "theme"`일 때만. 무장애\|캠핑\|걷기\|웰니스\|반려동물 |
| `chunk_index` | integer | 같은 (place, chunk_type, theme, source_api) 안의 순번(0부터) — 여러 청크로 쪼개진 원본의 순서 보존 |
| `content` | text | 청크 본문 |
| `embedding` | **vector(768)** | TTJ027이 확정(2026-09-01) — 모델 `gemini-embedding-2`, `output_dimensionality=768`(MRL 축소, 기본 3072). 근거는 이 표 아래 TTJ027 실측 노트 |
| `content_hash` | varchar(64) | sha256 hex. 청크의 **현재** 내용 해시 — `collect_chunks.py`가 내용이 바뀔 때마다 즉시 갱신한다 |
| `embedded_content_hash` | varchar(64) null | **TTJ027 추가.** 마지막으로 임베딩한 시점의 `content_hash` 스냅샷. `NULL`이면 아직 임베딩 안 됨. `content_hash`와 다르면(NULL 포함) 재임베딩 대상 — F-R2 증분 갱신 키가 `content_hash` 하나가 아니라 **둘의 비교**인 이유는 TTJ027 실측 노트 참고 |
| `deleted_at` | timestamptz null | **TTJ027 추가.** 소프트 삭제 — 검색(TTJ028·029)은 `IS NULL`인 행만 대상. HNSW 인덱스도 같은 조건의 부분 인덱스 |
| `lang` | varchar(5) | TTJ026 스코프는 **국문만**(`"ko"`) — A9·A10·A12 다국어는 TTJ056 몫으로 남김 |
| `source_api` / `fetched_at` | | `ApiFetchLog.source_api`와 같은 표기(`"A1:detailCommon2"` 등). 검색 결과에서 원본 복원용 |

유니크: `(place_id, chunk_type, theme, source_api, chunk_index)` → 재실행 시 upsert, 중복 없음.
인덱스: `ix_place_chunk_embedding_hnsw` — `USING hnsw (embedding vector_cosine_ops) WHERE deleted_at IS NULL`(TTJ027).

> **입력 소스 실측(2026-09-01, TTJ026).** `PLACE`(A1 `areaBasedList2`)엔 소개문이
> 없다 — `collect_places.py`(TTJ009)는 목록 오퍼레이션만 부르고 `detailCommon2`는
> `API_REGISTRY`에 등록만 돼 있었을 뿐 한 번도 호출된 적이 없었다(`API_FETCH_LOG`에
> `A1:detailCommon2` 행 0건, 실측 확인). TTJ026이 이 오퍼레이션을 처음 호출해
> `overview`를 받는다(장소당 1콜, 실측 춘천·곡성 435곳 전량이 A1 일일한도 1,000·
> 정지선 800 안에 든다). 테마 상세정보는 **API를 다시 부르지 않고** DB의
> `PLACE_THEME.detail`(`place_id`가 이미 채워진 행만)에서 만든다 — A6·A11은
> 서술형 필드가 없어(주소·이미지URL·분류코드뿐) 최소 문장 하나로, A7·A8·A16은
> 서술형 필드(`lineIntro`·`crsSummary`·`acmpyPsblCpam` 등)를 그대로 옮긴다.
> 실행 결과(춘천·곡성 435곳): 소개문 청크 436건(432곳 1청크·4곳 2청크·3곳
> `no_data`) + 테마 청크 158건 = 594청크, 크기 최소 24자·최대 796자(800 상한 안).

> **TTJ027 실측(2026-09-01).** 모델·차원: `text-embedding-004`는 2026-01-14
> 종료됐다(Google 공식 릴리스노트) — 현재 임베딩 모델은 `gemini-embedding-2`,
> 기본 차원 3072를 MRL로 128~3072 사이 축소 가능(권장 768/1536/3072). 저장
> 비용·HNSW 성능을 감안해 **768**로 확정(실측: `output_dimensionality=768` 정상
> 반환 확인). API 키는 `LLM_API_KEY`(기존 생성용 키)를 그대로 재사용한다 —
> 별도 키 불필요(실측 확인). **SDK 함정 하나 실측으로 확인**: `client.models.
> embed_content(contents=[text1, text2, ...])`처럼 문자열 리스트를 그대로 넘기면
> 텍스트별 벡터가 아니라 **셋을 뭉친 벡터 1개**가 온다(`len(embeddings)==1`) —
> 각 텍스트를 `types.Content(parts=[types.Part(text=t)])`로 감싼 리스트를 넘겨야
> 텍스트별 벡터를 받는다(`len(embeddings)==len(texts)`). 몰랐으면 594개 청크가
> 조용히 청크 1개짜리로 뭉개졌을 것 — 상세 근거는 `app/shared/llm/
> gemini_provider.py` 모듈 docstring.
>
> **무료 티어 쿼터 실측**: `embed_content_free_tier_requests`가 **배치 안 항목
> 수** 기준으로 분당 100건 소진된다(HTTP 호출 수가 아니다) — 50개 항목 배치는
> 성공, 그 직후 100개 항목 배치는 429(`retryDelay` 12~54초로 관찰, 분당 롤링
> 윈도우로 보임). `EMBEDDING_BATCH_SIZE`(기본 80)로 여유를 두되, 594개 전체는
> 배치 8개가 필요해 한 세션 안에서 429가 날 수 있다 — 재시도 루프 대신
> **재실행으로 해결**하게 설계했다(idempotent, `app/rag/collect_embeddings.py`
> 모듈 docstring). 실측: 150개를 강제로 재임베딩 대상으로 만든 실행에서 80건
> 성공 + 70건 429 실패, **1분 뒤 재실행에서 나머지 70건이 그대로 성공** —
> 재시도 루프 없이도 재실행만으로 완결됨을 확인했다.
>
> **소프트 삭제 실측**: 테마 청크 1건의 원본 `PLACE_THEME.place_id`를 임의로
> 비운 뒤(매칭 해제 시뮬레이션) `collect_chunks.py`를 재실행 — 그 청크만
> `deleted_at`이 채워지고(하드 삭제 아님, 행 수 불변) 나머지 청크는 영향 없음을
> 확인. 다시 연결한 뒤 재실행하면 `deleted_at`이 `NULL`로 되돌아가는 것도
> 확인(revival). overview 청크는 이 소프트 삭제 판정 대상이 아니다 — 이미 있으면
> API 재호출 자체를 안 하므로(TTJ026 설계 결정 2) "이번엔 안 생겼다"를 판단할
> 근거가 없다(한계로 남김).
>
> 최종 실행 결과: 594개 청크 전량 임베딩 완료(`embedding IS NOT NULL` 594/594),
> 재실행 시 API 호출 0건(전량 스킵) 확인, 내용 변경 1건 UPDATE(행 수 594 불변)
> 확인 — 완료 기준 "같은 내용의 중복 벡터 없음" 실측 충족.

> **TTJ028 실측(2026-09-01).** F-R3 필수(hard) 필터(`app/rag/search.py::
> apply_hard_filters`)는 지역·언어를 `PLACE_CHUNK`의 비정규화 컬럼(`region_id`·
> `lang`)으로 직접 거르지만, 반려동물·무장애는 **이 테이블에 검증 여부가 없어서**
> `PLACE_THEME.verified`에 대한 EXISTS 상관 서브쿼리로 조인한다 — `PLACE_CHUNK`에
> `theme` 컬럼이 있긴 해도(테마 청크만) 그건 "이 청크가 무슨 테마 설명인가"이지
> "그 장소가 검증됐는가"가 아니고, 소개문 청크는 애초에 이 컬럼이 NULL이라 청크
> 자신의 값으로는 소개문 청크를 절대 못 거른다 — 그래서 필터는 청크 단위가 아니라
> **장소(`place_id`) 단위**로 건다(그 장소에 검증된 테마 태그가 있으면 그 장소의
> 모든 청크가 통과). `collect_chunks.py`가 테마 청크를 만들 때 `verified`로
> 거르지 않는다는 것도 이때 실측으로 확인했다(청크 존재 자체가 검증을 보장하지
> 않음). 지금 이 DB는 `PLACE_THEME.verified`가 전량 `true`라 이 조건이 사실상
> "테마 태그 존재 여부"와 같지만, TTJ038(추론 태깅)이 `false` 행을 만들기
> 시작하면 즉시 의미가 생기므로 조건을 유지한다. 실측(로컬 DB, 594청크): 춘천
> `petAllowed=True` 56건/22개 장소 전부 검증됨(위반 0), `barrierFree=True` 238건/
> 112개 장소 전부 검증됨(위반 0) — 필터 없이는 나왔다가 빠진 장소(각각 314개·
> 224개) 중 실제 미검증 장소가 포함됨을 확인해 "필터가 실제로 뭔가를 배제했다"를
> 증명(우연히 0건이 아님). 생성 SQL을 직접 출력해 EXISTS가 진짜 `WHERE` 절로
> 컴파일됨도 확인. 상세는 `functional-spec.md` F-R3, `scripts/hard_filter_smoke.py`.

> **TTJ029 실측(2026-09-01).** F-R4 하이브리드 검색(`app/rag/search.py::
> hybrid_search`)은 새 테이블·컬럼 없이 기존 `PLACE_CHUNK`·`embedding`(TTJ027)·
> `PLACE_RELATION`(A5, TTJ009·013)만으로 구현됐다 — `apply_hard_filters()`가
> 돌려준 `Select` 위에 키워드(`to_tsvector('simple', content)`)·벡터
> (`embedding <=> 쿼리벡터`, HNSW) 정렬 조건만 이어 걸고 RRF로 합친다. **관계
> 가산점은 `PLACE_CHUNK.place_id`(NOT NULL)와 `PLACE_RELATION.center_place_id`/
> `related_place_id`(NULLABLE FK, TTJ009가 이미 채워 둠)를 직접 조인**한다 —
> `PLACE_CHUNK`가 처음부터 `place_id`로 연결돼 있어 새 매칭 파이프라인이 필요
> 없다. 매칭률 실측: `PLACE_CHUNK` 커버 장소 432곳 중 39곳(9%) 중심, 134곳
> (31%) 연관 — A1↔A5 매칭 상한(25~75%)과 같은 구조이며, 안 붙는 나머지는
> 가산점 0.0(배제 아님). **PostgreSQL FTS `simple` 설정은 한국어 조사가 붙은
> 자연어 질의에 취약함을 실측 확인**(`'반려동물과 함께 걷기 좋은 곳'` → 0건,
> 조사 없는 `'반려동물'`은 본문에 33건 존재) — 새 형태소 분석기 설치는 스코프
> 밖이라 한계로 남기고, RRF 결합 안에서 벡터 채널이 그 빈틈을 메우는 것으로
> 완료 기준(상위 결과에 검색 점수·매칭 근거 동봉)을 충족시켰다. 상세는
> `functional-spec.md` F-R4, `scripts/hybrid_search_smoke.py`.

### METRIC_SNAPSHOT — 지표 수집값
TTJ006~008, TTJ015. 원본과 파생을 한 테이블에 `metric_type`으로 구분.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `region_id` | PK / FK | |
| `fetch_log_id` | FK **null** | **파생지표(TTJ015)는 항상 `NULL`.** 파생은 공공API를 부르지 않고 이미 적재된 원본 행을 읽어 계산하므로 가리킬 수집 이력이 없다 — 아무 로그나 붙이면 "이 값이 저 호출에서 나왔다"는 거짓말이 DB에 남는다. 파생의 출처는 `formula`가 대신한다 [2026-08-20 `NOT NULL` → nullable, 마이그레이션 `20260820_0600_*`] |
| `metric_type` | enum | **원본:** `visitor_count`(A2) `concentration_30d`(A3) / A13~A15 원본은 `"11"`~`"33"` 7종 코드값 그대로(**`demand`·`demand_intensity`·`diversity`라는 이름은 안 쓴다** — A13이 11·12, A14가 21·22, A15가 31·32·33 두세 개 값을 각각 내놓아서, 하나로 합치기 전엔 저 이름을 붙일 근거가 없다. TTJ015가 이 7개를 3그룹으로 축약하되 **원본 행은 그대로 두고** 파생 행을 새로 만든다)<br>**파생(TTJ015):** `visitor_change_rate` `demand_score` `diversity_gap` `concentration_risk` / **`theme_fit:{테마명}`** — `theme_fit`만 접미사가 붙는다 |
| `base_date` | date | 예측 기준일 (집중률용). 예측이 아닌 지표는 `= target_date` |
| `target_date` | date | 예측 대상일 — 기준일≠대상일 구분 저장 (TTJ008) |
| `value` | numeric null | `status != 'ok'` 이면 `NULL` |
| `formula` | varchar(500) null | 파생지표의 산출식 — **변수명이 아니라 값이 대입된 문자열**(`(283,843.00 − 257,659.50) / 257,659.50 × 100 = 10.16%`). 화면에 그대로 노출한다 (TTJ015 완료 조건). 계산 실패 시엔 **사유 문자열**이 들어간다(`METRIC_SNAPSHOT`에 `note` 컬럼이 없어 이 컬럼이 겸한다) |
| `status` | enum | `ok` `no_data` `unavailable` `fetch_failed` — **세 가지 결측을 구분** (TTJ014) |

유니크: `(region_id, metric_type, base_date, target_date)` → 재수집·재계산 시 upsert, 중복 없음 (TTJ006, TTJ015)

> **`theme_fit`만 `metric_type`에 테마명을 붙이는 이유** (2026-08-20).
> 이 테이블엔 테마 차원이 없는데 F-O2가 "지역별 `theme_fit` 내림차순 상위 3개 테마"를
> 요구한다 — 지역당 값이 하나면 그 정렬 자체가 불가능하다. 컬럼을 새로 다는 대신
> `metric_type`에 담은 건, 파생지표가 이미 이 컬럼으로 구분되고 `PLACE_THEME.theme`가
> varchar(10)이라 `theme_fit:` 접두어를 붙여도 varchar(32) 안에 들어가기 때문이다
> (`theme_fit:반려동물` = 13자). 조회는 `metric_type LIKE 'theme_fit:%'`.

> **계산 실패도 행으로 남긴다** (TTJ015). 값이 안 나온 지역을 그냥 건너뛰면 화면이
> "지표가 없는 지역"과 "아직 계산 안 한 지역"을 구분할 수 없다. `status`와 사유가 담긴
> `formula`가 함께 있어야 TTJ014(결측 처리)가 판단할 근거가 생긴다.
> 첫 실행(2026-08-20) 결과: `ok` 753행 · `no_data` 35행 · `unavailable` 347행.

### API_FETCH_LOG — 수집 이력
TTJ006, TTJ016.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` | PK | |
| `source_api` | varchar | |
| `raw_response` | jsonb | 원본 응답 보존 |
| `fetched_at` | timestamptz | |
| `status` | enum | `success` `failed` `retrying` |
| `retry_count` / `error_message` | | 실패 건 로그 확인 (TTJ016) |

> `status`는 `success`/`failed`뿐이다(`retrying`은 값으로 정의돼 있지만 실제로 안 쓰인다
> — `TourApiClient._call_with_retry()`가 재시도까지 끝내고 최종 결과 하나만 기록하므로
> "재시도 중"이라는 중간 상태가 로그 시점에 존재하지 않는다. `app/shared/fetch_log.py` 참고).

### JOB_RUN — 수집 작업 실행 이력
TTJ016. `python -m app.jobs.collect`가 job(=`collect_*.run()` 또는 `derive_metrics.run()`
**1회 호출**) 단위로 기록한다. `API_FETCH_LOG`가 HTTP 콜 1건 단위인 것과 다른 층위 —
관계는 1(`JOB_RUN`):N(`API_FETCH_LOG`)이지만 FK 로 묶지는 않는다(`API_FETCH_LOG.source_api`
로 어느 API 호출인지는 알 수 있어도 "어느 job 실행에서"까지 추적할 필요는 지금 없다).

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` | PK | |
| `job_name` | varchar(64) | `collect_concentration` 등 `app/jobs/collect.py::JOBS`의 이름 |
| `frequency` | varchar(16) | `daily` `weekly` `monthly` — 이 job 을 오늘 돌릴지 판정하는 기준 |
| `started_at` / `finished_at` | timestamptz | `finished_at`이 `NULL`이면 아직 실행 중이거나(정상) 프로세스가 도중에 죽은 것(비정상 — `running`이 오래 남아 있으면 이상 신호) |
| `status` | varchar(16) | `running` `success` `partial`(예약, 아직 실제로는 안 씀) `failed` |
| `attempt` | int | job 레벨 재시도 횟수(1부터). `QuotaExceededError`·`AuthConfigError`는 재시도 없이 1에서 바로 `failed` |
| `error_message` | varchar(500) null | 실패 사유 |
| `summary` | text null | `collect_*.py`가 `print()`로 남기는 진행 로그를 그대로 캡처(구조화된 반환값이 없어 stdout 을 가로챈다, `app/jobs/collect.py::_tee_stdout`). 최대 4,000자 |

유니크 제약 없음 — 같은 `job_name`이 매일(또는 실패 재시도로 하루에 여러 번) 새 행으로
쌓이는 게 정상이다("이력"이 목적). "마지막 성공"과 "실패 건"은 쿼리로 뽑는다:

```sql
SELECT job_name, MAX(started_at) FROM job_run WHERE status = 'success' GROUP BY job_name;
SELECT * FROM job_run WHERE status = 'failed' ORDER BY started_at DESC;
```

### RERANK_LOG — 리랭킹 평가 로그
TTJ030 신설(2026-09-02, 마이그레이션 16번째 `20260902_1745_rerank_log_table.py`).
F-R5 완료 조건 "결과 순서와 각 항목 점수를 평가 로그로 저장"의 실물이고, 독자는
TTJ061(RAG 검색 품질 평가)이다. 실물 모델은 `app/rag/models.py::RerankLog`.

**리랭킹 1회 호출 = 행 1개.** 후보별로 행을 나누지 않고 `results` jsonb 배열 하나에
담는다 — 평가의 단위가 후보가 아니라 «질의 1건»이기 때문이다(TTJ061이 답할 질문은
"이 질의에 대해 나온 **순서**가 타당한가"이지 "이 청크의 점수가 얼마인가"가 아니다).
후보를 행으로 펴면 순서를 읽을 때마다 GROUP BY 로 다시 묶어야 하고, 한 요청의
스냅샷이 여러 행에 흩어져 부분 저장이 가능해진다. 같은 이유로 jsonb 를 쓴 선례가
이미 있다 — `OPPORTUNITY_CARD.score_inputs`, `API_FETCH_LOG.raw_response`,
`JOB_RUN.summary`.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` | PK | |
| `region_code` | varchar(5) | 조회 축. 값 자체는 `request` 안에도 있다(중복 의도적) |
| `query` | text null | 자연어 질의 원문. 조회 축 |
| `request` | jsonb | `EvidenceRequest` 전체 스냅샷. 스키마가 늘어도 마이그레이션 없이 따라가도록 컬럼으로 펴지 않는다 |
| `weights` | jsonb | 이 순서를 만든 `RERANK_WEIGHT_*` 4개. **반드시 함께 남긴다** — F-R5 원문이 "가중치는 TTJ061~063 평가로 보정"이라 앞으로 **바뀌는 값**이고, 없으면 로그가 남아 있어도 보정 전후를 비교할 수 없다 |
| `candidate_count` | int | 리랭킹 입력(=`hybrid_search` 결과) 수 |
| `logged_count` | int | `results` 에 실제로 담긴 수 (`RERANK_LOG_MAX_RESULTS` 상한) |
| `results` | jsonb | 순서대로. 원소: `rank`·`chunkId`·`placeId`·`contentId`·`name`·`category`·`chunkType`·`theme`·`conditionFit`·`themeFit`·`connectivity`·`dataCompleteness`·`rerankScore`·`effectiveWeights`·`excluded`·`searchFinalScore`·`keywordRank`·`vectorRank`·`reasons` |
| `created_at` | timestamptz | |

`searchFinalScore`(F-R4 RRF + 관계 가산점)를 나란히 남기는 이유는 **리랭킹이 그 값을
입력으로 쓰지 않기 때문**이다 — 두 순위가 얼마나 갈리는지가 곧 F-R5가 실제로 일을
하는지의 증거다(실측: 질의 `"산책"`에서 리랭킹 1위 문서가 검색에선 31위였다).

유니크 제약 없음 — 같은 조건으로 여러 번 검색하면 그때마다 새 행이 쌓이는 게 정상이다.

> 🚨 **누가 커밋하는가 — TTJ031이 정했다(2026-09-02).** TTJ030의 `search.py::rerank()`
> 는 이 행을 `db.add()` + `db.flush()` 까지만 하고 **커밋하지 않는다**(요청 하나의
> 트랜잭션 경계를 그 함수가 임의로 끊지 않기 위해). 그래서 **호출부가 아무것도
> 커밋하지 않으면 세션이 닫힐 때 이 로그가 에러 없이 롤백된다** — 그 상태로 두면
> F-R5 완료 조건이 실질적으로 무효가 되고 TTJ061은 빈 테이블을 받는다.
>
> 실제로 팀원2의 호출부(`app/proposals/service.py::get_evidence_package`)는 로그를
> 위해 아무것도 커밋하지 않는다(코드 확인) — 「호출부가 커밋」을 골랐다면 그 코드가
> 이미 틀린 상태였을 것이다. 그래서 **`app/rag/evidence.py::_persist_rerank_log()`가
> `SessionLocal()`로 연 독립 세션에서 즉시 커밋한다.** 감사 로그의 성질과도 맞는다 —
> 바깥 요청이 나중에 실패해 롤백돼도 «그때 이 순서로 리랭킹이 실제로 일어났다»는
> 사실 자체는 남아야 한다. **F-R6 경로에서는 `rerank(persist_log=False)`로 부르므로
> `flush()` 분기가 아예 타지 않는다**(이중 기록 없음). 그 분기는 `rerank()`를 단독
> 호출하는 검증 스크립트용으로 남아 있다.
>
> 실측(`scripts/evidence_smoke.py` 4번): 호출 세션을 `rollback()` 후 `close()` 하고
> 새 세션에서 세어도 행이 남는다.

> **`PLACE.data_completeness` 정정(2026-09-02).** 이 컬럼은 2026-08-18 마이그레이션
> 때부터 있었고 모델 주석에 `# TTJ014`라고 적혀 있었지만, **값을 쓰는 코드가 프로젝트
> 전체에 한 곳도 없어 435행 전량 `NULL`**이었다. TTJ030이 계산식을 처음 정의하고
> (`app/places/completeness.py`, 7항목 동일 가중) 배치로 채웠다
> (`python -m app.places.compute_completeness`, 공공API 호출 0회 — 이미 적재된
> `PLACE` 컬럼과 `PLACE_CHUNK` 존재 여부만 읽는다). 필드 선정 근거와 `tel` 을 분모에서
> 뺀 이유는 `functional-spec.md` F-R5 "TTJ030 구현 정정" ④ 참고. 값 범위는
> `Numeric(4,3)`, 실측 분포 `1.000×47 / 0.857×288 / 0.714×100`.

### OPPORTUNITY_CARD — 기회 카드
TTJ019~023. **캐시성 테이블** — 스케줄러가 갱신, 조회는 읽기 전용 (4.3 결정).
**구현 완료 (2026-08-28, TTJ022 쓰기 + TTJ023 읽기)** —
`app/opportunities/{models,cards,service,router,schema}.py`, 마이그레이션
`20260828_0200_opportunity_card_and_place_tables.py`. 생성은
`app/opportunities/service.py::generate_cards()`(배치 진입점, 아직 스케줄러 미등록 —
`app.jobs.collect` "하지 않는 것" 절 참고), 조립 규칙은 `app/opportunities/cards.py`
(DB 비의존 순수 함수, F-O4 "구현 정정" 참고). 조회는 `service.py::list_cards()`
(`GET /api/opportunities` — 지역·테마·형태·점수·읽음여부 필터 + 정렬, 재계산 없음,
`functional-spec.md` F-O4 "TTJ023 구현" 절).

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `region_id` | PK / FK | |
| `theme` / `product_format` | varchar | `theme`은 F-O2(테마) 카드만 값 있음, F-O3(분산) 카드는 `NULL`. `product_format`은 `PROPOSAL_CANDIDATE.type`과 같은 값 재사용 — `체류시간 연장형`(F-O2) / `방문 분산형`(F-O3) 둘만 나온다(`대표 관광지형`은 TTJ022가 만들지 않음, F-O2·F-O3 어디에도 대응하는 산출물이 없어서) |
| `score` | numeric | 그 지역 F-O1 점수를 그대로 복사 — **카드 생성 자체의 게이트**(F-O1 "카드 생성 임계치: score ≥ 60")라 카드마다 다시 계산하지 않는다. 같은 지역의 카드 전부가 같은 값 공유 |
| `score_inputs` | jsonb | F-O1 `score_inputs`(`opportunityScore` 키) + 카드 종류별 근거 사실(`theme`/`dispersion` 키) + `score`/`scoreThreshold` 자체도 포함 — `reason`이 인용하는 모든 숫자가 여기 안에 있어야 한다(F-O4 원칙) |
| `reason` | text | 근거 범위 밖 서술 금지 (TTJ022). **규칙 기반 문자열만** — F-O2의 LLM `pitch`는 절대 인용하지 않는다(F-Q1이 아직 없어 문장 내부 환각을 검증할 수 없다, TTJ058 몫) |
| `pitch` / `pitch_status` | text / varchar null | **정본에 없던 확장 컬럼(2026-08-28)**. F-O2가 생성하는 LLM 자유 텍스트를 버리지 않고 보존하되 `reason`과 분리 — `pitch_status != "ok"`면 `pitch`는 `NULL`. F-O3(분산) 카드는 LLM을 안 쓰므로 항상 `NULL` |
| `review_by` | date | 계산 기준일 + `OPPORTUNITY_REVIEW_WINDOW_DAYS`(30, A3 예측 지평과 일치) |
| `dedup_key` | varchar(64) UQ | `sha256(region_id + theme + product_format)` 그대로(hex 64자) — 중복 방지 (TTJ025) |
| `read_at` | timestamptz null | |
| `computed_at` | timestamptz | `onupdate=now()` — upsert 갱신 시각도 여기 |

### OPPORTUNITY_PLACE — 카드 근거 장소
**구현 완료 (2026-08-28, TTJ022)** — 정본 설계(`card_id`/`place_id`/`role`)에 세 컬럼을
확장했다. 근거: `place_id`는 `PLACE_RELATION`·`PLACE_THEME`이 이미 겪은 것과 같은 이유로
매칭 상한이 최대 75%(TTJ009·013)까지 낮아, `place_id` NOT NULL로 두면 근거 대부분이
저장 단계에서 사라진다 — `place_name`을 항상 채워 매칭 여부와 무관하게 표시 가능하게 했다.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `card_id` | FK | `ON DELETE CASCADE` — 카드가 재생성될 때마다 전량 교체 |
| `place_id` | FK null | `PLACE` 매칭 성공 시에만. 미매칭이어도 행은 남는다 |
| `role` | varchar | `중심 관광지` / `연관 관광지` — **F-O2(테마) 카드도 이 두 값만 쓴다**(`screen-design.md` S2 목업이 테마 카드에도 중심/연관 표기를 요구). F-O2는 그 지역 `PLACE_HUB` 매칭 여부로, F-O3는 `PLACE_RELATION.center`/`related`로 판정 |
| `place_name` | varchar | **확장 컬럼.** `place_id` 미매칭이어도 항상 값 있음 |
| `source_api` | varchar null | **확장 컬럼.** A1·A6·A7·A8·A11·A16(F-O2) / A5(F-O3) |
| `rank` | int null | **확장 컬럼.** F-O3 `PLACE_RELATION.rank`(중심별 통합 순위). F-O2는 항상 `NULL`(순위 개념 없음) |

> **F-O3 분산 카드의 반복 등장 연관 장소는 병합한다(TTJ021이 "카드 생성이 정할 것"으로
> 남긴 판단, 2026-08-28 TTJ022 결정)** — 같은 연관 장소가 여러 중심(hub)의 후보 목록에
> 함께 나오면(실측: "카페감자밭"이 춘천 25개 중심 중 20곳에 공통 등장) 하나로 합치고
> 가장 좋은(작은) `rank`만 남긴다. 중심(`중심 관광지`)은 서로 다른 곳이라 대상이 아니다.
> `app/opportunities/cards.py::_dedupe_related()`, 실측: 춘천 분산 카드 근거 장소가
> 병합 전 60행(연관 50, 중복 포함)에서 병합 후 34행(서로 다른 연관 24)으로 줄었다.

### NOTIFICATION — 신규 기회 알림
TTJ025. **1행 = "카드가 아니라 알림이 발생한 사건"** — 같은 카드가 F-O4 재알림 규칙(±10)
으로 여러 번 알릴 수 있어 카드 : 알림은 1 : N. `card_id`는 `ON DELETE CASCADE`(카드가
스테일 삭제되면 알림도 같이 사라진다 — `OPPORTUNITY_CARD`가 캐시성 테이블이라서, 4.3 참고).
정본이 여기 4컬럼만 적어 두던 것을 실제 구현(2026-08-29)이 넓혔다 — 근거는 아래.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `card_id` | PK / FK | |
| `reason` | string(20) | `new_card`(그 조건의 카드가 처음 생김) \| `score_changed`(F-O4 ±10 이상 변동) — F-O4가 정의한 트리거가 둘뿐 |
| `score` | numeric(6,2) | 알림이 난 시점의 카드 점수. 카드의 `score`는 다음 배치에서 덮어써지므로 여기 남기지 않으면 "무슨 값 때문에 알렸는가"를 사후 재구성할 수 없다 |
| `score_delta` | numeric(6,2) null | `reason=="new_card"`면 `NULL`(비교 대상이 없다) |
| `dedup_key` | string(64) UNIQUE | **중복 방지를 DB 제약으로.** `sha256(카드 dedup_key : reason : score(2자리 고정))`. 점수를 키에 넣는 이유: 카드 `dedup_key`만 쓰면 그 조건의 카드는 평생 알림이 한 번만 가능해져 재알림 규칙이 죽고, 시각까지 넣으면 같은 사건을 중복 기록하는 걸 못 막는다 |
| `created_at` / `read_at` | timestamptz | 읽음 처리 |

> **[2026-09-20] 카드 읽음은 `OPPORTUNITY_CARD_READ(card_id, user_id, org_id, read_at)`로 사용자별이다**(PK `(card_id, user_id)`, `org_id`는 회사 단위 정리·CASCADE 용으로 유지). 2026-09-19 에 회사별(`(card_id, org_id)`)로 옮겼다가 한 직원이 읽으면 같은 회사 모두에게 읽음으로 보이는 문제로 다시 바꿨다(마이그레이션 `20260920_1200` — 기존 회사 단위 읽음은 그 회사의 모든 직원이 읽은 것으로 펼쳐 이전). 아래 `card.read_at`은 옛 컬럼이라 더 이상 쓰지 않으며, 재알림 시 이 테이블의 해당 카드 행을 전부 지운다.
>
> **`card.read_at`과 `notification.read_at`은 서로 다른 질문에 답한다** — 전자는 "지금
> 이 카드가 미읽음인가"(`unreadOnly=true`가 보는 현재 상태), 후자는 "그 알림 사건이
> 소비됐는가"(이력). `mark_card_read()`가 둘 다 같은 시각으로 채우되, **재알림이 나면
> `card.read_at`을 다시 `NULL`로 되돌린다** — 안 그러면 이미 읽은 카드는 점수가 크게
> 움직여도 알림 영역에 다시 뜨지 않는다(실측 확인, `app/opportunities/service.py::
> _persist_notifications()`).
>
> **결정 4 — 알림 이력이 없는 살아 있는 카드는 "신규"로 본다.** TTJ022가 `NOTIFICATION`
> 없던 시절 만든 카드는 재실행해도 `Δscore=0`이라 F-O4 재알림 판정만 그대로 쓰면 영원히
> 알림이 0건이다 — 그 카드만 예외적으로 `new_card`로 알린다(`app/opportunities/
> notifications.py` 결정 4). 정상 흐름에서는 아무 일도 하지 않고 이행기에만 스스로 복구한다.
>
> **알림 생성은 `generate_cards()`와 같은 트랜잭션이다.** 별도 호출부에 맡기면 카드
> 점수가 이미 덮어써진 뒤 알림 쓰기가 실패할 때 그 알림이 영구 유실될 수 있다(다음
> 배치는 Δ=0으로 보고 "변동 없음"이라 판단) — TTJ016이 겪은 "침습이 가장 적은 한
> 지점에서 처리" 원칙을 그대로 따랐다.

---

## 3. 엔티티 정의 — 팀원2 (생성·문서 축)

### PROPOSAL — 기획 초안
TTJ003, TTJ004.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `region_id` | PK / FK | |
| `source_card_id` | FK null | 기회카드 경유 진입 시 — **선제형 근거를 최종까지 유지** (TTJ024) |
| `conditions` | jsonb | `api-contract.md` 2장 conditions 구조 그대로 |
| `unresolved_fields` | jsonb | 미확인 필드 배열 — 확정값으로 채우지 않음 (TTJ035) |
| `selected_candidate_id` | FK null | 후보 선택 결과 (TTJ041) |
| `status` | enum | 아래 4장 상태 전이 |
| ~~`owner`~~ → `org_id` | FK | **2026-08-14 개정.** 회사 단위 격리의 기준 (TTJ071). 조회는 항상 `WHERE org_id = 로그인 사용자의 회사` |
| ~~`owner`~~ → `owner_user_id` | FK | 작성자 (TTJ003 목록 표시). **문자열이 아니라 `APP_USER` 참조** |
| `created_at` / `updated_at` | | 자동저장·수동저장 모두 갱신 (TTJ004) |

> **`owner`를 문자열에서 참조로 바꾼 이유** — 이름을 자유 입력받으면 표기가 흔들려("이○○"/"이 ○○")
> 내 기획 목록·변경자 기록이 동작하지 않는다. 지역명에 `REGION_ALIAS`를 둔 것과 같은 문제다 (`requirements.md` 5.1).

### PROPOSAL_CANDIDATE — 상품 후보 3안
TTJ037, TTJ041.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `proposal_id` | PK / FK | |
| `type` | enum | `대표 관광지형` `체류시간 연장형` `방문 분산형` |
| `title` / `concept` | | |
| `evidence_completeness` | numeric | 비교 축 (TTJ041) |
| `dispersion_level` | enum | `낮음` `중간` `높음` — 비교 축 |
| `has_accommodation` | bool | 비교 축 |

### COURSE_ITEM — 일정 항목
TTJ039, TTJ044~046. **JSONB 아닌 테이블** — 순서변경·교체·개별 제외를 행 단위로 다뤄야 함.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `candidate_id` / `place_id` | PK / FK | `place_id`는 반드시 존재하는 PLACE 참조 → **FK가 곧 장소 존재 검증** (TTJ032) |
| `day` | int | |
| `slot` | enum | `오전` `오후` `저녁` |
| `order_in_slot` | int | 순서 변경 대상 (TTJ044) |
| `is_pinned` | bool | 필수 장소 고정 — 제외 시 경고 (TTJ046) |
| `operation_note` | text | "운영시간·요금 확인 필요" (TTJ048) |

유니크: `(candidate_id, day, slot, place_id)` → 동일 시간대 중복 장소 방지 (TTJ039 완료 조건)

### EVIDENCE — 공통 근거
TTJ031, TTJ033, TTJ058. `api-contract.md` 0장 Evidence 객체와 1:1.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` | PK | |
| `owner_type` / `owner_id` | varchar / uuid | 다형 참조 — `course_item` `opportunity_place` `metric_snapshot` |
| `source_api` | varchar | |
| `fetched_at` | timestamptz | |
| `note` | text null | "실제 이동시간 미확인" 등 |
| `chunk_id` | FK null | RAG 근거일 때 원문 추적 (TTJ031 프롬프트 로그의 근거 ID) |

> 다형 참조는 FK 제약을 못 검. 대안은 `course_item_evidence` / `opportunity_evidence`로 테이블 분리.
> **MVP는 다형 단일 테이블 권장** — Evidence shape이 화면 전역에서 동일해야 하고(`EvidenceBadge`), 테이블 나누면 조회 코드가 3벌 됨.

### PROPOSAL_VERSION — 수정 이력
TTJ049.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `proposal_id` | PK / FK | |
| `version_no` | int | |
| `snapshot` | jsonb | 해당 시점 전체 상태 |
| `diff` | jsonb | 주요 차이 (`added` / `removed`) |
| `changed_by_user_id` FK / `changed_at` | | **`APP_USER` 참조** (2026-08-14 — 문자열이었음) |
| `restored_from` | int null | **복원도 새 이력으로 기록** (TTJ049 완료 조건) |

### DOCUMENT — 생성 문서
TTJ050~052.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `proposal_id` | PK / FK | |
| `type` | enum | `full` `summary` `report` |
| `sections` | jsonb | `[{heading, body}]` |
| `validation` | jsonb | 필수 목차 누락·글자수 검사 결과 (TTJ050, 051, 052) |
| `generated_at` | | |

### PROMO_CONTENT — 홍보물
TTJ053, TTJ053-1, TTJ054, TTJ055.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `proposal_id` | PK / FK | |
| `intro` | text | 소개문 — 채널 카피의 원문 |
| `channel_copies` | jsonb | `[{channel, copy, hashtags?, char_count}]` — 채널 집합은 `PROMO_CHANNELS` 설정값이라 컬럼으로 고정하지 않음 (TTJ053-1) |
| `card_news` | jsonb | `[{order, title, body}]` — 카드별 글자수 제한 적용 |
| `photo_candidate_ids` | jsonb | PLACE_MEDIA 참조 배열 |

> `channel_copies`를 채널별 테이블/컬럼으로 쪼개지 않은 이유 — 채널 추가가 스키마 마이그레이션을 유발하면 "코드 변경 최소화로 확장 가능"(요구사항 4.4, 심사기준 발전성)에 어긋난다.

---

## 4. PROPOSAL 상태 전이

화면 S5/S6/S7 접근 권한이 이 상태로 갈린다.

```mermaid
stateDiagram-v2
    [*] --> draft: POST /api/proposals (3안 생성)
    draft --> selected: PATCH (selectedCandidateId)
    selected --> editing: 코스 편집 시작
    editing --> editing: 순서변경·교체·추가요청
    editing --> confirmed: 확정 (경고 전부 확인 후)
    selected --> confirmed: 편집 없이 확정
    confirmed --> editing: 코스 재수정
    confirmed --> [*]: 문서·홍보 생성
```

| 상태 | 의미 | 화면 |
|---|---|---|
| `draft` | 3안 생성됨, 미선택 | S5만 |
| `selected` | 1안 선택됨 | S5 + S6 |
| `editing` | 편집 중 (자동저장 대상) | S6 |
| `confirmed` | 확정 | S7 접근 가능 |

**하드 룰 (TTJ047):** `editing → confirmed` 전이는 미확인 경고가 0건일 때만 허용. 서버에서도 검증 — 프론트 버튼 disable만으로 막지 않는다.

---

## 5. 운영·품질 엔티티

### PROMPT_TEMPLATE — 프롬프트 버전 관리
TTJ043.

| 컬럼 | 비고 |
|---|---|
| `id` / `name` | `parse_conditions` `generate_candidates` `generate_document` 등 |
| `version` / `content` | 롤백 가능해야 함 |
| `model` / `change_reason` / `created_at` | 변경 사유 기록 |
| `is_active` | 버전당 1개만 true |

### LLM_RUN_LOG — 실행 로그 + 사용량
TTJ064, TTJ065.

| 컬럼 | 비고 |
|---|---|
| `id` / `request_id` | 실패 재현용 |
| `org_id` FK null / `proposal_id` FK null / `template_id` FK | 회사별 조회. 회사 없는 배치 호출은 `org_id=null` |
| `feature` / `model` / `prompt_version` | 기능별 집계와 실행 버전 |
| `evidence_ids` | jsonb — 사용된 근거 ID (TTJ031 완료 조건) |
| `input_tokens` / `output_tokens` / `estimated_cost` | 기능별 집계 (TTJ065) |
| `latency_ms` / `stop_reason` / `retry_count` / `error` | 응답시간·오류·과다 재시도 측정 (TTJ066) |
| `masked_user_input` | 인젝션 재현용 사용자 구간. 키·토큰·전화·이메일·주민번호 마스킹 후 최대 4,000자 |
| `created_at` | UTC 날짜별 집계 기준 |

**마스킹 규칙:** API 키·개인정보는 저장 전 마스킹 (TTJ064). 프롬프트 원문 저장 시 사용자 입력 구간만 별도 필드로 분리 — 인젝션 분석용 (TTJ060).

---

## 6. 결정 대기

> 항목 번호 1~5는 최초 검토 시점의 순번이다. **①③은 2026-08-09에 확정됐고, 남은 2·4·5는 아래 "남은 결정" 표에 있다.** 번호가 이어지지 않는 이유가 이것이다.

### 확정 (2026-08-09)

**① 벡터 저장소 = pgvector** (외부 벡터DB 도입 안 함)

- TTJ028 메타필터 검색이 결정 근거. 지역·유형·테마·반려동물·무장애 **필수조건으로 후보를 제한한 뒤** 벡터 검색해야 하는데, 외부 벡터DB면 2단계가 된다 — RDB에서 조건 만족 ID를 뽑아 벡터DB에 필터로 넘김. 후보가 수천 건이면 그 ID 목록 전달 자체가 병목
- pgvector면 한 쿼리로 끝나고, "필수 조건을 위반한 장소가 결과에 포함되지 않는다"(TTJ028 완료 조건)가 SQL 조인 제약으로 보장된다
  ```sql
  SELECT c.* FROM place_chunk c
    JOIN place p ON p.id = c.place_id
    JOIN place_theme t ON t.place_id = p.id
   WHERE p.region_id = :region AND t.theme = :theme AND t.verified
   ORDER BY c.embedding <=> :query_vec LIMIT 20;
  ```
- 규모: 장소 수천~수만 청크. HNSW 인덱스로 충분 — 외부 DB 도입 이득 없음
- 배포 단위 1개 유지 (공모전 일정상 운영 부담 축소)
- → `PLACE_CHUNK.embedding` **컬럼 유지**. 확장 `CREATE EXTENSION vector;` 필요
  [2026-09-01 TTJ026이 실행 — `pgvector==0.3.6`은 진작 `requirements.txt`에 있었지만
  확장 자체는 이 세션 전까지 미실행이었다(`SELECT extname FROM pg_extension`에 `vector`
  없음, 실측 확인). 컬럼은 차원 미지정 `vector`로 만들었고, 차원 확정(TTJ027, 임베딩
  모델 선택에 딸림)은 다음 세션이 `ALTER COLUMN`으로 처리한다]

**③ COURSE_ITEM = 별도 테이블** (candidate.course JSONB 아님)

- `PATCH /api/proposals/{id}/course`의 4개 연산(`reorder`/`replace`/`add`/`remove`)이 전부 행 단위. JSONB면 매 연산이 배열 전체 읽기→수정→쓰기 = 동시 편집 시 lost update
- TTJ039 "동일 시간대 중복 장소 없음", TTJ046 "필수 장소 고정" — 둘 다 DB 제약(유니크 인덱스, `is_pinned`)으로 잡는 게 애플리케이션 검증보다 안전
- `place_id` FK가 곧 장소 존재 검증(TTJ032). JSONB로 장소명을 박으면 이 보증이 사라진다
- → 2장 `COURSE_ITEM` 정의 그대로 채택

### 남은 결정

| # | 항목 | 선택지 | 영향 |
|---|---|---|---|
| 2 | EVIDENCE 다형 참조 | **단일 다형 테이블**(권장) vs owner별 분리 | FK 무결성 vs 조회 코드 중복. MVP는 전자 |
| ~~5~~ | ~~METRIC_SNAPSHOT 파생지표~~ | **확정 (2026-08-20, TTJ015 구현)** — 같은 테이블 `metric_type` 구분 | 실제로 구현해 보니 통합 비용은 `fetch_log_id`를 nullable로 푸는 것 하나였고(파생은 수집 이력이 없다), 대가로 대시보드가 원본·파생을 **한 번의 조회로** 가져간다. `theme_fit`만 테마 차원이 없어 `metric_type`에 접미사를 붙였다 |

### 확정 (2026-08-14) — 결정 #4 뒤집힘

**④ 사용자/권한 테이블 = 만든다** (기존: "없음, `owner`는 문자열")

- 기존 결정은 인증을 MVP 범위에서 뺐기 때문이었다. 그 전제가 `requirements.md` 5장에서 바뀌었다
- 기관·담당자를 자유 텍스트로 받으면 표기가 흔들려 TTJ003(내 기획 목록)·TTJ049(변경자)가 동작하지 않는다 — **지역명에 `REGION_ALIAS`를 둔 것과 같은 문제**
- 지금 문자열로 두면 인증을 붙일 때 그 필드를 분해하는 마이그레이션 + API 계약 변경이 함께 온다. **백엔드가 0줄인 지금이 가장 싸다**
- → `ORGANIZATION` + `APP_USER` 신설 (1-A장), `PROPOSAL.owner` → `org_id` + `owner_user_id`

---

## 7. 인덱스 (초안)

| 테이블 | 인덱스 | 이유 |
|---|---|---|
| `METRIC_SNAPSHOT` | `(region_id, metric_type, target_date)` | 대시보드 지표 조회 (S2) |
| `OPPORTUNITY_CARD` | `(region_id, theme, score DESC)` | 기회 카드 필터·정렬 (S2) |
| `PLACE_THEME` | `(theme, verified)` | 메타 필터 검색 (TTJ028) |
| `PLACE` | `content_id` UQ, `(region_id, category)`, `name_normalized` | 존재 검증·유형별 대체 후보 (TTJ032, 045) + A4·A5 명칭 매칭 (TTJ009) |
| `PLACE_HUB` | `(region_id, base_ym, hub_rank)` | 그 지역 중심 관광지 순위 조회 (TTJ021) |
| `PLACE_RELATION` | `center_tats_cd`, `center_place_id`, `(region_id, base_ym)` | **중심 → 연관 역추적** (TTJ009 완료 기준, TTJ021). PLACE 매칭 여부와 무관하게 되도록 원본 코드에도 인덱스 |
| `PROPOSAL` | `(org_id, status, updated_at DESC)` | 최근 기획 목록 (S1, TTJ003). **`org_id`가 선두** — 모든 조회가 회사로 먼저 걸린다 (TTJ071) |
| `ORGANIZATION` | `code` UQ (대문자 정규화) | 로그인 시 회사 조회 (TTJ068) |
| `APP_USER` | `(org_id, login_id)` UQ | 로그인 조회. 회사 안에서만 유일 (TTJ068) |
| `PLACE_CHUNK` | `embedding` HNSW (pgvector) | 벡터 검색 (TTJ029) |
| `RERANK_LOG` | `(region_code, created_at)`, `created_at` | 리랭킹 품질 평가 조회 (TTJ030 → TTJ061) |

---

## 참고
- 폴더 구조: `docs/spec/backend-structure.md` — DB 확정 시 `app/shared/db.py` + 도메인별 `model.py` 추가
- API 계약: `docs/spec/api-contract.md`
- 화면 매핑: `docs/spec/screen-design.md`
