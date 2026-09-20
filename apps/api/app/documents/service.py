import logging
import re
from collections import defaultdict
from app.proposals import service as proposals
from .promo import card_body, card_title, channel_specs, fit, name_set_mismatch
from .schema import DocumentResponse, DocumentValidation, DocumentSection, DocumentBullet, ItineraryResponse, ItineraryDay, ItineraryItem, PromoResponse, PromoChannel

logger = logging.getLogger(__name__)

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
    schedule = [DocumentBullet(text=f"{x.day}일차 {x.slot} · {x.placeName} ({_place_kind(x)})", sub=[f"공식 출처: {x.evidence.sourceApi}", *( [x.evidence.reason] if x.evidence.reason else [] )]) for x in d.course]
    evidence_by_place = [DocumentBullet(text=f"{x.placeName} · {_place_kind(x)}", sub=[f"출처: {x.evidence.sourceApi} · {x.evidence.fetchedAt.strftime('%Y-%m-%d')} 조회 · 콘텐츠 #{x.contentId}", *( [x.evidence.reason] if x.evidence.reason else [] )]) for x in d.course]
    common = [DocumentSection(heading="상품 개요", bullets=[DocumentBullet(text=d.title), DocumentBullet(text=f"대상 지역: {c.regionLabel} · 대상: {c.audience or '일반 관광객'}")]), DocumentSection(heading="코스 구성", bullets=schedule), DocumentSection(heading="장소별 관광 근거", bullets=evidence_by_place), DocumentSection(heading="데이터 근거", bullets=[DocumentBullet(text=f"공식 관광 API 출처가 있는 장소 {len(places)}곳을 기준으로 구성")])]
    if kind == "full":
        sections = [DocumentSection(heading="추진 배경", bullets=[DocumentBullet(text="지역 관광자원을 연결한 행정 검토용 운영 기획서 초안입니다."), DocumentBullet(text="정량 성과와 예산은 담당자 검토 후 기입합니다.")]), DocumentSection(heading="사업 목적", bullets=[DocumentBullet(text=f"{c.regionLabel} 관광자원을 활용한 {c.audience or '관광객'} 대상 체류 프로그램 구성")]), *common, DocumentSection(heading="운영 개요", bullets=[DocumentBullet(text=f"운영 기간: {c.days}일 일정 / {c.nights}박"), DocumentBullet(text="운영 회차·권장 인원·집합 및 해산 장소: 담당자 기입란"), DocumentBullet(text="계절·요일 유의사항 및 우천 시 대안: 현장 확인 후 기입")]), DocumentSection(heading="행정 검토 사항", bullets=[DocumentBullet(text="협력 기관·안전 관리·교통 수단·예산 편성은 별도 결재 자료로 확인")]), DocumentSection(heading="리스크 및 확인 사항", bullets=[DocumentBullet(text="운영시간·요금·예약 가능 여부는 확정 전 재확인 필요")])]
    elif kind == "summary":
        sections = [DocumentSection(heading="보고 요지", bullets=[DocumentBullet(text=d.title), DocumentBullet(text=f"{c.regionLabel} {c.days}일 관광상품")]), DocumentSection(heading="추진 필요성", bullets=[DocumentBullet(text="확정된 관광 데이터 근거를 활용한 관광상품 검토")]), common[3], DocumentSection(heading="결정 요청", bullets=[DocumentBullet(text="운영 조건 확인 후 담당자 검토 및 추진 여부 결정")])]
    else:
        sections = [DocumentSection(heading="추진 개요", bullets=[DocumentBullet(text=d.title)]), DocumentSection(heading="주요 내용", bullets=[DocumentBullet(text=f"대상 지역: {c.regionLabel}"), DocumentBullet(text=f"여행 기간: {c.days}일 / {c.nights}박")]), common[1], DocumentSection(heading="검토 사항", bullets=[DocumentBullet(text="담당자 입력값과 현장 운영조건을 분리하여 확인")])]
    custom = _template_sections(outline, d)
    sections = custom or sections
    return DocumentResponse(type=kind, sections=sections, unverified=["운영시간", "요금", "예약 가능 여부"], validation=_validate(kind, sections, custom=bool(custom)))


# F-G1 full 필수 7개 목차 → 이 문서에서 그 목차를 담는 섹션 제목(하나라도 있으면 충족)
_REQUIRED_FULL = {"상품명": {"상품 개요"}, "배경": {"추진 배경"}, "대상": {"상품 개요", "사업 목적"}, "운영 개요": {"운영 개요"}, "일정": {"코스 구성"}, "근거": {"장소별 관광 근거", "데이터 근거"}, "리스크": {"리스크 및 확인 사항"}}


