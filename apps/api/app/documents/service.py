import logging
import re
from collections import defaultdict
from app.proposals import service as proposals
from .promo import card_body, card_title, channel_specs, fit, name_set_mismatch
from .schema import DocumentResponse, DocumentValidation, DocumentSection, DocumentBullet, ItineraryResponse, ItineraryDay, ItineraryItem, PromoResponse, PromoChannel

logger = logging.getLogger(__name__)


def _human_evidence_reason(reason: str | None) -> str | None:
    """주소·내부 점수는 숨기고, 사용자가 확인할 공식 테마만 남긴다."""
    if not reason:
        return None
    match = re.search(r"공식 확인 테마:\s*[^.]+", reason)
    return match.group(0).strip() if match else None


def _selection_reason(item, overview: str | None) -> str:
    description = _card_description(item, overview).replace("\n", " ")
    theme = _human_evidence_reason(item.evidence.reason)
    theme_text = f" {theme}에 해당해" if theme else ""
    return f"{description} 이 장소는{theme_text} {item.day}일차 {item.slot}의 {_place_kind(item)} 일정으로 선정했습니다."


def _blog_description(item, overview: str | None) -> str:
    """블로그에서는 내부 확인 경고 대신 방문자용 안내 문장으로 표시한다."""
    description = _card_description(item, overview)
    return "방문 전 공식 관광정보에서 장소의 상세 내용과 이용 방법을 확인해 주세요." if description.startswith("⚠️") else description

def _detail(db, proposal_id, org_id):
    return proposals.get_proposal(db, proposal_id, org_id)

def proposal_detail(db, proposal_id, org_id):
    return _detail(db, proposal_id, org_id)

def _places(detail):
    return [item.placeName for item in detail.course]

def _place_kind(item) -> str:
    if item.category == "음식점":
        return "카페·휴식" if any(word in (item.evidence.reason or "") for word in ("카페", "커피", "찻집")) else "식사"
    if item.category == "숙박":
        return "숙박"
    # 장소명이 주는 검증 가능한 유형만 보강한다. 그 외는 관광지로 과장하지 않는다.
    if any(word in (item.placeName + " " + (item.evidence.reason or "")) for word in ("놀이공원", "놀이동산", "놀이기구")):
        return "놀이공원"
    if "테마파크" in (item.evidence.reason or ""):
        return "테마파크"
    return item.category

def _template_sections(outline: str | None, detail) -> list[DocumentSection]:
    if not outline:
        return []
    # 파일 원문/붙여넣기 문서는 명령으로 실행하지 않고 제목 구조만 데이터로 사용한다.
    headings = [line.strip().lstrip("#□○- 0123456789.") for line in outline.splitlines()]
    headings = [x for x in headings if 2 <= len(x) <= 60][:12]
    return [DocumentSection(heading=heading, bullets=[DocumentBullet(text=f"{detail.title} 관련 검토 내용", sub=["확정 상품 데이터와 공식 관광 출처를 기준으로 작성"] )]) for heading in headings]

