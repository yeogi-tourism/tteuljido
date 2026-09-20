# API 명세서 (대부분 구현 전 — 규격 정렬용)

> 이 문서는 팀원1(데이터·RAG·선제형 축)·팀원2(생성형AI·요청형·문서화 축)가 각자 개발 시작 전에 맞춰야 할 **공통 계약**이다.
> 두 사람의 분담은 프론트/백엔드가 아니라 **도메인** 기준이다 — 각자 자기 도메인의 화면과 서버를 모두 만든다 (`requirements.md` 2장).
>
> **⚠️ 이 문서의 일부 절은 구현보다 낡았다** [2026-09-19 갱신]. `app/proposals/` ·
> `app/documents/` 라우터는 구현돼 있다(생성·조회·편집·이력·복원·문서·홍보물). 실제 응답 shape의
> 정본은 서버의 `/api/openapi.json`(local 환경에서만 노출 — demo는 비공개)이며,
> **3장(`/document`·`/promo`)은 2026-09-19에 실제 응답으로 다시 썼다.** 2장 나머지의 응답 예시는
> 일부 초기 설계 그대로다(정정 예정). 진행 상태는 `checklist-team1.md` 0장 · `checklist-team2.md` 0장이 원본이다.
>
> **요청형 근거 경로 [2026-09-19]:** `POST /api/proposals`는 RAG(`build_evidence_package`, 하이브리드 검색 +
> 리랭킹)를 먼저 시도하고, 청크 미적재·검색 실패·일정 구성 불가일 때만 지역 `PLACE` 목록(카탈로그)으로 폴백한다.
> 폴백하면 응답 `relaxedConditions`에 `"evidenceSource:catalog"`가, `fallbackMessage`에 안내 문구가 실린다
> (`functional-spec.md` F-R6).
>
> 근거: `docs/requirements.md` TTJ001~071, 권장 개발 순서(3장).

---

## 0. 공통 규칙

- Base URL: `http://localhost:8000` (`.env.local`의 `NEXT_PUBLIC_API_BASE_URL`과 반드시 일치)
- 모든 경로는 `/api` 프리픽스
- 요청/응답 필드명은 **camelCase** 고정 (공공API 원본은 로마자 한글 표기라 서비스 레이어에서 반드시 변환 — `fastapi-backend-build` 참고)
- 날짜/시각: ISO 8601 (`2026-08-07`, `2026-08-07T10:00:00+09:00`)
- 지역 코드: **법정동 시군구 5자리 `ldongCode`** 하나로 통일 (`51110` 춘천시, `12720` 곡성군 — 광주·전남 통합으로 앞 2자리가 `46`→`12`, 2026-08-18 실측). 앞 2자리가 시도라 별도 필드를 두지 않는다. 자체 코드는 만들지 않음 (TTJ002, TTJ012). **2026-08-17 변경** — 구 한국관광공사 코드(`32/1`)는 공공API 16종 중 7종이 받지 않아 폐기했다 (`external-api-spec.md` 5장)

### 공통 에러 응답

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "지역 코드가 유효하지 않습니다.",
    "field": "regionCode"
  }
}
```

`details`가 있는 에러는 `error` 객체에 그대로 병합된다(예: 아래 `LLM_RATE_LIMITED`의
`retryAfterSec`) — 별도 중첩 객체가 아니라 `error.retryAfterSec`로 온다.

| code | 상황 |
|---|---|
| `VALIDATION_FAILED` | 요청 스키마 검증 실패 |
| `UPSTREAM_API_ERROR` | 공공API 호출 실패 (폴백 후에도 실패 시) |
| `LLM_GENERATION_FAILED` | LLM 생성/재시도 초과 |
| `LLM_RATE_LIMITED` | LLM 무료 티어 분당/일일 한도 초과 (429). `error.retryAfterSec`(숫자, 선택) — Gemini가 응답에 실어준 실측 대기시간(초). 없으면 필드 자체가 안 옴 |
| `NOT_FOUND` | 리소스 없음 |
| `UNAUTHENTICATED` | 로그인하지 않음 / 세션 만료 |
| `FORBIDDEN` | 로그인했으나 권한 없음 (관리자 전용 기능) |
| `PASSWORD_CHANGE_REQUIRED` | 임시 비밀번호 상태 — 변경 전까지 다른 기능 사용 불가 |

```json
{
  "error": {
    "code": "LLM_RATE_LIMITED",
    "message": "AI 요청이 잠시 많습니다. 27초 후 다시 시도해 주세요.",
    "field": "text",
    "retryAfterSec": 27
  }
}
```

### 인증 — 전 엔드포인트 공통 *(2026-08-14 신설)*

**4장 계정 엔드포인트 중 로그인을 제외한 모든 요청은 로그인 상태를 요구한다.**

- 인증 수단은 **서버가 발급한 HttpOnly 쿠키**다. 요청마다 헤더를 붙이지 않는다 — 브라우저가 자동으로 싣는다
- 프론트는 `fetch(..., { credentials: "include" })`를 쓴다
- 미로그인·만료 시 `401 UNAUTHENTICATED` → 프론트는 `/login?next=...`로 보낸다
- 권한 부족 시 `403 FORBIDDEN`
- **임시 비밀번호 상태**면 로그인은 됐지만 다른 기능이 `403 PASSWORD_CHANGE_REQUIRED`로 막힌다 (TTJ070)

> **구현은 미들웨어 한 곳에서 한다.** 각 라우터는 `current_user` 의존성만 주입받는다 —
> 도메인 라우터에 인증 코드를 흩뿌리면 팀원2 영역까지 인증 로직이 번진다 (`backend-structure.md`).

**회사 단위 격리 (TTJ071).** 모든 조회·수정은 `current_user.org_id`로 범위가 제한된다.
다른 회사 리소스는 **존재 여부도 노출하지 않는다** — 남의 기획 ID로 요청해도 `403`이 아니라 `404 NOT_FOUND`를 반환한다. `403`을 주면 "그 ID는 존재한다"를 알려주는 셈이다.

### 공통 근거(Evidence) 객체

모든 추천 결과(지역/장소/테마)는 아래 구조를 포함한다 — LLM 단독 생성 금지, 공공API 근거 필수(TTJ032, TTJ058).

```json
{
  "sourceApi": "관광지 집중률 예측",
  "fetchedAt": "2026-08-06T09:00:00+09:00",
  "note": "실제 이동시간 미확인 — 담당자 확인 필요"
}
```

---

## 1. 관광데이터 관리 / 대시보드 (팀원 1)

### GET `/api/regions` ✅ 구현됨
지역(광역·기초지자체) 목록. TTJ002.

응답:
```json
{ "regions": [{ "ldongCode": "51110", "areaName": "강원특별자치도", "sigunguName": "춘천시" }] }
```

> **실제 구현과 일치 확인** [2026-08-19] — `app/regions/schema.py::RegionOut`이 위 3필드 그대로다.
> 로그인만 확인하고 `org_id` 격리는 걸지 않는다 (`REGION`은 전 회사 공용 데이터).
> "수집된 지역만 노출" 필터는 아직 없다 — `REGION` 269행 전량이 나간다 (`checklist-team1.md` P2 미해결 항목).

### GET `/api/health` ✅ 구현됨
서버 생존 + 데이터 적재 상태 + 외부 키 설정 여부 [2026-09-19 확장].
```json
{ "status": "ok", "env": "local",
  "data": { "regions": 269, "places": 5296, "chunks": 6274, "chunksEmbedded": 3056,
            "opportunityCards": 14, "lastSuccessfulJobAt": "2026-09-19T03:12:00Z" },
  "keys": { "tourApi": true, "llm": true } }
