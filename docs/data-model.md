# 데이터 모델 / ERD (뜰지도)

> **저장소: PostgreSQL + pgvector 단일 구성** (2026-08-09 확정, 6장 참고). 나머지 미확정 항목도 6장에.
> `docs/backend-structure.md`가 "DB 확정 전이라 `model.py` 없음"으로 남겨둔 부분을 채우는 문서다.
> 근거: `docs/requirements.md` TTJ001~066, `docs/api-contract.md`, `docs/screen-design.md`.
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
    APP_USER ||--o{ PROPOSAL : "작성자"
    APP_USER ||--o{ PROPOSAL_VERSION : "변경자"

    REGION ||--o{ REGION_ALIAS : "표기 통합"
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

    API_FETCH_LOG ||--o{ METRIC_SNAPSHOT : "수집 출처"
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
| `code` | varchar UQ | **회사코드** (`GOKSEONG`). 로그인 시 대소문자 무시 → **저장·비교 모두 대문자로 정규화** |
| `name` | varchar | 곡성군청 |
| `org_type` | enum | `gov` `dmo` `agency` `durae` — 산출물 기본 묶음이 갈린다 (`requirements.md` 4.2) |
| `ldong_code` | varchar(5) | 관할 지역 — **법정동 시군구 5자리** (`12720` 곡성군, 2026-08-18 실측 갱신). 로그인 직후 지역 셀렉터 **초기값일 뿐 제약 아님** — `REGION`은 공용 데이터라 `GET /api/regions`로 아무 지역이나 고를 수 있다 (TTJ002) |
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

유니크: `(org_id, login_id)` → 곡성군청 `kim`과 춘천투어 `kim`이 공존한다

> **문서 발신 명의는 저장하지 않고 조합한다.** `ORGANIZATION.name` + `APP_USER.department` + `title` + `name`
> → "곡성군청 관광진흥과 주임 박○○". 별도 컬럼으로 굳히면 직급이 바뀔 때 과거 문서와 어긋난다.

> **비밀번호 해시는 어떤 조회 API로도 나가지 않는다.** 스키마 정의 단계에서 응답 모델을 분리해 둘 것 —
> ORM 객체를 그대로 반환하는 실수가 이 필드에서 가장 치명적이다.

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
| `merged_from_ids` | jsonb | 병합된 원본 ID 보존 — 추적 가능해야 함 (TTJ013) |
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
| `place_id` | FK **null 허용** | 명칭 매칭 성공 시에만 (실측 매칭률 35/100) |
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
| `place_id` | FK **null 허용** | A6·A11·A16은 `contentId` 직결, **A7·A8은 항상 NULL** (아래) |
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
| `center_place_id` | FK **null 허용** | 명칭 매칭 성공 시에만 |
| `related_tats_cd` / `related_name` / `related_name_normalized` | varchar | |
| `related_place_id` | FK **null 허용** | 〃 |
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

### PLACE_MEDIA — 사진·다국어
TTJ011, TTJ055, TTJ056.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `place_id` | FK | |
| `media_type` | enum | `photo` `award_photo` `multilingual` |
| `lang` | varchar null | 다국어일 때만 |
| `url` / `source` / `shot_location` | varchar | 출처·촬영장소 필수 표시 |
| `relevance_verified` | bool | false면 자동 선택 금지 (TTJ055) |

### PLACE_CHUNK — RAG 청크
TTJ026, TTJ027. 벡터는 pgvector 컬럼 or 외부 벡터DB에 `id`로 연결.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `place_id` | PK / FK | |
| `content` | text | 청크 본문 |
| `embedding` | vector | pgvector 채택 시. 외부 DB면 이 컬럼 없이 id만 참조 |
| `content_hash` | varchar | **증분 갱신 키** — 동일 해시면 재임베딩 안 함 (TTJ027) |
| `lang` / `source_api` / `fetched_at` | | 검색 결과에서 원본 복원용 (TTJ026) |

### METRIC_SNAPSHOT — 지표 수집값
TTJ006~008, TTJ015. 원본과 파생을 한 테이블에 `metric_type`으로 구분.

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `region_id` / `fetch_log_id` | PK / FK | |
| `metric_type` | enum | `visitor_count`(A2) `concentration_30d`(A3, P3) / A13~A15 원본은 `"11"`~`"33"` 7종 코드값 그대로(**`demand`·`demand_intensity`·`diversity`라는 이름은 아직 안 씀** — A13이 11·12, A14가 21·22, A15가 31·32·33 두세 개 값을 각각 내놓아서, 하나로 합치기 전엔 저 이름을 붙일 근거가 없다. 합치는 건 TTJ015 몫) / 파생(TTJ015 산출): `visitor_change_rate` `demand_score` `diversity_gap` `concentration_risk` `theme_fit` |
| `base_date` | date | 예측 기준일 (집중률용) |
| `target_date` | date | 예측 대상일 — 기준일≠대상일 구분 저장 (TTJ008) |
| `value` | numeric | |
| `formula` | text null | 파생지표일 때 계산식 — 화면에 산출 근거 표시 (TTJ015) |
| `status` | enum | `ok` `no_data` `unavailable` `fetch_failed` — **세 가지 결측을 구분** (TTJ014) |

유니크: `(region_id, metric_type, base_date, target_date)` → 재수집 시 upsert, 중복 없음 (TTJ006)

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

### OPPORTUNITY_CARD — 기회 카드
TTJ019~023. **캐시성 테이블** — 스케줄러가 갱신, 조회는 읽기 전용 (4.3 결정).

| 컬럼 | 타입 | 비고 |
|---|---|---|
| `id` / `region_id` | PK / FK | |
| `theme` / `product_format` | varchar | |
| `score` | numeric | 동일 입력 → 동일 점수 재현 필요 (TTJ019) |
| `score_inputs` | jsonb | 산출에 쓴 지표값·가중치 스냅샷 — 재현성 확보 |
| `reason` | text | 근거 범위 밖 서술 금지 (TTJ022) |
| `review_by` | date | 검토 시기 |
| `dedup_key` | varchar UQ | 지역+테마+형태 해시 — 중복 알림 방지 (TTJ025) |
| `read_at` | timestamptz null | |
| `computed_at` | timestamptz | |

### OPPORTUNITY_PLACE — 카드 근거 장소
| 컬럼 | 비고 |
|---|---|
| `card_id` / `place_id` | FK |
| `role` | `중심 관광지` / `연관 관광지` |

### NOTIFICATION — 신규 기회 알림
TTJ025.

| 컬럼 | 비고 |
|---|---|
| `id` / `card_id` | PK / FK |
| `created_at` / `read_at` | 읽음 처리 |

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
| `proposal_id` FK null / `template_id` FK | |
| `model` / `prompt_version` | |
| `evidence_ids` | jsonb — 사용된 근거 ID (TTJ031 완료 조건) |
| `input_tokens` / `output_tokens` / `estimated_cost` | 기능별 집계 (TTJ065) |
| `latency_ms` / `error` | 응답시간 기준 측정 (TTJ066) |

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

**③ COURSE_ITEM = 별도 테이블** (candidate.course JSONB 아님)

- `PATCH /api/proposals/{id}/course`의 4개 연산(`reorder`/`replace`/`add`/`remove`)이 전부 행 단위. JSONB면 매 연산이 배열 전체 읽기→수정→쓰기 = 동시 편집 시 lost update
- TTJ039 "동일 시간대 중복 장소 없음", TTJ046 "필수 장소 고정" — 둘 다 DB 제약(유니크 인덱스, `is_pinned`)으로 잡는 게 애플리케이션 검증보다 안전
- `place_id` FK가 곧 장소 존재 검증(TTJ032). JSONB로 장소명을 박으면 이 보증이 사라진다
- → 2장 `COURSE_ITEM` 정의 그대로 채택

### 남은 결정

| # | 항목 | 선택지 | 영향 |
|---|---|---|---|
| 2 | EVIDENCE 다형 참조 | **단일 다형 테이블**(권장) vs owner별 분리 | FK 무결성 vs 조회 코드 중복. MVP는 전자 |
| 5 | METRIC_SNAPSHOT 파생지표 | **같은 테이블 metric_type 구분**(권장) vs 별도 테이블 | 원본·파생 조회 패턴이 같아 통합이 단순 |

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

---

## 참고
- 폴더 구조: `docs/backend-structure.md` — DB 확정 시 `app/shared/db.py` + 도메인별 `model.py` 추가
- API 계약: `docs/api-contract.md`
- 화면 매핑: `docs/screen-design.md`
