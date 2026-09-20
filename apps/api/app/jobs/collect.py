"""TTJ016 — 수집 작업 스케줄링. 배포 목표 형태(`deployment-spec.md` 7-1)의 진입점.

    docker compose exec -T api python -m app.jobs.collect

EC2 crontab 이 매일 03:00 에 이 한 줄을 부르는 것으로 6종 수집기(`collect_visitor`·
`collect_concentration`·`collect_demand`·`collect_places`·`collect_themes`·
`collect_media`) + 파생지표 배치(`derive_metrics`)를 순서대로 돈다. 지금까지는 이
7개를 사람이 각자 다른 인자로 따로 실행했다(P3~P4) — 이 모듈이 그 인자 계산과
실행 순서를 대신한다.

**이 모듈이 새로 하는 일 셋, 기존 것과 겹치지 않게:**

1. **갱신 주기별로 오늘 이 job 을 실제로 돌릴지 판정한다** (`JOB_RUN` 테이블 기반).
   API 마다 갱신 빈도가 다르다 — A3(집중률)는 매일 값이 바뀌지만 A4·A5(중심·연관
   관광지)는 매월 8일에만 바뀐다(`collect_places.py` 실측). **A6·A7·A8·A11·A16(테마)과
   A9·A10·A12(미디어) 수집기는 `collect_visitor`·`collect_demand`·`collect_places`와
   달리 "이미 수집됨" 판정 로직이 아예 없다** — 매일 돌리면 정적인 전국 데이터를
   그대로 재수집해 API 한도만 태운다. 그래서 이 여섯은 오케스트레이터 층에서
   주기를 강제한다. 반대로 A2·A3·A13~A15·A1·A4·A5 는 각 스크립트 안에 이미 "이미
   수집됨" 스킵이 있어(TTJ006~009) 매일 불러도 대부분 DB 조회 한 번으로 끝난다 —
   그래도 월간 주기인 A13~A15·A1·A4·A5 는 굳이 매일 그 조회조차 반복할 이유가 없어
   여기서도 월 1회로 못박는다.
2. **job 하나의 실패가 다음 job 을 막지 않게 한다.** `TourApiClient.call()`은
   `QuotaExceededError`·`AuthConfigError`·`UnknownOperationError`를 **예외로 던진다**
   (`shared/tour_api.py`) — HTTP 콜 안의 재시도(2s→4s→8s)와는 다른 층위라, 지금까지의
   `collect_*.py` 6종은 이 예외를 하나도 잡지 않는다. 사람이 콘솔에서 스크립트 하나만
   돌릴 때는 트레이스백이 그대로 보여 문제없었지만, 스케줄러가 7개를 순서대로 무인
   실행할 때 하나가 이 예외로 죽으면 **그 뒤 6개가 통째로 안 돈다.** 여기서 job 마다
   따로 감싸 잡고 다음 job 으로 넘어간다(F-D1 "배치 전체 중단 금지"의 job 레벨 버전).
3. **"마지막 성공 시각"과 "실패 건"을 DB 에서 조회 가능하게 남긴다.** `API_FETCH_LOG`는
   HTTP 콜 1건 단위라 "오늘 A3 수집이 통째로 됐는지"는 거기서 바로 안 보인다.
   `app/jobs/models.py::JobRun`이 job 1회 실행 단위로 그 답을 준다(완료 기준).

**하지 않는 것 (범위 밖, 다음 단계 후보):**

- (2026-09-20 갱신) 기회 카드 재계산(`opportunity_cards`)과 청킹·임베딩 유지(`collect_chunks`·
  `embed_chunks`)는 이제 이 모듈의 job 으로 들어와 있다 — 카드를 최신 지표로 매일 다시 계산하고
  (기준 미달 카드는 지워진다), 새로 생기거나 바뀐 청크를 하루 상한(`EMBEDDING_JOB_DAILY_CAP`)
  안에서 임베딩한다. 각각 `OPPORTUNITY_JOB_ENABLED`·`EMBEDDING_JOB_DAILY_CAP=0`으로 끌 수 있다.
- A1 계열의 증분 갱신(`areaBasedSyncList2`, `data-model.md` 236행 각주)은 아직 안 썼다 —
  지금은 매번 전량 재수집이다. 도입하면 월간 주기를 더 짧게 당길 여지가 생기지만,
  응답 파싱 방식이 달라져 각 `collect_*.py` 내부를 고쳐야 하는 별도 작업이다.
"""

