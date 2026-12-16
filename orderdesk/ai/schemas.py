"""The shapes Claude must answer in. Plain types only: the app validates values itself."""

from typing import Literal

from pydantic import BaseModel

Confidence = Literal["high", "medium", "low"]


class MatchResult(BaseModel):
    decision: Literal["existing_order", "new_enquiry", "not_an_order", "unsure"]
    order_id: str | None
    customer_id: str | None
    confidence: Confidence
    reason: str


class FieldFinding(BaseModel):
    item_no: int | None  # an existing item on the order, or None
    new_item_ref: int | None  # points at a NewItem.ref when the finding is about a new item
    field: Literal["product", "width_mm", "depth_mm", "height_mm", "paint_colour", "stone_top", "basin", "taps", "waste", "handles"]
    value: str
    quote: str  # copied exactly from the message
    confidence: Confidence
    change_of_mind: bool  # the customer is changing something they said before


class NewItem(BaseModel):
    ref: int
    product: str
    quote: str


class Contact(BaseModel):
    name: str | None
    email: str | None
    phone: str | None
    instagram: str | None
    postcode: str | None


class ExtractResult(BaseModel):
    summary: str
    findings: list[FieldFinding]
    new_items: list[NewItem]
    customer_questions: list[str]
    urgent: bool
    urgent_reason: str | None
    contact: Contact | None


class DraftResult(BaseModel):
    body: str


class AskAnswer(BaseModel):
    answer: str
    message_ids: list[str]
    found_in_data: bool
