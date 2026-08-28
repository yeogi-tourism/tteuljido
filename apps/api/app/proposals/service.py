"""요청형 기획 서비스의 RAG 근거 공급 경계
상품 생성 코드가 RAG 내부 구현을 직접 알지 않도록,
근거 패키지 호출과 검증을 이 파일에 격리

실제 RAG가 준비되기 전에는 같은 호출 규격의 fixture provider를
주입해 서비스 계층을 실행할 수 있다.
"""

from collections.abc import Callable
from typing import NoReturn

from sqlalchemy.orm import Session

from app.proposals.schema import Conditions
from app.rag.evidence import build_evidence_package
from app.rag.schema import (
    EvidencePackage,
    EvidenceRequest,
    EvidenceUnavailable,
)
from app.shared.exceptions import (
    UpstreamApiError,
    ValidationFailed,
)

EvidenceProvider = Callable[
    [Session, EvidenceRequest],
    EvidencePackage | EvidenceUnavailable,
]

# 1. 검색용 자연어 조립 함수 : Conditions를 받아서 RAG 검색에 사용할 자연어 검색문을 만드는 함수
def _build_evidence_query(conditions: Conditions) -> str:
    """ 확정 조건을 RAG 하이브리드 검색용 문자열로 조립한다.

    사용자 원문이 없어도 지역/테마/대상/필수 장소를 검색어에
    반영할 수 있도록 한다. 없는 값은 임의로 채우지 않는다
    """

    parts: list[str] = [
        conditions.regionLabel,
        *conditions.themes,  # 리스트 해체
    ]

    if conditions.audience.strip():
        parts.append(conditions.audience.strip())

    if conditions.mustPlaces:
        parts.append(
            "필수 장소: " + ", ".join(conditions.mustPlaces)
        )

    if conditions.flags.lodging:
        parts.append("숙박 포함")

    if conditions.flags.food:
        parts.append("음식 포함")

    if conditions.flags.experience:
        parts.append("체험 포함")

    if conditions.flags.indoorAlternative:
        parts.append("실내 대체 장소")

    return " ".join(parts)

# 2. Conditions -> EvidenceRequest 변환 함수: Proposal 쪽 데이터인 Conditions를 RAG가 이해하는 EvidenceRequest로 변환
def build_evidence_request(
        conditions: Conditions,
) -> EvidenceRequest:
    """프론트에서 확정한 조건을 기존 RAG 요청 계약으로 변환"""

    return EvidenceRequest(
        regionCode = conditions.ldongCode,
        petAllowed= (
            True
            if conditions.flags.pet
            else None
        ),
        barrierFree=(
            True
            if conditions.flags.barrierFree
            else None
        ),
        themes=list(conditions.themes),
        query=_build_evidence_query(conditions),
        limit=30,
    )

# 3. EvidenceUnavailable 예외 반환
def _raise_evidence_unavailable(
        unavailable: EvidenceUnavailable,
) -> NoReturn:
    """RAG의 정상적인 '근거 없음' 결과를 공통 API 예외로 변환한다"""

    if unavailable.reason == "fetch_failed":
        raise UpstreamApiError(
            "관광 정보를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요."
        )

    if unavailable.reason == "region_not_collected":
        raise ValidationFailed(
            unavailable.message
            or "아직 관광정보를 제공하지 않는 지역입니다.",
            field="ldongCode",
            )

    if unavailable.reason == "no_match":
        message = unavailable.message or (
            "조건을 만족하는 장소를 찾지 못했습니다. "
            "필수 조건을 줄여 다시 시도해 주세요."
        )

        if unavailable.unmetConditions:
            message += (
                    " 확인이 필요한 조건: "
                    + ", ".join(unavailable.unmetConditions)
            )

        raise ValidationFailed(
            message,
            field="conditions",
        )

    # Literal 타입 밖의 값이 런타임에 들어온 경우를 방어한다.
    raise UpstreamApiError(
        "근거 데이터의 상태를 확인할 수 없습니다."
    )

# 4. 근거 패키지 내부 계약 검증
def _validate_evidence_package(
        package: EvidencePackage,
) -> EvidencePackage:
    """근거 패키지가 상품 생성에 안전한 최소 계약을 지키는지 검사한다."""

    if not package.places:
        raise UpstreamApiError(
            "근거 장소가 없는 패키지가 반환되었습니다."
        )

    package_evidence_ids = set(package.evidenceIds)

    if not package_evidence_ids:
        raise UpstreamApiError(
            "근거 ID가 없는 패키지가 반환되었습니다."
        )

    for place in package.places:
        place_evidence_ids = {
            evidence.evidenceId
            for evidence in place.evidences
        }

        if not place_evidence_ids:
            raise UpstreamApiError(
                f"장소 근거가 누락되었습니다: {place.contentId}"
            )

        missing_ids = (
                place_evidence_ids
                - package_evidence_ids
        )

        if missing_ids:
            raise UpstreamApiError(
                "장소 근거 ID가 패키지 evidenceIds에 포함되어 있지 않습니다."
            )

    return package

# 5. 서비스의 단일 진입점
def get_evidence_package(
        db: Session,
        conditions: Conditions,
        *,
        provider: EvidenceProvider | None = None,
) -> EvidencePackage:
    """상품 생성에 사용할 검증된 근거 패키지를 반환한다.

    provider를 생략하면 실제 RAG 진입점인
    build_evidence_package()를 사용한다

    테스트에서는 네트워크나 실제 검색을 호출 하지 않도록
    fixture provider를 주입한다.
    """
    evidence_request = build_evidence_request(conditions)
    selected_provider = provider or build_evidence_package

    result = selected_provider(
        db,
        evidence_request,
    )

    if isinstance(result, EvidenceUnavailable):
        _raise_evidence_unavailable(result)

    return _validate_evidence_package(result)
