from typing import Literal
from pydantic import BaseModel, Field

DocumentType = Literal["full", "summary", "report"]

class DocumentBullet(BaseModel):
    text: str
    sub: list[str] = Field(default_factory=list)

class DocumentSection(BaseModel):
    heading: str
    bullets: list[DocumentBullet]

class DocumentResponse(BaseModel):
    type: DocumentType
    sections: list[DocumentSection]
    unverified: list[str] = Field(default_factory=list)
    generatedFrom: str = "확정 상품 및 공식 관광 데이터"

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

class PromoResponse(BaseModel):
    intro: str
    channels: list[PromoChannel]
    cardNews: list[dict[str, str]]
    photos: list[dict[str, object]] = Field(default_factory=list)
    languages: list[dict[str, object]] = Field(default_factory=list)

