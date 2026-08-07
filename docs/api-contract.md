# API 명세서 (초안 — 개발 착수 전 규격 정렬용)

> 이 문서는 백엔드(팀원 1)·프론트(팀원 2)가 각자 개발 시작 전에 맞춰야 할 **공통 계약 초안**이다.
> 실제 구현이 진행되면 엔드포인트별 최신 요청/응답 실물은 `fastapi-backend-build` 스킬 규칙에 따라
> `_workspace/{phase}_backend_api-contract.md`에 추가·갱신된다 — 그쪽이 "구현된 것의 기록"이고,
> 이 문서는 "구현 전 합의된 설계"다. 둘이 어긋나면 `_workspace` 쪽(실물)이 우선.
>
> 근거: `docs/requirements.md` TTJ001~066, 권장 개발 순서(3장).

---

## 0. 공통 규칙

- Base URL: `http://localhost:8000` (`.env.local`의 `NEXT_PUBLIC_API_BASE_URL`과 반드시 일치)
- 모든 경로는 `/api` 프리픽스
- 요청/응답 필드명은 **camelCase** 고정 (공공API 원본은 로마자 한글 표기라 서비스 레이어에서 반드시 변환 — `fastapi-backend-build` 참고)
- 날짜/시각: ISO 8601 (`2026-08-07`, `2026-08-07T10:00:00+09:00`)
- 지역 코드: 한국관광공사 API 기준 광역(`areaCode`)·기초지자체(`sigunguCode`) 코드 그대로 사용, 별도 자체 코드 만들지 않음 (TTJ002, TTJ012)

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

| code | 상황 |
|---|---|
| `VALIDATION_FAILED` | 요청 스키마 검증 실패 |
| `UPSTREAM_API_ERROR` | 공공API 호출 실패 (폴백 후에도 실패 시) |
| `LLM_GENERATION_FAILED` | LLM 생성/재시도 초과 |
| `NOT_FOUND` | 리소스 없음 |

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

### GET `/api/regions`
지역(광역·기초지자체) 목록. TTJ002.

응답:
```json
{ "regions": [{ "areaCode": "32", "areaName": "강원", "sigunguCode": "1", "sigunguName": "춘천시" }] }
```

### GET `/api/trends?regionCode={areaCode}&sigunguCode={code}`
지역 현황 대시보드 — 방문자 변화, 수요강도, 다양성, 30일 집중률. TTJ017.

응답:
```json
{
  "region": { "areaCode": "32", "sigunguCode": "1", "name": "춘천시" },
  "visitorTrend": { "changeRate": 12.4, "unit": "%", "evidence": { "sourceApi": "지역별 방문자 수", "fetchedAt": "..." } },
  "demandScore": { "value": 78, "evidence": { "...": "..." } },
  "diversityScore": { "value": 61, "evidence": { "...": "..." } },
  "concentration30d": [{ "date": "2026-08-08", "value": 0.42 }],
  "asOf": "2026-08-06"
}
```

### GET `/api/trends/compare?regionCodes={code1},{code2},{code3}`
최대 3개 지역 비교, 정규화된 값. TTJ018.

응답: `{ "regions": [ { ...위와 동일 구조, "normalizedScore": 0..1 } ] }`

### GET `/api/opportunities?regionCode=&theme=&format=&minScore=`
기회 카드 목록/필터. TTJ019~023.

응답:
```json
{
  "cards": [
    {
      "id": "opp-001",
      "regionCode": "32/1",
      "theme": "웰니스",
      "reason": "수요강도 상승 + 웰니스 관광지 3곳 연관",
      "reviewBy": "2026-09-01",
      "productFormat": "체류시간 연장형",
      "score": 82,
      "evidencePlaces": [{ "contentId": "12345", "name": "...", "role": "중심 관광지" }],
      "read": false
    }
  ]
}
```

### POST `/api/opportunities/{id}/read`
읽음 처리. TTJ025. 응답: `204 No Content`

### POST `/api/opportunities/{id}/to-proposal`
"이 아이디어로 상품 만들기" — 기회 카드 근거를 요청형 생성 입력값으로 변환. TTJ024.

응답: `POST /api/proposals`에 그대로 넣을 수 있는 사전 채움 조건 객체 (2장 `conditions` 스키마와 동일 shape)

---

## 2. 요청형 기획 (팀원 2, 팀원 1 데이터 사용)

### POST `/api/proposals/parse`
자연어 요청 → 구조화 조건 JSON. TTJ034, TTJ035.

요청: `{ "text": "강원도에서 2박3일 반려동물 동반 웰니스 여행" }`

