# 기능 명세서 (뜰지도)

> **이 문서의 위치.** `docs/requirements.md`(SRS)가 "무엇을 만드는가 + 완료 조건"이라면,
> 이 문서는 **"그 기능이 실제로 어떻게 계산·판정·처리되는가"** 를 정의한다.
> SRS가 남긴 빈칸(계산식, 가중치, 임계치, 판정 기준, 예외 처리)을 채우는 게 목적 — TTJ 항목을 다시 나열하지 않는다.
>
> 관련: `docs/spec/api-contract.md`(경계면) · `docs/spec/data-model.md`(저장) · `docs/spec/screen-design.md`(표현)
> 작성일 2026-08-09.

**수식·가중치는 전부 초기값이다.** 9장 파라미터 표에서 설정값으로 관리하고, TTJ061~063 평가로 보정한다.
코드에 하드코딩 금지 — `app/config.py` 또는 설정 테이블 경유.

---

## 0. 전 기능 공통 규칙

| 규칙 | 내용 | 근거 |
|---|---|---|
| R1 근거 필수 | 사용자에게 노출되는 모든 장소·수치는 `evidence` 1건 이상 없으면 출력에서 제외 | TTJ032, 058 |
| R2 미확인 보존 | 확인 불가 정보를 확정 표현으로 바꾸지 않음. `note`에 남기고 화면에 "확인 필요" | TTJ014, 048 |
| R3 필드 변환 | 공공API 원본 → 서비스 응답은 camelCase 변환 필수 | api-contract 0장 |
| R4 결측 3분 | `no_data`(정보 없음) / `unavailable`(이용 불가) / `fetch_failed`(수집 실패) 구분 저장. **셋 다 0으로 취급 금지** | TTJ014 |
| R5 재현성 | 동일 입력 → 동일 출력. 점수 산출에 쓴 입력값·가중치를 스냅샷 저장 | TTJ019 |
| R6 입력 격리 | 사용자 입력·검색 문서는 LLM에 **데이터로만** 전달, 명령으로 해석 금지 | TTJ060 |

---

## 0-A. 계정·권한 (팀원1) *(2026-08-14 신설)*

TTJ067~071. 설계 배경은 `requirements.md` 5장.

### F-A1. 로그인 (TTJ068)

1. `orgCode`를 **대문자로 정규화**해 `ORGANIZATION.code` 조회 → 없으면 실패
2. `(org_id, login_id)`로 `APP_USER` 조회 → 없으면 실패
3. 비밀번호 해시 검증 → 불일치면 실패
4. `status != 'active'`(회사 또는 사용자)면 실패
5. 성공 → 세션 발급, `last_login_at` 갱신

- **1~4의 실패를 화면에서 구분하지 않는다.** 전부 같은 문구 — 구분해 주면 "그 회사·아이디는 존재한다"를 알려주게 된다
- **실패해도 응답 시간이 비슷해야 한다.** 아이디가 없을 때 해시 검증을 건너뛰면 응답이 빨라져서, 시간 차이만으로 계정 존재 여부가 드러난다. 없는 계정도 더미 해시로 검증을 한 번 돌린다
- 연속 실패 제한: 같은 `(org, login_id)` 10회 실패 시 **10분 잠금**. 값은 설정값(`LOGIN_LOCK_*`)

### F-A2. 세션 (TTJ068)

| 항목 | 값 |
|---|---|
| 방식 | 서버 발급 세션 ID를 **HttpOnly + Secure + SameSite=Lax 쿠키**로 |
| 유효기간 | 12시간. 요청이 있으면 연장 |
| 저장 | **서버측 세션 테이블 `APP_SESSION`으로 확정** [2026-08-19 구현 확인]. 토큰은 `secrets.token_urlsafe(32)`(256비트 난수)이고 **sha256 해시로만 저장**한다 |
| 로그아웃 | 세션 무효화 + 쿠키 만료 |

> **~~비밀키는 `SESSION_SECRET` 환경변수~~ — 그런 환경변수는 없다** [2026-08-19 정정].
> 원문은 "세션 테이블 **또는** 서명된 쿠키"라고 둘을 열어 뒀는데, 구현은 **세션 테이블** 쪽으로 갔다.
> 서명 쿠키가 아니므로 서명할 비밀키도 필요 없다. `config.py`에 `SESSION_SECRET`은 존재하지 않는다.
> **토큰을 원문이 아니라 해시로 저장하는 이유**는 DB가 유출돼도 세션을 재현할 수 없게 하기 위해서다.
> 비밀번호와 달리 매 요청 조회하므로 bcrypt는 너무 느리고, 토큰 자체가 256비트 난수라 sha256으로 충분하다
> (`app/auth/security.py`).

> **localStorage에 두지 않는다.** 스크립트가 읽을 수 있으면 XSS 한 번에 세션이 통째로 털린다.
> ~~지금 프론트가 localStorage를 쓰고 있다~~ → **교체 완료.** `lib/sessionContext.tsx`는 서버 쿠키 기준으로
> 동작하고, `lib/api/auth.ts`가 모든 호출에 `credentials: "include"`를 붙인다.

### F-A3. 임시 비밀번호 (TTJ069, TTJ070)

- 생성: 8자 이상, 사람이 읽고 옮겨 적을 수 있는 문자만 (`0/O`, `1/l/I` 제외)
- **응답에 1회만 실어 보낸다.** 저장은 해시뿐이라 이후 어떤 조회로도 복원 불가
- 발급 즉시 `must_change_password = true`
- 이 상태에서는 `POST /api/auth/password`와 `POST /api/auth/logout` 외 **모든 요청이 `403 PASSWORD_CHANGE_REQUIRED`**
- 새 비밀번호 규칙: 8자 이상, 임시 비밀번호와 달라야 함

### F-A4. 회사 단위 격리 (TTJ071)

**모든 도메인 조회에 `org_id` 조건이 들어간다.** 예외 없다.

```sql
-- 항상 이 형태
SELECT ... FROM proposal WHERE id = :id AND org_id = :current_org_id;
```

- 타 회사 리소스 요청 → **`404 NOT_FOUND`**. `403`을 주면 "그 ID는 존재한다"를 알려주는 셈이다
- 관광데이터(`REGION`·`PLACE`·`METRIC_SNAPSHOT`·`OPPORTUNITY_CARD`)는 **공용이다** — 회사별로 나누지 않는다. 공공데이터라 격리 대상이 아니고, 나누면 같은 데이터를 회사 수만큼 중복 수집하게 된다
- 격리 대상은 **회사가 만든 것**뿐: `PROPOSAL` 이하 전부(후보·코스·문서·홍보물·이력), `APP_USER`

> 구현은 **조회 헬퍼 한 곳**에 모은다. 라우터마다 `where` 절을 손으로 붙이면 한 곳만 빠져도 격리가 뚫린다.

---

## 1. 데이터 수집·전처리 (팀원1)

### F-D1. 수집 멱등성
- 키: `(region_id, metric_type, base_date, target_date)` upsert
- 재실행해도 중복 행 생성 안 됨. `API_FETCH_LOG`에는 매 회차 기록(원본 보존), `METRIC_SNAPSHOT`은 최신값 1행
- 실패 시 재시도 3회, 지수 백오프(2s→4s→8s). 3회 초과 시 `status=fetch_failed` 기록 후 다음 대상 진행 — **배치 전체 중단 금지**

### F-D2. 지역코드 정규화
정본은 **법정동 시군구 5자리**(`REGION.ldong_code`)다. API별 변환은 슬라이싱뿐이다 —
`ldong_code[:2]`/`[2:]`(A1 계열) 또는 `[:2]`/그대로(지표 계열). `external-api-spec.md` 5장.

**코드가 오는 API는 변환 없이 바로 붙는다.** 아래 절차는 **코드 없이 이름만 오는
A7(고캠핑 `doNm`·`sigunguNm`)·A8(두루누비 `sigun`) 전용**이다:

1. API 응답의 지역명을 `REGION_ALIAS.alias`에서 조회 → `region_id` 획득
2. 미등록 별칭이면 정규화 후 재조회: 공백 제거, "특별자치도/광역시/특별시" 접미 제거, "도"→생략 허용
3. 그래도 없으면 `region_id=null`로 적재 + 미매핑 로그 → 수동 별칭 등록 대상

> 별칭 시드에 **구·신 명칭을 모두** 넣는다. 같은 지역을 A3는 `강원특별자치도`,
> A7은 `강원도`로 줄 수 있다 — 2번 규칙이 이 경우를 잡지만, 시드로 미리 막는 편이 싸다.

### F-D3. 장소 중복 제거
판정 순서 (앞 단계에서 결정되면 종료):
1. `content_id` 동일 → **동일 장소** (1순위, TTJ013)
2. `name_normalized` 동일 **AND** 좌표 거리 ≤ 100m → 동일 장소
3. 명칭 유사도 ≥ 0.9 (정규화 후 문자 단위) **AND** 거리 ≤ 100m → 동일 장소
4. 그 외 → 별개

병합 시 `merged_from_ids`에 흡수된 원본 ID 누적. 명칭 정규화: 공백·괄호·"제N" 제거, 영문 소문자화.

> **승자 규칙을 정정한다 — `last_fetched_at`이 아니라 `modified_time`이다** [실측 2026-08-19].
> 원래 "필드 충돌은 `last_fetched_at`이 최신인 쪽 채택"이었는데, **같은 배치로 받으면
> 마이크로초 차이**다(실측 `08:41:57.045375` / `.045567`). 그건 "최신"이 아니라 적재
> 순서고, 그대로 쓰면 승자가 사실상 무작위로 정해져 F-Q(재현성)가 깨진다.
> **`modified_time`(원본이 밝힌 갱신 시각) 내림차순 → `content_id` 오름차순**으로 바꿨다.
> 구현: `app/places/dedupe.py::_merge_sort_key`.
>
> **좌표가 없으면 병합하지 않는다.** 병합은 행을 지우는 일이라, 이름만으로는 근거가 모자란다.
>
> 실측 결과 `PLACE` 435행에서 걸린 중복은 **2쌍뿐**이다(2번 규칙, 3번은 0건).
> `content_id`가 이미 `UNIQUE`라 1번은 구조적으로 0이다.

### F-D3-1. 미매칭 `place_id` 재매칭 (TTJ013 · 2026-08-19 추가)

"중복 제거"의 실제 무게는 `PLACE` 병합(2쌍)이 아니라 **P3가 남긴 미매칭 FK를 채우는
쪽**(9,867건)에 있었다. 판정 순서 — 후보가 2개 이상이면 **즉시 포기하고 NULL로 둔다**:

| 순서 | `method` | 규칙 |
|---|---|---|
| 1 | `exact_name` | 정규화 명칭 완전 일치 |
| 2 | `alias_name` | 지점명 절단(`/앞`)·괄호 제거·**지역명 제거** 후 일치 |
| 3 | `token_subset` | 어절 토큰 집합의 포함 관계. **방향에 따라 최소 토큰 길이가 다르다** — `PLACE ⊆ 출처`는 3자, `출처 ⊆ PLACE`는 4자 |
| 4 | `similarity` | 문자 유사도 ≥ 0.90 (F-D3 3번과 같은 값) |

**좌표는 매칭을 만들지 않는다. 기록하고, 거부만 한다** [실측]. 미매칭 중심 관광지의
최근접 `PLACE`가 0.8 m 떨어져 있어도 남남이었고(`KT&G상상마당/춘천아트센터` →
`댄싱카페인`), 반대로 같은 곳인데 4,060 m 떨어진 쌍도 있었다(`용화산자연휴양림` ↔
`국립 용화산자연휴양림`). 그래서 좌표는 5 km 초과일 때의 거부 조건 + 로그 기록으로만 쓴다.
근거·수치는 `app/places/matching.py` 모듈 docstring에 있다.

매칭은 **항상 시군구 안에서만** 한다. 지역을 모르는 행(`region_id IS NULL`)은 시도하지 않는다.
모든 병합·연결은 `PLACE_MATCH_LOG`에 남는다 (완료 기준: 병합 내역 추적 가능).

### F-D3-2. 결측·최신성 처리 (TTJ014 · 2026-08-24 구현)

TTJ015가 만든 `METRIC_SNAPSHOT` 382행(`no_data` 35 · `unavailable` 347)의 유형별 처리
방침. `status` 3분(R4)은 이미 TTJ006~008·TTJ015가 정확히 채워 두었으므로, 이 절이
정하는 건 **판정 로직이 아니라 3유형 각각의 운영 방침**과, 그걸 API 응답으로 어떻게
드러내는가다.

**유형 1 — 행정구역 개편으로 전년 비교 불가 (`visitor_change_rate` `no_data` 35건).**
2026년 개편 중 **전남+광주 통합(27곳)** 은 시군구 단위가 유지된 채 시도 코드만
바뀐 진짜 1:1 리네임이라 대응표를 만들 수 있다 — 반면 **화성시 분구(1→4)·인천 구역
재획정(3→4)(8곳)** 은 경계 자체가 바뀌어 옛 데이터를 나눌 근거가 없다. 그래서 방침을
둘로 쪼갰다:

- 27곳: `REGION_LEGACY_CODE` 대응표(`data-model.md` 신설 엔티티) + `app/regions/legacy_codes.py`
  하드코딩 표(코드가 아니라 **이름**으로 매핑 — TTJ015가 "코드 규칙으로 풀면 안 된다"고
  이미 실측 확인). `collect_visitor.py`의 지역 매칭이 `REGION` 다음으로 이 표를 폴백으로
  본다. 옛 코드로 온 2025-07 원본은 이미 `API_FETCH_LOG.raw_response`에 보존돼 있어
  **공공API를 다시 부르지 않고** `backfill_legacy_visitor.py`로 재반영했다 — 결과 27곳이
  `no_data` → `ok`로 전환됨(실측, 아래 표).
- 8곳: **영구 `no_data`.** `STRUCTURAL_REORG_UNMAPPABLE`(같은 모듈)에 사유를 박아 두고,
  `derive_visitor_change_rate`가 이 목록에 있는 지역은 "아직 안 모임"이 아니라 "구조적으로
  영구 없음"이라는 별도 사유 문장을 `formula`에 남긴다 — 화면·LLM이 "곧 채워짐"으로
  오독하지 않게(R2).

| 시점 | `visitor_change_rate` `no_data` |
|---|---|
| TTJ015 직후(2026-08-20) | 35건 |
| TTJ014 이후(2026-08-24, 실측) | **8건** (구조적으로 영구) |

**유형 2 — `PLACE` 미수집 지역의 `theme_fit` (`unavailable` 347건).** 테마 API
(A6·A7·A8·A11·A16)는 전국이 들어오지만 `PLACE`(A1·A4·A5)는 데모 대상
(`COLLECT_TARGET_REGIONS`, 지금 춘천·곡성) 두 곳만 수집돼 있다 — 나머지 지역은
`theme_fit`의 분모(`지역 총 장소 수`)를 만들 수 없다. **`PLACE` 수집을 전국으로 넓히는
대신, 테마 화면 노출 범위를 수집 지역으로 제한하는 쪽을 택했다** — 공모전 데모
범위·API 일일 한도(`external-api-spec.md` 3장, A3가 이미 절반을 쓴다)를 감안하면 전국
확장은 비현실적이고, `unavailable` 자체가 이미 "왜 없는지"를 정확히 말해 주는 값이라
데이터를 늘리지 않아도 R2를 어기지 않는다. 구현: `app/metrics/service.py::is_place_collected()`
— 지역 선택 UI(TTJ017 이후)가 이 함수로 테마 관련 지표를 노출할 지역을 미리 좁힌다.
**값은 그대로 347건 `unavailable`로 남는다** — 이건 고쳐야 할 결측이 아니라 정확한 신호다.

**유형 3 — 모니터링 관광지 없는 지역의 집중률 (`concentration_30d`/`concentration_risk`,
곡성 등).** TTJ008 원 구현은 "관광지 모니터링 자체가 없으면 행을 안 쓴다"였는데,
그 결과 곡성은 `concentration_30d`도 `concentration_risk`도 **행이 통째로 없었다** —
`no_data` 상태조차 없이 존재 자체가 없어서, 화면이 "관측 안 됨"과 "아직 계산 안 함"을
구분할 근거가 없었다(TTJ015가 만든 "계산 실패도 행으로 남긴다" 원칙이 원본 수집
단계에선 지켜지지 않고 있었던 것). 두 가지 응답 형태를 실측으로 확인했다 — A3가
`resultCode`로 진짜 NO_DATA를 주는 날도 있고, `resultCode`는 정상인데 `items`가 빈
배열로 오는 날도 있다(2026-08-24, 곡성). **둘 다 `concentration_30d` `no_data` 행 1건
(`value=NULL`)으로 남기도록 고쳤다** — `derive_concentration_risk`가 이미 "포인트가
비면 `no_data`"로 처리하는 로직을 갖고 있어서, 원본만 채우면 파생도 자동으로 맞았다.
구현: `app/metrics/collect_concentration.py` (설계결정 4).

**API 응답에서 결측 3종 노출 (`정보없음`/`이용불가`/`수집실패`).** `app/metrics/service.py::to_api_metric()`
하나로 통일한다 — 라우터마다 이 매핑을 따로 짜면 화면별로 다르게 오독할 문법이 생긴다.

```json
{
  "status": "no_data",
  "statusLabel": "정보없음",
  "value": null,
  "asOf": "2026-08-24",
  "ageDays": null,
  "freshness": null,
  "freshnessScore": null,
  "note": "이 지역엔 KT 이동통신 집중률 집계 대상 관광지가 없음 (A3 응답 0건, 2026-08-24 기준 재확인)"
}
```

`status` ↔ 한글 라벨: `ok`→정상, `no_data`→**정보없음**, `unavailable`→**이용불가**,
`fetch_failed`→**수집실패**. `value`는 `status != "ok"`면 항상 `null`이다 — 0이나
평균 같은 대체값을 넣지 않는다(R4 "셋 다 0으로 취급 금지"). `note`는 `ok`일 땐
`METRIC_SNAPSHOT.formula`(F-D4가 요구하는 산출 근거), 그 외엔 결측 사유를 그대로 옮긴다.

**최신성 점수 (신설 — `requirements.md` TTJ014가 요구했으나 이전까지 식이 없었다).**

```
ageDays = (오늘 − base_date).days
freshnessScore = clamp(1 − ageDays / STALE_DAYS, 0, 1)
freshness = "fresh"(ageDays ≤ FRESH_DAYS) | "aging"(≤ STALE_DAYS) | "stale"(초과)
```

임계값은 `app/config.py`의 `METRIC_FRESHNESS_FRESH_DAYS`(14)·`METRIC_FRESHNESS_STALE_DAYS`(45)
— A2 방문자수의 실측 발행 지연이 한 달 안팎이라(`collect_visitor.py`) 그보다 타이트하게
잡으면 정상 데이터도 상시 `stale`로 보인다. **기준은 `target_date`가 아니라 `base_date`다**
— `concentration_risk` 같은 예측형 지표는 `target_date`가 예측창 마지막 날, 즉 **미래**라
(`target_date`로 재면 `ageDays`가 음수가 나온다, 실측) `base_date`(계산·수집 시점)를 써야
한다. `status != "ok"`인 값은 신선도 자체를 말할 대상이 아니라서 `ageDays`/`freshness`/
`freshnessScore` 전부 `null`이다.

---

### F-D4. 파생지표 계산식 (TTJ015) — **구현 완료 2026-08-20, 실측으로 3건 정정 + 2026-08-27 정규화 방식 확정**

> 완료 조건이 "화면의 모든 파생지표에 산출 근거 표시"이므로, 각 식은 `METRIC_SNAPSHOT.formula`에 **변수에 값이 대입된 문자열**로 함께 저장한다. 구현: `app/metrics/derive.py`(순수 계산) + `app/metrics/derive_metrics.py`(배치). **`formula` 문자열은 화면에 그대로 노출할 수 있는 형태**로 만든다.

| 지표 | 식 (실제 구현) | 범위 | 결측 처리 |
|---|---|---|---|
| **방문자 증감률** `visitor_change_rate` | `(당월 방문자 − 전년 동월) / 전년 동월 × 100` — **단, 양쪽 해에 공통으로 적재된 날짜만 합산** | % (음수 가능) | 전년 동월 없음 → `no_data`, 0% 아님 |
| **수요 종합점수** `demand_score` | `0.5×percentile(수요) + 0.3×percentile(수요강도) + 0.2×percentile(다양성)` [정정 4] | 0~100 | 그룹 결측 또는 전국 표본 2곳 미만 → 가용 그룹만으로 가중치 재정규화 + `formula`에 "일부 지표 제외" 명기 (**`note` 컬럼은 없다**) |
| **다양성 보완도** `diversity_gap` | `(percentile(전국 중앙값 다양성) − percentile(해당 지역 다양성)) / 100` [정정 2, 4] | −1~1 | 양수 = 다양성 부족 = 신규 테마 여지. 전국 표본 0곳 → `no_data`, 1곳 → `unavailable`(백분위 미정의) |
| **집중 위험도** `concentration_risk` | `max(예측 30일 집중률) / 같은 예측창의 평균 집중률` [정정 1] | 배수 | ≥ `1.3` 이면 분산 제안 대상 (F-O3) |
| **테마 적합도** `theme_fit` | `검증 테마장소 수 / (지역 총 장소 수 + PLACE 미연결 테마장소 수)` [정정 3] | 0~1 | 검증(`verified=true`) 장소만 분자에 산입. 지역 `PLACE`가 0행이면 `unavailable` |

`percentile(x)` = 전국 지역 분포(자기 자신 포함) 안에서 `x`의 **백분위 순위** → 0~100
(`derive.percentile_rank`, 2026-08-27 확정 — 아래 "정정 4" 참고). **비교 화면(S3)의
정규화와 동일 함수를 쓴다** — 화면마다 다른 정규화 쓰면 값이 어긋남. 공식은
`(value보다 작은 값의 개수) / (전체 개수 − 1) × 100`, 동률은 평균 순위로 처리한다.
전국 표본이 **2곳 미만**이면 순위 자체가 정의되지 않으므로 `None`(결측)을 준다 — 예전엔
`max == min`(=표본 사실상 1개)일 때 50.0을 주는 min-max 방식이었으나 2026-08-27 폐기됐다
(아래 정정 4).

**A13~A15 원본 7종 → 3개 그룹 축약** (`derive.GROUP_CODES`). 그룹값은 소속 코드값의 **단순 평균**이고, 정규화는 그 그룹값에 건다. 가중평균을 쓰지 않는 이유: API가 이미 합성치를 주므로(하위지표 나열이 아님) 구성비를 다시 정할 근거가 없다 (`collect_demand.py` 설계결정 2).

| 그룹 | 원본 `metric_type` | 출처 |
|---|---|---|
| 수요 | `11`(관광서비스수요) `12`(문화자원수요) | A13 |
| 수요강도 | `21`(관광체류강도) `22`(관광소비강도) | A14 |
| 다양성 | `31`(관광객) `32`(관광소비) `33`(국제) | A15 |

#### 실측으로 고친 4건 (① ~ ③ 2026-08-20, ④ 2026-08-27)

**정정 1 — `concentration_risk`의 분모를 "과거 90일 평균"에서 "같은 예측창 평균"으로.**
A3(`tatsCnctrRatedList`)는 기간 파라미터가 없고 응답이 **호출한 날부터 앞으로 27~30일**뿐이다(`API_FETCH_LOG` 원본 실측 — `baseYmd` 최솟값 = 호출일). 과거 집중률은 A3로도 나머지 15종으로도 받을 수 없다. TTJ016으로 매일 모아도 쌓이는 건 "과거의 관측치"가 아니라 **"과거에 했던 예측"**이고 90일을 채우는 데 90일이 걸린다 — 공모전 일정 안에서는 영구히 `no_data`가 되어 F-O1 가중치 0.15가 통째로 죽는다. 지표의 의미("특정일에 얼마나 쏠리는가")와 임계값 `1.3`은 그대로 유지된다. 어느 기준선을 썼는지는 `formula`에 명시된다.

**정정 2 — `diversity_gap`에 `/100`.** 이 문서가 `norm()`을 0~100으로 정의해 두고 `diversity_gap` 범위를 −1~1로 적어 서로 어긋났다. 부호(양수=다양성 부족)와 대소 관계가 지표의 의미이고 F-O1이 이 값을 다시 `norm()`하므로, 문서에 적힌 **범위** 쪽을 살렸다.

**정정 3 — "커버리지 보정"을 분모 보정으로 정의.** 원문은 보정이 뭔지 정의하지 않았다. 실측이 그 필요를 그대로 보여준다: 분자(`PLACE_THEME` 3,626행, 테마 API 특성상 전국)와 분모(`PLACE` 433행, 데모 2개 지역만)가 **다른 모집단**이고, `PLACE_THEME` 3,626행 중 **3,447행이 `place_id IS NULL`**(TTJ013 재매칭 후에도)이다. 그 장소들은 실재하지만 `PLACE`에 없다. 그래서 **테마 소스에만 있고 `PLACE`에 없는 장소를 분모에 더한다** — 분자 ⊆ 분모가 보장돼 결과가 0~1을 벗어나지 않는다. 보정 없이 나누면 춘천 `반려동물`이 75/336이 되는데, 그중 53곳은 애초에 분모에 없는 장소다.

