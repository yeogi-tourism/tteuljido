"""`REGION` 마스터 실시간 시드 (TTJ012) — `ldongCode2`(A1) API 호출.

**xlsx 파싱을 쓰지 않는다** [2026-08-18 결정, `external-api-spec.md` 5장 ·
`docs/checklist-team1.md` P2]. 동봉 `한국관광공사_TourAPI_관광지_시군구_코드정보_v1.0.xlsx`는
포털 '맞춤형 데이터 다운로드'로 받은 게 아니라 매뉴얼 ZIP 부록이라 성격은 다르지만,
공모전 설명회에서 그 기능으로 받은 데이터는 OpenAPI 활용으로 인정하지 않는다고 명시돼
전 구간을 실시간 호출로 통일한다. xlsx는 이 스크립트가 채운 값과 **눈으로 대조**하는
용도로만 쓴다 — 자동 검증 도구는 아니다.

호출은 2단계다 (A1 매뉴얼 1139행 이하, `lDongListYn` 목록조회는 쓰지 않는다 — 시도별로
불러도 총 18콜뿐이라 굳이 한 번에 다 받을 필요가 없다):

1. `lDongRegnCd` 없이 호출 → 시도 목록 (`code`=2자리, `name`=시도명) — 전국이 한 번에 온다
2. 시도마다 `lDongRegnCd=<시도코드>` 로 호출 → 그 시도의 시군구 목록 (`code`=3자리, `name`=시군구명)

`REGION.ldong_code = 시도코드(2) + 시군구코드(3)`. 시도 1콜 + 시군구 17콜 = 총 18콜
(일일 한도 1,000 대비 무시할 수준, `external-api-spec.md` 3장).

    docker compose exec api python -m app.regions.seed

여러 번 실행해도 안전하다 — 이미 있는 `ldong_code`는 명칭만 최신값으로 갱신한다(upsert).
자동으로 컨테이너 시작 때 돌리지 않는다(`app/seeds.py`와 달리 `docker-compose.yml`에
넣지 않았다) — 외부 API·네트워크에 기동이 걸리게 하고 싶지 않아서다. 지역 마스터는
자주 바뀌지 않으니 수동 실행으로 충분하다.
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.regions.models import Region, RegionAlias
from app.shared.db import SessionLocal
from app.shared.tour_api import ApiCode, TourApiClient, TourApiResult

# 시도 개편으로 구 명칭이 아직 A7·A8 등 3rd-party 응답에 돌아다니는 경우
# (`external-api-spec.md` 5장). `ldongCode2`는 항상 신 명칭을 돌려주므로,
# 구 명칭만 별칭으로 추가하면 된다.
_PROVINCE_OLD_NAMES: dict[str, list[str]] = {
    "강원특별자치도": ["강원도"],
    "전북특별자치도": ["전라북도"],
}
# 표기 차이가 실제로 부딪히는 API — 이름 문자열만 주는 두 곳뿐이다 (5장).
_ALIAS_SOURCE_APIS = ("A7", "A8")


def _require_ok(result: TourApiResult, context: str) -> list[dict]:
    if not result.ok:
        raise RuntimeError(
            f"ldongCode2 호출 실패 ({context}): status={result.status} "
            f"code={result.result_code} msg={result.error_message}"
        )
    if result.total_count and len(result.items) < result.total_count:
        # 페이지네이션 누락 의심 — 조용히 일부만 시드하면 나중에 "지역이 안 보인다"는
        # 버그로 재발견된다. 시도·시군구 둘 다 100건을 넘지 않는다고 알려져 있으므로
        # (전국 17개 시도, 최대 시군구 수는 경기 31개) 여기 걸리면 매뉴얼 가정이 틀린 것이다.
        raise RuntimeError(
            f"{context}: 받은 {len(result.items)}건 < 전체 {result.total_count}건 — "
            f"num_of_rows 를 늘리거나 페이지 순회를 추가할 것."
        )
    return result.items


async def fetch_provinces(client: TourApiClient) -> list[dict]:
    result = await client.call(ApiCode.A1_KOR, "ldongCode2", {}, num_of_rows=100)
    return _require_ok(result, "시도 목록")


def _is_self_contained(province_code: str) -> bool:
    """세종처럼 하위 시군구가 없는 광역단위 — 실측으로 드러난 케이스.

    이런 시도는 시도 목록 자체에서 `code`가 2자리가 아니라 이미 완성된 5자리
    법정동 코드로 온다(`36110`, 이름도 `세종특별자치시`로 자기 자신). 이 코드로
    시군구 목록을 다시 조회하면 자기 자신 1건만 그대로 돌아온다 — 매뉴얼에 없는
    동작이라 실측(2026-08-18)으로 확인했다. 시도명을 하드코딩하지 않고 자릿수로
    판별한다 — 같은 패턴의 다른 시도가 생겨도 대응된다.
    """
    return len(province_code) == 5


async def fetch_sigungu(client: TourApiClient, province_code: str) -> list[dict]:
    result = await client.call(
        ApiCode.A1_KOR, "ldongCode2", {"lDongRegnCd": province_code}, num_of_rows=100
    )
    return _require_ok(result, f"시군구 목록 (시도 {province_code})")


def _upsert_region(db: Session, ldong_code: str, area_name: str, sigungu_name: str) -> Region:
    region = db.scalar(select(Region).where(Region.ldong_code == ldong_code))
    if region is None:
        region = Region(ldong_code=ldong_code, area_name=area_name, sigungu_name=sigungu_name)
        db.add(region)
        db.flush()
        print(f"[seed] region 생성: {ldong_code} {area_name} {sigungu_name}")
    elif region.area_name != area_name or region.sigungu_name != sigungu_name:
        print(
            f"[seed] region 명칭 갱신: {ldong_code} "
            f"{region.area_name}/{region.sigungu_name} -> {area_name}/{sigungu_name}"
        )
        region.area_name = area_name
        region.sigungu_name = sigungu_name
    else:
        print(f"[seed] region 존재: {ldong_code} — 건너뜀")
    return region


def _seed_province_aliases(db: Session) -> None:
    """구·신 명칭 별칭 — A7·A8 이름 매칭용 (`checklist-team1.md` P2)."""
    for new_name, old_names in _PROVINCE_OLD_NAMES.items():
        regions = db.scalars(select(Region).where(Region.area_name == new_name)).all()
        if not regions:
            print(f"[seed] 별칭 대상 없음: {new_name} (region 시드가 먼저 성공했는지 확인)")
            continue
        added = 0
        for region in regions:
            for old_name in old_names:
                for api in _ALIAS_SOURCE_APIS:
                    exists = db.scalar(
                        select(RegionAlias).where(
                            RegionAlias.region_id == region.id,
                            RegionAlias.alias == old_name,
                            RegionAlias.source_api == api,
                        )
                    )
                    if exists is not None:
                        continue
                    db.add(RegionAlias(region_id=region.id, alias=old_name, source_api=api))
                    added += 1
        print(f"[seed] 별칭 추가: {new_name} <- {old_names} ({added}건, 대상 시군구 {len(regions)}개)")


async def run() -> None:
    client = TourApiClient()
    db = SessionLocal()
    try:
        provinces = await fetch_provinces(client)
        print(f"[seed] 시도 {len(provinces)}개 수신")

        total = 0
        for province in provinces:
            raw_code = str(province["code"])
            province_name = str(province["name"])

            if _is_self_contained(raw_code):
                _upsert_region(db, raw_code, province_name, province_name)
                total += 1
                continue

            province_code = raw_code.zfill(2)
            sigungu_list = await fetch_sigungu(client, province_code)
            for sigungu in sigungu_list:
                sigungu_code = str(sigungu["code"]).zfill(3)
                sigungu_name = str(sigungu["name"])
                ldong_code = f"{province_code}{sigungu_code}"
                if len(ldong_code) != 5:
                    print(
                        f"[seed] ⚠️ 코드 길이 이상 — 건너뜀: "
                        f"{province_name}/{sigungu_name} = {ldong_code!r}"
                    )
                    continue
                _upsert_region(db, ldong_code, province_name, sigungu_name)
                total += 1

        db.commit()
        print(f"[seed] region 총 {total}건 반영 (시도 {len(provinces)}개)")

        _seed_province_aliases(db)
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(run())
