"""Fill Word/HWPX templates without executing embedded content or changing their layout."""
from io import BytesIO
from zipfile import ZipFile, BadZipFile
import re
from xml.etree import ElementTree as ET

MAX_BYTES = 10 * 1024 * 1024


def fill_template(data: bytes, filename: str, values: dict[str, str]) -> tuple[bytes, str, int]:
    extension = filename.lower().rsplit('.', 1)[-1]
    if extension == 'hwp':
        raise ValueError('HWP 바이너리 형식은 직접 편집할 수 없습니다. 한글에서 다른 이름으로 저장 → HWPX로 저장한 뒤 업로드해 주세요. 표와 문단 양식을 유지해 채울 수 있습니다.')
    if extension not in ('docx', 'hwpx'):
        raise ValueError('Word(.docx) 또는 한글(.hwpx) 문서를 선택해 주세요.')
    if len(data) > MAX_BYTES:
        raise ValueError('양식은 10MB 이하로 업로드해 주세요.')
    try:
        archive = ZipFile(BytesIO(data))
    except BadZipFile as exc:
        raise ValueError('문서를 읽을 수 없습니다. 원본 파일을 다시 저장해 주세요.') from exc
    with archive:
        if len(archive.infolist()) > 2000 or sum(x.file_size for x in archive.infolist()) > 50 * 1024 * 1024:
            raise ValueError('압축 해제 크기가 너무 큰 문서입니다.')
        target = (lambda n: bool(re.fullmatch(r'word/(document|header\d+|footer\d+)\.xml', n))) if extension == 'docx' else (lambda n: bool(re.fullmatch(r'Contents/section\d+\.xml', n)))
        changed = 0
        output = BytesIO()
        with ZipFile(output, 'w') as result:
            for info in archive.infolist():
                payload = archive.read(info)
                if target(info.filename):
                    if b'<!DOCTYPE' in payload or b'<!ENTITY' in payload:
                        raise ValueError('외부 엔터티가 포함된 문서는 지원하지 않습니다.')
                    # Preserve namespace prefixes used by format attributes as well as elements.
                    for _, ns in ET.iterparse(BytesIO(payload), events=['start-ns']):
                        if not re.fullmatch(r'ns\d+', ns[0]):
                            ET.register_namespace(ns[0], ns[1])
                    root = ET.fromstring(payload)
                    paragraphs = [p for p in root.iter() if p.tag.rsplit('}', 1)[-1] == 'p']
                    pending = None
                    for paragraph in paragraphs:
                        nodes = [n for n in paragraph.iter() if n.tag.rsplit('}', 1)[-1] == 't']
                        if not nodes and pending:
                            namespace = paragraph.tag.split('}')[0] + '}'
                            runs = [n for n in paragraph if n.tag.rsplit('}', 1)[-1] in ('r', 'run')]
                            run = runs[0] if runs else ET.SubElement(paragraph, namespace + ('r' if extension == 'docx' else 'run'))
                            nodes = [ET.SubElement(run, namespace + 't')]
                        if not nodes:
                            continue
                        original = ''.join(n.text or '' for n in nodes)
                        matches = list(re.finditer(r'\{\{\s*([^{}]+?)\s*\}\}', original))
                        # Apply right-to-left using original node offsets; unrelated runs keep styling.
                        for match in reversed(matches):
                            key = match.group(1)
                            if key not in values:
                                continue
                            offset = 0
                            for node in nodes:
                                text = node.text or ''
                                start, end = offset, offset + len(text)
                                offset = end
                                if end <= match.start() or start >= match.end():
                                    continue
                                left = max(0, match.start() - start)
                                right = min(len(text), match.end() - start)
                                replacement = values[key] if start <= match.start() < end else ''
                                node.text = text[:left] + replacement + text[right:]
                                node.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
                            changed += 1
                        if matches:
                            pending = None
                            continue
                        label = re.sub(r'^[\s\d.□○#-]+', '', original).strip().rstrip(':：')
                        if pending and not original.strip():
                            nodes[0].text = values[pending]
                            changed += 1
                            pending = None
                        elif label in values:
                            pending = label
                        elif original.strip():
                            pending = None
                    payload = ET.tostring(root, encoding='utf-8', xml_declaration=True)
                result.writestr(info, payload)
        if not changed:
            raise ValueError('채울 항목을 찾지 못했습니다. 상품명·지역·대상·일정·장소근거·추진배경·운영개요·확인사항 제목 다음의 빈 문단/표 칸을 마련하거나 {{상품명}} 같은 필드를 넣어 주세요.')
        return output.getvalue(), extension, changed

