"""장소 재매칭 엔진 (TTJ013) — 이름으로 `PLACE` 를 찾는 4단계 판정기.

P3(TTJ009~011)의 수집 스크립트들은 **정확 일치 한 종류**로만 `place_id` 를 붙였다.
그래서 붙지 못한 행이 많이 남았고(`place_hub` 64/100 · `place_relation.related`
1,007/1,566 · `place_media` 6,754/7,261), 그 FK 를 **재수집 없이 UPDATE 로 채우는 것**이
TTJ013 의 절반이다(나머지 절반은 `PLACE` 자체의 중복 병합 — `dedupe.py`).

---

## 이 모듈의 결론부터 — **좌표는 매칭을 만들지 않는다. 기록하고, 거부만 한다.**

요구사항은 "콘텐츠 ID 우선, 명칭·좌표 유사도는 보조"다. 그중 **좌표를 어디까지 믿을
것인가**를 실측으로 정했다 [2026-08-19].

미매칭 `place_hub` 64건 중 좌표가 있는 전부에 대해 같은 시군구 `PLACE` 중 **가장 가까운
곳**을 뽑아 보면:

| 거리 | 건수 | 그 최근접 장소가 실제로 같은 곳인가 |
|---|---|---|
| < 50 m | 12 | **아니다.** `KT&G상상마당/춘천아트센터` → `댄싱카페인` (0.8 m), `에스턴호텔/춘천` → `더잭슨나인스호텔` (14 m) |
| < 100 m | 16 | 절반 이상이 오답 |
| < 300 m | 39 | — |

0.8 m 떨어진 최근접 장소가 남남이다. 도심은 한 건물에 여러 시설이 겹치고, 실제로
`PLACE` 435건 중 **18건이 좌표가 완전히 같다**(남이섬 `37.79626505,127.52548920` 에
`남이섬`·`아일래나라운지`·`스윙까페&베이커리`가 같은 값). **좌표 근접만으로 붙이면
남이섬 사진이 카페에 붙는다.**

반대 방향도 실측했다 — `용화산자연휴양림`(A4) 과 `국립 용화산자연휴양림`(A1) 은 같은
곳인데 좌표가 **4,060 m** 떨어져 있다. 휴양림·산처럼 면적이 큰 대상은 대표 좌표가
제각각이라, 좌표를 **필수 조건**으로 걸면 맞는 매칭이 떨어진다.

그래서 좌표의 역할은 둘뿐이다:

1. **거부(veto)** — 이름이 붙었어도 두 좌표가 `_COORD_VETO_M`(5 km) 넘게 떨어져 있으면
   정확 일치가 아닌 한 매칭하지 않는다. 4 km 짜리 참 매칭을 살리면서 시군구를 가로지르는
   오답을 막는 선이다.
2. **기록** — 붙인 근거의 신뢰도를 사람이 나중에 판정할 수 있게 `distance_m` 을
   `PLACE_MATCH_LOG` 에 남긴다. 이게 "병합 내역 추적 가능"(TTJ013 완료 기준)의 일부다.

---

## 4단계 판정 (앞 단계에서 결정되면 종료, 후보가 2개 이상이면 **즉시 포기**)

| 단계 | `method` | 규칙 | 실측 근거 |
|---|---|---|---|
| 1 | `exact_name` | `normalize()` 완전 일치 | P3 수집기가 이미 하던 것 |
| 2 | `alias_name` | 지점명 절단·괄호 제거·**지역명 제거** 후 일치 | `춘천 청평사`(A9) ↔ `청평사(춘천)`(A1), `춘천수변공원`(A4) ↔ `춘천시 수변공원` |
| 3 | `token_subset` | 어절 토큰 집합의 포함 관계 (**방향에 따라 요구 길이가 다르다** — `_token_subset` 참고) | `애니메이션박물관`(A4) ↔ `춘천 애니메이션박물관·토이로봇관` |
| 4 | `similarity` | 문자 유사도 ≥ 0.90 | `소양강물문화관` ↔ `소양강댐 물 문화관` (0.933) |

**3단계를 "문자열 포함"이 아니라 "토큰 포함"으로 한 것이 이 모듈에서 가장 중요한
설계 판단이다.** 단순 부분문자열로 하면 실측에서 이런 게 붙는다:

- `김유정역/폐역`(A4 기차역) → `김유정역닭갈비`(A1 음식점) — 125 m 라 좌표로도 못 거른다
- `구봉산전망대` → `구봉산 전망대 카페거리` (100 m)
- `섬진강기차마을레일펜션`(A9 사진) → `섬진강기차마을`(A1)

토큰 기준이면 셋 다 걸러진다 — `김유정역닭갈비`는 통째로 한 토큰이라 `김유정역` 을
품지 않는다. 반대로 `춘천 애니메이션박물관·토이로봇관` 은 `·` 로 갈려 `애니메이션박물관`
을 토큰으로 갖는다. **어절 경계가 곧 "같은 대상을 부르는 다른 이름"과 "다른 대상"의
경계**였다.

4단계 임계값 0.90 도 실측으로 정했다 (`functional-spec.md` F-D3 이 정한 값과 같다).
0.85 로 내리면 `은담숯불닭갈비` → `토담숯불닭갈비`(0.857), `진미닭갈비/본점` →
`우미닭갈비 본점`(0.857), `소양강` → `소양강댐`(0.857) 이 전부 통과한다 — 한 글자
차이의 다른 가게다.

---

## 매칭은 **항상 시군구 안에서만** 한다

`우리식당`·`제일식당` 같은 이름은 전국에 널려 있다(`collect_places.py` 설계 결정 6과
같은 이유). 지역을 모르는 행(`region_id IS NULL` — A7 캠핑장 41건, A9 사진 1,044건)은
**아예 시도하지 않는다.** 붙이지 못한 채로 두는 편이 조용히 틀린 지역에 붙는 것보다 낫다.
"""

