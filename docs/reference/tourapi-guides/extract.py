import sys, os, re, unicodedata
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

SRC = "/Users/seongtae/Desktop/한국관광데이터랩/가이드"
OUT = "/private/tmp/claude-501/-Users-seongtae/e5f51efa-f118-4fb8-8fed-8ce38c11f53d/scratchpad/guides"
os.makedirs(OUT, exist_ok=True)

MAP = {
    "개방데이터_활용매뉴얼(국문)": "A1_국문관광정보",
    "TourAPI_Guide_(관광빅데이터)v4.1": "A2_관광빅데이터_방문자수",
    "개방 데이터 활용 매뉴얼(관광지 집중률 방문자 추이 예측 정보)v4.1": "A3_집중률예측",
    "TourAPI_Guide_(중심관광지)v4.1": "A4_중심관광지",
    "TourAPI_Guide_(연관관광지)v4.1": "A5_연관관광지",
    "개방데이터_활용매뉴얼(무장애여행)": "A6_무장애",
    "TourAPI_Guide_(고캠핑)v4.1": "A7_고캠핑",
    "TourAPI_Guide_(두루누비)v4.1": "A8_두루누비",
    "TourAPI_Guide_(관광사진)v4.2": "A9_관광사진",
    "개방데이터_활용매뉴얼(영문)": "A10_영문관광정보",
    "개방데이터_활용매뉴얼(웰니스)": "A11_웰니스",
    "TourAPI_Guide_(관광공모전 수상작)v4.0": "A12_공모전수상작",
    "TourAPI_Guide_(지역별관광자원수요)v4.0": "A13_자원수요",
    "TourAPI_Guide_(지역별관광수요강도)v4.0": "A14_수요강도",
    "TourAPI_Guide_(지역별관광다양성)v4.0": "A15_다양성",
    "개방데이터_활용매뉴얼(반려동물동반여행)": "A16_반려동물",
}


def iter_block_items(parent):
    body = parent.element.body
    for child in body.iterchildren():
        if child.tag.endswith('}p'):
            yield Paragraph(child, parent)
        elif child.tag.endswith('}tbl'):
            yield Table(child, parent)


def table_to_md(tbl):
    rows = []
    for r in tbl.rows:
        cells = []
        seen = set()
        for c in r.cells:
            if id(c._tc) in seen:
                continue
            seen.add(id(c._tc))
            cells.append(" ".join(c.text.split()))
        rows.append(cells)
    if not rows:
        return ""
    out = []
    out.append("| " + " | ".join(rows[0]) + " |")
    out.append("|" + "---|" * len(rows[0]))
    for r in rows[1:]:
        out.append("| " + " | ".join(r) + " |")
    return "\n".join(out)


for folder, label in MAP.items():
    d = os.path.join(SRC, folder)
    if not os.path.isdir(d):
        print("MISSING FOLDER:", folder)
        continue
    target = None
    for f in os.listdir(d):
        fn = unicodedata.normalize("NFC", f)
        if fn.endswith(".docx") and "활용신청방법" not in fn and not fn.startswith("~$"):
            target = os.path.join(d, f)
    if not target:
        print("NO DOCX:", folder)
        continue
    doc = Document(target)
    lines = [f"# {label}", f"source: {os.path.basename(target)}", ""]
    for b in iter_block_items(doc):
        if isinstance(b, Paragraph):
            t = b.text.strip()
            if t:
                style = b.style.name if b.style is not None else ""
                prefix = "## " if style.startswith("Heading") else ""
                lines.append(prefix + t)
        else:
            md = table_to_md(b)
            if md:
                lines.append("")
                lines.append(md)
                lines.append("")
    path = os.path.join(OUT, label + ".md")
    with open(path, "w") as fh:
        fh.write("\n".join(lines))
    print(f"{label}: {len(lines)} lines -> {path}")
