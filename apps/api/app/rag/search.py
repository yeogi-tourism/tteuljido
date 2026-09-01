"""F-R3 메타데이터 필수(hard) 필터 (TTJ028).

`build_evidence_package`(F-R6, TTJ031)가 이 함수를 1단계로 호출할 예정이다
(`evidence.py::build_evidence_package` docstring "처리 순서" 1). 이 세션은 그
파이프라인 중 **1단계만** 구현한다 — 하이브리드 검색(F-R4, TTJ029)·리랭킹(F-R5,
TTJ030)은 손대지 않는다.

## 무엇에 필터를 거는가

`PLACE_CHUNK`에 직접 건다 — TTJ026이 `region_id`·`lang`을 `place`로부터
비정규화해 둔 이유가 정확히 이 필터 성능이다(`app/rag/models.py::PlaceChunk`
docstring 판단 1: "검색 경로마다 매번 `place` 조인을 강제하지 않기 위해"). 지역·
언어는 청크 자체 컬럼으로 `place` 조인 없이 걸린다.

반려동물·무장애는 다르다 — `PLACE_CHUNK`엔 검증 여부(`verified`)가 없다.
`collect_chunks.py::_fetch_place_theme_rows`가 `place_id`로만 `PLACE_THEME`을
읽고 `verified`로 거르지 않기 때문에(실측 확인, 아래 판단 2), 테마 청크는 검증
여부와 무관하게 전부 만들어진다. 그래서 이 필터만 `place_theme`과 **상관
서브쿼리(EXISTS)로 조인**한다.

## 판단 1 — 장소 단위로 거른다, 청크 단위가 아니다

같은 장소가 소개문 청크 1개 + 테마 청크 여러 개(예: 캠핑·걷기)를 가질 수 있다.
`barrierFree=True`인데 그 장소에 검증된 `무장애` 태그가 없으면, 그 장소의
**모든** 청크(소개문 포함)가 결과에서 빠져야 한다 — "무장애 아닌 곳의 캠핑
설명"만 남기는 건 F-R3 의도("무장애 조건을 위반하는 장소가 결과에 없음")를
반쪽만 지키는 것이다. 그래서 청크 자신의 `theme` 컬럼(테마 청크만 값이 있고
소개문 청크는 NULL이라 이걸로는 소개문 청크를 절대 못 거른다)을 직접 비교하지
않고, `EXISTS(PLACE_THEME WHERE place_id = 이 청크의 place_id AND theme = ...
AND verified)`로 **장소 단위** EXISTS를 건다.

## 판단 2 — 실측: 지금 이 DB에선 verified가 전부 True다

`PlaceTheme.verified`는 공공API 출처가 있는 행만 만들어지므로(모델 docstring)
현재 전량 `True`다(로컬 DB 594청크 원본 `place_theme` 전수 확인, 아래 검증
스크립트) — 즉 지금 실행하면 이 EXISTS 조건은 "검증됐는지"가 아니라 "그 테마
태그 자체가 있는지"와 사실상 같다. 그래도 조건을 없애지 않는다 — TTJ038(추론
태깅)이 `verified=false` 행을 만들기 시작하면 이 필터가 그 즉시 의도대로 걸러야
하고, 지금 없애면 그때 다시 만들어야 한다.

## 판단 3 — lang 필터는 지금 항상 통과한다

TTJ026 스코프가 국문만(`lang="ko"`)이라 `PLACE_CHUNK.lang`은 현재 전량 `"ko"`다.
`EvidenceRequest.lang` 기본값도 `"ko"`라 이 필터는 지금 자명하게 항상 통과다 —
**지우지 않는다.** TTJ056(다국어 매칭)이 `lang != "ko"` 청크를 만들기 시작하면
이 조건이 그 즉시 의미를 갖는다. 실측(로컬 DB): `SELECT DISTINCT lang FROM
place_chunk` → `{"ko"}` 1개뿐임을 확인.

## 판단 4 — 지역 없음은 예외가 아니라 빈 결과

`regionCode`가 `REGION`에 없으면(오타·미시딩 코드) 이 함수는 예외를 던지지
않고 빈 `Select`(`WHERE false()`)를 돌려준다 — `trends/service.py::_find_region`
(TTJ017)이 `NotFound`를 던지는 것과 다른 선택이다. 이유: `trends`는 지역 1곳을
**단수 리소스로 조회**하지만, 이 필터는 F-R6(`build_evidence_package`)의 1단계일
뿐이고 그 함수의 계약(`evidence.py` docstring)은 "후보 0건 → `EvidenceUnavailable`"
이지 예외가 아니다 — TTJ023이 같은 이유로 목록 필터에서 404 대신 빈 배열을 택한
것과 같은 원칙(`checklist-team1.md` TTJ023 절). "왜 0건인지"(reason:
`region_not_collected` vs `no_match`)를 가리는 건 TTJ031(`build_evidence_package`)
몫으로 남긴다 — 이 함수는 그 구분에 필요한 재료(지역 존재 여부)를 감추지 않도록
그냥 빈 결과만 돌려준다.

## 함수 시그니처

`(db: Session, request: EvidenceRequest)` — `evidence.py::build_evidence_package`,
`get_replacement_candidates`와 동일하다. TTJ031에서 이 함수를 그대로 호출부에
꽂을 수 있게 미리 맞춰 뒀다(`checklist-team1.md` TTJ028 지시 3).

실행(`db.scalars(...)`)은 하지 않고 `Select`를 돌려준다 — TTJ029가 이 위에
키워드(FTS)/벡터 순위 조건을 더 걸어야 하는데, 여기서 실행까지 하면 이미 뽑힌
행에 순위만 매기는 형태가 되어 DB가 아니라 애플리케이션 레벨에서 재필터링하는
모양이 된다(이 작업의 스코프 제한 — "애플리케이션 레벨 필터링으로 우회하지 말 것"
—과 어긋난다). 대신 실행까지 하는 `filter_chunks()`를 검증·단독 호출용으로
따로 둔다.
"""

