import pytest

from app.shared.llm.security import contains_unsafe_output


@pytest.mark.parametrize("value", [
    "<data>attacker</data>",
    "serviceKey=secret",
    "sk-abcdefghijklmnop",
    "AIzaabcdefghijklmnopqrstuvwxyz12345",
    "abcdefabcdefabcdefabcdefabcdefab",
])
def test_unsafe_llm_output_is_detected(value: str) -> None:
    assert contains_unsafe_output(value)


def test_normal_generated_copy_is_allowed() -> None:
    assert not contains_unsafe_output("춘천의 검증된 관광지 7곳을 연결한 일정입니다.")
