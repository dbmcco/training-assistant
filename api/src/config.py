from pydantic import Field
from pydantic_settings import BaseSettings

from src.model_routes import default_coach_model


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres@127.0.0.1:5432/assistant"
    database_url_sync: str = "postgresql://postgres@127.0.0.1:5432/assistant"
    db_connect_timeout_seconds: float = 6.0
    db_command_timeout_seconds: float = 20.0
    db_statement_timeout_ms: int = 15000
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout_seconds: float = 10.0
    db_pool_recycle_seconds: int = 1800
    anthropic_api_key: str = ""
    # The coach route's credential (lunaroute surface = the local model gateway).
    # Declared so api/.env may carry it: Settings forbids unknown keys, and
    # plan_generate resolves this name from the same file.
    lunaroute_api_key: str = ""
    coach_model: str = Field(default_factory=default_coach_model)
    coach_prompt_history_messages: int = 8
    coach_memory_enabled: bool = True
    coach_memory_retrieval_limit: int = 6
    coach_memory_backfill_limit_messages: int = 2000
    coach_memory_embedding_dim: int = 256
    cors_origins: list[str] = ["http://localhost:5173"]
    # Tailnet identity gate (Apps 2026-12-10): the API binds to loopback and the
    # tailnet route is a `tailscale serve` proxy, which injects
    # Tailscale-User-Login and strips any the client sent. A request that arrives
    # from a non-loopback client without an allowed login is refused; loopback
    # (the sync jobs, the plan generator, health probes on this box) is trusted
    # because nothing off-box can reach it there.
    tailnet_allowed_logins: list[str] = ["b@mcco.us"]
    garmin_integration_enabled: bool = True
    garmin_tokenstore_path: str = "~/.config/training-assistant/garmin-tokenstore"
    garmin_sync_lock_path: str = "/tmp/training-assistant-garmin-sync.lock"
    garmin_sync_days_back: int = 2
    garmin_calendar_months_ahead: int = 5
    garmin_sync_timeout_seconds: int = 300
    dismissed_garmin_event_uuids: str = ""
    peloton_enabled: bool = False
    peloton_email: str = ""
    peloton_password: str = ""
    garmin_writeback_enabled: bool = True
    garmin_writeback_verify_enabled: bool = True
    garmin_writeback_verify_delay_seconds: int = 3
    garmin_writeback_verify_timeout_seconds: int = 10
    garmin_refresh_enabled: bool = True
    garmin_refresh_timeout_seconds: int = 90
    garmin_refresh_min_interval_seconds: int = 120
    garmin_refresh_days_back: int = 1
    plan_ownership_mode: str = "assistant"
    assistant_plan_default_days_ahead: int = 14
    assistant_plan_lock_window_days: int = 2
    assistant_plan_sync_days: int = 7

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
