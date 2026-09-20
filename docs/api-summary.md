# 실제 사용 중인 한국관광공사 API

아래 목록은 `apps/api/app`에서 `TourApiClient.call()`로 실제 호출하는 API만 정리한 것이다. 명세에만 있고 코드에서 호출하지 않는 오퍼레이션은 제외했다.

공통 호출 주소: `https://apis.data.go.kr/B551011/{서비스경로}/{오퍼레이션}`

| API명 | 실제 사용 오퍼레이션 | 어디에서 사용되는지 | 용도 |
|---|---|---|---|
| 국문 관광정보 서비스 (A1) | `ldongCode2` | `apps/api/app/regions/seed.py` | 시·군·구 지역 코드 초기 데이터 생성 |
| 국문 관광정보 서비스 (A1) | `areaBasedList2` | `apps/api/app/places/collect_places.py` | 관광 장소 기본정보 수집 |
| 국문 관광정보 서비스 (A1) | `detailCommon2` | `apps/api/app/rag/collect_chunks.py`, `apps/api/app/places/collect_media.py` | 장소 소개문·상세정보 수집 및 근거 생성 |
| 지역별 방문자수 (A2) | `locgoRegnVisitrDDList` | `apps/api/app/metrics/collect_visitor.py` | 일일 방문자 수 수집 및 변화율 계산 |
| 관광지 집중률 방문자 추이 예측 (A3) | `tatsCnctrRatedList` | `apps/api/app/metrics/collect_concentration.py` | 30일 집중률 예측 및 집중 위험 계산 |
| 기초지자체 중심 관광지 (A4) | `areaBasedList1` | `apps/api/app/places/collect_places.py` | 지역별 중심 관광지 순위 수집 |
| 관광지별 연관 관광지 (A5) | `areaBasedList1` | `apps/api/app/places/collect_places.py` | 중심 관광지와 연관 장소 관계 수집 |
| 무장애 여행 정보 (A6) | `areaBasedList2` | `apps/api/app/places/collect_themes.py` | 무장애 관광 장소·편의정보 수집 |
| 고캠핑 정보 조회서비스 (A7) | `basedList` | `apps/api/app/places/collect_themes.py`, `apps/api/app/rag/collect_chunks.py` | 캠핑장 수집 및 캠핑 근거 생성 |
| 두루누비 정보 서비스 (A8) | `courseList`, `routeList` | `apps/api/app/places/collect_themes.py` | 걷기 코스·상위 길 정보 수집 |
| 관광사진 정보 (A9) | `galleryList1`, `gallerySearchList1` | `apps/api/app/places/collect_media.py` | 홍보용 관광 사진 수집 |
| 영문 관광정보서비스 (A10) | `areaBasedList2`, `detailCommon2` | `apps/api/app/places/collect_media.py` | 영문 장소 정보·소개문 수집 및 매칭 |
| 웰니스 관광정보 (A11) | `areaBasedList` | `apps/api/app/places/collect_themes.py`, `apps/api/app/rag/collect_chunks.py` | 웰니스 장소 수집 및 근거 생성 |
| 관광공모전 사진 수상작 (A12) | `phokoAwrdList` | `apps/api/app/places/collect_media.py` | 홍보용 수상 사진 수집 |
| 지역별 관광 자원 수요 (A13) | `areaTarSvcDemList`, `areaCulResDemList` | `apps/api/app/metrics/collect_demand.py` | 관광 서비스·문화 자원 수요 지표 수집 |
| 지역별 관광 수요 강도 (A14) | `areaTarSjrnDsList`, `areaTarExpDsList` | `apps/api/app/metrics/collect_demand.py` | 체류 강도·관광 소비 강도 수집 |
| 지역별 관광 다양성 (A15) | `areaTouDivList`, `areaExpDivList`, `areaIntlDivList` | `apps/api/app/metrics/collect_demand.py` | 관광객·소비·국제적 다양성 지표 수집 |
| 반려동물 동반여행 서비스 (A16) | `areaBasedList2` | `apps/api/app/places/collect_themes.py` | 반려동물 동반 가능 장소 수집 |
| 반려동물 동반여행 서비스 (A16) | `detailPetTour2` | `apps/api/app/places/collect_themes.py` | 옵션 실행 시 동반 조건 상세 수집 |

## 제외한 API

명세나 가이드에만 있고 현재 코드에서 호출하지 않는 오퍼레이션은 제외했다. 내부 `/api/...` 엔드포인트, Gemini, RAG 내부 모듈도 제외했다.