```
- `status`: DB 조회가 실패하면 `"degraded"`(HTTP 는 200 유지, `data`는 `null`). `keys`는 설정 여부(boolean)만 — 값은 노출하지 않는다.
- 프론트 `lib/api/health.ts`가 `status`·`env`를 쓴다(추가 필드는 무시). 인증을 요구하지 않는 유일한 엔드포인트다.

### GET `/api/trends?regionCode={ldongCode}` ✅ 구현됨 (2026-08-24)
지역 현황 대시보드 — 방문자 변화, 수요강도, 다양성, 30일 집중률. TTJ017.

응답:
```json
{
  "region": { "ldongCode": "51110", "name": "춘천시" },
  "visitorTrend": {
    "status": "ok", "statusLabel": "정상", "value": 12.19, "asOf": "2026-07-01",
    "ageDays": 6, "freshness": "fresh", "freshnessScore": 0.87,
    "note": "(46,532.50 − 41,475.00) / 41,475.00 × 100 = 12.19%  [2026-07 vs 2025-07, 양쪽 모두 적재된 3일 합계]"
  },
  "demandScore": { "status": "ok", "value": 78.2, "asOf": "2026-07-01", "...": "나머지 필드는 위와 동일 shape" },
  "diversityGap": { "status": "ok", "value": -0.12, "asOf": "2026-07-01", "...": "..." },
  "concentrationRisk": {
    "status": "no_data", "statusLabel": "정보없음", "value": null, "asOf": "2026-08-24",
    "ageDays": null, "freshness": null, "freshnessScore": null,
    "note": "이 지역엔 KT 이동통신 집중률 집계 대상 관광지가 없음 (A3 응답 0건, 2026-08-24 기준 재확인)"
  }
}
```

> **각 지표 필드는 `MetricSnapshot`을 그대로 노출하지 않는다** — `app/metrics/service.py::to_api_metric()`
> 하나로 정규화한 shape이다(TTJ014, 2026-08-24). `status`는 `ok`/`no_data`/`unavailable`/
> `fetch_failed` 4종, 한글 라벨은 `statusLabel`(정상/정보없음/이용불가/수집실패)로 같이 준다.
> **`status != "ok"`면 `value`는 항상 `null`이다** — 0이나 평균 같은 대체값을 넣지 않는다
> (F-D3-2 R4, "결측을 0으로 취급 금지"). 프론트는 `value`를 그리기 전에 반드시 `status`부터
> 본다. `note`는 `ok`일 땐 산출 근거(F-D4 완료조건 — 화면에 그대로 노출), 아니면 결측
> 사유다. `ageDays`/`freshness`/`freshnessScore`는 `status == "ok"`일 때만 채워진다.
> 상세 근거·계산식은 `docs/spec/functional-spec.md` F-D3-2.
>
> 이 지역 목록엔 화성 분구·인천 재획정 8곳처럼 `visitorTrend`가 **영구** `no_data`인 지역이
> 있다 — `note`가 "아직 안 모임"이 아니라 "행정구역 개편으로 구조적 매핑 불가"를 명시한다.
> 프론트는 이 문구를 그대로 보여주면 되고, 재시도 안내(새로고침 유도 등)를 붙이면 안 된다.
>
> **테마 관련 지표(`theme_fit`)는 이 엔드포인트에 없다** — S2가 아니라 테마 화면(TTJ020
> 계열) 몫이다. 그 화면은 `PLACE` 수집 대상(`app/metrics/service.py::is_place_collected()`,
> 지금은 춘천·곡성)으로 지역 선택 자체를 제한한다 — 그 밖의 지역은 애초에 고를 수 없게 해서
> `unavailable`이 화면에 나타나지 않게 한다(TTJ014 결정).
>
> **실제 구현과 일치 확인** [2026-08-24, TTJ017] — `app/trends/{router,service,schema}.py`.
> 위 예시 응답이 그대로 나온다(실측: 춘천 `51110` — `visitorTrend` `stale`/`10.16%`,
> `concentrationRisk` `fresh`/`1.5657`; 종로구 `11110`처럼 A3 미수집 지역은
> `concentrationRisk`만 `no_data`로 조용히 갈린다). 4개 지표 각각 "가장 최근에 계산된
> 행 하나"를 `MetricSnapshot.base_date` 내림차순으로 고른다(`app/trends/service.py`) —
> `concentration_risk`는 예측형이라 `target_date`가 미래로 계속 밀리므로 "언제 계산됐는가"
> 기준인 `base_date`로 정렬해야 방금 계산된 값을 고른다(`target_date`로 정렬해도 이
> 지표는 결과가 같지만 의미상 맞는 컬럼을 명시했다). `regionCode`가 `REGION`에 없으면
> `404 NOT_FOUND` — 유효하지 않은 지역코드를 지표 4개 `no_data`로 조용히 응답하면
> "이 지역은 데이터가 없다"와 "지역코드 자체가 틀렸다"를 프론트가 구분할 수 없다.
> `regionCode` 누락은 `400 VALIDATION_FAILED`(`field: "regionCode"`). `org_id` 격리는
> 걸지 않는다(`METRIC_SNAPSHOT`도 `REGION`처럼 전 회사 공용 데이터).

### GET `/api/trends/compare?regionCodes={code1},{code2},{code3}` ✅ 구현됨 (2026-08-24)
최대 3개 지역 비교, 정규화된 값. TTJ018.

응답:
```json
{
  "regions": [
    {
      "region": { "ldongCode": "51110", "name": "춘천시" },
      "visitorTrend": { "status": "ok", "statusLabel": "정상", "value": 10.1621, "asOf": "2026-07-01",
                         "ageDays": 57, "freshness": "stale", "freshnessScore": 0.0,
                         "note": "...(위 /api/trends와 동일 shape)...", "normalized": 75.0 },
      "demandScore": { "...": "...", "value": 75.1569, "normalized": 80.0 },
      "diversityGap": { "...": "...", "value": -0.2373, "normalized": 26.27 },
      "concentrationRisk": { "...": "...", "value": 1.5657, "normalized": null }
    },
    { "region": { "ldongCode": "12720", "name": "곡성군" }, "...": "동일 구조" }
  ],
  "normalizationRanges": [
    { "metric": "visitorTrend", "nationalCount": 261, "min": -17.5854, "max": 57.425 },
    { "metric": "demandScore", "nationalCount": 256, "min": 2.5098, "max": 99.4118 },
    { "metric": "diversityGap", "nationalCount": 256, "min": -0.5, "max": 0.5 },
    { "metric": "concentrationRisk", "nationalCount": 1, "min": 1.5657, "max": 1.5657 }
  ],
  "normalizationNote": "각 지표는 전국 지역의 최신 계산값 분포에서 해당 값의 순위를 백분위(0~100)로 환산한 normalized 필드와 함께 제공됩니다 — 0은 전국 최하위, 100은 전국 최상위입니다(동률은 평균 순위). ... 표본 지역 수가 2곳 미만인 지표(normalizationRanges.nationalCount 확인)는 순위 자체가 정의되지 않아 비교 불가(normalized: null)로 표시됩니다 — 더 이상 50.0으로 고정 표시되지 않습니다.",
  "comparisonBasis": "선택한 지역(최대 3개)의 방문자 증감률·수요 종합점수·다양성 보완도·30일 집중 위험도를 같은 정규화 기준(전국 백분위 순위)으로 비교합니다. 일부 지표가 no_data/unavailable인 지역은 그 지표만 비교에서 제외되고(normalized: null), 나머지 지표는 그대로 비교됩니다."
}
```

> **각 지역의 지표 객체는 `GET /api/trends`(위)의 지표 shape에 `normalized` 필드 하나만 더한 것**이다
> (`app/trends/schema.py::CompareMetricOut(TrendMetricOut)`) — 새 모양을 만들지 않고 상속으로 확장했다.
> `normalized`는 **전국** 분포(선택한 지역이 아니라 전 지역 중 그 지표가 `ok`인 최신 스냅샷, 자기 자신 포함) 기준
> `derive.percentile_rank(value, 전국분포)` → 0~100 (2026-08-27, min-max에서 전환). `status != "ok"`거나
> 전국 표본이 **2곳 미만**이면 `null`.
>
> **완료 기준 "정규화 방식을 도움말로 제공"은 `normalizationNote`(방식 설명)·`comparisonBasis`(비교 기준
> 설명)·`normalizationRanges`(지표별 전국 표본수·최솟값·최댓값 — 도움말의 근거 수치, 백분위 계산 자체에는
> 안 쓰이고 참고용 기술 통계) 세 필드로 충족한다.** 프론트는 `normalizationRanges[].nationalCount`가 작은
> (특히 2 미만) 지표는 `normalized` 옆에 "비교 기준 부족" 배지를 붙이는 걸 권장 — `concentrationRisk`가 지금
> 그 경우다(아래 참고).
>
> `regionCodes`는 **쉼표 구분 단일 쿼리파라미터**(`?regionCodes=51110,12720,11140`, 배열 반복 아님), 1~3개.
> 0개나 4개 이상은 `400 VALIDATION_FAILED`(`field: "regionCodes"`). 지역코드 중 하나라도 `REGION`에 없으면
> `GET /api/trends`와 동일하게 `404 NOT_FOUND`(전체 요청이 실패 — 일부만 응답하지 않는다). `org_id` 격리 없음
> (위와 동일 판단).
>
> ✅ **정규화 방식 확정 (2026-08-27) — min-max → 백분위 순위, `functional-spec.md` 10장 미확정 #1 해결.**
> 실측(2026-08-24, TTJ018)이 min-max 붕괴를 확인했었다 — 중위권 지역 3곳(청주 청원구 `43114` demand_score
> 14.36 / 담양군 `12710` 14.33 / 오산시 `41370` 14.29)을 비교하면 `normalized`가 14.06/14.03/13.98으로 사실상
> 겹쳤고(`diversity_gap`도 반대쪽 끝에서 94.95/97.95/94.93로 동일 패턴), `concentrationRisk`는 A3가
> `COLLECT_TARGET_REGIONS`만 수집해(TTJ008) 전국 표본이 늘 1곳이라 `hi<=lo` 분기로 값과 무관하게 항상 50.0이
> 나왔다. **백분위 순위로 전환한 뒤 재실측 결과**: `demand_score` 저장값 중앙값이 14.35→49.51로, 20점 미만
> 지역이 256곳 중 180→41곳으로 줄었고, `diversity_gap`은 p10/p25/p50/p75/p90이 −0.40/−0.25/0.00/0.25/0.40으로
> 고르게 펼쳐졌다. `concentrationRisk`처럼 전국 표본이 2곳 미만인 지표는 이제 50.0 대신 `null`을 반환한다 —
> "비교 기준 없음"을 "보통"으로 위장하지 않는다. 상세 근거는 `functional-spec.md` F-D4 "정정 4"·10장 "확정된
> 항목", 구현은 `app/metrics/derive.py::percentile_rank()`.

### GET `/api/opportunities?regionCode=&theme=&format=&minScore=&unreadOnly=&sortBy=`
기회 카드 목록/필터. TTJ019~023. **구현 완료 (2026-08-28, TTJ023)** —
`app/opportunities/{router,service,schema}.py`, `main.py`에 `/api/opportunities`로 등록됨.
로그인만 확인(`trends`와 동일 패턴, `org_id` 격리 없음 — `OPPORTUNITY_CARD`도 전 회사
공용 데이터). **읽기 전용** — `service.py::list_cards()`는 TTJ022(`generate_cards()`)가
채워 둔 캐시를 조회·필터·정렬만 한다(재계산 없음, 4.3 결정 그대로).

`sortBy`는 이번에 새로 추가한 쿼리 파라미터다(정본에 없던 것, 완료 기준 "정렬이
가능하다"를 만족시키려면 서버가 선택지를 줘야 해서) — `score`(기본값, 점수 내림차순.
`data-model.md` 7장 인덱스 `(region_id, theme, score DESC)`가 근거) 또는 `reviewBy`
(검토 시기 오름차순, 임박한 카드부터) 둘 중 하나만 허용, 그 외 값은
`400 VALIDATION_FAILED`(`field: "sortBy"`). "필터 초기화"는 프론트 쪽 동작이다 — 모든
필터가 선택값이라 쿼리 없이 호출하면 그대로 전체 목록이 나온다(서버가 따로 구현할 게
없다).

> **`regionCode`는 지역 1곳을 조회하는 경로 파라미터가 아니라 다른 필터와 같은 층위의
> 목록 필터다 — `trends`(TTJ017)의 "지역코드 없으면 404"와 다르게, 여기선 유효하지 않은
> 지역코드도 404가 아니라 빈 배열이다.** F-O1 게이트 미달로 카드가 0장인 지역(곡성
> `12720`)과 `REGION`에 아예 없는 코드(`99999`) 둘 다 `200 {"cards": []}` — 목록
> API에서 필터 하나가 아무것도 못 걸러도 나머지는 정상 응답하는 것과 같은 원리다
> (실측 확인, `functional-spec.md` F-O4 "TTJ023 구현" 절 "판단 1"). `screen-design.md`
> S2가 이미 준비해 둔 빈 상태 문구("현재 감지된 기회가 없습니다. 필터를 완화해
> 보세요.")가 두 경우 모두에 그대로 적용된다.

`unreadOnly=true`면 미읽음 카드만 — 홈(S1) 알림 영역이 이걸 쓴다. 별도 알림 엔드포인트를 만들지 않는 이유: 알림 = 미읽음 기회 카드이므로 리소스가 같다 (TTJ025).

응답 (실제 구현 그대로 — DB 컬럼과 거의 1:1, `regionName`/`computedAt`/`pitch`/`pitchStatus`는
정본 예시에 없던 추가 필드, `evidencePlaces[]`는 서비스 레이어가 중심 먼저·`rank` 오름차순으로
정렬해 돌려준다):
```json
{
  "cards": [
    {
      "id": "169f636a-714b-473b-b64c-06775ac805ce",
      "regionCode": "51110",
      "regionName": "춘천시",
      "theme": "웰니스",
      "reason": "춘천시 — 웰니스 테마로 확인된 근거 장소가 15곳 있어 기획 후보로 적합합니다.",
      "reviewBy": "2026-09-27",
      "productFormat": "체류시간 연장형",
      "score": 62.43,
      "evidencePlaces": [
        { "placeId": "5de0e6c2-1667-4191-8ad5-89a4b23385f5", "name": "춘천삼악산호수케이블카",
          "role": "중심 관광지", "sourceApi": "A5", "rank": 1 },
        { "placeId": null, "name": "청평사(춘천)", "role": "연관 관광지", "sourceApi": "A6", "rank": null }
      ],
      "read": false,
      "computedAt": "2026-08-28T09:12:03.512Z",
      "pitch": null,
      "pitchStatus": "llm_failed"
    }
  ]
}
```
- `evidencePlaces[].placeId`는 `PLACE`(A1) 매칭 성공 시에만 값이 있다(매칭 상한 최대 75%,
  TTJ009·013) — `null`이어도 `name`은 항상 있다
- `pitch`는 `pitchStatus == "ok"`일 때만 값이 있다. 그 외(`llm_failed`/`skipped`/`null`)면
  항상 `null`로 내려간다 — 프론트가 "참고용 LLM 설명"과 "검증된 `reason`"을 구분해서
  쓸 수 있게 한 것(TTJ022가 컬럼만 만들어 두고 노출 규칙은 TTJ023이 정함)

**실측 검증(2026-08-28, 로컬 DB `tteuljido_pgdata`, `FastAPI TestClient`)**: 필터 없음
(춘천 카드 4장, score 내림차순) · `regionCode=51110`(4장) · `regionCode=12720`(빈 배열,
게이트 미달) · `regionCode=99999`(빈 배열, 존재하지 않는 코드) · `theme=무장애`(1장) ·
`theme=웰니스`(빈 배열, 춘천엔 없음) · `format=방문 분산형`(1장) · `minScore=100`
(빈 배열) · `unreadOnly=true`(읽음 카드 1건 제외 확인) · `sortBy=reviewBy`(정상) ·
`sortBy=bogus`(`400 VALIDATION_FAILED`) · 미로그인(`401 UNAUTHENTICATED`) 전부 기대대로.

### POST `/api/opportunities/{id}/read`
읽음 처리. TTJ025. 응답: `204 No Content`.

**`{id}`는 알림 id가 아니라 기회 카드 id다** — 별도 알림 목록이 없어(위 "알림 = 미읽음
기회 카드") 프론트가 손에 쥔 id는 카드 id뿐이다. 카드와 그 카드의 미읽음 알림이 같은
시각으로 함께 읽음 처리된다.

- 없는 카드 id → `404 NOT_FOUND` (목록 API의 `regionCode`와 다르게 처리 — 여기 `{id}`는
  필터가 아니라 단수 리소스를 지목하는 경로 파라미터이고, 상태를 바꾸는 요청이 성공
  으로 보이면 프론트가 잘못 읽음 처리됐다고 믿는다)
- id가 UUID 형식이 아님 → `400 VALIDATION_FAILED`
- 미로그인 → `401 UNAUTHENTICATED`
- 이미 읽은 카드도 `204`(멱등) — 재호출해도 최초 읽은 시각을 덮어쓰지 않는다
- **읽음은 사용자별이다** [2026-09-20] — 카드는 전 회사 공용이지만 `opportunity_card_read(card_id, user_id)`가 사용자마다 따로 기록한다(2026-09-19 에는 회사별이었다). 한 직원이 읽어도 같은 회사 다른 직원의 `unreadOnly` 목록·`read` 값은 그대로다. 재알림(F-O4)이 나면 모든 사용자의 읽음이 풀린다. 카드 배치는 카드를 제자리 갱신해 읽음이 유지된다.

실측 검증(2026-08-29, 로컬 DB, `FastAPI TestClient` + `scripts/notification_smoke.py`):
204/404/400/401 전부 기대대로, 같은 조건 중복 알림 방지(`dedup_key` UNIQUE), F-O4 ±10
재알림 시 읽음 상태가 미읽음으로 되돌아가는 것까지 확인.

### POST `/api/opportunities/{id}/to-proposal`
"이 아이디어로 상품 만들기" — 기회 카드 근거를 요청형 생성 입력값으로 변환. TTJ024.
**구현 완료 (2026-09-01, 팀원1 몫만)** — `app/opportunities/{router,service,schema}.py`.
`app/proposals/`(팀원2 소유)는 건드리지 않았다. `POST /api/proposals`가 이 응답의
`sourceCardId`를 요청 바디 어느 필드로 받을지는 **팀원2 확인 필요**(아래 참고).

로그인만 확인(`trends`·`GET /api/opportunities`와 동일 패턴, `org_id` 격리 없음 —
`OPPORTUNITY_CARD`가 이미 전 회사 공용 데이터로 확인돼 있다, TTJ023). DB를 바꾸지 않는
읽기 전용 변환(카드를 조회해 `conditions` 객체로 옮길 뿐).

응답 (실제 shape — `app/opportunities/schema.py::ToProposalResponse`):
```json
{
  "sourceCardId": "651dfd81-8993-421e-b0e9-8c57c21dfbbb",
  "conditions": { "ldongCode": "51110", "regionLabel": "강원 춘천시", "nights": 0, "days": 1,
                  "themes": ["반려동물"], "audience": "", "mustPlaces": [], "excludePlaces": [], "flags": { "반려동물": true } },
  "defaultedFields": ["nights", "audience"],
  "sourceCard": {
    "regionName": "춘천시", "theme": "반려동물", "productFormat": "체류시간 연장형",
    "reason": "춘천시 — 웰니스 테마로 확인된 근거 장소가 15곳 있어 기획 후보로 적합합니다.",
    "evidencePlaceCount": 15,
    "evidencePlaces": [{ "placeId": "096ddf2e-...", "name": "강아지숲", "role": "중심 관광지", "sourceApi": "A16", "rank": null }]
  }
}
```
`defaultedFields`는 카드에 대응 정보가 없어 기본값을 넣은 필드다(옛 `unresolvedFields`).
> 아래 규칙 설명 중 `period`/`target`/`mustInclude`/`mustExclude`/`unresolvedFields` 표현은 옛 필드명이다 — 의미는 각각 `nights·days`/`audience`/`mustPlaces`/`excludePlaces`/`defaultedFields`로 읽는다.

**`conditions`는 2장 `conditions` 스키마와 동일 shape이지만, 카드에 대응 정보가 없는
필드는 다음 규칙으로 채운다** (문서에 명시된 답이 없어 이번 세션이 직접 판단·근거를
남겼다, `app/opportunities/service.py::build_proposal_conditions()` 독스트링 전문 참고):

- `regionCode` — 카드의 지역 그대로. `theme` — F-O2(테마) 카드는 `[card.theme]`,
  F-O3(분산) 카드는 `card.theme`가 `NULL`이라 `[]`. **분산 카드의 빈 `theme`은
  `unresolvedFields`에 넣지 않는다** — "몰라서 비움"(TTJ035)이 아니라 "이 카드엔
  테마 개념 자체가 없음"이라 사용자가 확인할 대상이 없다.
- `period`/`target` — 카드에 대응 정보가 없어 항상 `null` + `unresolvedFields`에
  둘 다 포함(TTJ035 "불명확 필드는 null + unresolvedFields" 관례 그대로).
- `mustInclude`/`mustExclude` — **항상 `[]`.** 카드의 `evidencePlaces`(최대 15곳)를
  옮기지 않는다 — (1) 전부를 "필수 포함"으로 강제하면 실제 코스 길이(5~8곳)를 훨씬
  넘고, (2) 근거 장소의 최대 75%가 `place_id` 미매칭(TTJ009·013)이라 TTJ028의 완료
  기준("SQL 조인 제약으로 필수 조건 위반 없음을 보장")을 만족시킬 방법이 없다.
  **근거 유지는 `mustInclude` 복사가 아니라 `sourceCardId`(FK)로 한다.**

**`sourceCardId`·`sourceCard`가 완료 기준("선제형 근거가 최종 상품에도 유지된다")을
충족시키는 지점이다.** `data-model.md`의 `PROPOSAL.source_card_id`(FK null, "기회카드
경유 진입 시 선제형 근거를 최종까지 유지")를 프론트가 다음 `POST /api/proposals` 호출에
실어 보낼 수 있도록 `conditions`와 별도 필드로 노출한다. `sourceCard` 블록(카드의
`reason`·`evidencePlaces` 그대로)은 `screen-design.md` S4 배너("춘천시 웰니스 기회
카드에서 시작 — 근거 3건 유지됨")를 프론트가 추가 조회 없이 바로 그릴 수 있게 한다.
**`POST /api/proposals`가 `sourceCardId`를 요청 바디 어느 자리로 받을지(`conditions`
안 vs 별도 최상위 필드)는 팀원2 몫 — 이번 세션은 결정하지 않았다.**

- 없는 카드 id → `404 NOT_FOUND`, id가 UUID 형식이 아님 → `400 VALIDATION_FAILED`,
  미로그인 → `401 UNAUTHENTICATED` (`POST /{id}/read`와 같은 원칙 — 여기 `{id}`도
  필터가 아니라 단수 리소스를 지목하는 경로 파라미터다)

실측 검증(2026-09-01, 로컬 DB `tteuljido_pgdata`, `FastAPI TestClient` +
`scripts/to_proposal_smoke.py`): F-O2(테마) 카드·F-O3(분산) 카드 둘 다 `theme` 매핑
확인, `period`/`target`/`mustInclude`/`mustExclude` 규칙 확인, 없는 id(`404`)·UUID
아님(`400`)·미로그인(`401`)·정상(`200`, `sourceCardId` 일치) 전부 기대대로.

### GET `/api/places?q=&regionCode=&category=&exclude=&limit=20`
장소 검색 — 필수/제외 장소 지정(S4), 코스에 장소 추가(S6)에 사용. TTJ046.

응답:
```json
{ "places": [{ "contentId": "12345", "name": "남이섬", "category": "관광지",
               "regionName": "춘천시", "evidence": { "sourceApi": "국문 관광정보", "fetchedAt": "..." } }] }
