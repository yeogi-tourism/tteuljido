"""지역 마스터 조회·매칭 (TTJ002, TTJ012)."""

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