def _validate(kind, sections, *, custom: bool) -> DocumentValidation:
    """문서 규격 검사(F-G1). 사용자 양식(outline)을 쓴 문서는 목차가 사용자 것이라 누락 검사를 건너뛴다."""
    from app.config import settings
    headings = {x.heading for x in sections}
    text = ''.join(x.heading + ''.join(b.text + ''.join(b.sub) for b in x.bullets) for x in sections)
    result = DocumentValidation(charCount=len(text))
    if kind == 'full' and not custom:
        result.missingSections = [label for label, names in _REQUIRED_FULL.items() if not names & headings]
    if kind == 'summary':
        result.charLimit = settings.SUMMARY_MAX_CHARS
        result.exceedsLimit = len(text) > settings.SUMMARY_MAX_CHARS
    if kind == 'report':
        # 섹션(□) > 항목(○) > 하위(-) 순서. 항목이 없는 섹션, 하위 줄에 □/○ 표식이 섞인 경우를 위반으로 본다
        violations = []
        for section in sections:
            if not section.bullets:
                violations.append(f'{section.heading}: 하위 항목(○) 없음')
            for bullet in section.bullets:
                if bullet.text.lstrip().startswith('□') or any(sub.lstrip().startswith(('□', '○')) for sub in bullet.sub):
                    violations.append(f'{section.heading}: 계층 표식 순서 위반')
        result.hierarchyViolations = violations
        result.hierarchyOk = not violations
    return result

