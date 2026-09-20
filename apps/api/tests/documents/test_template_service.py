from io import BytesIO
from zipfile import ZipFile
import pytest
from app.documents.template_service import fill_template


def packed(xml, path='word/document.xml'):
    stream = BytesIO()
    with ZipFile(stream, 'w') as z:
        z.writestr(path, xml)
        z.writestr('styles.xml', '<unchanged/>')
    return stream.getvalue()


def test_split_runs_and_styles_preserved():
    content = packed('<w:document xmlns:w="urn:word"><w:p><w:r><w:rPr><w:b/></w:rPr><w:t>{{상</w:t></w:r><w:r><w:t>품명}} 끝</w:t></w:r></w:p></w:document>')
    result, ext, count = fill_template(content, 'test.docx', {'상품명': '곡성 가족 여행'})
    with ZipFile(BytesIO(result)) as z:
        text = z.read('word/document.xml').decode()
        assert '곡성 가족 여행' in text and '끝' in text and '<w:b' in text
        assert z.read('styles.xml') == b'<unchanged/>'
    assert ext == 'docx' and count == 1


def test_empty_paragraph_after_label_filled():
    content = packed('<w:document xmlns:w="urn:word"><w:p><w:r><w:t>상품명</w:t></w:r></w:p><w:p/></w:document>')
    result, _, count = fill_template(content, 'test.docx', {'상품명': '실제 상품'})
    with ZipFile(BytesIO(result)) as z:
        assert '실제 상품' in z.read('word/document.xml').decode()
    assert count == 1


def test_common_proposal_aliases_and_inline_slots_are_filled():
    content = packed('''<w:document xmlns:w="urn:word"><w:p><w:r><w:t>사업명 : ______</w:t></w:r></w:p><w:p><w:r><w:t>추진 배경 및 필요성</w:t></w:r></w:p><w:p/></w:document>''')
    result, _, count = fill_template(content, 'test.docx', {'상품명': '실제 상품', '추진배경': '지역 관광 수요를 연결합니다.'})
    with ZipFile(BytesIO(result)) as z:
        text = z.read('word/document.xml').decode()
        assert '사업명 : 실제 상품' in text
        assert '지역 관광 수요를 연결합니다.' in text
    assert count == 2


def test_long_custom_section_heading_uses_proposal_keywords():
    content = packed('<w:document xmlns:w="urn:word"><w:p><w:r><w:t>관광상품 개발 필요성 및 타당성</w:t></w:r></w:p><w:p/></w:document>')
    result, _, count = fill_template(content, 'test.docx', {'추진배경': '지역 관광 수요를 연결합니다.'})
    with ZipFile(BytesIO(result)) as z:
        assert '지역 관광 수요를 연결합니다.' in z.read('word/document.xml').decode()
    assert count == 1


def test_section_placeholder_uses_word_line_breaks():
    content = packed('<w:document xmlns:w="urn:word"><w:p><w:r><w:t>{{프로그램 내용}}</w:t></w:r></w:p></w:document>')
    result, _, count = fill_template(content, 'test.docx', {'코스 구성': '1일차 관광지\n2일차 숙소'})
    with ZipFile(BytesIO(result)) as z:
        text = z.read('word/document.xml').decode()
        assert '1일차 관광지' in text and '2일차 숙소' in text and '<w:br' in text
    assert count == 1


def test_hwpx_fill():
    content = packed('<hp:section xmlns:hp="urn:hancom"><hp:p><hp:run><hp:t>{{지역}}</hp:t></hp:run></hp:p></hp:section>', 'Contents/section0.xml')
    result, extension, count = fill_template(content, 'test.hwpx', {'지역': '춘천'})
    assert extension == 'hwpx' and count == 1
    with ZipFile(BytesIO(result)) as z:
        assert '춘천' in z.read('Contents/section0.xml').decode()


def test_unsupported_and_unmatched_are_honest_errors():
    with pytest.raises(ValueError, match='HWPX'):
        fill_template(b'not zip', 'test.hwp', {})
    with pytest.raises(ValueError, match='채울 항목'):
        fill_template(packed('<document/>'), 'test.docx', {})