**정정 4 — 정규화를 min-max에서 백분위 순위로 바꿨다 (2026-08-27, 10장 미확정 #1 확정).**
2026-07 기준 전국 256개 지역 실측이 min-max 정규화의 붕괴를 수치로 보여줬다:

| 지표 | min | 중앙값 | max | 쏠림 |
|---|---|---|---|---|
| `demand_score`(min-max 시절) | 2.56 | **14.35** | 86.47 | 256곳 중 **180곳이 20 미만** |
| `diversity_gap`(min-max 시절) | −0.95 | **0.00** | 0.05 | 절반이 사실상 0 |

원인은 A15 `33`(국제 다양성)의 극단 이상치다 — 서울 중구 `442.98`, 강남구 `340.70`, 인천 영종구(공항) `331.00` vs 전국 최솟값 `65.72`. 한 지역이 min-max 범위의 대부분을 혼자 차지해 나머지 255곳이 하단에 뭉쳤다. TTJ018(비교 화면, 2026-08-24)이 근거를 더 쌓았다 — 중위권 지역 3곳(청주 청원구·담양군·오산시, `demand_score` 14.36/14.33/14.29로 서로 다름)의 비교 화면 `normalized`가 **14.06/14.03/13.98**로 사실상 겹쳤고, `diversity_gap`도 반대쪽 끝(0에 가까운 쪽)에서 같은 패턴(94.95/97.95/94.93)이 나와 — **붕괴가 분포 하단뿐 아니라 이상치가 끄는 반대쪽 끝에서도 대칭적으로 일어난다**는 게 확인됐다. `concentration_risk`는 다른 문제였다 — A3가 `COLLECT_TARGET_REGIONS`(춘천 1곳)만 수집해(TTJ008) 전국 `ok` 표본이 늘 1곳뿐이라, min-max의 `hi<=lo` 분기가 걸려 값과 무관하게 항상 `50.0`이 나왔다.

**결정: 백분위 순위(percentile rank)로 전환.** 값의 절대 크기가 아니라 순위만 보므로 극단 이상치 하나가 나머지 전체의 정규화 간격을 짓누르지 못한다. 공식은 위 "`percentile(x)`" 정의와 같다(`app/metrics/derive.py::percentile_rank`). **표본이 2곳 미만이면 순위 자체가 정의되지 않으므로, 예전처럼 50.0을 고정 반환하지 않고 `None`(결측)을 반환한다** — 50.0은 "보통"이라는 존재하지 않는 정보를 만들어 낸 것이었고, `concentration_risk`처럼 전국 표본이 늘 1곳인 지표에서 이 오류가 매번 재현되고 있었다.

**영향 범위가 두 갈래다.** ① `derive.demand_score()`·`derive.diversity_gap()` — `METRIC_SNAPSHOT`에 저장되는 파생지표 **값 자체**를 만드는 계산이라(F-O1이 이 값을 그대로 가중합산), 재계산 후 두 지표의 저장값 전부가 바뀐다(실측: `demand_score` 중앙값 14.35→**49.51**, 256곳 중 20 미만은 180→**41**곳; `diversity_gap`은 −0.95~0.05 범위에서 **−0.50~0.50**으로, p10/p25/p50/p75/p90이 각각 **−0.40/−0.25/0.00/0.25/0.40**으로 고르게 펼쳐짐). ② `app/trends/service.py::compare_regions()`의 화면 표시용 `normalized` 필드 — 저장값과 별개로 지역 간 비교 시 매번 재계산된다. 두 갈래 모두 같은 `percentile_rank()` 함수를 쓴다(정규화 방식이 화면마다 다르면 값이 어긋난다는 F-D4 원칙 유지). 상세 근거는 `app/metrics/derive.py` 모듈 docstring "스펙과 실측이 어긋나 고친 곳 4".

#### 저장 규약

- `base_date`/`target_date`: `visitor_change_rate`·`demand_score`·`diversity_gap`은 원본과 같은 달의 1일(둘이 같음, 예측 아님) / `concentration_risk`는 `base_date`=A3 예측 기준일, `target_date`=예측창 마지막 날 / `theme_fit`은 계산 시점(원본 `PLACE_THEME`에 날짜 차원이 없다)
- `metric_type`: `theme_fit`만 **`theme_fit:{테마명}`** 형태다. `METRIC_SNAPSHOT`에 테마 차원이 없는데 F-O2가 "테마별 `theme_fit` 상위 3개"를 요구하기 때문 (`data-model.md` 참고)
- `fetch_log_id`: **파생은 항상 `NULL`.** 공공API를 부르지 않으므로 가리킬 수집 이력이 없다 — 아무 로그나 붙이면 "이 값이 저 호출에서 나왔다"는 거짓말이 DB에 남는다. 파생의 출처는 `formula`가 대신한다
- 계산 실패도 **행으로 남긴다**(`status` = `no_data` / `unavailable`, 사유는 `formula`에). 행이 없으면 화면이 "지표 없음"과 "아직 계산 안 함"을 구분할 수 없다 (TTJ014 입력)

> **정정 (TTJ016, 2026-08-24) — `theme_fit`이 upsert 가 아니라 매일 새 행을 쌓고 있었다.**
> 유니크 키 `(region_id, metric_type, base_date, target_date)` 에서 `base_date=target_date=
> 계산 시점(as_of, 기본 오늘)`을 그대로 쓰다 보니 매일 키 자체가 달라져 upsert 가
> insert-only 로 동작했다 — 실측 2026-08-20 353행 + 2026-08-24 353행 = 706행 중복.
> **날짜를 유니크 키에서 빼는 대신, `derive_theme_fit`이 매 실행마다 기존 `theme_fit:%`
> 행을 전량 삭제하고 다시 쓰도록 고쳤다**(이 파생은 항상 `PLACE_THEME` 전체를 다시 읽어
> 전량 재계산하므로 삭제-재적재에 정보 손실이 없다). `target_date=as_of`는 유지해
> "마지막으로 언제 계산됐는지"는 여전히 보여줄 수 있다. 구현: `app/metrics/derive_metrics.py
> ::derive_theme_fit`. 이 수정이 처음 실행되는 순간 기존 706행도 353행으로 자동 정리됐다
> (실측 확인) — 별도 정리 스크립트는 만들지 않았다.

### F-D5. 수집 작업 스케줄링 (TTJ016)

**계층이 둘이다.** ① HTTP 콜 1건의 재시도는 F-D1(2s→4s→8s, 3회)이 이미 처리한다.
② 이 절은 그 위층 — **"이 수집기를 오늘 돌릴지"**와 **"job(=`collect_*.run()` 1회
호출) 전체가 실패하면 어떻게 할지"**다. 진입점은 `app/jobs/collect.py`
(`python -m app.jobs.collect`), 배포 목표는 EC2 crontab 03:00 (`deployment-spec.md` 7-1).

**갱신 주기표** (근거는 각 `collect_*.py` 파일 상단 설계결정):

| job | 주기 | 근거 |
|---|---|---|
| `collect_concentration` (A3) | 매일 | 예측값 자체가 매일 바뀐다. 일일 한도 절반을 먹는 유일한 API라 실행 순서도 맨 앞 |
| `collect_visitor` (A2) | 매일(증분) | 실측 발행 지연 ~1개월. 오케스트레이터가 "마지막 `ok` 확보일 + 1일 ~ 오늘"을 매일 계산해 스크립트에 넘긴다(스크립트 자체는 여전히 날짜를 자동 추정하지 않는다 — 그 판단을 스케줄러로 위임한 것) |
| `collect_demand` (A13~15) | 매월 | `baseYm` 월간 통계. **전달**(`YYYYMM`)로 호출 — A4·A5 와 같은 지연 패턴으로 유추(이쪽은 미실측이었는데, 2026-08-24 첫 스케줄 실행에서 전달 조회로 실제 신규 반영이 나와 유추가 맞았음을 확인) |
| `collect_places` (A1·A4·A5) | 매월 | A4·A5 실측 갱신 주기(매월 8일)에 맞춤. A1 은 스크립트 자체가 "오늘 이미 수집" 단위로 스킵해 매달 최신 상태로 재수집됨 |
| `collect_themes` (A6·A7·A8·A11·A16) | 매주 | ⚠️ **이 다섯은 스크립트 안에 "이미 수집됨" 스킵이 아예 없다** — 매일 돌리면 정적인 전국 데이터를 그대로 재수집해 한도만 태운다. 오케스트레이터가 주기를 강제하는 이유가 바로 이 다섯. 주기 값 자체는 실측이 아니라 임의 지정(매뉴얼에 갱신 주기 정보 없음) |
| `collect_media` (A9·A10·A12) | 매주 | 위와 같은 이유(스킵 로직 없음) |
| `derive_metrics` | 매일 | 공공API 호출이 없어 값만 순수 계산. 앞의 여섯이 갱신한 원본을 즉시 반영하려면 매일 돌아야 하고, 항상 실행 순서 맨 끝(원본이 갱신된 뒤에 계산해야 함) |

**job 레벨 재시도**: `QuotaExceededError`·`AuthConfigError`·`UnknownOperationError`는
재시도해도 같은 결과라(`shared/tour_api.py`) 즉시 실패 처리하고 다음 job 으로 넘어간다.
그 외 예기치 못한 예외는 `JOB_RETRY_MAX`(기본 2)회까지 `JOB_RETRY_BACKOFF_SEC`(기본 30초)
간격으로 재시도한다. **job 하나의 실패가 나머지 job 을 막지 않는다** — F-D1 "배치 전체
중단 금지"의 job 레벨 버전.

**마지막 성공 시각·실패 건 조회**: `JOB_RUN`(`data-model.md`) 이 job 1회 실행 단위로
시작·종료·상태·재시도 횟수·오류 메시지·요약 텍스트를 기록한다. `API_FETCH_LOG`(HTTP 콜
1건 단위)와는 다른 층위 — 완료 기준("실패 건을 로그에서 확인 가능")은 이 테이블로
채운다:

```sql
SELECT job_name, MAX(started_at) FROM job_run WHERE status = 'success' GROUP BY job_name;
SELECT * FROM job_run WHERE status = 'failed' ORDER BY started_at DESC;
```

**실측 (2026-08-24, 실제 배포 대상 지역 `51110`·`12720`으로 전체 실행)**: 7개 job 전부
`success`, 총 소요 약 52초. 두 번째 연속 실행에서는 `daily` 둘(`collect_concentration`·
`collect_visitor`)과 `derive_metrics`만 다시 돌고 `monthly`·`weekly` 넷은 전부 건너뜀 —
주기 게이팅이 실제로 재수집을 막는 것까지 확인했다. `collect_visitor`는 이 실행으로
마지막 확보일이 2026-07-15 안팎에서 **2026-07-25**로 전진했다(2026-07-26 이후는 여전히
`no_data`) — 약 1개월 지연이 그대로 재현.

---

## 2. 기회 감지 (팀원1)

### F-O1. 기회 시그널 점수 (TTJ019)

```
score = 100 × ( w1·norm(visitor_change_rate)
              + w2·norm(demand_score)
              + w3·norm(diversity_gap)
              + w4·norm(concentration_risk) )

초기 가중치: w1=0.30, w2=0.30, w3=0.25, w4=0.15   (합 1.0)
카드 생성 임계치: score ≥ 60
```

**각 지표의 출처 API** (`external-api-spec.md` 1장):

| 지표 | 가중치 | 출처 |
|---|---|---|
| `visitor_change_rate` | 0.30 | **A2** `한국관광공사_빅데이터_지역별 방문자수_GW` |
| `demand_score` | 0.30 | **A13** `지역별 관광 자원 수요` + **A14** `지역별 관광 수요 강도` |
| `diversity_gap` | 0.25 | **A15** `지역별 관광 다양성` |
| `concentration_risk` | 0.15 | **A3** `관광지 집중률 방문자 추이 예측 정보` |

- 구성 지표가 `fetch_failed`면 **카드를 만들지 않는다** (0점 처리 아님) — 데이터 없는 걸 "기회 없음"으로 오독하지 않게
- 따라서 **A13~A15 활용신청이 누락되면 기회 카드가 한 장도 생성되지 않는다.** 가중치 합 0.55가 이 셋에서 나온다 (2026-08-16 확인)
- `score_inputs` jsonb에 원 지표값 + 사용 가중치 + 정규화 기준일 저장 → 동일 입력 재현 보장 (R5)
- 갱신: 스케줄러 주기 실행. 사용자 조회는 캐시 읽기 전용 (요구사항 4.3)

#### 구현 정정 (2026-08-27, TTJ019 — `app/opportunities/scoring.py`)

**`norm()`이 무엇인지 원문에 정의가 없다.** `app/metrics/derive.py::percentile_rank()`를
그대로 썼다 — `app/trends/service.py::compare_regions()`(TTJ018)가 이미 같은 함수로
`demand_score`·`diversity_gap`·`concentration_risk`를 화면 비교용으로 재정규화하는
선례가 있고(이미 정규화된 합성치인 `demand_score`를 다시 정규화하는 것도 포함), "화면마다
다른 정규화를 쓰면 안 된다"(F-D4 원칙)를 따르면 F-O1이 새 공식을 만들 이유가 없다.
`percentile_rank()`가 0~100을 반환하므로 `norm(x) = percentile_rank(x, population) / 100`
이고, 가중치 합이 1.0이면 `100 × Σ wᵢ·norm(metricᵢ) == Σ wᵢ·percentile_rankᵢ` — 구현은
후자 형태로 곧장 계산한다(수학적으로 동일).

**정정 1 — "`fetch_failed`면 카드를 만들지 않는다"는 실측 결과 이 네 지표에선 결코
관측되지 않는 조건이었다.** `fetch_failed`는 "공공API 호출 자체가 실패했다"는 뜻이라
원본 수집(`collect_*.py`)에만 나온다 — 파생 계산(`derive.py`, F-D4)은 원본이 없거나
(`no_data`) 계산이 불가능하면(`unavailable`) 그 자체를 상태로 남기고, 원본 수집이
`fetch_failed`였던 행은 애초에 `status == "ok"`가 아니라 파생 계산의 입력 후보에서
자연히 빠진다. 따라서 F-O1 구현은 **`status != "ok"`(`no_data`/`unavailable`/
`fetch_failed` 전부)를 "결측"으로 취급**한다 — `metrics/service.py::to_api_metric()`
이 이미 세운 "세 결측 상태 모두 값이 없다"는 원칙과 같다.

**정정 2 — `concentration_risk`는 계산 가능할 때만 포함, 아니면 제외 후 나머지
가중치로 재정규화한다(원문엔 없던 규칙, TTJ018이 예고한 대로 TTJ019가 결정).**
TTJ018 실측: A3가 `COLLECT_TARGET_REGIONS`(춘천만 `ok`)만 수집해 전국 표본이 항상
1곳뿐이고, `percentile_rank()`는 표본 2곳 미만이면 `None`을 반환한다 — 즉 지금은
이 지표를 F-O1에 넣어도 항상 계산 불가다. "그대로 반영"(0으로 채움, 존재하지 않는
정보를 만들어 냄)과 "완전 제외"(A3 수집 범위가 넓어져도 코드를 다시 고쳐야 함) 대신,
**계산 가능하면 포함하고 아니면 그 성분만 빼고 나머지 가중치를 1.0으로 재정규화**하는
쪽을 택했다 — `derive.demand_score()`가 하위 그룹(수요·수요강도·다양성)에 이미 쓰는
패턴과 정확히 같다. A3 수집 대상이 늘어 전국 표본이 2곳 이상 되면 코드 변경 없이
자동으로 다시 반영된다(자기 치유). **필수 3개(`visitor_change_rate`·`demand_score`·
`diversity_gap`)에는 이 재정규화를 적용하지 않는다** — A2·A13~15는 A3와 달리 전국
커버라 결측이 나오면 "구조적으로 늘 결측"이 아니라 "그 지역에 실제 데이터 공백이
있다"는 뜻이고, 그런 지역까지 점수를 만들면 근거가 옅은데도 숫자가 나와 버린다.

**실측 검증 (2026-08-27, 로컬 DB `tteuljido_pgdata`, `scripts/opportunity_score_smoke.py`,
전국 269개 지역)**: 재현성(전 지역 점수를 두 번 계산해 `score`·`reason`·`score_inputs`
완전 일치) 확인, 임계치 경계값(59/60/61 → `aboveThreshold` False/True/True, `>=`
정확히 동작) 확인. **`concentration_risk`는 실제로 269개 지역 전부에서 항상 제외됐다**
(전국 표본 1곳 — TTJ018 예측 그대로 재현). 흥미로운 점: **춘천(`51110`)은
`concentration_risk` 자체는 `status="ok"`(값 1.5657, A3 정상 수집)인데도 제외됐다**
— "값이 없어서"가 아니라 "비교할 전국 표본이 없어서"다(제외 사유가 "전국 표본 1곳 —
백분위 정의 불가"로 곡성의 "지표 결측"과 다르게 기록됨 — `score_inputs.excluded`로
두 원인이 구분된다). 점수 산출 결과: 269곳 중 **248곳 `ok`, 21곳 `no_data`**(대부분
인천 재획정 4곳처럼 F-D4가 이미 기록한 "전년 비교 영구 불가" 구조적 결측 — TTJ014),
**74곳이 임계치(60) 이상.** 최고점은 태안군(`44825`, 84.43) — 세 지표 모두
전국 상위권이면서 서로 다른 성격(방문자 증가·수요·다양성)이 겹친 사례.

### F-O2. 테마 후보 추론 (TTJ020)
1. 지역 내 `PLACE_THEME.verified = true` 인 테마별 장소 수 집계
2. 장소 수 ≥ 3 인 테마만 후보 (근거 1곳짜리 테마로 상품 못 만듦)
3. `theme_fit` 내림차순 상위 3개 선택
4. LLM에는 **선택된 테마의 근거 장소 목록만** 전달. 테마명 자체를 LLM이 창작하지 않음

#### 구현 정정 (2026-08-27, TTJ020 — `app/opportunities/themes.py`·`service.py`)

**1~3단계는 원문에 알고리즘이 그대로 적혀 있어 새로 판단할 게 없다.** TTJ019(F-O1)가
`norm()` 정의를 새로 내려야 했던 것과 달리, 여기서 코드가 하는 새 판단은 "LLM 호출을
언제·무엇으로 하는가"뿐이다 — 테마 선정·순위는 이미 저장된 `theme_fit:{테마}` 스냅샷
(TTJ015)을 정렬하는 순수 함수(`themes.select_theme_candidates()`)이고, 완료 기준
("모든 테마에 근거 장소가 1곳 이상")은 **이 함수만으로 이미 충족**되어 LLM 호출 성패와
무관하다(`themes.py` 모듈 docstring "결정 5").

**지역 게이팅 — `metrics/service.py::is_place_collected()`를 재사용.** `api-contract.md`
트렌드 대시보드 절이 이미 "테마 화면(TTJ020 계열)은 `PLACE` 수집 대상(춘천·곡성)으로
지역 선택을 제한한다"고 정책을 명시해 뒀다(TTJ014 결정) — 새로 정한 게 아니라 있는
정책을 그대로 따랐다. `PLACE` 미수집 지역은 `theme_fit`이 항상 `unavailable`이라
(TTJ015) 순위를 매길 근거 자체가 없다.

**LLM 응답의 근거 검증은 스키마 `enum` 제약이 1차 방어선이다.** `usedPlaceNames`의
JSON Schema를 `{"items": {"enum": [해당 테마의 evidence 이름 목록]}}`으로 만들었다 —
자유 문자열이 아니라 **evidence 이름 집합 자체가 스키마**라, 스키마를 지키는 응답은
구조적으로 근거 밖 이름을 낼 수 없다. `parse_theme_pitch_result()`의 후처리 필터(evidence
밖 이름 제거)는 이 위에 얹는 방어 한 겹이다 — 스키마를 느슨하게 해석하는 프로바이더나
자유 텍스트 폴백 경로까지 대비한 것이지, 정상 경로에서 걸릴 일은 드물다(mock 검증 참고).
**단, `pitch` 자유 텍스트 문장 자체에 근거 밖 장소명이 섞여 들어가는 것은 이 방어선
밖이다** — 문장 단위 고유명사·수치 전수 대조(F-Q1)는 TTJ058 몫이라 새로 만들지 않았다.

**실측 검증 (2026-08-27, 로컬 DB `tteuljido_pgdata`, `scripts/theme_candidate_smoke.py`,
`PLACE` 수집 대상 2곳 — 춘천·곡성)**:

- **완료 기준 충족** — 후보로 뽑힌 모든 테마가 근거 장소를 갖는다. 춘천은 무장애(126곳,
  1위)·반려동물(75곳, 2위)·캠핑(49곳, 3위) 3개, 곡성은 무장애(22곳, 1위)·캠핑(18곳,
  2위) 2개가 후보로 나왔다.
- **곡성은 애초에 5개 테마 중 2개만 계산 대상이 된다.** `PLACE_THEME` 집계 자체가
  반려동물·웰니스·걷기 3개 테마에서 **행이 0건**이다(`_theme_aggregates()`가 GROUP
  BY로 만들므로 행이 없으면 집계 자체가 생기지 않는다) — 이건 "후보에서 탈락"이
  아니라 "계산 대상에 애초에 없음"이라 `excluded` 사유 목록에도 나타나지 않는다.
  걷기 0건은 `test-plan.md` 9-3장이 이미 기록한 사실(두루누비 A8 코스 자체가 곡성에
  없음)과 일치하지만, 반려동물·웰니스가 곡성에서 0건인 것은 이번에 처음 확인했다 —
  곡성 F-O2 후보는 구조적으로 최대 2개까지만 나올 수 있다는 뜻이다(THEME_CANDIDATE_LIMIT
  3을 채우지 못함). "후보 3개 미만"과 "결과가 잘못됨"을 구분하려면 화면(TTJ022~)이
  이 차이를 알아야 한다.
- **춘천 웰니스는 집계엔 잡히지만 순위 밖으로 밀린다.** 검증 장소 3곳(`THEME_MIN_PLACES`
  경계값과 정확히 같다)으로 후보 자격은 얻지만 `theme_fit=0.0089`(4개 중 최하위)라
  상위 3개 선정에서 제외된다 — `excluded` 목록에 "상위 3개 밖(순위 밀림)" 사유로 남는다.
- **`theme_fit` formula가 커버리지 보정(TTJ015 "정정 3")을 그대로 물려받는다** — 예:
  춘천 캠핑은 `49 / (338 + 49) = 0.127`으로, 분모의 커버리지 보정 49곳 전부가 A7(고캠핑,
  `PLACE`와 다른 ID 공간)이라 연결 0/49다. `theme_fit` 값 자체가 이미 이 사정을 반영한
  결과라 F-O2가 새로 보정할 게 없다.