from __future__ import annotations

import asyncio
import contextlib
import io
import sys
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.jobs.models import JobRun
from app.metrics import collect_concentration, collect_demand, collect_visitor, derive_metrics
from app.metrics.models import MetricSnapshot
from app.places import collect_media, collect_places, collect_themes
from app.places.collect_media import MEDIA_TYPE_BY_API
from app.places.collect_themes import THEME_BY_API
from app.rag import collect_chunks, collect_embeddings
from app.shared.db import SessionLocal
from app.shared.tour_api import AuthConfigError, QuotaExceededError, UnknownOperationError

# job_name -> 갱신 주기. 순서가 곧 실행 순서다.
#
# A3 를 맨 앞에 두는 이유: 일일 한도의 절반을 먹는 유일한 API 라(`external-api-spec.md`
# 3장) 예산이 남아 있을 때 가장 먼저 쓴다 — `checklist-team1.md` "TTJ016 재시도에서
# A3 를 최우선으로"가 그대로 실행 순서가 됐다. `derive_metrics` 를 맨 뒤에 두는 이유는
# 그 앞의 여섯이 갱신한 `METRIC_SNAPSHOT`·`PLACE`·`PLACE_THEME` 를 읽어서 계산하기
# 때문 — 먼저 돌리면 어제 값으로 파생지표를 계산하게 된다.
# 월간 지표(`collect_demand`)·장소(`collect_places`)를 `weekly`로 둔 이유: 공사는 월말 2~3주 뒤에 그 달 치를
# 공개하는데(2026-09-20 실측: 8월 치가 9/12에는 0건, 9/20에는 조회됨), `monthly`로 두면 공개 전에 돈 실행이
# "성공(0건)"으로 기록돼 다음 달까지 재시도하지 않고, 다음 실행은 그다음 달 치를 요청해 **한 달 치를 영영 놓친다**.
# 주 1회로 재시도하면 공개된 뒤 늦어도 일주일 안에 받는다(이미 받은 달은 각 수집기가 호출 없이 건너뛴다).
# `opportunity_cards`는 `derive_metrics` 바로 뒤에 둔다 — 그 지표를 읽어서 점수를 계산하기 때문이다.
# `embed_chunks`는 배치 사이 대기(분당 한도)로 오래 걸리므로 맨 뒤에 둬서 다른 job 을 막지 않는다.
JOBS: list[tuple[str, str]] = [
    ("collect_concentration", "daily"),
    ("collect_visitor", "daily"),
    ("collect_demand", "weekly"),
    ("collect_places", "weekly"),
    ("collect_themes", "weekly"),
    ("collect_media", "weekly"),
    ("collect_chunks", "weekly"),
    ("derive_metrics", "daily"),
    ("opportunity_cards", "daily"),
    ("cleanup_auth", "daily"),
    ("embed_chunks", "daily"),
]

# 테마·미디어는 데이터가 정적이라 매일 돌 이유가 없다(위 모듈 docstring 1번) — 다만
# 이 값 자체는 **측정한 게 아니라 정한 값**이다. A4·A5(월 1회, 매월 8일)처럼 실측으로
# 확인된 주기가 아니고, 매뉴얼에도 A6~A12·A16 의 갱신 주기가 없다. 데이터가 자주
# 바뀌는 것으로 드러나면 이 상수만 좁히면 된다.
_STATIC_SOURCE_FREQUENCY_NOTE = "실측 아님 — 갱신 주기 정보가 매뉴얼에 없어 임의로 정함"

# A2(방문자수)는 발행 지연이 ~1개월이다(실측, `collect_visitor.py` 설계결정 4). 한 번도
# 못 모았을 때의 초기 백필 폭과, 매일 재요청하는 "아직 미발행" 구간의 상한을 둘 다
# 이 값으로 묶는다 — 지연이 이보다 길어지면 값을 늘려야 한다.
_A2_CATCHUP_WINDOW_DAYS = 45


