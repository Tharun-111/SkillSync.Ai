from pydantic import BaseModel, Field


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
