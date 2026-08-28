"""이슈 #14 요청형 기획 계약 fixture.

실제 DB·공공 API·Gemini를 호출하지 않고도 스키마와
RAG 공급 경계를 검증할 수 있도록 결정적인 값만 사용한다.
"""

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

from app.proposals.schema import Conditions
from app.rag.schema import EvidencePackage, EvidencePlace
from app.shared.evidence_schema import Evidence

FETCHED_AT = datetime(2026, 8, 28, 9, 0, tzinfo=timezone.utc)


def conditions_fixture() -> Conditions:
    """현재 법정동 코드를 사용하는 곡성 무장애·걷기 조건."""

    return Conditions(
        ldongCode="12720",
        regionLabel="전남 곡성군",
        nights=0,
        days=1,
        themes=["무장애", "걷기"],
        audience="가족 여행객",
        mustPlaces=["섬진강 기차마을"],
        flags={
            "무장애": True,
            "음식": True,
        },
    )


def evidence_package_fixture() -> EvidencePackage:
    """곡성 정상 근거 패키지."""

    places = [
        EvidencePlace(
            contentId="2733967",
            name="섬진강 기차마을",
            category="관광지",
            summary="증기기관차 체험과 장미공원을 함께 둘러볼 수 있다.",
            themes=["무장애"],
            lat=35.2820,
            lng=127.2921,
            sourceApi="무장애 여행 정보",
            fetchedAt=FETCHED_AT,
            constraints=["운영시간 미확인"],
            rerankScore=0.91,
            dataCompleteness=0.84,
            isCentralPlace=True,
            isDispersionCandidate=False,
            concentrationRisk=1.10,
            evidences=[
                Evidence(
                    evidenceId="ev-gokseong-001",
                    sourceApi="무장애 여행 정보",
                    fetchedAt=FETCHED_AT,
                    note="운영시간은 방문 전 확인 필요",
                )
            ],
        ),
        EvidencePlace(
            contentId="2612345",
            name="곡성 침실습지",
            category="관광지",
            summary="섬진강변 습지의 생태 탐방로를 걷는 코스다.",
            themes=["걷기"],
            lat=35.2447,
            lng=127.2698,
            sourceApi="국문 관광정보",
            fetchedAt=FETCHED_AT,
            constraints=["무장애 여부 미확인", "실제 이동시간 미확인"],
            rerankScore=0.72,
            dataCompleteness=0.52,
            isCentralPlace=False,
            isDispersionCandidate=True,
            concentrationRisk=None,
            evidences=[
                Evidence(
                    evidenceId="ev-gokseong-002",
                    sourceApi="국문 관광정보",
                    fetchedAt=FETCHED_AT,
                    note="무장애·이동시간 정보 미제공",
                )
            ],
        ),
    ]

    return EvidencePackage(
        places=places,
        evidenceIds=["ev-gokseong-001", "ev-gokseong-002"],
        totalCandidates=2,
        truncated=False,
        estimatedTokens=240,
    )


def valid_candidate_set_payload() -> dict[str, Any]:
    """LLM 정상 응답을 가정한 상품 후보 3안 JSON."""

    course_item = {
        "id": "item-001",
        "day": 1,
        "slot": "오전",
        "contentId": "2733967",
        "placeName": "섬진강 기차마을",
        "category": "관광지",
        "evidence": {
            "evidenceId": "ev-gokseong-001",
            "sourceApi": "무장애 여행 정보",
            "reason": "곡성의 대표 체험 관광지",
            "role": "중심 관광지",
            "themeFit": [
                {"theme": "무장애", "ok": True},
                {"theme": "걷기", "ok": None},
            ],
            "fetchedAt": FETCHED_AT.isoformat(),
            "note": "걷기 테마 충족 여부 미확인",
        },
        "evidenceIds": ["ev-gokseong-001"],
        "unverified": ["운영시간", "걷기 테마"],
    }

    candidates = []
    for candidate_id, candidate_type, label, recommended in (
        ("cand-a", "대표 관광지형", "A 대표관광지형", True),
        ("cand-b", "체류시간 연장형", "B 체류연장형", False),
        ("cand-c", "방문 분산형", "C 분산형", False),
    ):
        item = deepcopy(course_item)
        item["id"] = f"{candidate_id}-item-001"
        candidates.append(
            {
                "id": candidate_id,
                "type": candidate_type,
                "label": label,
                "concept": "곡성의 자연과 체험을 연결한 당일 코스",
                "placeCount": 1,
                "staysIncluded": False,
                "dispersion": "중간",
                "dispersionScore": 70,
                "dataCoverage": 84,
                "recommended": recommended,
                "preview": [item],
            }
        )

    return {"candidates": candidates}


def invalid_candidate_set_payload() -> dict[str, Any]:
    """contentId와 evidenceIds가 누락된 JSON 스키마 위반 응답."""

    payload = valid_candidate_set_payload()
    invalid_item = payload["candidates"][0]["preview"][0]
    del invalid_item["contentId"]
    invalid_item["evidenceIds"] = []
    return payload