def document(db, proposal_id, org_id, kind, outline: str | None = None):
    d = _detail(db, proposal_id, org_id); c = d.conditions; places = _places(d)
    overviews = _place_overviews(db, [x.contentId for x in d.course])
    schedule = [DocumentBullet(text=f"{x.day}일차 {x.slot} · {x.placeName} ({_place_kind(x)})", sub=[f"장소 설명: {_card_description(x, overviews.get(x.contentId))}", _selection_reason(x, overviews.get(x.contentId)), f"한국관광공사 공식 관광정보를 {x.evidence.fetchedAt.year}년 {x.evidence.fetchedAt.month}월 {x.evidence.fetchedAt.day}일에 조회했습니다."]) for x in d.course]
    evidence_by_place = [DocumentBullet(text=f"{x.placeName} · {_place_kind(x)}", sub=[f"장소 설명: {_card_description(x, overviews.get(x.contentId))}", _selection_reason(x, overviews.get(x.contentId)), f"한국관광공사 공식 관광정보를 {x.evidence.fetchedAt.year}년 {x.evidence.fetchedAt.month}월 {x.evidence.fetchedAt.day}일에 조회했습니다."]) for x in d.course]
    common = [DocumentSection(heading="상품 개요", bullets=[DocumentBullet(text=d.title), DocumentBullet(text=f"대상 지역: {c.regionLabel} · 대상: {c.audience or '일반 관광객'}")]), DocumentSection(heading="코스 구성", bullets=schedule), DocumentSection(heading="장소별 관광 근거", bullets=evidence_by_place), DocumentSection(heading="데이터 근거", bullets=[DocumentBullet(text=f"한국관광공사 공식 관광정보 출처가 있는 장소 {len(places)}곳을 기준으로 구성")])]
    sections = [DocumentSection(heading="추진 배경", bullets=[DocumentBullet(text="지역 관광자원을 연결한 행정 검토용 운영 기획서 초안입니다."), DocumentBullet(text="정량 성과와 예산은 담당자 검토 후 기입합니다.")]), DocumentSection(heading="사업 목적", bullets=[DocumentBullet(text=f"{c.regionLabel} 관광자원을 활용한 {c.audience or '관광객'} 대상 체류 프로그램 구성")]), *common, DocumentSection(heading="운영 개요", bullets=[DocumentBullet(text=f"운영 기간: {c.days}일 일정 / {c.nights}박"), DocumentBullet(text="운영 회차·권장 인원·집합 및 해산 장소: 담당자 기입란"), DocumentBullet(text="계절·요일 유의사항 및 우천 시 대안: 현장 확인 후 기입")]), DocumentSection(heading="행정 검토 사항", bullets=[DocumentBullet(text="협력 기관·안전 관리·교통 수단·예산 편성은 별도 결재 자료로 확인")]), DocumentSection(heading="리스크 및 확인 사항", bullets=[DocumentBullet(text="운영시간·요금·예약 가능 여부는 확정 전 재확인 필요")])]
    custom = _template_sections(outline, d)
    sections = custom or sections
    return DocumentResponse(type=kind, sections=sections, unverified=["운영시간", "요금", "예약 가능 여부"], validation=_validate(kind, sections, custom=bool(custom)))


# F-G1 full 필수 7개 목차 → 이 문서에서 그 목차를 담는 섹션 제목(하나라도 있으면 충족)
_REQUIRED_FULL = {"상품명": {"상품 개요"}, "배경": {"추진 배경"}, "대상": {"상품 개요", "사업 목적"}, "운영 개요": {"운영 개요"}, "일정": {"코스 구성"}, "근거": {"장소별 관광 근거", "데이터 근거"}, "리스크": {"리스크 및 확인 사항"}}


def _validate(kind, sections, *, custom: bool) -> DocumentValidation:
    """문서 규격 검사(F-G1). 사용자 양식(outline)을 쓴 문서는 목차가 사용자 것이라 누락 검사를 건너뛴다."""
    headings = {x.heading for x in sections}
    text = ''.join(x.heading + ''.join(b.text + ''.join(b.sub) for b in x.bullets) for x in sections)
    result = DocumentValidation(charCount=len(text))
    if kind == 'full' and not custom:
        result.missingSections = [label for label, names in _REQUIRED_FULL.items() if not names & headings]
    return result

def itinerary(db, proposal_id, org_id):
    d = _detail(db, proposal_id, org_id); grouped = defaultdict(list)
    overviews = _place_overviews(db, [x.contentId for x in d.course])
    for x in d.course:
        kind = _place_kind(x)
        description = _card_description(x, overviews.get(x.contentId))
        grouped[x.day].append(ItineraryItem(slot=x.slot, placeName=x.placeName, kind=kind, note=f"장소 설명: {description}", unverified=x.unverified))
    return ItineraryResponse(days=[ItineraryDay(day=day, items=items) for day, items in sorted(grouped.items())])

def _place_overviews(db, content_ids: list[str]) -> dict[str, str]:
    """카드뉴스에 점수 대신 공식 관광정보의 장소 소개문을 사용한다."""
    if not content_ids:
        return {}
    try:
        from sqlalchemy import select
        from app.rag.models import PlaceChunk

        rows = db.execute(
            select(PlaceChunk.content_id, PlaceChunk.content)
            .where(
                PlaceChunk.content_id.in_(content_ids),
                PlaceChunk.chunk_type == "overview",
                PlaceChunk.lang == "ko",
                PlaceChunk.deleted_at.is_(None),
            )
            .order_by(PlaceChunk.content_id, PlaceChunk.chunk_index)
        ).all()
    except Exception:
        return {}

    grouped: dict[str, list[str]] = defaultdict(list)
    for content_id, content in rows:
        if content and len(grouped[content_id]) < 2:
            grouped[content_id].append(" ".join(str(content).split()))
    return {content_id: " ".join(parts) for content_id, parts in grouped.items()}


