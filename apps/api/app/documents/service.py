import asyncio
import logging
import re
import textwrap
from html import unescape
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
    theme = _human_evidence_reason(item.evidence.reason)
    theme_text = f"공식 관광정보에서 {theme.split(':', 1)[-1].strip()} 관련 장소로 확인됩니다. " if theme else ""
    role = {"음식점": "식사와 휴식", "숙박": "숙박"}.get(item.category, "관광과 체험")
    return f"{theme_text}{item.day}일차 {item.slot}에 {role} 일정으로 포함한 장소입니다."


def place_description(db, proposal_id, org_id, item_id):
    detail = _detail(db, proposal_id, org_id)
    item = next((x for x in detail.course if str(x.id) == item_id), None)
    if item is None:
        from app.shared.exceptions import AppError
        raise AppError("코스에서 장소를 찾을 수 없습니다.", status_code=404, code="NOT_FOUND")
    overview = _place_overviews(db, [item.contentId]).get(item.contentId)
    has_intro = bool(overview) and not isinstance(overview, _PlaceFact)
    original = re.sub(r"<br\s*/?>|</p>", "\n", unescape(overview or "") if has_intro else "", flags=re.I)
    original = re.sub(r"<[^>]+>", "", original).strip()
    return {
        "description": _card_description(item, overview),
        "reason": _selection_reason(item, overview),
        "source": "공공 관광데이터 · 장소 상세 소개" if has_intro else ("공공 관광데이터 · 장소 기본 정보(주소·종류)" if overview else "상세 소개 자료 없음"),
        "basis": f"{item.placeName}의 공식 소개문에 적힌 내용을 근거로, 카드뉴스와 동일한 장소 설명을 작성했습니다." if has_intro else "공식 상세 소개가 없어 확인된 주소와 종류만 표시했습니다. 메뉴·체험 내용은 확인하지 못했습니다.",
        "original": original,
    }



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
    schedule = [DocumentBullet(text=f"{x.day}일차 {x.slot} · {x.placeName} ({_place_kind(x)})", sub=[f"장소 설명: {_card_description(x, overviews.get(x.contentId))}", _selection_reason(x, overviews.get(x.contentId)), f"공공 관광데이터를 {x.evidence.fetchedAt.year}년 {x.evidence.fetchedAt.month}월 {x.evidence.fetchedAt.day}일에 조회했습니다."]) for x in d.course]
    evidence_by_place = [DocumentBullet(text=f"{x.placeName} · {_place_kind(x)}", sub=[f"장소 설명: {_card_description(x, overviews.get(x.contentId))}", _selection_reason(x, overviews.get(x.contentId)), f"공공 관광데이터를 {x.evidence.fetchedAt.year}년 {x.evidence.fetchedAt.month}월 {x.evidence.fetchedAt.day}일에 조회했습니다."]) for x in d.course]
    common = [DocumentSection(heading="상품 개요", bullets=[DocumentBullet(text=d.title), DocumentBullet(text=f"대상 지역: {c.regionLabel} · 대상: {c.audience or '일반 관광객'}")]), DocumentSection(heading="코스 구성", bullets=schedule), DocumentSection(heading="장소별 관광 근거", bullets=evidence_by_place), DocumentSection(heading="데이터 근거", bullets=[DocumentBullet(text=f"공공 관광데이터 출처가 있는 장소 {len(places)}곳을 기준으로 구성")])]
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

class _PlaceFact(str):
    """소개문이 없는 장소를 주소·종류로만 설명한 문장 — 소개문과 구분하려고 별도 타입으로 둔다."""


_KIND_LABEL = {"음식": "음식점", "음식점": "음식점", "숙박": "숙박 시설", "체험": "체험 장소"}


def _place_fact(category: str | None, addr: str | None) -> str:
    kind = _KIND_LABEL.get(category or "", category or "장소")
    return f"{addr}에 위치한 {kind}입니다." if addr else f"{kind}입니다."


def _place_facts(db, content_ids: list[str]) -> dict[str, str]:
    """공공API에 소개문이 없는 장소는 DB 의 주소·종류만으로 문장을 만든다(추측 없음)."""
    if not content_ids:
        return {}
    try:
        from sqlalchemy import select
        from app.places.models import Place

        rows = db.execute(
            select(Place.content_id, Place.category, Place.addr1).where(Place.content_id.in_(content_ids))
        ).all()
    except Exception:
        return {}
    return {cid: _PlaceFact(_place_fact(category, addr)) for cid, category, addr in rows}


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
                PlaceChunk.source_api == "A1:detailCommon2",
                PlaceChunk.lang == "ko",
                PlaceChunk.deleted_at.is_(None),
            )
            .order_by(PlaceChunk.content_id, PlaceChunk.chunk_index)
        ).all()
    except Exception:
        return {}

    missing = set(content_ids) - {row[0] for row in rows}
    if missing:
        from app.places.models import Place
        from app.rag.collect_chunks import collect_overview_chunk_of_place
        from app.shared.fetch_log import DbQuotaTracker
        from app.shared.tour_api import TourApiClient

        async def collect_missing():
            client = TourApiClient(quota=DbQuotaTracker(db))
            try:
                for place in db.scalars(select(Place).where(Place.content_id.in_(missing))).all():
                    await collect_overview_chunk_of_place(client, db, place)
            finally:
                await client.aclose()

        asyncio.run(collect_missing())
        rows = db.execute(
            select(PlaceChunk.content_id, PlaceChunk.content)
            .where(
                PlaceChunk.content_id.in_(content_ids),
                PlaceChunk.chunk_type == "overview",
                PlaceChunk.source_api == "A1:detailCommon2",
                PlaceChunk.lang == "ko",
                PlaceChunk.deleted_at.is_(None),
            )
            .order_by(PlaceChunk.content_id, PlaceChunk.chunk_index)
        ).all()

    grouped: dict[str, list[str]] = defaultdict(list)
    for content_id, content in rows:
        if content:
            grouped[content_id].append(" ".join(str(content).split()))
    overviews = {content_id: " ".join(parts) for content_id, parts in grouped.items()}
    return {**_place_facts(db, [c for c in content_ids if c not in overviews]), **overviews}


