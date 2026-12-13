"""Application configuration.

Everything is environment-driven so the same image runs locally, in Docker,
and on a free host. No secrets are required.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    app_name: str = "Market ML Lab API"
    version: str = "0.2.0"
    env: str = "development"
    snapshot_dir: Path = APP_DIR / "data"
    default_run: str | None = None
    cache_ttl_seconds: int = 60
    log_level: str = "INFO"
    cors_origins: tuple[str, ...] = field(default_factory=tuple)
    docs_enabled: bool = True

    @property
    def cache_control(self) -> str:
        return (
            f"public, max-age={self.cache_ttl_seconds}, "
            "stale-while-revalidate=300"
        )

    @classmethod
    def from_env(cls) -> "Settings":
        snapshot_dir = Path(os.environ.get("SNAPSHOT_DIR", APP_DIR / "data"))
        default_run = os.environ.get("DEFAULT_RUN") or None

        # Backwards compatibility with the first dashboard version.
        demo_path = os.environ.get("DEMO_PATH")
        if demo_path:
            path = Path(demo_path)
            snapshot_dir = path.parent
            default_run = path.stem

        origins = tuple(
            origin.strip()
            for origin in os.environ.get("CORS_ORIGINS", "").split(",")
            if origin.strip()
        )

        return cls(
            env=os.environ.get("APP_ENV", "development"),
            snapshot_dir=snapshot_dir,
            default_run=default_run,
            cache_ttl_seconds=max(0, _env_int("CACHE_TTL_SECONDS", 60)),
            log_level=os.environ.get("LOG_LEVEL", "INFO"),
            cors_origins=origins,
            docs_enabled=_env_bool("DOCS_ENABLED", True),
        )