def _previous_month_ym(today: date) -> str:
    """`YYYYMM` — 이번 달이 아니라 **전달**.

    A4·A5 는 "최신 baseYm 은 호출 시점의 전달"이 실측으로 확인돼 있다(`collect_places.py`
    설계결정 2). A13~A15(`collect_demand`)는 같은 기관(데이터랩)의 같은 월간 통계라 같은
    지연 패턴으로 보고 이 값을 그대로 쓴다 — **이쪽은 아직 실측하지 않은 유추**다. 이번 달
    (`baseYm=오늘 기준 YYYYMM`)로 불러 실제로 0건이 오는지는 다음 실행 로그로 확인 가능
    (`JOB_RUN.summary`).
    """
    first_of_this_month = today.replace(day=1)
    last_month_end = first_of_this_month - timedelta(days=1)
    return f"{last_month_end:%Y%m}"


def _demand_months(today: date) -> list[str]:
    """`collect_demand`가 요청할 월 — 전달과 그 이전 달(최신 먼저).

    전달 치가 아직 공개 전이면 0건이 오고, 그 달 치는 공개된 뒤 다음 실행에서 채워진다. 그 이전 달도
    함께 요청해 두면 예전 실행이 놓친 달도 메워진다. 이미 받은 달은 `collect_demand`가 호출 없이 건너뛴다.
    """
    first_of_this_month = today.replace(day=1)
    prev_end = first_of_this_month - timedelta(days=1)
    prev2_end = prev_end.replace(day=1) - timedelta(days=1)
    return [f"{prev_end:%Y%m}", f"{prev2_end:%Y%m}"]


def _visitor_window(db: Session, today: date) -> tuple[date, date] | None:
    """A2 증분 수집 범위 = (마지막으로 `ok` 확보된 날 + 1일) ~ 오늘.

    `collect_visitor.py`는 "최근 N일을 자동 추정하지 않는다"고 명시적으로 정했다
    (설계결정 4) — 그건 **사람이 스크립트를 직접 돌릴 때** 잘못된 짐작으로 빈 호출을
    반복하지 말라는 뜻이었지, 스케줄러가 매일 "어디까지 했더라"를 스스로 판단하지
    말라는 뜻은 아니다(TTJ016 이 그 판단을 맡기로 이미 위임돼 있다 — 같은 파일
    설계결정 4 끝줄). 아직 발행 안 된 날짜를 요청해도 `collect_one_day`가 `no_data`로
    싸게 끝내므로(1콜) 매일 재시도해도 손해가 크지 않다 — 다만 무한정 넓어지지
    않도록 `_A2_CATCHUP_WINDOW_DAYS`로 상한을 둔다.

    반환값이 `None`이면 "오늘 날짜까지 이미 다 시도했다"는 뜻 — 이 경우 job 자체를
    건너뛴다(빈 범위로 `collect_visitor.run()`을 부르는 것보다 명확하다).
    """
    latest = db.scalar(
        select(func.max(MetricSnapshot.target_date)).where(
            MetricSnapshot.metric_type == "visitor_count",
            MetricSnapshot.status == "ok",
        )
    )
    start = (latest + timedelta(days=1)) if latest else today - timedelta(days=_A2_CATCHUP_WINDOW_DAYS)
    if start > today:
        return None
    earliest_allowed = today - timedelta(days=_A2_CATCHUP_WINDOW_DAYS)
    if start < earliest_allowed:
        start = earliest_allowed
    return start, today


def _should_run(db: Session, job_name: str, frequency: str, now: datetime) -> bool:
    """이 job 을 지금 실제로 돌려야 하는지. `daily`는 항상 그렇다.

    `weekly`/`monthly`는 `JOB_RUN`에서 **가장 최근 성공(success) 기록**을 찾아
    비교한다 — `failed`는 "시도했다"일 뿐 "갱신됐다"가 아니므로 실패 다음 날도 다시
    시도해야 한다(성공 기준으로만 주기를 센다).
    """
    if frequency == "daily":
        return True

    last_success = db.scalar(
        select(func.max(JobRun.started_at)).where(
            JobRun.job_name == job_name, JobRun.status == "success"
        )
    )
    if last_success is None:
        return True
    if frequency == "weekly":
        return (now - last_success) >= timedelta(days=7)
    if frequency == "monthly":
        return (last_success.year, last_success.month) != (now.year, now.month)
    raise ValueError(f"알 수 없는 frequency: {frequency!r} ({job_name})")


