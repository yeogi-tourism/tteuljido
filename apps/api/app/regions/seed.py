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
from app.shared.fetch_log import DbQuotaTracker, record_fetch
from app.shared.tour_api import ApiCode, TourApiClient, TourApiResult

# 시도 개편으로 구 명칭이 아직 A7·A8 등 3rd-party 응답에 돌아다니는 경우
# (`external-api-spec.md` 5장). `ldongCode2`는 항상 신 명칭을 돌려주므로,
# 여기에는 **API 응답에 실제로 나타나는 표기**만 별칭으로 추가한다.
#
# ⚠️ **2026-08-19 실측(TTJ010)으로 두 가지가 드러나 목록을 크게 늘렸다.**
#
# 1. **A8(두루누비)의 `sigun`은 2글자 약칭이다** — `"강원 고성군"` `"충남 태안군"`.
#    구·신 명칭만 넣어둔 상태에서는 **144개 코스 전부가 매칭 실패**였다(0/144).
#    시도 17종의 약칭을 전부 넣어야 A8이 비로소 붙는다.
# 2. **A7(고캠핑)의 `doNm`은 구·신 명칭이 한 데이터셋 안에 섞여 있다** —
#    춘천 캠핑장이 `"강원도"` 35건 + `"강원특별자치도"` 14건으로 갈라져 온다.
#    별칭이 없으면 그중 다수인 구 명칭 쪽이 통째로 사라진다.
#
# 광주·전남 통합(코드 `12`) 때문에 **`광주`·`광주광역시`·`전남`·`전라남도`가 모두
# 같은 `전남광주통합특별시`로 모인다.** 시군구명이 함께 비교되므로(아래 `resolve_by_name`)
# 넷을 같은 시도로 묶어도 잘못 붙지 않는다.
_PROVINCE_OLD_NAMES: dict[str, list[str]] = {
    "서울특별시": ["서울"],
    "부산광역시": ["부산"],
    "대구광역시": ["대구"],
    "인천광역시": ["인천"],
    "대전광역시": ["대전"],
    "울산광역시": ["울산"],
    "세종특별자치시": ["세종", "세종시"],
    "경기도": ["경기"],
    "강원특별자치도": ["강원도", "강원"],
    "충청북도": ["충북"],
    "충청남도": ["충남"],
    "전북특별자치도": ["전라북도", "전북"],
    "전남광주통합특별시": ["전라남도", "전남", "광주광역시", "광주"],
    "경상북도": ["경북"],
    "경상남도": ["경남"],
    "제주특별자치도": ["제주", "제주도"],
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


async def fetch_provinces(client: TourApiClient, db: Session) -> list[dict]:
    result = await client.call(ApiCode.A1_KOR, "ldongCode2", {}, num_of_rows=100)
    record_fetch(db, result)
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


async def fetch_sigungu(client: TourApiClient, db: Session, province_code: str) -> list[dict]:
    result = await client.call(
        ApiCode.A1_KOR, "ldongCode2", {"lDongRegnCd": province_code}, num_of_rows=100
    )
    record_fetch(db, result)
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
    db = SessionLocal()
    client = TourApiClient(quota=DbQuotaTracker(db))
    try:
        provinces = await fetch_provinces(client, db)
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
            sigungu_list = await fetch_sigungu(client, db, province_code)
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
        await client.aclose()
        db.close()


def run_aliases_only() -> None:
    """별칭만 다시 시드한다 — **공공API를 호출하지 않는다.**

        docker compose run --rm api python -m app.regions.seed --aliases-only

    `_PROVINCE_OLD_NAMES`는 새 API를 붙일 때마다 늘어난다(A8 약칭이 그랬다). 그때마다
    `ldongCode2` 18콜을 다시 태울 이유가 없어 별칭 경로를 따로 뺐다.
    """
    db = SessionLocal()
    try:
        _seed_province_aliases(db)
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    import sys

    if "--aliases-only" in sys.argv:
        run_aliases_only()
    else:
        asyncio.run(run())
