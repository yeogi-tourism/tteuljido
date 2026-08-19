"""장소 마스터·중심·연관·테마
(`PLACE` · `PLACE_HUB` · `PLACE_RELATION`, TTJ009 / `PLACE_THEME`, TTJ010) —

`data-model.md` PLACE / PLACE_THEME / PLACE_RELATION 장.

**세 테이블로 나눈 이유 — 실측 근거가 있다 (2026-08-18).**

A1(국문 관광정보)과 A4·A5(중심·연관 관광지)는 **서로 다른 장소 식별 체계**를 쓴다.
A1은 숫자 `contentId`, A4·A5는 32자리 해시(`hubTatsCd`/`tAtsCd`)다. 매뉴얼에도
"조인되지 않는다"고 적혀 있어 명칭 매칭이 필요한데, **실측해 보니 명칭 매칭률 자체가
낮다**:

| 대상 (baseYm 202607) | A1 title 정확매칭 |
|---|---|
| A4 중심 관광지 100곳 (춘천) | 35 / 100 |
| A5 중심 관광지 (춘천 40 / 곡성 6) | 28 / 40 · 2 / 6 |
| A5 연관 관광지, 같은 시군구 (춘천) | 93 / 417 |

정규화를 강화해도(브랜치 `A/B` 앞부분만, 괄호 제거) 춘천 연관은 93→102 로 거의 안
오른다. **표기 문제가 아니라 커버리지 차이다** — A4·A5 는 티맵 내비 데이터라 동네
식당·카페·버스터미널·골프장까지 들어 있고, A1(춘천 421건)에는 그런 장소가 애초에 없다.

그래서:

1. **`PLACE` 는 A1 전용 마스터로 둔다.** `content_id` 는 `NOT NULL UNIQUE` 다 —
   이 컬럼이 TTJ032(LLM 생성 장소 검증)의 유일한 검증 키이므로, 여기에 출처가 다른
   장소를 섞으면 "PLACE 에 있으니 실재한다"는 보장이 깨진다.
2. **`PLACE_RELATION`·`PLACE_HUB` 의 `place_id` 계열 FK 는 nullable 이다.**
   NOT NULL 로 잡으면 위 표대로 데이터의 3/4가 저장 단계에서 사라진다. 대신 **A4·A5
   원본 식별자(32자리 코드)와 명칭을 그대로 함께 저장**해서, 매칭이 안 된 행도 잃지
   않는다. TTJ013(중복 제거)에서 매칭 로직이 좋아지면 **재수집 없이 UPDATE 만으로**
   FK 를 채울 수 있다.
3. 그래도 **"중심 관광지에서 연관 후보 역추적"(TTJ009 완료 기준)은 항상 된다** —
   `center_tats_cd` 가 언제나 채워지고 인덱스가 걸려 있기 때문이다. PLACE 로 이어지는
   경로는 매칭된 행에 한해 추가로 열린다.

**A4 를 `PLACE_HUB` 로 따로 둔 이유.** A4 는 "이 시군구에서 몇 번째로 중심이 되는
관광지인가"(1~100위)라는 **지역 단위 순위**라 A5 의 장소:장소 관계와 축이 다르다.
실측상 A4 중심 100곳과 A5 중심 40곳의 교집합은 25곳뿐이라(춘천) 한쪽으로 합칠 수도
없다. 게다가 **곡성군은 A4 가 0건인데 A5 는 168건**이다 — A4 에 의존해 중심을 정하면
소규모 군은 연관 관계가 통째로 사라진다. 두 API 는 독립적으로 적재하고, 쓰는 쪽에서
합친다.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class Place(Base):
    """A1(국문 관광정보) 장소 1건. `content_id` 가 중복 제거·존재 검증의 1순위 키다.

    `areaBasedList2` 목록 응답이 주는 필드만 담는다. 개요·이용시간 같은 상세는
    `detailCommon2`/`detailIntro2` 몫이고 RAG 청크(TTJ026)에서 다룬다. 목록 응답의
    전량 원본은 `API_FETCH_LOG.raw_response` 에 그대로 남아 있으므로, 여기 없는
    필드가 나중에 필요해져도 재수집이 필요 없다.

    `first_image`/`cpyrht_div_cd` 는 목록이 주는 **대표 이미지 1장**이다. 사진 세트
    전체는 TTJ011 의 `PLACE_MEDIA` 가 맡는다 — 저작권 구분을 여기에도 두는 이유는
    카드·목록에서 대표 이미지를 쓸 때 `Type3`(변경 금지) 판정이 바로 필요하기
    때문이다(TTJ053~057).
    """

    __tablename__ = "place"
    __table_args__ = (
        Index("ix_place_region_category", "region_id", "category"),
        Index("ix_place_name_normalized", "name_normalized"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    region_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("region.id", ondelete="CASCADE"), index=True
    )
    fetch_log_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("api_fetch_log.id", ondelete="RESTRICT")
    )

    content_id: Mapped[str] = mapped_column(String(20), unique=True)  # TTJ032 검증 키
    content_type_id: Mapped[str] = mapped_column(String(4))  # 12/14/28/32/39 원본 보존
    category: Mapped[str] = mapped_column(String(8))  # 관광지 | 음식 | 숙박 | 체험

    name: Mapped[str] = mapped_column(String(200))
    # A4·A5 명칭 매칭용 정규화 키 (`app/places/naming.py`). 유사도 중복 제거의 보조 기준이기도 하다(TTJ013)
    name_normalized: Mapped[str] = mapped_column(String(200))

    addr1: Mapped[str | None] = mapped_column(String(300), nullable=True)
    addr2: Mapped[str | None] = mapped_column(String(200), nullable=True)
    tel: Mapped[str | None] = mapped_column(String(100), nullable=True)

    lat: Mapped[Decimal | None] = mapped_column(Numeric(12, 8), nullable=True)   # mapy
    lng: Mapped[Decimal | None] = mapped_column(Numeric(12, 8), nullable=True)   # mapx

    first_image: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cpyrht_div_cd: Mapped[str | None] = mapped_column(String(10), nullable=True)  # Type1 | Type3

    # 신분류체계 (구 cat1~3 은 26년 폐기 예정이라 저장하지 않는다 — external-api-spec.md 5장)
    lcls_systm1: Mapped[str | None] = mapped_column(String(10), nullable=True)
    lcls_systm2: Mapped[str | None] = mapped_column(String(10), nullable=True)
    lcls_systm3: Mapped[str | None] = mapped_column(String(12), nullable=True)

    # 원본 문자열 그대로(YYYYMMDDHHMMSS). TTJ016 증분 갱신(`areaBasedSyncList2`)의 기준값이라
    # 날짜로 파싱해 저장하지 않는다 — 되돌려 보낼 때 형식이 어긋나는 걸 막는다.
    modified_time: Mapped[str | None] = mapped_column(String(14), nullable=True)

    merged_from_ids: Mapped[list[Any] | None] = mapped_column(JSONB, nullable=True)  # TTJ013
    data_completeness: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)  # TTJ014

    last_fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PlaceHub(Base):
    """A4 — 그 시군구의 중심 관광지 순위 1건 (`baseYm` 기준 1~100위).

    출처가 티맵 내비게이션 데이터라 A1 과 장소 체계가 다르다. `hub_tats_cd`(32자리)가
    이 테이블의 사실상 식별자이고, `place_id` 는 명칭 매칭에 성공했을 때만 채워진다
    (모듈 docstring 참고).

    **`base_ym` 을 유니크 키에 넣는 이유:** A4·A5 는 월 1회(매월 8일) 갱신이고 값이
    달마다 바뀐다. 덮어쓰면 "지난달엔 몇 위였나"를 잃는다 — 순위 변동 자체가 TTJ021
    (방문 분산 기회)의 입력이다.
    """

    __tablename__ = "place_hub"
    __table_args__ = (
        UniqueConstraint("base_ym", "region_id", "hub_tats_cd", name="uq_place_hub_ym_region_tats"),
        Index("ix_place_hub_region_ym_rank", "region_id", "base_ym", "hub_rank"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    region_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("region.id", ondelete="CASCADE"), index=True
    )
    fetch_log_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("api_fetch_log.id", ondelete="RESTRICT")
    )
    # 매칭 성공 시에만 채워진다. 실측 매칭률 35/100 (춘천) — NOT NULL 로 잡으면 65%가 사라진다
    place_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("place.id", ondelete="SET NULL"), nullable=True, index=True
    )

    base_ym: Mapped[str] = mapped_column(String(6))  # YYYYMM
    hub_tats_cd: Mapped[str] = mapped_column(String(32))
    hub_name: Mapped[str] = mapped_column(String(200))
    hub_name_normalized: Mapped[str] = mapped_column(String(200), index=True)
    hub_rank: Mapped[int] = mapped_column(Integer)

    lcls_name: Mapped[str | None] = mapped_column(String(20), nullable=True)  # 관광지 | 숙박 | 음식
    mcls_name: Mapped[str | None] = mapped_column(String(20), nullable=True)  # 문화관광 · 레저스포츠 …

    lat: Mapped[Decimal | None] = mapped_column(Numeric(12, 8), nullable=True)  # mapY
    lng: Mapped[Decimal | None] = mapped_column(Numeric(12, 8), nullable=True)  # mapX

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    place: Mapped["Place | None"] = relationship()


class PlaceRelation(Base):
    """A5 — "중심 관광지 X 와 함께 방문되는 장소 Y" 1건 (TTJ009, TTJ021).

    **방향이 있다.** `center_*` → `related_*` 이며 역은 성립하지 않는다(실측: 중심
    40곳 중 31곳이 다른 중심의 연관으로도 등장하지만 순위는 서로 다르다).

    **`rank` 는 유형별이 아니라 중심별 통합 순위다 [실측 2026-08-18].** 매뉴얼과
    포털 설명은 "관광·음식·숙박별 각 50위"라고 읽히지만, 실제 응답은 중심 하나당
    `rlteRank` 1~50 이 **유형에 관계없이 유일**하다(춘천 1,398행에서 (중심, 순위)
    중복 0건). 즉 유형별로 50개씩 150개가 아니라, 유형이 섞인 통합 50위다 —
    중심당 평균 35행(춘천), 28행(곡성).

    `related_region_id` 가 **다른 시군구를 가리킬 수 있다.** 실측: 춘천 118/1,398,
    곡성 **101/168**(60%!)이 타 시군구 연관이다. 곡성처럼 작은 지역일수록 인접
    지역과 묶이므로, 이 필드를 버리면 TTJ021 방문 분산 제안이 지역 경계에 갇힌다.
    """

    __tablename__ = "place_relation"
    __table_args__ = (
        UniqueConstraint(
            "base_ym", "center_tats_cd", "related_tats_cd",
            name="uq_place_relation_ym_center_related",
        ),
        Index("ix_place_relation_center_cd", "center_tats_cd"),
        Index("ix_place_relation_center_place", "center_place_id"),
        Index("ix_place_relation_region_ym", "region_id", "base_ym"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    # 이 관계를 어느 시군구를 조회해서 얻었는지 = 중심 관광지가 속한 지역
    region_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("region.id", ondelete="CASCADE"), index=True
    )
    fetch_log_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("api_fetch_log.id", ondelete="RESTRICT")
    )

    base_ym: Mapped[str] = mapped_column(String(6))

    # -- 중심 (원본이 정본, PLACE 는 매칭되면 연결) --
    center_tats_cd: Mapped[str] = mapped_column(String(32))
    center_name: Mapped[str] = mapped_column(String(200))
    center_name_normalized: Mapped[str] = mapped_column(String(200))
    center_place_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("place.id", ondelete="SET NULL"), nullable=True
    )

    # -- 연관 --
    related_tats_cd: Mapped[str] = mapped_column(String(32))
    related_name: Mapped[str] = mapped_column(String(200))
    related_name_normalized: Mapped[str] = mapped_column(String(200))
    related_place_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("place.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # 연관 장소가 속한 시군구. 타 지역일 수 있고, REGION 에 없으면 NULL 이 되지만
    # 원본 코드(`related_signgu_cd`)는 그대로 남는다
    related_region_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("region.id", ondelete="SET NULL"), nullable=True, index=True
    )
    related_signgu_cd: Mapped[str | None] = mapped_column(String(5), nullable=True)

    rank: Mapped[int] = mapped_column(Integer)
    relation_type: Mapped[str] = mapped_column(String(10))   # 관광지 | 음식 | 숙박 (rlteCtgryLclsNm)
    category_mid: Mapped[str | None] = mapped_column(String(20), nullable=True)   # rlteCtgryMclsNm
    category_small: Mapped[str | None] = mapped_column(String(30), nullable=True)  # rlteCtgrySclsNm

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PlaceTheme(Base):
    """테마 태그 1건 (`PLACE_THEME`, TTJ010 · TTJ020 · TTJ028).

    출처는 다섯 API 다 — A6 무장애 · A7 캠핑 · A8 걷기 · A11 웰니스 · A16 반려동물.
    **테마를 우리가 판정하지 않는다.** 그 서비스에 실렸다는 사실 자체가 태그의 근거이고,
    `source_api` 없이 만들어지는 행은 없다. LLM 이 "여기는 웰니스 느낌"이라고 붙이는
    경로는 존재하지 않는다 (`external-api-spec.md` A6~A16 절).

    **`place_id` 가 nullable 인 이유는 `PLACE_RELATION` 과 다르다 [실측 2026-08-19].**
    A4·A5 는 매칭률 25% 가 상한이었지만, 여기는 출처가 두 부류로 갈린다:

    | 출처 | 장소 식별자 | PLACE 매칭 (춘천·곡성 실측) |
    |---|---|---|
    | A6 무장애 | A1 과 **같은** `contentid` | 112/126 · 21/22 |
    | A11 웰니스 | 〃 (`contentId`) | 3/3 (춘천) |
    | A16 반려동물 | 〃 (`contentid`) | 22/75 |
    | A7 고캠핑 | **다른 ID 공간** (`contentId` 최대 102326) | **0/3,090** |
    | A8 두루누비 | 없음 (`crsIdx` 는 코스 ID) | 구조적으로 0 |

    **A6·A11·A16 의 미매칭은 전부 `PLACE` 가 애초에 안 담는 관광타입이다.** 춘천 A6
    126건 중 못 붙은 14건 = `contenttypeid=38`(쇼핑) 14건과 정확히 일치하고, A16 은
    75건 중 53건이 쇼핑이다(`collect_places.py` 설계 결정 3에서 12·14·28·32·39 만
    적재). 즉 **명칭 매칭이 필요 없고 매칭률 손실도 없다** — `contentId` 직결이다.

    반대로 **A7·A8 은 어떤 수를 써도 `PLACE` 에 못 붙는다.** A7 의 `contentId` 는
    고캠핑 자체 일련번호라 A1 과 겹치지 않고(실측 3,090건 전량 미매칭), A8 은 장소가
    아니라 코스다. 그래서 이 두 출처의 행은 `place_id` 가 **항상 NULL** 이고, 대신
    `source_name`·`lat`/`lng`·`detail` 로 그 자체가 하나의 장소·코스 정보가 되게 한다.

    `region_id` 도 nullable 이다 — A7 은 `sigunguNm` 이 빈 값인 행이 41/3,090 있고
    (세종의 읍면동 표기 포함), 이들은 지역을 특정할 수 없다. 버리지 않고 원본 표기
    (`source_area_name`·`source_sigungu_name`)를 남긴다.
    """

    __tablename__ = "place_theme"
    __table_args__ = (
        # 같은 장소가 여러 테마를 가질 수 있다(무장애이면서 반려동물 동반 가능).
        # 그래서 유니크는 장소가 아니라 **(테마, 출처, 출처 식별자)** 다.
        UniqueConstraint(
            "theme", "source_api", "source_content_id",
            name="uq_place_theme_theme_source_content",
        ),
        Index("ix_place_theme_theme_verified", "theme", "verified"),  # TTJ028 메타 필터
        Index("ix_place_theme_region_theme", "region_id", "theme"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    # A7 의 지역 표기 결손(41/3,090) 때문에 nullable. 원본 표기는 아래에 남는다
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("region.id", ondelete="CASCADE"), nullable=True, index=True
    )
    place_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("place.id", ondelete="SET NULL"), nullable=True, index=True
    )
    fetch_log_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("api_fetch_log.id", ondelete="RESTRICT")
    )

    theme: Mapped[str] = mapped_column(String(10))       # 무장애 | 캠핑 | 걷기 | 웰니스 | 반려동물
    source_api: Mapped[str] = mapped_column(String(4))   # A6 | A7 | A8 | A11 | A16
    # A6·A11·A16 = contentId(A1 체계) · A7 = 고캠핑 자체 ID · A8 = crsIdx(코스 ID)
    source_content_id: Mapped[str] = mapped_column(String(40))

    source_name: Mapped[str] = mapped_column(String(200))
    source_name_normalized: Mapped[str] = mapped_column(String(200))

    # A7·A8 처럼 지역이 이름 문자열로만 오는 출처의 원본 표기 (매칭 실패해도 보존)
    source_area_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_sigungu_name: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # 테마 안의 하위 구분. A11 `wellnessThemaCd`(EX0501~0507) · A8 `brdDiv`(DNWW/DNBW) ·
    # A16 `acmpyTypeCd`(동반 가능 범위) 처럼 출처마다 다른 축이라 코드·이름을 둘 다 둔다
    sub_theme_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    sub_theme_name: Mapped[str | None] = mapped_column(String(40), nullable=True)

    # 출처별 고유 속성(A7 업종·입지, A8 거리·난이도, A16 동반 조건 등). 컬럼으로 펴면
    # 다섯 출처의 합집합이 되어 대부분 NULL 인 표가 된다 — 조회 축이 아닌 값은 여기 둔다
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    lat: Mapped[Decimal | None] = mapped_column(Numeric(12, 8), nullable=True)
    lng: Mapped[Decimal | None] = mapped_column(Numeric(12, 8), nullable=True)

    # 공공API 출처가 있는 행만 만들므로 지금은 전부 true 다. false 를 넣는 경로는
    # 아직 없고(추론 태깅을 안 한다), 컬럼은 TTJ038 이 그 구분을 요구해서 둔다
    verified: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    last_fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    place: Mapped["Place | None"] = relationship()