```

> **RAG 비공개 원칙과의 관계 (5장 참고).** 이 엔드포인트는 **명칭·지역·유형 기반 단순 조회만** 한다 —
> 벡터 검색·리랭킹·LLM을 태우지 않는다. 사용자 입력이 프롬프트에 닿지 않으므로 인젝션 표면이 늘지 않는다(TTJ060).
> RAG 검색은 여전히 `proposals` 생성 파이프라인 내부에서만 호출된다.

---

## 2. 요청형 기획 (팀원 2, 팀원 1 데이터 사용)

> **구현·연결 순서 (2026-09-01):** 이 장의 API를 #18에 한꺼번에 연결하지 않는다.
> #15에서 `/parse`, #16에서 목록·상세·수정·이력, #17에서 생성 API를 구현하는 즉시
> 프론트도 실제 엔드포인트를 사용한다. #17까지 fixture로 남는 것은 관광지 RAG 근거뿐이며,
> #18에서 실제 `build_evidence_package()` 경로로 전환한다. 모든 엔드포인트는 `CurrentUser`
> 인증과 회사별 `org_id` 격리를 적용한다.

### POST `/api/proposals/parse`
자연어 요청 → 구조화 조건. TTJ034, TTJ035. (화면의 "조건 분석" 기능은 2026-09-14 제거됐지만 엔드포인트는 남아 있다.)

요청: `{ "text": "강원도에서 2박3일 반려동물 동반 웰니스 여행" }`

응답 (실제 shape — `app/proposals/schema.py::ParseResponse`):
```json
{
  "conditions": {
    "ldongCode": "51110", "regionLabel": "강원 춘천시",
    "nights": 2, "days": 3,
    "themes": ["웰니스"], "audience": "",
    "mustPlaces": [], "excludePlaces": [],
    "flags": { "반려동물": true, "무장애": false, "숙박포함": false, "음식": false, "체험": false, "실내대체": false }
  },
  "unresolvedFields": ["audience"]
}
```
- 불명확 필드는 비워 두고 `unresolvedFields`에 나열 (확정값처럼 꾸며내지 않음, TTJ035)

### POST `/api/proposals`
확정된 조건 → 상품 후보 생성·저장. TTJ036~040. 요청 검증 상한: `mustPlaces`·`excludePlaces` 각 20개·항목 100자.

요청: `{ "conditions": { ...위 conditions 구조... }, "requestId": "<uuid, 선택 — 진행률 조회용>", "sourceCardId": "<기회 카드 id, 선택>" }`

> `conditions.extraNote`(선택, 500자) — 구조화 필드로 못 담는 추가 요청사항. 강제 반영 조건이 아니다.
> **동기 응답이지만 수 초~수십 초 걸린다.** `requestId`를 주면 `GET /api/proposals/generation-progress/{requestId}`로 단계(근거→생성→배치→저장)를 조회할 수 있다.

응답 `201` — 본문은 **id 하나뿐**이다. 후보·코스는 `GET /api/proposals/{id}`로 읽는다.
```json
{ "id": "2bd06889-335d-4664-b71d-57a0f7265f67" }
```
`GET /api/proposals/{id}`(`ProposalDetail`)의 주요 필드: `docNo`, `title`, `status`(`draft|editing|confirmed`), `conditions`,
`candidates[]`(`id`·`type`·`label`·`concept`·`placeCount`·`staysIncluded`·`dispersion`·`dataCoverage`·`recommended`·`preview[]` = 코스 항목),
`selectedCandidateId`, `course[]`, `validation{themeOk, conflicts, warnings}`, `relaxedConditions`, `fallbackMessage`, `conditionSummary{applied, relaxed, excludedPlaceCount}`.
- 코스 항목 `preview[]`/`course[]`: `id`, `day`, `slot`, `contentId`, `placeName`, `category`, `evidence{evidenceId, sourceApi, reason, role, themeFit, fetchedAt, note}`, `evidenceIds`, `unverified`, `isPinned`.
- **후보는 1~3안이다.** 일정 배치·재검증에 실패한 유형만 빠지고 사유는 `conditionSummary.relaxed`에 남는다(OPS-03). 모두 실패하면 `400`.
- AI 생성이 실패해 규칙 기반으로 대체하면 `fallbackMessage`에 그 사실이 실린다(OPS-02). 근거를 지역 목록으로 폴백했을 때도 마찬가지(`relaxedConditions`에 `evidenceSource:catalog`).
- 저장 시 `course[]`의 출처·근거·미확인 표시는 서버가 조립한 값으로 바뀐다 — 클라이언트가 보낸 `evidence`/`evidenceIds`/`unverified`/`placeName`은 신뢰하지 않는다(SEC-02).

### GET `/api/proposals?status=&limit=20&offset=0`
최근 기획 목록 — 홈(S1) "최근 기획" 표. TTJ003.

응답:
```json
{
  "items": [
    { "id": "prop-001", "regionName": "춘천시", "theme": ["웰니스"],
      "status": "editing", "owner": "팀원2", "createdAt": "...", "updatedAt": "..." }
  ],
  "total": 12
}
```
- `status`: `draft` | `selected` | `editing` | `confirmed` (`docs/spec/data-model.md` 4장 상태 전이)
- 목록 선택 시 `GET /api/proposals/{id}`로 마지막 저장 버전을 불러온다 (TTJ003 완료 조건)

### GET `/api/proposals/{id}`
저장된 기획 초안 조회 (마지막 저장 버전). TTJ003, TTJ004.

### PATCH `/api/proposals/{id}`
후보 선택, 추가 요청("우천 대체 코스 추가" 등) 반영, **상품 확정**. TTJ041, TTJ042, TTJ047.

요청: `{ "selectedCandidateId": "c1", "additionalRequest": "우천 대체 코스 추가", "status": "confirmed", "saveMode": "edit" }`
(필드는 모두 선택 — 보낸 것만 반영)

- `saveMode`: `autosave` | `edit` | `manual` (기본 `edit`)
  - `autosave`: 마지막 저장본과 `updated_at`만 갱신하고 버전은 만들지 않는다.
  - `edit`: 후보 선택·코스 편집·확정처럼 사용자 편집 연산 1회를 새 버전으로 남긴다.
  - `manual`: 사용자가 누른 [저장] 시점의 체크포인트를 새 버전으로 남긴다.

응답: 변경 전후 diff 포함
```json
{ "proposal": { "...갱신된 구조..." }, "diff": { "added": [...], "removed": [...] } }
```

**확정(`status: "confirmed"`) 처리 규칙 — 서버 검증 필수 (TTJ047):**
확정 전이는 `validation.themeOk === true` **이고** 모든 경고가 확인 처리된 경우에만 허용.
위반 시 `400`:
```json
{ "error": { "code": "VALIDATION_FAILED", "message": "확인하지 않은 경고가 있습니다.", "field": "status",
             "unacknowledgedWarnings": ["반려동물 조건 미충족: 소양강스카이워크"] } }
