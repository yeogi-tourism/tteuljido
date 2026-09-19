from typing import Literal
from pydantic import BaseModel, Field

DocumentType = Literal["full", "summary", "report"]

class DocumentBullet(BaseModel):
    text: str
    sub: list[str] = Field(default_factory=list)

class DocumentSection(BaseModel):
    heading: str
    bullets: list[DocumentBullet]

class DocumentValidation(BaseModel):
    """문서 규격 검사 결과 (F-G1). 문서는 규칙 기반으로 만들어지며 LLM을 쓰지 않는다."""

    missingSections: list[str] = Field(default_factory=list, description="full: 누락된 필수 목차")
    charCount: int = Field(default=0, description="본문 총 글자수")
    charLimit: int | None = Field(default=None, description="summary: 글자수 상한(1,200)")
    exceedsLimit: bool = False
    hierarchyOk: bool = True
    hierarchyViolations: list[str] = Field(default_factory=list, description="report: □→○→- 계층 위반")


class DocumentResponse(BaseModel):
    type: DocumentType
    sections: list[DocumentSection]
    unverified: list[str] = Field(default_factory=list)
    generatedFrom: str = "확정 상품 및 공식 관광 데이터"
    validation: DocumentValidation = Field(default_factory=DocumentValidation)

class ItineraryItem(BaseModel):
    slot: str
    placeName: str
    kind: str
    note: str | None = None
    unverified: list[str] = Field(default_factory=list)

class ItineraryDay(BaseModel):
    day: int
    items: list[ItineraryItem]

class ItineraryResponse(BaseModel):
    days: list[ItineraryDay]

class PromoChannel(BaseModel):
    key: str
    label: str
    body: str
    charCount: int
    charLimit: int
    hashtags: list[str] = Field(default_factory=list)
    truncated: bool = Field(default=False, description="상한을 넘어 절삭했는지")
    originalCharCount: int | None = Field(default=None, description="절삭 전 글자수(절삭했을 때만)")
    fallback: bool = Field(default=False, description="코스 밖 장소명이 발견돼 고정 문구로 대체했는지")

class PromoResponse(BaseModel):
    intro: str
    channels: list[PromoChannel]
    cardNews: list[dict[str, str]]
    photos: list[dict[str, object]] = Field(default_factory=list)
    languages: list[dict[str, object]] = Field(default_factory=list)

