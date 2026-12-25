from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).parents[3] / ".env", extra="ignore"
    )

    openai_api_key: SecretStr = SecretStr("")
    openai_model: str = "gpt-6-luna"

    postgres_host: str = "localhost"
    postgres_port: int = 5433
    postgres_password: SecretStr = SecretStr("")


settings = Settings()
