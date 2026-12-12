# .env 파일에 적어둔 DB 주소나 비밀번호 키 같은 민감한 설정값들을 파이썬에서 안전하게 편하게 불러올 수 있게 관리해주는 설정 파일

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Concert Life Archive"
    DATABASE_URL: str
    SECRET_KEY: str = "change-this-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24시간

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()