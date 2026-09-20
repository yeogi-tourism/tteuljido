"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowLeftIcon,
  CheckIcon,
  CircleNotchIcon,
  SealCheckIcon,
} from "@phosphor-icons/react/dist/ssr";
import { opportunityToProposal } from "@/lib/api/opportunities";
import { createProposal, getGenerationProgress } from "@/lib/api/proposals";
import { getActualRegions } from "@/lib/api/regions";
import { useRegion } from "@/lib/regionContext";
import { useAsync } from "@/lib/useAsync";
import { ApiError, API_ERROR_MESSAGE } from "@/lib/fetchJson";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import {
  ConditionForm,
  type SelectedRegion,
} from "@/components/proposals/ConditionForm";
import type {
  Conditions,
  ParsedConditions,
  GenerationProgress,
} from "@/types/proposalDetail";
import { areaCodeOf, DEFAULT_SIGUNGU_BY_AREA } from "@/types/regions";

/**
 * S4. 조건 입력 — 지역·기간·테마·장소·체크박스 전부 선택형으로 즉시 채운다
 * (TTJ035, 036). 구조화 항목으로 못 담는 내용은 폼 맨 아래 "추가 메모"에
 * 적으면 상품 3안 생성 시 참고로만 반영된다(강제 매칭 아님) — 자연어 문장을
 * 통째로 분석해 자동 채우던 기능은 없앴다: 필수/제외 장소까지 포함한 조건을
 * 문장 하나로 정확히 적는 게 항목별로 고르는 것보다 느리다는 게 실사용
 * 판단이었다. 기회 카드에서 넘어온 조건은 `to-proposal` 응답이 이미
 * `POST /api/proposals` 요청 그대로 쓸 수 있게 완전한 상태로 내려주므로(카드에
 * 없는 정보는 서버가 기본값으로 채운다, `defaultedFields`로 어떤 필드인지만
 * 알려줌), 폼을 보여주지 않고 곧바로 상품 3안 생성으로 넘어간다.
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
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [failedConditions, setFailedConditions] = useState<Conditions | null>(null);
  const [progress, setProgress] = useState<GenerationProgress | null>(null);
  const [progressUnavailable, setProgressUnavailable] = useState(false);
  const [noMatch, setNoMatch] = useState(false);
  const activeRequest = useRef<AbortController | null>(null);
  const conditionFields = useRef<HTMLDivElement>(null);
  useEffect(() => () => activeRequest.current?.abort(), []);

  // 429 재시도 대기시간 — 상품 3안 생성(candidate_generation)이 LLM_RATE_LIMITED로
  // 실패했을 때만 쓴다. retryAfterSec 을 못 받으면 null 로 두고 즉시 재시도 가능한
  // 일반 에러로 다룬다.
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

  // 지역은 상시 노출된 드롭다운으로 확정한다. 기회 카드 경유 진입이면 카드가
  // 넘겨준 값을 먼저 보여주되, 사용자가 직접 고르면 그 값이 우선한다.
  const [manualRegion, setManualRegion] = useState<SelectedRegion | null>(null);
  const regionQuery = useAsync(getActualRegions);
  const regions =
    regionQuery.status === "ready" ? regionQuery.data.regions : [];
  const areaCodes = Array.from(
    new Set(regions.map((r) => areaCodeOf(r.ldongCode))),
  );
  // 헤더에서 보고 있던 지역을 기본값으로 미리 채운다 — 기회 카드·수동 선택이
  // 없을 때만 쓰는 최후순위 제안이라 사용자가 폼에서 바꾸면 그대로 우선한다.
  // (예전엔 헤더 셀렉터와 이 폼의 지역을 매번 따로 고르게 했다 — 헤더 것은
  // 없앴지만, 마지막으로 보고 있던 지역을 기본값으로 이어주는 흐름은 유지한다)
  const { ldongCode: headerLdongCode } = useRegion();
  const headerRegion: SelectedRegion | null = (() => {
    const found = regions.find((r) => r.ldongCode === headerLdongCode);
    return found
      ? {
          ldongCode: found.ldongCode,
          regionLabel: `${found.areaName} ${found.sigunguName}`,
        }
      : null;
  })();

  // 기회 카드 경유 진입이면 조건을 미리 받아둔다 (TTJ024) — 카드→조건 변환은
  // 서버가 미리 계산해 둔 결정론적 결과라 LLM을 새로 호출하지 않는다.
  // 부모 state 를 렌더 중에 건드리지 않도록 setState 대신 파생값으로 합친다.
  const card = useAsync(() =>
    fromCard ? opportunityToProposal(fromCard) : Promise.resolve(null),
  );
  // `to-proposal` 응답의 conditions는 이미 완전한 `Conditions`다 — 카드에 없는
  // 정보(체류 일수 등)는 서버가 기본값으로 채우고 `defaultedFields`로만 알려준다.
  const prefill = card.status === "ready" ? card.data : null;

  const resolvedRegion: SelectedRegion | null = prefill
    ? {
        ldongCode: prefill.conditions.ldongCode,
        regionLabel: prefill.conditions.regionLabel,
      }
    : null;
  const region = manualRegion ?? resolvedRegion ?? headerRegion;
  // ConditionForm은 부분 확정 상태(ParsedConditions)를 받는다 — 카드 조건은 전부
  // 확정된 값이라 그대로 옮겨 담는다(널 필드 없음).
  const autofill: ParsedConditions | null = prefill
    ? {
        ldongCode: prefill.conditions.ldongCode,
        regionLabel: prefill.conditions.regionLabel,
        nights: prefill.conditions.nights,
        days: prefill.conditions.days,
        themes: prefill.conditions.themes,
        audience: prefill.conditions.audience ?? null,
        mustPlaces: prefill.conditions.mustPlaces,
        excludePlaces: prefill.conditions.excludePlaces,
        flags: prefill.conditions.flags,
      }
    : null;

  function selectRegion(ldongCode: string) {
    const found = regions.find((r) => r.ldongCode === ldongCode);
    if (!found) return;
    setManualRegion({
      ldongCode: found.ldongCode,
      regionLabel: `${found.areaName} ${found.sigunguName}`,
    });
  }

  const create = useCallback(
    async (conditions: Conditions) => {
      if (activeRequest.current) return;
      const controller = new AbortController();
      activeRequest.current = controller;
      const requestId = crypto.randomUUID();
      setCreating(true);
      setError(null);
      setFailedConditions(null);
      setNoMatch(false);
      setProgress(null);
      setProgressUnavailable(false);
      let polling = false;
      let finished = false;
      const poll = async () => {
        if (polling || finished || controller.signal.aborted) return;
        polling = true;
        try {
          const next = await getGenerationProgress(requestId, controller.signal);
          if (finished || controller.signal.aborted) return;
          setProgress(next);
          setProgressUnavailable(false);
          if (next.stage === "completed" || next.stage === "failed") clearInterval(timer);
        } catch {
          if (!finished && !controller.signal.aborted) setProgressUnavailable(true);
        } finally {
          polling = false;
        }
      };
      const timer = setInterval(() => void poll(), 1000);
      const stopPolling = () => clearInterval(timer);
      controller.signal.addEventListener("abort", stopPolling, { once: true });
      try {
        const { id } = await createProposal(
          conditions,
          card.status === "ready" ? card.data?.sourceCardId : undefined,
          requestId,
          controller.signal,
        );
        if (controller.signal.aborted) return;
        router.push(`/proposals/${id}`);
      } catch (e) {
        if (controller.signal.aborted) return;
        const reason = e instanceof ApiError
          ? [e.message, ...(e.validation?.conflicts ?? []), ...(e.validation?.warnings.map((warning) => warning.message) ?? [])]
            .filter((message, index, all) => all.indexOf(message) === index).join("\n")
          : API_ERROR_MESSAGE.LLM_GENERATION_FAILED;
        setError(reason);
        setNoMatch(e instanceof ApiError && e.noMatch);
        if (
          e instanceof ApiError &&
          e.code === "LLM_RATE_LIMITED" &&
          e.retryAfterSec
        ) {
          setRetryAt(Date.now() + e.retryAfterSec * 1000);
          setRetryRemainingSec(e.retryAfterSec);
        } else {
          setFailedConditions(conditions);
        }
        setCreating(false);
      } finally {
        finished = true;
        stopPolling();
        controller.signal.removeEventListener("abort", stopPolling);
        controller.abort();
        if (activeRequest.current === controller) activeRequest.current = null;
      }
    },
    [card, router],
  );

  // 카드에서 왔으면(fromCard) 폼을 보여주지 않고 곧바로 3안 생성으로 넘어간다 —
  // "이 아이디어로 상품" 클릭 후 빈 폼을 다시 채우게 하던 문제를 없앤다.
  // `to-proposal` 응답의 conditions는 `POST /api/proposals`가 그대로 받는 완전한
  // 값이라(카드에 없는 필드는 서버가 기본값으로 채움) 별도 검증 없이 바로 쓴다.
  // ref로 1회만 트리거해 재시도 루프를 막는다.
  const autoCreateFired = useRef(false);
  useEffect(() => {
    if (!fromCard || !prefill) return;
    if (autoCreateFired.current || creating) return;
    autoCreateFired.current = true;
    void create(prefill.conditions);
  }, [fromCard, prefill, creating, create]);

  return (
    <>
      {creating && (
        <GeneratingScreen
          progress={progress}
          unavailable={progressUnavailable}
          onCancel={() => {
            activeRequest.current?.abort();
            activeRequest.current = null;
            setCreating(false);
          }}
        />
      )}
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
          어떤 기획을 만들까요?
        </h1>

        <section className="flex flex-col gap-2 rounded-xl border border-line bg-surface p-5">
          <span className="text-sm font-medium text-fg">지역</span>
          <span className="flex flex-wrap gap-2">
            <select
              aria-label="광역 지역 선택"
              value={region ? areaCodeOf(region.ldongCode) : ""}
              disabled={regionQuery.status === "loading"}
              onChange={(e) => {
                const areaRegions = regions.filter((r) => areaCodeOf(r.ldongCode) === e.target.value);
                const areaName = areaRegions[0]?.areaName;
                const preferredName = areaName ? DEFAULT_SIGUNGU_BY_AREA[areaName] : undefined;
                const first = areaRegions.find((r) => r.sigunguName === preferredName) ?? areaRegions[0];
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
              확인하지 못했습니다 — 지역을 선택해 주세요
            </span>
          ) : null}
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
              근거 {card.data.evidenceCount}건이 최종 기획까지 유지됩니다.
            </span>
            {card.data.defaultedFields.length > 0 && (
              <span className="text-fg-muted">
                체류 기간은 1박 2일로 기본 설정했습니다.
              </span>
            )}
          </p>
        )}

        {error && <div className="whitespace-pre-line"><ErrorState message={error} onRetry={!noMatch && failedConditions ? () => void create(failedConditions) : undefined} /></div>}
        {noMatch && (
          <div role="alert" className="rounded-lg border border-warning/40 bg-warning-bg p-4 text-sm text-warning-text">
            <p className="font-semibold">조건을 완화하시겠습니까?</p>
            <p className="mt-1">선택한 조건으로 이용 가능한 관광 근거가 부족합니다. 조건을 검토하고 직접 변경해 주세요.</p>
            <Button variant="secondary" className="mt-3" onClick={() => {
              conditionFields.current?.scrollIntoView({ behavior: "smooth", block: "start" });
              conditionFields.current?.querySelector<HTMLInputElement>("input")?.focus({ preventScroll: true });
            }}>조건 수정으로 돌아가기</Button>
          </div>
        )}
        {rateLimited && (
          <ErrorState
            message={`AI 요청이 잠시 많습니다. ${retryRemainingSec}초 후 다시 시도해 주세요.`}
          />
        )}

        <div ref={conditionFields}>
        <ConditionForm
          autofill={autofill}
          region={region}
          submitDisabled={rateLimited}
          onSubmit={create}
        />
        </div>
      </div>
    </>
  );
}

/** 생성 3~10초 — 진행 표시 필수 (TTJ066) */
const GENERATION_STAGES = [
  { key: "queued", label: "요청 확인", detail: "선택한 지역과 여행 조건을 확인합니다." },
  { key: "evidence", label: "관광 근거 찾기", detail: "공식 관광 데이터에서 조건에 맞는 장소를 찾습니다." },
  { key: "generation", label: "기획 후보 만들기", detail: "서로 다른 여행 방향으로 3안을 구성합니다." },
  { key: "planning", label: "일정 구성", detail: "장소 순서와 체류 흐름을 일정으로 정리합니다." },
  { key: "saving", label: "결과 정리", detail: "근거와 함께 확인할 수 있도록 저장합니다." },
] as const;

