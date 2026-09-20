"""LLM 응답이 내부 경계·키·시스템 지시를 노출하는지 검사한다."""

import re

_UNSAFE_OUTPUT = re.compile(
    r"(?:</?data>|serviceKey=|\bsk-[A-Za-z0-9_-]+|\bAKIA[A-Z0-9]+|"
    r"\bAIza[A-Za-z0-9_-]{20,}|\b[0-9a-fA-F]{32,}\b|"
    r"제공된 근거 패키지에 없는 장소)",
    re.IGNORECASE,
)


def contains_unsafe_output(text: str) -> bool:
    return bool(_UNSAFE_OUTPUT.search(text))
