from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).parents[3] / ".env", extra="ignore"
    )

    chat_model: str = "zai-org/GLM-5.3-Flash"
    openai_api_key: SecretStr = SecretStr("")
    together_api_key: SecretStr = SecretStr("")
    together_base_url: str = "https://api.together.ai/v1"

    rustfs_url: str = "http://localhost:9002"
    rustfs_secret_key: SecretStr = SecretStr("")

    qdrant_url: str = "http://localhost:6343"
    qdrant_api_key: SecretStr = SecretStr("")

    postgres_host: str = "localhost"
    postgres_port: int = 5433
    postgres_password: SecretStr = SecretStr("")


settings = Settings()