- **LLM 근거 필터링 — mock 프로바이더로 결정적 검증 + 실키(Gemini) 1건 종단 성공 확인.**
  `LLM_PROVIDER=mock`으로는 결정적으로 3개 테마 전부 `status="ok"`,
  `dropped_place_names=[]`(스키마 `enum` 제약 덕에 mock이 채우는 더미값 자체가 이미
  evidence 첫 항목이라 걸러질 게 없음 — 위 "스키마 enum 제약" 문단이 예측한 그대로).
  **실키(`LLM_PROVIDER=gemini`)로 여러 차례 호출한 결과 최소 1건은 완전히 성공했다**
  (춘천 무장애 — `status="ok"`, `stop_reason="complete"`, `pitch`="춘천시는 남이섬,
  소양강댐, 구곡폭포 등 다양한 자연 및 관광 자원을 보유하고 있어 무장애 여행 코스로
  연계하기에 적합합니다...", `used_place_names=["남이섬","소양강댐","구곡폭포"]` — 셋
  다 실제 evidence 목록에 있는 이름 그대로이고 `dropped_place_names=[]`) — **파이프라인
  전체(프롬프트 조립 → 스키마 강제 → 파싱 → 근거 필터링)가 실키로도 의도대로 동작함을
  실증**했다. 나머지 다수 호출은 `status="llm_failed"`로 끝났는데, 원인은 "네트워크
  불안정"이 아니라 구체적으로 셋이다(`--region` 상세 로그로 확인): ① `stop_reason=
  "max_tokens"` 1건 — `THEME_PITCH_MAX_OUTPUT_TOKENS`(400)가 `gemini-3.7-flash`의
  구조화 출력(스키마 강제 + 내부 추론 토큰 포함)에 간혹 부족했을 가능성, ② 무료 티어
  요청 한도 초과(`429 quota exceeded... limit: 20, model: gemini-3.7-flash`)가 대부분,
  ③ `401 Request is missing required authentication credential` 1건. **②가 유독 많이
  뜬 이유는 이 모듈 설계 문제가 아니라 이번 세션 운영상의 우연으로 보인다** — 절전으로
  끊긴 이전 시도에서 죽지 않고 남아 있던 좀비 프로세스 2개가 같은 API 키로 이 실행과
  동시에 계속 호출하고 있었다(무료 티어 분당 20건 한도를 여러 프로세스가 나눠 쓰면
  정상적인 순차 호출로도 쉽게 소진된다). 어느 원인이든 `parse_theme_pitch_result()`는
  설계한 대로 `status="llm_failed"`(`stop_reason != "complete"`)로 정확히 분류했고,
  `pitch`는 `None`으로 버려졌다 — 성공/실패 모두 이 모듈이 의도대로 동작한 결과다.
  재현성 요구가 걸린 근거 집합(테마·순위·evidence 목록)은 이 실패들과 무관하게
  그대로였다("LLM 텍스트만 비결정"이라는 전제, `themes.py` "결정 5"). **다음 세션이
  실키 전량 검증을 하려면** 좀비 프로세스가 없는 깨끗한 상태에서, `THEME_PITCH_MAX_
  OUTPUT_TOKENS`를 좀 더 넉넉히(예: 800) 올려 재시도하는 것부터 볼 것 — 429는 시간이
  지나면(응답 메시지의 `retry in Ns` 그대로) 자연 해소된다.

### F-O3. 방문 분산 기회 (TTJ021)
1. `concentration_risk ≥ 1.3` 인 중심 관광지 추출
2. `PLACE_RELATION`에서 해당 중심의 연관 장소 조회
3. 연관 장소 중 **자체 집중률이 중앙값 이하**인 곳 = 분산 후보
4. 카드에 중심·연관 관계와 `rank`를 함께 표시 (완료 조건)

LLM 을 쓰지 않는다 — F-O3 4단계 어디에도 자유 텍스트 생성이 없고, 전부 이미 있는 값의
필터링·정렬이다(F-O2 "결정 1"이 세운 "추론은 정렬이지 생성이 아니다"와 같은 판단).

#### 구현 정정 (2026-08-27, TTJ021 — `app/opportunities/distribution.py`)

**원문의 "장소 단위 집중률"은 우리 데이터에 없다 — 1·3단계 둘 다 대체 신호로 바꿨다.**
`concentration_risk`(F-D4)는 `METRIC_SNAPSHOT`에 **지역 단위로만** 저장된다(TTJ008
설계결정 2, A3 관광지별 원본을 지역 평균으로 이미 축약). 그 원본조차 관광지 식별자가
**이름뿐**이라(`tAtsNm`, 코드 없음) A4·A5(Tmap 32자리 해시)와 조인할 방법이 없다 —
있다면 A1↔A4/A5처럼 새 명칭 매칭 파이프라인을 또 만들어야 해서 이 작업 범위를 넘어선다.

- **1단계(추출 기준)를 지역 단위 게이팅으로 바꿨다.** 그 지역의 최신 `concentration_risk`가
  `status=="ok"` 이고 `CONCENTRATION_RISK_THRESHOLD`(1.3) 이상이면 지역 전체를 "분산 제안
  대상"으로 본다 — **절대값 비교라 F-O1이 겪은 "전국 표본 부족" 문제(TTJ018·019)가 애초에
  발생하지 않는다**(백분위 정규화가 필요 없다, 값 자체가 있으면 바로 비교 가능).
- **"중심 관광지"는 `PLACE_HUB`(A4)가 아니라 `PLACE_RELATION.center`(A5)로 잡았다** —
  완료 기준 원문이 "`PLACE_RELATION` 활용"이라고 명시했고, `PLACE_HUB`만 중심으로 인정하면
  TTJ009가 이미 실측한 함정이 재현된다(**곡성군은 `PLACE_HUB`가 0건**이라 소규모 지역의
  분산 제안이 통째로 사라진다 — `data-model.md` `PLACE_HUB` 절 "A5와 합치지 않는 이유"와
  같은 이유). `PLACE_HUB`가 있으면(비어 있지 않으면) 교집합으로 후보를 좁히고(중심성이
  약한 A5 단독 항목의 소음을 줄임), 0건인 지역만 `PLACE_RELATION` 중심 전체로 폴백한다.
  **`hub_tats_cd`(A4)와 `center_tats_cd`(A5)는 명칭 매칭이 필요 없다** — 실측(로컬 DB
  직접 JOIN, 2026-08-27) 결과 두 코드는 같은 Tmap POI 코드 공간이라 원본 코드로 바로
  교집합이 나온다(춘천 25곳, `data-model.md`에 이미 적혀 있던 값과 일치) — A1↔A4/A5의
  25% 매칭 상한은 여기 적용되지 않는다.
- **3단계 "median 이하"는 계산할 수 없어 "이미 알려진 중심이 아님"으로 대체했다.**
  연관 장소의 자체 집중률도 존재하지 않으므로 median 자체를 낼 데이터가 없다. 대신
  연관 장소가 (어느 지역에서든) `PLACE_HUB`에 이미 올라 있으면 "이미 알려진 중심"으로
  보고 제외한다 — `PLACE_HUB`가 "얼마나 중심적인가"를 이미 평가해 둔 유일한 장소 단위
  신호이기 때문이다. **완전한 대체는 아니다** — `PLACE_HUB`에 없다고 반드시 한산하다는
  뜻은 아니다. 이 한계를 카드 문구에 "median 이하로 검증됨"처럼 과장하지 않도록
  `RegionDispersionResult.hub_basis`·`DispersionHub.excluded_related_count`로 근거를
  투명하게 남긴다(TTJ022가 카드 문구를 쓸 때 참고).
- **`place_id`(A1) 매칭 상한(25~45%, TTJ009·013)은 이 기능을 막지 않는다.** 관계 자체는
  `center_tats_cd`·`related_tats_cd`·이름 같은 A5 원본 필드만으로 성립하고 `place_id`를
  요구하지 않는다 — 어떤 중심에 연관 장소가 0건이면 "매칭 실패로 못 찾음"이 아니라 A5
  원본에 그 중심의 데이터가 없다는 사실 그대로다(A5는 시군구 1콜로 전체를 주므로 부분
  실패가 없다). `place_id`는 카드에 `PLACE` 부가 정보를 얹을 수 있는지의 문제일 뿐이다.
- **`PLACE_HUB.base_ym`을 유니크 키에 넣은 이유로 미리 적혀 있던 "순위 변동이 TTJ021
  입력"은 이번엔 쓰지 않았다.** 실측(2026-08-27) 결과 `PLACE_HUB`엔 지금 `base_ym`이
  전 지역 `202607` 한 달치뿐이라(TTJ009 이후 재수집 없음) 월별 순위 변동 자체를 계산할
  데이터가 아직 없다 — 2개월치가 쌓이면(TTJ016 월간 스케줄) 재검토할 수 있는 방향으로
  남겨 둔다.

**실측 검증(2026-08-27, 로컬 DB `tteuljido_pgdata`, `scripts/dispersion_opportunity_smoke.py`,
춘천·곡성 대상)**: 재현성(두 지역 각각 두 번 계산해 완전 일치) 확인. 게이팅 확인 — 춘천
(`concentration_risk=1.5657 ≥ 1.3`)은 통과, 곡성(`concentration_risk` 자체가 `no_data`,
A3 관측 대상 관광지 없음 — TTJ008)은 `gated=True`. 춘천은 `PLACE_HUB`∩`PLACE_RELATION`
중심 25곳 전부가 분산 후보를 1건 이상 냈다(제외된 중심 0곳). **부수 발견**: 연관 장소
"카페감자밭"이 25곳 중 20곳의 후보 목록에 공통으로 등장한다(`PLACE_HUB`엔 없어 제외되지
않음) — 실제로 인기 있는 곳이라 자체 신호로는 걸러지지 않는, "median 이하" 대체 신호의
한계가 실측으로 드러난 사례다. 카드 생성(TTJ022)이 여러 중심에 반복 등장하는 연관
장소를 어떻게 다룰지(그대로 둘지, 노출 빈도로 가산/감산할지)는 이번 세션에서 정하지
않았다 — 다음 세션 판단 사항으로 남긴다.

### F-O4. 카드 생성·중복 방지 (TTJ022, 025)
- `dedup_key = hash(region_id + theme + product_format)`
- 동일 키 카드 존재 시: `score` 변동 ±10 미만이면 **갱신만**(신규 알림 없음), ±10 이상이면 갱신 + 신규 알림
- `review_by` = 계산 기준일 + 30일 (집중률 예측 지평과 일치)
- `reason` 문장은 `score_inputs`에 있는 지표만 인용. 근거에 없는 수치·지명 등장 시 F-Q1에서 걸러짐

#### 구현 정정 (2026-08-28, TTJ022 — `app/opportunities/cards.py`·`models.py`·`service.py`)

**원문에 없던 핵심 판단 — "F-O1 임계치"는 카드 개별 항목이 아니라 카드 생성 자체의
게이트다.** F-O1 원문이 이미 "카드 생성 임계치: score ≥ 60"이라고 명시해 뒀다(F-O1) —
그래서 `generate_cards()`는 `compute_all_scores()`로 전 지역 F-O1 점수를 먼저 구하고,
그 게이트(`status=="ok" and above_threshold`)를 통과한 지역에서만 F-O2(테마)·F-O3(분산)를
호출해 카드 내용을 채운다. 이 지역의 카드 전부가 **같은 F-O1 점수를 공유**한다 — F-O2·
F-O3는 TTJ020·021이 이미 F-O1과 독립적으로 설계해 뒀고(체크리스트가 TTJ022 몫으로
남긴 판단), F-O1은 문(門), F-O2·F-O3는 그 문을 연 뒤의 내용물이라는 관계로 정리했다.

**실측(2026-08-28, 로컬 DB)이 이 설계가 실제로 데모 지역 하나를 가른다는 걸 보여줬다.**
춘천(`51110`)은 F-O1 점수 62.43 ≥ 60(게이트 통과, 카드 4장: 테마 3 + 분산 1), 곡성
(`12720`)은 58.7 < 60(게이트 탈락) — 곡성은 F-O2 후보(무장애 22곳·캠핑 18곳)가 이미
계산돼 있는데도 **카드가 0장 나온다.** 이건 결함이 아니라 `screen-design.md` S2가 이미
준비해 둔 화면 상태다("기회 카드 0건 → '현재 감지된 기회가 없습니다. 필터를 완화해
보세요.'") — 곡성이 그 상태를 실제로 시연할 수 있는 지역이 됐다.

**카드 종류(`product_format`)는 `PROPOSAL_CANDIDATE.type`(`data-model.md`)의 기존 값을
그대로 재사용했다** — F-O2(테마 근거 상품화) → `체류시간 연장형`, F-O3(분산 제안) →
`방문 분산형`. `theme`은 F-O2 카드에만 값이 있고 F-O3 카드는 `NULL`(테마 개념이 없다).

**`OPPORTUNITY_PLACE.role`은 `data-model.md` 정본대로 `중심 관광지`/`연관 관광지` 둘뿐이고,
F-O2(테마) 카드도 예외 없이 이 둘을 쓴다** — `screen-design.md` S2 목업이 테마 카드에도
"근거 장소: 남이섬(중심) 외 2곳"처럼 중심/연관 구분을 요구했기 때문이다. F-O2 근거
장소는 원래 중심/연관 구조가 없는 평평한 목록이라, `distribution.py`(F-O3)가 이미
검증해 둔 신호(그 지역 `PLACE_HUB`에 실제로 오른 장소인가)를 재사용해 나눴다 — 매칭이
하나도 없으면 목록의 첫 장소를 중심으로 대체 표시하고, 이 대체 여부는
`score_inputs.theme.centerBasis`에 투명하게 남긴다.

**F-O3 카드는 지역당 1장이고, 중심(hub)은 상한(`OPPORTUNITY_DISPERSION_HUBS_PER_CARD`,
10)만큼만 담는다.** `dedup_key` 공식에 "중심" 구분이 없어(F-O4 원문 그대로) 지역 1곳의
F-O3 산출물은 카드 1장이어야 하는데, 춘천처럼 중심이 25곳까지 나오는 지역(TTJ021 실측)을
전부 담으면 `OPPORTUNITY_PLACE` 행수·`reason` 길이가 통제 불능이 된다 — `hub_rank`(A4
순위)가 있는 것부터 상한만큼만 담고, 나머지는 `reason`에 총량 사실로만 언급한다.

**TTJ021이 "카드 생성이 정할 것"으로 남긴 반복 등장 연관 장소 문제(연관 장소
"카페감자밭"이 춘천 25개 중심 중 20곳에 공통 등장)를 이번에 결정했다 — 같은 장소가
여러 중심에 걸쳐 나오면 하나로 병합하고 가장 좋은(작은) `rank`만 남긴다**
(`cards.py::_dedupe_related()`). 실측: 춘천 분산 카드의 근거 장소가 병합 전 60행
(중심 10 + 연관 50, 중복 포함)에서 병합 후 34행(중심 10 + 서로 다른 연관 24)으로
줄었다. 병합되어 사라진 행 수는 버리지 않고 `score_inputs.dispersion.
mergedDuplicateRelated`에 남긴다.

**`reason`은 전부 규칙 기반이다, F-O2의 LLM `pitch`를 인용하지 않는다.** F-O4 원문
"근거에 없는 수치·지명 등장 시 F-Q1에서 걸러짐"을 지금 시점에 만족하려면 재현
가능해야 하는데, F-O2의 LLM `pitch`는 evidence 이름 **배열** 필터링(TTJ020 결정 4)만
거쳤을 뿐 문장 내부 환각 검증(F-Q1)은 아직 없다(TTJ058 몫) — `pitch`는 카드에 별도
컬럼(`pitch`/`pitch_status`)으로만 보존해, 화면(TTJ023+)이 "참고용 LLM 설명"과 "검증된
`reason`"을 구분해서 쓸 수 있게 했다. **이 분리의 실효성이 실측으로 그대로
증명됐다** — 실키(`LLM_PROVIDER=gemini`)로 카드 생성을 돌렸더니 무료 티어 분당
한도에 걸려 테마 3건 전부 `pitch_status="llm_failed"`(429/500)로 끝났는데도, 카드
4장은 전부 정상 생성되고 `reason`은 여전히 근거 범위 안이었다 — `reason`이 LLM
출력에 의존했다면 이 실행에서 카드가 0장 나왔을 것이다.

**`OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE`는 `data-model.md` 정본보다 컬럼이 늘었다** —
`pitch`/`pitch_status`(위 문단), `place_name`/`source_api`/`rank`(근거는
`data-model.md` 해당 절 참고, 요지: `place_id` 매칭 상한이 최대 75%까지 낮다는 게
TTJ009·013으로 이미 실측돼 있어 `place_id` NOT NULL로는 근거의 대부분이 저장 단계에서
사라진다).

**"캐시성 테이블"(`data-model.md` 4.3 결정)이 실제 upsert 정책에 그대로 반영됐다** —
`generate_cards()`는 매 실행마다 전 지역을 다시 계산해 `dedup_key`로 upsert하고,
이번 실행에서 재생성되지 않은 기존 카드(게이팅 조건이 더 이상 안 맞아 사라진 것)는
**삭제**한다(실측: `OPPORTUNITY_SCORE_THRESHOLD`를 임시로 999로 올려 전 지역 게이트를
닫으면 기존 카드 4장이 전부 `deleted_stale`로 삭제되는 것을 확인). F-O4 "±10" 재알림
판정(`cards.score_delta_triggers_renotify()`)도 함께 구현했다 — ~~`NOTIFICATION` 테이블
(TTJ025)이 아직 없어 알림 행을 만들지는 않는다~~ → **TTJ025(2026-08-29)가 이어받아
`NOTIFICATION` 테이블·알림 적재·`POST /{id}/read`를 완성했다.** 상세는 아래
"TTJ025 구현" 절.

**스케줄러(`app.jobs.collect`) 등록은 이번 세션 범위 밖이다** — 그 모듈 docstring
"하지 않는 것" 절이 이미 "기회 카드 재계산(`deployment-spec.md` cron 03:30 줄)은
다음 단계"라고 남겨 뒀다. `generate_cards()`는 지금은 스크립트(`scripts/
opportunity_card_smoke.py`·`notification_smoke.py`)로만 실행된다.

#### TTJ025 구현 (2026-08-29)

`app/opportunities/notifications.py`(순수 함수 — 사유 분류·중복방지 키) +
`service.py::_persist_notifications()`(영속화, `generate_cards()`와 **같은 트랜잭션**) +
`mark_card_read()`(`POST /api/opportunities/{id}/read`).

- **알림 생성이 `generate_cards()` 호출부가 아니라 그 함수 내부인 이유**: F-O4 재알림
  판정은 "직전에 저장된 카드 점수"와의 차이로 결정되는데, 카드 갱신 시점에 이미 새
  점수로 덮어써진다 — 그 사이에 알림 쓰기가 별도 트랜잭션에서 실패하면 다음 배치는
  Δ=0으로 보고 그 알림은 영구히 유실된다. 원래 지시("호출부가 renotify 결과를 읽어
  쓰게")보다 결합도를 높인 결정이다.
- **`card.read_at`을 재알림 시 다시 `NULL`로 되돌린다** — TTJ022의 upsert는 이 컬럼을
  건드리지 않으므로, 안 하면 이미 읽은 카드는 점수가 ±10 이상 움직여도 `unreadOnly=true`
  알림 영역에 다시 뜨지 않는다.
- **알림 이력이 없는 살아 있는 카드는 예외적으로 신규 알림 대상**(`notifications.py`
  결정 4) — TTJ022가 `NOTIFICATION` 없던 시절 만든 카드 4장(춘천)이 실제로 이 케이스였다.
  F-O4 판정만 그대로 썼으면 이 카드들은 영원히 알림 0건으로 남았을 것(실측 확인).
- **중복 방지 키에 점수를 넣는다** — `sha256(카드 dedup_key : reason : score)`. 카드
  `dedup_key`만 쓰면 그 조건의 카드는 평생 알림이 한 번만 가능해져 재알림 규칙이
  죽는다. 점수는 카드 저장 정밀도와 같은 소수점 2자리로 고정해 부동소수 잔차로 키가
  갈리지 않게 했다.
- `POST /{id}/read`의 `{id}`는 **카드 id**(알림 id 아님) — 별도 알림 목록이 없어(위
  "알림 = 미읽음 기회 카드") 프론트가 아는 id가 카드 id뿐이다. 카드와 그 카드의 모든
  미읽음 알림을 같은 시각으로 함께 읽음 처리하며, 재호출해도 최초 읽은 시각을 유지한다
  (멱등, `204`).

실측 검증(2026-08-29, 로컬 DB `tteuljido_pgdata`, `scripts/notification_smoke.py` — DB
상태를 변경하는 스크립트라 시작 시 알림·읽음 상태를 초기화한다): 알림 이력 없는 기존
카드 4장이 전부 신규 알림 대상이 되는 것(결정 4), 데이터 무변경 재실행 시 알림 미증가,
F-O4 ±10 재알림(점수 강제 조작→배치 재계산→원복) 시 `score_changed` 알림 1건 증가 +
읽었던 카드가 미읽음으로 복귀, 같은 조건 반복 시 `dedup_key` UNIQUE로 중복 차단, 읽음
처리 멱등성·`unreadOnly` 목록 반영, HTTP 계층 204/404/400/401 전부 확인. **스모크
스크립트 자체에 버그가 하나 있었다** — docstring이 "시작 시 초기화한다"고 적어 뒀지만
실제 구현이 빠져 있어(`argparse` import만 있고 파서 미사용) 재실행 시 이전 알림이
누적돼 결정 4·재알림 검증이 거짓 실패로 나왔다 — 초기화 로직을 채운 뒤 전부 통과로
정정.

**실측 검증(2026-08-28, 로컬 DB `tteuljido_pgdata`, `scripts/opportunity_card_smoke.py`)**:
F-O1 게이트(곡성 카드 0장) 확인, `reason` 숫자 전수가 `score_inputs`(문자열 리프
포함) 안에서만 나오는지 자동 대조 통과(카드 4장 전부), 재현성(두 번 연속 실행 —
카드 내용 완전 일치, 2차는 전부 `updated`) 확인, 재알림 판정 경계값(9.99/10.0/10.01,
신규 카드는 항상 `True`) 확인, `role` 두 값만 사용·분산 카드 중심 상한 준수·
`place_id NULL` 허용(A7·A8류 미매칭 포함) 확인, 스테일 카드 삭제 확인, 실키 LLM
실패 시에도 카드 생성이 막히지 않음을 확인.

#### TTJ023 구현 — `GET /api/opportunities` (2026-08-28, `app/opportunities/{router,service,schema}.py`)

`trends`(TTJ017)와 같은 패턴 — 로그인만 확인, 읽기 전용, 재계산 없음. 새 판단은 두 가지뿐이다.

**판단 1 — `regionCode`는 지역 1곳을 조회하는 경로 파라미터가 아니라 목록 필터 중 하나다,
그래서 없는 지역코드도 404가 아니라 빈 배열이다.** `trends`의 "지역코드 없으면 404"
원칙(TTJ017)은 "지역 1곳을 단수 리소스로 조회"하는 엔드포인트에서, 잘못된 코드와
"그 지역은 데이터가 없음"을 구분하려고 세운 것이었다. `GET /api/opportunities`는 처음부터
**목록**을 필터링하는 엔드포인트라 `regionCode`가 `theme`/`format`/`minScore`와 같은
층위다 — 필터 하나가 아무것도 못 걸러도 나머지는 정상 응답하는 게 목록 API의 통상
동작이고, 존재하지 않는 지역코드도 결과적으로 "그 조건에 맞는 카드가 없다"와 같다.
실측(로컬 DB, `FastAPI TestClient`): F-O1 게이트 미달 지역(곡성 `12720`, score
58.7<60)과 아예 존재하지 않는 지역코드(`99999`) 둘 다 `200 {"cards": []}` — 두 경우가
API 계약상 구분되지 않는다(둘 다 정상적인 빈 상태, `screen-design.md` S2 "기회 카드 0건"
문구와 일치). 곡성이 이 상태를 실제로 시연하는 지역이 된다(TTJ022가 이미 확인해 둔 것).

**판단 2 — `sortBy` 쿼리 파라미터를 새로 추가했다(`api-contract.md` 정본 예시엔 없던
필드).** 완료 기준 "필터 초기화와 정렬이 가능하다"에서 "필터 초기화"는 프론트 UX
동작(쿼리 없이 재호출, 이미 모든 필터가 선택값이라 별도 구현 불필요)이지만 "정렬"은
서버가 선택지를 줘야 한다 — `data-model.md` 7장 인덱스 `(region_id, theme, score
DESC)`가 이미 "점수 내림차순"을 기본 정렬 근거로 남겨 둬 `sortBy=score`(기본값)로
삼았고, `reviewBy`(검토 시기 임박순, 오름차순)를 두 번째 선택지로 추가했다 — 그 외
정렬 기준은 화면 목업(S2)에 나온 근거가 없어 만들지 않았다. `sortBy`가 이 두 값이
아니면 `400 VALIDATION_FAILED`(field: `sortBy`).

**응답 shape은 `api-contract.md` 정본 예시와 거의 1:1이다** — 그 문서가 이미
"이제 실제 DB 컬럼과 거의 1:1"이라고 예고해 둔 대로다. 정본 예시에 없던 추가 필드
셋: `regionName`(문자열 파싱 없이 지역명 표시), `computedAt`(카드가 마지막으로
재계산된 시각 — "최신 카드" 구분의 근거), `pitch`/`pitchStatus`(TTJ022가 노출
여부를 TTJ023 몫으로 남겨 뒀던 것 — `pitchStatus != "ok"`면 `pitch`는 항상
`null`로 내려 화면이 "참고용 LLM 설명"과 "검증된 `reason`"을 구분해 쓸 수 있게 했다).
`evidencePlaces`는 저장 순서를 믿지 않고 서비스 레이어에서 명시적으로 정렬한다
(`role="중심 관광지"` 먼저, 그 안에서 `rank` 오름차순) — `OpportunityPlace` 관계에
`order_by`가 없어(`models.py`) DB가 돌려주는 순서가 삽입 순서와 다를 수 있고,
`screen-design.md` S2 목업이 "남이섬(중심) 외 2곳"처럼 중심이 먼저 나오는 걸
전제하기 때문이다.

**실측 검증(2026-08-28, 로컬 DB `tteuljido_pgdata`, 춘천 카드 4장 대상, 서비스 함수
직접 호출 + `FastAPI TestClient` HTTP 계층)**: 필터 없음(4장 전부, 기본 정렬 score
desc) · `regionCode=51110`(4장) · `regionCode=12720`(빈 배열, 게이트 미달) ·
`regionCode=99999`(빈 배열, 존재하지 않는 코드) · `theme=무장애`(1장) ·
`theme=웰니스`(빈 배열, 춘천엔 그 테마 후보 자체가 없음) · `format=방문 분산형`
(1장) · `minScore=100`(빈 배열) · `unreadOnly=true`(읽음 처리한 카드 1장을 임시로
만들어 그것만 제외되는 것 확인, 검증 후 원복) · `sortBy=reviewBy`(정상 정렬) ·
`sortBy=bogus`(`400 VALIDATION_FAILED`) · 미로그인(`401 UNAUTHENTICATED`) 전부
기대대로 응답. `evidencePlaces`가 중심 10곳(`rank` 오름차순) 다음 연관 장소 순으로
나오는 것도 확인.

#### TTJ024 구현 — `POST /api/opportunities/{id}/to-proposal` (2026-09-01, 팀원1 몫만,
`app/opportunities/{router,service,schema}.py`)

**과제 범위: 이번 세션은 "기회 카드 → `conditions` 사전 채움 객체 변환"만 한다.**
`POST /api/proposals`(팀원2 소유, `app/proposals/router.py` 여전히 빈 파일)는 만들지
않았다 — `checklist-team1.md` TTJ024 절이 명시한 경계 그대로.

**판단 1 — `conditions` 필드 매핑.** 카드에 대응 정보가 있는 필드(`regionCode`)는
그대로 옮기고, 없는 필드는 F-O2/F-O3 카드 종류에 따라 다르게 처리한다.

- `theme`: F-O2(테마) 카드는 `[card.theme]`. F-O3(분산) 카드는 `card.theme`가
  `NULL`(`data-model.md` OPPORTUNITY_CARD.theme — "분산형은 테마 개념이 없다")이라
  `[]`. **이 빈 배열을 `unresolvedFields`에 넣지 않았다** — TTJ035 "불명확 필드는
  null + unresolvedFields"는 "몰라서 못 채움"을 뜻하는데, 분산 카드는 애초에 테마라는
  개념이 없어 확인할 대상 자체가 없다. 넣으면 화면(S4)이 "확인 못 했어요" 경고를
  보여줄 텐데, 사용자가 확인할 게 없는 경고는 오히려 혼란을 준다.
- `period`/`target`: 카드에 대응 정보가 전혀 없어 항상 `null` + `unresolvedFields`에
  둘 다 포함(TTJ035와 동일 관례).
- `mustInclude`/`mustExclude`: **항상 `[]`로 두고, 카드의 `evidencePlaces`를 옮기지
  않기로 결정했다.** 근거 둘. (1) 근거 장소가 최대 `THEME_EVIDENCE_LIMIT`(15)곳까지
  있는데 전부를 "필수 포함"으로 강제하면 실제 코스 길이(5~8곳, `screen-design.md` S5
  비교 표 "장소 수")를 훨씬 넘어선다 — 완료 기준을 만족시키려다 오히려 생성을
  깨뜨릴 조건을 만드는 셈이다. (2) 근거 장소의 최대 75%가 `place_id` 미매칭
  (TTJ009·013 실측)이라, TTJ028의 완료 기준("필수 조건을 어긴 장소가 결과에 없음 —
  **SQL 조인 제약으로 보장**")을 만족시킬 방법이 없다 — 매칭 안 된 이름을 강제 조건에
  넣으면 지킬 수도, 어긴 걸 검출할 수도 없다. **근거 유지는 `mustInclude` 복사가
  아니라 아래 `sourceCardId`(FK)로 한다** — TTJ028 자체가 아직 미착수(체크리스트
  P6)라 지금은 후자만 구현 가능한 메커니즘이기도 하다.

**판단 2 — 완료 기준("선제형 근거가 최종 상품에도 유지된다")을 이 엔드포인트 하나로
어떻게 충족 가능하게 설계했는가.** `data-model.md`에 이미 `PROPOSAL.source_card_id`
(FK null, "기회카드 경유 진입 시 선제형 근거를 최종까지 유지")가 있다 — 이 응답이
`sourceCardId`를 `conditions`와 **별도 필드**로 노출해야 프론트가 이후
`POST /api/proposals` 호출 시 그 값을 실어 보낼 수 있다. **`POST /api/proposals`가
그 값을 요청 바디 어느 자리로 받을지(`conditions` 안 vs 별도 최상위 필드)는 팀원2
영역이라 결정하지 않고 문서에 "팀원2 확인 필요"로 명시적으로 남겼다** — `app/proposals/`
에는 손대지 않았다. 화면이 당장 그려야 할 배너(`screen-design.md` S4 "춘천시 웰니스
기회 카드에서 시작 — 근거 3건 유지됨")는 `sourceCard` 블록(카드의 `reason`·
`evidencePlaces` 그대로, `evidencePlaceCount`로 배너 숫자를 바로 얻는다)으로 채워서,
`POST /api/proposals` 쪽 결정이 나기 전에도 이 화면이 동작할 수 있게 했다.

**판단 3 — 인증·에러 규칙은 `POST /{id}/read`(TTJ025)와 동일하게 유지했다.** 없는
카드 id → `404 NOT_FOUND`(필터가 아니라 단수 리소스를 지목하는 경로 파라미터이므로
"조건 없음"을 성공처럼 보이게 하면 안 된다), UUID 아님 → `400 VALIDATION_FAILED`,
미로그인 → `401 UNAUTHENTICATED`. org 격리도 두지 않았다 — `OPPORTUNITY_CARD`가 전
회사 공용 데이터라는 TTJ023의 판단을 그대로 유지(새로 판단할 게 없었다).

실측 검증(2026-09-01, 로컬 DB `tteuljido_pgdata`, 춘천 카드 4장 대상 — F-O2(테마) 3장 +
F-O3(분산) 1장, 서비스 함수 직접 호출 + `FastAPI TestClient` + `scripts/
to_proposal_smoke.py`): F-O2 카드 `theme == [card.theme]` 확인, F-O3 카드
`theme == []`이고 `unresolvedFields`에 `"theme"`가 없음을 확인, `period`/`target`
항상 `null` + `unresolvedFields`에 둘 다 포함 확인, `mustInclude`/`mustExclude` 항상
`[]` 확인, 없는 카드 id(`404`)·UUID 아님(`400`)·미로그인(`401`)·정상(`200`,
`sourceCardId` 응답값과 요청 경로 id 일치) 전부 기대대로.

---

## 3. RAG 파이프라인 (팀원1 구축 / 팀원2 소비)

### F-R1. 청킹 (TTJ026, **완료 2026-09-01**)
- 단위: 장소 1건의 소개문 + 테마 상세를 **의미 단락 기준** 분할, 목표 300~600자, 최대 800자
- 짧은 소개문(<300자)은 분할 없이 1청크
- 각 청크에 `content_id`, `region_id`, `category`, `lang`, `source_api`, `fetched_at` 메타 부착 → 검색 결과에서 원본 복원 가능(완료 조건)

**구현 정정 (TTJ026).** 원문이 전제하지 않은 것 셋을 실측으로 정했다:

1. **입력 소스가 원문에 없었다.** "장소 1건의 소개문"이 정확히 어느 데이터인지가
   미정이었는데, `PLACE`(A1 `areaBasedList2`)엔 소개문이 없다(TTJ009가 목록
   오퍼레이션만 불렀고, `detailCommon2`는 `API_REGISTRY`에 등록만 돼 있었을 뿐 실제
   호출된 적이 없었다 — `API_FETCH_LOG` 실측으로 확인). 이 세션이 `detailCommon2`를
   처음 호출해 `overview` 필드를 받는 것으로 확정했다(장소당 1콜, A1 일일한도 안에
   충분히 든다). "테마 상세"는 `PLACE_THEME.detail`을 재사용한다(새 API 호출 없음) —
   단 A6·A11은 이 필드가 주소·이미지URL·분류코드뿐이라 서술형 텍스트가 없다(실측),
   그래서 이 둘은 "이 장소는 '{테마}' 테마로 소개된 장소다" 같은 최소 사실 문장 하나로
   그친다. A7·A8·A16은 서술형 필드(`lineIntro`·`crsSummary`·`acmpyPsblCpam` 등)를
   그대로 옮긴다.

   **출처별 서술형 필드 실측표** *(2026-09-03 `app/rag/chunking.py` 모듈 docstring에서
   이관 — 코드 주석은 실무 스타일로 줄이고 판단 근거는 정본에만 둔다는 규칙 적용)*:

   | 출처 | 서술형 필드 | 비고 |
   |---|---|---|
   | A7 캠핑 | `lineIntro`(소개문) · `sbrsCl`(편의시설) · `animalCmgCl` · `themaEnvrnCl` 등 | 가장 풍부하다 |
   | A16 반려동물 | `acmpyPsblCpam` · `acmpyNeedMtr` · `etcAcmpyInfo` | 동반 조건 실질 정보 |
   | A8 걷기 | `crsSummary`(코스 설명) · `crsDstnc` · `crsLevel` | 대상 지역(춘천·곡성) 실측 0건이라 이번엔 안 쓰임 |
   | A6 무장애 | 없음 — 주소 · 이미지URL · 분류코드뿐 | |
   | A11 웰니스 | 없음 — 주소 · 이미지URL · 분류코드뿐 | `sub_theme_name`(예: "힐링 명상")만 유일한 텍스트 |

   A6·A11에서 코드값을 억지로 문장으로 풀어 쓰는 것(`lclsSystm3=VE030500` → "이 장소는
   VE030500이다")은 원본에 없는 서술을 지어내는 것과 다르지 않아, 테마·하위테마 사실만
   담은 최소 문장 하나로 그친다(`build_theme_detail_text`).

   ⚠️ **다만 지금 이 DB의 실행 결과만 보고 "테마 청크는 다 비슷하다"고 일반화하면 안
   된다 — 위 표대로 안 나오는 이유가 출처마다 따로 있다.** A16은 서술형 필드가 API엔
   있지만 그걸 채우는 `collect_themes.py::_attach_pet_detail`(장소당 1콜 추가)이 설계
   결정 6에 따라 **기본 비활성**이라 이 DB의 A16 75행은 전량 `sub_theme_name`이 `NULL`
   이다(실측) — 즉 A16 청크도 지금은 항상 최소 문장이다. A7은 반대로 서술형 필드는
   풍부하지만 `place_id` 매칭이 이 DB엔 **0건**(춘천·곡성 캠핑장 전체)이라 청크를 만들
   "장소" 자체가 없다(`collect_chunks.py`는 `place_id IS NOT NULL`인 테마 행만 쓴다).
   그래서 실제로 만들어진 테마 청크는 A6·A11·A16 셋 다 사실상 최소 문장이다.
   `build_theme_detail_text()`는 A7·A8의 풍부한 필드를 지원하도록 그대로 두었다 —
   매칭·`_attach_pet_detail`이 개선되면 재실행만으로 반영된다.
2. **"의미 단락 기준 분할"의 알고리즘이 원문에 없었다.** `app/rag/chunking.py::
   chunk_text()`(순수 함수)가 구현했다 — 문단(`\n\n`) 우선 분할, 문단이 하나뿐이고
   800자 이하면 **강제로 300~600에 맞추지 않고 그대로 1청크**(실측 표본 16건 중
   대부분이 이 경우 — 억지로 자르면 문장 중간이 끊긴다), 문단이 여럿이면 목표
   크기까지 병합, 800자를 넘는 단위만 문장 경계로 추가 분할.
3. **lang 스코프가 원문에 없었다.** 이번 세션은 **국문만**(`lang="ko"`, A1 국문
   관광정보 + 국문 테마 API 5종) — A9·A10·A12(사진·다국어)는 범위 밖으로 명시적으로
   남겼다(TTJ056이 다국어 매칭을 다룰 때 같이 검토).

**실측(춘천·곡성 435곳, `python -m app.rag.collect_chunks`)**: 소개문 청크 436건
(432곳 1청크 · 4곳 2청크 · 3곳 `no_data`) + 테마 청크 158건 = 594청크. 전부
`content_id`로 원본 `PLACE` 역추적 가능(완료 조건 충족, 실측 확인). 크기분포 최소
24자 · 최대 796자(800 상한 안쪽) · 중앙값 250자. 재실행 2회로 idempotent(중복 생성
0건) 확인 — overview는 이미 청크가 있으면 API 재호출 없이 건너뛴다(정적 콘텐츠라
매일 재수집할 이유가 없다는 판단, `collect_chunks.py` 설계 결정 2).

### F-R2. 임베딩 증분 갱신 (TTJ027, **완료 2026-09-01**)
- `content_hash = sha256(content)` 저장
- 재수집 시 해시 동일 → **임베딩 건너뜀**. 다르면 기존 벡터 UPDATE(신규 INSERT 아님) → 중복 벡터 방지(완료 조건)
- 삭제된 원본 콘텐츠의 청크는 soft delete 후 검색 대상 제외

**구현 정정 (TTJ027).** 원문이 전제하지 않은 것 넷을 실측·판단으로 정했다:

1. **임베딩 모델·차원이 원문에 없었다.** LLM은 Gemini로 확정돼 있었지만(`CLAUDE.md`
   2026-08-18) 임베딩은 생성(`interactions.create`)과 SDK 표면 자체가 다르다
   (`client.models.embed_content`) — 별도 실측이 필요했다. `text-embedding-004`는
   2026-01-14 종료됐고(Google 공식 릴리스노트), 현재 모델은 `gemini-embedding-2`
   (기본 3072차원, MRL로 128~3072 축소 가능). 저장 비용·HNSW 인덱스 성능을 감안해
   **768차원**으로 확정(Google 권장 축소값 중 최솟값) — 실측으로 `output_
   dimensionality=768`이 정상 반환됨을 확인했다. API 키는 기존 `LLM_API_KEY`를
   그대로 재사용한다(별도 키 불필요, 실측 확인 — 생성·임베딩이 같은 Google AI
   Studio 프로젝트 키를 쓴다).
2. **"바뀐 것만 다시 계산"이 `content_hash` 하나로는 불가능했다.** `collect_
   chunks.py`(TTJ026)가 내용이 바뀔 때마다 `content_hash`를 **즉시** 최신값으로
   덮어써서, 임베딩 배치가 돌기 전에 이미 "이전 해시"가 사라진다. 그래서
   `embedded_content_hash`(임베딩 시점의 해시 스냅샷) 컬럼을 추가하고, 두 값이
   다르면(NULL 포함) 재임베딩 대상으로 판정한다 — `data-model.md` PLACE_CHUNK절
   참고.
3. **소프트 삭제 판정 방법이 원문에 없었다.** "삭제된 원본 콘텐츠"를 실제로
   식별할 방법은 청킹 배치(`collect_chunks.py`) 재실행 시 "이전엔 만들어졌는데
   이번엔 안 만들어진" 청크를 찾는 것뿐이다 — 이건 임베딩 모듈이 아니라 청킹
   배치가 매 실행마다 원본(`PLACE_THEME`)을 다시 읽으며 자연히 아는 정보라,
   `collect_chunks.py`에 "이번 실행에서 touch한 청크 id 집합"을 모아 그 밖의
   기존 테마 청크를 소프트 삭제하는 로직을 추가했다. **overview 청크는 이 판정
   대상이 아니다** — 이미 있으면 API 재호출 자체를 안 하므로(TTJ026 설계 결정 2)
   "이번엔 안 생겼다"를 판단할 근거가 없다(한계로 남김, 지어내지 않음). **`PLACE`
   행 자체가 삭제되는 경우(TTJ013 병합)는 이 로직이 필요 없다** —
   `place_chunk.place_id`가 `ON DELETE CASCADE`라 이미 하드 삭제돼 있다.
4. **무료 티어 쿼터가 요청 건수가 아니라 배치 안 항목 수 기준임을 실측으로
   확인했다.** `embed_content_free_tier_requests`가 분당 100건(항목 수)
   소진 — 50개 배치는 성공, 그 직후 100개 배치는 429(`retryDelay` 12~54초로
   관찰). 재시도 루프를 만드는 대신(`generate()`가 F-Q2 재시도를 호출부에 미룬
   것과 같은 원칙) **재실행으로 해결**하도록 설계했다 — 실패한 청크는
   `embedded_content_hash`가 갱신되지 않으므로 다음 실행이 자동으로 그것만
   재시도한다. 실측(150개 강제 재임베딩): 배치 1(80건) 성공 → 배치 2(70건) 429
   → 1분 뒤 재실행에서 70건 전량 성공, 재시도 루프 없이 idempotent 재실행만으로
   완결됨을 확인.

**`shared/llm/`에 임베딩을 추가하기로 판단한 근거.** `LLMClient`(`generate()`)와는
별도 Protocol(`EmbeddingClient`, `base.py`)로 뒀다 — 계약 모양이 근본적으로 다르다
(system/user/profile 없음, 텍스트 목록→벡터 목록). 그래도 `shared/llm/`(도메인
폴더가 아니라 공용 폴더) 안에 둔 이유는 ①같은 프로바이더(Gemini)·같은 API 키를
공유하고 ②"도메인 코드가 구체 프로바이더를 직접 import하지 않는다"는 원칙이
임베딩에도 동일하게 적용되기 때문이다 — `app/rag/embedding.py`는 판정(순수
함수)만 담당하고, 실제 `EmbeddingClient` 구현(`MockEmbeddingProvider`·
`GeminiEmbeddingProvider`)은 기존 `mock_provider.py`·`gemini_provider.py`에
나란히 추가했다. 프로바이더 선택은 별도 스위치 없이 `LLM_PROVIDER`를 재사용한다
(`get_embedding_client()`) — "생성은 실키, 임베딩은 mock" 같은 어긋난 조합을
설정 실수로 만들지 않기 위해서다.

**`app/rag/chunking.py`와 같은 "순수 함수" 원칙을 임베딩에도 유지했는가 — 부분적으로만.**
F-R1의 핵심 로직(문단 분할)은 완전히 순수 함수로 떨어지지만, F-R2의 핵심 로직은
"텍스트를 벡터로 바꾸는" 외부 API 호출 자체라 본질적으로 순수할 수 없다(I/O).
그래서 `app/rag/embedding.py`가 순수하게 담당하는 범위는 좁게 남았다 — 재임베딩
판정(`needs_embedding`)과 배치 분할(`batched`)뿐이고, 실제 API 호출과 DB 갱신은
배치 진입점 `app/rag/collect_embeddings.py`가 한다(`derive.py`/`derive_metrics.py`
경계와 같은 원칙).

**실측(로컬 DB, 594청크 전량, `python -m app.rag.collect_embeddings`)**: 최초
실행 594건 전량 임베딩(배치 8개, 무료 티어 mock/실키 둘 다 검증), 재실행 시 API
호출 0건(전량 스킵, 완료 기준 "바뀐 것만 다시 계산" 충족), 청크 1건 내용 변경 후
재실행 시 해당 1건만 UPDATE(행 수 594 그대로, 완료 기준 "중복 벡터 없음" 충족),
테마 청크 1건 원본 매칭 해제 시뮬레이션 후 재실행 시 그 청크만 `deleted_at` 설정
(소프트 삭제, 완료 기준 충족) — 재연결 후 재실행하면 `deleted_at`이 다시 `NULL`로
돌아오는 것(revival)도 확인.

### F-R3. 메타데이터 필터 (TTJ028)
| 구분 | 조건 | 처리 |
|---|---|---|
| **필수(hard)** | 지역, 반려동물, 무장애, 언어 | SQL `WHERE`로 배제. **위반 장소는 결과에 절대 미포함** (완료 조건) |
| **선호(soft)** | 테마, 관광 유형 | 배제하지 않고 F-R5 리랭킹 가산점 |

반려동물·무장애는 `PLACE_THEME.verified = true` 인 경우만 충족으로 인정 — 미확인은 불충족 취급 (R2).

> **구현(완료 2026-09-01).** `app/rag/search.py::apply_hard_filters(db,
> EvidenceRequest) -> Select` — `PLACE_CHUNK`에 직접 필터를 건다(`PLACE`/
> `PLACE_THEME`를 먼저 걸러 그 결과의 청크만 남기는 구조가 아니다). 지역·언어는
> `PLACE_CHUNK`에 이미 비정규화된 `region_id`·`lang` 컬럼으로 `place` 조인 없이
> 건다(TTJ026이 이 필터를 위해 비정규화해 둔 것 — `data-model.md` PLACE_CHUNK절
> 판단 1). 반려동물·무장애는 `PLACE_CHUNK`에 검증 여부 컬럼이 없어(테마 청크의
> `theme` 컬럼은 "이 청크가 무슨 테마 설명인가"일 뿐 "그 장소가 검증됐는가"가
> 아니고, 소개문 청크는 이 컬럼이 항상 NULL이라 애초에 판정 불가) `PLACE_THEME.
> verified`에 대한 **EXISTS 상관 서브쿼리**로 조인한다. 이때 조건은 **장소
> 단위**(`PLACE_CHUNK.place_id`)로 건다 — 청크 단위로 걸면 검증된 장소의 소개문
> 청크까지 (그 청크 자체엔 테마 정보가 없다는 이유로) 잘못 걸러지기 때문이다.
> 실측으로 `collect_chunks.py`가 테마 청크를 만들 때 `verified`로 거르지 않음을
> 확인했다 — 청크가 존재한다는 사실 자체가 검증을 보장하지 않으므로 이 EXISTS가
> 반드시 필요하다. 언어 필터는 TTJ026 스코프가 국문만이라(`lang="ko"` 전량)
> 지금은 자명하게 항상 통과이지만, TTJ056(다국어)을 위해 그대로 유지한다.
> 지역코드가 `REGION`에 없으면 예외 대신 빈 결과(`WHERE false()`)를 돌려준다 —
> "왜 0건인지"(지역 없음 vs 조건 불충족)의 구분은 F-R6(TTJ031, `EvidenceUnavailable.
> reason`) 몫으로 남긴다. 함수는 실행하지 않고 `Select`만 반환한다 — F-R4(TTJ029)가
> 이 위에 키워드/벡터 순위 조건을 이어 걸어야 하기 때문이다(실행부는 `filter_chunks()`
> 별도 제공, 단독 호출·검증용). 테마·관광 유형(선호 soft 조건)은 이 함수가 건드리지
> 않는다 — F-R5(TTJ030) 가산점 몫으로 그대로 남아 있다.
> 실측 검증(로컬 DB, 594청크, `scripts/hard_filter_smoke.py`): 지역 필터(춘천
> 477건 전량 춘천 소속) · 존재하지 않는 지역코드(`99999`) 예외 없이 0건 ·
> `petAllowed=True` 56건/22개 장소 전부 검증됨(위반 0건, 필터 없이는 나왔다가
> 빠진 314개 장소 중 실제 미검증 장소 포함 확인 — 필터가 실제로 배제했음을
> 증명) · `barrierFree=True` 238건/112개 장소 전부 검증됨(위반 0건, 동일 검증) ·
> 둘 다 요구 시 34건/11개 장소 전부 동시 충족 · 생성 SQL을 직접 출력해 EXISTS가
> 진짜 `WHERE` 절로 컴파일됨을 확인(애플리케이션 레벨 필터링 우회가 아님).
>
> **[2026-09-02 TTJ031 추가] 필수 조건에 `excludePlaceIds`가 하나 늘었다.** 원문
> 표의 넷(지역·반려동물·무장애·언어)에는 없지만 성질이 같다 — "이미 코스에 있으니
> 빼라"는 배제이지 가산점이 아니고, F-E1(교체 후보)은 **제외한 장소가 후보에 다시
> 나오면 기능 자체가 성립하지 않는다.** 사후 필터링으로 풀면 `hybrid_search`의
> top-K 자리를 제외 대상이 먼저 차지해(제외 장소가 상위권일수록 그렇다) 실제
> 후보가 조용히 줄어든다. 기본값이 빈 목록이라 TTJ028 시점의 동작은 그대로다.
> `contentId`와 내부 UUID를 **둘 다** 받는다 — 계약(`schema.py`)이 어느 쪽인지
> 명시한 적이 없고(mock은 `contentId`로 비교하는데 `COURSE_ITEM.place_id`는 UUID다),
> 한쪽만 받으면 다른 쪽을 넘겼을 때 «아무것도 제외되지 않는» 조용한 실패가 된다.

### F-R4. 하이브리드 검색 (TTJ029)
- 키워드(PostgreSQL FTS) 상위 K개 + 벡터 유사도 상위 K개를 **RRF(Reciprocal Rank Fusion)** 결합
  ```
  rrf_score(d) = Σ  1 / (k + rank_i(d))      k = 60 (관례값)
  ```
- RRF를 쓰는 이유: 두 검색의 점수 스케일이 달라 가중합이 불안정. 순위 기반이라 스케일 무관
- 중심·연관 관광지 점수 반영: `PLACE_RELATION`에 중심으로 등장하면 `+0.1`, 연관이면 `+0.05×(1/rank)`
- 상위 결과에 검색 점수와 매칭 근거 동봉(완료 조건)

> **구현(완료 2026-09-01).** `app/rag/search.py::hybrid_search(db, EvidenceRequest,
> *, top_k=None) -> list[SearchMatch]` — `apply_hard_filters()`(TTJ028)가 돌려준
> `Select`를 재실행하지 않고 그대로 이어받아, 그 위에 두 채널의 `.where()`/
> `.order_by()`/`.limit()`만 각각 얹어 실행한다(F-R3 필터가 두 채널 모두에
> 동일하게 유지됨을 실측 확인 — 아래 검증). `SearchMatch`(청크·`keyword_rank`·
> `vector_rank`·`rrf_score`·`relation_bonus`·`final_score`·`match_reasons`)가
> 완료 조건 "검색 점수와 매칭 근거 동봉"을 만족하는 반환 타입이다. `RRF_K`(60)·
> `HYBRID_SEARCH_TOP_K`(30, 채널당)·`HYBRID_SEARCH_CENTRAL_BONUS`(0.10)·
> `HYBRID_SEARCH_RELATED_BONUS`(0.05)는 전부 `config.py` 설정값.
>
> **판단 1 — 쿼리 임베딩.** `app/rag/embedding.py`(TTJ027)의 `needs_embedding`·
> `batched`는 증분 갱신 판정·배치 분할용이라 쿼리 1건 임베딩과 무관하다 —
> 실제 텍스트→벡터 변환은 처음부터 `EmbeddingClient.embed(texts: list[str])`
> 하나뿐이고 이미 "목록"을 받게 설계돼 있어 `[query]`(길이 1)를 그대로 넣는
> 것만으로 재사용된다. 별도 프로토콜을 새로 만들 필요가 없었다 — `search.py::
> _embed_query()`는 그 결과를 벡터 하나 또는 `None`(실패 시)으로 얇게 감싸는
> 헬퍼일 뿐이다.
>
> **판단 2 — PostgreSQL FTS `simple` 설정의 한계 (실측).** 새 형태소 분석기
> 설치는 스코프 밖이라 `simple`(무변환 토큰화)을 그대로 썼다. 실측(로컬 DB,
> 594청크): `plainto_tsquery('simple', '반려동물과 함께 걷기 좋은 곳')`(조사
> 결합)는 **0건** — 본문엔 `'반려동물'`(조사 없는 원형)이 33건 있는데도 토큰
> 자체가 다르다. 반대로 조사 없는 명사구(`'남이섬'`→5건, `'카페 체험'`→2건 AND
> 결합)는 정상 매칭된다. **결론: 이 FTS는 "정확한 형태의 토큰 포함 여부"에
> 가깝고 조사를 뗀 형태소 매칭은 못 한다.** 고치지 않고 한계로 남긴다 — 대신
> RRF 결합 안에서 벡터 채널이 그 빈틈을 메운다(질의 1 실측: 키워드 0건이어도
> 벡터 30건으로 결과가 채워짐, `hybrid_search_smoke.py` §1). TTJ034(자연어 조건
> 파싱)가 질의를 짧은 핵심 명사구로 다듬어 주면 키워드 채널 기여도가 실질적으로
> 올라간다 — 이번 세션은 검색기만 만들고 다듬기는 TTJ034 몫.
>
> **판단 3 — 관계 가산점은 `PLACE_RELATION.center_place_id`/`related_place_id`
> (TTJ009가 이미 채워 둔 NULLABLE FK)로 잡는다.** `PLACE_CHUNK.place_id`(A1,
> NOT NULL)로 직접 조인 가능 — 새 명칭 매칭 파이프라인이 필요 없다. 매칭률
> 실측(로컬 DB): `PLACE_CHUNK`가 커버하는 고유 장소 432곳 중 39곳(9%)이 중심,
> 134곳(31%)이 연관으로 등장 — TTJ009·013이 확인한 A1↔A5 매칭 상한(25~75%)과
> 같은 구조. **안 붙는 나머지(60%)는 가산점이 0.0이다 — 배제가 아니다**(이
> 프로젝트가 반복해 온 원칙 그대로). 같은 장소가 중심·연관 양쪽에 걸리면 중심
> 가산점(고정 0.10, 연관 가산점 최댓값 0.05보다 항상 큼)을 우선한다. 연관으로
> 여러 중심에 걸리면(TTJ021이 실측한 "카페감자밭" 반복 등장과 같은 패턴) 가장
> 좋은(최소) `rank` 하나만 반영 — 합산하지 않는다(합산은 여러 중심과 연관됐다는
> 사실 자체가 검색 순위를 조작하는 수단이 될 수 있어서).
>
> **판단 4 — `request.query`가 없으면 키워드·벡터 채널을 건너뛰고 하드 필터
> 통과분을 `id` 오름차순(결정적)으로 `top_k*2`개까지 반환한다**(`rrf_score=0.0`
> 전원, 관계 가산점은 그대로 적용). 완전히 빈 리스트를 주지 않아 TTJ031이 이
> 함수를 질의 유무와 무관하게 항상 호출 가능한 것으로 다룰 수 있다.
>
> **실측 검증(로컬 DB, 594청크, `scripts/hybrid_search_smoke.py`)**: ①질의
> `"반려동물과 함께 걷기 좋은 곳"`(조사 결합) → 키워드 0건·벡터 30건, 결과가
> 비지 않음(판단 2 그대로 재현) ②질의 `"카페 체험"`(조사 없음) → 키워드 2건·
> 벡터 30건, 두 채널 다 0건이 아님(RRF가 실제로 두 결과를 섞음) ③관계 가산점이
> 순위를 바꾸는 사례 실측 확인 — 질의 `"산책"`(top_k=60)에서 RRF만으로 4위였던
> 문서가 최종 1위로(중심 가산점 +0.10), 질의 `"카페 체험"`에서 RRF만 28위였던
> 문서가 최종 1위로(연관 1위 가산점 +0.05) 이동 ④상위 결과 전부 `match_reasons`
> 비어있지 않음 ⑤`query=None` 폴백 — 결정적 순서(2회 호출 동일), `rrf_score`
> 전부 0.0 ⑥`regionCode=99999`(존재 안 함) → 예외 없이 빈 결과(F-R3 판단 4가
> 그대로 전파됨) ⑦F-R3 필터가 하이브리드 검색 결과에도 유지됨을 별도 확인
> (`barrierFree=True` + 질의 조합 32건 전부 위반 0건).
>
> 한계: `evidence.py::build_evidence_package`는 여전히 `NotImplementedError` —
> 이번 세션은 검색·점수·근거만 만들고 F-R5(TTJ030) 리랭킹·F-R6(TTJ031) 패키지
> 조립은 손대지 않았다(지시된 스코프 그대로).

### F-R5. 리랭킹 (TTJ030)
```
rerank_score = 0.40×조건적합도 + 0.25×theme_fit + 0.20×연결성 + 0.15×data_completeness
```
- 조건적합도: 사용자 soft 조건 충족 비율
- 연결성: 후보 간 평균 직선거리의 역수 정규화 (코스로 묶기 쉬운 정도)
- 결과 순서와 각 항목 점수를 평가 로그로 저장 (완료 조건, TTJ061 입력)

> **TTJ030 구현 정정(2026-09-02).** 실물은 `app/rag/rerank.py`(순수 함수, DB 모름)
> + `app/rag/search.py::rerank()`(DB 조회·정렬·로그 기록). 가중치는
> `config.py::RERANK_WEIGHT_CONDITION/_THEME/_CONNECTIVITY/_COMPLETENESS`
> (0.40/0.25/0.20/0.15) — 원문이 "가중치는 설정값, TTJ061~063 평가로 보정"을
> 명시해 개별 스칼라 4개로 뺐다(딕셔너리 하나면 `.env` 한 줄에 JSON을 넣어야 해
> 가중치 하나만 바꿔 재실험하기 어렵다).
>
> **`SearchMatch.final_score`(F-R4 RRF + 관계 가산점)를 입력으로 쓰지 않는다** —
> TTJ029가 남긴 제약 그대로. 로그에 `searchFinalScore`로 나란히 남겨 두 순위를
> 비교만 한다. 실측으로 두 순위가 실제로 독립임을 확인했다(질의 `"산책"`, 춘천:
> 검색 1위 '의암호스카이워크' → 리랭킹 1위 '킹카누 나루터', 그 문서는 **검색에선
> 31위**였다).
>
> **원문의 네 항목 중 셋이 "무엇을 재는지"가 정의된 적이 없어 이번에 정의했다.**
>
> **① `theme_fit`은 지역 지표(F-D4)를 재사용하지 않고 장소 단위로 새로 정의했다.**
> `METRIC_SNAPSHOT`에 이미 `theme_fit:{테마}`가 있지만 **지역 단위**이고,
> `regionCode`가 F-R3 필수 필터라 **한 번의 리랭킹에 들어오는 후보는 전원 같은
> 지역**이다 — 지역 지표를 붙이면 후보 전원이 같은 값을 갖고, 상수를 가중합하면
> 순서가 전혀 안 바뀐다. **0.25 가중치가 통째로 죽는 자리였다.** 대신
> `theme_fit = 그 장소의 검증된(verified) 테마 태그 종류 수 ÷ 전체 테마 수(5)`.
> **요청 테마(`request.themes`)와 무관하게 계산한다** — 요청 테마와의 일치는 이미
> 조건적합도(0.40)가 재고, 여기서 또 재면 같은 사실이 0.65 가중치로 두 번
> 계산된다. 그 결과 네 항목이 **0.40 요청 적합 + 0.60 상품화 적합(테마성·코스성·
> 데이터 품질)** 으로 갈린다.
>
> **② 조건적합도의 «카테고리»는 문자열 비교가 아니라 명시적 대응표로 푼다 —
> 이번 세션에서 가장 위험했던 실측이다.** `EvidenceRequest.categories`의 타입
> (`schema.py::PlaceCategory`: 관광지·문화시설·축제공연행사·숙박·음식점·레포츠·
> 쇼핑)과 `PLACE.category`에 실제로 저장된 값(관광지 186·음식 147·체험 75·숙박
> 27)이 **다른 어휘**다 — `collect_places.py::CATEGORY_BY_CONTENT_TYPE`이 A1
> 관광타입을 4종으로 접어 넣기 때문(12·14→관광지, 28→체험, 32→숙박, 39→음식).
> **`categories=["음식점"]`을 `chunk.category == "음식점"`으로 비교했다면 오류
> 없이 영원히 0건 매칭이었다**(실측: `PLACE.category == '음식점'`인 행 0건, 대응표
> 적용 시 13건 매칭). A7·A10 `contentId`에서 두 번 겪은 "이름이 같다고 같은 공간이
> 아니다"의 **반대 사례**(이름이 다른데 같은 것을 가리킨다)다. `축제공연행사`·
> `쇼핑`은 대응값이 **없다**(A1 관광타입 15·38 미적재) — 있는 척하지 않고 «충족
> 불가»로 처리하고 사유를 근거 문구에 남긴다.
> 조건의 단위: **요청 테마 1개 = 조건 1개**, **요청 카테고리 목록 전체 = 조건 1개**
> (장소의 `category`는 하나뿐이라 "요청 목록 안에 드는가"가 조건 하나다 —
> 카테고리를 3개 요청했다고 조건이 3개가 되면 요청 개수가 비중을 좌우한다).
> **선호 조건이 하나도 없으면 1.0**(공허참) — 계산 불가(→가중치 재정규화)와
> 구분한다.
>
> **③ 연결성은 후보 집합 안의 상대값이고, 정규화는 `derive.percentile_rank()`를
> 재사용한다** — 2026-08-27에 min-max를 버리고 백분위로 옮긴 결정이 그대로
> 적용되고, 계층마다 다른 정규화를 쓰면 같은 값이 다르게 보이는 문제를 이미 겪었다.
> 거리는 **장소 단위**로 계산한다(한 장소가 청크 여러 개를 가져서, 청크 단위로
> 세면 같은 장소 쌍이 거리 0으로 여러 번 들어가 평균이 인위적으로 낮아진다).
> 좌표를 쓸 수 있는 장소가 2곳 미만이면 `None` → 그 성분만 빼고 가중치 재정규화
> (TTJ019 `concentration_risk` 조건부 제외와 같은 패턴 — 0으로 채우면 «데이터 없음»이
> «점수 나쁨»으로 둔갑한다).
>
> 🚨 **A1 원본에 지리적으로 불가능한 좌표가 있다(신규 실측).** `PLACE` 435행 중
> 1행 — 춘천 **의암수력발전소**(contentId `2465230`)가 lat `19.694` / lng `117.993`
> (남중국해)으로 온다. 주소 문자열은 정상적으로 "강원특별자치도 춘천시 신동면"이다.
> 공공API 원본의 오류라 우리가 고칠 수 없고, **값을 고치지도 않는다**(R2) — 쓰는
> 시점에만 «좌표 없음»으로 취급한다(`places/matching.py::usable_coords()`, 범위는
> `config.py::GEO_LAT_MIN/MAX`·`GEO_LNG_MIN/MAX`). 배제하지 않으면 이 한 행이
> 후보 집합 전체를 망가뜨린다 — **실측: 춘천 표본 40곳의 평균 직선거리가 2.0 km인데
> 이 한 행을 포함하면 57.8 km(28.8배)로 뛴다.** 널 검사만으로는 절대 안 걸리는
> 결측이다(`lat`/`lng`는 435/435로 «채워져» 있다).
>
> **④ `data_completeness`의 원천이 비어 있었다 — 계산식을 이번에 처음 정의했다.**
> `PLACE.data_completeness` 컬럼은 2026-08-18부터 있었지만 **값을 쓰는 코드가 프로젝트
> 전체에 한 곳도 없어 435행 전량 `NULL`**이었고, `test-plan.md` T-U-06("필드 절반
> 누락 → 0.5 근사")이 기대하는 식도 정의된 적이 없다. 세 선택지(① 계산해 컬럼에
> 적재 ② 리랭킹 시점 인라인 계산 ③ 0.5 임시값) 중 **①**을 택했다 — ③은 근거 없는
> 값을 만드는 것이고(R2), ②는 F-P5(팀원2 «데이터 충족도» 축)가 리랭킹을 거치지
> 않고는 이 값을 못 얻게 만든다. 실물: `app/places/completeness.py`(순수 함수) +
> `python -m app.places.compute_completeness`(배치, 공공API 호출 0회).
>
> 필드 목록은 **실측으로 갈랐다**(`PLACE` 435행): 항상 있음(`addr1`·`lcls_systm1~3`·
> `modified_time` 435/435) / 갈림(`first_image` 329 · `addr2` 57 · 소개문 432 ·
> 좌표 유효 434) / **항상 없음(`tel` 0/435)**. **`tel`을 분모에서 뺀 게 핵심
> 판단이다** — 처음엔 "목록 오퍼레이션이 안 주기 때문"으로 보였으나, TTJ026이 이미
> 부르고 있는 `detailCommon2` 원본 446건을 열어 보니 **`tel` 키는 있는데 값이 전량
> 빈 문자열**이었다(수집 경로 문제가 아니라 이 지역 A1 데이터에 전화번호가 없다).
> 어느 쪽이든 결론은 같다 — 모두가 똑같이 못 채우는 필드를 분모에 넣으면 그건 장소의
> 충족도가 아니라 균일한 상수 감점이고, **아무도 1.0에 도달할 수 없는 척도**가 된다
> (F-P5 화면에서 완전한 장소가 «충족도 75%»로 보인다). 같은 이유로 `first_image`와
> `cpyrht_div_cd`는 **한 항목**으로 센다 — 실측상 완전 동치(둘 다 있음 329 / 둘 다
> 없음 106 / 엇갈림 **0**)라 따로 세면 «이미지 있음» 하나가 두 번 계산된다.
> 최종 7항목(동일 가중, T-U-06의 "절반 누락 → 0.5"가 성립하도록): 주소 · 좌표(유효
> 범위 안) · 분류체계 · 수정시각 · 대표 이미지 · 상세 주소 · 소개문. 실행 결과
> 435행 전량 적재, 분포 `1.000×47 / 0.857×288 / 0.714×100`(누락: 상세주소 378 ·
> 대표이미지 106 · 소개문 3 · 좌표 1). **변별력이 낮은 건 알고 남겼다** — 이 값은
> 순위용 정규화 점수가 아니라 화면에 그대로 나가는 절대 충족도(F-P5)라 상수 필드를
> 빼면 "주소·좌표·분류가 다 있는데 이미지만 없는 장소"가 «0%»로 표시된다. 변별은
> 나머지 세 항목(가중치 0.85)이 맡는다.
>
> **평가 로그는 `RERANK_LOG` 신설**(마이그레이션 16번째, `data-model.md` 참고).
> 리랭킹 1회 = 행 1개, 후보별 4항목 점수와 최종 순서를 `results` jsonb 배열에 담고
> **그 순서를 만든 가중치(`weights`)와 요청 조건(`request`)을 함께** 남긴다 —
> 가중치는 TTJ061~063이 보정할 값이므로, 어떤 가중치로 나온 순서인지가 없으면 로그가
> 있어도 보정 전후를 비교할 수 없다. 로그 쓰기는 `db.add()`+`db.flush()`까지만 하고
> **커밋은 호출부 몫**이다(요청 하나의 트랜잭션 경계를 이 함수가 임의로 끊지 않는다).
>
> ⚠️ **잠복 버그를 하나 잡았다(고침).** `app/places/models.py`의 다섯 테이블이 전부
> `api_fetch_log.id`를 FK로 거는데 그 모델이 어디서도 import되지 않으면 flush 시점에
> `NoReferencedTableError`가 난다. 지금까지는 `collect_*.py`가 항상 `fetch_log`를
> 함께 import해 드러나지 않았지만, **`PLACE`를 읽기만 하는 코드**(리랭킹·완결성
> 배치)가 같은 세션에서 아무 행이나 flush하면 그 자리에서 터진다 — 이번 세션에서
> 두 번 재현됐다. **`--dry-run`은 flush를 안 해 조용히 통과하고 실제 실행에서만
> 터지는** 유형이라(TTJ015가 `derive_metrics.py`에서 겪은 것과 같다) FK를 선언한
> `places/models.py`에서 한 번에 잡았다. 안 고쳤으면 TTJ031이 요청 핸들러에서
> `build_evidence_package`를 부르는 순간 터졌을 것이다.
>
> **실측 검증(로컬 DB, `scripts/rerank_smoke.py`, 28항목 전부 통과)**: ①리랭킹이
> 검색 순위를 실제로 바꿈(1위 교체, 리랭킹 1위는 검색 31위) ②어휘 대응표 동작
> (`음식점`→13건 매칭 vs 문자열 비교 0건) ③미적재 유형(`축제공연행사`) 요청은 전원
> 미충족 + 사유 명시 ④선호 조건 없음 → 조건적합도 전원 1.0 ⑤좌표 오류 행(춘천 전량
> 477후보에 포함) 연결성 성분 제외 + 가중치 재정규화(`condition 0.5 / theme 0.3125 /
> completeness 0.1875`, 합 1.0) ⑥연결성이 상수가 아님(324종, 0.000~1.000) ⑦
> `data_completeness` NULL이면 0이 아니라 성분 제외 ⑧재현성(2회 호출 순서·점수 완전
> 일치) ⑨`RERANK_LOG`에 순서 1..N·4항목 점수·가중치·요청 스냅샷·근거 문구 저장
> ⑩가중치를 바꾸면 순서가 실제로 바뀜(설정값으로 뺀 의미 확인) ⑪곡성(소규모 지역)
> 34후보 전원 네 성분 계산됨. TTJ028·TTJ029 스모크 재실행으로 회귀 없음도 확인.
>
> **커밋 전 `/code-review`로 잡아 고친 것 셋 (2026-09-02).** 셋 다 "계산 불가를
> 중간값·미충족으로 위장하지 않는다"는 이 프로젝트의 기존 원칙을 내가 새 코드에서
> 어긴 자리였다.
> ① **연결성이 좌표 장소 정확히 2곳일 때 항상 0.5였다** — 두 장소의 평균거리가 같은
> 쌍 하나로 계산돼 `inverse`가 동률이 되고 백분위가 전원 0.5로 나온다. 100 m든
> 80 km든 같은 값이라 0.20 가중치가 정보 없는 상수에 걸린다 — 2026-08-27에 min-max의
> `hi<=lo → 50.0`을 `None`으로 바꾼 바로 그 실수를 재현한 것이다. **`inverse`가 전부
> 동률이면 `None`**으로 고쳤다(2곳이 자동으로 걸리고, 정삼각형처럼 3곳 이상 완전
> 대칭인 경우도 함께 걸린다). 회귀 검증 추가.
> ② **미적재 유형만 요청하면(`쇼핑`·`축제공연행사`) 조건적합도가 0.0으로 깎였다** —
> 어떤 후보도 구조적으로 만족시킬 수 없는 조건이라 "우리가 안 담는다"가 "이 장소가
> 나쁘다"로 둔갑한다(`themes=["무장애"]`와 함께 요청하면 무장애를 만족하는 장소가
> 1.0이 아니라 0.5). **평가 불가로 조건에서 빼고**, 그래서 셀 조건이 안 남으면
> `condition_fit=None` → 성분 제외·가중치 재정규화로 고쳤다. 일부만 미적재면
> (`["관광지","쇼핑"]`) 조건은 살아 있고 못 쓰는 유형은 근거 문구에만 남는다.
> ③ **`CompletenessInput`이 `lat`/`lng`와 `coords_usable`을 둘 다 받고 있었다** —
> 실제로 읽는 건 후자뿐이라, 호출부가 좌표만 넘기고 판정 불리언을 빠뜨리면 오류
> 없이 7항목 중 하나가 빠진 점수(−0.143)가 나온다. 좌표 원본을 아예 안 받게 해
> 그 실수를 불가능하게 만들었다.
>
> **같은 리뷰에서 나왔지만 고치지 않고 기록만 한 것**: `PlaceMatchIndex._finish`의
> 좌표 거부(veto) 경로는 5 km 초과 시 `None`을 돌려주고 카운터만 올려 **`PLACE_MATCH_LOG`
> 행을 남기지 않는다**(`usable_coords()` docstring의 원래 설명이 이 점에서 틀려
> 정정했다). 그래서 좌표가 깨진 의암수력발전소는 모든 후보와 1,800 km 넘게 떨어져
> **정확 명칭 일치가 아닌 모든 A4·A5 매칭이 조용히 거부**되고 그 사실이 어디에도 안
> 남는다. `usable_coords()`를 그 경로에 적용하면 사라지는 false veto지만,
> `dedupe.py`는 병합(파괴적 변경)을 하는 배치라 매칭 의미를 바꾸면 재검증이 필요해
> TTJ030 범위를 넘는다 — 사실만 남긴다.
>
> **한계(그대로 남김)**: `evidence.py::build_evidence_package`는 여전히
> `NotImplementedError` — F-R6(TTJ031) 조립이 남았다. 연결성은 후보 집합 상대값이라
> 같은 장소라도 어떤 후보들과 함께 뽑혔는지에 따라 값이 달라진다(«이 묶음으로 코스를
> 짜기 쉬운가»라는 질문 자체가 그런 성질이라 결함이 아니다). `compute_completeness`는
> `app/jobs/collect.py`에 등록하지 않았다 — TTJ026·TTJ027의 P6 배치도 아직 미등록이라
> P6 종료 후 한 번에 정하는 선을 유지했다(등록은 `JOBS` 한 줄 + `_run_target` 분기
> 하나).

### F-R6. 근거 패키지 구성 (TTJ031)
LLM에 전달하는 구조 — **팀원1↔팀원2 계약 지점**. 실물은 `app/rag/schema.py`, 함수는 `app/rag/evidence.py`.

```json
{
  "places": [{
    "contentId": "12345", "name": "남이섬", "category": "관광지",
    "summary": "…(청크 요약, 200자 이내)…",
    "themes": ["웰니스"], "lat": 37.79, "lng": 127.52,
    "sourceApi": "국문 관광정보", "fetchedAt": "2026-08-06",
    "constraints": ["운영시간 미확인", "반려동물 여부 미확인"],

    "rerankScore": 0.91,
    "dataCompleteness": 0.95,
    "isCentralPlace": true,
    "isDispersionCandidate": false,
    "concentrationRisk": 1.62,

    "evidences": [{ "evidenceId": "ev-001", "sourceApi": "…", "fetchedAt": "…", "note": null }]
  }],
  "evidenceIds": ["ev-001", "ev-002"],
  "totalCandidates": 42, "truncated": true, "estimatedTokens": 7840
}
```

**아래 5개 필드는 2026-08-16에 추가됐다.** 초안에는 없었는데, 팀원2의 규칙이 실제로 요구한다 — 없으면 그 규칙을 구현할 수 없다:

| 필드 | 이걸 쓰는 규칙 |
|---|---|
| `rerankScore` | **F-P2** 대표 관광지형의 정렬 기준, **F-E1** 교체 후보 상위 5개 |
| `dataCompleteness` | **F-P5** 후보 비교의 «데이터 충족도» 축 |
| `isCentralPlace` | **F-P2** 대표 관광지형이 우선 선택 (A4 중심 관광지) |
| `isDispersionCandidate` | **F-P2** 방문 분산형이 우선 선택 (F-O3 결과) |
| `concentrationRisk` | **F-P2** 방문 분산형이 «집중률 상위 장소 1곳 이하» 제한을 걸 때 |

- 토큰 한도: 근거 패키지 최대 **8,000 토큰**. 초과 시 `rerankScore` 하위부터 제거하고 `truncated=true`
- 동일 장소가 여러 청크로 들어오면 요약 병합(중복 문맥 제거)
- `evidenceIds`는 `LLM_RUN_LOG.evidence_ids`에 그대로 기록 → 프롬프트 로그에서 사용 근거 추적(완료 조건)
- **장소마다 `evidences` 1건 이상이 강제된다.** 근거 없는 장소는 패키지에 담기지 않는다 (R1, TTJ032)
- `concentrationRisk`가 `null`이면 «집중률 데이터 없음»이다. **0으로 취급 금지** (R4) — 0은 «혼잡하지 않음»이라는 뜻이 되어 버린다

#### 후보가 0건일 때 — 빈 패키지를 주지 않는다

`build_evidence_package()`는 후보가 없으면 `EvidenceUnavailable`을 반환한다.

```json
{ "reason": "no_match", "message": "…", "unmetConditions": ["barrierFree"] }
```

**빈 `places`를 넘기면 LLM이 장소를 지어낸다.** 호출자는 반환 타입을 분기해 생성을 중단하고,
`unmetConditions`로 «어떤 조건 때문에 0건인지»를 사용자에게 안내한다.

> **TTJ031 구현 정정(2026-09-02, 완료).** 실물은 `app/rag/evidence.py::
> build_evidence_package` / `get_replacement_candidates`. 새 테이블·마이그레이션
> 없음. 스키마(`app/rag/schema.py`)는 **한 글자도 바꾸지 않았다** — 팀원1↔팀원2
> 계약이라, 필요한 값은 전부 기존 필드 안에서 풀었다. 실측 검증은
> `scripts/evidence_smoke.py`(로컬 DB 594청크, 춘천·곡성).
>
> **① `RERANK_LOG` 커밋 책임을 «이 함수가 별도 세션에서 즉시 커밋»으로 정했다.**
> TTJ030이 남긴 Warning이 요구한 결정이다(둘 중 하나를 고를 것). «호출부가
> 커밋»은 채택하지 않았다 — 팀원2가 이 함수를 부르는 자리는 `POST /api/proposals`
> 핸들러이고 그 트랜잭션에는 아직 확정되지 않은 도메인 쓰기가 함께 있다. 그 세션을
> 우리가 커밋하면 **읽기 함수 하나가 남의 반쯤 만들어진 기획을 확정**시킨다.
> 반대로 안 하면 TTJ030 경고대로 세션이 닫힐 때 로그가 **에러 없이** 사라진다.
> 그래서 `rerank(..., persist_log=False)`로 부르고 `SessionLocal()`로 연 독립
> 세션에서 커밋한다 — 감사 로그의 성질과도 맞는다(바깥 요청이 실패해 롤백돼도
> «그때 이 순서로 리랭킹이 일어났다»는 사실은 남아야 TTJ061이 쓸 수 있다).
> 로그 쓰기 실패는 삼킨다(로그는 부가 기능이고, 여기서 예외를 올리면 «근거 없는
> 생성»이 아니라 «생성 불가»가 된다). **실측으로 우려가 실재함과 해결됨을 함께
> 확인했다** — 호출 세션을 `rollback()` 후 `close()` 하고 새 세션에서 세어도
> `RERANK_LOG` 행이 남는다. 팀원2 호출부(`app/proposals/service.py::
> get_evidence_package`)는 로그를 위해 **아무것도 커밋하지 않는다**(실제 코드가
> 그렇게 돼 있음을 확인) — 「호출부가 커밋」을 골랐다면 그 코드가 이미 틀린 상태였다.
>
> 🚨 **② `EvidencePlace.category`를 `PLACE.category`로 채웠다면 요청 전체가
> 죽었다.** TTJ030이 실측한 어휘 불일치(`REQUEST_CATEGORY_TO_PLACE`)의 **반대
> 방향**이다 — 계약 타입 `PlaceCategory`(관광지·문화시설·축제공연행사·숙박·음식점·
> 레포츠·쇼핑)에 `PLACE.category` 실측값(관광지·음식·체험·숙박)을 넣으면 «음식»·
> «체험»이 pydantic 검증에서 터진다. 그래서 **원본 보존 컬럼 `PLACE.
> content_type_id`**(12/14/28/32/39)로 되돌린다 — TTJ009가 그 컬럼에 "원본 보존"
> 이라고 적어 둔 이유가 여기서 처음 실제로 쓰였다. `PLACE.category`(4종)를
> 되돌리면 **«문화시설»(contenttypeid 14, 실측 35행)이 영원히 복원되지 않는다** —
> `collect_places.py`가 12·14를 둘 다 «관광지»로 접었기 때문이다. 실측: 춘천
> 패키지에 관광지·문화시설·숙박·음식점·레포츠 5종이 전부 나온다.
>
> **③ 좌표를 못 쓰는 장소는 패키지에서 뺀다** — `EvidencePlace.lat`/`lng`가 **필수
> float**이라 «좌표 없음»을 표현할 자리가 없는데, A1 원본에는 지리적으로 불가능한
> 좌표가 실재한다(춘천 의암수력발전소, 남중국해 — TTJ030 실측). 원본을 그대로
> 실으면 지도·이동거리·코스 순서가 전부 망가지고, 값을 고치면 R2 위반이다. 셋 중
> 남는 선택이 «그 장소를 빼는 것»뿐이었다(435행 중 1행). **죽은 코드가 아님을
> 실측으로 확인했다** — 질의 `"의암수력발전소"`로 그 장소를 리랭킹 후보에 억지로
> 넣으면 후보엔 들어오고 패키지에선 경고 로그와 함께 빠진다. 계약을
> `lat: float | None`으로 바꾸는 게 옳은 장기 해법이지만 `schema.py`는 팀원2와의
> 계약이라 단독으로 바꾸지 않았다 — 사실만 남긴다.
>
> **④ `concentrationRisk`는 한 패키지 안에서 후보 전원이 같은 값이다 — 그게 맞고,
> F-P2에 함의가 있다.** 이 지표는 `METRIC_SNAPSHOT`에 **지역 단위로만** 저장되고
> (TTJ008 설계결정 2 → TTJ021 결정 1), `regionCode`가 F-R3 필수 필터라 한 패키지의
> 후보는 전원 같은 지역이다. 실측: 춘천 전원 `1.5657`, 곡성 전원 `None`.
> **함의 — F-P2의 «방문 분산형은 집중률 상위 장소를 1곳 이하로 제한» 규칙은 이 값
> 하나로는 장소를 가릴 수 없다**(전원 동률이라 «상위»가 정의되지 않는다). 장소
> 단위 구분이 필요하면 `isCentralPlace`·`isDispersionCandidate`를 써야 한다 —
> 그 둘은 실제로 갈린다(춘천 100곳 실측: (중심,분산) = (F,F) 73 · (T,F) 23 ·
> (F,T) 4). **(T,T)가 0인 것도 우연이 아니다** — F-O3가 «이미 알려진 중심»을 분산
> 후보에서 빼기 때문에(TTJ021 결정 3) 구조적으로 동시 성립할 수 없다. 값이 없으면
> `None`이고 **0으로 치환하지 않는다**(R4) — 곡성이 그 경우다.
>
> **⑤ `isDispersionCandidate`는 F-O3(TTJ021) 결과를 그대로 재사용한다** — 새 규칙을
> 만들지 않았다(`get_dispersion_opportunities()` 호출). **집중률 게이팅이 그대로
> 따라온다**: F-O3는 `concentration_risk >= 1.3`인 지역에서만 후보를 내므로 곡성은
> 전원 `False`다 — 누락이 아니라 «분산이 필요하다는 근거가 없다»는 사실이다.
> 실측: 춘천 분산 후보 21곳이 `PLACE_CHUNK` 커버 장소와 전부 겹친다(21/21).
>
> **⑥ `fetch_failed`는 이 경로에서 발생하지 않는다(실측).** 이 함수는 공공API를
> 한 번도 부르지 않고(전부 적재된 테이블 조회), 유일한 외부 호출인 쿼리 임베딩은
> 실패해도 예외가 아니라 «벡터 채널 없음»으로 흡수된다(TTJ029 `_embed_query`).
> TTJ019가 F-O1에서 `fetch_failed` 차단 조건이 «결코 발동하지 않는 죽은 코드»임을
> 발견한 것과 같은 구조다 — 없는 분기를 만들지 않고 사실을 기록한다. 값 자체는
> 계약에 남긴다(TTJ032·팀원2 경로에서 쓰일 수 있다).
>
> **⑦ «지역 없음»과 «지역 미수집»은 둘 다 `region_not_collected`다.** TTJ028이 이
> 구분을 F-R6으로 넘겼는데, 계약의 `reason`은 세 값뿐이라 «없는 코드»에 줄 값이
> 따로 없고 사용자 입장에서 둘은 같은 결과다(«그 지역으로는 만들 수 없다»).
> `reason`은 같게 두고 **`message`로 가른다**. 판정은 셋을 순서대로 본다:
> ①`REGION` 행 존재 ②`is_place_collected()`(TTJ014가 정한 노출 범위) ③그 지역
> `PLACE_CHUNK` 실재. 그다음이 `no_match`이고, **어떤 필수 조건이 막았는지는
> «하나씩 풀어 보고» 가린다** — 조건 하나를 빼서 후보가 생기면 그게 범인이다.
> 실측: 곡성 + `petAllowed & barrierFree` 동시 요구 → `unmetConditions=["petAllowed"]`
> (곡성엔 검증된 무장애 장소는 있고 반려동물 장소가 없다).
>
> **⑧ 요약 병합·토큰 예산.** 같은 장소의 여러 청크는 **소개문 먼저, 테마 나중**
> 순서로 붙이고 200자에서 문장 경계로 자른다(못 찾으면 하드 컷 + `…` — 계약 상한을
> 넘기면 pydantic이 요청 전체를 죽인다). «중복 문맥 제거»는 «이미 담은 조각에
> 포함되는 문자열을 버리는 것»으로 구현했다. 근거(`evidences`)는 **청크 단위가
> 아니라 출처 API 단위로 접는다** — 소개문이 2청크로 쪼개졌다고 «국문 관광정보»
> 근거가 2건이 되는 건 근거가 아니라 중복이다. `evidenceId`는 무작위가 아니라
> **그 출처의 대표 청크 UUID**(`ev-chunk-<uuid>`)다 — `LLM_RUN_LOG.evidence_ids`로
> `PLACE_CHUNK` 행을 되짚을 수 있어야 «사용 근거 추적»(완료 조건)이 성립한다.
> 토큰은 `EVIDENCE_CHARS_PER_TOKEN`(2.0) 기반 **보수적 추정**이다(과대추정이라
> 예산을 넘기지 않는 방향으로 틀린다) — 정확한 값은 프로바이더 토크나이저를 불러야
> 알 수 있는데 그러면 읽기 전용이어야 할 근거 조립이 LLM 네트워크·쿼터에 의존하게
> 된다. **예산이 아무리 작아도 최소 1곳은 남긴다** — 0곳이면 «빈 패키지 금지»를
> 스스로 어기고 LLM이 장소를 지어낸다. 실측: 예산 500 → 1곳(`truncated=True`),
> 예산 100,000 → 30곳.
>
> **⑨ `constraints`는 지금 모든 장소에 최소 1건이 붙는다** — 운영시간·휴무일·
> 연락처를 **한 번도 수집한 적이 없기** 때문이다(`detailIntro2` 미호출, `PLACE.tel`
> 435행 전량 빈 값 — TTJ030 실측). mock(`build_mock_evidence_package`)은
> `constraints`가 빈 장소를 일부러 섞어 뒀지만 **실데이터에서는 그 빈 상태가 현재
> 나오지 않는다** — 팀원2의 «확인사항 없음» 렌더링 분기는 지금 도달 불가다.
> 나머지 항목(무장애/반려동물 여부 미확인, 소개문 없음)은 장소마다 갈린다.
> 표현은 «아니다»가 아니라 «확인하지 못했다»로 쓴다(R2).
>
> **⑩ 같은 장소의 청크들은 `rerank_score`가 항상 같다(실측).** F-R5 네 성분이
> 전부 장소 속성이라 청크마다 달라질 여지가 없다 — 그래서 «어느 청크를 대표로
> 삼을지»가 점수를 바꾸지 않고(요약 병합 순서에만 영향), 청크 단위 리랭킹을
> 장소 단위로 접는 이 조립이 순서를 왜곡하지 않는다.
>
> **⑪ `get_replacement_candidates`(F-E1, TTJ045 몫)도 이 파일에서 함께 채웠다.**
> `build_evidence_package`를 «같은 유형을 선호 조건으로 얹고 넉넉히 뽑는» 요청으로
> 한 번 부른 뒤 `category`로 거른다 — 별도 검색 경로를 만들지 않아 근거·확인사항이
> 자동으로 따라온다(TTJ045 완료 조건). 교체 후보는 프롬프트에 통째로 실리는
> 패키지가 아니라 화면 목록이라 **토큰 예산을 크게 잡는다** — 예산으로 잘리면
> 같은 유형 후보가 잘려 나가 F-E1 규칙 자체를 못 지킨다. 대상 장소는 `contentId`·
> 내부 UUID 둘 다로 찾는다. 후보 0건은 `EvidenceUnavailable`이 아니라 **빈 목록**
> 이다 — «생성 중단» 사유가 아니라 «코스를 그대로 두라»는 정상 결과다.
>
> **통합 확인**: 팀원2의 실제 진입점(`app/proposals/service.py::
> get_evidence_package`)에 mock 대신 이 구현을 그대로 물려 **호출부 수정 0줄로**
> 동작함을 확인했다(춘천 조건 → 18곳·근거 36건, 그쪽 `_validate_evidence_package`
> 검증 통과). 기존 단위 테스트 13건도 그대로 통과.

### F-R7. 장소 존재 검증 (TTJ032)
LLM 응답의 각 장소에 대해:
1. `contentId`로 `PLACE` 조회 → 있으면 통과
2. 없으면 `name_normalized` 완전 일치 조회 → 있으면 `contentId` 보정 후 통과
3. 그래도 없으면 **해당 장소를 결과에서 제거**하고 `LLM_RUN_LOG`에 기록
4. 제거 후 일정에 빈 슬롯 발생 → 같은 유형 차순위 후보로 자동 대체, 대체 불가 시 슬롯 삭제

DB 차원 2중 방어: `COURSE_ITEM.place_id` FK → 존재하지 않는 장소는 애초에 저장 불가.

> **[TTJ032 구현 정정 2026-09-03]** `app/rag/verification.py`(신규,
> `verify_generated_places`) + `app/rag/schema.py`(F-R7 타입 5종 **추가**, 기존
> 정의는 한 글자도 안 바꿨다). 검증 스크립트 `scripts/place_verification_smoke.py`.
>
> **① 파일을 `evidence.py`가 아니라 따로 뒀다.** `backend-structure.md`·
> `fastapi-backend-build` 스킬은 TTJ031·032를 한 파일로 적어 뒀지만, 구현해 보니
> **의존이 한쪽으로만 흐른다** — 검증은 대체 후보 때문에 `evidence.py`를 부르고,
> `evidence.py`는 검증을 전혀 부르지 않는다. 한 파일에 넣으면 그 사실이 안 보이고,
> re-export로 우회하면 순환 import를 «바닥에서만 import» 같은 규칙으로 아슬아슬하게
> 피하는 구조가 된다. 호출 시점도 반대다(생성 **전** 조립 ↔ 생성 **후** 검증).
> 팀원2의 표면은 두 모듈 합쳐 함수 셋이다.
>
> **② 1·2단계 사이에 «병합 이력 조회»를 끼워 넣었다.** `PLACE.merged_from_ids`를
> 안 보면 TTJ013 병합으로 사라진 `content_id`를 «없는 장소»로 판정해 **실재하는
> 장소를 거부**한다. 여전히 `contentId`로 찾는 것이라 1단계의 연장으로 두되, 대표
> `content_id`로 보정하므로 상태는 `corrected`다.
>
> 🚨 **그러다 실측에서 TTJ013 회귀를 발견했다 — 재수집이 병합을 조용히 되돌린다.**
> 병합으로 지워졌어야 할 `2787559`·`3353336` 두 행이 `place`에 되살아나 있다
> (`created_at` 2026-08-24 = 병합 2026-08-19보다 **뒤**). TTJ016 스케줄러가
> `collect_places`를 다시 돌리며 재삽입했고 `merged_from_ids`엔 기록만 남았다.
> 그래서 이 분기는 **지금 죽어 있다**(1단계에서 바로 걸린다) — 하지만 그건 «병합
> 이력을 봤기 때문»이 아니라 «병합이 무효화됐기 때문»이다. 분기를 격리 검증
> (트랜잭션 안에서 가짜 옛 ID 주입 후 롤백)해 동작 자체는 확인했다. 회귀는
> `places/`(TTJ013·016) 소유라 여기서 고치지 않았다.
>
> **③ 명칭 매칭은 요청 지역 안에서만, `contentId`는 전국.** `content_id`는 UNIQUE라
> 좁힐 이유가 없지만, 명칭은 동명 장소가 실재하므로 지역을 안 좁히면 «다른 지역의
> 같은 이름»으로 조용히 보정된다 — 지어낸 장소를 «찾았다»고 통과시키는 최악의
> 실패다. 실측: 곡성 요청에 춘천 «의암공원»을 넣으면 춘천 장소로 통과하지 않는다.
> 후보가 여럿이면 임의 선택 없이 `ambiguous_name`으로 제거하되, **그 여럿이 TTJ013이
> 같은 장소로 판정한 병합 쌍이면 대표를 고른다** — ②의 재삽입 때문에
> `신장절공묘역`·`춘천꿈자람어린이공원`이 `name_normalized` 중복 2쌍으로 남아
> 있고(435행 중 유일한 중복), 예외가 없으면 실재 장소 둘이 거부된다.
> 명칭 키는 `places/naming.py::match_keys()`를 그대로 쓴다(TTJ009 규칙, 새로 안 만듦).
>
> **④ 근거 패키지를 주면 «패키지 밖 장소»도 제거한다(`out_of_evidence`).** 원문은
> «`PLACE`에 있는가»만 묻지만, 그것만으로는 R1을 못 지킨다 — 전국 435곳 중 아무
> 실재 장소나 대면 원문 규칙은 통과한다. `not_found`(환각)와 **사유를 구분해** 남긴다
> (원인도 대응도 다르다). `package`를 안 넘기면 F-R7 원문 그대로 동작한다.
>
> **⑤ 대체는 «유형을 알 때만» 한다.** 대체 대상은 존재하지 않는 장소라 되찾을
> `PLACE` 행이 없고, 유형의 유일한 출처가 **LLM이 말한 값**
> (`GeneratedPlaceRef.category`, 팀원2 `CourseItem.category`는 필수 필드라 실제로 늘
> 온다)뿐이다. 없으면 아무거나 끼워 넣지 않고 슬롯을 삭제하며
> `replacementFailure="category_unknown"`을 남긴다(R2). 후보 조회는 새로 짜지 않고
> **F-E1(TTJ045)이 쓰는 함수를 그대로** 부른다 — 그러려고
> `get_replacement_candidates`에서 «유형+제외목록»만 받는
> `get_replacement_candidates_by_category`를 갈라냈다(기존 시그니처·동작 불변).
>
> **⑥ 2패스로 나눈다.** 1패스로 앞에서부터 처리하면 3번 슬롯 대체가 5번 슬롯에 이미
> 있는 장소를 골라 같은 일정에 같은 장소가 두 번 들어간다. ①전부 판정 →②살아남은
> 장소 전체를 제외 목록에 넣고 대체 배정(대체끼리도 겹치지 않게 누적).
>
> **⑦ `LLM_RUN_LOG`는 쓰지 않는다 — 그 테이블이 아직 없다**(TTJ064 소유). 여기서
> 만들면 TTJ064의 스키마 결정을 미리 못 박는다. 이 모듈은 아무것도 저장하지 않고
> `PlaceVerificationResult`만 돌려주며, `log_payload()`가 jsonb 컬럼에 그대로 넣을
> 모양이다. 영속화는 호출부(또는 TTJ064) 책임 — TTJ030이 `RERANK_LOG` 커밋 책임을
> 넘긴 방식과 같다.
>
> **⑧ «DB 차원 2중 방어»는 아직 없다(실측).** `COURSE_ITEM`은 모델도 마이그레이션도
> 없고 `proposals/schema.py::CourseItem`(pydantic 계약)만 있으며 `contentId`를
> **문자열**로 들고 있다. 즉 지금 «존재하지 않는 장소가 저장되지 않는다»를 보장하는
> 것은 **이 함수 하나뿐**이다. 팀원2가 `COURSE_ITEM`을 만들 때 `place_id`를
> `place.id` FK로 잡아야 원문의 2중 방어가 성립한다(팀원2 소유 테이블이라 우리가
> 만들 수 없다).
>
> **입력 타입은 얕게 잡았다** — `GeneratedPlaceRef(contentId?, name, slotKey?,
> category?)` 넷뿐이다. 팀원2의 `CourseItem`을 그대로 받지 않는 이유는 그쪽이
> `evidence`·`evidenceIds` **필수**인 확정 계약이라 아직 검증되지 않은 LLM 원문을
> 담을 수 없기 때문이다(검증 전에는 근거를 붙일 수 없다). `slotKey`는 우리가
> 해석하지 않는 불투명 문자열이다 — «어느 슬롯이 비었는지»만 돌려주면 된다.
>
> **실측 검증(2026-09-03, 로컬 DB `tteuljido_pgdata`, 춘천·곡성,
> `scripts/place_verification_smoke.py` 20항목 전부 통과)**: `ok`/`corrected`
> (`contentId` 틀림·없음 둘 다)/`removed(not_found)`/`replaced` 4상태 · 병합 옛 ID
> 인식 + 병합 분기 격리 검증(롤백) · `out_of_evidence`가 `package` 유무로 갈림 ·
> 동명 병합 쌍 대표 선택 · 타 지역 동명 미보정 · `category_unknown`·`disabled` 대체
> 실패 · 대체 후보가 기존·다른 대체와 안 겹침 · `log_payload()` 2회 완전 일치
> (재현성) · **완료 기준: 최종 일정에 남은 `contentId` 전부가 `PLACE`에 실재**.
> TTJ031 회귀 없음도 `evidence_smoke.py` 재실행으로 확인(F-E1 절 5항목 전부 통과).

### F-R8. 장소별 출처 표시 (TTJ033) — **원문 없음, 2026-09-03 에 정의**

> ⚠️ **이 절에는 «원래 스펙»이 없다.** 체크리스트 한 줄
> («추천 이유·사용 API·조회일·확인 필요사항. 완료 기준: 모든 추천 장소에 출처 1개
> 이상»)이 전부였고, 나머지는 TTJ033 이 정의했다. 그 근거를 아래 남긴다.

검증(F-R7)을 통과해 일정에 남은 장소마다, 화면이 «왜 이 장소인가»를 말할 수 있게
출처를 붙인다. 구현은 `app/rag/attribution.py`(신규, `attribute_places`) +
`app/rag/schema.py`(TTJ033 타입 6종 **추가**, 기존 정의는 한 글자도 안 바꿨다).
검증 스크립트 `scripts/place_attribution_smoke.py`.

**출력 형태는 `screen-design.md` M1(근거 상세 모달)이 정했다** — «추천 이유 / 사용
API / 조회일 / 테마 조건 ☑☐ / 확인 필요 / 원본 요약» 여섯 줄이 `PlaceAttribution` 의
필드와 1:1 이다. 화면에 없는 값은 만들지 않았다.

> **① 새로 만든 값은 «추천 이유» 하나뿐이다.** TTJ032 가 남긴 힌트대로
> `sourceApi`·`fetchedAt`·`constraints`·`evidences[]` 는 이미 `EvidencePlace` 에
> 전부 있었다 — 새 필드를 만들지 않고 화면 어휘로 옮겨 담기만 했다. 「확인 필요」도
> `constraints` 를 그대로 쓴다(다시 만들면 R2 판정 기준이 두 벌이 된다).
>
> **② 이유는 규칙 기반 조립만 — LLM 문장을 인용하지 않는다.**
> `opportunities/cards.py::build_theme_card` 가 `reason` 을 규칙으로만 만들고 LLM
> `pitch` 를 별도 컬럼에 보존한 것과 같은 원칙이다. 쓰는 신호는 다섯이고 전부 이미
> 계산된 값이다: 검증된 테마 태그 · `isCentralPlace`(A4) ·
> `isDispersionCandidate`(F-O3) · 리랭킹 순위+`rerankScore`(F-R5) ·
> `dataCompleteness`. **다섯 개가 전부 실데이터에서 발생하는 살아 있는 분기임을
> 실측 확인했다**(춘천 100곳 패키지: 테마 태그 있음 · 중심 23곳 · 분산 후보 4곳).
>
> **`concentrationRisk` 는 이유에서 뺐다.** 지역 단위 지표라 한 패키지의 후보가
> **전원 같은 값**을 갖는다(`evidence.py` 판단 4). 장소별 «추천 이유»에 적으면 그
> 장소가 선택된 근거처럼 보이지만 다른 후보와 이 장소를 전혀 가르지 못한다. 버리는
> 게 아니라 **맞는 줄에 놓았다** — A3 근거는 `sources`(«사용 API»)에 그대로 남는다.
> `dataCompleteness` 만은 임계값 없이 항상 넣는다. 그래야 테마도 중심도 아닌 장소
> (실측상 흔하다)도 `reasons` 가 비지 않는다 — `min_length=1` 을 스키마가 아니라
> «값이 항상 있어서» 만족시킨다.
>
> **③ 🚨 `replaced` 항목의 이유는 «대체 장소»의 근거로 만든다.**
> `PlaceVerdict.status == "replaced"` 인 항목은 **LLM 이 고른 장소가 아니다** —
> 실재하지 않아 우리가 같은 유형 차순위 후보로 갈아 끼운 것이다(F-R7 4단계). 슬롯과
> `index` 는 그대로라 원래 LLM 이 말한 이름으로 패키지를 뒤져 이유를 만들면 **존재하지
> 않는 장소의 근거를 실재 장소의 추천 이유로 붙이게 된다** — 에러가 안 나는 종류의
> 거짓말이다. 그래서 `replaced` 는 패키지를 아예 보지 않고 `verdict.replacement`
> (근거가 이미 붙은 `EvidencePlace`)만 쓴다. 그리고 감추지 않는다 —
> `selection="system_replaced"` + `selectionNote`(LLM 이 원래 지목했던 이름)로 화면이
> «AI 추천»과 «시스템 교체»를 구분한다. **실측에서 두 근거를 둘 다 손에 쥔 채 교차
> 확인했다**: 근거 패키지 밖의 실재 장소(강아지숲)를 넣으면 `out_of_evidence` 로
> 제거·대체되고, 표시된 출처(의암공원)가 원래 장소 근거와 **`evidenceId` 한 건도
> 겹치지 않는다.**
>
> **④ 출처를 못 붙인 장소는 표시 목록에 넣지 않는다 — 이게 완료 기준의 형태다.**
> «모든 추천 장소에 출처 1개 이상»을 «출처가 0이면 애초에 `PlaceAttribution` 이 되지
> 못한다»로 구현했다(R1 과 같은 형태, `sources` 는 `min_length=1`). 못 붙은 항목은
> 버리지 않고 `unattributed` 에 사유와 함께 남는다(TTJ032 가 제거된 슬롯을 결과에
> 남긴 것과 같은 이유). `EvidencePlace.evidences` 가 이미 `min_length=1` 이라 이
> 분기는 «검증에 쓴 패키지 ≠ 표시에 넘긴 패키지»일 때만 걸리는데, 실제로 그럴 수
> 있다 — `verify_generated_places` 는 `package` 없이도 불릴 수 있고(F-R7 원문 모드)
> 그 결과를 넘기면 `ok` 인데도 근거가 없다. 실측으로 재현했다(`not_in_package`).
>
> **⑤ TTJ013 병합 회귀로 생긴 동명 중복은 합치지 않고 드러낸다.** 재수집이 병합을
> 되돌려 `PLACE` 에 같은 장소가 두 행으로 남아 있다(TTJ032 실측). 여기서 임의로
> 접으면 **동일성 판정 규칙이 두 벌**이 된다 — `verification.py` 는 «TTJ013 이
> 기록해 둔 결론(`merged_from_ids`)을 읽을 뿐»이라는 원칙을 지키고 있고, 이름이 같은
> 서로 다른 장소는 실재한다(`ambiguous_name` 이 그래서 있다). 그래서
> `duplicateNames` 로 사실만 드러낸다. 한편 집계값 `sourceApis` 는 **라벨의 집합이라
> 중복 행이 있어도 부풀지 않는다** — 왜곡이 눈에 보이는 자리를 하나로 줄인 것이 이
> 판단의 몫이다. 실측: 춘천 100곳 패키지 2쪽을 합치면 `신장절공묘역`·
> `춘천꿈자람어린이공원`이 각각 두 `contentId` 로 들어오고, 그 둘이 그대로
> `duplicateNames` 에 잡히면서 `sourceApis` 는 3개로 유지된다.
>
> **⑥ 파일을 또 나눴다** — TTJ032 가 세운 기준(«의존이 한쪽으로만 흐르면 나눈다»)을
> 그대로 적용했다. 이 모듈은 `verification.py`·`evidence.py` 의 결과를 **읽기만**
> 하고 어느 쪽도 이 모듈을 부르지 않는다. 호출 시점도 셋이 전부 다르다: 생성 **전**
> 조립(F-R6) → 생성 **후** 검증(F-R7) → 검증 **후** 표시(TTJ033). **DB 를 모르는
> 순수 함수만** 있다(`metrics/derive.py`·`opportunities/scoring.py`·
> `places/completeness.py`·`rag/rerank.py` 와 같은 분리) — 필요한 값이 이미
> `EvidencePlace`·`PlaceVerdict` 안에 전부 있어 조회할 것이 없었다.
> **새 테이블·마이그레이션 없음**(`data-model.md` 변경 없음), 아무것도 저장하지
> 않는다 — 영속화는 호출부/TTJ064 책임이고 `log_payload()` 가 그 모양을 준다.
>
> **한계(고치지 않고 기록)**: `RerankComponents.reasons`(F-R5 가 채점하며 만든
> 사람이 읽는 근거 문구)는 F-R6 조립 단계에서 `EvidencePlace` 로 옮겨지지 않아 이
> 모듈에 도달하지 않는다. 그래서 이유는 «순위와 점수»까지만 말하고 «그 점수가 어느
> 성분에서 왔는지»는 말하지 못한다. `schema.py` 는 팀원2와의 계약이라 필드를 늘려
> 단독으로 바꾸지 않았다 — 필요해지면 합의 후 `EvidencePlace` 에 추가하면 된다.
>
> **실측 검증(2026-09-03, 로컬 DB `tteuljido_pgdata`, 춘천,
> `scripts/place_attribution_smoke.py` 26항목 전부 통과)**: `ok`/`corrected` 출처가
> 근거 패키지의 그 장소 근거와 정확히 일치 · `replaced` 출처가 대체 장소 근거이고
> 원래 장소 근거와 교집합 0 · `removed` 슬롯은 표시 대상에서 빠짐(`kept` = 표시 +
> 미부착) · **모든 표시 장소 출처 ≥1**(실측 최소 2건)·「조회일」이 출처 중 최신 ·
> 「확인 필요」 전 장소 최소 1건 · 미충족 테마가 «아니다»가 아니라 «미확인»으로 표기 ·
> 이유 5개 신호 전부 실데이터에서 발생 · `unattributed` 방어 분기 재현 ·
> `duplicateNames` 재현 · `log_payload()` 2회 완전 일치(재현성, **이유 문장까지 동일**
> — LLM 텍스트가 섞이지 않는다는 실증). TTJ032 회귀 없음도
> `place_verification_smoke.py` 재실행으로 확인(21항목 전부 통과).

---

### F-R9. 검색 품질 평가 (TTJ061) — **원문 없음, 2026-09-04 에 정의**

> ⚠️ 체크리스트 한 줄(«지역·테마별 평가 질문과 정답 장소 세트를 만들고 Precision@K·
> 근거 적합도·조건 위반률 측정. 완료 기준: 처음 측정값 대비 개선 기록»)이 전부였다.
> **통과/실패 판정이 아니라 점수 기록이 목적이다**(`test-plan.md` 8장). CI 에 넣지 않는다.

구현: `app/rag/evaluation.py`(평가셋 + 지표) · `scripts/rag_eval.py`(실행·스냅샷) ·
`apps/api/evals/rag_eval_baseline.json`(베이스라인, 커밋 대상).

#### 평가셋 — 질문은 사람이 쓰고 정답은 DB 에서 파생한다

정답 집합 = 그 지역에서 질문의 테마 조건을 **전부** 가진(`PLACE_THEME.verified=true`)
`PLACE`. 손으로 고르지 않으므로 질문과 정답이 어긋날 수 없고, 데이터가 늘면 정답도
같이 는다. 질문 21개 · 4계열:

| 계열 | 질문 | 필수 조건 | 무엇을 보는가 |
|---|---|---|---|
| T | 8 | 지역만 | 자연어 질의만으로 테마 장소를 끌어올리는가 (순수 검색 품질) |
| S | 4 | 지역만 | T 와 같은 질의 + 선호 테마(`themes`). **정답 태그가 F-R5 조건적합도 입력이라 값이 높은 건 당연하다** — T 와의 차이를 보는 용도 |
| H | 4 | +`barrierFree`/`petAllowed` | 조건 위반 0건인가 (정밀도 1.0 은 정의상 자명) |
| Z | 5 | 혼합 | **정답 0건이 맞는 질문.** 지어내지 않는지 |

**실제로 정답이 있는 조합은 넷뿐이다**(실측): 춘천 무장애 112 · 춘천 반려동물 22 ·
춘천 웰니스 3 · 곡성 무장애 21. 나머지는 Z 계열로 명시했다 — 곡성 반려동물·웰니스는
`PLACE_THEME` 에 행 자체가 0이고(TTJ020 기록 재확인), **걷기(A8 144행)·캠핑(A7 3,098행)은
두 지역 모두 전량 `place_id` 미매칭**이라 청크가 만들어질 장소가 없다. 정답이 비면
정밀도는 «0점»이 아니라 **정의되지 않는다**(`None`) — Z 를 0 으로 세면 평균이 정답
유무에 좌우된다. 그 질문의 관심사는 조건 위반률이다.

#### 지표

- **Precision@K** — `hybrid_search`(search) · `rerank`(rerank) 두 단계에서 각각.
  청크 결과를 장소 단위로 접고(첫 등장이 그 장소의 순위, `evidence.py::_assemble_places`
  와 같은 규칙) 상위 K 중 정답 비율. **분모는 `min(K, 실제 반환 수)`** — K 로 나누면
  «덜 뽑았다»가 «틀렸다»로 둔갑한다. K=(5, 10, `HYBRID_SEARCH_TOP_K`): 앞 둘은 코스
  길이(S5 5~8곳) 근처의 실사용 구간, 마지막은 설정을 그대로 따라가게 둔 값.
- **근거 적합도** = `evidenceThemeHit@K` — 상위 K 중 **정답으로 맞힌 장소**가 그 테마의
  근거 청크(`chunk_type='theme'`)를 실제로 물고 왔는지의 비율. 보조로 상위 K 의
  `PLACE.data_completeness` 평균.
  > **기존 성분을 쓰지 않은 이유.** `RerankComponents.condition_fit` 은 질문 테마를
  > `themes` 로 넘겼을 때 «검증 태그 보유»로 환원돼 Precision 과 같은 것을 두 번 재고,
  > `theme_fit` 은 5개 테마 태그 종류 수라 **질문과 무관하게 같은 값**이다. 둘 다
  > 진단용으로 스냅샷에 기록만 한다(`meanConditionFit`·`meanThemeFit`).
- **조건 위반률** — 반환된 장소 중 지역·언어·`barrierFree`·`petAllowed` 를 실제로 어긴
  비율. `apply_hard_filters` 가 SQL `WHERE` 로 배제하므로 정상이면 항상 0 이다
  (`hard_filter_smoke.py` 와 같은 검증을 평가셋 전체로 넓힌 것).

#### `RERANK_LOG` 를 재사용하지 않는다

TTJ030 이 남긴 로그에는 정답 개념도, 어느 행이 어느 평가 질문인지도 없다. 평가는
파이프라인을 직접 돌려 메모리의 결과로 계산하고 `rerank(persist_log=False)` 로 실행
로그를 남기지 않는다 — 평가 실행이 프로덕션 감사 로그를 오염시키지 않게. 회차 간
비교의 기록 매체는 DB 가 아니라 **커밋되는 스냅샷 JSON** 이다(DB 는 git 에 없어
«이전 값»이 남지 않는다). 스냅샷엔 `config`(가중치·K·임베딩 모델)와 `dataset`(청크·
장소 수)을 함께 담는다 — 지표가 움직였을 때 «알고리즘이 바뀐 것»과 «데이터가 늘어난
것»을 구분하려면 이 둘이 필요하다.

#### 베이스라인 (2026-09-04, 첫 측정)

완료 기준의 «개선»은 비교 대상이 있어야 성립한다. 이번이 첫 측정이므로 **이 값 자체가
베이스라인**이고, 다음 세션이 `scripts/rag_eval.py` 를 그대로 돌리면 요약 지표의 증감이
출력된다 — 억지로 «개선»을 만들려고 검색 코드를 손대지 않았다(이 작업은 측정 도구다).

데이터: 청크 594(임베딩 594) · 장소 435 · 질문 21. 3회 실행 완전 일치(재현성).

| 지표 | search | rerank |
|---|---|---|
| Precision@5 | 0.450 | **0.575** |
| Precision@10 | 0.375 | 0.469 |
| Precision@30 | 0.364 | 0.364 |
| evidenceThemeHit@5 | 0.236 | 0.138 |
| meanDataCompleteness@5 | 0.848 | 0.894 |
| **조건 위반률** | **0.000 (0/556)** | **0.000 (0/556)** |

계열별 Precision@5 (rerank): H 1.000 · S 0.600 · T 0.350 · Z 정의 없음.

실측으로 드러난 것 셋:

> **① 키워드(FTS) 채널이 21개 질문 중 19개에서 0건이다.** TTJ029 는 조사 결합
> (`'반려동물과'`≠`'반려동물'`)을 원인으로 봤지만 그게 전부가 아니었다 —
> `plainto_tsquery` 가 토큰을 **AND** 로 묶어서, 조사가 없어도 두 단어 이상이면
> 사실상 0 이 된다: `'무장애'` 단독은 133청크에 걸리는데 `'무장애 관광지'` 는
> `'무장애' & '관광지'` 가 되어 0건이다(실측). 지금의 RRF 는 사실상 벡터 단독이고,
> 그래도 결과가 비지 않는 건 TTJ029 가 설계한 채널 보완이 실제로 작동해서다.
>
> **② 정답을 맞혀도 그 테마의 근거를 못 물고 오는 경우가 많다.** 후보 풀이 넓은
> 질문(춘천 477청크)은 `evidenceThemeHit` 이 전부 **0.0** 이다 — 춘천 청크의 340/477 이
> 소개문이라 벡터 상위 30 이 소개문으로 채워지고, 테마 청크는 잘린다. 즉 **«무장애
> 장소를 정확히 골랐는데 프롬프트에 무장애를 말하는 문장은 없다».** 필수 필터로 풀이
> 좁아지면 바로 올라간다(곡성 무장애 42청크 → 0.43, 춘천 반려동물 56 → 0.81,
> 두 조건 동시 34 → 1.00). 채널당 K 를 늘릴지, 장소당 테마 청크를 보장할지는
> TTJ062·063 의 튜닝 대상으로 남긴다.
>
> **③ 정답이 3곳인 웰니스는 4개 질문 전부 Precision 0.000 이다.** 477청크 중 3곳을
> 상위 30 에 올리지 못한다. 표본이 극단적으로 적은 테마를 «검색 실패»로 볼지
> «데이터 부족»으로 볼지는 이 지표만으로 못 가른다 — 수치만 남긴다.

**운영 주의.** 질문 1건당 쿼리 임베딩을 1회 부른다. 무료 티어 분당 한도에 걸리면
`_embed_query` 가 실패를 `None` 으로 삼켜 **그 질문만 키워드 채널만으로 측정된다** —
실제로 첫 시도에서 `H-51110-무장애` 가 두 채널 다 0 이 되어 반환 0건이 됐다(회차 간
지표가 어긋난 유일한 원인). 스크립트가 이를 `vectorChannelUnavailable` 로 드러내고
**그런 회차는 `--save-baseline` 을 거부한다**(`--force` 로만 통과). `--sleep 2` 로
질문 간격을 두면 재현된다.

### F-R10. 근거 완전성 % (P9) — **원문 없음, 2026-09-10 에 정의**

프론트가 계산하던 값(`apps/web/lib/evidenceCoverage.ts`)을 서버로 옮긴다 —
문서는 생성 시점 스냅샷이어야 하는데, 프론트 계산은 문서를 다시 열 때마다
그 순간 DB 상태로 다시 계산해 값이 조용히 바뀔 수 있다.

**입력/출력**: `app/rag/coverage.py::compute_evidence_coverage(items:
list[CourseItemEvidenceStatus]) -> EvidenceCoverage`. 두 타입 모두
`app/rag/schema.py`에 추가만 했다(기존 정의 불변). `CourseItemEvidenceStatus`는
팀원2 `CourseItem`(`proposals/schema.py`)을 이 파일이 직접 import하지 않으려고
둔 최소 입력 타입 — `hasEvidence`(`evidence?.sourceApi` 존재 여부)·
`hasUnverified`(`unverified` 비어있지 않음) 두 불리언만 받는다. 프론트
`evidenceCoverage.ts`의 판정 기준과 동일.

**저장하지 않는다** — TTJ031·032·033과 같은 원칙. 문서 생성 시점에
호출부(팀원2, `app/proposals/`·`app/documents/`)가 이 값을 받아 문서
레코드에 함께 커밋해야 "생성 시점 고정"이 실제로 성립한다. 팀원2가
`CourseItem` 리스트를 `CourseItemEvidenceStatus`로 매핑해서 넘기고, 반환값
(`total`/`withEvidence`/`percent`/`unverifiedPlaces`, 프론트 인터페이스와
필드 1:1)을 그대로 저장·응답하면 된다.

**완료 기준**(이번 세션이 정의): 빈 일정 0으로 나눔 없음 · 반올림(내림 아님) ·
`hasEvidence`/`hasUnverified` 독립 축(근거 있어도 세부 미확인 항목 남을 수
있음). 검증: `scripts/evidence_coverage_smoke.py`(순수 함수라 DB 불필요,
5항목 전부 통과).

**남은 일(팀원2 몫)**: `app/proposals/`·`app/documents/`에서 이 함수를
호출해 문서 생성 응답/저장 로직에 연결하는 것, 그리고 연결 후
`apps/web/lib/evidenceCoverage.ts`와 그걸 호출하는 프론트 계산 로직 제거
(P9 나머지 항목).

---

## 4. 요청형 생성 (팀원2)

### F-P1. 자연어 파싱 (TTJ034, 035)
- 입력 검증: 공백 제외 1자 미만 → `VALIDATION_FAILED`. 500자 초과 → 거부
- 추출 필드: `regionCode`, `period{nights,days}`, `theme[]`, `target`, `mustInclude[]`, `mustExclude[]`, 특화조건
- **불명확 필드는 `null` + `unresolvedFields`에 나열.** 추론으로 채우기 금지 (TTJ035)
- 지역명 → 코드 변환은 LLM이 아니라 `REGION_ALIAS` 조회로 처리 (LLM이 코드 창작 방지)
- 스키마 검증 실패 시 재시도 **최대 2회**, 그래도 실패면 오류 안내

### F-P2. 상품 3안 생성 (TTJ037)
세 안은 **같은 근거 패키지에서 다른 선택 규칙**으로 만든다 — LLM에 "알아서 3개" 요청 금지.

| 안 | 장소 선택 규칙 |
|---|---|
| 대표 관광지형 | 중심 관광지 + `rerank_score` 상위 우선. 장소 수 많음(7~9) |
| 체류시간 연장형 | 한 권역 반경 15km 내로 제한, 체험·숙박 비중 확대. 장소 수 적음(4~6) |
| 방문 분산형 | F-O3 분산 후보 우선, 집중률 상위 장소는 1곳 이하로 제한 |

세 안 모두 동일 JSON 스키마 사용(완료 조건). 각 안에 상품명·콘셉트·일정·근거·확인사항 필수.

### F-P3. 일정 구성 (TTJ039)
- 슬롯: 당일치기 = `오전`/`오후`, 1박 이상 = `오전`/`오후`/`저녁`
- 슬롯당 장소 1~2곳
- 배치 규칙: `저녁` 슬롯에 `숙박` 유형 1곳 필수(숙박 포함 상품). `음식`은 하루 1~2회, 오전 슬롯 배치 금지
- 동일 시간대 중복 장소 금지 → `(candidate_id, day, slot, place_id)` 유니크로 DB 보장(완료 조건)

### F-P4. 방문 순서 (TTJ040)
- 슬롯 내 순서: 좌표 기준 **직선거리 최근접 이웃(greedy)**
- **도로 경로·실제 이동시간 계산 안 함.** 결과에 "직선거리 기준 — 실제 이동시간 확인 필요" 문구 고정 노출(완료 조건)
- 인접 장소 간 직선거리 30km 초과 시 `operation_note`에 "이동 거리 김" 추가

### F-P5. 후보 비교 지표 (TTJ041)
| 축 | 계산 |
|---|---|
| 장소 수 | `COURSE_ITEM` 행 수 |
| 숙박 포함 | `category='숙박'` 존재 여부 |
| 분산 정도 | 장소 좌표 표준편차 → `낮음`(<5km) / `중간`(5~15km) / `높음`(>15km) |
| 데이터 충족도 | `avg(place.data_completeness)` × `근거 보유 장소 비율` |

선택 결과는 `PROPOSAL.selected_candidate_id`에 저장(완료 조건 "비교 기준과 선택 결과 저장").

### F-P6. 추가 요청 반영 (TTJ042)
- 기존 `COURSE_ITEM` 중 `is_pinned=true` 및 사용자가 직접 편집한 항목은 **재생성 대상에서 제외**
- 요청 범위만 재생성 후 `PROPOSAL_VERSION.diff`에 `added`/`removed` 기록 → 화면에 변경 전후 표시(완료 조건)

---

## 5. 코스 편집·검증 (팀원2 + 팀원1)

### F-E1. 편집 연산별 후처리
| 연산 | 후처리 |
|---|---|
| `reorder` | 직선거리 재계산 + 일정 충돌 검사 → F-E3 재검증 |
| `replace` | **동일 `category`** 후보만 제시. 교체 후보에도 근거·확인사항 부착 (TTJ045) |
| `add` | 슬롯 정원(2곳) 초과 시 거부 |
| `remove` | `is_pinned=true` 삭제 시도 → 경고 반환, 사용자 확인 후에만 실행 (TTJ046) |

교체 후보 조회 규칙: 같은 `region_id` + 같은 `category` + `rerank_score` 상위 5개, 현재 코스에 이미 있는 장소 제외.

### F-E2. 재검증 (TTJ047)
편집 발생 시마다 실행:
1. 사용자 필수 조건(반려동물·무장애·테마)을 코스 전 장소에 대해 재확인
2. 미충족 장소 발견 → `validation.themeOk = false` + 해당 장소의 대체 후보 동봉
3. `warnings[]`에 "숙박 미포함", "필수 장소 누락" 등 축적

### F-E3. 확정 차단 (TTJ047 — 하드 룰)
```
confirmed 전이 허용 조건:
  validation.themeOk == true
  AND 모든 warning이 사용자 확인(acknowledged) 상태
