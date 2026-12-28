from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="DP_")

    database_url: str  # required: set DP_DATABASE_URL in .env
    secret_key: str = Field(min_length=32)  # required: set DP_SECRET_KEY in .env (32 or more characters)
    epsilon_per_count: float = 0.1
    epsilon_per_histogram: float = 0.1
    epsilon_per_mean: float = 0.5   # noisy sum + noisy count
    field_daily_cap: int = 200
    cookie_secure: bool = False  # set DP_COOKIE_SECURE=true when the app is served over HTTPS


settings = Settings()


