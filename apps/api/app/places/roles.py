"""장소의 방문 역할 — 음식점(39)을 식사(meal)와 카페(cafe)로 가른다.

계획기(`candidate_rules.visit_role`)와 검증기(`course_editing`)가 같은 기준을 써야 한다. 이 값이
근거 패키지의 `EvidencePlace.visitRole` 로 오는데, RAG 패키지에서 비어 있으면 계획기는 카페를 식사로
배치하고 검증기는 카페로 세어 «식사 장소는 1~2곳»·«카페는 최대 1곳» 검증에서 코스가 탈락한다.
"""

from __future__ import annotations

CAFE_LCLS3_PREFIX = "FD05"  # 카페·전통찻집


def visit_role(place) -> str | None:
    """`Place` 행의 방문 역할. 음식점이 아니면 None."""
    if place.content_type_id != "39":
        return None
    return "cafe" if (place.lcls_systm3 or "").startswith(CAFE_LCLS3_PREFIX) else "meal"
