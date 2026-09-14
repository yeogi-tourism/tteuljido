"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowLeftIcon,
  SealCheckIcon,
  SparkleIcon,
  WarningIcon,
} from "@phosphor-icons/react/dist/ssr";
import { opportunityToProposal } from "@/lib/api/opportunities";
import { createProposal, parseRequest } from "@/lib/api/proposals";
import { useAsync } from "@/lib/useAsync";
import { ApiError, API_ERROR_MESSAGE } from "@/lib/fetchJson";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import { ConditionForm } from "@/components/proposals/ConditionForm";
import type { Conditions, ParseResponse } from "@/types/proposalDetail";

const MAX = 500;
const EXAMPLE = "곡성에서 당일치기 무장애 걷기 코스";
const ACCESSIBILITY_INTENT = /장애인|이동약자|휠체어|거동\s*불편|무장애|배리어프리/;

function applyExplicitAccessibilityIntent(result: ParseResponse, request: string): ParseResponse {
  if (!ACCESSIBILITY_INTENT.test(request)) return result;
  return {
    ...result,
    conditions: {
      ...result.conditions,
      themes: Array.from(new Set([...result.conditions.themes, "무장애"])),
      flags: { ...result.conditions.flags, 무장애: true },
    },
  };
}

/**
 * S4. 조건 입력 — 자연어 → 구조화 조건 → 확인·수정 → 생성.
 * 상단 자연어 입력(TTJ034) → 파싱 후 하단 폼 노출(TTJ035, 036).
 */
export default function NewProposalPage() {
  return (
    <Suspense fallback={null}>
      <NewProposal />
    </Suspense>
  );
}

