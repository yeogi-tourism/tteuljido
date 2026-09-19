"""LLM 실행 로그 기록과 집계.

민감정보 마스킹과 집계 기준은 docs/spec/prompt-spec.md 7-2, 8장에 따른다.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timezone
from decimal import Decimal
import re
from time import perf_counter
import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.proposals.models import LlmRunLog, PromptTemplate
from app.shared.db import SessionLocal
from app.shared.llm.base import LLMClient, LLMResult, Profile
from app.shared.exceptions import LlmBudgetExceeded

logger = logging.getLogger(__name__)
_MASK = "[MASKED]"
_PATTERNS = (
    re.compile(r"(?i)authorization\s*:\s*(?:bearer\s+)?[^\s,;<]+"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/-]+=*"),
    re.compile(r"(?i)(?:api[_-]?key|serviceKey)[\"']?\s*[:=]\s*[\"']?[^\s&<\"'}]+"),
    re.compile(r"\b01[016789]-?\d{3,4}-?\d{4}\b"),
    re.compile(r"\b0(?:2|[3-6][1-5])-?\d{3,4}-?\d{4}\b"),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"\b\d{6}-?[1-4]\d{6}\b"),
    re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|AKIA[A-Z0-9]{12,})\b"),
    re.compile(r"\bAIza[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
)


def mask_sensitive(value: str | None) -> str | None:
    """로그에 허용된 사용자 입력에서 키·전화·메일·주민번호를 제거한다."""
    if value is None:
        return None
    masked = value
    for pattern in _PATTERNS:
        masked = pattern.sub(_MASK, masked)
    return masked[:4000]


def _error_text(result: LLMResult) -> str | None:
    return None if result.stop_reason == "complete" else result.stop_reason


def _persist_log(row: LlmRunLog) -> None:
    """감사 로그 1행을 독립 세션에서 커밋한다 — 호출자 트랜잭션을 건드리지 않는다(QUAL-04).

    로그 기록 실패가 생성 흐름을 막지 않는다.
    """
    log_db = SessionLocal()
    try:
        log_db.add(row)
        log_db.commit()
    except Exception:  # noqa: BLE001
        log_db.rollback()
        logger.warning("LLM_RUN_LOG 기록 실패", exc_info=True)
    finally:
        log_db.close()


class LoggedLLMClient:
    """기존 LLMClient 계약을 유지하며 호출당 로그 한 행을 추가한다."""

    def __init__(
        self,
        client: LLMClient,
        db: Session,
        *,
        org_id,
        template: PromptTemplate,
        feature: str,
        user_input: str | None = None,
        proposal_id=None,
        evidence_ids: list[str] | None = None,
        request_id: uuid.UUID | None = None,
        retry_count: int = 0,
    ) -> None:
        self._client = client
        self._db = db
        self._metadata = {
            "org_id": org_id,
            "proposal_id": proposal_id,
            "template_id": template.id,
            "feature": feature,
            "prompt_version": template.version,
            "evidence_ids": evidence_ids or [],
            "masked_user_input": mask_sensitive(user_input),
            "request_id": request_id or uuid.uuid4(),
            "retry_count": retry_count,
        }

    def generate(
        self,
        system: str,
        user: str,
        schema: dict | None,
        profile: Profile,
        max_output_tokens: int,
    ) -> LLMResult:
        today = datetime.now(timezone.utc).date()
        start = datetime.combine(today, time.min, tzinfo=timezone.utc)
        used = self._db.scalar(select(func.count(LlmRunLog.id)).where(
            LlmRunLog.created_at >= start
        )) or 0
        if used >= settings.LLM_DAILY_CALL_BUDGET:
            raise LlmBudgetExceeded("일일 생성 한도에 도달했습니다. 내일 다시 시도해 주세요.")
        started = perf_counter()
        try:
            result = self._client.generate(
                system=system,
                user=user,
                schema=schema,
                profile=profile,
                max_output_tokens=max_output_tokens,
            )
        except Exception as exc:
            _persist_log(LlmRunLog(
                **self._metadata,
                model="unknown",
                latency_ms=round((perf_counter() - started) * 1000),
                stop_reason="error",
                error=(mask_sensitive(str(exc)) or "")[:500],
            ))
            raise
        cost = (
            Decimal(result.input_tokens) * Decimal(str(settings.LLM_INPUT_COST_PER_MILLION_USD))
            + Decimal(result.output_tokens) * Decimal(str(settings.LLM_OUTPUT_COST_PER_MILLION_USD))
        ) / Decimal(1_000_000)
        _persist_log(LlmRunLog(
            **self._metadata,
            model=result.model,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            estimated_cost=cost,
            latency_ms=result.latency_ms,
            stop_reason=result.stop_reason,
            error=_error_text(result),
        ))
        return result


def usage_summary(db: Session, org_id, start: date, end: date) -> dict:
    if start > end:
        raise ValueError("startDate는 endDate보다 늦을 수 없습니다.")
    start_at = datetime.combine(start, time.min, tzinfo=timezone.utc)
    end_at = datetime.combine(end, time.max, tzinfo=timezone.utc)
    rows = db.scalars(select(LlmRunLog).where(
        LlmRunLog.org_id == org_id,
        LlmRunLog.created_at >= start_at,
        LlmRunLog.created_at <= end_at,
    ).order_by(LlmRunLog.created_at)).all()
    grouped: dict[tuple[date, str], list[LlmRunLog]] = defaultdict(list)
    daily_calls: dict[date, int] = defaultdict(int)
    daily_costs: dict[date, Decimal] = defaultdict(Decimal)
    for row in rows:
        grouped[(row.created_at.date(), row.feature)].append(row)
        daily_calls[row.created_at.date()] += 1
        daily_costs[row.created_at.date()] += Decimal(row.estimated_cost)
    items = []
    for (day, feature), values in sorted(grouped.items()):
        request_counts = _request_counts(values)
        latencies = sorted(value.latency_ms for value in values)
        p95_index = max(0, (95 * len(latencies) + 99) // 100 - 1)
        items.append({
            "date": day,
            "feature": feature,
            "calls": len(values),
            "inputTokens": sum(value.input_tokens for value in values),
            "outputTokens": sum(value.output_tokens for value in values),
            "estimatedCostUsd": sum(Decimal(value.estimated_cost) for value in values),
            "p95LatencyMs": latencies[p95_index],
            "errors": sum(value.stop_reason != "complete" for value in values),
            "retries": sum(value.retry_count > 0 for value in values),
            "duplicateCalls": sum(count - 1 for count in request_counts.values() if count > 1),
            # The initial call is not a retry: four attempts mean three retries.
            "excessiveRetryRequests": len({
                value.request_id for value in values
                if value.retry_count > 3 or request_counts[value.request_id] > 4
            }),
            "budgetExceeded": daily_calls[day] >= settings.LLM_DAILY_CALL_BUDGET,
        })
    alerts = []
    for item in items:
        if item["excessiveRetryRequests"]:
            alerts.append({"code": "EXCESSIVE_RETRY", "date": item["date"], "feature": item["feature"], "count": item["excessiveRetryRequests"]})
    for day, calls in sorted(daily_calls.items()):
        if calls >= settings.LLM_DAILY_CALL_BUDGET:
            alerts.append({"code": "DAILY_BUDGET", "date": day, "feature": None, "count": calls})
    for day, cost in sorted(daily_costs.items()):
        if cost >= Decimal(str(settings.LLM_DAILY_COST_ALERT_USD)):
            alerts.append({"code": "DAILY_COST", "date": day, "feature": None, "count": str(cost)})
    return {"startDate": start, "endDate": end, "items": items, "alerts": alerts}


def _request_counts(values: list[LlmRunLog]) -> dict[uuid.UUID, int]:
    counts: dict[uuid.UUID, int] = defaultdict(int)
    for value in values:
        counts[value.request_id] += 1
    return counts
