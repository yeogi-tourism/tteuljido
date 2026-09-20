"""홍보물 채널 카피 조립 — 규칙 기반(LLM 미사용). 규격은 docs/spec/functional-spec.md F-G2-a."""

import re

from app.config import settings

ELLIPSIS = "…"
CARD_TITLE_MAX = 20
CARD_BODY_MAX = 150
_CLAUSE = re.compile(r"[;\n]|(?<=[.!?])\s")


def channel_specs() -> list[dict]:
    """`PROMO_CHANNELS` 설정에서 (key, label, charLimit)만 골라낸다. 형식이 틀린 항목은 버린다."""
    specs = []
    for item in settings.promo_channel_list:
        try:
            specs.append(
                {"key": str(item["key"]), "label": str(item["label"]), "charLimit": int(item["charLimit"])}
            )
        except (KeyError, TypeError, ValueError):
            continue
    return specs


def clip(text: str, limit: int) -> str:
    """limit 자 이내로 자른다. 줄·문장·공백 경계를 우선하고 잘렸으면 말줄임표를 붙인다."""
    if len(text) <= limit:
        return text
    head = text[: max(limit - len(ELLIPSIS), 0)]
    for boundary in ("\n", ". ", " "):
        cut = head.rfind(boundary)
        if cut >= limit // 2:
            head = head[:cut].rstrip()
            break
    return (head + ELLIPSIS)[:limit]


def fit(variants: list[str], limit: int) -> tuple[str, bool]:
    """길이가 limit 이내인 가장 풍부한 변형을 고른다. 없으면 마지막 변형을 절삭한다.

    반환: (본문, 절삭 여부). 장소명을 자르지 않도록 변형은 뒤로 갈수록 정보를 덜어낸 순서다.
    """
    for body in variants:
        if len(body) <= limit:
            return body, False
    return clip(variants[-1], limit), True


def first_clause(reason: str) -> str:
    """추천 이유 문장 목록(`; ` 구분)에서 첫 문장만 꺼낸다."""
    return _CLAUSE.split(reason.strip(), maxsplit=1)[0].strip()


def card_title(text: str) -> str:
    return clip(text, CARD_TITLE_MAX)


def card_body(head: str, detail: str) -> str:
    """카드 본문: 첫 줄 head + 둘째 줄 detail, 전체 80자 이내."""
    room = CARD_BODY_MAX - len(head) - 1
    if room < 8 or not detail:
        return clip(head, CARD_BODY_MAX)
    return f"{head}\n{clip(detail, room)}"


def name_set_mismatch(body: str, course_names: set[str], region_names: set[str]) -> list[str]:
    """본문에 등장하지만 코스에 없는 지역 장소명 목록(환각 검사, F-G2).

    코스 장소명을 먼저 지운 뒤 찾는다 — '의암공원 주차장' 안의 '의암공원'을 오탐하지 않는다.
    """
    rest = body
    for name in sorted(course_names, key=len, reverse=True):
        rest = rest.replace(name, " ")
    return sorted(name for name in region_names - course_names if len(name) >= 3 and name in rest)
