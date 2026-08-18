"""공공API 첫 연동 점검 — 인증키 판별 + `external-api-spec.md` 10장 미확정 5건 실측.

    docker compose run --rm api python scripts/tour_api_smoke.py

`apps/api/.env` 의 `TOUR_API_SERVICE_KEY` 를 읽는다. **키를 화면에 찍지 않는다** —
앞뒤 4글자만 남긴 지문으로만 표시한다 (TTJ064 마스킹 원칙).

왜 스크립트로 만드는가: 매뉴얼이 답을 주지 않는 항목이 여섯 개 있는데, 전부
**한 번 호출해 보면 끝나는** 것들이다. 추측으로 코드를 쓰고 나중에 틀린 걸 발견하는
것보다, 연동 첫날 열 번 남짓 호출해서 확정하는 편이 훨씬 싸다. 전체 소모량은
API 하나당 2~3콜이라 일일 한도(1,000)에 견주면 무시할 수준이다.

결과는 사람이 읽고 `external-api-spec.md` 10장에 옮겨 적는다. 자동 반영하지 않는다 —
"실측했다"는 판단은 사람이 해야 한다.
"""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import date
from urllib.parse import quote

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings  # noqa: E402
from app.shared.tour_api import (  # noqa: E402
    ApiCode,
    API_REGISTRY,
    AuthConfigError,
    QuotaExceededError,
    TourApiClient,
    TourApiResult,
)

OK = "✅"
NO = "❌"
HM = "⚠️ "


def fingerprint(key: str) -> str:
    """키를 식별은 되되 복원은 안 되게 줄인다. 로그·화면에 나가는 유일한 형태."""
    if len(key) < 12:
        return "(너무 짧음 — 키가 잘렸을 수 있다)"
    return f"{key[:4]}…{key[-4:]} (길이 {len(key)})"


# ---------------------------------------------------------------------------
# 0단계 — 인증키 판별
# ---------------------------------------------------------------------------


async def check_key(key: str) -> str | None:
    """Decoding 키인지 Encoding 키인지 실제 호출로 가린다.

    포털은 같은 키를 두 형태로 준다. 어느 쪽을 `.env` 에 넣었는지에 따라 처리가 다르다:

    - **Decoding 키** (`+`, `/`, `=` 가 그대로 보임) → 라이브러리에 인코딩을 맡긴다.
      `httpx` 의 `params=` 가 알아서 `+` → `%2B` 로 바꾼다. **우리 클라이언트가 이 방식이다.**
    - **Encoding 키** (`%2B`, `%2F` 처럼 이미 이스케이프됨) → 그대로 URL 에 붙여야 한다.
      `params=` 에 넣으면 `%` 가 다시 `%25` 로 인코딩돼(이중 인코딩) 코드 30 으로 떨어진다.

    반환값은 `.env` 에 넣어야 할 형태의 이름이다. `None` 이면 둘 다 실패한 것이다.
    """
    spec = API_REGISTRY[ApiCode.A1_KOR]
    url = f"{settings.TOUR_API_BASE_URL}/{spec.path}/ldongCode2"
    common = {
        "MobileOS": settings.TOUR_API_MOBILE_OS,
        "MobileApp": settings.TOUR_API_MOBILE_APP,
        "_type": "json",
        "numOfRows": 1,
        "pageNo": 1,
    }

    async with httpx.AsyncClient(timeout=settings.TOUR_API_TIMEOUT_SEC) as client:
        # ① 라이브러리 인코딩에 맡기기 = Decoding 키를 넣은 경우 맞는 방식
        try:
            r1 = await client.get(url, params={"serviceKey": key, **common})
            if '"resultCode":"0000"' in r1.text or "<resultCode>0000" in r1.text:
                return "decoding"
        except httpx.HTTPError:
            pass

        # ② 이미 인코딩된 값을 손대지 않고 붙이기 = Encoding 키를 넣은 경우 맞는 방식
        qs = "&".join(f"{k}={quote(str(v))}" for k, v in common.items())
        try:
            r2 = await client.get(f"{url}?serviceKey={key}&{qs}")
            if '"resultCode":"0000"' in r2.text or "<resultCode>0000" in r2.text:
                return "encoding"
        except httpx.HTTPError:
            pass

        # 둘 다 실패 — 응답 앞부분만 보여준다. 키가 섞여 나올 수 있으므로 URL 은 안 찍는다
        print(f"\n{NO} 두 방식 모두 실패했다. 마지막 응답 앞부분:")
        print("   " + r2.text[:300].replace("\n", " "))
    return None


# ---------------------------------------------------------------------------
# 1단계 — 미확정 항목 실측
# ---------------------------------------------------------------------------


def recent_months(n: int = 8) -> list[str]:
    """오늘부터 거꾸로 `YYYYMM` 목록. 지표 API 는 갱신이 월 1회라 최신 달이 비어 있다."""
    y, m = date.today().year, date.today().month
    out = []
    for _ in range(n):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        out.append(f"{y}{m:02d}")
    return out