```
`details`는 오류 객체에 평탄화된다(`unacknowledgedWarnings`가 `error` 바로 아래). 사용자가 확인한 경고 ID는 요청의 `acknowledgedWarningIds: string[]`로 보낸다 — 재검증 후 `validation.warnings[].id` 전부가 여기 포함돼야 한다.
지역·무장애·반려동물·필수 장소·숙박 규칙(`condition-*`, `missing-required-*`, `missing-lodging`)과 `conflicts`는 확인 여부와 무관하게 계속 차단되며 응답에 `conflicts`·`blockingWarnings`가 실린다.
프론트의 버튼 비활성만으로 막지 않는다 — 요청이 직접 와도 서버가 거부한다.

### PATCH `/api/proposals/{id}/course`
장소 순서 변경/교체/추가/제외. TTJ044~047.

요청: `{ "operation": "reorder" | "replace" | "add" | "remove", "itemId": "item-1", "targetItemId": "item-2", "day": 1, "slot": "오전", "contentId": "...", "acknowledgePinnedRemoval": false }`

응답: 갱신된 course + 재검증 결과
```json
{
  "course": [ "..." ],
  "validation": { "themeOk": true, "conflicts": [], "warnings": [{ "id": "missing-lodging", "message": "숙박 일정에 숙박 장소가 없습니다." }] },
  "diff": { "added": [], "removed": [] }
}
```
- 조건 위반 시 `validation.themeOk: false` + 대체 후보 제시, 사용자가 확인 전 최종 확정 불가(TTJ047)

### GET `/api/proposals/{id}/course/{itemId}/alternatives`
교체 후보 조회 — S6 [교체] 버튼. TTJ045.
`PATCH /course`는 교체를 **실행**만 하므로, 무엇으로 바꿀지 고르는 수단이 따로 필요하다.

응답:
```json
{
  "alternatives": [
    { "contentId": "67890", "name": "제이드가든", "category": "관광지",
      "rerankScore": 0.81,
      "evidence": { "sourceApi": "국문 관광정보", "fetchedAt": "..." },
      "operationNote": "운영시간·요금 확인 필요" }
  ]
}
```
- 선정 규칙: 동일 `category` + 동일 지역 + `rerankScore` 상위 5개, 현재 코스에 이미 있는 장소 제외
  (`docs/spec/functional-spec.md` F-E1)
- 교체 후보에도 근거·확인사항 필수 표시 (TTJ045 완료 조건)

### GET `/api/proposals/{id}/history`
수정 이력. TTJ049.

---

## 3. 결과물 생성 (팀원 2)

> **문서·홍보물은 규칙 기반이다 — LLM을 호출하지 않는다** [2026-09-19 확정]. 확정된 코스·근거로 템플릿을
> 채워 재현 가능하고 환각이 없다. 판단 근거는 `functional-spec.md` F-G1·F-G2, `prompt-spec.md` 1장.

### GET `/api/proposals/{id}/document?type=full|summary|report[&outline=...]`
- `full`: **운영 기획서** 초안 (TTJ050) — 목차 7종은 `functional-spec.md` F-G1
- `summary`: 상급자 1페이지 요약 (TTJ051)
- `report`: 개조식 행정보고서 (TTJ052)
- `outline`(선택, 5,000자 이하): 사용자 양식의 목차. 주면 그 제목 구조로 섹션을 만든다.

응답:
```json
{
  "type": "full",
  "sections": [
    { "heading": "코스 구성",
      "bullets": [{ "text": "1일차 오전 · 의암공원 (관광지)", "sub": ["공식 출처: 무장애 여행 정보", "..."] }] }
  ],
  "unverified": ["운영시간", "요금", "예약 가능 여부"],
  "generatedFrom": "확정 상품 및 공식 관광 데이터",
  "validation": {
    "missingSections": [], "charCount": 2310,
    "charLimit": null, "exceedsLimit": false,
    "hierarchyOk": true, "hierarchyViolations": []
  }
}
```
- `sections[].bullets[]`가 `□`(섹션) → `○`(bullet) → `-`(sub) 계층이다.
- `validation`: `full`은 필수 7목차 누락(`missingSections`, `outline` 사용 시 검사 생략), `summary`는 글자수와
  1,200자 초과 여부(`charLimit`/`exceedsLimit`), `report`는 계층 위반(`hierarchyViolations`)을 보고한다.
- 장소별 근거 줄은 `출처: {API명} · {조회일} 조회 · 콘텐츠 #{contentId}` 형식이다(내부 근거 ID는 노출하지 않는다).
(PDF는 프론트 `window.print()`로 처리 — 서버는 구조화 데이터만 반환, `nextjs-frontend-build` 결정사항 참고)

