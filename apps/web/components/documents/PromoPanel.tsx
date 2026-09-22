"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { ArrowDownIcon, ArrowLeftIcon, ArrowRightIcon, CopyIcon, CheckIcon, InstagramLogoIcon, PencilSimpleIcon } from "@phosphor-icons/react/dist/ssr";
import { getPromo } from "@/lib/api/documents";
import { sourceApiLabel } from "@/lib/opportunityCard";
import { useAsync } from "@/lib/useAsync";
import { ErrorState, ProcessingNotice, Skeleton } from "@/components/ui/States";
import type { PromoResponse } from "@/types/proposalDetail";
import { useToast } from "@/components/ui/Toast";
import { DataAttribution, DATA_ATTRIBUTION } from "@/components/ui/DataAttribution";

const PALETTES = ["lagoon", "paper", "night"] as const;
type CardNewsItem = PromoResponse["cardNews"][number];

/** 공식 다국어는 영문(A10)만 수집한다 — `app/places/lang_content.py::SUPPORTED_LANGS` */
const LANG_LABEL: Record<string, string> = { en: "영문" };

/**
 * 사진 후보 한 장. 썸네일은 공공API 가 준 외부 URL 이라 `<img>` 로 직접 띄운다
 * (`next/image` 를 쓰면 도메인을 `next.config.ts` 에 등록해야 한다). 링크가
 * 깨졌을 때 빈 액자가 남지 않도록 `onError` 로 감춘다.
 */