async def probe_baseYm(
    client: TourApiClient, api: ApiCode, op: str, params: dict
) -> tuple[str | None, TourApiResult | None]:
    """데이터가 있는 가장 최근 `baseYm` 을 찾는다.

    지표·관광지 API 는 기준연월이 필수인데 **어느 달까지 채워져 있는지 매뉴얼에 없다.**
    최신 달부터 내려가며 첫 번째로 데이터가 있는 달을 쓴다.
    """
    for ym in recent_months():
        res = await client.call(api, op, {**params, "baseYm": ym}, num_of_rows=100)
        if res.ok and res.items:
            return ym, res
    return None, None


async def run_checks(client: TourApiClient) -> None:
    findings: list[tuple[str, str, str]] = []  # (번호, 판정, 설명)

    # --- Q1. A13~A15 에서 signguCd 를 빼면 시도 전체가 오는가 --------------
    # 온다면 콜 수가 시군구 229 → 시도 17 로 준다 (3장 예산 계산에 직결).
    #
    # tarSvcDemIxCd 를 반드시 함께 보낸다. 매뉴얼은 이 파라미터를 「옵션(0)」으로 적었지만
    # 생략하면 오류가 아니라 **0건**이 온다 (2026-08-17 실측). 처음엔 이걸 빼고 호출해서
    # 24개월 전부 빈 응답을 받고 "데이터 없음"으로 오판했다.
    ym, res = await probe_baseYm(
        client, ApiCode.A13_RESOURCE, "areaTarSvcDemList",
        {"areaCd": "51", "tarSvcDemIxCd": "11"},
    )
    if res is None:
        findings.append(("Q1", HM, "최근 8개월 어디에도 데이터가 없다. baseYm 범위 재확인 필요"))
    else:
        # signguCd="0" 은 시도 전체 집계 행이다 — 시군구 종류를 셀 때 제외한다
        sigungus = {i.get("signguCd") for i in res.items if i.get("signguCd") not in (None, "0")}
        if len(sigungus) > 1:
            findings.append(
                ("Q1", OK, f"시도 전체가 온다 (baseYm={ym}, 강원 시군구 {len(sigungus)}종 확인). 콜 수 17로 가능")
            )
        else:
            findings.append(
                ("Q1", NO, f"시군구 1종만 온다({sigungus}). signguCd 를 지정해 229콜로 돌아야 한다")
            )

    # --- Q2. A15 국제적 다양성 오퍼레이션명 -------------------------------
    # 매뉴얼이 「Call Back URL」칸과 「서비스 명세」표에 서로 다른 이름을 적어놨다.
    # 샘플 URI 의 areaIntlDivList 를 채택했는데, 그게 맞는지 본다.
    base_ym = ym or recent_months()[2]
    try:
        r = await client.call(
            ApiCode.A15_DIVERSITY,
            "areaIntlDivList",
            {"baseYm": base_ym, "areaCd": "51"},
            num_of_rows=5,
        )
        if r.ok or r.status == "no_data":
            findings.append(("Q2", OK, f"areaIntlDivList 유효 (status={r.status})"))
        else:
            findings.append(
                ("Q2", NO, f"실패 code={r.result_code} — areaTouDivList+intlDivIxCd 조합을 시도할 것")
            )
    except Exception as exc:  # noqa: BLE001
        findings.append(("Q2", NO, f"예외: {exc}"))

    # --- Q3. A16 반려동물의 contentTypeId 체계 ----------------------------
    # 매뉴얼 설명이 다국어 코드(75/76/…)로 적혀 있는데 국문 서비스다. 실제 값을 본다.
    r = await client.call(
        ApiCode.A16_PET, "areaBasedList2", {"lDongRegnCd": "51"}, num_of_rows=100
    )
    if r.ok and r.items:
        types = sorted({str(i.get("contenttypeid") or i.get("contentTypeId")) for i in r.items})
        korean = {"12", "14", "15", "25", "28", "32", "38", "39"}
        verdict = OK if set(types) & korean else NO
        findings.append(("Q3", verdict, f"실제 contentTypeId = {types} (국문 체계면 12/14/…)"))
    else:
        findings.append(("Q3", HM, f"목록을 못 받았다 (status={r.status})"))

    # --- Q4. A13 문화자원수요의 지표 파라미터명 ---------------------------
    # 매뉴얼은 tarExpDsIxCd 라 적었는데 응답 필드는 culResDemIxCd 다. 어느 쪽이 먹는지.
    # 둘 다 status=ok 로 온다 — 틀린 키는 조용히 무시되고 0건이 될 뿐이다. 건수로 갈린다.
    a = await client.call(
        ApiCode.A13_RESOURCE,
        "areaCulResDemList",
        {"baseYm": base_ym, "areaCd": "51", "tarExpDsIxCd": "12"},
        num_of_rows=5,
    )
    b = await client.call(
        ApiCode.A13_RESOURCE,
        "areaCulResDemList",
        {"baseYm": base_ym, "areaCd": "51", "culResDemIxCd": "12"},
        num_of_rows=5,
    )
    findings.append(
        ("Q4", OK if (a.ok or b.ok) else HM,
         f"tarExpDsIxCd={a.status}({len(a.items)}건) / culResDemIxCd={b.status}({len(b.items)}건)")
    )

    # --- Q5. A5 연관관광지 대분류의 실제 값 -------------------------------
    # PLACE_RELATION.relation_type enum(관광/음식/숙박)과 맞는지 대조한다.
    ym5, r5 = await probe_baseYm(
        client, ApiCode.A5_RELATED, "areaBasedList1", {"areaCd": "51", "signguCd": "51110"}
    )
    if r5:
        cats = sorted({str(i.get("rlteCtgryLclsNm")) for i in r5.items})
        findings.append(("Q5", OK, f"rlteCtgryLclsNm 실제 값 = {cats} (baseYm={ym5}, {r5.total_count}건)"))
    else:
        findings.append(("Q5", HM, "최근 8개월에 데이터가 없다. 데이터 기간(2024-05~2025-04) 확인 필요"))

    # --- Q6. A3 집중률의 응답 형태 ----------------------------------------
    # baseYmd 가 예측 대상일이 맞는지(=미래 날짜가 오는지) 눈으로 확인한다.
    # 여기가 틀리면 METRIC_SNAPSHOT 의 base_date/target_date 설계가 통째로 어긋난다.
    r6 = await client.call(
        ApiCode.A3_CONCENTRATION,
        "tatsCnctrRatedList",
        {"areaCd": "51", "signguCd": "51110"},
        num_of_rows=100,
    )
    if r6.ok and r6.items:
        days = sorted({str(i.get("baseYmd")) for i in r6.items})
        today = date.today().strftime("%Y%m%d")
        future = [d for d in days if d >= today]
        findings.append(
            ("Q6", OK if future else NO,
             f"baseYmd 범위 {days[0]}~{days[-1]} (오늘 {today}, 미래 {len(future)}일). "
             f"총 {r6.total_count}건 — 미래면 '예측 대상일'이 맞다")
        )
    else:
        findings.append(("Q6", HM, f"집중률을 못 받았다 (status={r6.status})"))

    print("\n" + "=" * 72)
    print("실측 결과 —  external-api-spec.md 10장에 옮겨 적을 것")
    print("=" * 72)
    labels = {
        "Q1": "A13~15 signguCd 생략 시 시도 전체?",
        "Q2": "A15 국제적 다양성 오퍼레이션명",
        "Q3": "A16 contentTypeId 체계",
        "Q4": "A13 문화자원수요 지표 파라미터명",
        "Q5": "A5 rlteCtgryLclsNm 값 목록",
        "Q6": "A3 baseYmd = 예측 대상일?",
    }
    for num, verdict, note in findings:
        print(f"{verdict} {num}  {labels[num]}")
        print(f"      {note}")


