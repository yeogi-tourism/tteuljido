"""장소 명칭 정규화 (TTJ009 매칭, TTJ013 중복 제거 보조).

A1(`contentId`)과 A4·A5(32자리 해시)는 **장소 ID 가 조인되지 않는다**
(`external-api-spec.md` 5장). 남은 연결 수단이 명칭뿐이라 여기 규칙을 한곳에 모은다.

**실측으로 확인한 것 (2026-08-18, baseYm 202607) — 기대를 낮춰 잡아야 한다.**

| 대상 | plain | +브랜치 | +괄호 | 합집합 |
|---|---|---|---|---|
| A4 중심 100 (춘천) | 35 | 33 | 33 | **38** |
| A5 연관 417 (춘천, 동일 시군구) | 93 | 92 | 92 | **102** |
| A5 연관 40 (곡성, 동일 시군구) | 18 | 18 | 18 | **18** |

즉 **정규화를 아무리 정교하게 해도 25% 언저리다.** 못 붙는 쪽을 실제로 들여다보면
`스타벅스/춘천구봉산R점` `춘천시외버스터미널` `곡성버스터미널` `우리식당` 처럼
**A1 에 애초에 없는 장소**다(A1 춘천 421건 / 곡성 103건 vs 티맵 POI 수천 건).
표기 문제가 아니라 커버리지 차이라서, 여기서 규칙을 더 늘려도 얻는 게 없다.

그래서 이 모듈은 **정확 일치 세 종류만** 시도하고 유사도(편집거리 등)는 하지 않는다 —
유사도는 오탐이 곧 "존재하지 않는 장소를 추천"이 되는 영역이라(TTJ032) TTJ013 에서
좌표 근접도까지 함께 보고 판단할 일이다.
"""

from __future__ import annotations

import re

__all__ = ["normalize", "branch_head", "bracket_stripped", "match_keys"]

# 공백·괄호·구분기호 전부 제거. 한글/영문/숫자만 남긴다.
_PUNCT = re.compile(r"[\s\-_()\[\]{}<>·・,.'\"’“”!?&+~/\\|:;·]")
_BRACKETED = re.compile(r"[（(\[{【].*?[）)\]}】]")


def normalize(name: str | None) -> str:
    """기본 정규화 — 구분기호 제거 + 소문자화. `PLACE.name_normalized` 가 이 값이다."""
    return _PUNCT.sub("", str(name or "")).lower()


def branch_head(name: str | None) -> str:
    """티맵 표기 `본명/지점명` 에서 앞부분만 — `1.5닭갈비/본점` → `15닭갈비`.

    A4·A5 의 명칭은 내비 POI 라 지점명이 슬래시로 붙는 경우가 많다. A1 은 안 붙인다.
    """
    return normalize(str(name or "").split("/")[0])


def bracket_stripped(name: str | None) -> str:
    """`백년짬뽕/[중식]` 처럼 괄호 주석이 붙은 표기 대응 — 괄호 안을 지운 뒤 앞부분."""
    return branch_head(_BRACKETED.sub("", str(name or "")))


def match_keys(name: str | None) -> list[str]:
    """이 이름으로 `PLACE.name_normalized` 를 찾을 때 시도할 키들 (앞이 우선).

    중복은 제거하고 순서는 유지한다 — 셋이 같은 값이 되는 경우가 대부분이다.
    """
    keys = [normalize(name), branch_head(name), bracket_stripped(name)]
    seen: list[str] = []
    for k in keys:
        if k and k not in seen:
            seen.append(k)
    return seen