@contextlib.contextmanager
def _tee_stdout():
    """`print()` 출력을 실제 stdout(=cron 로그 파일)과 버퍼 양쪽에 동시에 흘린다.

    수집기 6종·`derive_metrics`는 진행 상황을 전부 `print()`로만 알린다(구조화된
    반환값이 없다) — 6개 스크립트 내부를 고치는 대신, 여기서 출력을 가로채
    `JOB_RUN.summary`에 담는다. 실패든 성공이든 사람이 읽는 텍스트가 그대로
    DB 조회로 남는다(완료 기준 "실패 건을 로그에서 확인 가능").
    """
    buf = io.StringIO()
    real_stdout = sys.stdout

    class _Tee:
        def write(self, s: str) -> int:
            real_stdout.write(s)
            buf.write(s)
            return len(s)

        def flush(self) -> None:
            real_stdout.flush()

    sys.stdout = _Tee()
    try:
        yield buf
    finally:
        sys.stdout = real_stdout


async def _run_target(job_name: str, today: date, db: Session) -> None:
    """job 이름 하나를 실제 파라미터로 호출한다. 동기(`derive_metrics.run`)·비동기
    (나머지 6개) 함수가 섞여 있어 이 함수가 그 차이를 흡수한다."""
    regions = settings.collect_target_region_list

    if job_name == "collect_concentration":
        await collect_concentration.run(regions)
    elif job_name == "collect_visitor":
        window = _visitor_window(db, today)
        if window is None:
            print("collect_visitor — 오늘 날짜까지 이미 다 시도했다, 건너뜀")
            return
        start, end = window
        await collect_visitor.run(start, end)
    elif job_name == "collect_demand":
        for base_ym in _demand_months(today):
            await collect_demand.run(base_ym)
    elif job_name == "collect_places":
        await collect_places.run(regions, _previous_month_ym(today))
    elif job_name == "collect_themes":
        print(f"[참고] {_STATIC_SOURCE_FREQUENCY_NOTE}")
        await collect_themes.run(regions, set(THEME_BY_API), pet_detail=False)
    elif job_name == "collect_media":
        print(f"[참고] {_STATIC_SOURCE_FREQUENCY_NOTE}")
        await collect_media.run(regions, set(MEDIA_TYPE_BY_API), with_overview=False)
    elif job_name == "collect_chunks":
        # 상세 소개문(`--details`)은 장소당 API 1콜이라 자동 배치에서는 켜지 않는다 — 이미 받은 데이터로 만드는 청킹만
        await collect_chunks.run(regions, include_details=False)
    elif job_name == "derive_metrics":
        derive_metrics.run(dry_run=False, as_of=today)
    elif job_name == "opportunity_cards":
        if not settings.OPPORTUNITY_JOB_ENABLED:
            print("OPPORTUNITY_JOB_ENABLED=false — 카드 자동 재계산을 건너뜀")
            return
        from app.opportunities.service import generate_cards

        summary = generate_cards(db, call_llm=settings.OPPORTUNITY_JOB_CALL_LLM, today=today)
        print(
            f"지역 {summary.regions_evaluated}곳 평가, 게이트 통과 {summary.regions_gated_in}곳 — "
            f"카드 생성 {summary.cards_created} · 갱신 {summary.cards_updated} · "
            f"오래된 카드 삭제 {summary.cards_deleted_stale} (총 {summary.cards_total}장), "
            f"알림 {summary.notifications_created}건(중복 {summary.notifications_deduped})"
        )
    elif job_name == "embed_chunks":
        cap = settings.EMBEDDING_JOB_DAILY_CAP
        if cap <= 0:
            print("EMBEDDING_JOB_DAILY_CAP=0 — 자동 임베딩을 건너뜀")
            return
        collect_embeddings.run(
            regions,
            settings.EMBEDDING_BATCH_SIZE,
            max_chunks=cap,
            gap_sec=settings.EMBEDDING_JOB_BATCH_GAP_SEC,
        )
    elif job_name == "cleanup_auth":
        from app.auth.cleanup import purge

        print(f"cleanup_auth — {purge(db)}")
    else:
        raise ValueError(f"알 수 없는 job: {job_name}")