from __future__ import annotations

import difflib
import math
import re
import uuid as uuid_module
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.places.models import Place
from app.places.naming import bracket_stripped, branch_head, normalize
from app.regions.models import Region, RegionAlias

__all__ = [
    "MatchResult",
    "PlaceMatchIndex",
    "haversine_m",
    "tokenize",
    "usable_coords",
]

# 이름을 어절로 가르는 문자들. `naming.normalize()` 가 어차피 지우는 문자와 같은 집합이라
# "정규화 전에 여기서 자르고, 조각마다 normalize" 하면 토큰이 만들어진다.
_TOKEN_SPLIT = re.compile(r"[\s/·・&,;+~()\[\]{}【】「」<>|\\.\-_'\"’“”!?:]+")

# 토큰 하나로는 대상을 특정하지 못하는 시설 종류어. 3단계에서 **이것만으로 이루어진**
# 포함 관계는 인정하지 않는다 — `캠핑장` 하나로 캠핑장을 고를 수는 없다.
_GENERIC_TOKENS = frozenset(
    {
        "캠핑장", "야영장", "글램핑", "오토캠핑장", "펜션", "호텔", "모텔", "리조트",
        "콘도", "민박", "게스트하우스", "휴양림", "자연휴양림", "공원", "박물관",
        "미술관", "전시관", "체험관", "기념관", "전망대", "해수욕장", "해변", "계곡",
        "폭포", "저수지", "유원지", "관광지", "테마파크", "본점", "본관", "별관",
        "지점", "매장", "카페", "식당", "맛집", "시장", "터미널", "정류장", "주차장",
        "센터", "관광안내소", "문화원", "도서관", "체육관", "경기장", "골프장",
        "스키장", "수목원", "식물원", "동물원", "온천", "스파", "사우나", "마을",
    }
)

# 좌표가 양쪽 다 있을 때, 이보다 멀면 정확 일치가 아닌 매칭은 버린다.
# 5 km 로 잡은 근거: 참 매칭 최댓값이 `용화산자연휴양림` 4,060 m 였다(모듈 docstring).
_COORD_VETO_M = 5000.0

_SIMILARITY_MIN = 0.90       # F-D3 과 같은 값. 0.85 는 실측에서 오답을 통과시킨다
_MIN_KEY_LEN = 3             # 지역명을 뗀 나머지가 이보다 짧으면 이름 구실을 못 한다 (`곡성역` → `역`)
_MIN_TOKEN_LEN = 2

