"""Fill Word/HWPX templates without executing embedded content or changing their layout."""
from io import BytesIO
from zipfile import ZipFile, BadZipFile
import re
from xml.etree import ElementTree as ET

MAX_BYTES = 10 * 1024 * 1024


# 기관마다 같은 항목을 다른 이름으로 쓰기 때문에, 흔한 기획서 제목을
# 생성 데이터의 공통 필드로 묶는다. 명시적인 {{필드}}는 이 별칭도 적용한다.
_FIELD_ALIASES = {
    '상품명': ('상품명', '사업명', '프로그램명', '여행상품명', '관광상품명', '기획명', '제목'),
    '지역': ('지역', '대상지역', '추진지역', '사업지역', '운영지역', '여행지역', '개최지역'),
    '대상': ('대상', '참여대상', '대상자', '수혜대상', '이용대상', '고객', '타겟', '타깃'),
    '일정': ('일정', '추진일정', '운영일정', '세부일정', '사업기간', '운영기간', '행사기간', '여행일정', '프로그램일정'),
    '추진배경': ('추진배경', '추진배경및필요성', '사업배경', '기획배경', '제안배경', '추진필요성', '필요성', '현황및문제점'),
    '운영개요': ('운영개요', '사업개요', '프로그램개요', '추진개요', '운영계획', '사업내용', '운영내용', '개요'),
    '장소근거': ('장소근거', '장소선정근거', '선정근거', '관광근거', '입지근거', '장소별근거', '지역자원근거'),
    '확인사항': ('확인사항', '검토사항', '유의사항', '사전확인사항', '리스크', '위험요소', '주의사항'),
    '사업 목적': ('사업목적', '추진목적', '기획목적', '목표', '기대효과'),
    '코스 구성': ('코스구성', '세부프로그램', '프로그램구성', '세부내용', '주요내용', '프로그램내용'),
    '데이터 근거': ('데이터근거', '근거자료', '출처', '참고자료'),
    '리스크 및 확인 사항': ('리스크및확인사항', '위험및확인사항'),
}

_KEYWORD_FIELDS = (
    (('배경', '필요성', '현황', '문제점', '여건', '타당성'), ('추진배경', '추진 배경')),
    (('일정', '기간', '일자', '일시'), ('일정', '코스 구성')),
    (('대상', '수혜', '참여자', '고객'), ('대상',)),
    (('목적', '목표', '성과', '효과'), ('사업 목적',)),
    (('프로그램', '코스', '세부내용', '주요내용'), ('코스 구성', '운영개요', '운영 개요')),
    (('개요', '운영계획', '추진계획', '실행계획'), ('운영개요', '운영 개요')),
    (('근거', '출처', '자원', '선정'), ('장소근거', '데이터 근거')),
    (('리스크', '위험', '유의', '확인', '검토'), ('확인사항', '리스크 및 확인 사항')),
)


def _normalise_label(value: str) -> str:
    return re.sub(r'[\s\[\]【】()（）<>〈〉:：·•,./\\_\-]+', '', value).lower()


def _field_key(label: str, values: dict[str, str]) -> str | None:
    """Return the supplied value key for a label or a common proposal-form alias."""
    normalised = _normalise_label(label)
    if not normalised:
        return None
    for key in values:
        if _normalise_label(key) == normalised:
            return key
    for canonical, aliases in _FIELD_ALIASES.items():
        if normalised not in {_normalise_label(alias) for alias in aliases}:
            continue
        for candidate in (canonical, *aliases):
            if candidate in values:
                return candidate
        # API payloads use spaces in some section headings (for example, "추진 배경").
        for key in values:
            if _normalise_label(key) == _normalise_label(canonical):
                return key
    for keywords, candidates in _KEYWORD_FIELDS:
        if not any(keyword in normalised for keyword in keywords):
            continue
        for candidate in candidates:
            if candidate in values:
                return candidate
        for key in values:
            if any(_normalise_label(key) == _normalise_label(candidate) for candidate in candidates):
                return key
    return None


def _paragraph_text_nodes(paragraph):
    return [node for node in paragraph.iter() if node.tag.rsplit('}', 1)[-1] == 't']


def _set_xml_space(node):
    node.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')