async def _run_job(bookkeeping_db: Session, job_name: str, frequency: str, today: date) -> None:
    now = datetime.now(timezone.utc)
    if not _should_run(bookkeeping_db, job_name, frequency, now):
        print(f"⏭️  {job_name} — {frequency} 주기, 이번 주기 내 이미 성공 — 건너뜀")
        return

    run = JobRun(job_name=job_name, frequency=frequency, status="running")
    bookkeeping_db.add(run)
    bookkeeping_db.commit()

    print(f"\n▶ {job_name} 시작 ({frequency})")

    max_attempts = 1 + settings.JOB_RETRY_MAX
    for attempt in range(1, max_attempts + 1):
        run.attempt = attempt
        try:
            with _tee_stdout() as buf:
                await _run_target(job_name, today, bookkeeping_db)
            run.status = "success"
            run.error_message = None
            run.summary = buf.getvalue()[-4000:]
            break
        except (QuotaExceededError, AuthConfigError, UnknownOperationError) as exc:
            # 재시도가 무의미한 종류 — `shared/tour_api.py` 문서 그대로 즉시 실패 처리.
            # 다음 날(Quota)이나 설정 수정(Auth) 전까지는 다시 시도해도 같은 결과다.
            run.status = "failed"
            run.error_message = str(exc)[:500]
            run.summary = buf.getvalue()[-4000:]
            print(f"❌ {job_name} — 재시도 불가 오류: {exc}")
            break
        except (Exception, SystemExit) as exc:  # noqa: BLE001 — job 하나의 예기치 못한 실패로 나머지가 죽으면 안 된다(수집기 일부는 SystemExit 로 중단한다)
            run.status = "failed"
            run.error_message = str(exc)[:500]
            run.summary = buf.getvalue()[-4000:]
            if attempt < max_attempts:
                print(
                    f"⚠️  {job_name} 시도 {attempt}/{max_attempts} 실패: {exc!r} — "
                    f"{settings.JOB_RETRY_BACKOFF_SEC:.0f}초 후 재시도"
                )
                await asyncio.sleep(settings.JOB_RETRY_BACKOFF_SEC)
                continue
            print(f"❌ {job_name} — {max_attempts}회 모두 실패: {exc!r}")
            break

    run.finished_at = datetime.now(timezone.utc)
    bookkeeping_db.commit()

    mark = "✅" if run.status == "success" else "❌"
    print(f"{mark} {job_name} 종료 — status={run.status} attempt={run.attempt}")


async def run(today: date | None = None) -> None:
    today = today or date.today()
    db = SessionLocal()
    try:
        print(f"=== app.jobs.collect — 기준일 {today:%Y-%m-%d} ===")
        for job_name, frequency in JOBS:
            # job 하나가 여기서 무엇을 던지든(위 except 가 못 잡는 종류라 해도)
            # 다음 job 은 반드시 시도한다 — F-D1 "배치 전체 중단 금지"의 오케스트레이터 버전.
            try:
                await _run_job(db, job_name, frequency, today)
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                print(f"❌ {job_name} — `_run_job` 자체가 실패(버그 가능성): {exc!r}")

        failed = db.scalars(
            select(JobRun.job_name).where(
                JobRun.status == "failed",
                JobRun.started_at >= datetime.now(timezone.utc) - timedelta(hours=24),
            )
        ).all()
        print("\n=== 요약 ===")
        print(f"최근 24시간 실패 job: {sorted(set(failed)) or '없음'}")
        print("실패 상세: SELECT job_name, started_at, error_message FROM job_run "
              "WHERE status='failed' ORDER BY started_at DESC;")
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(run())