# 지역명 접미사. `춘천시 수변공원` ↔ `춘천수변공원` 을 잇는다.
_REGION_SUFFIXES = (
    "특별자치도", "통합특별시", "특별자치시", "광역시", "특별시", "자치도",
    "도", "시", "군", "구",
)


def haversine_m(
    lat1: Decimal | float | None, lng1: Decimal | float | None,
    lat2: Decimal | float | None, lng2: Decimal | float | None,
) -> float | None:
    """평면 근사 거리(m). 시군구 안(수십 km)에서는 오차가 무시할 수준이다."""
    if lat1 is None or lng1 is None or lat2 is None or lng2 is None:
        return None
    a_lat, a_lng = float(lat1), float(lng1)
    b_lat, b_lng = float(lat2), float(lng2)
    dy = a_lat - b_lat
    dx = (a_lng - b_lng) * math.cos(math.radians((a_lat + b_lat) / 2))
    return 111_320.0 * math.sqrt(dy * dy + dx * dx)


def usable_coords(
    lat: Decimal | float | None, lng: Decimal | float | None
) -> tuple[float, float] | None:
    """좌표가 **쓸 수 있는 값인지** 판정해 `(lat, lng)` 또는 `None` (TTJ030 신설).

    `haversine_m` 은 두 좌표가 주어지면 거리를 계산할 뿐 그 값이 말이 되는지 보지
    않는다. 그런데 A1 원본에 실제로 말이 안 되는 좌표가 있다 — 실측(2026-09-02)으로
    `PLACE` 435행 중 1행(춘천 의암수력발전소)이 lat 19.694 / lng 117.993(남중국해)
    으로 들어와 있고, 주소 문자열은 정상적으로 춘천시다. **값을 고치지 않는다** —
    공공API 원본이 정본이고 우리가 좌표를 창작할 수는 없으므로(R2), 쓰는 시점에
    "좌표 없음"으로만 취급한다.

    이 판정을 `haversine_m` 안에 넣지 않은 이유: 거리 계산과 "그 좌표를 믿을 수
    있는가"는 다른 질문이고, `dedupe.py` 는 병합 후보 쌍의 거리를 **매칭이 성립한
    뒤에** `PLACE_MATCH_LOG.distance_m` 로 기록한다 — 범위 밖 좌표라도 거리는 계산돼
    기록될 수 있어야 한다. 판정과 계산을 분리해 둔다.

    ⚠️ **이 함수를 `PlaceMatchIndex._finish` 의 거부(veto) 경로에는 아직 적용하지
    않았다 [2026-09-02 확인].** 그 경로는 `_COORD_VETO_M`(5 km) 초과 시 `None` 을
    돌려주고 `stats["coord_veto"]` 카운터만 올린다 — `MatchResult` 가 안 나오므로
    `PLACE_MATCH_LOG` 행도 남지 않는다. 즉 좌표가 깨진 장소(의암수력발전소)는 모든
    후보와 1,800 km 넘게 떨어져 있어 **정확 명칭 일치가 아닌 모든 A4·A5 매칭이
    조용히 거부**되고, 거부됐다는 사실이 카운터 외엔 어디에도 안 남는다. 여기에
    `usable_coords()` 를 적용하면(범위 밖 → "좌표 없음" → veto 안 함) 그 false veto 가
    사라지지만, **`dedupe.py` 는 병합(파괴적 변경)을 하는 배치라 매칭 의미를 바꾸면
    재검증이 필요하다** — TTJ030 범위를 넘어서므로 고치지 않고 사실만 남긴다.
    """
    if lat is None or lng is None:
        return None
    lat_f, lng_f = float(lat), float(lng)
    if not (settings.GEO_LAT_MIN <= lat_f <= settings.GEO_LAT_MAX):
        return None
    if not (settings.GEO_LNG_MIN <= lng_f <= settings.GEO_LNG_MAX):
        return None
    return lat_f, lng_f


