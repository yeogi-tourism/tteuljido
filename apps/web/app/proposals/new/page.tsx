"use client";

import { Suspense, useEffect, useState } from "react";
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
import { getActualRegions } from "@/lib/api/regions";
import { useAsync } from "@/lib/useAsync";
import { ApiError, API_ERROR_MESSAGE } from "@/lib/fetchJson";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import {
  ConditionForm,
  type SelectedRegion,
} from "@/components/proposals/ConditionForm";
import type { Conditions, ParseResponse } from "@/types/proposalDetail";
import { areaCodeOf } from "@/types/regions";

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
 * S4. 조건 입력 — 지역은 페이지 상단 드롭다운으로 항상 확정 가능(TTJ035, 036),
 * 자연어 입력(TTJ034)은 기간·테마·대상 등 나머지 조건을 채우는 보조 도구다.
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

  // 429 재시도 대기시간(TTJ066과 별개 — LLM_RATE_LIMITED 전용). retryAfterSec 을
  // 못 받으면 null 로 두고 기존처럼 즉시 재시도 가능한 일반 에러로 다룬다.
  const [retryAt, setRetryAt] = useState<number | null>(null);
  const [retryRemainingSec, setRetryRemainingSec] = useState(0);

  useEffect(() => {
    if (retryAt === null) return;
    const id = setInterval(() => {
      const remaining = Math.max(0, Math.ceil((retryAt - Date.now()) / 1000));
      setRetryRemainingSec(remaining);
      if (remaining <= 0) setRetryAt(null);
    }, 1000);
    return () => clearInterval(id);
  }, [retryAt]);
  const rateLimited = retryAt !== null && retryRemainingSec > 0;

  // 지역은 자연어 파싱 성공 여부와 무관하게 상시 노출된 드롭다운으로 확정한다.
  // 사용자가 직접 고르면 그 값이 이후 재파싱 결과보다 우선한다.
  const [manualRegion, setManualRegion] = useState<SelectedRegion | null>(null);
  const regionQuery = useAsync(getActualRegions);
  const regions =
    regionQuery.status === "ready" ? regionQuery.data.regions : [];
  const areaCodes = Array.from(
    new Set(regions.map((r) => areaCodeOf(r.ldongCode))),
  );

  // 기회 카드 경유 진입이면 조건을 미리 받아둔다 (TTJ024).
  // 부모 state 를 렌더 중에 건드리지 않도록 setState 대신 파생값으로 합친다.
  const card = useAsync(() =>
    fromCard ? opportunityToProposal(fromCard) : Promise.resolve(null),
  );
  // 서버가 이미 `unresolvedFields`(period·target)를 채워 준다 — 프론트가 임의로
  // 덧붙이지 않는다 (TTJ024·TTJ035)
  const prefill: ParseResponse | null =
    card.status === "ready" && card.data ? card.data.parsed : null;
  const conditions = parsed ?? prefill;

  const resolvedRegion: SelectedRegion | null =
    conditions?.conditions.ldongCode && conditions.conditions.regionLabel
      ? {
          ldongCode: conditions.conditions.ldongCode,
          regionLabel: conditions.conditions.regionLabel,
        }
      : null;
  const region = manualRegion ?? resolvedRegion;
  // 드롭다운이 이미 채워져 있으면 "확인 필요" 경고를 다시 띄우지 않는다 — 실제
  // 미확정 상태 기준으로만 판단한다 (백엔드 필드명 regionCode, api-contract.md 2장).
  const unresolvedFields =
    conditions?.unresolvedFields.filter((f) =>
      f === "regionCode" ? !region : true,
    ) ?? [];

  function selectRegion(ldongCode: string) {
    const found = regions.find((r) => r.ldongCode === ldongCode);
    if (!found) return;
    setManualRegion({
      ldongCode: found.ldongCode,
      regionLabel: `${found.areaName} ${found.sigunguName}`,
    });
  }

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
      if (
        e instanceof ApiError &&
        e.code === "LLM_RATE_LIMITED" &&
        e.retryAfterSec
      ) {
        setRetryAt(Date.now() + e.retryAfterSec * 1000);
        setRetryRemainingSec(e.retryAfterSec);
      } else {
        setError(
          e instanceof ApiError
            ? e.message
            : API_ERROR_MESSAGE.UPSTREAM_API_ERROR,
        );
      }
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
        e instanceof ApiError
          ? e.message
          : API_ERROR_MESSAGE.LLM_GENERATION_FAILED,
      );
      setCreating(false);
    }
  }

  return (
    <>
      {creating && <GeneratingScreen />}
      {/* creating일 때도 폼을 언마운트하지 않는다 — 조건부 리턴으로 트리를
          통째로 갈아치우면 실패 후 되돌아올 때 ConditionForm 이 새로 마운트되며
          로컬 state(입력한 기간·테마·대상 등)가 전부 초기화된다. */}
      <div
        hidden={creating}
        className="mx-auto flex max-w-[900px] flex-col gap-6 px-4 py-6 md:px-6"
      >
        <Link
          href="/home"
          className="inline-flex h-9 w-fit items-center gap-1 rounded-md px-2 text-sm text-fg-muted hover:bg-unverified-bg hover:text-fg"
        >
          <ArrowLeftIcon size={16} aria-hidden />홈
        </Link>

        <h1 className="text-xl font-bold tracking-tight text-fg">
          어떤 상품을 만들까요?
        </h1>

        <section className="flex flex-col gap-2 rounded-xl border border-line bg-surface p-5">
          <span className="text-sm font-medium text-fg">지역</span>
          <span className="flex flex-wrap gap-2">
            <select
              aria-label="광역 지역 선택"
              value={region ? areaCodeOf(region.ldongCode) : ""}
              disabled={regionQuery.status === "loading"}
              onChange={(e) => {
                const first = regions.find(
                  (r) => areaCodeOf(r.ldongCode) === e.target.value,
                );
                if (first) selectRegion(first.ldongCode);
              }}
              className="h-11 min-w-36 rounded-md border border-line-strong bg-surface px-3 text-sm text-fg outline-none focus:border-primary disabled:opacity-60"
            >
              <option value="">
                {regionQuery.status === "loading"
                  ? "불러오는 중…"
                  : "광역 선택"}
              </option>
              {areaCodes.map((code) => {
                const r = regions.find(
                  (item) => areaCodeOf(item.ldongCode) === code,
                );
                return (
                  <option key={code} value={code}>
                    {r?.areaName}
                  </option>
                );
              })}
            </select>
            <select
              aria-label="기초 지역 선택"
              value={region?.ldongCode ?? ""}
              disabled={!region || regionQuery.status !== "ready"}
              onChange={(e) => selectRegion(e.target.value)}
              className="h-11 min-w-36 rounded-md border border-line-strong bg-surface px-3 text-sm text-fg outline-none focus:border-primary disabled:opacity-60"
            >
              <option value="">기초 지역 선택</option>
              {regions
                .filter(
                  (r) =>
                    areaCodeOf(r.ldongCode) ===
                    (region ? areaCodeOf(region.ldongCode) : ""),
                )
                .map((r) => (
                  <option key={r.ldongCode} value={r.ldongCode}>
                    {r.sigunguName}
                  </option>
                ))}
            </select>
            {regionQuery.status === "error" && (
              <Button type="button" size="sm" onClick={regionQuery.retry}>
                다시 시도
              </Button>
            )}
          </span>
          {regionQuery.status === "error" ? (
            <span className="text-xs font-medium text-warning-text">
              지역 목록을 불러오지 못했습니다
            </span>
          ) : !region ? (
            <span className="text-xs font-medium text-warning-text">
              확인 못 했어요 — 지역을 선택해 주세요
            </span>
          ) : null}
        </section>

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
            aria-describedby="request-desc request-help"
            className="w-full rounded-lg border border-line-strong bg-surface p-3 text-md leading-relaxed text-fg outline-none placeholder:text-fg-subtle focus:border-primary"
          />
          <p id="request-desc" className="text-xs text-fg-subtle">
            아래 항목으로 담기 어려운 내용이 있으면 적어 주세요 (선택).
            &ldquo;조건 분석&rdquo;을 누르면 아래 항목 중 비어 있는 것만
            자동으로 채워드려요.
          </p>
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
              disabled={Boolean(inputError) || rateLimited}
              loading={parsing}
            >
              <SparkleIcon size={16} weight="fill" aria-hidden />
              조건 분석
            </Button>
            {rateLimited ? (
              <span className="text-xs text-warning-text">
                AI 요청이 잠시 많습니다. {retryRemainingSec}초 후 다시 시도 가능
              </span>
            ) : (
              inputError &&
              !empty && (
                <span className="text-xs text-danger">{inputError}</span>
              )
            )}
          </div>
        </section>

        {card.status === "loading" && fromCard && (
          <LoadingRegion slow={card.slow} label="기회 카드 불러오는 중">
            <Skeleton className="h-12 w-full" />
          </LoadingRegion>
        )}

        {card.status === "error" && fromCard && (
          <ErrorState message={card.error} onRetry={card.retry} />
        )}

        {card.status === "ready" && card.data && (
          <p className="flex flex-wrap items-center gap-2 rounded-lg border border-primary/30 bg-primary-subtle px-3 py-2.5 text-sm text-primary">
            <SealCheckIcon size={16} weight="fill" aria-hidden />
            <span className="font-medium">
              {card.data.regionName} {card.data.theme ?? "방문 분산"} 기회
              카드에서 시작
            </span>
            <span className="text-fg-muted">
              근거 {card.data.evidenceCount}건이 최종 상품까지 유지됩니다.
            </span>
          </p>
        )}

        {error && !rateLimited && (
          <ErrorState message={error} onRetry={analyze} />
        )}

        {unresolvedFields.length > 0 && (
          <p className="flex items-start gap-2 rounded-lg border border-warning/40 bg-warning-bg px-3 py-2.5 text-sm text-warning-text">
            <WarningIcon
              size={16}
              weight="fill"
              aria-hidden
              className="mt-0.5"
            />
            확인하지 못한 항목이 있습니다. 임의로 채우지 않았으니 직접 입력해
            주세요.
          </p>
        )}
        <ConditionForm
          autofill={conditions?.conditions ?? null}
          unresolved={unresolvedFields}
          region={region}
          extraNote={text}
          onSubmit={create}
        />
      </div>
    </>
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