### GET `/api/proposals/{id}/itinerary`
일자별 일정표. 응답: `{ "days": [{ "day": 1, "items": [{ "slot": "오전", "placeName": "...", "kind": "관광지", "note": "...", "unverified": ["..."] }] }] }`

### POST `/api/proposals/{id}/promo`
채널별 홍보 카피 + 카드뉴스 문구 + 사진 후보 + 공식 다국어 콘텐츠. TTJ053, TTJ054, TTJ055, TTJ056.
요청 본문 없음. 채널은 설정 `PROMO_CHANNELS`(JSON `[{key,label,charLimit}]`)로 정해진다.

응답:
```json
{
  "intro": "춘천, 당일치기의 여행을 한 편의 이야기로. ...",
  "channels": [
    { "key": "instagram", "label": "인스타그램", "body": "...", "charCount": 67, "charLimit": 150,
      "hashtags": ["#춘천시", "#당일치기", "#국내여행", "#여행코스"],
      "truncated": false, "originalCharCount": null, "fallback": false },
    { "key": "blog", "label": "블로그", "body": "...", "charCount": 254, "charLimit": 800, "hashtags": [], "truncated": false, "originalCharCount": null, "fallback": false }
  ],
  "cardNews": [{ "title": "춘천시,\n다음 여행은 여기.", "body": "당일치기 · 지역 탐방\n5곳을 연결하는 여행 노트" }],
  "photos": [{ "contentId": "2465230", "placeName": "공지천유원지", "title": "...", "url": "...", "thumbUrl": "...",
               "sourceApi": "A9", "photographer": "...", "shotLocation": "...", "verified": false, "autoSelected": false, "note": "..." }],
  "languages": [{ "lang": "en", "sourceApi": "A10", "availablePlaces": 2, "totalPlaces": 5,
                  "items": [{ "contentId": "...", "placeName": "...", "available": true, "titleEn": "...", "overview": null, "url": null, "reason": "..." }] }]
}
```

