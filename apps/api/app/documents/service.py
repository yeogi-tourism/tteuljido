from collections import defaultdict
from app.proposals import service as proposals
from .schema import DocumentResponse, DocumentSection, DocumentBullet, ItineraryResponse, ItineraryDay, ItineraryItem, PromoResponse, PromoChannel

def _detail(db, proposal_id, org_id):
    return proposals.get_proposal(db, proposal_id, org_id)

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
    evidence_by_place = [DocumentBullet(text=f"{x.placeName} · {_place_kind(x)}", sub=[f"공식 출처: {x.evidence.sourceApi}", f"근거 ID: {x.evidence.evidenceId}", *( [x.evidence.reason] if x.evidence.reason else [] )]) for x in d.course]
    common = [DocumentSection(heading="상품 개요", bullets=[DocumentBullet(text=d.title), DocumentBullet(text=f"대상 지역: {c.regionLabel} · 대상: {c.audience or '일반 관광객'}")]), DocumentSection(heading="코스 구성", bullets=schedule), DocumentSection(heading="장소별 관광 근거", bullets=evidence_by_place), DocumentSection(heading="데이터 근거", bullets=[DocumentBullet(text=f"공식 관광 API 출처가 있는 장소 {len(places)}곳을 기준으로 구성")])]
    if kind == "full":
        sections = [DocumentSection(heading="추진 배경", bullets=[DocumentBullet(text="지역 관광자원을 연결한 행정 검토용 운영 기획서 초안입니다."), DocumentBullet(text="정량 성과와 예산은 담당자 검토 후 기입합니다.")]), DocumentSection(heading="사업 목적", bullets=[DocumentBullet(text=f"{c.regionLabel} 관광자원을 활용한 {c.audience or '관광객'} 대상 체류 프로그램 구성")]), *common, DocumentSection(heading="운영 개요", bullets=[DocumentBullet(text=f"운영 기간: {c.days}일 일정 / {c.nights}박"), DocumentBullet(text="운영 회차·권장 인원·집합 및 해산 장소: 담당자 기입란"), DocumentBullet(text="계절·요일 유의사항 및 우천 시 대안: 현장 확인 후 기입")]), DocumentSection(heading="행정 검토 사항", bullets=[DocumentBullet(text="협력 기관·안전 관리·교통 수단·예산 편성은 별도 결재 자료로 확인")]), DocumentSection(heading="리스크 및 확인 사항", bullets=[DocumentBullet(text="운영시간·요금·예약 가능 여부는 확정 전 재확인 필요")])]
    elif kind == "summary":
        sections = [DocumentSection(heading="보고 요지", bullets=[DocumentBullet(text=d.title), DocumentBullet(text=f"{c.regionLabel} {c.days}일 관광상품")]), DocumentSection(heading="추진 필요성", bullets=[DocumentBullet(text="확정된 관광 데이터 근거를 활용한 관광상품 검토")]), common[3], DocumentSection(heading="결정 요청", bullets=[DocumentBullet(text="운영 조건 확인 후 담당자 검토 및 추진 여부 결정")])]
    else:
        sections = [DocumentSection(heading="추진 개요", bullets=[DocumentBullet(text=d.title)]), DocumentSection(heading="주요 내용", bullets=[DocumentBullet(text=f"대상 지역: {c.regionLabel}"), DocumentBullet(text=f"여행 기간: {c.days}일 / {c.nights}박")]), common[1], DocumentSection(heading="검토 사항", bullets=[DocumentBullet(text="담당자 입력값과 현장 운영조건을 분리하여 확인")])]
    sections = _template_sections(outline, d) or sections
    return DocumentResponse(type=kind, sections=sections, unverified=["운영시간", "요금", "예약 가능 여부"])

def itinerary(db, proposal_id, org_id):
    d = _detail(db, proposal_id, org_id); grouped = defaultdict(list)
    for x in d.course:
        kind = _place_kind(x)
        grouped[x.day].append(ItineraryItem(slot=x.slot, placeName=x.placeName, kind=kind, note=x.evidence.reason or f"{_place_kind(x)} · {x.evidence.sourceApi} 근거", unverified=x.unverified))
    return ItineraryResponse(days=[ItineraryDay(day=day, items=items) for day, items in sorted(grouped.items())])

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
    channels = []
    for key, label, body, limit in [('instagram','인스타그램',instagram,2200),('blog','블로그',blog,10000),('press','보도자료',press,3000),('message','문자·알림톡',message,90)]:
        if key == 'message' and len(body) > limit:
            body = f'{first} · {period} 여행 안내. 상세 코스는 일정표에서 확인하세요.'
        # Never truncate place names or source evidence to force a length limit.
        channels.append(PromoChannel(key=key,label=label,body=body,charCount=len(body),charLimit=max(limit,len(body)),hashtags=[f'#{region.replace(" ", "")}',f'#{period.replace(" ", "")}', '#국내여행', '#여행코스'] if key == 'instagram' else []))
    cards = [{'title':f'{region},\n다음 여행은 여기.', 'body':f'{period} · {theme}\n{len(names)}곳을 연결하는 여행 노트'}]
    for x in d.course:
        reason = (x.evidence.reason or f'{x.day}일차 {x.slot}에 만나는 {_place_kind(x)} 구간').split('. ')[0].rstrip('.')
        if len(reason) > 110:
            reason = reason[:109] + '…'
        cards.append({'title':x.placeName,'body':f'DAY {x.day} · {x.slot} · {_place_kind(x)}\n{reason}'})
    cards.append({'title':'함께 갈 사람에게\n이 여행을 보내세요.', 'body':f'{region} {period} 여행\n운영시간·요금·예약은 방문 전 확인해 주세요.'})
    return PromoResponse(intro=intro,channels=channels,cardNews=cards)



