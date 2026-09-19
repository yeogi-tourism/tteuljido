"use client";

import { useState } from "react";
import {
  ArrowDownIcon,
  ArrowLeftIcon,
  ArrowRightIcon,
  CopyIcon,
  CheckIcon,
  InstagramLogoIcon,
  PencilSimpleIcon,
} from "@phosphor-icons/react/dist/ssr";
import { getPromo } from "@/lib/api/documents";
import { useAsync } from "@/lib/useAsync";
import { ErrorState, LoadingRegion, Skeleton } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";

const PALETTES = ["lagoon", "paper", "night"] as const;
export function PromoPanel({ proposalId }: { proposalId: string }) {
  const { status, data, error, slow, retry } = useAsync(() =>
    getPromo(proposalId),
  );
  const [active, setActive] = useState(0);
  const [slide, setSlide] = useState(0);
  const [palette, setPalette] = useState<(typeof PALETTES)[number]>("lagoon");
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");
  const toast = useToast();
  if (status === "loading")
    return (
      <LoadingRegion slow={slow} label="홍보 콘텐츠 준비 중">
        <Skeleton className="h-96 w-full" />
      </LoadingRegion>
    );
  if (status === "error") return <ErrorState message={error} onRetry={retry} />;
  const channel = data.channels[active];
  const body = channel ? (edits[channel.key] ?? channel.body) : "";
  const tags = channel?.hashtags?.join(" ") ?? "";
  const copy = [body, tags].filter(Boolean).join("\n\n");
  const card = data.cardNews[slide];
  const cardCount = data.cardNews.length;
  async function copyText(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setNotice("본문과 해시태그를 복사했습니다.");
      toast.show("복사했습니다");
    } catch {
      setNotice("복사하지 못했습니다. 본문을 선택해 직접 복사해 주세요.");
    }
  }
  async function downloadCard() {
    if (!card) return;
    setNotice("PNG 파일을 만드는 중입니다…");
    await Promise.race([
      document.fonts.load("700 32px Pretendard", card.title),
      new Promise((resolve) => setTimeout(resolve, 2000)),
    ]);
    const canvas = document.createElement("canvas");
    canvas.width = 1080;
    canvas.height = 1350;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const css = getComputedStyle(document.documentElement);
    const token = (name: string) => css.getPropertyValue(name).trim();
    const colors =
      palette === "paper"
        ? [
            token("--tj-sand-100"),
            token("--tj-foreground"),
            token("--tj-border-strong"),
          ]
        : palette === "night"
          ? [
              token("--tj-foreground"),
              token("--tj-sand-100"),
              token("--tj-foreground-muted"),
            ]
          : [
              token("--tj-primary-subtle"),
              token("--tj-foreground"),
              token("--tj-border-strong"),
            ];
    ctx.fillStyle = colors[0];
    ctx.fillRect(0, 0, 1080, 1350);
    ctx.strokeStyle = colors[2];
    ctx.lineWidth = 3;
    for (let i = 0; i < 8; i++) {
      ctx.beginPath();
      ctx.ellipse(900, 950, 200 + i * 75, 250 + i * 55, -0.5, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.fillStyle = colors[1];
    ctx.font = "500 25px Pretendard, sans-serif";
    ctx.fillText("TTEULJIDO  /  TRAVEL NOTES", 80, 100);
    ctx.font = "700 32px Pretendard, sans-serif";
    ctx.fillText(
      `${String(slide + 1).padStart(2, "0")} — ${String(cardCount).padStart(2, "0")}`,
      80,
      230,
    );
    function wrap(text: string, y: number, size: number, maxLines: number) {
      ctx!.font = `${size > 40 ? 800 : 400} ${size}px Pretendard, sans-serif`;
      const lines: string[] = [];
      let line = "";
      for (const char of text) {
        if (char === "\n" || ctx!.measureText(line + char).width > 900) {
          lines.push(line);
          line = char === "\n" ? "" : char;
        } else line += char;
      }
      if (line) lines.push(line);
      lines
        .slice(0, maxLines)
        .forEach((text, i) =>
          ctx!.fillText(
            i === maxLines - 1 && lines.length > maxLines
              ? text.slice(0, -1) + "…"
              : text,
            80,
            y + i * size * 1.5,
          ),
        );
    }
    wrap(card.title, 390, 78, 4);
    wrap(card.body, 850, 32, 6);
    ctx.font = "500 24px Pretendard, sans-serif";
    ctx.fillText("마음에 드는 여행, 저장해 두세요.   ↗", 80, 1260);
    canvas.toBlob((blob) => {
      if (!blob) {
        setNotice("PNG를 만들지 못했습니다. 다시 시도해 주세요.");
        return;
      }
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `뜰지도_카드뉴스_${slide + 1}.png`;
      a.click();
      setNotice(
        "1080 × 1350 PNG 파일을 만들었습니다. 다운로드 목록에서 확인하세요.",
      );
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }, "image/png");
  }
  return (
    <div className="promo-studio">
      <section className="studio-intro">
        <div>
          <span className="studio-eyebrow">MAKE THEM WANT TO GO</span>
          <h2>여행을, 가고 싶은 이야기로.</h2>
          <p>{data.intro}</p>
        </div>
        <span className="studio-stamp" aria-hidden>
          여행의
          <br />
          다음 장면 ↗
        </span>
      </section>
      <div className="studio-workbench">
        <section className="studio-preview">
          <div className="studio-section-title">
            <h3>카드뉴스 스튜디오</h3>
            <span>4:5 · 1080 × 1350</span>
          </div>
          {card ? (
            <>
              <div className="travel-art" data-palette={palette}>
                <div className="art-contours" aria-hidden />
                <span className="art-brand">TTEULJIDO / TRAVEL NOTES</span>
                <span className="art-index">
                  {String(slide + 1).padStart(2, "0")} —{" "}
                  {String(cardCount).padStart(2, "0")}
                </span>
                <h4>{card.title}</h4>
                <p>{card.body}</p>
                <span className="art-footer">
                  마음에 드는 여행, 저장해 두세요. <span>↗</span>
                </span>
              </div>
              <div className="studio-pagination">
                <button
                  aria-label="이전 카드"
                  disabled={slide === 0}
                  onClick={() => setSlide(slide - 1)}
                >
                  <ArrowLeftIcon size={18} />
                </button>
                <div>
                  {data.cardNews.map((c, i) => (
                    <button
                      key={i}
                      aria-label={`${i + 1}번 카드: ${c.title}`}
                      aria-pressed={i === slide}
                      onClick={() => setSlide(i)}
                      className={i === slide ? "selected" : ""}
                    >
                      {i + 1}
                    </button>
                  ))}
                </div>
                <button
                  aria-label="다음 카드"
                  disabled={slide === data.cardNews.length - 1}
                  onClick={() => setSlide(slide + 1)}
                >
                  <ArrowRightIcon size={18} />
                </button>
              </div>
              <div className="studio-export">
                <div className="palette-picker">
                  {PALETTES.map((p, i) => (
                    <button
                      key={p}
                      data-palette={p}
                      aria-label={
                        ["라군 민트", "크림 페이퍼", "딥 포레스트"][i]
                      }
                      aria-pressed={p === palette}
                      onClick={() => setPalette(p)}
                    >
                      {p === palette && <CheckIcon size={14} />}
                    </button>
                  ))}
                </div>
                <button
                  className="studio-button"
                  onClick={() =>
                    void downloadCard().catch(() =>
                      setNotice(
                        "PNG 저장 중 오류가 발생했습니다. 다시 시도해 주세요.",
                      ),
                    )
                  }
                >
                  <ArrowDownIcon size={16} /> PNG 다운로드
                </button>
              </div>
            </>
          ) : (
            <p>아직 카드뉴스가 없습니다.</p>
          )}
        </section>
        <section className="studio-editor">
          <div className="studio-section-title">
            <h3>채널에 맞는 한 끗</h3>
            <PencilSimpleIcon size={18} />
          </div>
          <p className="text-sm text-fg-muted">
            문구를 다듬고, 바로 가져다 쓰세요.
          </p>
          <div className="channel-tabs" role="tablist" aria-label="홍보 채널">
            {data.channels.map((c, i) => (
              <button
                role="tab"
                aria-selected={i === active}
                aria-controls="channel-editor"
                id={`channel-${i}`}
                key={c.key}
                onClick={() => setActive(i)}
              >
                {c.key === "instagram" && <InstagramLogoIcon size={16} />}{" "}
                {c.label}
              </button>
            ))}
          </div>
          {channel && (
            <div
              role="tabpanel"
              id="channel-editor"
              aria-labelledby={`channel-${active}`}
            >
              <label htmlFor="promo-copy" className="studio-eyebrow">
                {channel.label} · 본문 편집
              </label>
              <textarea
                id="promo-copy"
                value={body}
                onChange={(e) =>
                  setEdits({ ...edits, [channel.key]: e.target.value })
                }
              />
              <div
                className="copy-meter"
                data-over={body.length > channel.charLimit}
              >
                {body.length.toLocaleString()} /{" "}
                {channel.charLimit.toLocaleString()}자
                {body.length > channel.charLimit && " · 권장 길이 초과"}
              </div>
              {tags && <div className="studio-tags">{tags}</div>}
              <button
                className="studio-button primary"
                onClick={() => void copyText(copy)}
              >
                <CopyIcon size={17} /> 본문 + 해시태그 복사
              </button>
            </div>
          )}
          <p role="status" className="text-xs text-primary">
            {notice}
          </p>
          <div className="publishing-note">
            <span className="studio-eyebrow">PUBLISHING NOTE</span>
            <h4>
              {channel?.key === "blog"
                ? "여행 정보가 검색되는 글로"
                : "첫 장에서 시선을, 마지막 장에서 저장을"}
            </h4>
            <p>
              {channel?.key === "blog"
                ? "지역과 여행 기간을 제목에, 방문 순서를 소제목에 담으세요. 장소별 경험과 방문 전 확인 정보를 함께 전달하면 여행 준비에 도움이 됩니다."
                : "카드뉴스를 순서대로 올리고 본문을 붙여 넣으세요. 마지막에는 ‘함께 갈 사람에게 공유하기’처럼 다음 행동을 한 가지 제안해 보세요."}
            </p>
          </div>
        </section>
      </div>
      {data.languages.length > 0 && (
        <details className="studio-details">
          <summary>
            다국어 소개문{" "}
            <span>
              {data.languages.filter((l) => l.available).length}개 언어 제공
            </span>
          </summary>
          <div className="grid gap-4 sm:grid-cols-2">
            {data.languages.map((l) => (
              <article key={l.code}>
                <strong>
                  {l.label} · {l.available ? "제공" : "미제공"}
                </strong>
                <p>{l.intro ?? "공식 다국어 관광정보가 아직 없습니다."}</p>
              </article>
            ))}
          </div>
        </details>
      )}
      {data.photos.length > 0 && (
        <details className="studio-details">
          <summary>사진 출처와 사용 후보</summary>
          {data.photos.map((p, i) => (
            <p key={i}>
              {p.name} · {p.source} ·{" "}
              {p.verified ? "관련성 확인" : "관련성 확인 필요"}
            </p>
          ))}
        </details>
      )}
    </div>
  );
}
