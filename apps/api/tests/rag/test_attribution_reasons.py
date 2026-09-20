import re
from types import SimpleNamespace

from app.rag.attribution import build_reasons


def _place(**overrides):
    values = dict(themes=[], isCentralPlace=False, isDispersionCandidate=False, rerankScore=0.725, dataCompleteness=0.71)
    values.update(overrides)
    return SimpleNamespace(**values)


def test_reasons_are_plain_sentences_without_internal_numbers():
    place = _place(themes=["반려동물", "무장애"], isCentralPlace=True)
    request = SimpleNamespace(themes=["반려동물"])
    reasons = build_reasons(place, request=request, rank=5, total=16)
    text = " ".join(reasons)
    assert not re.search(r"\d", text)
    assert "리랭킹" not in text and "충족도" not in text and "(A4)" not in text
    assert reasons[0] == "요청하신 '반려동물' 테마로 확인된 장소입니다."
    assert "'무장애' 테마로도 확인된 장소입니다." in reasons


def test_top_ranked_place_gets_soft_sentence_only():
    reasons = build_reasons(_place(), rank=3, total=16)
    assert reasons == ["요청 조건과 특히 잘 맞는 상위 후보입니다."]


def test_place_with_no_signal_still_has_a_reason():
    assert build_reasons(_place(), rank=9, total=16) == ["공공 관광데이터에서 확인된 장소입니다."]
