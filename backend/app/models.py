from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

Gender = Literal["male", "female", "other"]
Category = Literal["general", "obc", "sc", "st", "ews"]
Occupation = Literal["student", "farmer", "entrepreneur", "artisan", "street_vendor", "salaried", "unemployed", "other"]
Education = Literal["none", "below_class_9", "class_9_10", "class_11_12", "diploma", "undergraduate", "postgraduate"]


class Profile(BaseModel):
    """Every field is optional: an unanswered field makes a rule 'unknown', never 'failed'."""

    full_name: Optional[str] = Field(None, max_length=100)
    age: Optional[int] = Field(None, ge=0, le=120)
    gender: Optional[Gender] = None
    state: Optional[str] = Field(None, max_length=60)
    category: Optional[Category] = None
    annual_income: Optional[int] = Field(None, ge=0)
    occupation: Optional[Occupation] = None
    education_level: Optional[Education] = None
    marks_percent: Optional[float] = Field(None, ge=0, le=100)
    land_hectares: Optional[float] = Field(None, ge=0)
    is_minority: Optional[bool] = None
    is_disabled: Optional[bool] = None
    is_bpl: Optional[bool] = None
    owns_pucca_house: Optional[bool] = None
    has_bank_account: Optional[bool] = None
    has_lpg_connection: Optional[bool] = None
    is_income_tax_payer: Optional[bool] = None
    is_govt_employee: Optional[bool] = None
    secc_listed: Optional[bool] = None
    studied_govt_school: Optional[bool] = None
    district: Optional[str] = Field(None, max_length=60)


class Register(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=100)


class Login(BaseModel):
    email: str
    password: str = Field(max_length=72)


class Rule(BaseModel):
    """Either a single condition (field/op/value) or an OR group ('any')."""

    label: str
    field: Optional[str] = None
    op: Optional[Literal["eq", "ne", "in", "lte", "gte", "gt", "between"]] = None
    value: Any = None
    any: Optional[list["Rule"]] = None


class Scheme(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9-]+$")
    name: str
    ministry: str
    category: str
    description: str
    benefits: str
    rules: list[Rule]
    documents: list[str] = []
    steps: list[str] = []
    source_url: str = Field(pattern=r"^https://")
    notes: str = ""
    last_verified: Optional[str] = None
    level: Literal["central", "state"] = "central"
    state: str = Field("", max_length=60)  # state schemes apply only to residents
    deadline: str = Field("", max_length=60)
    active: bool = True


Language = Literal["English", "Tamil", "Hindi"]


class Turn(BaseModel):
    question: str = Field(max_length=500)
    answer: str = Field(max_length=4000)


class ChatIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    language: Language = "English"
    history: list[Turn] = Field(default_factory=list, max_length=3)


class TextIn(BaseModel):
    text: str = Field(min_length=10, max_length=1500)


class ConfirmIn(BaseModel):
    fields: dict[str, Any] = Field(default_factory=dict)


class LanguageIn(BaseModel):
    language: Language = "English"


class DraftIn(BaseModel):
    text: str = Field(min_length=100, max_length=15000)
    source_url: str = Field(pattern=r"^https://", max_length=500)