def tokenize(name: str | None) -> tuple[str, ...]:
    """어절 토큰 — 구분기호로 자른 뒤 조각마다 `normalize()`.

    `"춘천 애니메이션박물관·토이로봇관"` → `("춘천", "애니메이션박물관", "토이로봇관")`
    `"김유정역닭갈비"`                   → `("김유정역닭갈비",)`  ← 자를 데가 없다

    이 차이가 3단계 판정의 전부다(모듈 docstring).
    """
    parts = _TOKEN_SPLIT.split(str(name or ""))
    out: list[str] = []
    for part in parts:
        token = normalize(part)
        if len(token) >= _MIN_TOKEN_LEN:
            out.append(token)
    return tuple(out)


def _informative(tokens: Iterable[str], min_len: int) -> bool:
    """대상을 특정할 만한 토큰이 하나라도 있는지 — 없으면 매칭 근거가 못 된다."""
    return any(len(t) >= min_len and t not in _GENERIC_TOKENS for t in tokens)


@dataclass(frozen=True)
class MatchResult:
    place_id: uuid_module.UUID
    place_name: str
    place_content_id: str
    method: str                  # exact_name | alias_name | token_subset | similarity
    score: float
    distance_m: float | None


@dataclass
class _PlaceRow:
    id: uuid_module.UUID
    region_id: uuid_module.UUID
    name: str
    name_normalized: str
    content_id: str
    lat: Decimal | None
    lng: Decimal | None
    tokens: frozenset[str]


