"""Application settings, read from environment variables or a .env file.

Keeping settings in one object means no other module reads os.environ directly,
so tests can swap values without patching scattered code.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://echoes:echoes@localhost:5433/echoes"
    enable_dev_routes: bool = True

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
