"""공통 근거(Evidence) 객체 — `api-contract.md` 0장.

모든 추천 결과(지역/장소/테마)에 붙는다. **근거 없는 값은 사용자에게 내보내지 않는다**
(TTJ032, TTJ058 / `functional-spec.md` R1).

팀원1·팀원2가 함께 쓰는 파일이다. 혼자 바꾸지 않는다 (`checklist-team1.md` 3장).
"""

from datetime import datetime

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    """어떤 값이 '어느 공공API에서 언제 온 것인지'를 말한다.

    `note` 는 **확인되지 않은 것을 확인된 것처럼 만들지 않기 위해** 있다
    (`functional-spec.md` R2). 예: "실제 이동시간 미확인 — 담당자 확인 필요".
    """

    evidenceId: str = Field(description="`LLM_RUN_LOG.evidence_ids` 에 그대로 기록된다")
    sourceApi: str = Field(description="A1~A16 중 출처. 예: '국문 관광정보'")
    fetchedAt: datetime = Field(description="수집 시각 (ISO 8601)")
    note: str | None = Field(
        default=None,
        description="미확인 사항. 값이 있으면 화면에 '확인 필요'로 노출된다",
    )
