# 뜰지도

2026 한국관광데이터랩 관광데이터 활용 공모전 · 웹앱 구현 부문
**지정과제 7 — 관광상품 기획 자동화 서비스(트립 빌더)**

팀명 여기 / 서비스명 뜰지도

관광 데이터에서 상품 기회를 먼저 찾아내고, 조건을 입력하면 근거가 붙은
관광상품 기획안과 행정문서·홍보물까지 만드는 도구입니다.
지자체·여행사 담당자를 위한 서비스입니다.

**추천하는 모든 장소는 한국관광공사 공식 API 에 실재하는 장소입니다.**
LLM 이 만들어낸 장소는 검증 단계에서 폐기됩니다.

## 구조

```
apps/
├── api/    FastAPI — 데이터 수집·RAG·상품 생성
└── web/    Next.js — 화면
docs/       명세서 (여기가 원본, 복사본 만들지 말 것)
```

## 실행

```bash
# 프론트
cd apps/web && npm install && npm run dev     # http://localhost:3000

# 백엔드
cd apps/api && ...                            # http://localhost:8000
```

프론트는 백엔드가 없어도 mock 으로 전체 흐름이 동작합니다
(`apps/web/lib/mocks/`). 연결 시 `.env.local` 의 `NEXT_PUBLIC_DATA_SOURCE=api`.

## 문서

| 문서 | 내용 |
|---|---|
| [requirements.md](docs/requirements.md) | 요구사항(TTJ 항목)·역할 분담 |
| [screen-design.md](docs/screen-design.md) | 화면설계서 |
| [api-contract.md](docs/api-contract.md) | API 계약 |
| [data-model.md](docs/data-model.md) | DB 스키마 |
| [external-api-spec.md](docs/external-api-spec.md) | 공공API 연동·심사 제출 매핑 |
| [deployment-spec.md](docs/deployment-spec.md) | 배포 |
| [team-conventions.md](docs/team-conventions.md) | 팀 공통 규약 |
| [frontend-progress.md](docs/frontend-progress.md) | 프론트 진행 상황·다음 할 일 |

## 지도 데이터 출처

`apps/web/lib/koreaProvinces.ts` 는 통계청 센서스용 행정구역경계(2018)를
단순화한 것입니다. 출처 [southkorea/southkorea-maps](https://github.com/southkorea/southkorea-maps)
(kostat, "Free to share or remix").