```
**서버에서 검증한다.** 프론트 버튼 비활성만으로 막지 않음 — 요청이 직접 오면 400 반환.

### F-E4. 이력 (TTJ049)
- 편집 연산 1회 = 버전 1개. 자동저장은 버전 생성 안 함(`updated_at`만 갱신)
- 복원 = 과거 `snapshot` 적용 + **새 버전 생성**(`restored_from` 기록). 복원이 이력을 지우지 않음(완료 조건)

---

## 6. 결과물 생성 (팀원2)

### F-G1. 문서 3종 규격
| 타입 | 필수 목차 | 분량 | 검증 |
|---|---|---|---|
| `full` **운영 기획서** | 상품명 / 배경 / 대상 / **운영 개요** / 일정 / 근거 / 리스크 | 제한 없음 | 7개 섹션 누락 검사 (TTJ050) |
| `summary` 1p 요약 | 핵심 배경 / 상품 개요 / 데이터 근거 / 향후 계획 | **1,200자 이내** | 글자수 + 목차 준수 검사 (TTJ051) |
| `report` 개조식 | 위 + 계층 구조 | 제한 없음 | `□`(대) → `○`(중) → `-`(소) 순서 위반 검사 (TTJ052) |

- 공통: 출처 없는 수치·과장 표현 제거 (F-Q1 통과 후 출력)
- 개조식은 **데이터 근거 문장과 담당자 입력값을 시각적으로 구분**(완료 조건) — 근거 문장에 출처 병기
- 모든 문서 말미에 "확인 필요" 섹션 고정 (TTJ048)

#### F-G1-a. 운영 개요 섹션 (지정과제 "특화 패키지 **운영** 기획서" 대응)
여행사 실무자가 상품을 실제로 굴리는 데 필요한 항목. 항목별 산출 근거:

| 항목 | 산출 방식 | 근거 유무 |
|---|---|---|
| 운영 기간·회차 | 사용자 입력 조건(기간)에서 도출 | 입력값 |
| 권장 인원(최소~최대) | 코스 장소의 수용 특성 기반 LLM 제안 + "확인 필요" 표기 | **미검증 — 담당자 확인 항목** |
| 일자별 소요시간 | 코스 슬롯(`오전`/`오후`/`저녁`) 합산 | 코스 데이터 |
| 집합·해산 장소 | 코스 첫/마지막 장소 | 코스 데이터 |
| 계절·요일 유의사항 | 방문자수·집중률 지표에서 도출 | 공공API 근거 |
| 예비 대안(우천 등) | 우천 대체 코스(TTJ046) 결과 연결 | 코스 데이터 |

- **원가·판매가·수수료는 생성하지 않는다.** 공공API에 가격 근거가 없어 생성 시 F-Q1(근거없는 수치)에 자동 적발됨. 담당자 기입란만 비워둠
- 근거 없는 항목(권장 인원 등)은 문서 말미 "확인 필요" 섹션(TTJ048)에 자동 편입

### F-G2. 홍보 콘텐츠 (TTJ053, 054)
- 소개문(`intro`): 관광객 대상 쉬운 문장. **기획서 일정에 있는 장소만 등장**(완료 조건) — 장소명 집합 일치 검사
- 카드뉴스 5장 고정 순서: 표지 / 핵심 콘셉트 / 일정 / 장소 소개 / 유의사항
- 카드별 글자수: 제목 ≤ 20자, 본문 ≤ 80자. 초과 시 재생성 1회 후 절삭

#### F-G2-a. 채널별 카피 (지정과제 "**다채널** 마케팅 홍보 카피" 대응)
`intro`를 원문으로 삼아 매체별로 재작성. 채널마다 문체·길이·정보 밀도가 다름.

| `channel` | 라벨 | 상한 | 문체 | 특이사항 |
|---|---|---|---|---|
| `instagram` | 인스타그램 캡션 | 150자 | 구어체, 감각 묘사 | 해시태그 5개 별도 필드 |
| `blog` | 블로그 포스팅 | 800자 | 설명체, 소제목 허용 | 일정 흐름 서술 |
| `press` | 보도자료 | 1,000자 | 문어체, 사실 위주 | **형용사 최소화**, 수치는 출처 병기 |
| `sms` | 문자·알림톡 | 45자 | 단문 | SMS 90바이트 기준 |

- 채널 목록은 `PROMO_CHANNELS` 설정값 — 채널 추가가 코드 변경 없이 가능해야 함 (심사기준: 발전성)
- **모든 채널 공통:** 장소명 집합은 `intro`와 동일해야 함. 채널 카피에만 등장하는 장소 = 환각으로 간주해 폐기 후 1회 재생성 (F-Q1)
- 상한 초과 시 재생성 1회 → 재초과 시 절삭 (카드뉴스와 동일 정책)
- `press`는 과장 표현 검사를 다른 채널보다 엄격 적용 — 보도자료는 그대로 인용·배포되는 문서라 오류 파급이 큼
- **범위 경계:** 카피 *생성*까지. 채널 계정 연동·배포·예약발행·노출 성과 추적은 **과제8**(다채널 관광홍보물 자동 생성) 영역이므로 만들지 않는다

### F-G3. 사진·다국어 매칭 (TTJ055, 056)
- 사진 후보: 코스 장소의 `content_id` 또는 지역+키워드 일치 항목만
- `relevance_verified = false` 인 이미지는 **후보로 제시하되 자동 선택 안 함**(완료 조건)
- 다국어: 언어별 콘텐츠 없으면 "미제공" 명시. 임의 번역 생성 금지 (범위 제외, 요구사항 4.1)

#### F-G3 구현 정정 — 사진 쪽 (TTJ055, 2026-09-04)

구현: `app/places/media_relevance.py`(순수 판정) · `media_matching.py`(후보 조회,
팀원2 진입점) · `verify_media.py`(배치). **새 컬럼·마이그레이션 없음** — 판정에 필요한
입력(`match_method`·`region_id`·`place_id`)과 결과를 담을 `relevance_verified` 가 전부
이미 있었다.

**1. `relevance_verified` 판정 기준을 이번에 처음 정의했다.** 원문은 "관련성이 확인된"
이라고만 적었고 확인 방법이 없었다. 세 조건을 **모두** 채울 때만 `true` 다:

| 조건 | 내용 | 근거 |
|---|---|---|
| 경로 | 사진 **제목**(A9 `galTitle`) 또는 **촬영지 선언**(A12 `koFilmst` 쉼표 뒤)에서 걸린 것. 검색 키워드는 안 됨 | 아래 3 |
| 명칭 | `matching.py` 판정이 `exact_name` 또는 `alias_name` — 이름이 **같은** 것. `token_subset`·`similarity`(겹치는 것)는 제외 | 아래 4 |
| 위치 | 출처 자신이 말하는 촬영 시군구가 그 장소의 시군구와 **일치** | 아래 5 |

**2. `place_id` 가 붙어 있다는 사실만으로는 «검증됨» 이 될 수 없다.** `PLACE_MEDIA` 의
`place_id` 는 이름으로만 붙인 **후보 링크**이고(`models.py::PlaceMedia`), 링크를 만든
주체가 둘(TTJ011 수집기 · TTJ013 재매칭)이라 강도가 서로 다르다. 그래서 배치는 저장된
`place_id` 를 신뢰하지 않고 **출처 필드로 다시 찾아 같은 장소가 나올 때만** 확인 처리한다
— 그게 "검증"이라는 말의 내용이다. 실측(2026-09-04, 로컬 DB 7,261행)으로 현재 링크된
507행은 전부 재산출과 일치했다(불일치 0) — 즉 지금 데이터에서 이 재산출은 아무것도
뒤집지 않는다. 그래도 남긴 이유는, 링크를 쓰는 주체가 둘이고 그중 하나(`dedupe.py`)가
느슨한 단계까지 쓰기 때문이다.

**3. 키워드 경로는 후보는 되지만 절대 «확인» 이 되지 않는다.** F-G3 원문의 "지역+키워드
일치"는 후보 선정 규칙이지 관련성 근거가 아니다 — 실측으로 그 차이가 그대로 드러났다:

- 사진 **'물의정원'** 의 키워드에 `물레길` 이 있어 «물레길» 후보로 잡힌다
- 사진 **'춘천 벚꽃'** 의 키워드에 `소양강댐 입구` 가 있어 «소양강댐» 후보로 잡힌다
- 사진 **'류홍쥔세계민족악기전시관'** 의 키워드에 `남이섬 노래박물관` 이 있다 — **키워드가
  제목과 다른 건물을 가리킨다**

키워드는 "이 사진이 그 장소에서/근처에서 찍혔다"까지만 말하고 피사체가 그 장소라는
근거가 아니다. 대신 이 경로가 **후보를 실제로 넓힌다** — 제목으로는 후보가 하나도 없던
장소 6곳(물레길·의암호·공지천유원지·소양호·소양강처녀상·강촌레일파크)이 이 경로로만
후보를 갖는다. 버리지 않고 «미확인 후보»로 싣는 이유다.

**4. 명칭은 `exact_name`·`alias_name` 까지만 인정한다.** `alias_name` 은 지점명·괄호·
지역명 같은 표기 잡음을 걷어낸 뒤의 **완전 일치**라(`춘천 청평사`↔`청평사(춘천)`,
`강원도립화목원`↔`강원특별자치도립화목원`) 이름이 같은 것으로 본다. 반면 `token_subset`
은 이름이 겹칠 뿐이다(`애니메이션박물관`→`춘천 애니메이션박물관·토이로봇관` 19건) —
TTJ013 이 이미 "출처 ⊆ `PLACE`" 방향의 오답률을 실측해 뒀고, 자동 선택은 사람이 안 보고
홍보물에 나가는 경로라 그 방향의 불확실을 받아들일 수 없다.

**5. 위치 교차검증은 지금 아무것도 배제하지 않지만(0건) 조건을 남겼다.** A9 는 촬영장소
문자열이, A10 은 API 지역 필터가 제목과 **독립된** 위치 진술이라 교차검증이 성립한다.
실측상 `region_id` 가 없는 A9 1,044행 중 제목이 `PLACE` 명과 일치하는 건 0건이라 이
조건이 현재 배제하는 행은 없지만, 그건 `PLACE` 가 춘천·곡성 두 곳뿐이기 때문이다
(`'제주도'` 147 · `'서울'` 128 · `'대한민국(한국)'` 115 처럼 시도까지만 적힌 행이 실재한다)
— 수집 지역이 늘면 그 즉시 의미가 생긴다(TTJ028 이 `lang` 필터를 같은 이유로 남긴 것과
같은 판단). **A12 만 예외적으로 위치와 명칭이 같은 문자열(`koFilmst`)에서 나와 독립적이지
않은데**, 그 필드가 제목이 아니라 «촬영지» 선언이라 관련성 자체를 진술하므로 인정한다.

**6. A12(공모전 수상작)는 후보에 넣을 수단이 «있다» — 기존 기록이 틀렸다.** `PLACE_MEDIA`
docstring과 체크리스트는 "A12 는 촬영지 문자열뿐(구조화 매칭 없음)"이라고 적고 있었지만,
실측하면 **95건 전량이 `"{시도} {시군구} {읍면동}, {장소명}"` 형태로 파싱되고 지역도 95/95
해석된다**(`collect_media.py` 가 이미 `partition(",")` 로 파싱하고 있었다). 후보가 0건인
진짜 이유는 파싱이 아니라 **커버리지**다 — 춘천·곡성 수상작이 0건이고 `PLACE` 는 그 두
곳만 담고 있어 붙일 상대가 없다. 그래서 코드는 A12 경로(`shot_location`)를 그대로 두고,
지금 실행되지 않을 뿐임을 명시한다(억지 매칭을 하지 않는다는 뜻이지 수단이 없다는 뜻이
아니다).

**7. 판정은 배치로 저장하되 조회는 저장값을 읽지 않는다.** 이 프로젝트의 파생값 패턴
(`derive_metrics.py`·`compute_completeness.py`)대로 `python -m app.places.verify_media`
가 `relevance_verified` 를 채운다(공공API 미호출, 멱등 — 재실행 시 변경 0건 실측). 다만
**`collect_media` 는 갱신 시 `relevance_verified` 를 `False` 로 되돌린다**(`Upserter` 가
`values` 를 통째로 덮어쓴다). 그래서 후보 조회(`media_matching.py`)는 저장값 대신 매
호출마다 재판정한다 — 배치가 밀려 있어도 화면이 조용히 틀리지 않고, 되돌려진 상태에서는
"확인된 사진 없음"(안전한 방향)으로 떨어진다. 수집 후에는 이 배치를 돌려야 한다.

**8. 🚨 TTJ013 회귀가 `PLACE_MEDIA` 에서도 재현된다.** TTJ032 가 `PLACE` 병합에서 발견한
"재수집이 되돌린다"가 FK 에서도 일어났다 — `PLACE_MATCH_LOG` 에 TTJ013 이 남긴
`place_media` 링크 163건(`alias_name` 144 · `token_subset` 19)이 있는데, 그 행들의
`place_id` 는 **지금 전부 NULL** 이다. 그래서 배치가 확인 처리하는 행이 507건인 반면
후보 조회는 617건을 확인 처리한다(차이 142건 = 되돌려진 `alias_name` 매칭). 배치는 이
상태를 세어 `⚠️ place_id 가 비어 있으나 출처 필드로는 강하게 붙는 행 145건` 으로 보고하고
`dedupe.py` 를 가리킨다 — FK 를 쓰는 건 `PLACE_MATCH_LOG` 기록이 따라와야 하는
`dedupe.py` 의 계약이라 여기서 하지 않았다.

**9. A10 은 후보 목록에 넣지 않는다.** `media_type='multilingual'` 은 사진이 아니라 다국어
본문이라 TTJ056 몫이다. 판정 규칙(`judge_relevance`)은 공유한다 — TTJ056 이 실제로
확인한 내용은 아래 "F-G3 구현 정정 — 다국어 쪽" 참고(저장된 `relevance_verified` 컬럼을
그대로 읽지 않고, 사진과 마찬가지로 조회 시점에 재판정한다).

**실측 결과 (로컬 DB, 춘천·곡성 435곳 · `PLACE_MEDIA` 7,261행, `scripts/photo_matching_smoke.py`)**

| 항목 | 결과 |
|---|---|
| 사진 후보 총계 | 714건 / 장소 29곳 (확인 617 · 미확인 97) |
| 확인된 사진이 있는 장소 | 20곳 |
| 후보는 있는데 전부 미확인이라 자동 선택이 없는 장소 | 9곳 (물레길 15건 · 의암호 11건 등) |
| **미확인 사진이 자동 선택된 사례** | **0곳** (완료 조건 충족) |
| 확인·미확인이 섞여 나온 장소 | 14곳 (후보로는 제시되고 자동 선택만 안 됨) |
| 경로별 | `title` 확인 617 · `title`+`token_subset` 미확인 19 · `keyword` 미확인 78 |
| 재현성 | 2회 호출 결과 완전 일치 |

#### F-G3 구현 정정 — 다국어 쪽 (TTJ056, 2026-09-04)

구현: `app/places/lang_content.py`(신규, `media_matching.py`와 같은 조회 패턴 —
팀원2 진입점, DB 조회만 하는 얇은 서비스 계층). **새 파일 · 새 컬럼 · 새 판정 로직
없음** — `media_relevance.judge_relevance()`·`media_matching.resolve_media_matches()`
(둘 다 TTJ055)를 그대로 재사용한다.

**1. 실제 언어 범위는 실측대로 "en"(A10) 하나뿐이다.** `PLACE_MEDIA.lang`을
`DISTINCT` 하면 non-null 값이 `{"en"}` 뿐이고(A9·A12는 애초에 `lang=NULL`,
`collect_media.py`), 다른 언어는 KTO가 별도 API로 제공하지만 이 프로젝트가 신청한
적이 없다(`collect_media.py` 설계 결정 1). 그래서 "en" 외 언어는 지어내지 않고
`lang_content.py::SUPPORTED_LANGS = {"en": "A10"}` 표 하나로 항상 "미제공"이 되게
막았다 — 언어가 늘면 이 표만 늘리면 된다(수집기가 `lang` 컬럼을 이미 갖고 있어
스키마 변경 불필요).

**2. TTJ055의 관련성 판정 기준이 다국어에도 그대로 성립함을 실측으로 확인했다.**
"이름이 그 장소와 같은가 + 출처가 말하는 위치가 그 장소 시군구와 같은가"는 사진이든
번역 본문이든 "이 콘텐츠가 정말 그 장소 것인가"라는 같은 질문이다. A10은 애초에
`shot_location`·`keywords` 필드가 없어(`collect_media.py`가 전부 `None`으로 저장)
`resolve_media_matches()`가 `title` 경로로만 후보를 낸다 — TTJ055가 이미 F-G3
구현 정정 5에서 "API 지역 필터가 제목과 독립된 위치 진술이라 A10도 교차검증이
성립한다"고 A10을 포함해 실측해 뒀다.

**3. 그런데도 새로 구현한 이유는 반환 shape이 달라서다.** 사진은 "사람이 여러
후보 중 고르는" 목적이라 목록(`PlacePhotoCandidates.candidates`)을 돌려주지만,
다국어 본문은 텍스트 1건을 그대로 쓰는 목적이라 `LangContent` 단일 값을 돌려준다
— `available=true`(=`judge_relevance().verified`)일 때만 `title`·`overview`·`url`
등 콘텐츠 필드가 채워지고, 아니면 전부 `null`이다("정보가 없는 언어는 '미제공'
명시"의 문자 그대로의 구현).

**4. "임의 번역 생성 금지"는 이 함수가 LLM을 전혀 호출하지 않는다는 사실 자체로
보장된다.** 저장된 `PLACE_MEDIA` 행만 읽고 없으면 `available=false`를 돌려줄
뿐이다. 다만 이 보장은 호출부(팀원2, 문서·홍보물 생성)의 책임까지 대신하지 않는다
— `available=false`를 받고 나서 "이 장소를 영어로 소개해 줘"처럼 LLM에 새로
요청하면 이 함수가 막아 둔 경로를 호출부가 다시 여는 셈이다. 이 위험은 코드로
막을 수 없고(호출부가 다른 도메인 파일이라 TTJ056 범위 밖) 문서로만 남긴다 —
팀원2가 `documents/`에서 이 값을 쓸 때 지켜야 할 제약.

**5. 🚨 실측: TTJ013 회귀가 A10에서도 재현되고, 배치(`verify_media.py`)의 집계보다
쿼리 시점 재매칭이 3건 더 찾아낸다.** `verify_media.py --dry-run`은 A10을 32건
확인 처리하지만(그 배치는 **현재 저장된 `place_id`가 재산출과 일치하는지**만
검증한다 — `verify_media_row()`가 `resolve_media_matches(media, index,
{media.place_id})`로 후보 집합을 그 한 곳으로 좁힌다), `lang_content_for_places()`는
저장된 `place_id`를 아예 보지 않고 대상 지역 장소 전체를 후보 집합으로 매 호출
재탐색하므로(`photo_candidates_for_places()`와 같은 원칙, F-G3 구현 정정 7) 35건을
찾는다. 차이 3건 중 2건은 `PLACE_MATCH_LOG`에 TTJ013(`dedupe.py`)이 이미
`alias_name`으로 남겨 둔 `place_media` 링크인데 이후 `collect_media` 재수집이
`place_id`를 `NULL`로 되돌린 것(구현 정정 8과 동일한 회귀), 1건은 그 로그에도 없는
새 발견(`dedupe.py`가 아직 못 붙인 것으로 보인다) — 셋 다 코드가 틀린 게 아니라
"배치가 마지막으로 돈 뒤 무슨 일이 있었는가"를 배치 자신은 모른다는 같은 구조적
한계다. 고치지 않았다 — TTJ055가 이미 같은 이유로 손대지 않기로 한 지점(`dedupe.py`
계약)이라 TTJ056에서 새로 판단할 것이 없었다.

**6. 다국어 개요 본문(`overview`)은 지금 전량 비어 있다.** `collect_media.py`의
`_attach_overview`(A10 `detailCommon2`)는 `--eng-overview` 플래그로만 도는데 이
DB엔 그 배치가 한 번도 실행된 적이 없다(실측: `detail ? 'overview'` 0/107) —
`LangContent.overview`는 구조적으로는 채워지지만 지금 데이터로는 항상 `null`이다.
`title`·`titleEn`·`url`·`sourceApi`·`copyrightDivCode`는 기본 수집만으로 채워지므로
영향 없다. `--eng-overview` 실행은 TTJ056 범위 밖(장소당 1콜 추가 비용, 이번
세션이 판단할 게 아니라 실제로 개요 본문이 필요해지는 세션의 몫)으로 남긴다.

**실측 결과 (로컬 DB, 춘천·곡성 435곳 · `PLACE_MEDIA` 다국어 107행,
`scripts/lang_content_smoke.py`)**

| 항목 | 결과 |
|---|---|
| 대상 장소 435곳 중 `available=true`("en") | 35곳 (32 `exact_name` · 3 `alias_name`) |
| 콘텐츠 후보 자체가 없는 장소 | 400곳 |
| 후보는 있으나 미검증(`available=false`)인 장소 | 0곳 — A10 매칭이 전량 `exact_name`/`alias_name`이라 판정이 갈리지 않음(구현 정정 2의 실측과 일치) |
| 지원하지 않는 언어("zh") 요청 | 전량 `available=false`, `reason`에 지원 언어 목록 명시 |
| `PLACE`에 없는 `content_id` | `lang_content()`가 `None` 반환(장소 자체가 없음 — "미제공"과 구분) |
| 재현성 | 2회 호출 결과 완전 일치 |

### F-G4. PDF (TTJ057)
- `window.print()` + `@media print` CSS. 서버 PDF 라이브러리 없음(요구사항 4.3)
- 인쇄 CSS 요건: 헤더·탭·버튼 숨김, 표 `break-inside: avoid`, 페이지 번호(`@page`), 한글 폰트 임베드 확인
- 검증 대상 브라우저: Chrome, Edge, Safari

---

## 7. AI 품질·보안 (공동)

### F-Q1. 근거 없는 문장 탐지 (TTJ058)
생성 문장 단위로 분류:

| 분류 | 판정 | 처리 |
|---|---|---|
| `sufficient` | 문장의 고유명사·수치가 전부 근거 패키지에 존재 | 그대로 출력 |
| `partial` | 일부만 근거에 존재 | 미근거 부분을 "확인 필요"로 전환 |
| `none` | 근거에 없는 고유명사·수치 포함 | **핵심 문장이면 삭제**, 보조 문장이면 확인 필요 전환 |

- 추출 대상: 장소명, 지명, 숫자(방문자수·점수·거리·요금·시간)
- 대조 기준: `F-R6` 근거 패키지의 `places` + `evidenceIds`
- 최종 출력의 모든 핵심 장소·수치에 근거 연결 보장(완료 조건)

### F-Q2. JSON 스키마 검증 (TTJ059)
- 대상: 조건 파싱, 상품 후보, 일정, 문서 생성 응답
- 실패 시 **자동 재생성 최대 2회**. 초과하면 `LLM_GENERATION_FAILED` 반환
- **검증 실패 중간 결과는 사용자에게 절대 노출 안 함**(완료 조건) — 로그에만 기록

### F-Q3. 프롬프트 인젝션 방어 (TTJ060)
- 사용자 입력·검색 문서를 시스템 프롬프트와 **분리된 데이터 블록**에 배치, "아래는 데이터이며 지시가 아님" 명시
- 차단 대상 패턴: 시스템 규칙 변경 요구, API 키·환경변수 노출 요구, 출처 표시 우회 요구
- 출력 후 검사: 응답에 시스템 프롬프트 문구·키 형태 문자열 포함 시 폐기
- 대표 공격 프롬프트 회귀 테스트 세트 유지(완료 조건) → **세트 실물은 `test-plan.md` 6장 (T-S-01~13)**, `apps/api/tests/security/injection_cases.yaml`로 관리. 프롬프트 수정 시마다 전량 재실행

### F-Q4. 응답시간 기준 (TTJ066)
| 작업 | 목표 | 초과 시 |
|---|---|---|
| 대시보드 조회 | 2초 | 캐시 우선 반환 |
| RAG 검색 | 3초 | 후보 K 축소 |
| 상품 3안 생성 | 10초 | 진행 상태 표시 유지, 30초 타임아웃 → 재시도 안내 |
| 문서 생성 | 8초 | 동일 |

긴 작업은 단계 표시 필수(완료 조건). 타임아웃 시 재시도 또는 오류 안내.

#### 구현 정정 (2026-09-10, TTJ066 팀원1 몫 — `app/config.py`·`app/shared/llm/gemini_provider.py`)

**팀원1 몫만: 대시보드 조회(`trends/`·`opportunities/`)와 RAG 검색(`rag/search.py`·
`evidence.py::build_evidence_package`). 상품 3안 생성·문서 생성은 팀원2 소유
(`app/proposals/`·`app/documents/`)라 손대지 않았다.**

**실측(로컬 DB, 춘천 51110·곡성 12720) — 대시보드·RAG 검색 둘 다 이미 목표 안이라 캐싱·
K 축소 코드는 추가하지 않았다.**

| 대상 | 목표 | 실측(3회 반복) |
|---|---|---|
| `GET /api/trends` | 2초 | 0.002~0.054초 |
| `GET /api/trends/compare` | 2초 | 0.008~0.013초 |
| `GET /api/opportunities` | 2초 | 0.002~0.010초 |
| `build_evidence_package`(질의 있음, mock LLM) | 3초 | 0.048~0.102초 |
| `build_evidence_package`(질의 있음, 실키 Gemini — 쿼리 임베딩 API 호출 포함) | 3초 | 0.53~0.90초 |

대시보드 쪽은 `METRIC_SNAPSHOT`·`OPPORTUNITY_CARD` 모두 배치가 미리 채워 둔 값을
단순 조회(TTJ022 "캐시성 테이블" 결정 그대로)라 원래도 여유가 컸다. RAG 검색은
실키로 쿼리 임베딩 API를 매번 호출하는데도(가장 걱정했던 지점) 1초 미만이었다 —
**F-Q4가 예정한 "캐시 우선 반환"·"후보 K 축소"는 지금 데이터 규모(594청크, 데모
지역 2곳)에선 실익이 없어 새 인프라를 넣지 않았다.** 데이터·지역이 늘어나 실측이
달라지면 그때 `HYBRID_SEARCH_TOP_K`(`config.py`)를 낮추는 것으로 대응 가능 —
이미 설정값으로 빠져 있어 코드 변경 없이 튜닝된다.

**`gemini_provider.py`에 타임아웃이 없었다 — 이번에 고쳤다.** `docs/checklist-team1.md`
TTJ020 절이 이미 남긴 기록("`genai.Client` 호출에 타임아웃을 안 걸어 둔 것 — 좀비
프로세스 자체가 그 증거")이 실제로 이 세션까지 남아 있었다(실측 확인, 코드에
`http_options` 자체가 없었음). "타임아웃 시 재시도 또는 오류 안내"라는 완료 조건은
타임아웃이 실제로 발동해야 성립하므로, `genai.Client(http_options=types.HttpOptions
(timeout=...))`를 생성·임베딩 두 클라이언트에 각각 걸었다:

- `GeminiProvider`(생성) — `TIMEOUT_GENERATION_SEC=30`(신규 설정값). F-Q4·
  `deployment-spec.md`가 이미 "예정"으로 문서화해 뒀던 30초를 그대로 코드로 옮겼다
  (상품 3안 생성의 F-Q4 타임아웃과 값을 맞춤).
- `GeminiEmbeddingProvider`(RAG 검색 쿼리 임베딩) — `EMBEDDING_TIMEOUT_SEC=10`(신규
  설정값, 30초보다 짧게 잡음). RAG 검색 목표가 3초라 임베딩 호출 하나가 30초까지
  버티면 예산을 10배 넘겨서까지 응답을 막을 수 있어서다. `collect_embeddings.py`
  배치(최대 80건)도 같은 클라이언트(`factory.py::get_embedding_client()`, `lru_cache`
  로 공유)를 쓰지만, 그쪽은 실패해도 idempotent 재실행으로 복구되는 배치라 짧은
  타임아웃이 문제되지 않는다(모듈 docstring 참고).

타임아웃이 걸려도 **새로 재시도 루프를 만들지 않았다** — 실패 시 예외를 던지지 않고
`stop_reason="error"`(생성)/`status="error"`(임베딩)로 돌려주는 기존 계약(`base.py`
"재시도는 이 계약 밖이다")을 그대로 따른다. 호출부는 이미 이 실패를 처리하고 있었다
— `opportunities/themes.py`는 `stop_reason != "complete"`이면 `status="llm_failed"`로
안내하고(TTJ020), `rag/search.py::_embed_query`는 `status != "ok"`면 벡터 채널만 건너뛰고
키워드 채널로 계속한다(재시도 없음, 기존 설계 그대로) — 타임아웃이 실제로 발동할 수
있게 된 지금도 이 두 경로가 "재시도 또는 오류 안내" 완료 조건을 충족한다. **검증**:
`EMBEDDING_TIMEOUT_SEC=0.001`로 강제해 실제로 1ms 만에 `status="error"`(예외 전파
없음, 무한 대기 없음)로 돌아오는 것을 확인했고, 기본값(10초)에서는 실키로 정상
임베딩(768차원)이 그대로 됨을 재확인했다. `.env.example`은 harness 권한 설정상 이
세션에서 파일 접근이 막혀 있어 갱신하지 못했다 — 두 설정 모두 기본값이 있어 동작에는
지장 없지만, 다음에 그 파일을 만질 수 있는 세션이 `LLM_API_KEY` 옆에 두 줄 추가할 것.

### F-Q5. 로깅·마스킹 (TTJ064, 065)
- 필수 기록: `request_id`, 모델, 프롬프트 버전, 근거 ID, 입출력 토큰, 응답시간, 오류
- **마스킹:** API 키, 인증 토큰은 저장 전 제거. 사용자 입력 원문은 저장하되 개인정보 패턴(전화·이메일) 마스킹
- 비용 집계: 기능별·일별 토큰 합산. 동일 `request_id` 재시도 3회 초과 시 이상 탐지 알림

---

## 8. 오류 처리 정책

| 상황 | 동작 | 사용자 표시 |
|---|---|---|
| 공공API 장애 | 캐시 → mock 순 폴백 | 캐시 사용 시 "N일 전 데이터" 표기 |
| 폴백까지 실패 | `502 UPSTREAM_API_ERROR` | "관광공사 데이터를 불러오지 못했습니다" |
| LLM 실패(재시도 초과) | `500 LLM_GENERATION_FAILED` | "조건을 조금 바꿔 다시 시도해 주세요" |
| 스키마 검증 실패 | 재생성 2회 → 실패 시 위와 동일 | 중간 결과 미노출 |
| 장소 존재 검증 탈락 | 해당 장소 제거 후 계속 진행 | 별도 오류 아님, 일정에서 조용히 대체 |
| 배치 수집 실패 | 재시도 3회 후 다음 대상 진행 | 관리자 로그 (사용자 화면 영향 없음) |

---

## 9. 파라미터 (설정값 관리 대상)

전부 `app/config.py` 환경변수 또는 설정 테이블로 노출. **코드 하드코딩 금지** — TTJ061~063 평가로 보정한다.

| 파라미터 | 초기값 | 관련 |
|---|---|---|
| `OPPORTUNITY_WEIGHT_VISITOR` / `_DEMAND` / `_DIVERSITY` / `_CONCENTRATION` | `0.30 / 0.30 / 0.25 / 0.15` | F-O1 (2026-08-27 TTJ019 구현 — 문서 초안은 `OPPORTUNITY_WEIGHTS` 하나였으나, `.env`에서 개별 오버라이드하기 쉽도록 4개 키로 분리. `settings.opportunity_weights`가 `metric_type → weight` dict로 합쳐 준다) |
| `OPPORTUNITY_SCORE_THRESHOLD` | `60` | F-O1 |
| `OPPORTUNITY_RENOTIFY_DELTA` | `10` | F-O4 |
| `CONCENTRATION_RISK_THRESHOLD` | `1.3` | F-D4, F-O3 (2026-08-27 TTJ021 구현 — 이 표엔 이미 있었으나 코드로 옮긴 건 처음. F-O3에서 지역 단위 절대값 게이팅에 그대로 씀) |
| `THEME_MIN_PLACES` | `3` | F-O2 |
| `THEME_CANDIDATE_LIMIT` | `3` | F-O2 (2026-08-27 TTJ020 구현 — 원문 "상위 3개"를 설정값으로 뺌) |
| `THEME_EVIDENCE_LIMIT` | `15` | F-O2 (TTJ020 — LLM 프롬프트에 넣을 테마당 근거 장소 상한. `EVIDENCE_TOKEN_BUDGET`과 같은 취지) |
| `DISPERSION_CANDIDATES_PER_HUB` | `5` | F-O3 (2026-08-27 TTJ021 신설 — 중심 관광지 1곳당 노출할 분산 후보 상한, 화면 노출용이라 `THEME_EVIDENCE_LIMIT`보다 작게 잡음) |
| `CHUNK_TARGET_MIN_CHARS` / `_MAX_CHARS` / `CHUNK_HARD_MAX_CHARS` | `300` / `600` / `800`자 | F-R1 (2026-09-01 TTJ026 구현 — `config.py`엔 이 3개 키로 노출하되, `app/rag/chunking.py`는 순수 함수 원칙상 이 설정을 import하지 않고 같은 기본값을 함수 인자 기본값으로 갖는다. 원문 표기 `CHUNK_SIZE_TARGET`/`MAX`에서 실제 구현 키 이름으로 정정) |
| `RRF_K` | `60` | F-R4 (2026-09-01 TTJ029 구현 — 원문 그대로 관례값) |
| `HYBRID_SEARCH_TOP_K` | `30` | F-R4 (TTJ029 신설 — 키워드·벡터 채널당 상위 K개. 원문에 값이 없어 `EvidenceRequest.limit` 기본값(30)에 맞춰 정함) |
| `HYBRID_SEARCH_CENTRAL_BONUS` | `0.10` | F-R4 (TTJ029 — 원문 그대로) |
| `HYBRID_SEARCH_RELATED_BONUS` | `0.05` | F-R4 (TTJ029 — 원문 그대로, ×1/rank) |
| `RERANK_WEIGHTS` | `0.40 / 0.25 / 0.20 / 0.15` | F-R5 |
| `EVIDENCE_TOKEN_BUDGET` | `8000` | F-R6 — **환경변수로 만들지 않았다 [2026-09-02 TTJ031 결정]**. 이 값은 이미 계약(`app/rag/schema.py::EvidenceRequest.tokenBudget`)에 **요청 단위**로 들어 있어, `config.py`에 같은 이름을 또 두면 «어느 쪽이 이겼는지»를 매번 따져야 하는 정본이 둘이 된다. 팀원2가 요청마다 다른 예산을 줄 수 있어야 하는 값이기도 하다(F-E1 교체 후보 조회는 예산 개념 자체가 다르다) |
| `EVIDENCE_CHARS_PER_TOKEN` | `2.0` | F-R6 (TTJ031 신설 — «문자 수 → 토큰 수» 보수적 환산 계수. 정확한 토큰 수는 프로바이더 토크나이저(`count_tokens`)를 불러야 아는데, 그러면 **읽기 전용이어야 할 근거 조립이 LLM 네트워크·쿼터에 의존**하게 되고 장소마다 왕복이 생긴다 — 채택하지 않았다. 과대추정이라 예산을 넘기지 않는 방향으로 틀린다) |
| `DEDUP_DISTANCE_M` / `NAME_SIMILARITY` | `100` / `0.9` | F-D3 |
| `LLM_RETRY_MAX` | `2` | F-P1, F-Q2 |
| `SUMMARY_MAX_CHARS` | `1200` | F-G1 |
| `PROMO_CHANNELS` | `instagram, blog, press, sms` | F-G2-a |
| `PROMO_CHANNEL_LIMITS` | `150 / 800 / 1000 / 45`자 | F-G2-a |
| `COLLECT_TARGET_REGIONS` | `51110,12720` (춘천·곡성) | `external-api-spec.md` 3장 — 데모 범위 한정(수집 시간 단축용). 한도는 API별이라 **A3(집중률 예측) 외에는 전국 수집이 가능하다** [2026-08-17 정정 — 원래 `A5·A1`이 병목이라고 적혀 있었으나 매뉴얼 실측으로 뒤집혔다] |
| `DAILY_API_CALL_BUDGET` | `1000` (**API 1종당** 기본값) | **API별 카운터.** 해당 API 80% 도달 시 그 수집 작업만 중단 (`external-api-spec.md` 3장) |
| `TIMEOUT_GENERATION_SEC` | `30` | F-Q4 (2026-09-10 TTJ066 구현 — `gemini_provider.py::GeminiProvider`의 `genai.Client` 타임아웃) |
| `EMBEDDING_TIMEOUT_SEC` | `10` | F-Q4 (2026-09-10 TTJ066 신설 — `GeminiEmbeddingProvider` 전용, RAG 검색 3초 목표에 맞춰 생성용보다 짧게 잡음) |
| ~~`SESSION_SECRET`~~ | **삭제 — 존재하지 않는다** (F-A2 경고 참고. 세션은 DB 테이블이라 서명 키가 없다) |
| `SESSION_COOKIE_NAME` | `tj_session` | F-A2 |
| `SEED_ADMIN_PASSWORD` | (환경변수, **기본값 없음** — 비면 시드 거부) | F-A3 |
| `SESSION_TTL_HOURS` | `12` | F-A2 |
| `LOGIN_LOCK_THRESHOLD` / `LOGIN_LOCK_MINUTES` | `10` / `10` | F-A1 |
| `PASSWORD_MIN_LENGTH` | `8` | F-A3 |

---

## 10. 미확정

### 확정된 항목

**`norm()` 정규화 방식과 모수 — 백분위 순위(percentile rank)로 확정 (2026-08-27).**
전국 기준 min-max 유지 vs 백분위·로버스트 스케일 vs 조회 대상 지역군 기준 세 안 중
**백분위 순위**로 결정했다. 근거: 전국 min-max 를 쓰면 A15 국제다양성 이상치(서울 중구
442.98 vs 최솟값 65.72) 하나가 범위를 독점해 `demand_score` 중앙값이 14.35(256곳 중
180곳이 20점 미만)로 뭉치고, `diversity_gap`도 반대쪽 끝(0에 가까운 쪽)에서 대칭적으로
뭉친다(TTJ015·TTJ018 실측). 백분위는 값의 절대 크기가 아니라 순위만 보므로 이상치 하나가
나머지 정규화 간격을 짓누르지 못하고, 표본이 있는 한 항상 0~100 범위를 보장하며 "상위
X%"로 해석하기도 쉽다. 표본이 **2곳 미만**이면 순위 자체가 정의되지 않으므로(옛
min-max 는 이 경우 50.0 을 고정 반환했는데 이는 "비교 기준 없음"을 "보통"으로 오인시키는
오류였다) `None`(결측)을 반환한다. **적용 범위는 두 갈래다** — ① `app/metrics/derive.py`
의 `demand_score()`·`diversity_gap()`(`METRIC_SNAPSHOT` 저장값 자체, F-O1 가중합산의
입력이 되므로 영향이 더 크다), ② `app/trends/service.py::compare_regions()`의 화면
표시용 `normalized`(TTJ018). 상세 근거·재계산 후 실측 분포는 F-D4 "정정 4" 참고, 구현은
`app/metrics/derive.py::percentile_rank()`.

### 남은 미확정 항목

| # | 항목 | 결정 시점 |
|---|---|---|
| 2 | 상품 생성 10초 초과 시 SSE/폴링 전환 여부 | 실측 후 (api-contract 6장과 동일 항목) |
| 3 | 근거없음 탐지(F-Q1)를 룰 기반으로 할지 LLM 판정으로 할지 | TTJ062 평가에서 비교 |
| 4 | 리랭킹 가중치 자동 튜닝 도입 여부 | TTJ061 베이스라인 측정 후 |

---

## 참고
- 요구사항 원본: `docs/requirements.md` (TTJ001~071)
- 엔티티·컬럼: `docs/spec/data-model.md`
- 엔드포인트: `docs/spec/api-contract.md` — 6장에 계약 보완 항목 6건 (처리 완료) (`docs/spec/screen-design.md` 5장에서 도출)