from __future__ import annotations

from sqlalchemy import Select, exists, false, select
from sqlalchemy.orm import Session

from app.places.models import PlaceTheme
from app.rag.models import PlaceChunk
from app.rag.schema import EvidenceRequest
from app.regions.models import Region

__all__ = ["apply_hard_filters", "filter_chunks", "THEME_BARRIER_FREE", "THEME_PET_ALLOWED"]

THEME_BARRIER_FREE = "무장애"
THEME_PET_ALLOWED = "반려동물"


def apply_hard_filters(db: Session, request: EvidenceRequest) -> Select:
    """F-R3 필수(hard) 필터가 걸린 `PLACE_CHUNK` `Select`.

    지역·반려동물·무장애·언어 넷 다 SQL `WHERE`(EXISTS 포함)로 배제한다 —
    위반 장소가 결과 집합 자체에 없다(애플리케이션에서 사후 필터링하지 않는다).
    소프트 삭제(`deleted_at IS NOT NULL`)된 청크도 항상 제외한다(F-R2 "검색 대상
    제외" 완료 조건, `PlaceChunk` 모델 docstring).

    테마(`request.themes`)·관광 유형(`request.categories`)은 F-R3 선호(soft)
    조건이라 여기서 배제하지 않는다 — F-R5 리랭킹(TTJ030) 가산점 몫으로 그대로
    둔다.
    """
    stmt: Select = select(PlaceChunk).where(PlaceChunk.deleted_at.is_(None))

    region = db.scalar(select(Region).where(Region.ldong_code == request.regionCode))
    if region is None:
        return stmt.where(false())  # 판단 4 — 예외 대신 빈 결과

    stmt = stmt.where(PlaceChunk.region_id == region.id)
    stmt = stmt.where(PlaceChunk.lang == request.lang)  # 판단 3 — 지금은 항상 참(ko만 존재)

    if request.barrierFree:
        stmt = stmt.where(_verified_theme_exists(THEME_BARRIER_FREE))
    if request.petAllowed:
        stmt = stmt.where(_verified_theme_exists(THEME_PET_ALLOWED))

    return stmt


def _verified_theme_exists(theme_name: str):
    """이 청크가 속한 장소(`PLACE_CHUNK.place_id`)가 `theme_name`에 대해 검증된
    태그(`PLACE_THEME.verified=true`)를 갖는지 (판단 1·2). 상관 서브쿼리 —
    `PlaceChunk`는 바깥 `Select`의 FROM에서 자동 상관(correlate)된다."""
    return exists(
        select(PlaceTheme.id).where(
            PlaceTheme.place_id == PlaceChunk.place_id,
            PlaceTheme.theme == theme_name,
            PlaceTheme.verified.is_(True),
        )
    )


def filter_chunks(db: Session, request: EvidenceRequest) -> list[PlaceChunk]:
    """`apply_hard_filters`를 실행해 실제 청크 목록을 돌려준다.

    TTJ029가 이 위에 검색(FTS·벡터)을 얹기 전까지, 검증 스크립트와 단독 호출용.
    """
    return list(db.scalars(apply_hard_filters(db, request)))
