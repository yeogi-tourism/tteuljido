"""Bounded progress store for the local single-worker API; scoped to the user."""
from threading import Lock
from time import monotonic

from app.shared.exceptions import NotFound, ValidationFailed

_lock = Lock()
_runs: dict = {}
_labels = {
    "queued": "생성 요청을 접수했습니다.", "evidence": "지역·필수 조건에 맞는 관광 근거를 확인하고 있습니다.",
    "generation": "근거를 바탕으로 여행 후보를 만들고 있습니다.",
    "planning": "숙박·식사·관광 동선과 일정을 검증하고 있습니다.",
    "saving": "검증된 기획을 내 기획에 저장하고 있습니다.",
    "completed": "기획 저장이 완료되었습니다.", "failed": "기획 생성이 중단되었습니다.",
}


def key(ctx, request_id):
    return (str(ctx.org_id), str(ctx.user.id), request_id)


def begin(run_key):
    with _lock:
        expired = [k for k, v in _runs.items() if monotonic() - v["at"] > 3600]
        for k in expired:
            del _runs[k]
        if run_key in _runs:
            raise ValidationFailed("이미 처리한 생성 요청입니다. 새 요청으로 다시 시도해 주세요.", field="requestId")
        if len(_runs) >= 1000:
            raise ValidationFailed("현재 생성 요청이 많습니다. 잠시 후 다시 시도해 주세요.")
        _runs[run_key] = {"stage": "queued", "message": _labels["queued"], "at": monotonic()}


def update(run_key, stage, **fields):
    if run_key is None:
        return
    with _lock:
        _runs[run_key] = {"stage": stage, "message": _labels[stage], "at": monotonic(), **fields}


def read(run_key):
    with _lock:
        if run_key not in _runs:
            raise NotFound("아직 접수되지 않았거나 만료된 생성 요청입니다.")
        return {k: v for k, v in _runs[run_key].items() if k != "at"}
