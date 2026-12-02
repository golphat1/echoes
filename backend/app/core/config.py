"""Application settings, read from environment variables or a .env file.

Keeping settings in one object means no other module reads os.environ directly,
so tests can swap values without patching scattered code.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-secret-change-me-in-env-0123456789"


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://echoes:echoes@localhost:5434/echoes"
    enable_dev_routes: bool = True

    # Stage 6: login tokens. Set JWT_SECRET in .env to a long random string;
    # anyone who knows it can mint tokens for any account.
    jwt_secret: str = DEV_JWT_SECRET
    access_token_minutes: int = 120

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def using_dev_secret(self) -> bool:
        return self.jwt_secret == DEV_JWT_SECRET


settings = Settings()