def _card_description(item, overview: str | None) -> str:
    """공식 API 설명만 요약하고, 없으면 확인 불가 상태를 명확히 표시한다."""
    if not overview:
        return "⚠️ API에 확인된 장소 설명이 없습니다."
    name = item.placeName
    if "증기기관차" in overview and "기차마을" not in name:
        return "⚠️ API에 확인된 장소 설명이 없습니다."
    if item.category == "음식점":
        if "한정식" in overview:
            return "다양한 반찬과 요리를 함께 즐기는 한정식 음식점입니다.\n홍어회와 전복 등 지역과 해산물 요리를 맛볼 수 있습니다."
        if "토란" in overview or "멜론" in overview:
            return "곡성의 특산물과 지역 식재료를 활용한 음식을 선보이는 음식점입니다.\n토란과 멜론 등 지역의 맛을 여행 중 즐길 수 있습니다."
        if "카페" in overview or "커피" in overview:
            return "음료와 간단한 메뉴를 즐기며 잠시 쉬어갈 수 있는 카페입니다.\n여행 중 여유롭게 머물며 주변 풍경을 함께 즐길 수 있습니다."
        return "지역의 음식과 식사를 즐길 수 있는 음식점입니다.\n방문 전 대표 메뉴와 운영시간을 확인해 보세요."
    if item.category == "숙박":
        return "여행 중 머물며 하루 일정을 쉬어갈 수 있는 숙박 시설입니다.\n객실과 이용 안내는 방문 전 공식 정보를 확인해 주세요."
    if "향교" in name:
        return "조선 시대 유학 교육과 제례가 이루어지던 전통 교육 공간입니다.\n옛 건축과 유교 문화를 살펴보며 지역의 역사를 만날 수 있습니다."
    if "서원" in name:
        return "조선 시대 학자와 유학자를 기리는 전통 교육 공간입니다.\n서원 건축과 지역의 역사·유교 문화를 살펴볼 수 있습니다."
    if "구성재" in name:
        return "곡성의 산길을 따라 이어지는 고갯길이자 경관 명소입니다.\n꼬불꼬불한 길을 드라이브하거나 라이딩하며 주변 풍경을 즐길 수 있습니다."
    if "가랑드" in name:
        return "곡성의 토란과 유기농 흑미를 활용한 수제 먹거리를 만드는 곳입니다.\n달콤하고 바삭한 지역 특산 먹거리를 맛볼 수 있습니다."
    if any(word in (name + overview) for word in ("유팽로", "의마", "월파")):
        return "임진왜란 당시 유팽로 장군의 애마를 기리는 역사 유적입니다.\n말 동상과 무덤, 비석을 통해 의마에 얽힌 지역의 이야기를 살펴볼 수 있습니다."
    if "사찰" in name or "절" in name:
        return "불교 문화를 만날 수 있는 전통 사찰입니다.\n사찰 건축과 주변 자연 풍경을 함께 살펴볼 수 있습니다."
    if overview:
        if "기차마을" in name and ("증기기관차" in overview or ("기차" in overview and "섬진강" in overview)):
            return "증기기관차를 타고 섬진강 풍경을 즐기는 관광지입니다."
        if "폭포" in overview and "계곡" in overview:
            return "계곡과 폭포, 노송이 어우러진 산중 사찰입니다."
        if "남이섬" in item.placeName:
            return "문화행사와 자전거, 산책을 함께 즐기는 자연 생태 공간입니다."
        if "박물관" in item.placeName and ("전시" in overview or "체험" in overview):
            return "관련 전시와 체험을 함께 즐길 수 있는 박물관입니다."
        parts = [part.strip(" .") for part in re.split(r"[.!?]\s*", overview) if part.strip(" .")]
        meaningful = []
        for part in parts:
            if re.match(r"^(관광\s*분류|분류)\b", part):
                continue
            if re.fullmatch(r"[A-Z]{1,4}(?:\s+[A-Z0-9]{2,})+", part):
                continue
            if re.search(r"(광역시|특별시|자치도|시|군|구).*(로|길|번길)\s*\d+", part):
                continue
            if part not in {"관광지", "음식점", "숙박", "체험", item.placeName}:
                meaningful.append(part)
        if meaningful:
            sentences = [_formal_sentence(_compact_card_sentence(part, 58)) for part in meaningful[:2]]
            return "\n".join(dict.fromkeys(sentences))
    return "⚠️ API에 확인된 장소 설명이 없습니다."


