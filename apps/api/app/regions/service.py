"""지역 마스터 조회·매칭 (TTJ002, TTJ012)."""

from uuid import UUID as uuid_type

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.regions.models import Region, RegionAlias
from app.regions.schema import RegionOut


def list_regions(db: Session) -> list[RegionOut]:
    """`GET /api/regions` 응답 (TTJ002).

    완료 기준은 "수집된 지역만 노출"이지만, 그 판단 근거인 `PLACE`·`METRIC_SNAPSHOT`은
    아직 없다(`checklist-team1.md` P3~P4, 이 함수보다 나중에 만들어진다). 지금은 `REGION`
    마스터 전체를 그대로 돌려준다.

    [TODO — P3 이후] 수집 파이프라인이 붙으면 여기에 "데이터가 1건이라도 있는 지역"으로
    좁히는 조인을 추가한다. 지금 필터를 걸면 REGION만 있고 PLACE가 없는 상태라 결과가
    항상 빈 배열이 되어, 화면을 아예 못 띄우는 쪽이 더 나쁘다 — 그래서 이 상태를
    "필터 없음"으로 명시적으로 남긴다.
    """
    rows = db.scalars(select(Region).order_by(Region.ldong_code)).all()
    return [
        RegionOut(ldongCode=r.ldong_code, areaName=r.area_name, sigunguName=r.sigungu_name)
        for r in rows
    ]


def resolve_by_name(db: Session, area_name: str, sigungu_name: str) -> Region | None:
    """이름 문자열만 주는 A7·A8 매칭 (TTJ012, TTJ010 A7·A8 수집기가 P3에서 사용).

    `area_name`은 `REGION.area_name`(신 명칭) 또는 `REGION_ALIAS.alias`(구 명칭) 어느 쪽으로
    와도 같은 지역으로 묶인다. `sigungu_name`은 정확히 일치해야 한다 — 시군구명은 개편
    이력이 없어 별칭이 필요 없다(`external-api-spec.md` 5장).
    """
    direct = db.scalar(
        select(Region).where(Region.area_name == area_name, Region.sigungu_name == sigungu_name)
    )
    if direct is not None:
        return direct

    return db.scalar(
        select(Region)
        .join(RegionAlias, RegionAlias.region_id == Region.id)
        .where(RegionAlias.alias == area_name, Region.sigungu_name == sigungu_name)
    )


# 시군구 접미사. `"춘천"` → `"춘천시"` 를 찾기 위해 떼어 놓고 비교한다 (RegionNameIndex).
_SIGUNGU_SUFFIXES = ("특별자치시", "특별시", "광역시", "시", "군", "구")


def sigungu_stem(name: str) -> str:
    """`"춘천시"` → `"춘천"`. 떼고 나서 2글자 미만이면 떼지 않는다.

    `"동구"`·`"중구"` 처럼 접미사를 떼면 한 글자만 남는 이름이 실제로 있다 — 그런 건
    stem 을 만들지 않는다. 한 글자로 매칭을 허용하면 오매칭이 폭증한다.

    매칭뿐 아니라 **검색어**로도 쓴다 (TTJ011 A9 `gallerySearchList1`). 실측하면
    접미사가 붙은 쪽이 결과를 크게 놓친다 — `"곡성"` 280건 vs `"곡성군"` 82건,
    `"춘천"` 709건 vs `"춘천시"` 631건. 사진 키워드·촬영장소가 접미사를 자주 생략하기
    때문이라, 짧은 쪽으로 부르면 두 표기가 모두 걸린다.
    """
    for suffix in _SIGUNGU_SUFFIXES:
        if name.endswith(suffix):
            stem = name[: -len(suffix)]
            return stem if len(stem) >= 2 else name
    return name


class RegionNameIndex:
    """이름 문자열로 `REGION` 을 찾는 인메모리 색인 (A7·A8·**A9·A12**).

    `resolve_by_name()` 과 두 가지가 다르다.

    1. **행마다 DB 를 때리지 않는다.** A9 는 한 번에 7,000행 넘게 들어와서 행당 2쿼리는
       그 자체로 배치를 느리게 만든다. 지역 마스터는 269행뿐이라 통째로 올려두는 게 싸다.
    2. **시군구 접미사가 생략된 표기를 받는다** [실측 2026-08-19, TTJ011].
       A9 `galPhotographyLocation` 은 `"강원도 춘천"` 처럼 **시군구에서 `시`/`군` 을 떼고**
       적는 행이 섞여 있다(춘천 검색 709건 중 47건, 곡성 280건 중 44건). P2 에서 넣은
       시도 약칭만으로는 이 행들이 전부 매칭 실패한다 — A8 이 시도를 2글자로 줄여 썼던
       것과 같은 문제가 **시군구 쪽에서** 한 번 더 반복된 것이다.

    **정확 일치를 항상 먼저 본다.** 접미사 생략형은 그다음이고, 그마저도 같은 시도 안에서
    stem 이 겹치면(`고양시` vs `고양군` 같은 가상의 경우) 아예 매칭하지 않는다 — 조용히
    틀린 지역에 붙는 것보다 NULL 로 두고 원본 표기를 남기는 쪽이 낫다(TTJ014).
    """

    __slots__ = ("_exact", "_loose")

    def __init__(self, exact: dict[tuple[str, str], Region],
                 loose: dict[tuple[str, str], Region | None]) -> None:
        self._exact = exact
        self._loose = loose

    @classmethod
    def build(cls, db: Session) -> "RegionNameIndex":
        regions = db.scalars(select(Region)).all()
        aliases: dict[uuid_type, list[str]] = {}
        for region_id, alias in db.execute(
            select(RegionAlias.region_id, RegionAlias.alias)
        ).all():
            aliases.setdefault(region_id, []).append(alias)

        exact: dict[tuple[str, str], Region] = {}
        loose: dict[tuple[str, str], Region | None] = {}
        for region in regions:
            area_keys = {region.area_name, *aliases.get(region.id, [])}
            stem = sigungu_stem(region.sigungu_name)
            for area_key in area_keys:
                exact[(area_key, region.sigungu_name)] = region
                if stem == region.sigungu_name:
                    continue
                key = (area_key, stem)
                # 이미 다른 지역이 같은 stem 을 선점했으면 모호한 키로 못박는다(None)
                loose[key] = None if key in loose and loose[key] is not region else region
        return cls(exact, loose)

    def resolve(self, area_name: str, sigungu_name: str) -> Region | None:
        area_name = (area_name or "").strip()
        sigungu_name = (sigungu_name or "").strip()
        if not area_name or not sigungu_name:
            return None
        hit = self._exact.get((area_name, sigungu_name))
        if hit is not None:
            return hit
        return self._loose.get((area_name, sigungu_name))