function NewProposal() {
  const router = useRouter();
  const fromCard = useSearchParams().get("from");
  const [text, setText] = useState("");
  const [parsing, setParsing] = useState(false);
  const [parsed, setParsed] = useState<ParseResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  // 기회 카드 경유 진입이면 조건을 미리 받아둔다 (TTJ024).
  // 부모 state 를 렌더 중에 건드리지 않도록 setState 대신 파생값으로 합친다.
  const card = useAsync(() =>
    fromCard
      ? opportunityToProposal(fromCard)
      : Promise.resolve(null),
  );
  // 서버가 이미 `unresolvedFields`(period·target)를 채워 준다 — 프론트가 임의로
  // 덧붙이지 않는다 (TTJ024·TTJ035)
  const prefill: ParseResponse | null =
    card.status === "ready" && card.data ? card.data.parsed : null;
  const conditions = parsed ?? prefill;

  const tooLong = text.length > MAX;
  const empty = text.trim().length === 0;
  const inputError = empty
    ? "여행 조건을 입력해 주세요"
    : tooLong
      ? `요청이 너무 깁니다(최대 ${MAX}자)`
      : null;

  /** 실제 파싱 API를 호출하고 로딩·실패·성공 상태를 화면 상태로 반영한다. */
  async function analyze() {
    setParsing(true);
    setError(null);
    try {
      const result = await parseRequest(text);
      setParsed(applyExplicitAccessibilityIntent(result, text));
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : API_ERROR_MESSAGE.UPSTREAM_API_ERROR,
      );
    } finally {
      setParsing(false);
    }
  }

  async function create(conditions: Conditions) {
    setCreating(true);
    setError(null);
    try {
      const { id } = await createProposal(
        conditions,
        card.status === "ready" ? card.data?.sourceCardId : undefined,
      );
      router.push(`/proposals/${id}`);
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : API_ERROR_MESSAGE.LLM_GENERATION_FAILED,
      );
      setCreating(false);
    }
  }

  if (creating) return <GeneratingScreen />;

  return (
    <div className="mx-auto flex max-w-[900px] flex-col gap-6 px-4 py-6 md:px-6">
      <Link
        href="/home"
        className="inline-flex h-9 w-fit items-center gap-1 rounded-md px-2 text-sm text-fg-muted hover:bg-unverified-bg hover:text-fg"
      >
        <ArrowLeftIcon size={16} aria-hidden />홈
      </Link>

      <h1 className="text-xl font-bold tracking-tight text-fg">
        어떤 상품을 만들까요?
      </h1>

      {fromCard && card.status === "loading" && (
        <LoadingRegion slow={card.slow} label="기회 카드 불러오는 중">
          <Skeleton className="h-12 w-full" />
        </LoadingRegion>
      )}

      {fromCard && card.status === "error" && (
        <ErrorState message={card.error} onRetry={card.retry} />
      )}

      <section className="flex flex-col gap-2">
        <label htmlFor="request" className="text-sm font-medium text-fg">
          여행 조건
        </label>
        <textarea
          id="request"
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={3}
          placeholder="강원도에서 2박3일 반려동물 동반 웰니스 여행"
          aria-describedby="request-help"
          className="w-full rounded-lg border border-line-strong bg-surface p-3 text-md leading-relaxed text-fg outline-none placeholder:text-fg-subtle focus:border-primary"
        />
        <div
          id="request-help"
          className="flex flex-wrap items-center justify-between gap-2 text-xs"
        >
          <span className="text-fg-subtle">
            예시:{" "}
            <button
              type="button"
              onClick={() => setText(EXAMPLE)}
              className="cursor-pointer text-primary underline underline-offset-2"
            >
              &ldquo;{EXAMPLE}&rdquo;
            </button>
          </span>
          <span
            className={`tabular ${tooLong ? "text-danger" : "text-fg-subtle"}`}
            data-numeric
          >
            {text.length}/{MAX}
          </span>
        </div>

        <div className="flex items-center gap-3">
          <Button
            variant="primary"
            onClick={analyze}
            disabled={Boolean(inputError)}
            loading={parsing}
          >
            <SparkleIcon size={16} weight="fill" aria-hidden />
            조건 분석
          </Button>
          {inputError && !empty && (
            <span className="text-xs text-danger">{inputError}</span>
          )}
        </div>
      </section>

      {card.status === "ready" && card.data && (
        <p className="flex flex-wrap items-center gap-2 rounded-lg border border-primary/30 bg-primary-subtle px-3 py-2.5 text-sm text-primary">
          <SealCheckIcon size={16} weight="fill" aria-hidden />
          <span className="font-medium">
            {card.data.regionName} {card.data.theme ?? "방문 분산"} 기회 카드에서
            시작
          </span>
          <span className="text-fg-muted">
            근거 {card.data.evidenceCount}건이 최종 상품까지 유지됩니다.
          </span>
        </p>
      )}

      {error && <ErrorState message={error} onRetry={analyze} />}

      {conditions && (
        <>
          {conditions.unresolvedFields.length > 0 && (
            <p className="flex items-start gap-2 rounded-lg border border-warning/40 bg-warning-bg px-3 py-2.5 text-sm text-warning-text">
              <WarningIcon size={16} weight="fill" aria-hidden className="mt-0.5" />
              확인하지 못한 항목이 있습니다. 임의로 채우지 않았으니 직접 입력해
              주세요.
            </p>
          )}
          <ConditionForm
            // 같은 지역에서 자연어 요청을 다시 분석해도 이전 폼의 useState가
            // 남아 있지 않도록, 확정 조건 전체를 key로 사용한다.
            // 예: "장애인 가족 여행" 다음에 일반 "가족 여행"을 분석했을 때
            // 무장애·숙박 체크가 유지되면 안 된다.
            key={JSON.stringify(conditions.conditions)}
            initial={conditions.conditions}
            unresolved={conditions.unresolvedFields}
            onSubmit={create}
          />
        </>
      )}
    </div>
  );
}

/** 생성 3~10초 — 진행 표시 필수 (TTJ066) */
function GeneratingScreen() {
  return (
    <div className="mx-auto flex max-w-[900px] flex-col gap-4 px-4 py-16 md:px-6">
      <h1 className="text-lg font-semibold text-fg">
        관광정보를 검색하고 상품 3안을 만들고 있어요
      </h1>
      <p className="text-sm text-fg-muted" aria-live="polite">
        관광지 근거를 확인하고 후보별 일정을 구성하고 있습니다.
      </p>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-unverified-bg">
        <div className="h-full w-1/2 animate-pulse rounded-full bg-primary" />
      </div>
      <p className="text-xs text-fg-subtle">약 10초</p>
    </div>
  );
}