function GeneratingScreen({
  progress,
  unavailable,
  onCancel,
}: {
  progress: GenerationProgress | null;
  unavailable: boolean;
  onCancel: () => void;
}) {
  const currentKey = progress?.stage ?? "queued";
  const rawIndex = GENERATION_STAGES.findIndex((stage) => stage.key === currentKey);
  const currentIndex =
    rawIndex >= 0
      ? rawIndex
      : progress?.stage === "completed"
        ? GENERATION_STAGES.length - 1
        : 0;
  const currentStage = GENERATION_STAGES[currentIndex];
  const progressPercent = Math.round(
    ((currentIndex + 1) / GENERATION_STAGES.length) * 100,
  );

  return (
    <main className="min-h-[calc(100vh-7rem)] bg-canvas px-4 py-10 md:px-6 md:py-16">
      <section
        aria-labelledby="generation-title"
        className="mx-auto max-w-2xl rounded-2xl border border-line bg-surface p-5 shadow-sm md:p-8"
      >
        <div className="flex items-start gap-4">
          <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-primary-subtle text-primary">
            <CircleNotchIcon size={24} weight="bold" className="animate-spin" aria-hidden />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-medium text-primary">자동 기획 진행 중</p>
            <h1 id="generation-title" className="mt-1 text-xl font-bold tracking-tight text-fg md:text-2xl">
              {currentStage.label}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-fg-muted" role="status" aria-live="polite">
              {progress?.error?.message ?? progress?.message ?? currentStage.detail}
            </p>
          </div>
        </div>

        <div
          className="mt-8 h-2 overflow-hidden rounded-full bg-unverified-bg"
          role="progressbar"
          aria-label="기획 생성 진행률"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={progressPercent}
          aria-valuetext={`${currentStage.label}, ${progressPercent}%`}
        >
          <div
            className="h-full rounded-full bg-primary transition-[width] duration-500 ease-out"
            style={{ width: `${progressPercent}%` }}
          />
        </div>

        <ol className="mt-8 grid gap-3" aria-label="기획 생성 단계">
          {GENERATION_STAGES.map((stage, index) => {
            const completed = index < currentIndex;
            const active = index === currentIndex;
            return (
              <li
                key={stage.key}
                className={`flex items-center gap-3 rounded-xl border px-3 py-3 ${
                  active ? "border-primary/40 bg-primary-subtle" : "border-line bg-surface"
                }`}
              >
                <span
                  className={`flex size-8 shrink-0 items-center justify-center rounded-full text-sm font-semibold ${
                    completed || active
                      ? "bg-primary text-on-primary"
                      : "bg-unverified-bg text-fg-subtle"
                  }`}
                >
                  {completed ? (
                    <CheckIcon size={16} weight="bold" aria-hidden />
                  ) : active ? (
                    <CircleNotchIcon size={16} weight="bold" className="animate-spin" aria-hidden />
                  ) : (
                    index + 1
                  )}
                </span>
                <span className="min-w-0">
                  <span className={`block text-sm font-semibold ${active ? "text-primary" : "text-fg"}`}>
                    {stage.label}
                  </span>
                  <span className="mt-0.5 block text-xs text-fg-muted">{stage.detail}</span>
                </span>
              </li>
            );
          })}
        </ol>

        <div className="mt-6 rounded-xl border border-line bg-unverified-bg/50 px-4 py-3">
          <p className="text-sm font-medium text-fg">잠시만 기다려 주세요</p>
          <p className="mt-1 text-xs leading-relaxed text-fg-muted">
            관광 데이터 근거를 확인한 뒤 바로 수정할 수 있는 후보 3안을 준비합니다.
          </p>
        </div>

        {unavailable && (
          <p className="mt-4 rounded-lg border border-warning/40 bg-warning-bg px-3 py-2.5 text-xs leading-relaxed text-warning-text">
            진행 상황을 확인하지 못해 다시 조회하고 있습니다. 생성 응답을 기다려 주세요.
          </p>
        )}

        <div className="mt-6 flex justify-end">
          <Button variant="secondary" onClick={onCancel}>
            생성 취소
          </Button>
        </div>
      </section>
    </main>
  );
}
