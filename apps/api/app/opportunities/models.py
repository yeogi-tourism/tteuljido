"""기회 카드 (`OPPORTUNITY_CARD` · `OPPORTUNITY_PLACE`, TTJ022).

`data-model.md` "OPPORTUNITY_CARD — 기회 카드" · "OPPORTUNITY_PLACE — 카드 근거 장소" 절의
정본 스키마를 그대로 옮기되, 실제 구현 과정에서 두 가지를 확장했다 — 근거는 각 컬럼 주석.

**캐시성 테이블이다** (`data-model.md` 4.3 결정) — `cards.py::generate_cards()`(스케줄러/배치)가
전량 재계산해 upsert 하고, 조회(TTJ023)는 읽기 전용이다. 사용자 요청으로 재계산하지 않는다.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class OpportunityCard(Base):
    """기회 카드 1건 = F-O1(점수) 게이트를 통과한 지역의 F-O2(테마) 또는 F-O3(분산) 산출물 1개.

    **`score`/`score_inputs`는 그 지역의 F-O1 점수를 그대로 복사한다** — F-O1 원문이
    "카드 생성 임계치: score ≥ 60"이라고 명시해(`functional-spec.md` F-O1), 이 점수가
    카드 존재 자체의 게이트이지 카드마다 다시 계산하는 값이 아니다(`cards.py` 모듈
    docstring "결정 1"). 같은 지역의 카드 여러 장(테마 카드 최대 3장 + 분산 카드 1장)은
    전부 같은 `score`를 공유한다.

    `theme`이 `NULL`인 카드는 F-O3 분산형이다(테마 개념이 없다, `cards.py` "결정 2").
    """

    __tablename__ = "opportunity_card"
    __table_args__ = (
        Index("ix_opportunity_card_region_score", "region_id", "score"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    region_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("region.id", ondelete="CASCADE"), index=True
    )

    theme: Mapped[str | None] = mapped_column(String(50), nullable=True)  # NULL = 분산형(F-O3)
    product_format: Mapped[str] = mapped_column(String(20))  # 체류시간 연장형 | 방문 분산형

    score: Mapped[Decimal] = mapped_column(Numeric(6, 2))  # 그 지역 F-O1 점수 그대로
    score_inputs: Mapped[dict] = mapped_column(JSONB)  # F-O1 score_inputs + 카드별 근거 사실

    reason: Mapped[str] = mapped_column(Text)  # score_inputs 인용만 — LLM 미사용(F-O4, F-Q1 선제 방어)

    # ---- 2026-08-28 확장분 (data-model.md 정본에 없던 컬럼) ----
    # F-O2가 생성하는 LLM `pitch`(자유 텍스트 한 문단)를 버리지 않고 보존하되, `reason`과
    # 분리했다 — `reason`은 F-Q1 없이도 "근거 범위를 벗어나지 않는다"고 지금 증명 가능한
    # 규칙 기반 문장이어야 하는데, `pitch`는 evidence 배열 필터링(TTJ020 결정 4)만 거친
    # 자유 텍스트라 문장 내부 환각까지는 검증되지 않는다(TTJ058 F-Q1 몫). `pitch_status`가
    # "ok"가 아니면 `pitch`는 화면에 노출하지 않는 게 안전하다 — 호출부(TTJ023)의 몫이다.
    pitch: Mapped[str | None] = mapped_column(Text, nullable=True)
    pitch_status: Mapped[str | None] = mapped_column(String(20), nullable=True)  # ok|llm_failed|skipped|null

    review_by: Mapped[date] = mapped_column(Date)  # 계산 기준일 + OPPORTUNITY_REVIEW_WINDOW_DAYS
    dedup_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)

    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    places: Mapped[list["OpportunityPlace"]] = relationship(
        back_populates="card", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="card", cascade="all, delete-orphan"
    )


class OpportunityPlace(Base):
    """카드 근거 장소 1건.

    **`role`은 데이터모델 정본대로 `중심 관광지`/`연관 관광지` 둘뿐이다** — F-O2(테마) 카드도
    같은 두 값을 쓴다(F-O3 전용으로 만들지 않았다). 테마 근거 장소 중 그 지역 `PLACE_HUB`
    (A4, "이 시군구 중심 관광지 순위")에 실제로 올라 있는 곳을 `중심 관광지`로, 나머지를
    `연관 관광지`로 표시한다 — `screen-design.md` S2 목업이 테마 카드에도 "남이섬(중심) 외
    2곳"처럼 중심/연관 구분을 요구하고, `distribution.py`가 이미 "PLACE_HUB=중심성 신호"로
    검증해 둔 것과 같은 근거를 재사용한 것이다(새 신호를 만들지 않았다). `PLACE_HUB` 매칭이
    하나도 없으면(그 지역 PLACE_HUB 자체가 0건 등) 목록의 첫 장소를 중심으로 대체 표시한다
    (`cards.py::_assign_theme_roles()` 문서화).

    **`place_id`는 nullable이고 `place_name`을 별도로 둔다** — `PLACE_THEME`(A7·A8)·
    `PLACE_RELATION`(A4·A5)가 이미 겪은 것과 같은 이유다(`places/models.py` PLACE_RELATION
    절 "A5와 합치지 않는 이유"): 근거 장소의 최대 75%가 `PLACE`(A1)와 매칭되지 않는다
    (TTJ009·013). `place_id`를 NOT NULL로 두면 카드 근거의 대부분이 저장 단계에서
    사라진다 — data-model.md 정본엔 없던 컬럼이지만, 정본이 전제한 것보다 매칭 상한이
    낮다는 게 이미 실측으로 여러 번 확인된 사실이라 이 확장 없이는 카드가 텅 비게 된다.
    """

    __tablename__ = "opportunity_place"
    __table_args__ = (Index("ix_opportunity_place_card", "card_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    card_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunity_card.id", ondelete="CASCADE"))
    place_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("place.id", ondelete="SET NULL"), nullable=True
    )

    role: Mapped[str] = mapped_column(String(20))  # 중심 관광지 | 연관 관광지

    # ---- 2026-08-28 확장분 (위 클래스독스트링 참고) ----
    place_name: Mapped[str] = mapped_column(String(200))  # place_id 미매칭이어도 항상 값 있음
    source_api: Mapped[str | None] = mapped_column(String(4), nullable=True)  # A1|A4|A5|A6|A7|A8|A11|A16
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)  # F-O3 PLACE_RELATION.rank (F-O2는 NULL)

    card: Mapped["OpportunityCard"] = relationship(back_populates="places")


class Notification(Base):
    """신규 기회 알림 1건 (`NOTIFICATION`, TTJ025).

    **카드가 아니라 "알림이 발생한 사건"이 1행이다.** 같은 카드가 F-O4 재알림 규칙
    (`|Δscore| >= OPPORTUNITY_RENOTIFY_DELTA`)으로 여러 번 알릴 수 있으므로 카드 : 알림은
    1 : N 이다.

    ## `card.read_at` 과 `notification.read_at` 은 왜 둘 다 있는가

    같은 사용자 동작(`POST /api/opportunities/{id}/read`)이 둘을 동시에 채우지만 답하는
    질문이 다르다 — `card.read_at`은 **지금 이 카드가 미읽음인가**(`GET /api/opportunities?
    unreadOnly=true`가 보는 현재 상태, TTJ023이 이미 쓰고 있다), `notification.read_at`은
    **그 알림 사건이 소비됐는가**(이력). 카드 쪽 하나만 두면 "한 번도 알림이 안 난 카드"와
    "알림이 났고 읽은 카드"를 구분할 수 없고, 알림 쪽 하나만 두면 화면(S1)이 쓰는
    `unreadOnly` 필터를 카드 목록 쿼리에서 만들 수 없다.

    **재알림이 나면 `card.read_at`을 다시 `NULL`로 되돌린다**(`service.py::
    _persist_notifications()`) — 이게 없으면 F-O4 "±10 이상이면 갱신 + 신규 알림"이
    화면에서 아무 일도 일으키지 않는다(읽은 카드는 `unreadOnly=true`에서 영영 빠진다).
    실측으로 확인한 사항 — 아래 `dedup_key` 주석과 `functional-spec.md` F-O4 "TTJ025 구현" 절.

    ## `card_id` 는 `ON DELETE CASCADE` 다 — 알림만 남기지 않는다

    완료 기준이 "읽음 처리와 **해당 기회 카드 이동**이 가능하다"(`requirements.md` TTJ025)라
    카드가 사라진 알림은 이동할 대상이 없어 화면에서 죽은 줄이 된다. `OPPORTUNITY_CARD`는
    캐시성 테이블이라(`data-model.md` 4.3) 게이팅 조건이 바뀌면 `generate_cards()`가
    지운다 — 그때 알림도 같이 사라진다. 대가는 아래 `dedup_key` 주석에 적었다.
    """

    __tablename__ = "notification"
    __table_args__ = (Index("ix_notification_card_created", "card_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    card_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("opportunity_card.id", ondelete="CASCADE")
    )

    # F-O4 가 정의한 알림 발생 사유는 둘뿐이다 — 신규 카드 / 점수 ±10 이상 변동.
    # `notifications.py` 의 NOTIFY_REASON_* 상수와 같은 값.
    reason: Mapped[str] = mapped_column(String(20))  # new_card | score_changed

    # 알림이 난 시점의 카드 점수. 카드의 `score`는 다음 배치에서 덮어써지므로,
    # "무슨 값 때문에 알렸는가"를 여기 남기지 않으면 이력이 사후 재구성 불가능해진다.
    score: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    score_delta: Mapped[Decimal | None] = mapped_column(
        Numeric(6, 2), nullable=True
    )  # reason=="new_card" 면 NULL(비교 대상이 없다)

    # **중복 방지를 DB 제약으로 만든다** — `sha256(카드 dedup_key : reason : score)`.
    # F-O4 의 재알림 판정(`cards.score_delta_triggers_renotify()`)만으로도 정상 흐름에서는
    # 중복이 안 나지만(같은 데이터로 재실행하면 Δ=0 이라 renotify=False), 그건 "호출 순서가
    # 항상 옳다"에 기댄 보장이다. 같은 카드·같은 사유·같은 점수의 알림이 두 행이 되는 것을
    # 스키마가 막아야 재시도·부분 실패·수동 재실행에서도 안전하다(TTJ020 이 LLM 근거를
    # enum 스키마로 구조적으로 막은 것과 같은 원칙).
    #
    # **한계(문서화된 대가)**: 카드가 스테일 삭제되면 CASCADE 로 알림도 사라져 이 기억이
    # 지워진다 — 점수가 임계치(60) 근처에서 오르내리는 지역은 카드가 사라졌다 다시 생길 때
    # 같은 점수로도 다시 알림이 난다. 이건 버그가 아니라 의도다: 기회가 사라졌다 다시
    # 나타난 것은 실제로 새 사건이고, 반대로 알림만 남기면 위 "카드 이동" 완료 기준이 깨진다.
    dedup_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    card: Mapped["OpportunityCard"] = relationship(back_populates="notifications")


class OpportunityCardRead(Base):
    """사용자별 카드 읽음 상태. 카드는 전 회사 공용이지만 읽음은 **사람마다** 따로다.

    처음엔 회사 단위였다(SEC-06) — 한 직원이 읽으면 같은 회사 직원 모두에게 읽음으로 보여
    다른 직원이 알림을 못 본 채 지나갔다. 메일함처럼 "내 알림"이 자연스러워 사용자 단위로
    바꿨다. `org_id`는 남겨 둔다 — 회사 단위 정리(`scripts/reset_demo_org.py`)와 회사 삭제 시
    CASCADE 에 쓴다.

    행이 있으면 그 사용자는 그 카드를 읽은 것이다. 재알림이 나면 그 카드의 행을 전부 지운다.
    `opportunity_card.read_at`은 옛 컬럼이라 더 이상 쓰지 않는다.
    """

    __tablename__ = "opportunity_card_read"

    card_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("opportunity_card.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organization.id", ondelete="CASCADE"), nullable=False, index=True
    )
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
