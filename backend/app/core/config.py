"""Application settings, read from environment variables (see `.env.example`)."""

from functools import lru_cache
from ipaddress import IPv4Network, IPv6Network, ip_network

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    # Interactive API docs at /api/docs. Off by default: no unauthenticated pages in production.
    api_docs_enabled: bool = False

    database_url: str = "postgresql+psycopg://bookshelf:bookshelf@localhost:5432/bookshelf"

    session_cookie_name: str = "bookshelf_session"
    session_cookie_secure: bool = True
    session_ttl_days: int = Field(default=30, ge=1)

    login_window_minutes: int = Field(default=15, ge=1)
    login_max_failures_per_ip: int = Field(default=5, ge=1)
    login_delay_free_failures: int = Field(default=3, ge=0)
    login_delay_base_seconds: float = Field(default=1, ge=0)
    login_delay_max_seconds: float = Field(default=30, ge=0)

    # Comma-separated IP addresses or CIDR networks whose X-Forwarded-For header is trusted.
    trusted_proxies: str = ""

    @field_validator("trusted_proxies")
    @classmethod
    def _valid_networks(cls, value: str) -> str:
        for item in value.split(","):
            if item.strip():
                ip_network(item.strip(), strict=False)  # raises ValueError when invalid
        return value

    @property
    def trusted_proxy_networks(self) -> list[IPv4Network | IPv6Network]:
        return [
            ip_network(item.strip(), strict=False)
            for item in self.trusted_proxies.split(",")
            if item.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