def itinerary(db, proposal_id, org_id):
    d = _detail(db, proposal_id, org_id); grouped = defaultdict(list)
    for x in d.course:
        kind = _place_kind(x)
        grouped[x.day].append(ItineraryItem(slot=x.slot, placeName=x.placeName, kind=kind, note=x.evidence.reason or f"{_place_kind(x)} · {x.evidence.sourceApi} 근거", unverified=x.unverified))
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
    """주소·분류 코드·점수는 빼고 카드뉴스에 쓸 장소 설명만 만든다."""
    if overview:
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
            return " ".join(meaningful[:2])

    name = item.placeName
    kind = _place_kind(item)
    if "해수욕장" in name or "해변" in name:
        return "해변 풍경을 감상하며 산책과 휴식을 즐길 수 있는 해변 관광지입니다."
    if "테마거리" in name:
        return "거리의 분위기와 주변 볼거리를 걸으며 둘러볼 수 있는 관광지입니다."
    if "공원" in name:
        return "주변 풍경을 감상하며 산책과 휴식을 즐길 수 있는 공원입니다."
    if "마켓" in name or "시장" in name:
        return "지역 먹거리와 상점을 둘러보며 여행을 즐길 수 있는 공간입니다."
    if "활어" in name or "횟" in name:
        return "활어와 해산물 메뉴를 즐길 수 있는 음식점입니다."
    if any(word in name.lower() for word in ("요가", "스포츠", "체험", "움직임")):
        return "몸을 움직이며 직접 체험하고 즐길 수 있는 공간입니다."
    return {
        "식사": "여행 중 식사와 휴식을 즐길 수 있는 음식점입니다.",
        "카페·휴식": "여행 중 잠시 쉬며 음료와 간단한 메뉴를 즐길 수 있는 곳입니다.",
        "숙박": "하루 일정을 마친 뒤 머물기 좋은 숙박 장소입니다.",
        "체험": "여행 중 직접 체험하고 즐길 수 있는 장소입니다.",
    }.get(kind, "여행 동선에서 둘러보기 좋은 관광 장소입니다.")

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
    intro = f'{region}, {period}의 여행을 한 편의 이야기로. {theme}을 주제로 {len(names)}곳을 연결했습니다.'
    first = names[0]
    instagram = f'{region}에서 보내는 {period}, 이렇게 저장해 두세요.\n\n'
    instagram += '\n'.join(f'{i+1:02d}  {x.placeName} | {_place_kind(x)}' for i, x in enumerate(d.course))
    instagram += f'\n\n{theme}을 좋아하는 분에게 제안하는 여행.\n함께 가고 싶은 사람에게 이 코스를 공유해 보세요.\n\n운영시간·요금·예약 여부는 방문 전 확인해 주세요.'
    blog = f'{region} {period} 여행 코스 | {first}부터 시작하는 {theme}\n\n'
    blog += f'{region} 여행을 준비하고 있다면, {period} 동안 이어지는 이 코스를 살펴보세요. {c.audience or "지역을 여행하는 분"}을 대상으로 관광과 체류의 순서를 구성했습니다.\n\n한눈에 보는 동선\n{route}\n\n'
    for i, x in enumerate(d.course):
        blog += f'{i+1}. {x.placeName} — {x.day}일차 {x.slot} · {_place_kind(x)}\n'
        blog += (x.evidence.reason or '선택한 일정에 포함된 장소입니다. 구체적인 체험 내용은 공식 관광정보에서 확인해 주세요.') + '\n'
        if x.evidence.sourceApi:
            blog += f'정보 출처: {x.evidence.sourceApi}\n'
        if x.unverified:
            blog += '방문 전 확인: ' + ' · '.join(x.unverified) + '\n'
        blog += '\n'
    blog += '여행을 준비하며\n방문 순서는 기획 일정 기준입니다. 실제 이동 경로와 소요시간을 확인하고, 휴무일·요금·예약 가능 여부에 맞춰 조정하세요. 마음에 드는 장소를 저장해 나만의 여행을 준비해 보세요.'
    press = f'{region} {period} 관광상품 기획안\n\n{first}을 포함한 {len(names)}곳을 연결하는 관광상품 초안입니다. {theme}을 주제로 {c.audience or "관광객"}을 위한 방문 일정을 제안합니다.\n\n주요 동선: {route}\n\n실제 운영 일정, 참가 인원, 비용 및 모집 방법은 담당자 검토 후 확정합니다.'
    message = f'{first}에서 시작하는 {region} {period} 여행. 전체 코스와 방문 전 확인사항을 일정표에서 만나보세요.'
    rest = len(names) - 1
    more = f' 외 {rest}곳' if rest else ''
    blog_lines = ''.join(f'{i+1}. {x.placeName} — {x.day}일차 {x.slot} · {_place_kind(x)}\n' for i, x in enumerate(d.course))
    variants = {
        'instagram': [instagram, f'{region} {period} 코스\n{route}\n방문 전 운영시간·요금 확인', f'{region} {period}, {first}{more}을 잇는 코스. 운영시간은 방문 전 확인!', f'{region} {period} · {first}{more}'],
        'blog': [blog, f'{region} {period} 여행 코스 | {first}부터 시작하는 {theme}\n\n한눈에 보는 동선\n{route}\n\n{blog_lines}\n방문 순서는 기획 일정 기준입니다. 운영시간·요금·예약은 방문 전 확인해 주세요.', f'{region} {period} 여행 코스\n{blog_lines}운영시간·요금·예약은 방문 전 확인해 주세요.', f'{region} {period} 여행 코스: {route}'],
        'press': [press, f'{region} {period} 관광상품 기획안\n\n{first}{more}을 연결하는 관광상품 초안입니다.\n주요 동선: {route}\n운영 일정·비용은 담당자 검토 후 확정합니다.', f'{region} {period} 관광상품 기획안\n주요 동선: {route}', f'{region} {period} 관광상품 기획안: {first}{more}'],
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
        channels.append(PromoChannel(key=key, label=spec['label'], body=body, charCount=len(body), charLimit=limit, truncated=truncated, originalCharCount=original, fallback=fallback, hashtags=[f'#{region.replace(" ", "")}', f'#{period.replace(" ", "")}', '#국내여행', '#여행코스'] if key == 'instagram' else []))
    overviews = _place_overviews(db, [x.contentId for x in d.course])
    cards = [{'title':card_title(f'{region},\n다음 여행은 여기.'), 'body':card_body(f'{period} · {theme}', f'{len(names)}곳을 연결하는 여행 노트')}]
    for x in d.course:
        kind = _place_kind(x)
        description = _card_description(x, overviews.get(x.contentId))
        cards.append({'title':card_title(x.placeName),'body':card_body(f'{kind} 장소', description)})
    cards.append({'title':card_title('함께 갈 사람에게\n이 여행을 보내세요.'), 'body':card_body(f'{region} {period} 여행', '운영시간·요금·예약은 방문 전 확인해 주세요.')})
    return PromoResponse(intro=intro, channels=channels, cardNews=cards, photos=_photos(db, d.course), languages=_languages(db, d.course))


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
            rows.append({'contentId': place.contentId, 'placeName': place.placeName, 'title': candidate.title, 'url': candidate.url, 'thumbUrl': candidate.thumbUrl, 'sourceApi': candidate.sourceApi, 'photographer': _photo_credit(candidate.photographer), 'shotLocation': candidate.shotLocation, 'verified': candidate.relevanceVerified, 'autoSelected': bool(place.autoSelected and place.autoSelected.mediaId == candidate.mediaId), 'note': candidate.relevanceNote})
    return rows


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
