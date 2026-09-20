"""organization: area_code/sigungu_code -> ldong_code

구 TourAPI 지역코드(곡성 `38/7`, 춘천 `32/1`)를 **법정동 시군구 5자리**(`46720`, `51110`)로 바꾼다.

이유는 `external-api-spec.md` 5장에 있다. 요약하면 구 코드 체계는
공공API 16종 중 **7종(A2·A3·A4·A5·A13·A14·A15)이 아예 받지 않고**,
A1 v4.4 에서 코드표를 주던 `areaCode2` 오퍼레이션까지 삭제됐다.
F-O1 기회 점수의 입력 네 개가 전부 그 7종에서 나오므로 구 코드로는 수집 자체가 불가능하다.

기존 두 행은 공식 코드표(`한국관광공사_TourAPI_관광지_시군구_코드정보_v1.0.xlsx`)
값으로 직접 옮긴다 — 시드 데이터 2건뿐이라 매핑 테이블을 만들 이유가 없다.

Revision ID: a1c4d2e7b930
Revises: 5fcb2cf07fb6
Create Date: 2026-08-17 15:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4d2e7b930'
down_revision: Union[str, None] = '5fcb2cf07fb6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# 구 TourAPI 코드 -> 법정동 시군구 5자리
_FORWARD = {
    ("38", "7"): "46720",   # 전라남도 곡성군
    ("32", "1"): "51110",   # 강원특별자치도 춘천시
}


def upgrade() -> None:
    # nullable 로 먼저 붙인다 — 기존 행에 값을 채운 뒤에 NOT NULL 로 조인다.
    op.add_column('organization', sa.Column('ldong_code', sa.String(length=5), nullable=True))

    for (area, sigungu), ldong in _FORWARD.items():
        op.execute(
            sa.text(
                "UPDATE organization SET ldong_code = :ldong "
                "WHERE area_code = :area AND sigungu_code = :sigungu"
            ).bindparams(ldong=ldong, area=area, sigungu=sigungu)
        )

    # 매핑에 없는 행이 남아 있으면 여기서 멈추는 편이 낫다. 임의값으로 채우면
    # 그 회사는 이후 모든 수집·조회에서 조용히 엉뚱한 지역을 보게 된다.
    leftover = op.get_bind().execute(
        sa.text("SELECT code, area_code, sigungu_code FROM organization WHERE ldong_code IS NULL")
    ).fetchall()
    if leftover:
        raise RuntimeError(
            "법정동 코드로 옮기지 못한 회사가 있습니다: "
            + ", ".join(f"{c}({a}/{s})" for c, a, s in leftover)
            + ". 이 마이그레이션의 _FORWARD 에 매핑을 추가하고 다시 실행하세요. "
            "공식 코드표는 한국관광공사_TourAPI_관광지_시군구_코드정보_v1.0.xlsx 입니다."
        )

    op.alter_column('organization', 'ldong_code', nullable=False)
    op.drop_column('organization', 'sigungu_code')
    op.drop_column('organization', 'area_code')


def downgrade() -> None:
    op.add_column('organization', sa.Column('area_code', sa.String(length=8), nullable=True))
    op.add_column('organization', sa.Column('sigungu_code', sa.String(length=8), nullable=True))

    for (area, sigungu), ldong in _FORWARD.items():
        op.execute(
            sa.text(
                "UPDATE organization SET area_code = :area, sigungu_code = :sigungu "
                "WHERE ldong_code = :ldong"
            ).bindparams(area=area, sigungu=sigungu, ldong=ldong)
        )

    # 되돌릴 때는 막지 않는다. 구 체계에 대응값이 없는 지역이 정상적으로 있을 수 있고
    # (구 코드표에 없는 시군구), 그건 애초에 이 마이그레이션이 정방향인 이유다.
    op.execute("UPDATE organization SET area_code = '' WHERE area_code IS NULL")
    op.execute("UPDATE organization SET sigungu_code = '' WHERE sigungu_code IS NULL")
    op.alter_column('organization', 'area_code', nullable=False)
    op.alter_column('organization', 'sigungu_code', nullable=False)
    op.drop_column('organization', 'ldong_code')
