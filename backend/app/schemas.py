from typing import Annotated, Literal

from pydantic import BaseModel, Field, HttpUrl, StringConstraints, field_validator


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    password: str = Field(min_length=6, max_length=128)


class LoginIn(BaseModel):
    email: str
    password: str


class ProfileIn(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    uni: str | None = Field(None, max_length=200)
    year: str | None = Field(None, max_length=10)
    loc: str | None = Field(None, max_length=200)
    bio: str | None = Field(None, max_length=1000)


class EvidenceIn(BaseModel):
    type: str = Field(pattern="^(GitHub|Project|Certificate)$")
    title: str = Field(min_length=1, max_length=300)


class TargetIn(BaseModel):
    role: str


class SubmitIn(BaseModel):
    repo_url: str = Field(min_length=1, max_length=300)
    notes: str = Field("", max_length=2000)


class AutoIn(BaseModel):
    on: bool | None = None
    min: int | None = Field(None, ge=70, le=100)
    cap: int | None = Field(None, ge=1, le=20)


class ApplyIn(BaseModel):
    job_id: str

OpportunityStage = Literal["Saved", "Applied", "Interviewing", "Offer", "Closed"]
OpportunityName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]


class OpportunityIn(BaseModel):
    title: OpportunityName
    company: OpportunityName
    posting_url: HttpUrl
    stage: OpportunityStage = "Saved"

    @field_validator("posting_url")
    @classmethod
    def clean_posting_url(cls, url: HttpUrl) -> HttpUrl:
        if url.username or url.password:
            raise ValueError("Use a public posting link without login credentials")
        canonical = str(url).split("#", 1)[0]
        if len(canonical) > 500:
            raise ValueError("Use a posting link of at most 500 characters")
        return HttpUrl(canonical)


class OpportunityOut(OpportunityIn):
    id: int
