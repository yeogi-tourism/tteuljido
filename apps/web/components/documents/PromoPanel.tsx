"use client";

import { useState } from "react";
import { CopyIcon } from "@phosphor-icons/react/dist/ssr";
import { getPromo } from "@/lib/api/documents";
import { useAsync } from "@/lib/useAsync";
import { Button } from "@/components/ui/Button";
import { UnverifiedTag } from "@/components/ui/EvidenceBadge";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";

/**
 * 홍보 — 소개문 / 채널별 카피 / 카드뉴스 / 사진 후보 (TTJ053~055).
 *
 * 채널 탭은 응답 channels[] 순서대로 동적 렌더링한다. 채널이 늘어도 프론트를
 * 고치지 않아야 하므로 채널 키를 하드코딩하지 말 것.
 */
export function PromoPanel({ proposalId }: { proposalId: string }) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getPromo(proposalId),
  );
  const [active, setActive] = useState(0);

  if (status === "loading")
    return (
      <LoadingRegion slow={slow} label="홍보물 생성 중">
        <Skeleton className="h-64 w-full" />
      </LoadingRegion>
    );

  if (status === "error")
    return <ErrorState message={error} onRetry={retry} />;

  const channel = data.channels[active];
  const over = channel && channel.charCount > channel.charLimit;

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-2 rounded-xl border border-line bg-surface p-5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-fg">소개문</h2>
          <CopyButton text={data.intro} />
        </div>
        <p className="text-md leading-relaxed text-fg">{data.intro}</p>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold text-fg">채널별 카피</h2>

        <div className="flex flex-wrap gap-1" role="tablist">
          {data.channels.map((c, i) => (
            <button
              key={c.key}
              type="button"
              role="tab"
              aria-selected={i === active}
              onClick={() => setActive(i)}
              className={`h-9 cursor-pointer rounded-md px-3 text-[13px] font-medium transition-colors duration-200 ease-out ${
                i === active
                  ? "bg-primary-subtle text-primary"
                  : "text-fg-muted hover:bg-unverified-bg hover:text-fg"
              }`}
            >
              {c.label}
            </button>
          ))}
        </div>

        {channel && (
          <div className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-5">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-medium text-fg">{channel.label}</h3>
              <span
                className={`tabular text-xs ${over ? "text-danger" : "text-fg-subtle"}`}
                data-numeric
              >
                {channel.charCount}/{channel.charLimit}자
              </span>
            </div>
            <p className="text-md leading-relaxed text-fg">{channel.body}</p>
            {channel.hashtags && (
              <p className="text-sm text-primary">
                {channel.hashtags.join(" ")}
              </p>
            )}
            <div className="flex justify-end">
              <CopyButton text={channel.body} label="이 카피 복사" />
            </div>
          </div>
        )}
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold text-fg">카드뉴스</h2>
        <ol className="grid gap-2 sm:grid-cols-3 lg:grid-cols-5">
          {data.cardNews.map((c, i) => (
            <li
              key={c.title}
              className="flex flex-col gap-1 rounded-lg border border-line bg-surface p-3"
            >
              <span
                className="tabular text-xs font-semibold text-primary"
                data-numeric
              >
                {i + 1}. {c.title}
              </span>
              <span className="text-xs leading-relaxed text-fg-muted">
                {c.body}
              </span>
            </li>
          ))}
        </ol>
      </section>

      <section className="flex flex-col gap-3">
        <div className="flex flex-col gap-1">
          <h2 className="text-sm font-semibold text-fg">다국어 홍보 페이지</h2>
          <p className="text-xs text-fg-subtle">
            공식 다국어 관광정보가 있는 언어만 생성합니다. 없는 언어는 비워 두고
            &ldquo;미제공&rdquo;으로 표시합니다 (TTJ056).
          </p>
        </div>
        <ul className="grid gap-2 sm:grid-cols-2">
          {data.languages.map((l) => (
            <li
              key={l.code}
              className={`flex flex-col gap-1 rounded-lg border px-3 py-2.5 ${
                l.available
                  ? "border-line bg-surface"
                  : "border-dashed border-line-strong bg-unverified-bg"
              }`}
            >
              <span className="flex items-center gap-2">
                <span className="text-sm font-medium text-fg">{l.label}</span>
                {l.available ? (
                  <span className="rounded-full bg-success-bg px-2 py-0.5 text-xs font-medium text-success">
                    생성됨
                  </span>
                ) : (
                  <span className="rounded-full bg-unverified-bg px-2 py-0.5 text-xs font-medium text-unverified">
                    미제공
                  </span>
                )}
              </span>
              <span className="text-xs leading-relaxed text-fg-muted">
                {l.intro ?? "공식 다국어 관광정보가 없어 생성하지 않았습니다."}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="text-sm font-semibold text-fg">사진 후보</h2>
        <ul className="flex flex-wrap gap-2">
          {data.photos.map((p) => (
            <li
              key={p.name}
              className="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2 text-sm text-fg"
            >
              {p.name}
              <span className="text-xs text-fg-subtle">{p.source}</span>
              {!p.verified && <UnverifiedTag>관련성 미확인</UnverifiedTag>}
            </li>
          ))}
        </ul>
        <p className="text-xs text-fg-subtle">
          ※ 관련성이 확인되지 않은 사진은 자동 선택되지 않습니다.
        </p>
      </section>
    </div>
  );
}

function CopyButton({ text, label = "복사" }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);

  return (
    <Button
      size="sm"
      variant="ghost"
      onClick={async () => {
        await navigator.clipboard.writeText(text);
        setDone(true);
        setTimeout(() => setDone(false), 2000);
      }}
    >
      <CopyIcon size={14} aria-hidden />
      {done ? "복사됨" : label}
    </Button>
  );
}