function PhotoCandidate({ photo, proposalId }: { photo: PromoResponse["photos"][number]; proposalId: string }) {
  const [broken, setBroken] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState(false);
  const thumb = photo.thumbUrl ?? photo.url;

  async function downloadPhoto() {
    if (!photo.mediaId || downloading) return;
    setDownloading(true);
    setDownloadError(false);
    try {
      const response = await fetch(`/api/proposals/${proposalId}/promo-image/${photo.mediaId}`);
      if (!response.ok) throw new Error("photo download failed");
      const blob = await response.blob();
      const extension = blob.type.split("/")[1]?.replace("jpeg", "jpg") || "jpg";
      const place = photo.placeName.replace(/[\\/:*?"<>|]/g, "_");
      downloadBlob(blob, `뜰지도_${place}_${photo.mediaId.slice(0, 8)}.${extension}`);
    } catch {
      setDownloadError(true);
    } finally {
      setDownloading(false);
    }
  }

  return (
    <figure className="flex flex-col gap-1.5">
      {thumb && !broken ? (
        <img
          src={thumb}
          alt={`${photo.placeName} — ${photo.title}`}
          loading="lazy"
          onError={() => setBroken(true)}
          className="aspect-[4/3] w-full rounded-md border border-line object-cover"
        />
      ) : (
        <div className="flex aspect-[4/3] w-full items-center justify-center rounded-md border border-line bg-background text-xs text-fg-subtle">
          미리보기 없음
        </div>
      )}
      <figcaption className="flex flex-col gap-0.5 text-xs leading-relaxed">
        <strong className="font-semibold text-fg">{photo.placeName}</strong>
        <span className="text-fg-muted">{photo.title}</span>
        <span className="text-fg-subtle">
          {sourceApiLabel(photo.sourceApi)}
          {photo.photographer ? ` · ${photo.photographer}` : ""}
        </span>
        {/* 확인된 사진은 표시가 없다. 미확인만 알린다 — 사실처럼 보이면 안 되는 쪽만 남긴다 */}
        {!photo.verified && <span className="text-unverified">확인 필요</span>}
      </figcaption>
      <button
        type="button"
        onClick={() => void downloadPhoto()}
        disabled={downloading || !photo.mediaId}
        className="inline-flex w-fit items-center gap-1 rounded-md border border-line px-2 py-1 text-xs font-medium text-fg-muted transition hover:bg-background-subtle disabled:cursor-not-allowed disabled:opacity-50"
      >
        <ArrowDownIcon size={13} aria-hidden />
        {downloading ? "다운로드 중…" : "사진 다운로드"}
      </button>
      {downloadError && <span className="text-xs text-unverified">사진을 다운로드하지 못했습니다.</span>}
    </figure>
  );
}

function crc32(bytes: Uint8Array) {
  let crc = 0xffffffff;
  for (const byte of bytes) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit += 1) {
      crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1));
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function createZip(entries: { name: string; bytes: Uint8Array }[]) {
  const encoder = new TextEncoder();
  const localParts: Uint8Array[] = [];
  const centralParts: Uint8Array[] = [];
  let offset = 0;

  for (const entry of entries) {
    const name = encoder.encode(entry.name);
    const checksum = crc32(entry.bytes);
    const local = new Uint8Array(30 + name.length);
    const localView = new DataView(local.buffer);
    localView.setUint32(0, 0x04034b50, true);
    localView.setUint16(4, 20, true);
    localView.setUint32(14, checksum, true);
    localView.setUint32(18, entry.bytes.length, true);
    localView.setUint32(22, entry.bytes.length, true);
    localView.setUint16(26, name.length, true);
    local.set(name, 30);
    localParts.push(local, entry.bytes);

    const central = new Uint8Array(46 + name.length);
    const centralView = new DataView(central.buffer);
    centralView.setUint32(0, 0x02014b50, true);
    centralView.setUint16(4, 20, true);
    centralView.setUint16(6, 20, true);
    centralView.setUint32(16, checksum, true);
    centralView.setUint32(20, entry.bytes.length, true);
    centralView.setUint32(24, entry.bytes.length, true);
    centralView.setUint16(28, name.length, true);
    centralView.setUint32(42, offset, true);
    central.set(name, 46);
    centralParts.push(central);
    offset += local.length + entry.bytes.length;
  }

  const centralSize = centralParts.reduce((sum, part) => sum + part.length, 0);
  const end = new Uint8Array(22);
  const endView = new DataView(end.buffer);
  endView.setUint32(0, 0x06054b50, true);
  endView.setUint16(8, entries.length, true);
  endView.setUint16(10, entries.length, true);
  endView.setUint32(12, centralSize, true);
  endView.setUint32(16, offset, true);
  const allParts = [...localParts, ...centralParts, end];
  const allBytes = new Uint8Array(allParts.reduce((sum, part) => sum + part.length, 0));
  let cursor = 0;
  for (const part of allParts) {
    allBytes.set(part, cursor);
    cursor += part.length;
  }
  return new Blob([allBytes.buffer as ArrayBuffer], { type: "application/zip" });
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function loadCardImage(url: string) {
  return new Promise<HTMLImageElement | null>((resolve) => {
    const image = new Image();
    image.crossOrigin = "anonymous";
    image.onload = () => resolve(image);
    image.onerror = () => resolve(null);
    image.src = url;
  });
}

function CardBody({ text }: { text: string }) {
  const ref = useRef<HTMLParagraphElement>(null);
  useLayoutEffect(() => {
    const paragraph = ref.current;
    const card = paragraph?.parentElement;
    if (!paragraph || !card) return;
    const fit = () => {
      paragraph.style.maxHeight = `${card.clientHeight * 0.28}px`;
      let size = 16;
      paragraph.style.fontSize = `${size}px`;
      while (paragraph.scrollHeight > paragraph.clientHeight && size > 8) {
        size -= 0.5;
        paragraph.style.fontSize = `${size}px`;
      }
    };
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(card);
    void document.fonts.ready.then(fit);
    return () => observer.disconnect();
  }, [text]);
  return <p ref={ref} style={{ fontSize: 16, lineHeight: 1.5, flexShrink: 0, overflow: "hidden", overflowWrap: "anywhere" }}>{text}</p>;
}

function cardTextSize(text: string, base: number, min: number, divisor: number) {
  return Math.max(min, Math.min(base, Math.round(base - Math.max(0, text.replace(/\n/g, "").length - 12) / divisor)));
}

export function PromoPanel({ proposalId }: { proposalId: string }) {
  const { status, data, error, slow, retry } = useAsync(() => getPromo(proposalId));
  const [active, setActive] = useState(0);
  const [slide, setSlide] = useState(0);
  const [palette, setPalette] = useState<typeof PALETTES[number]>("lagoon");
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [cardEdits, setCardEdits] = useState<Record<number, CardNewsItem>>({});
  const [notice, setNotice] = useState("");
  const [generationStep, setGenerationStep] = useState("");
  const toast = useToast();
  if (status === "loading") return (
    <div aria-busy="true" aria-label="홍보 콘텐츠 준비 중">
      <ProcessingNotice title="홍보 콘텐츠를 준비하고 있어요">
        <p>{slow ? "장소 소개와 사진을 불러오는 데 시간이 걸리고 있어요. 완료되면 자동으로 표시됩니다." : "장소 소개·사진을 불러오고 카드뉴스와 홍보 문구를 준비하고 있어요."}</p>
      </ProcessingNotice>
      <Skeleton className="h-96 w-full" />
    </div>
  );
  if (status === "error") return <ErrorState message={error} onRetry={retry} />;
  if (!data) return <ErrorState message="홍보 콘텐츠를 불러오지 못했습니다." onRetry={retry} />;
  const channel = data.channels[active];
  const body = channel ? edits[channel.key] ?? channel.body : "";
  const tags = channel?.hashtags?.join(" ") ?? "";
  const copy = [body, tags].filter(Boolean).join("\n\n");
  const rawCard = data.cardNews[slide]
    ? { ...data.cardNews[slide], ...cardEdits[slide] }
    : null;
  // API가 카드의 이미지 필드를 누락해도 사진 출처 목록의 장소 사진을 연결한다.
  const card = rawCard && !rawCard.imageMediaId
    ? (() => {
        const placeName = rawCard.title.replace(/\n/g, "").trim();
        const photo = data.photos.find((item) => item.placeName === placeName && item.mediaId);
        return photo
          ? { ...rawCard, imageMediaId: photo.mediaId, imageUrl: `/api/proposals/${proposalId}/promo-image/${photo.mediaId}`, imageAlt: `${photo.placeName} 관광 사진` }
          : rawCard;
      })()
    : rawCard;
  const cardNews = data.cardNews;
  const cardCount = data.cardNews.length;
  async function copyText(text: string) {
    try { await navigator.clipboard.writeText(text); setNotice("본문과 해시태그를 복사했습니다."); toast.show("복사했습니다"); }
    catch { setNotice("복사하지 못했습니다. 본문을 선택해 직접 복사해 주세요."); }
  }
  async function renderCard(cardToRender: CardNewsItem, cardIndex: number) {
    await Promise.race([document.fonts.load("700 32px Pretendard", cardToRender.title), new Promise(resolve => setTimeout(resolve, 2000))]);
    const canvas = document.createElement("canvas"); canvas.width = 1080; canvas.height = 1350;
    const ctx = canvas.getContext("2d"); if (!ctx) throw new Error("카드 이미지를 만들 수 없습니다.");
    const css = getComputedStyle(document.documentElement);
    const token = (name: string) => css.getPropertyValue(name).trim();
    const colors = palette === "paper"
      ? [token("--tj-sand-100"), token("--tj-foreground"), token("--tj-border-strong")]
      : palette === "night"
        ? [token("--tj-foreground"), token("--tj-sand-100"), token("--tj-foreground-muted")]
        : [token("--tj-primary-subtle"), token("--tj-foreground"), token("--tj-border-strong")];
    ctx.fillStyle = colors[0]; ctx.fillRect(0, 0, 1080, 1350);
    ctx.strokeStyle = colors[2]; ctx.lineWidth = 3;
    for (let i = 0; i < 8; i++) { ctx.beginPath(); ctx.ellipse(900, 950, 200+i*75, 250+i*55, -.5, 0, Math.PI*2); ctx.stroke(); }
    const imageUrl = cardToRender.imageMediaId
      ? `/api/proposals/${proposalId}/promo-image/${cardToRender.imageMediaId}`
      : cardToRender.imageUrl;
    const cardImage = imageUrl ? await loadCardImage(imageUrl) : null;
    if (cardImage) {
      const box = { x: 80, y: 285, width: 920, height: 350 };
      const scale = Math.max(box.width / cardImage.width, box.height / cardImage.height);
      const width = cardImage.width * scale;
      const height = cardImage.height * scale;
      ctx.save();
      ctx.beginPath(); ctx.roundRect(box.x, box.y, box.width, box.height, 28); ctx.clip();
      ctx.drawImage(cardImage, box.x + (box.width - width) / 2, box.y + (box.height - height) / 2, width, height);
      ctx.fillStyle = "rgba(0, 0, 0, 0.16)"; ctx.fillRect(box.x, box.y, box.width, box.height);
      ctx.restore();
    }
    ctx.fillStyle = colors[1]; ctx.font = "500 25px Pretendard, sans-serif"; ctx.fillText("뜰지도 · 여행 기록", 80, 100);
    ctx.font = "700 32px Pretendard, sans-serif"; ctx.fillText(`${String(cardIndex+1).padStart(2,"0")} — ${String(cardCount).padStart(2,"0")}`, 80, 230);
    function wrap(text: string, y: number, size: number, maxLines: number, maxHeight?: number) {
      ctx!.font = `${size > 40 ? 800 : 400} ${size}px Pretendard, sans-serif`;
      const lines: string[] = []; let line = "";
      for (const char of text) { if (char === "\n" || ctx!.measureText(line+char).width > 900) { lines.push(line); line = char === "\n" ? "" : char; } else line += char; }
      if (line) lines.push(line);
      if (maxHeight && lines.length * size * 1.5 > maxHeight && size > 18) {
        wrap(text, y, size - 1, maxLines, maxHeight);
        return;
      }
      if (maxHeight) maxLines = Math.min(maxLines, Math.floor(maxHeight / (size * 1.5)));
      lines.slice(0, maxLines).forEach((text, i) => ctx!.fillText(i === maxLines-1 && lines.length > maxLines ? text.slice(0,-1)+"…" : text, 80, y+i*size*1.5));
    }
    const titleSize = cardTextSize(cardToRender.title, 78, 30, 3);
    const bodySize = 40;
    wrap(cardToRender.title, cardImage ? 740 : 390, titleSize, 5); wrap(cardToRender.body, cardImage ? 1010 : 850, bodySize, 10, cardImage ? 200 : 360);
    ctx.font = "500 24px Pretendard, sans-serif"; ctx.fillText("마음에 드는 여행, 저장해 두세요.   ↗", 80, 1245);
    ctx.font = "400 18px Pretendard, sans-serif"; ctx.fillText(DATA_ATTRIBUTION, 80, 1290);
    return new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(blob => blob ? resolve(blob) : reject(new Error("PNG를 만들지 못했습니다.")), "image/png");
    });
  }
  async function downloadCard() {
    if (!card) return;
    setGenerationStep("카드 문구와 글꼴을 준비하는 중입니다…");
    setNotice("");
    try {
      setGenerationStep("관광 사진을 불러와 카드에 배치하는 중입니다…");
      const blob = await renderCard(card, slide);
      setGenerationStep("완성된 카드 이미지를 저장하는 중입니다…");
      downloadBlob(blob, `뜰지도_카드뉴스_${String(slide + 1).padStart(2, "0")}.png`);
      setNotice("현재 카드 이미지를 저장했습니다.");
    } finally {
      setGenerationStep("");
    }
  }
  async function downloadAllCards() {
    if (cardNews.length === 0) return;
    setNotice("");
    setGenerationStep(`전체 ${cardNews.length}장 카드뉴스를 준비하는 중입니다…`);
    try {
      const entries: { name: string; bytes: Uint8Array }[] = [];
      for (const [index, item] of cardNews.entries()) {
        setGenerationStep(`${index + 1}/${cardNews.length}장째 사진과 문구를 합치는 중입니다…`);
        const edited = { ...item, ...cardEdits[index] };
        const blob = await renderCard(edited, index);
        entries.push({ name: `뜰지도_카드뉴스_${String(index + 1).padStart(2, "0")}.png`, bytes: new Uint8Array(await blob.arrayBuffer()) });
      }
      setGenerationStep("카드뉴스 파일을 하나의 압축파일로 묶는 중입니다…");
      downloadBlob(createZip(entries), "뜰지도_카드뉴스_전체.zip");
      setNotice(`${entries.length}장 카드뉴스 파일을 저장했습니다.`);
    } finally {
      setGenerationStep("");
    }
  }
  return <div className="promo-studio">
    <section className="studio-intro"><div><span className="studio-eyebrow">여행 홍보 콘텐츠 만들기</span><h2>여행을, 가고 싶은 이야기로.</h2><p>{data.intro}</p></div><span className="studio-stamp" aria-hidden>여행의<br/>다음 장면 ↗</span></section>
    <div className="studio-workbench">
      <section className="studio-preview">
        <div className="studio-section-title"><h3>카드뉴스 미리보기</h3><span>세로 카드 · 1080 × 1350</span></div>
        {card ? <>
          <div className="travel-art" data-palette={palette} data-has-photo={card.imageUrl ? "true" : "false"}><div className="art-contours" aria-hidden/>{card.imageUrl && <img className="art-photo" src={card.imageUrl} alt={card.imageAlt ?? "관광 사진"} />}<span className="art-brand">뜰지도 · 여행 기록</span><span className="art-index">{String(slide+1).padStart(2,"0")} — {String(cardCount).padStart(2,"0")}</span><h4 style={{ fontSize: `${cardTextSize(card.title, 43, 18, 3)}px`, lineHeight: 1.1 }}>{card.title}</h4><CardBody text={card.body} /><span className="art-footer">마음에 드는 여행, 저장해 두세요. <span>↗</span></span></div>
          <div className="studio-pagination"><button aria-label="이전 카드" disabled={slide===0} onClick={()=>setSlide(slide-1)}><ArrowLeftIcon size={18}/></button><div>{data.cardNews.map((c,i)=><button key={i} aria-label={`${i+1}번 카드: ${c.title}`} aria-pressed={i===slide} onClick={()=>setSlide(i)} className={i===slide ? "selected" : ""}>{i+1}</button>)}</div><button aria-label="다음 카드" disabled={slide===data.cardNews.length-1} onClick={()=>setSlide(slide+1)}><ArrowRightIcon size={18}/></button></div>
          <div className="mt-5 flex flex-col gap-3 rounded-lg border border-line bg-surface p-4 print:hidden">
            <div className="flex items-center justify-between gap-2"><h4 className="text-sm font-semibold">카드 문구 편집</h4><span className="text-xs text-fg-subtle">{slide + 1}번 카드</span></div>
            <p className="text-xs text-fg-muted">수정한 문구는 미리보기와 내보내기에 반영됩니다.</p>
            <label className="flex flex-col gap-1 text-xs font-medium">제목<input className="rounded-md border border-line-strong bg-surface px-3 py-2 text-sm font-normal" value={card.title} onChange={e => setCardEdits(prev => ({ ...prev, [slide]: { ...card, title: e.target.value } }))} /></label>
            <label className="flex flex-col gap-1 text-xs font-medium">본문<textarea className="min-h-28 rounded-md border border-line-strong bg-surface px-3 py-2 text-sm font-normal" value={card.body} onChange={e => setCardEdits(prev => ({ ...prev, [slide]: { ...card, body: e.target.value } }))} /></label>
          </div>
          <div className="studio-export"><div className="palette-picker">{PALETTES.map((p,i)=><button key={p} data-palette={p} aria-label={["라군 민트","크림 페이퍼","딥 포레스트"][i]} aria-pressed={p===palette} onClick={()=>setPalette(p)}>{p===palette && <CheckIcon size={14}/>}</button>)}</div><div className="flex flex-wrap justify-end gap-2"><button className="studio-button" disabled={Boolean(generationStep)} onClick={()=>void downloadCard().catch(()=>setNotice("카드 이미지 저장 중 오류가 발생했습니다. 다시 시도해 주세요."))}><ArrowDownIcon size={16}/> 현재 카드 이미지</button><button className="studio-button primary" disabled={Boolean(generationStep)} onClick={()=>void downloadAllCards().catch(()=>setNotice("전체 카드뉴스 저장 중 오류가 발생했습니다. 다시 시도해 주세요."))}><ArrowDownIcon size={16}/> 전체 카드뉴스 파일</button></div></div>
        </> : <p>아직 카드뉴스가 없습니다.</p>}
      </section>
      <section className="studio-editor"><div className="studio-section-title"><h3>채널에 맞는 한 끗</h3><PencilSimpleIcon size={18}/></div><p className="text-sm text-fg-muted">문구를 다듬고, 바로 가져다 쓰세요.</p>
        <div className="channel-tabs" role="tablist" aria-label="홍보 채널">{data.channels.map((c,i)=><button role="tab" aria-selected={i===active} aria-controls="channel-editor" id={`channel-${i}`} key={c.key} onClick={()=>setActive(i)}>{c.key==="instagram" && <InstagramLogoIcon size={16}/>} {c.label}</button>)}</div>
        {channel && <div role="tabpanel" id="channel-editor" aria-labelledby={`channel-${active}`}><label htmlFor="promo-copy" className="studio-eyebrow">{channel.label} · 본문 편집</label><textarea id="promo-copy" value={body} onChange={e=>setEdits({...edits,[channel.key]:e.target.value})}/><div className="copy-meter" data-over={body.length>channel.charLimit}>{body.length.toLocaleString()} / {channel.charLimit.toLocaleString()}자{body.length>channel.charLimit && " · 권장 길이 초과"}</div>{tags && <div className="studio-tags">{tags}</div>}<button className="studio-button primary" onClick={()=>void copyText(copy)}><CopyIcon size={17}/> 본문 + 해시태그 복사</button></div>}
        {generationStep && <ProcessingNotice title="카드뉴스 파일을 만들고 있어요"><p>{generationStep}</p></ProcessingNotice>}
        {!generationStep && notice && <p role="status" aria-live="polite" className="text-xs text-fg-subtle">{notice}</p>}
        <div className="publishing-note"><span className="studio-eyebrow">게시할 때 참고하세요</span><h4>{channel?.key === "blog" ? "여행 정보가 잘 읽히는 글로" : "첫 장에서 관심을 끌고 마지막 장에서 공유를 안내하세요"}</h4><p>{channel?.key === "blog" ? "지역과 여행 기간을 제목에 쓰고, 방문 순서를 소제목으로 나누세요. 장소별 경험과 방문 전 확인사항을 함께 적으면 여행 준비에 도움이 됩니다." : "카드뉴스는 순서대로 올리고 본문을 함께 붙여 넣으세요. 마지막에는 함께 갈 사람에게 공유해 달라는 다음 행동을 한 가지 제안하세요."}</p></div>
      </section>
    </div>
    {data.languages.length > 0 && <details className="studio-details">
      <summary>다국어 소개문 <span>{data.languages.reduce((n,l)=>n+l.availablePlaces,0)}곳 제공</span></summary>
      {data.languages.map(l=><div key={l.lang} className="flex flex-col gap-3">
        <strong className="text-sm">{LANG_LABEL[l.lang] ?? l.lang} · {l.totalPlaces}곳 중 {l.availablePlaces}곳 제공 <span className="font-normal text-fg-subtle">({sourceApiLabel(l.sourceApi)})</span></strong>
        {l.availablePlaces === 0
          ? <p>이 코스의 장소에는 공식 다국어 관광정보가 아직 없습니다. 임의로 번역하지 않습니다.</p>
          : <div className="grid gap-4 sm:grid-cols-2">{l.items.filter(i=>i.available).map(i=><article key={i.contentId}>
              <strong>{i.placeName}{i.titleEn ? ` · ${i.titleEn}` : ""}</strong>
              <p>{i.overview ?? "공식 소개문이 비어 있습니다."}</p>
            </article>)}</div>}
      </div>)}
    </details>}
    {data.photos.length > 0 && <details className="studio-details">
      <summary>사진 출처와 사용 후보 <span>{data.photos.length}장</span></summary>
      <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-4">{data.photos.map((p,i)=><PhotoCandidate key={`${p.contentId}-${i}`} photo={p} proposalId={proposalId} />)}</div>
      <p className="mt-3 text-xs leading-relaxed text-fg-subtle">공공데이터로 제공된 사진입니다. 사진별 저작권 조건은 원본 출처에서 확인해 주세요.</p>
    </details>}
    <DataAttribution className="border-t border-line pt-4" />
  </div>;
}