응답:
```json
{
  "conditions": {
    "regionCode": "32",
    "period": { "nights": 2, "days": 3 },
    "theme": ["웰니스", "반려동물"],
    "target": null,
    "mustInclude": [],
    "mustExclude": [],
    "unresolvedFields": ["target"]
  }
}
```
- 불명확 필드는 `null` + `unresolvedFields`에 나열 (확정값처럼 꾸며내지 않음, TTJ035)

### POST `/api/proposals`
확정된 조건 → 상품 후보 3안 생성. TTJ036~040.

요청: `{ "conditions": { "...위 conditions 구조 그대로..." } }`

> 응답 지연 안내: LLM 생성 포함, **동기 응답이지만 3~10초 소요**. 프론트는 로딩 상태 필수 표시.

응답:
```json
{
  "proposalId": "prop-001",
  "candidates": [
    {
      "id": "c1",
      "type": "대표 관광지형",
      "title": "춘천 대표 명소 2박3일",
      "concept": "...",
      "course": [
        {
          "day": 1,
          "slot": "오전",
          "contentId": "12345",
          "name": "남이섬",
          "category": "관광지",
          "evidence": { "sourceApi": "국문 관광정보", "fetchedAt": "..." },
          "operationNote": "운영시간·요금 확인 필요"
        }
      ],
      "evidenceCompleteness": 0.9
    }
  ]
}
```

### GET `/api/proposals/{id}`
저장된 기획 초안 조회 (마지막 저장 버전). TTJ003, TTJ004.

### PATCH `/api/proposals/{id}`
후보 선택, 추가 요청("우천 대체 코스 추가" 등) 반영. TTJ041, TTJ042.

요청: `{ "selectedCandidateId": "c1", "additionalRequest": "우천 대체 코스 추가" }`

응답: 변경 전후 diff 포함
```json
{ "proposal": { "...갱신된 구조..." }, "diff": { "added": [...], "removed": [...] } }
```

### PATCH `/api/proposals/{id}/course`
장소 순서 변경/교체/추가/제외. TTJ044~047.

요청: `{ "operation": "reorder" | "replace" | "add" | "remove", "day": 1, "slot": "오전", "contentId": "..." }`

응답: 갱신된 course + 재검증 결과
```json
{
  "course": [ "..." ],
  "validation": { "themeOk": true, "conflicts": [], "warnings": ["숙박 미포함"] }
}
```
- 조건 위반 시 `validation.themeOk: false` + 대체 후보 제시, 사용자가 확인 전 최종 확정 불가(TTJ047)

### GET `/api/proposals/{id}/history`
수정 이력. TTJ049.

---

## 3. 결과물 생성 (팀원 2)

### GET `/api/proposals/{id}/document?type=full|summary|report`
- `full`: 기획서 초안 (TTJ050)
- `summary`: 상급자 1페이지 요약 (TTJ051)
- `report`: 개조식 행정보고서 (TTJ052)

응답: `{ "type": "summary", "sections": [{ "heading": "배경", "body": "..." }], "generatedAt": "..." }`
(PDF는 프론트 `window.print()`로 처리 — 서버는 구조화 데이터만 반환, `nextjs-frontend-build` 결정사항 참고)

### POST `/api/proposals/{id}/promo`
채널별 홍보 카피 + 카드뉴스 문구. TTJ053, TTJ054.

응답:
```json
{
  "intro": "쉬운 소개문...",
  "cardNews": [{ "order": 1, "title": "표지", "body": "..." }],
  "photoCandidates": [{ "contentId": "...", "url": "...", "source": "관광사진", "location": "남이섬" }]
}
```

---

## 4. 상태 코드 요약

| 상태 | 의미 |
|---|---|
| 200 | 정상 |
| 202 | (선택) 장시간 생성 작업 비동기 처리 시 — MVP는 동기(200)로 시작, 필요 시 전환 |
| 400 | `VALIDATION_FAILED` |
| 404 | `NOT_FOUND` |
| 502 | `UPSTREAM_API_ERROR` (공공API 장애, 캐시/mock 폴백 실패 시) |
| 500 | `LLM_GENERATION_FAILED` 등 |

---

## 5. 아직 미정 (구현 중 확정)

- `/api/proposals` 응답 시간이 10초를 넘는 경우 폴링/SSE 전환 여부 → 1단계 구현 후 실측 후 결정
- RAG 검색 자체는 내부 서비스 레이어(`services/rag/`)로만 존재, 별도 공개 엔드포인트 없음 — proposals 생성 파이프라인 내부에서만 호출 (외부 노출 시 프롬프트 인젝션 표면 늘어남, TTJ060)
- 인증/권한 체계는 MVP 범위 제외 (`docs/requirements.md` 4.1) — 엔드포인트에 인증 헤더 없음