- 채널 키는 설정에서 온다 — `PROMO_CHANNELS`에 항목을 추가하면 코드 변경 없이 응답에 나타난다(키가 `instagram`·`blog`·`press`·`message`가 아니면 범용 템플릿). 기본 상한 150/800/1000/45자.
- 본문은 상한 안에 들도록 정보량이 다른 변형 중 가장 풍부한 것을 고르고, 그래도 넘으면 절삭(`truncated: true`, `originalCharCount`)한다. 장소명은 중간에서 자르지 않는다.
- `fallback: true` — 본문에서 코스에 없는 지역 장소명이 발견돼 고정 문구로 대체한 채널(F-G2 장소명 집합 검사).
- `hashtags`는 `instagram`에만 채워진다. 카드뉴스는 제목 ≤ 20자, 본문 ≤ 80자.
- `photos`: 코스 장소의 관광사진(A9)·공모전 수상작(A12) 후보. **`verified: false`는 자동 선택하지 않는다**(`autoSelected`는 검증된 것만 `true`).
- `languages`: 공식 다국어(A10 영문)만. 없는 장소는 `available: false`이며 번역을 만들지 않는다.
- **범위 경계:** 채널별 카피 *생성*까지만. 각 채널로의 배포·예약발행·노출 성과 추적은 과제8 영역이므로 만들지 않음

