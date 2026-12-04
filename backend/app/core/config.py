from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """全局配置。所有敏感值只允许来自环境变量或本地 .env（不入库）。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "development"
    app_name: str = "Enterprise AI Assistant API"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://app:change_me@localhost:5432/enterprise_ai"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "change_me_in_env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120

    # Dify 只允许服务端持有 Key；未配置时 /chat 返回 503，不影响工单链路。
    dify_base_url: str = "http://localhost"
    dify_app_api_key: str = ""
    dify_timeout_seconds: int = 60
    # 访问 Dify Cloud 需要代理时填写，例如 http://127.0.0.1:7897
    dify_proxy: str = ""

    # Dify Workflow/HTTP 节点调用内部工具接口时使用的服务令牌。
    tool_api_key: str = ""

    cors_origins: list[str] = ["http://localhost:3000"]

    @property
    def dify_enabled(self) -> bool:
        return bool(self.dify_app_api_key.strip())

    @property
    def is_development(self) -> bool:
        return self.app_env in {"development", "test"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