class PlaceMatchIndex:
    """시군구별 `PLACE` 색인. 한 번 만들어 여러 테이블에 재사용한다.

    `PLACE` 는 대상 지역만 적재돼 있어(실측 435행 / 2개 시군구) 전량을 메모리에 올려도
    된다. `place_media` 7,261행을 행마다 DB 로 조회하면 그게 배치의 병목이 된다 —
    `collect_media.PlaceIndex` 와 같은 판단이고, 여기서는 **지역 축을 추가**했다.
    """

    __slots__ = (
        "_by_region", "_exact", "_alias", "_token", "_region_tokens", "_ambiguous", "stats",
    )

    def __init__(self) -> None:
        # 직전 판정에서 후보가 2개 이상이었는지. 단계를 내려갈지 말지를 이걸로 정한다
        self._ambiguous = False
        self._by_region: dict[Any, list[_PlaceRow]] = defaultdict(list)
        self._exact: dict[Any, dict[str, set[Any]]] = defaultdict(lambda: defaultdict(set))
        self._alias: dict[Any, dict[str, set[Any]]] = defaultdict(lambda: defaultdict(set))
        self._token: dict[Any, dict[str, set[Any]]] = defaultdict(lambda: defaultdict(set))
        self._region_tokens: dict[Any, tuple[str, ...]] = {}
        self.stats: defaultdict[str, int] = defaultdict(int)

    # -- 구축 ---------------------------------------------------------------

    @classmethod
    def build(cls, db: Session) -> "PlaceMatchIndex":
        index = cls()
        index._region_tokens = _build_region_tokens(db)
        rows = db.execute(
            select(
                Place.id, Place.region_id, Place.name, Place.name_normalized,
                Place.content_id, Place.lat, Place.lng,
            )
        ).all()
        for row in rows:
            index._add(
                _PlaceRow(
                    id=row.id, region_id=row.region_id, name=row.name,
                    name_normalized=row.name_normalized, content_id=row.content_id,
                    lat=row.lat, lng=row.lng, tokens=frozenset(tokenize(row.name)),
                )
            )
        return index

    def _add(self, place: _PlaceRow) -> None:
        self._by_region[place.region_id].append(place)
        self._exact[place.region_id][normalize(place.name)].add(place.id)
        for key in self._alias_keys(place.region_id, place.name):
            self._alias[place.region_id][key].add(place.id)
        for token in place.tokens:
            self._token[place.region_id][token].add(place.id)

    def _alias_keys(self, region_id: Any, name: str | None) -> list[str]:
        """정확 일치 다음으로 시도할 키들 — 지점명 절단 · 괄호 제거 · 지역명 제거."""
        base = [normalize(name), branch_head(name), bracket_stripped(name)]
        out: list[str] = []
        for key in base:
            if len(key) >= _MIN_KEY_LEN and key not in out:
                out.append(key)
            stripped = self._strip_region(region_id, key)
            if stripped and stripped not in out:
                out.append(stripped)
        return out

    def _strip_region(self, region_id: Any, key: str) -> str | None:
        """정규화 키에서 그 지역을 가리키는 말을 지운다 (`춘천청평사` → `청평사`).

        지역 축이 이미 시군구로 고정된 상태에서 부르는 이름이라 지워도 잃는 게 없다.
        남은 길이가 `_MIN_KEY_LEN` 미만이면(`곡성역` → `역`) 포기한다.

        **앞/뒤에서만 지운다 — 가운데는 안 건드린다.** 예전엔 `str.replace()`로 어디든
        지웠는데, 그러면 지역명이 우연히 부분 문자열로 들어간 무관한 단어(시군구 어간
        "고양"이 "무고양수산" 같은 이름 가운데 낀 경우)까지 잘려나간다. 지역명은 보통
        지점명처럼 이름 앞이나 뒤에 붙지 가운데 끼지 않으므로, 경계 제한만으로 그 클래스의
        오매칭을 없앤다(다만 "고양이카페"처럼 지역명이 우연히 접두사인 경우까지는 막지
        못한다 — 형태소 분석 없이는 한계다).
        """
        out = key
        for token in self._region_tokens.get(region_id, ()):  # 긴 것부터
            if not token or len(out) - len(token) < _MIN_KEY_LEN:
                continue
            if out.startswith(token):
                out = out[len(token):]
            elif out.endswith(token):
                out = out[: len(out) - len(token)]
        return out if out != key and len(out) >= _MIN_KEY_LEN else None

    # -- 판정 ---------------------------------------------------------------

    def match(
        self, region_id: Any, name: str | None,
        lat: Decimal | None = None, lng: Decimal | None = None,
    ) -> MatchResult | None:
        if region_id is None:
            self.stats["skip_no_region"] += 1
            return None
        if not normalize(name):
            self.stats["skip_no_name"] += 1
            return None
        places = {p.id: p for p in self._by_region.get(region_id, ())}
        if not places:
            self.stats["skip_no_place_in_region"] += 1
            return None

        key = normalize(name)
        hit = self._resolve(self._exact[region_id].get(key))
        if hit is not None:
            return self._finish(places[hit], "exact_name", 1.0, lat, lng, veto=False)
        if hit is None and self._ambiguous:
            return None

        for alias_key in self._alias_keys(region_id, name):
            hit = self._resolve(
                (self._exact[region_id].get(alias_key) or set())
                | (self._alias[region_id].get(alias_key) or set())
            )
            if hit is not None:
                return self._finish(places[hit], "alias_name", 0.95, lat, lng)
            if self._ambiguous:
                return None

        hit = self._token_subset(region_id, name, places)
        if hit is not None:
            return self._finish(places[hit], "token_subset", 0.85, lat, lng)
        if self._ambiguous:
            return None

        best = self._similarity(region_id, name, places)
        if best is not None:
            place, ratio = best
            return self._finish(place, "similarity", ratio, lat, lng)

        self.stats["no_match"] += 1
        return None

    def _resolve(self, candidates: set[Any] | None) -> Any | None:
        """후보가 정확히 하나일 때만 채택. 둘 이상이면 **아래 단계로 내려가지 않는다.**

        더 느슨한 규칙으로 내려가 봐야 확신이 더 낮아질 뿐이다 (`collect_media.PlaceIndex`
        가 정규화명 중복을 아예 버리는 것과 같은 판단).
        """
        self._ambiguous = False
        if not candidates:
            return None
        if len(candidates) > 1:
            self._ambiguous = True
            self.stats["ambiguous"] += 1
            return None
        return next(iter(candidates))

    def _token_subset(self, region_id: Any, name: str, places: dict[Any, _PlaceRow]) -> Any | None:
        """토큰 포함 관계. **방향에 따라 요구 길이가 다르다** [실측 2026-08-19].

        | 방향 | 뜻 | 최소 토큰 길이 | 실측 |
        |---|---|---|---|
        | `PLACE` ⊆ 출처 | 출처 이름이 그 장소를 **통째로 부른다** | 3 | `짚와이어_남이섬` → `남이섬` ✅ |
        | 출처 ⊆ `PLACE` | 출처가 장소 이름의 **일부일 뿐** | 4 | `닭갈비` → `춘천 명동 닭갈비 골목` ❌ |

        같은 3글자여도 신뢰도가 정반대다. 아래쪽은 사진 제목이 음식 이름인 경우
        (`닭갈비`·`막국수`)라 어느 가게든 붙어 버린다 — 실측에서 `PLACE_MEDIA`
        token_subset 66건 중 49건이 이 3글자 부류였고 대부분 오답이었다. 위쪽은
        반대로 출처가 장소명을 명시적으로 포함하므로 3글자여도 근거가 된다.
        """
        tokens = set(tokenize(name))
        if not tokens:
            self._ambiguous = False
            return None
        candidates: set[Any] = set()
        for token in tokens:
            candidates |= self._token[region_id].get(token, set())
        matched: set[Any] = set()
        for pid in candidates:
            place = places.get(pid)
            if place is None or not place.tokens:
                continue
            if place.tokens <= tokens:
                if _informative(place.tokens, min_len=3):
                    matched.add(pid)
            elif tokens <= place.tokens:
                if _informative(tokens, min_len=4):
                    matched.add(pid)
        return self._resolve(matched)

    def _similarity(
        self, region_id: Any, name: str, places: dict[Any, _PlaceRow]
    ) -> tuple[_PlaceRow, float] | None:
        self._ambiguous = False
        key = normalize(name)
        best: _PlaceRow | None = None
        best_ratio = 0.0
        runner_up = 0.0
        for place in self._by_region.get(region_id, ()):
            ratio = difflib.SequenceMatcher(None, key, place.name_normalized).ratio()
            if ratio > best_ratio:
                runner_up, best_ratio, best = best_ratio, ratio, place
            elif ratio > runner_up:
                runner_up = ratio
        if best is None or best_ratio < _SIMILARITY_MIN:
            return None
        if runner_up >= best_ratio:      # 동점 1위가 둘 — 어느 쪽인지 알 수 없다
            self.stats["ambiguous"] += 1
            return None
        return best, round(best_ratio, 3)

    def _finish(
        self, place: _PlaceRow, method: str, score: float,
        lat: Decimal | None, lng: Decimal | None, veto: bool = True,
    ) -> MatchResult | None:
        distance = haversine_m(lat, lng, place.lat, place.lng)
        if veto and distance is not None and distance > _COORD_VETO_M:
            self.stats["coord_veto"] += 1
            return None
        self.stats[method] += 1
        return MatchResult(
            place_id=place.id, place_name=place.name, place_content_id=place.content_id,
            method=method, score=score,
            distance_m=round(distance, 1) if distance is not None else None,
        )


def _build_region_tokens(db: Session) -> dict[Any, tuple[str, ...]]:
    """시군구별 "이 지역을 가리키는 말" 목록 (긴 것부터).

    `REGION_ALIAS` 를 그대로 쓴다 — TTJ010 에서 시도 약칭 17종을 넣어둔 그 테이블이다.
    여기에 접미사(`시`/`군`/`도` …)를 뗀 형태를 더한다. `춘천시` → `춘천`,
    `강원특별자치도` → `강원`.
    """
    aliases: dict[Any, set[str]] = defaultdict(set)
    for region_id, alias in db.execute(select(RegionAlias.region_id, RegionAlias.alias)).all():
        aliases[region_id].add(alias)

    out: dict[Any, tuple[str, ...]] = {}
    for region in db.scalars(select(Region)).all():
        names: set[str] = set()
        for raw in {region.sigungu_name, region.area_name, *aliases.get(region.id, set())}:
            key = normalize(raw)
            if not key:
                continue
            names.add(key)
            for suffix in _REGION_SUFFIXES:
                if key.endswith(suffix) and len(key) - len(suffix) >= 2:
                    names.add(key[: -len(suffix)])
        out[region.id] = tuple(sorted(names, key=len, reverse=True))
    return out
