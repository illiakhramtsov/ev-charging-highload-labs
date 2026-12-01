import os
import socket


class Settings:
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://ev_user:ev_password@localhost:5433/ev_charging",
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    INSTANCE_ID: str = os.getenv("INSTANCE_ID", socket.gethostname())
    CACHE_ENABLED: bool = os.getenv("CACHE_ENABLED", "true").lower() in ("1", "true", "yes")
    CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", "60"))
    ARTIFICIAL_DELAY_MS: int = int(os.getenv("ARTIFICIAL_DELAY_MS", "0"))
    DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE", "10"))
    DB_MAX_OVERFLOW: int = int(os.getenv("DB_MAX_OVERFLOW", "20"))


settings = Settings()