def _card_description(item, overview: str | None) -> str:
    """API 원문의 장소 유형과 주요 활동을 추려 2~3줄로 표시한다."""
    missing = "⚠️ API에 확인된 장소 설명이 없습니다."
    if not overview:
        return missing
    if isinstance(overview, _PlaceFact):
        return str(overview)
    text = re.sub(r"<br\s*/?>|</p>", "\n", unescape(overview), flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    sentences = []
    for part in re.split(r"(?<=[.!?])\s+|\n+", text):
        part = " ".join(part.split()).strip()
        if not part or part in {item.placeName, "관광지", "음식점", "숙박"}:
            continue
        if re.match(r"^(?:관광\s*분류|분류|주소|문의|전화|이용시간|운영시간|이용요금)\s*[:：]", part):
            continue
        if re.fullmatch(r"[A-Z]{1,4}(?:\s+[A-Z0-9]{2,})+", part):
            continue
        if part not in sentences:
            sentences.append(part)
    if not sentences:
        return missing
    identity = re.compile(r"공간|시설|음식점|식당|카페|박물관|미술관|사찰|공원|시장|숙소|숙박|해변|유적|교육|전시관|곳이다|곳입니다")
    activity = re.compile(r"전시|체험|산책|관람|판매|메뉴|요리|맛볼|배울|즐길|배우|둘러|제공|운영")
    food = re.compile(r"대표\s*메뉴|전문|버거|정식|생선회|횟집|국수|푸딩|케이크|디저트|라떼|빵|구이|찌개|고기|해산물")
    experience = re.compile(r"체험|서바이벌|만들기|배우|배울|전시|서핑|패들보드|산책|버스킹|F&B|객실|스카이라운지")

    def score(sentence):
        concrete = food if item.category == "음식점" else experience
        return (
            -len(concrete.findall(sentence)),
            0 if identity.search(sentence) else 1,
            0 if activity.search(sentence) else 1,
        )

    ranked = sorted(enumerate(sentences), key=lambda pair: (*score(pair[1]), pair[0]))
    first = ranked[0]
    rest = ranked[1:]
    selected = [first[1]]
    if len(selected[0]) > 147:
        head = selected[0][:146].rsplit(" ", 1)[0]
        selected = [head + "…"]
    else:
        for _, sentence in rest:
            if len(" ".join(selected + [sentence])) <= 147:
                selected.append(sentence)
            if len(selected) == 3:
                break
    summary = " ".join(selected)
    width = max(1, (len(summary) + 2) // 3)
    lines = textwrap.wrap(summary, width=width, break_long_words=False, break_on_hyphens=False)
    while len(lines) > 3:
        width += 1
        lines = textwrap.wrap(summary, width=width, break_long_words=False, break_on_hyphens=False)
    return "\n".join(lines)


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
    # 자동 선택 판정이 아직 없는 사진도 출처와 URL이 있으면 카드에 사용한다.
    # 후보 순서는 관련성 판정/자동 선택 후보를 우선하고, 장소별 1장만 반영한다.
    photo_by_content = {}
    for photo in photos:
        # 일부 관광사진 API는 원본 URL 대신 썸네일 URL만 내려준다.
        # 출처 목록에 노출되는 유효한 mediaId가 있으면 썸네일이라도 카드에 연결한다.
        if not photo.get('mediaId') or not photo.get('sourceApi') or not (photo.get('url') or photo.get('thumbUrl')):
            continue
        content_id = photo['contentId']
        current = photo_by_content.get(content_id)
        if current is None or (photo.get('autoSelected') and not current.get('autoSelected')) or (photo.get('verified') and not current.get('verified')):
            photo_by_content[content_id] = photo
    cards = [{'title':card_title(f'{region},\n다음 여행은 여기.'), 'body':card_body(f'{period} · {theme}', f'{len(names)}곳을 연결하는 여행 노트')}]
    for x in d.course:
        kind = _place_kind(x)
        description = _card_description(x, overviews.get(x.contentId))
        card = {'title':card_title(x.placeName),'body':description}
        photo = photo_by_content.get(x.contentId)
        if photo:
            # 외부 원본 URL은 브라우저/CORS 상태에 따라 카드 미리보기에서 누락될 수 있다.
            # 확정된 mediaId를 같은 API의 프록시로 제공해 미리보기·내보내기 경로를 통일한다.
            card['imageUrl'] = f"/api/proposals/{proposal_id}/promo-image/{photo['mediaId']}"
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
    return media.url or media.thumb_url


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