---

## 3-A. 생성 품질·LLM 사용량

### `GET /api/proposals/{id}/quality`

로그인 사용자가 자기 회사 기획의 장소 존재율, 출처 표시율, 필수 항목 충족률,
일정 충돌률과 근거 등급(`sufficient|partial|none`)을 조회한다. 기획 조회와 같은 회사
격리 규칙을 적용한다.

### `GET /api/llm/usage?startDate=YYYY-MM-DD&endDate=YYYY-MM-DD`

관리자 전용. 자기 회사의 LLM 호출을 UTC 날짜·기능별로 묶어 호출 수, 입력·출력 토큰,
예상 비용, p95 지연, 오류·재시도·중복 호출 수를 반환한다. 동일 요청의 재시도 3회 초과,
일일 호출 예산 도달, 일일 비용 경고는 `alerts`에 담는다. 조회 기간은 최대 366일이다.

## 4. 계정·권한 (팀원 1) ✅ 전량 구현됨 *(2026-08-14 신설)*

TTJ067~071. 회사는 운영자가 DB에 시드하므로 **회사 생성 엔드포인트는 없다.**

> **이 장은 전부 동작한다** [2026-08-19 코드 확인] — `app/auth/router.py`(`auth_router`·`org_router`),
> 응답 shape은 `app/auth/schema.py`가 이 문서 그대로다. 세션은 **DB 테이블(`app_session`) + sha256 해시 토큰**이라
> 서명 키(`SESSION_SECRET`)를 쓰지 않는다 (`app/auth/security.py`).

### POST `/api/auth/login`
회사코드 + 아이디 + 비밀번호. TTJ068. **화면에는 회사코드 칸이 없다** — 프론트가 상수(`DEMO`)를 채워 보내고, 서버는 여전히 필수로 받는다(`orgCode` `min_length=1`).

요청: `{ "orgCode": "DEMO", "loginId": "openapi", "password": "..." }`

응답 `200` — 세션 쿠키를 `Set-Cookie`로 내려준다. 본문에 토큰을 담지 않는다.
```json
{
  "user": {
    "id": "usr-001", "loginId": "openapi", "name": "김○○",
    "department": "관광기획팀", "title": "팀장", "role": "admin",
    "mustChangePassword": false
  },
  "org": {
    "code": "DEMO", "name": "관광기획센터", "orgType": "dmo",
    "ldongCode": "26500"
  }
}
```
- 실패 시 `401 UNAUTHENTICATED`. **회사코드·아이디·비밀번호 중 무엇이 틀렸는지 구분해 알려주지 않는다** — 계정 존재 여부를 흘리지 않기 위해서다
- `org.ldongCode`는 로그인 직후 지역 셀렉터 초기값으로 쓴다 (TTJ002)
- `mustChangePassword: true`면 프론트는 비밀번호 변경 화면으로 보낸다