async def main() -> int:
    key = settings.TOUR_API_SERVICE_KEY.strip()
    if not key:
        print(f"{NO} TOUR_API_SERVICE_KEY 가 비어 있다. apps/api/.env 에 넣고 다시 실행할 것.")
        return 1

    print(f"인증키 지문: {fingerprint(key)}")
    print("키 판별 중… (A1 ldongCode2 로 2회 호출)\n")

    form = await check_key(key)
    if form is None:
        print(
            f"\n{NO} 인증키가 동작하지 않는다. 확인 순서:\n"
            "   1. 활용신청이 '승인' 상태인가 (신청 직후 30분~1시간 걸린다)\n"
            "   2. 키를 복사할 때 줄바꿈·공백이 섞이지 않았나\n"
            "   3. 운영계정 키를 개발 환경에서 쓰고 있지 않은가 (등록 IP 제한)"
        )
        return 1

    if form == "decoding":
        print(f"{OK} Decoding 키다. 지금 .env 그대로 두면 된다 — 우리 클라이언트와 맞는다.")
    else:
        print(
            f"{HM}Encoding 키다. **.env 를 Decoding 키로 바꿔라.**\n"
            "   우리 클라이언트는 httpx 의 params= 로 넘겨 자동 인코딩에 맡기는 구조라,\n"
            "   Encoding 키를 넣으면 이중 인코딩이 돼 코드 30 으로 떨어진다."
        )
        return 1

    client = TourApiClient()
    try:
        await run_checks(client)
    except AuthConfigError as exc:
        print(f"\n{NO} 인증 오류: {exc}")
        return 1
    except QuotaExceededError as exc:
        print(f"\n{NO} 한도 소진: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
