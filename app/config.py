from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "AgentGov"
    app_version: str = "0.1.0"
    debug: bool = False

    database_url: str = "sqlite+aiosqlite:///./agentgov.db"
    database_url_sync: str = "sqlite:///./agentgov.db"

    opa_host: str = "localhost"
    opa_port: int = 8181

    cdxgen_url: str = "http://localhost:9090"
    cdxgen_enabled: bool = False

    agentiam_url: str | None = None

    model_config = {"env_prefix": "AGENTGOV_"}


settings = Settings()
