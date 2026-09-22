import type { DocumentResponse } from "@/types/proposalDetail";
import { DATA_ATTRIBUTION } from "@/components/ui/DataAttribution";

// 색은 design-system/tokens.css 와 수동 동기화 (background · foreground · foreground-muted · foreground-subtle)
export async function exportDocumentPptx(title: string, document: DocumentResponse) {
  const { default: PptxGenJS } = await import("pptxgenjs");
  const pptx = new PptxGenJS();
  pptx.layout = "LAYOUT_WIDE";
  pptx.author = "뜰지도";
  pptx.subject = "관광상품 행정 검토 자료";
  const cover = pptx.addSlide();
  cover.background = { color: "EEF5F8" };
  cover.addText(title, { x: 0.8, y: 1.5, w: 11.5, h: 0.7, fontFace: "Malgun Gothic", fontSize: 30, bold: true, color: "0B2530" });
  cover.addText("관광상품 운영 검토 자료\n확정 상품 및 공식 관광 데이터 기준", { x: 0.8, y: 2.45, w: 7, h: 0.8, fontFace: "Malgun Gothic", fontSize: 16, color: "43616E", breakLine: false });
  cover.addText(DATA_ATTRIBUTION, { x: 0.8, y: 6.85, w: 4, h: 0.25, fontFace: "Malgun Gothic", fontSize: 9, color: "55707C" });
  for (const section of document.sections) {
    const slide = pptx.addSlide();
    slide.background = { color: "FFFFFF" };
    slide.addText(section.heading, { x: 0.7, y: 0.55, w: 11.6, h: 0.5, fontFace: "Malgun Gothic", fontSize: 26, bold: true, color: "0B2530" });
    const bullets = section.bullets.map((b) => `• ${b.text}${b.sub?.length ? `\n   - ${b.sub.join("\n   - ")}` : ""}`).join("\n\n");
    slide.addText(bullets, { x: 0.9, y: 1.45, w: 10.9, h: 5.2, fontFace: "Malgun Gothic", fontSize: 17, color: "0B2530", breakLine: false, valign: "top", margin: 0.08 });
    slide.addText(`뜰지도 | ${DATA_ATTRIBUTION}`, { x: 0.7, y: 7, w: 5, h: 0.2, fontFace: "Malgun Gothic", fontSize: 9, color: "55707C" });
  }
  await pptx.writeFile({ fileName: `${title.replace(/[\\/:*?"<>|]/g, "_")}.pptx` });
}
