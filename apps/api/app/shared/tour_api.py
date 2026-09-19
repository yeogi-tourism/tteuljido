"""한국관광공사 공공API 호출 — **유일한 창구** (`external-api-spec.md` 2·3·7장).

라우터·서비스에서 `httpx.get()` 을 직접 부르지 않는다 (6장 원칙). 이유 셋:

1. **인증키가 한 곳에만 있어야 한다.** 여기저기서 부르면 키가 로그에 새는 경로가 늘어난다 (TTJ064)
2. **일일 한도를 셀 수 있어야 한다.** 호출 지점이 흩어지면 카운터가 의미를 잃는다
3. **오류코드 해석이 한 곳이어야 한다.** 코드 03(데이터 없음)과 코드 22(우리가 못 받음)를
   같은 실패로 처리하면 화면 표기가 틀린다 (TTJ014, R4)

    from app.shared.tour_api import TourApiClient, ApiCode
    from app.shared.fetch_log import DbQuotaTracker

    client = TourApiClient(quota=DbQuotaTracker(db))
    result = await client.call(ApiCode.A1, "areaBasedList2", {"areaCode": "38"})
    if result.status == "ok":
        ...
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any, Literal, Protocol
from xml.etree import ElementTree

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

__all__ = [
    "ApiCode",
    "API_REGISTRY",
    "TourApiClient",
    "TourApiResult",
    "QuotaTracker",
    "InMemoryQuotaTracker",
    "TourApiError",
    "QuotaExceededError",
    "AuthConfigError",
    "UnknownOperationError",
]


# ---------------------------------------------------------------------------
# API 레지스트리
# ---------------------------------------------------------------------------


class ApiCode(StrEnum):
    """`external-api-spec.md` 1장의 A1~A16. 한도·로그가 이 코드 단위로 집계된다."""

    A1_KOR = "A1"           # 국문 관광정보
    A2_VISITOR = "A2"       # 빅데이터 지역별 방문자수
    A3_CONCENTRATION = "A3" # 관광지 집중률 예측
    A4_CENTRAL = "A4"       # 기초지자체 중심 관광지
    A5_RELATED = "A5"       # 관광지별 연관 관광지
    A6_BARRIER_FREE = "A6"  # 무장애 여행 정보
    A7_CAMPING = "A7"       # 고캠핑
    A8_WALKING = "A8"       # 두루누비
    A9_PHOTO = "A9"         # 관광사진
    A10_ENG = "A10"         # 영문 관광정보
    A11_WELLNESS = "A11"    # 웰니스관광정보
    A12_AWARD_PHOTO = "A12" # 관광공모전 수상작
    A13_RESOURCE = "A13"    # 지역별 관광 자원 수요
    A14_INTENSITY = "A14"   # 지역별 관광 수요 강도
    A15_DIVERSITY = "A15"   # 지역별 관광 다양성
    A16_PET = "A16"         # 반려동물 동반여행


@dataclass(frozen=True)
class ApiSpec:
    """서비스 1종의 호출 정보.

    전 항목 **공식 활용매뉴얼 실측**이다 (2026-08-17, `docs/reference/tourapi-guides/`).
    `external-api-spec.md` 0장 원칙대로 [추정]은 여기 들어오지 않는다 — 추측한 경로로
    호출하면 404 가 아니라 엉뚱한 서비스에 붙어 조용히 틀린 데이터가 들어올 수 있다.

    `operations` 는 **우리가 쓸 오퍼레이션만** 담는다. 매뉴얼에 있어도 안 쓰는 건 뺐다.
    오타를 400/404 대신 호출 전에 잡기 위한 화이트리스트이므로, 새 오퍼레이션을 쓰려면
    매뉴얼에서 이름을 확인하고 여기 먼저 추가한다.

    ⚠️ **위치기반 오퍼레이션(`locationBasedList2`·`locationBasedList`)은 넣지 않는다.**
    빠뜨린 게 아니라 뺀 것이다 — 사용자 좌표를 서버로 받아야 동작해서 위치기반서비스사업
    신고 대상이 된다. 뜰지도는 사용자 위치를 아예 다루지 않는다
    (`docs/team-conventions.md` 8장). 지역은 항상 사용자가 고른 법정동 코드로 정한다.
    """

    name: str                    # 포털 정식 명칭 (신청·근거 표시에 그대로 쓴다)
    portal_id: str               # data.go.kr/data/{portal_id}/openapi.do
    path: str                    # base_url 뒤에 붙는 서비스 경로 (= 매뉴얼의 서비스ID)
    operations: tuple[str, ...]  # 우리가 호출하는 오퍼레이션


# 매뉴얼의 「서비스 명세」 표는 A4·A5 를 `AreaBasedList1` 처럼 대문자로 시작해 적어놨지만,
# 같은 문서의 샘플 URI 는 소문자다. **소문자가 맞다** (자세한 건 가이드 폴더 README).
API_REGISTRY: dict[ApiCode, ApiSpec] = {
    ApiCode.A1_KOR: ApiSpec(
        "한국관광공사_국문 관광정보 서비스_GW", "15101578", "KorService2",
        # v4.4 에서 `areaCode2`·`categoryCode2` 가 **삭제됐다.** 지역·분류 코드는
        # 법정동(`ldongCode2`)·신분류체계(`lclsSystmCode2`) 로 대체됐다 (5장).
        ("areaBasedList2", "searchKeyword2", "detailCommon2", "detailIntro2",
         "detailInfo2", "detailImage2", "detailPetTour2", "areaBasedSyncList2",
         "ldongCode2", "lclsSystmCode2"),
    ),
    ApiCode.A2_VISITOR: ApiSpec(
        "한국관광공사_빅데이터_지역별 방문자수_GW", "15101972", "DataLabService",
        # 지역 파라미터가 없다. `startYmd`·`endYmd` 만 받고 **전국이 한꺼번에 온다**
        # (하루치 = 시군구 740행). 지역 필터는 우리 쪽에서 한다 — 3장 예산 계산의 근거.
        ("metcoRegnVisitrDDList", "locgoRegnVisitrDDList"),
    ),
    ApiCode.A3_CONCENTRATION: ApiSpec(
        "한국관광공사_관광지 집중률 방문자 추이 예측 정보", "15128555", "TatsCnctrRateService",
        # 기간 파라미터가 없다. **호출 시점 기준 향후 30일**만 준다 = 과거 소급 수집 불가.
        # 응답의 `baseYmd` 는 예측 대상일이지 예측 기준일이 아니다 — 기준일은 우리가 기록한다.
        ("tatsCnctrRatedList",),
    ),
    ApiCode.A4_CENTRAL: ApiSpec(
        "한국관광공사_기초지자체 중심 관광지 정보", "15128559", "LocgoHubTarService1",
        ("areaBasedList1",),
    ),
    ApiCode.A5_RELATED: ApiSpec(
        "한국관광공사_관광지별 연관 관광지 정보", "15128560", "TarRlteTarService1",
        ("areaBasedList1", "searchKeyword1"),
    ),
    ApiCode.A6_BARRIER_FREE: ApiSpec(
        "한국관광공사_무장애 여행 정보", "15101897", "KorWithService2",
        # A1 과 달리 구 지역코드(`areaCode2`)와 서비스분류코드(`categoryCode2`) 가 아직 남아있다.
        # **다만 콘텐츠랩 공지상 둘 다 26년 폐기 예정이다** — 등록하지 않는다.
        # 법정동 파라미터를 함께 받으므로 우리는 그쪽으로 통일해 쓴다 (5장).
        ("areaBasedList2", "searchKeyword2", "detailCommon2", "detailWithTour2",
         "areaBasedSyncList2", "ldongCode2"),
    ),
    ApiCode.A7_CAMPING: ApiSpec(
        "한국관광공사_고캠핑 정보 조회서비스_GW", "15101933", "GoCamping",
        # 지역 파라미터가 없다(`basedList` 는 전체 목록). 지역은 응답의 `doNm`·`sigunguNm`
        # **이름**으로만 오므로 `REGION_ALIAS` 로 코드에 붙여야 한다.
        ("basedList", "searchList", "imageList", "basedSyncList"),
    ),
    ApiCode.A8_WALKING: ApiSpec(
        "한국관광공사_두루누비 정보 서비스_GW", "15101974", "Durunubi",
        # 여기도 지역은 `sigun` **이름** 문자열이다. A7 과 같은 이유로 별칭 매칭이 필요하다.
        ("courseList", "routeList"),
    ),
    ApiCode.A9_PHOTO: ApiSpec(
        # 서비스 경로 끝의 `1` 이 매뉴얼 실측값이다. `PhotoGalleryService` 로 쓰면 안 된다.
        "한국관광공사_관광사진 정보_GW", "15101914", "PhotoGalleryService1",
        ("galleryList1", "gallerySearchList1", "galleryDetailList1",
         "gallerySyncDetailList1"),
    ),
    ApiCode.A10_ENG: ApiSpec(
        "한국관광공사_영문 관광정보서비스_GW", "15101753", "EngService2",
        ("areaBasedList2", "searchKeyword2", "detailCommon2", "detailImage2",
         "areaBasedSyncList2", "ldongCode2"),
    ),
    ApiCode.A11_WELLNESS: ApiSpec(
        "한국관광공사_웰니스관광정보", "15144030", "WellnessTursmService",
        # 2 접미사가 없는 세대다. `langDivCd`(언어구분) 가 **필수**인 유일한 서비스.
        ("areaBasedList", "searchKeyword", "detailCommon", "detailIntro",
         "detailImage", "wellnessTursmSyncList", "ldongCode"),
    ),
    ApiCode.A12_AWARD_PHOTO: ApiSpec(
        "한국관광공사_관광공모전(사진) 수상작 정보", "15145706", "PhokoAwrdService",
        ("phokoAwrdList", "phokoAwrdSyncList", "ldongCode"),
    ),
    ApiCode.A13_RESOURCE: ApiSpec(
        "한국관광공사_지역별 관광 자원 수요", "15152138", "AreaTarResDemService",
        ("areaTarSvcDemList", "areaCulResDemList"),
    ),
    ApiCode.A14_INTENSITY: ApiSpec(
        "한국관광공사_지역별 관광 수요 강도", "15151868", "AreaTarDemDsService",
        ("areaTarSjrnDsList", "areaTarExpDsList"),
    ),
    ApiCode.A15_DIVERSITY: ApiSpec(
        "한국관광공사_지역별 관광 다양성", "15151365", "AreaTarDivService",
        # `areaIntlDivList` 는 매뉴얼 두 곳이 서로 다르게 적어놨다(「Call Back URL」칸은
        # `areaTouDivList`, 「서비스 명세」표는 서비스명을 그대로 적음). 샘플 URI 를 따랐다.
        ("areaTouDivList", "areaExpDivList", "areaIntlDivList"),
    ),
    ApiCode.A16_PET: ApiSpec(
        "한국관광공사_반려동물_동반여행_서비스", "15135102", "KorPetTourService2",
        ("areaBasedList2", "searchKeyword2", "detailCommon2", "detailPetTour2",
         "petTourSyncList2", "ldongCode2"),
    ),
}


# ---------------------------------------------------------------------------
# 오류
# ---------------------------------------------------------------------------


class TourApiError(Exception):
    """공공API 호출 실패 공통."""


class QuotaExceededError(TourApiError):
    """일일 한도 소진 — 코드 22, 또는 사전 카운터가 막은 경우.

    **재시도하면 안 된다.** 다음 날까지 복구되지 않으므로 재시도는 남은 예산만 태운다
    (`external-api-spec.md` 7장). 배치는 해당 API 수집만 중단하고 다른 API 로 넘어간다.
    """


class AuthConfigError(TourApiError):
    """코드 30/31/32 — 미등록 키 / 기한 만료 / 미등록 IP.

    **설정 오류라 재시도가 무의미하다.** 기동 시 헬스체크로 조기에 잡는다 (7장).
    """


class UnknownOperationError(TourApiError):
    """`ApiSpec.operations` 에 없는 오퍼레이션을 호출한 경우.

    공공API 는 없는 오퍼레이션에 404 대신 XML 오류 봉투를 주기도 해서, 파싱 실패로
    번져 원인을 찾기 어렵다. **오타는 호출 전에 잡는다.** 진짜 새 오퍼레이션이라면
    `docs/reference/tourapi-guides/` 에서 이름을 확인하고 레지스트리에 먼저 추가한다.
    """


# 오류코드 (external-api-spec.md 7장)
#
# **자릿수가 일정하지 않다.** 매뉴얼의 「제공기관 에러 코드」표는 정상을 `00` 으로 적는데
# 같은 문서의 응답 샘플은 `0000` 으로 온다. 포털 게이트웨이 쪽은 `30` 처럼 두 자리다.
# 그래서 문자열 그대로 비교하면 안 되고, 숫자로 정규화해서 비교한다.
CODE_SUCCESS = 0
CODE_NO_DATA = 3             # 데이터 없음 — 오류가 아니다
CODE_TIMEOUT = 5
CODE_QUOTA_EXCEEDED = 22     # 일일 트래픽 초과 — 복구 불가
CODE_RATE_LIMITED = 23       # 초당 호출 제한 — 백오프 후 재시도
CODE_AUTH_ERRORS = {30, 31, 32}

_RETRYABLE_CODES = {CODE_TIMEOUT, CODE_RATE_LIMITED}


def _as_int_code(code: str | None) -> int | None:
    """`"0000"` · `"00"` · `"22"` 를 같은 기준으로 비교하기 위해 정수로 바꾼다.

    숫자가 아니면 `None` — 알 수 없는 코드로 취급해 `fetch_failed` 로 떨어진다.
    """
    if code is None:
        return None
    try:
        return int(code.strip())
    except (ValueError, AttributeError):
        return None


# ---------------------------------------------------------------------------
# 일일 한도 카운터
# ---------------------------------------------------------------------------


class QuotaTracker(Protocol):
    """API별 일일 호출 수를 센다.

    **한도가 API별이므로 카운터도 API별이다** (`external-api-spec.md` 3장).
    전역 단일 카운터로 만들면 가용량 16,000 중 800 에서 전체가 멈춘다.

    프로덕션 경로는 `fetch_log.py::DbQuotaTracker`(`API_FETCH_LOG` 집계 기반,
    프로세스 재시작에도 카운트 유지)를 쓴다. 순환 import를 피하려고 구현체는
    이 모듈이 아니라 `fetch_log.py`에 있다 — 이 프로토콜만 여기 남긴다.
    """

    def used_today(self, api: ApiCode) -> int: ...
    def record(self, api: ApiCode) -> None: ...


@dataclass
class InMemoryQuotaTracker:
    """프로세스 메모리 카운터 — **DB 없이 쓰는 폴백(테스트용).**

    한계가 분명하다: 재시작하면 0 으로 돌아가고, 워커가 여러 개면 각자 센다.
    실제 한도는 포털이 계정 단위로 세므로 이 값은 **하한**일 뿐이다.
    프로덕션 경로는 `fetch_log.py::DbQuotaTracker`를 쓴다.
    """

    _counts: dict[tuple[date, ApiCode], int] = field(
        default_factory=lambda: defaultdict(int)
    )

    def used_today(self, api: ApiCode) -> int:
        return self._counts[(date.today(), api)]

    def record(self, api: ApiCode) -> None:
        self._counts[(date.today(), api)] += 1


# ---------------------------------------------------------------------------
# 결과
# ---------------------------------------------------------------------------

ResultStatus = Literal["ok", "no_data", "fetch_failed"]


@dataclass
class TourApiResult:
    """호출 1건의 결과.

    **`no_data` 와 `fetch_failed` 를 구분하는 것이 이 타입의 존재 이유다**
    (`functional-spec.md` R4, TTJ014):

    - `no_data` — 그 지역·기간에 **데이터가 없다**. 정상 응답이다
    - `fetch_failed` — **우리가 못 받아왔다**. 데이터는 있을 수도 있다

    둘을 같이 0 으로 처리하면 "기회 없음"과 "수집 실패"가 화면에서 구분되지 않는다.
    """

    status: ResultStatus
    api: ApiCode
    operation: str
    items: list[dict[str, Any]] = field(default_factory=list)
    total_count: int = 0
    raw_response: dict[str, Any] | None = None  # API_FETCH_LOG.raw_response 에 보존
    result_code: str | None = None
    error_message: str | None = None
    retry_count: int = 0

    @property
    def ok(self) -> bool:
        return self.status == "ok"


# ---------------------------------------------------------------------------
# 클라이언트
# ---------------------------------------------------------------------------


class TourApiClient:
    """공공API 호출기. 재시도·한도·오류코드 해석을 모두 여기서 처리한다."""

    def __init__(
        self,
        quota: QuotaTracker | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._quota = quota or InMemoryQuotaTracker()
        self._client = client
        self._owned_client: httpx.AsyncClient | None = None  # 주입이 없을 때 재사용하는 keep-alive 클라이언트

    async def aclose(self) -> None:
        """내부에서 만든 HTTP 클라이언트를 닫는다(주입받은 클라이언트는 닫지 않는다)."""
        if self._owned_client is not None:
            await self._owned_client.aclose()
            self._owned_client = None

    # -- 공개 API ---------------------------------------------------------

    def remaining_budget(self, api: ApiCode) -> int:
        """이 API 를 오늘 몇 번 더 부를 수 있는지 (정지선까지)."""
        limit = int(settings.DAILY_API_CALL_BUDGET * settings.API_BUDGET_STOP_RATIO)
        return max(0, limit - self._quota.used_today(api))

    async def call(
        self,
        api: ApiCode,
        operation: str,
        params: dict[str, Any] | None = None,
        *,
        num_of_rows: int = 100,
        page_no: int = 1,
    ) -> TourApiResult:
        """공공API 를 한 번 호출한다.

        예외를 던지지 않고 `TourApiResult` 로 돌려주는 것이 기본이다 —
        **배치 전체를 세우지 않기 위해서다** (F-D1). 다만 재시도가 무의미한
        두 경우만 예외로 올린다:

        Raises:
            QuotaExceededError: 한도 소진. 해당 API 수집을 중단해야 한다
            AuthConfigError: 키 설정 오류. 전체를 멈추고 사람이 고쳐야 한다
            UnknownOperationError: 레지스트리에 없는 오퍼레이션 (대개 오타)
        """
        spec = API_REGISTRY[api]
        if operation not in spec.operations:
            raise UnknownOperationError(
                f"{api} ({spec.name}) 에 '{operation}' 오퍼레이션이 없다. "
                f"쓸 수 있는 것: {', '.join(spec.operations)}. "
                f"매뉴얼(docs/reference/tourapi-guides/)에서 이름을 확인하고 "
                f"API_REGISTRY 에 먼저 추가할 것."
            )

        if self.remaining_budget(api) <= 0:
            raise QuotaExceededError(
                f"{api} ({spec.name}) 오늘 예산 소진 "
                f"({self._quota.used_today(api)}/{settings.DAILY_API_CALL_BUDGET}, "
                f"정지선 {settings.API_BUDGET_STOP_RATIO:.0%}). 내일까지 복구되지 않는다."
            )

        url = f"{settings.TOUR_API_BASE_URL}/{spec.path}/{operation}"
        query = {
            # Decoding 키를 넣고 인코딩은 httpx 에 맡긴다 (2장).
            "serviceKey": settings.TOUR_API_SERVICE_KEY,
            "MobileOS": settings.TOUR_API_MOBILE_OS,
            "MobileApp": settings.TOUR_API_MOBILE_APP,
            # **이걸 빼면 XML 이 온다.** 이 API 의 가장 흔한 초기 버그 (2장).
            "_type": "json",
            "numOfRows": num_of_rows,
            "pageNo": page_no,
            **(params or {}),
        }

        return await self._call_with_retry(api, spec, operation, url, query)

    # -- 내부 -------------------------------------------------------------

    async def _call_with_retry(
        self,
        api: ApiCode,
        spec: ApiSpec,
        operation: str,
        url: str,
        query: dict[str, Any],
    ) -> TourApiResult:
        """지수 백오프 재시도 2s → 4s → 8s (F-D1)."""
        last_error: str | None = None
        last_code: str | None = None

        for attempt in range(settings.TOUR_API_MAX_RETRIES):
            if attempt:
                await asyncio.sleep(2**attempt)  # 2, 4, 8

            self._quota.record(api)  # 실패해도 포털은 한 건으로 센다

            try:
                payload = await self._request(url, query)
            except httpx.TimeoutException:
                last_error, last_code = "요청 시간 초과", CODE_TIMEOUT
                continue
            except httpx.HTTPError as exc:
                last_error, last_code = f"HTTP 오류: {exc}", None
                continue
            except ValueError as exc:
                # JSON 파싱 실패 = 십중팔구 XML 이 온 것 (_type=json 누락).
                # 재시도해도 같은 결과라 즉시 끝낸다.
                return TourApiResult(
                    status="fetch_failed", api=api, operation=operation,
                    error_message=f"응답 파싱 실패 (XML 이 왔을 가능성): {exc}",
                    retry_count=attempt,
                )

            code, message = _read_result_code(payload)
            num = _as_int_code(code)

            if num in CODE_AUTH_ERRORS:
                raise AuthConfigError(
                    f"{api} 인증 실패 (코드 {code}: {message}). "
                    f"Decoding 키인지, 활용신청이 승인됐는지 확인한다."
                )
            if num == CODE_QUOTA_EXCEEDED:
                raise QuotaExceededError(
                    f"{api} ({spec.name}) 일일 트래픽 초과 (코드 22). 내일까지 복구 불가."
                )
            if num == CODE_NO_DATA:
                # 오류가 아니다. 그 조건에 데이터가 없을 뿐 (R4).
                return TourApiResult(
                    status="no_data", api=api, operation=operation,
                    raw_response=payload, result_code=code, retry_count=attempt,
                )
            if num in _RETRYABLE_CODES:
                last_error, last_code = message, code
                logger.warning("%s %s 재시도 (코드 %s)", api, operation, code)
                continue
            if num != CODE_SUCCESS and code is not None:
                return TourApiResult(
                    status="fetch_failed", api=api, operation=operation,
                    raw_response=payload, result_code=code,
                    error_message=message, retry_count=attempt,
                )

            items, total = _read_items(payload)
            return TourApiResult(
                status="ok", api=api, operation=operation, items=items,
                total_count=total, raw_response=payload, result_code=code,
                retry_count=attempt,
            )

        # 재시도 소진 — 배치는 여기서 멈추지 않고 다음 대상으로 간다 (F-D1)
        return TourApiResult(
            status="fetch_failed", api=api, operation=operation,
            result_code=last_code, error_message=last_error,
            retry_count=settings.TOUR_API_MAX_RETRIES,
        )

    async def _request(self, url: str, query: dict[str, Any]) -> dict[str, Any]:
        timeout = settings.TOUR_API_TIMEOUT_SEC
        client = self._client
        if client is None:
            if self._owned_client is None:
                self._owned_client = httpx.AsyncClient()
            client = self._owned_client
        resp = await client.get(url, params=query, timeout=timeout)
        resp.raise_for_status()
        try:
            return resp.json()
        except ValueError:
            # **포털 게이트웨이 오류는 `_type=json` 을 붙여도 XML 로만 온다** (7장).
            # 여기서 포기하면 코드 30(미등록 키)·22(한도 초과)가 전부 "파싱 실패" 로
            # 뭉개져 AuthConfigError·QuotaExceededError 가 영영 안 뜬다.
            envelope = _parse_portal_error_xml(resp.text)
            if envelope is None:
                raise
            return envelope


# ---------------------------------------------------------------------------
# 응답 파싱
# ---------------------------------------------------------------------------


def _parse_portal_error_xml(text: str) -> dict[str, Any] | None:
    """포털 게이트웨이의 XML 오류 봉투를 `_read_result_code` 가 읽는 모양으로 바꾼다.

        <OpenAPI_ServiceResponse>
          <cmmMsgHeader>
            <errMsg>SERVICE ERROR</errMsg>
            <returnAuthMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</returnAuthMsg>
            <returnReasonCode>30</returnReasonCode>
          </cmmMsgHeader>
        </OpenAPI_ServiceResponse>

    오류 봉투가 아니면 `None` — 그때는 호출부가 원래의 파싱 실패를 그대로 올린다.
    XML 이면 뭐든 삼키면 안 된다. **정상 응답이 XML 로 온 것(= `_type=json` 누락)은
    설정 실수라 조용히 통과시키면 안 되는 종류의 실패다.**
    """
    if "cmmMsgHeader" not in text:
        return None
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError:
        return None
    header = root.find(".//cmmMsgHeader")
    if header is None:
        return None
    return {"cmmMsgHeader": {child.tag: (child.text or "") for child in header}}


def _read_result_code(payload: dict[str, Any]) -> tuple[str | None, str | None]:
    """`response.header.resultCode` 를 꺼낸다.

    서비스마다 봉투 모양이 조금씩 다르고, 오류는 `header` 없이 `cmmMsgHeader` 로
    오기도 한다. 어느 쪽이든 코드를 찾아낸다.
    """
    header = payload.get("response", {}).get("header") or payload.get("cmmMsgHeader")
    if not isinstance(header, dict):
        return None, None
    code = header.get("resultCode") or header.get("returnReasonCode")
    message = (
        header.get("resultMsg")
        or header.get("returnAuthMsg")
        or header.get("errMsg")
    )
    return (str(code) if code is not None else None), message


def _read_items(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    """`response.body.items.item` 을 리스트로 정규화한다.

    **결과가 1건이면 리스트가 아니라 객체로 온다.** 이 API 의 두 번째로 흔한 버그라
    항상 리스트로 맞춰서 돌려준다. 0건이면 `items` 가 빈 문자열인 경우도 있다.
    """
    body = payload.get("response", {}).get("body", {})
    items = body.get("items")
    if not items:  # None 또는 "" — 0건
        return [], int(body.get("totalCount") or 0)

    item = items.get("item") if isinstance(items, dict) else items
    if item is None:
        return [], int(body.get("totalCount") or 0)
    if isinstance(item, dict):
        item = [item]
    return list(item), int(body.get("totalCount") or len(item))
