from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


class SignupRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=30)
    password: str = Field(..., min_length=8, max_length=100)

    @field_validator("username")
    @classmethod
    def strip_username(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("아이디(닉네임)는 공백 제외 2자 이상이어야 합니다.")
        return cleaned


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=30)
    password: str = Field(..., min_length=4, max_length=100)

    @field_validator("username")
    @classmethod
    def strip_username(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("아이디(닉네임)는 공백 제외 2자 이상이어야 합니다.")
        return cleaned


class NicknameUpdateRequest(BaseModel):
    nickname: str = Field(..., min_length=1, max_length=30)

    @field_validator("nickname")
    @classmethod
    def strip_nickname(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("닉네임은 공백만 입력할 수 없습니다.")
        return cleaned


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    nickname: str


class UserMeResponse(BaseModel):
    id: int
    username: str
    nickname: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)