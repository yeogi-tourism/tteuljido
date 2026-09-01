"""TTJ025 — 신규 기회 알림 (F-O4 알림 부분). **DB 를 모르는 순수 함수만 둔다.**

`scoring.py`(F-O1)·`themes.py`(F-O2)·`distribution.py`(F-O3)·`cards.py`(F-O4 조립)와 같은
분리 원칙 — 영속화·조회는 `app/opportunities/service.py`.

## F-O4 원문 중 이 모듈이 담당하는 줄

    동일 키 카드 존재 시: score 변동 ±10 미만이면 갱신만(신규 알림 없음),
                          ±10 이상이면 갱신 + 신규 알림

판정 함수 자체(`cards.score_delta_triggers_renotify()`)와 그 결과를 나르는 그릇
(`cards.CardUpsertResult.renotify`)은 TTJ022 가 이미 만들어 뒀다 — 이 모듈은 그 결과를
**알림 행의 값**으로 옮기는 부분만 새로 짠다(사유 분류·중복 방지 키).

## 결정 1 — "알림 = 미읽음 기회 카드"라는 정본 결정을 유지한다, 알림 목록 엔드포인트는 없다

`api-contract.md` 1장이 이미 못박아 뒀다: "별도 알림 엔드포인트를 만들지 않는 이유:
알림 = 미읽음 기회 카드이므로 리소스가 같다 (TTJ025)". `screen-design.md` S1 도 알림
영역을 `GET /api/opportunities?minScore=&unreadOnly=true` 로 그리고 [읽음] 액션을
`POST /api/opportunities/{id}/read` 로(=**카드 id**) 잡아 뒀다 — 프론트는 알림 id 를
아예 보지 않는다.

그러면 `NOTIFICATION` 테이블은 왜 있는가. 화면이 쓰는 것(`card.read_at`)과 서버가
알아야 하는 것이 다르기 때문이다:

- **중복 방지의 근거** — "같은 조건으로 이미 알렸는가"는 카드 한 행으로는 알 수 없다
  (카드의 `score`는 매 배치에서 덮어써진다). `dedup_key` UNIQUE 제약이 이 기억이다.
- **알림 이력** — 언제 어떤 점수 변동으로 알렸는지. `card.read_at` 하나로는 "한 번도
  알림이 안 난 카드"와 "알림이 났고 읽은 카드"가 구분되지 않는다.

## 결정 2 — 알림 사유는 둘뿐이다(F-O4 가 정의한 트리거가 둘뿐이라서)

`new_card`(그 조건의 카드가 처음 생김) / `score_changed`(±10 이상 변동). TTJ022 의
`CardUpsertResult.action`("created"/"updated")과 1:1 로 대응한다 — 새 분류를 만들지
않았다. `action=="updated"` 인데 `renotify`가 False 면 알림 자체가 없다(F-O4 "갱신만").

## 결정 3 — 중복 방지 키에 **점수**를 넣는다

`sha256(카드 dedup_key : reason : score)`. 카드의 `dedup_key`(= `region_id`+`theme`+
`product_format`, F-O4 원문)만으로 키를 만들면 그 조건의 카드는 평생 알림이 한 번만
가능해져 F-O4 의 재알림 규칙 자체가 죽는다. 반대로 시각까지 넣으면 같은 사건을 두 번
기록하는 것을 못 막는다. **점수를 넣으면 "같은 카드가 같은 사유로 같은 값에서 다시
알리는 것"만 정확히 막힌다** — 점수가 ±10 이상 움직여 재알림이 정당한 경우는 값이
달라져 키도 달라진다.

점수는 카드에 저장되는 정밀도(`Numeric(6,2)`)와 같은 소수점 2자리 문자열로 고정한다 —
계산 부동소수 표현이 실행마다 미세하게 달라져도 같은 키가 나오게 하기 위해서다.

## 결정 4 — **알림 이력이 없는 살아 있는 카드는 "신규"로 본다**

F-O4 재알림 판정만 그대로 쓰면 알림이 영원히 0건이 되는 카드가 실재한다. TTJ022 가
2026-08-28 에 만든 카드 4장(춘천)이 그렇다 — 당시엔 `NOTIFICATION` 테이블이 없어 알림이
생략됐고, 지금 배치를 다시 돌리면 `action="updated"` · `Δscore=0` 이라 `renotify=False`
다. 데이터가 안 변하는 한 이 카드들은 **한 번도 사용자에게 알려지지 않은 채로 남는다**
(실측으로 확인 — 아래 `plan_notification()` 주석).

"알림을 안 하기로 결정한 카드"와 "알림 장치가 없던 시절에 만들어진 카드"는 다르다.
그래서 판정에 조건을 하나 더 둔다: **그 카드에 알림 이력이 한 건도 없으면 사유를
`new_card` 로 보고 알린다.** 카드가 살아 있는데 알림 행이 0건인 상태는 (알림이 카드와
같은 트랜잭션에서 만들어지고 카드가 지워질 때 CASCADE 로 같이 사라지므로) 이 이행기
말고는 생기지 않는다 — 즉 이 규칙은 정상 흐름에서 아무 일도 하지 않고, 어긋난
상태에서만 스스로 복구한다. 중복은 `dedup_key` UNIQUE 가 막는다.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.opportunities.cards import CardUpsertResult

NOTIFY_REASON_NEW = "new_card"
NOTIFY_REASON_SCORE_CHANGED = "score_changed"
NOTIFY_REASONS = (NOTIFY_REASON_NEW, NOTIFY_REASON_SCORE_CHANGED)


def format_score(score: float) -> str:
    """중복 방지 키에 넣는 점수 표기 — 카드 저장 정밀도(`Numeric(6,2)`)와 같은 2자리."""
    return f"{score:.2f}"


def make_notification_dedup_key(card_dedup_key: str, reason: str, score: float) -> str:
    """결정 3 — `sha256(카드 dedup_key : reason : score)` hex 64자.

    `notification.dedup_key`가 `varchar(64)`라 hex 그대로 길이가 맞는다
    (`cards.make_dedup_key()`와 같은 이유·같은 방식).
    """
    raw = f"{card_dedup_key}:{reason}:{format_score(score)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class NotificationDraft:
    """`NOTIFICATION` 1행으로 그대로 저장될 값. 아직 DB 에 닿지 않은 순수 값."""

    card_dedup_key: str  # 카드 행을 찾는 열쇠 — 카드 id 는 아직 없을 수 있다(같은 배치에서 신규 생성)
    reason: str  # new_card | score_changed
    score: float
    score_delta: float | None  # reason=="new_card" 면 None
    dedup_key: str


def plan_notification(
    result: CardUpsertResult, card_score: float, has_history: bool
) -> NotificationDraft | None:
    """카드 upsert 결과 1건 → 알림 초안 0~1건.

    `card_score`는 이번 배치가 카드에 써 넣은 점수 — `CardUpsertResult`엔 델타만 있고
    절대값이 없어 호출부가 넘긴다. `has_history`는 그 카드에 이미 알림 행이 있는가
    (결정 4).

    알리지 않는 경우는 하나뿐이다: **이미 알림 이력이 있고, F-O4 재알림 조건도 아닐 때**
    (`renotify=False`, 즉 "±10 미만이면 갱신만, 신규 알림 없음").

    이력이 없으면 사유는 항상 `new_card` 이고 `score_delta`는 `None` 이다 — 사용자에게
    이 카드가 처음 보이는 것이라 "얼마나 변했다"고 말할 기준선이 없다(내부적으로는
    `result.score_delta`가 있을 수 있지만, 그건 배치가 아는 사실이지 사용자가 아는
    사실이 아니다).
    """
    if result.renotify or not has_history:
        reason = (
            NOTIFY_REASON_SCORE_CHANGED
            if (has_history and result.action == "updated")
            else NOTIFY_REASON_NEW
        )
        delta = result.score_delta if reason == NOTIFY_REASON_SCORE_CHANGED else None
        return NotificationDraft(
            card_dedup_key=result.dedup_key,
            reason=reason,
            score=card_score,
            score_delta=delta,
            dedup_key=make_notification_dedup_key(result.dedup_key, reason, card_score),
        )
    return None


def plan_notifications(
    results: list[CardUpsertResult],
    scores_by_dedup_key: dict[str, float],
    cards_with_history: set[str],
) -> list[NotificationDraft]:
    """배치 1회분 — 알림 대상만 골라 초안 목록으로.

    `cards_with_history`는 이미 알림 행이 하나라도 있는 **카드의** `dedup_key` 집합
    (결정 4). 같은 실행 안에서 같은 알림 `dedup_key`가 두 번 나오는 일은 없어야 하지만
    (`generate_cards()`가 카드 `dedup_key`로 이미 접었다), 방어적으로 한 번 더 접는다 —
    DB UNIQUE 제약에 걸려 배치 전체가 실패하는 것보다 여기서 조용히 합치는 편이 낫다.
    """
    seen: set[str] = set()
    drafts: list[NotificationDraft] = []
    for r in results:
        draft = plan_notification(
            r, scores_by_dedup_key[r.dedup_key], r.dedup_key in cards_with_history
        )
        if draft is None or draft.dedup_key in seen:
            continue
        seen.add(draft.dedup_key)
        drafts.append(draft)
    return drafts
