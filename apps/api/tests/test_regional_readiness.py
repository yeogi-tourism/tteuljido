"""No external calls: regional scoping and hard collection boundaries."""
import asyncio
from unittest.mock import Mock, patch

import pytest

from scripts.regional_readiness import (
    BoundedClient, BoundedQuota, LimitReached, collection_units, food_kind,
    matching_units, scoped_place,
)
from app.shared.tour_api import ApiCode


def unit(code, area, name):
    return dict(ldong_code=code, area_name=area, sigungu_name=name)


def test_live_alias_and_ambiguous_donggu():
    rows = [unit("12210", "전남광주통합특별시", "동구"),
            unit("31170", "울산광역시", "동구")]
    assert matching_units(rows, ("광주광역시", "전남광주통합특별시"), "동구") == rows[:1]


def test_city_parent_is_audited_but_only_leaves_collected():
    rows = [unit("41110", "경기도", "수원시"),
            unit("41111", "경기도", "수원시 장안구"),
            unit("41115", "경기도", "수원시 팔달구"),
            unit("41410", "경기도", "군포시")]
    selected = matching_units(rows, ("경기도",), "수원시")
    assert len(selected) == 3
    assert [r["ldong_code"] for r in collection_units(selected)] == ["41111", "41115"]


@pytest.mark.parametrize("category,code,expected", [
    ("음식", "FD050100", "카페"), ("음식", "FD010100", "음식점"),
    ("관광지", "FD050100", "관광지"), ("음식", None, "음식점"),
])
def test_cafe_classification(category, code, expected):
    assert food_kind(category, code) == expected


def test_dong_scope_does_not_expand_to_city_or_title():
    target = "세종 세종동 일대"
    assert scoped_place({"addr1": "세종특별자치시 중앙공원로 60 (세종동)"}, target)
    assert not scoped_place({"name": "세종동 카페", "addr1": "세종특별자치시 조치원읍"}, target)
    assert not scoped_place({"addr1": None, "addr2": None}, target)


@pytest.mark.parametrize("api,op,page", [
    (ApiCode.A1_KOR, "areaBasedList2", 2),
    (ApiCode.A1_KOR, "searchKeyword2", 1),
    (ApiCode.A2_VISITOR, "locgoRegnVisitrDDList", 1),
])
def test_rejected_operations_never_reach_network(api, op, page):
    client = BoundedClient(Mock(), 20, 1, 100)
    with patch("scripts.regional_readiness.TourApiClient.call") as network:
        with pytest.raises(LimitReached):
            asyncio.run(client.call(api, op, page_no=page))
        network.assert_not_called()


def test_each_retry_uses_run_budget():
    guard = BoundedQuota(Mock(), max_calls=2)
    with patch("scripts.regional_readiness.daily_attempts", return_value=0):
        guard.record(ApiCode.A1_KOR)
        guard.record(ApiCode.A1_KOR)
        with pytest.raises(LimitReached, match="run_call_budget"):
            guard.record(ApiCode.A1_KOR)
    assert guard.attempts == 2


def test_daily_limit_accounts_for_unlogged_inflight_attempt():
    guard = BoundedQuota(Mock(), max_calls=20)
    with patch("scripts.regional_readiness.daily_attempts", return_value=guard.ceiling - 1):
        guard.record(ApiCode.A1_KOR)
        with pytest.raises(LimitReached, match="daily_call_budget"):
            guard.record(ApiCode.A1_KOR)
    assert guard.attempts == 1