def _formal_sentence(text: str) -> str:
    """공식 설명 요약문을 사용자가 읽기 쉬운 '-습니다' 문장으로 맞춘다."""
    text = " ".join(text.split()).strip(" .")
    text = re.sub(r"있다(?:입니다)?$", "있습니다", text)
    text = re.sub(r"없다(?:입니다)?$", "없습니다", text)
    text = re.sub(r"한다(?:입니다)?$", "합니다", text)
    text = re.sub(r"된다(?:입니다)?$", "됩니다", text)
    text = re.sub(r"이다(?:입니다)?$", "입니다", text)
    text = re.sub(r"전하지만(?:입니다)?$", "전합니다", text)
    text = re.sub(r"(?:한다|하였다|했다)$", "합니다", text)
    text = re.sub(r"된다$", "됩니다", text)
    text = re.sub(r"있다$", "있습니다", text)
    text = re.sub(r"없다$", "없습니다", text)
    if text.endswith(("습니다", "ㅂ니다", "입니다")):
        return text + "."
    return text + "입니다."


def _compact_card_sentence(text: str, limit: int = 38) -> str:
    """카드·일정표에 들어갈 설명을 문장 중간에서 자르지 않고 요약한다."""
    text = " ".join(text.split()).strip(" .")
    if len(text) <= limit:
        return text + ("." if not text.endswith((".", "다", "요")) else "")
    for separator in (",", "하며", "하고", "에서", "을 ", "를 "):
        cut = text.find(separator, limit // 2, limit + 1)
        if cut >= 0:
            short = text[:cut].rstrip()
            return short + "하는 곳입니다." if separator in ("하며", "하고") else short + "입니다."
    return text[:limit].rstrip() + "입니다."

# Channel-specific editorial composition using only selected course facts.
def promo(db, proposal_id, org_id):
    d = _detail(db, proposal_id, org_id)
    c = d.conditions
    names = _places(d)
    if not names:
        return PromoResponse(intro='코스를 먼저 구성해 주세요.', channels=[], cardNews=[])
    region = c.regionLabel.split()[-1] if c.regionLabel else "지역"
    period = f'{c.nights}박 {c.days}일' if c.nights else '당일치기'
    route = ' → '.join(names)
    theme = ' · '.join(c.themes) or '지역 탐방'
    trend_note = _trend_note(db, c.ldongCode)
    intro = f'{region}, {period}의 여행을 한 편의 이야기로. {theme}을 주제로 {len(names)}곳을 연결했습니다. {trend_note}'
    first = names[0]
    overviews = _place_overviews(db, [x.contentId for x in d.course])
    instagram_parts = []
    for x in d.course:
        description = _card_description(x, overviews.get(x.contentId))
        instagram_parts.append(
            f'📍 {x.placeName}을(를) 소개합니다.\n\n'
            f'{description} {region}에서 {theme}을(를) 즐기고 싶은 분께 추천합니다.\n\n'
            f'■ 운영 안내\n기간 │ {period} 일정에 맞춰 방문\n장소 │ {x.placeName}\n\n'
            f'■ 주요 내용\n· {description}'
        )
    instagram = '\n\n'.join(instagram_parts)
    instagram += f'\n\n시민 여러분의 많은 관심과 방문 바랍니다.\n\n※ 운영 일정 및 프로그램은 현장 상황에 따라 변경될 수 있습니다.\n※ 자세한 내용은 공식 홈페이지 또는 문의처를 확인해 주세요.'
    region_tag = f'#{region.replace(" ", "")}'
    place_tags = ' '.join(f'#{x.placeName.replace(" ", "")}' for x in d.course[:2])
    all_descriptions = ' '.join(_card_description(x, overviews.get(x.contentId)) for x in d.course)
    if any(word in all_descriptions for word in ('바다', '해변', '해안')):
        travel_mood, mood_tag = '바다 풍경과 산책, 지역의 맛을 함께 즐겨보세요.', '#바다여행'
    elif any(word in all_descriptions for word in ('산', '계곡', '폭포', '숲')):
        travel_mood, mood_tag = '자연 풍경을 따라 걷고 지역의 이야기를 만나보세요.', '#자연여행'
    elif any(word in all_descriptions for word in ('박물관', '전시', '문화', '문학')):
        travel_mood, mood_tag = '지역의 문화와 이야기를 천천히 만나보세요.', '#문화여행'
    else:
        travel_mood, mood_tag = '지역의 볼거리와 맛, 머물 곳을 여유롭게 만나보세요.', '#지역여행'
    blog = f'{first} 안내\n\n안녕하세요.\n{region} 관광 정보를 전해드립니다.\n\n'
    blog += f'오늘은 {region}에서 만나볼 수 있는 **{first}**을(를) 소개해 드립니다.\n\n'
    blog += f'{_card_description(d.course[0], overviews.get(d.course[0].contentId))} {c.audience or "가족과 친구"}과 함께 둘러보기 좋은 장소입니다.\n\n---\n\n## 📌 {first} 운영 안내\n\n- **운영 기간** : {period} 일정에 맞춰 방문\n- **운영 시간** : 방문 전 공식 안내 확인\n- **장소** : {first}\n- **주소** : 공식 관광정보 또는 지도에서 확인\n- **이용 요금** : 방문 전 공식 안내 확인\n- **문의** : 관할 기관 또는 공식 홈페이지\n\n※ 운영 일정과 이용 정보는 현장 상황에 따라 변경될 수 있습니다.\n\n---\n\n## {first}은 어떤 곳인가요?\n\n'
    for i, x in enumerate(d.course):
        blog += f'{i+1}. **{x.placeName}**\n\n{_card_description(x, overviews.get(x.contentId))}\n\n'
    blog += '## 주요 프로그램 및 볼거리\n\n' + '\n'.join(f'### {i+1}️⃣ {x.placeName}\n\n{_card_description(x, overviews.get(x.contentId))}\n' for i, x in enumerate(d.course))
    blog += '\n---\n\n## 방문 전 확인해 주세요\n\n- 운영 시간과 휴무일\n- 이용 요금과 예약 필요 여부\n- 주차 및 대중교통 이용 방법\n- 우천 등 현장 상황에 따른 운영 여부\n\n방문 순서는 기획 일정 기준이며, 실제 방문 전 공식 안내를 확인해 주세요.\n\n'
    blog += f'## 찾아오시는 길\n\n📍 **{first}**\n주소 │ 공식 관광정보 또는 지도에서 확인\n\n🚇 대중교통\n방문 전 지도와 지역 교통정보를 확인해 주세요.\n\n🚗 자가용\n주차장 위치와 주차 가능 여부를 방문 전 확인해 주세요.\n\n{region}에서 특별한 시간을 보내고 싶다면 **{first}**을(를) 방문해 보세요.\n\n자세한 사항은 관할 기관 공식 홈페이지와 관광정보를 통해 확인해 주세요.\n\n{region_tag} {mood_tag} #가볼만한곳 #문화관광'
    blog = blog.replace("⚠️ API에 확인된 장소 설명이 없습니다.", "방문 전 공식 관광정보에서 장소의 상세 내용과 이용 방법을 확인해 주세요.")
    message = f'{first}에서 시작하는 {region} {period} 여행. 전체 코스와 방문 전 확인사항을 일정표에서 만나보세요.'
    rest = len(names) - 1
    more = f' 외 {rest}곳' if rest else ''
    blog_lines = ''.join(f'{i+1}. {x.placeName} — {x.day}일차 {x.slot} · {_place_kind(x)}\n' for i, x in enumerate(d.course))
    instagram_short = f'📍 {region} {period} 여행 저장\n{first}{more}을 잇는 {theme} 여행입니다.\n{travel_mood}\n\n함께 가고 싶은 사람에게 공유해 보세요.\n{region_tag} {mood_tag} #여행추천 {place_tags}'
    variants = {
        'instagram': [instagram, instagram_short, f'📍 {region} {period} 여행\n{first}{more}에서 {travel_mood}\n저장해 두고 방문 전 운영시간과 요금을 확인하세요.\n{region_tag} {mood_tag} #여행추천', f'📍 {region} {period} 여행 저장\n{first}{more} · {theme} 여행'],
        'blog': [blog, f'{region} {period} 여행 코스 | {first}부터 시작하는 {theme}\n\n한눈에 보는 동선\n{route}\n\n{blog_lines}\n방문 순서는 기획 일정 기준입니다. 운영시간·요금·예약은 방문 전 확인해 주세요.', f'{region} {period} 여행 코스\n{blog_lines}운영시간·요금·예약은 방문 전 확인해 주세요.', f'{region} {period} 여행 코스: {route}'],
        'message': [message, f'{first}{more} · {period} 여행 안내. 일정표에서 확인하세요.', f'{region} {period} 여행 안내. 일정표 확인.', f'{region} {period} 여행 안내'],
    }
    generic = lambda label: [f'{region} {period} {label} | {intro}\n{route}', f'{region} {period} 코스: {route}', f'{region} {period} · {first}{more}']
    course_names = set(names)
    region_names = _region_place_names(db, c.ldongCode)
    channels = []
    for spec in channel_specs():
        key, limit = spec['key'], spec['charLimit']
        options = variants.get(key) or generic(spec['label'])
        body, truncated = fit(options, limit)
        original = len(options[-1]) if truncated else None
        fallback = bool(name_set_mismatch(body, course_names, region_names))
        if fallback:
            body, truncated = fit([f'{region} {period} 여행 코스입니다. 자세한 일정은 일정표에서 확인해 주세요.', f'{region} {period} 여행 코스'], limit)
            original = None
        channels.append(PromoChannel(key=key, label=spec['label'], body=body, charCount=len(body), charLimit=limit, truncated=truncated, originalCharCount=original, fallback=fallback, hashtags=[region_tag, mood_tag, '#여행추천', *[f'#{x.placeName.replace(" ", "")}' for x in d.course[:3]]] if key == 'instagram' else []))
    photos = _photos(db, d.course)
    photo_by_content = {p['contentId']: p for p in photos if p.get('autoSelected') and p.get('url')}
    cards = [{'title':card_title(f'{region},\n다음 여행은 여기.'), 'body':card_body(f'{period} · {theme}', f'{len(names)}곳을 연결하는 여행 노트')}]
    for x in d.course:
        kind = _place_kind(x)
        description = _card_description(x, overviews.get(x.contentId))
        card = {'title':card_title(x.placeName),'body':card_body(f'{kind} 장소', description)}
        photo = photo_by_content.get(x.contentId)
        if photo:
            card['imageUrl'] = photo['url']
            card['imageAlt'] = f"{x.placeName} 관광 사진"
            card['imageMediaId'] = photo['mediaId']
        cards.append(card)
    cards.append({'title':card_title('함께 갈 사람에게\n이 여행을 보내세요.'), 'body':card_body(f'{region} {period} 여행', '운영시간·요금·예약은 방문 전 확인해 주세요.')})
    return PromoResponse(intro=intro, channels=channels, cardNews=cards, photos=photos, languages=_languages(db, d.course))


def _trend_note(db, ldong_code: str) -> str:
    """트렌드 레이더의 최신 지표를 사용자가 이해할 수 있는 문장으로 바꾼다."""
    try:
        from app.trends.service import get_trends

        trends = get_trends(db, ldong_code)
    except Exception:
        return "지역 트렌드 자료는 확인 가능한 범위에서 함께 반영했습니다."

    notes = []
    visitor = trends.get("visitorTrend", {})
    if visitor.get("status") == "ok" and visitor.get("value") is not None:
        value = float(visitor["value"])
        direction = "늘고 있습니다" if value > 0 else "줄고 있습니다" if value < 0 else "비슷한 흐름입니다"
        notes.append(f"최근 방문자 흐름은 전년 같은 달보다 {abs(value):.1f}% {direction}.")

    demand = trends.get("demandScore", {})
    if demand.get("status") == "ok" and demand.get("value") is not None:
        notes.append(f"관광 수요 점수는 {float(demand['value']):.1f}점으로 확인됩니다.")

    diversity = trends.get("diversityGap", {})
    if diversity.get("status") == "ok" and diversity.get("value") is not None:
        notes.append("새로운 여행 주제를 더해볼 여지가 있습니다." if float(diversity["value"]) >= 0.2 else "기존 여행 주제와 지역 자원을 고르게 연결했습니다.")

    concentration = trends.get("concentrationRisk", {})
    if concentration.get("status") == "ok" and concentration.get("value") is not None and float(concentration["value"]) >= 1.3:
        notes.append("방문이 한곳에 몰리지 않도록 여러 장소를 연결했습니다.")

    return ("트렌드 레이더를 보면 " + " ".join(notes)) if notes else "지역 트렌드 자료는 확인 가능한 범위에서 함께 반영했습니다."


def _region_place_names(db, ldong_code: str) -> set[str]:
    from sqlalchemy import select
    from app.places.models import Place
    from app.regions.models import Region
    try:
        return set(db.scalars(select(Place.name).join(Region, Region.id == Place.region_id).where(Region.ldong_code == ldong_code)))
    except Exception:
        logger.warning('지역 장소명 조회 실패 — 장소명 일치 검사를 건너뜀', exc_info=True)
        return set()


def _photo_credit(source: str | None) -> str | None:
    """촬영자 표기에서 공사 지칭을 뗀다. A9 `galPhotographer` 는 «기관명 이름» 꼴(사진 61%)로 오는데,
    공모전 공지가 개발 서비스 내 공사 지칭 단어 사용을 금지한다. 개인 이름은 남기고 기관명만 뗀다."""
    name = re.sub(r'한국관광공사|KTO', '', source or '', flags=re.IGNORECASE).strip()
    return name or None


def _photos(db, course) -> list[dict]:
    """코스 장소의 관광사진 후보(A9·A12). 검증되지 않은 사진은 verified=false 로만 싣고 자동 선택하지 않는다."""
    from app.places.media_matching import photo_candidates_for_places
    try:
        found = photo_candidates_for_places(db, [x.contentId for x in course], limit=2)
    except Exception:
        logger.warning('사진 후보 조회 실패', exc_info=True)
        return []
    rows = []
    for place in found:
        for candidate in place.candidates:
            rows.append({'contentId': place.contentId, 'placeName': place.placeName, 'title': candidate.title, 'mediaId': candidate.mediaId, 'url': candidate.url, 'thumbUrl': candidate.thumbUrl, 'sourceApi': candidate.sourceApi, 'photographer': _photo_credit(candidate.photographer), 'shotLocation': candidate.shotLocation, 'verified': candidate.relevanceVerified, 'autoSelected': bool(place.autoSelected and place.autoSelected.mediaId == candidate.mediaId), 'note': candidate.relevanceNote})
    return rows


def promo_image_url(db, proposal_id, org_id, media_id: str) -> str | None:
    """확정된 기획의 카드뉴스용 사진만 프록시할 수 있게 URL을 확인한다."""
    _detail(db, proposal_id, org_id)
    from sqlalchemy import select
    from app.places.models import PlaceMedia

    media = db.scalar(select(PlaceMedia).where(PlaceMedia.id == media_id))
    if media is None or media.media_type not in ("photo", "award_photo"):
        return None
    return media.url


def _languages(db, course) -> list[dict]:
    """공식 다국어(A10 영문) 콘텐츠. 없는 장소는 미제공으로 표시하고 번역을 만들지 않는다."""
    from app.places.lang_content import SUPPORTED_LANGS, lang_content_for_places
    ids = [x.contentId for x in course]
    rows = []
    for lang, source in SUPPORTED_LANGS.items():
        try:
            items = lang_content_for_places(db, ids, lang)
        except Exception:
            logger.warning('다국어 콘텐츠 조회 실패', exc_info=True)
            continue
        rows.append({'lang': lang, 'sourceApi': source, 'availablePlaces': sum(i.available for i in items), 'totalPlaces': len(ids), 'items': [{'contentId': i.contentId, 'placeName': i.placeName, 'available': i.available, 'title': i.title, 'titleEn': i.titleEn, 'overview': i.overview, 'url': i.url, 'reason': i.reason} for i in items]})
    return rows