def _write_paragraph(paragraph, nodes, value: str, extension: str) -> None:
    """Replace a blank/full field paragraph while retaining its first run's formatting."""
    value = str(value)
    first = nodes[0]
    for node in nodes[1:]:
        node.text = ''
    if extension != 'docx' or '\n' not in value:
        first.text = value
        _set_xml_space(first)
        return

    lines = value.split('\n')
    first.text = lines[0]
    _set_xml_space(first)
    run = next((child for child in paragraph if first in child.iter()), None)
    if run is None:
        first.text = value
        return
    namespace = paragraph.tag.split('}')[0] + '}'
    insert_at = list(run).index(first) + 1
    for line in lines[1:]:
        run.insert(insert_at, ET.Element(namespace + 'br'))
        insert_at += 1
        text = ET.Element(namespace + 't')
        text.text = line
        _set_xml_space(text)
        run.insert(insert_at, text)
        insert_at += 1


def _replace_inline(paragraph, nodes, text: str, extension: str) -> None:
    """Use paragraph replacement for single-line form fields without losing the label."""
    _write_paragraph(paragraph, nodes, ' '.join(str(text).splitlines()), extension)


def _clean_label(text: str) -> str:
    text = re.sub(r'^[\s\d.ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ□○#\-]+', '', text).strip()
    return text.strip('[]【】()（） ').rstrip(':：').strip()


def _inline_field(paragraph, nodes, original: str, values: dict[str, str], extension: str) -> str | None:
    """Fill forms such as '사업명: ______' and '대상 지역 : (입력)'."""
    placeholder = r'(?:\s|_|\.|…|□|○|\-|\[\s*\]|\(\s*\)|\(입력\)|\(기입\)|\(작성\)|입력|기입|작성)*'
    colon = re.match(rf'^(.*?)(\s*[:：]\s*)({placeholder})$', original)
    if colon:
        key = _field_key(_clean_label(colon.group(1)), values)
        if key:
            _replace_inline(paragraph, nodes, f'{colon.group(1)}{colon.group(2)}{values[key]}', extension)
            return key
    underline = re.match(r'^(.*?)([\s_\.…□○\-]{3,})$', original)
    if underline:
        key = _field_key(_clean_label(underline.group(1)), values)
        if key:
            _replace_inline(paragraph, nodes, f'{underline.group(1)} {values[key]}', extension)
            return key
    return None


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
                        nodes = _paragraph_text_nodes(paragraph)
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
                            key = _field_key(match.group(1), values)
                            if not key:
                                continue
                            replacement = str(values[key])
                            if original.strip() == match.group(0):
                                _write_paragraph(paragraph, nodes, replacement, extension)
                                changed += 1
                                break
                            offset = 0
                            for node in nodes:
                                text = node.text or ''
                                start, end = offset, offset + len(text)
                                offset = end
                                if end <= match.start() or start >= match.end():
                                    continue
                                left = max(0, match.start() - start)
                                right = min(len(text), match.end() - start)
                                text_value = ' '.join(replacement.splitlines())
                                node.text = text[:left] + (text_value if start <= match.start() < end else '') + text[right:]
                                _set_xml_space(node)
                            changed += 1
                        if matches:
                            pending = None
                            continue
                        inline = _inline_field(paragraph, nodes, original, values, extension)
                        if inline:
                            changed += 1
                            pending = None
                            continue
                        label = re.sub(r'^[\s\d.□○#-]+', '', original).strip().rstrip(':：')
                        if pending and not original.strip():
                            _write_paragraph(paragraph, nodes, str(values[pending]), extension)
                            changed += 1
                            pending = None
                        elif (key := _field_key(_clean_label(label), values)):
                            pending = key
                        elif original.strip():
                            pending = None
                    payload = ET.tostring(root, encoding='utf-8', xml_declaration=True)
                result.writestr(info, payload)
        if not changed:
            raise ValueError('채울 항목을 찾지 못했습니다. 사업명·사업개요·추진배경·추진일정·프로그램 내용·선정 근거·확인사항 등의 제목 다음 빈 문단/표 칸을 마련하거나 {{사업명}} 같은 필드를 넣어 주세요.')
        return output.getvalue(), extension, changed