### POST `/api/auth/logout`
응답 `204 No Content`. 세션 쿠키를 만료시킨다.

### GET `/api/auth/me`
현재 로그인 사용자. 새로고침·재진입 시 세션 복원용. 응답은 로그인과 동일 shape.
미로그인 시 `401`.

### POST `/api/auth/password`
비밀번호 변경. TTJ070.

요청: `{ "currentPassword": "...", "newPassword": "..." }` → `204`
- 임시 비밀번호 상태에서도 이 엔드포인트만은 호출할 수 있다 (그래야 잠금이 풀린다)

### GET `/api/org/members`
자기 회사 직원 목록. **관리자 전용.** TTJ069.

```json
{ "members": [
  { "id": "usr-002", "loginId": "lee", "name": "박○○", "department": "관광진흥과",
    "title": "주임", "role": "member", "status": "active", "lastLoginAt": "..." }
]}
```

### POST `/api/org/members`
직원 계정 추가. **관리자 전용.**

요청: `{ "loginId": "lee", "name": "박○○", "department": "관광진흥과", "title": "주임", "role": "member" }`

응답 `201`:
```json
{ "member": { "id": "usr-002", "...": "..." }, "temporaryPassword": "Xk7-2m9Q" }
```
- **`temporaryPassword`는 이 응답에서 단 한 번만 나온다.** 이후 어떤 조회로도 다시 볼 수 없다 (저장은 해시뿐)
- 프론트는 이 값을 복사 가능한 형태로 크게 보여주고, 화면을 벗어나면 사라진다

### PATCH `/api/org/members/{id}`
권한 변경·사용 중지·재개. **관리자 전용.**

요청: `{ "role": "admin" }` 또는 `{ "status": "suspended" }` (보낸 것만 반영)
- 관리자가 **자기 자신의 권한을 내리거나 스스로를 중지할 수 없다** — 회사에 관리자가 0명이 되는 상황 방지

### POST `/api/org/members/{id}/reset-password`
비밀번호 초기화. **관리자 전용.** 응답: `{ "temporaryPassword": "..." }` (위와 동일 규칙)

### POST `/api/org/members/{id}/unlock`
로그인 실패 잠금 해제. **관리자 전용.** 같은 회사 계정만 대상(다른 회사는 `404`). 그 계정의 모든 IP 실패 카운터를 지운다.
응답 `204`.

로그인 잠금은 **`(회사코드, 아이디, 접속 IP)` 단위**다 — 같은 IP에서 10회 연속 실패하면 그 IP만 10분간 잠기고 다른 IP의 정상 로그인은 영향받지 않는다(`functional-spec.md` F-A1). demo는 Caddy 뒤라 uvicorn `--proxy-headers`로 `X-Forwarded-For`의 클라이언트 IP를 쓴다.

---

## 5. 상태 코드 요약

| 상태 | 의미 |
|---|---|
| 200 | 정상 |
| 201 | 생성됨 (직원 계정 추가) |
| 202 | (선택) 장시간 생성 작업 비동기 처리 시 — MVP는 동기(200)로 시작, 필요 시 전환 |
| 204 | 본문 없음 (로그아웃, 비밀번호 변경, 읽음 처리) |
| 400 | `VALIDATION_FAILED` |
| **401** | **`UNAUTHENTICATED` — 미로그인·세션 만료·로그인 실패** |
| **403** | **`FORBIDDEN`(권한 없음) / `PASSWORD_CHANGE_REQUIRED`(임시 비밀번호 상태)** |
| 404 | `NOT_FOUND` — **타 회사 리소스 요청도 여기로 떨어진다** (존재 여부 미노출, TTJ071) |
| 502 | `UPSTREAM_API_ERROR` (공공API 장애, 캐시/mock 폴백 실패 시) |
| 500 | `LLM_GENERATION_FAILED` 등 |

---

## 6. 원칙 / 미정

### 유지되는 원칙

- **RAG 검색은 공개 엔드포인트 없음.** 청킹·임베딩·하이브리드 검색·리랭킹은 내부 모듈(`app/rag/`)로만 존재하고, `proposals` 생성 파이프라인 안에서만 호출된다 — 외부 노출 시 프롬프트 인젝션 표면이 늘어남 (TTJ060).
  단, `GET /api/places`(1장)는 예외가 아니다: 명칭·지역·유형 기반 단순 조회일 뿐 벡터검색·LLM을 태우지 않는다.
- ~~**인증/권한 체계는 MVP 범위 제외** — 엔드포인트에 인증 헤더 없음. `owner`는 문자열 필드로만 다룬다.~~
  → **2026-08-14 개정.** 회사 단위 계정·권한을 MVP 범위로 편입했다 (`requirements.md` 5장).
  전 엔드포인트가 로그인을 요구하고(0장 인증 절), `owner`는 문자열이 아니라 **사용자 참조**다 (`data-model.md` 3장).
- **인증 구현은 미들웨어 한 곳에.** 도메인 라우터는 `current_user` 주입만 받는다. 이 경계가 무너지면 인증 로직이 팀원2 영역까지 번진다.

### 아직 미정

- **생성 진행 상태 표시 방식** (TTJ066 완료 조건 "긴 생성 작업은 진행 상태를 제공한다")
  `POST /api/proposals`가 동기 응답이라 중간 단계를 보낼 경로가 없다.
  - **MVP 임시 동작:** 단일 로딩 화면 + "약 10초 소요" 예상 시간 안내. 단계별 진행률은 표시하지 않는다 (없는 정보를 꾸며내지 않음)
  - 전환 판단: 1단계 구현 후 실측. 10초를 상시 초과하면 SSE 스트리밍 도입 검토 → 도입 시 `202` + 이벤트 스트림으로 변경
  - 이 항목은 아래 응답시간 항목과 같은 뿌리다

### 2026-08-09 추가된 엔드포인트

`docs/spec/screen-design.md` 작성 중 화면은 있는데 대응 엔드포인트가 없던 6건을 반영:

| 항목 | 처리 |
|---|---|
| 최근 기획 목록 | `GET /api/proposals` 신설 (2장) |
| 알림 목록 | `GET /api/opportunities`에 `unreadOnly` 파라미터 추가 — 별도 엔드포인트 안 만듦 |
| 장소 검색 | `GET /api/places` 신설 (1장) — RAG 미노출 원칙 유지하는 얇은 조회 |
| 교체 후보 조회 | `GET /api/proposals/{id}/course/{itemId}/alternatives` 신설 (2장) |
| 확정 액션 | `PATCH /api/proposals/{id}`에 `status` 필드 추가 — 별도 엔드포인트 안 만듦 |
| 생성 진행률 | 미정 유지, MVP 임시 동작만 확정 (위 참고) |
