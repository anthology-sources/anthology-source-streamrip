"""Configuration from environment variables (spec: service, Configuration)."""

from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

PREFIX = "ANTHOLOGY_SOURCE_"
# What a refused value may be, for the message in the log.
ALLOWED = {
    "port": "1 to 65535",
    "requests_per_minute": "1 to 60",
    "parallel_downloads": "1 to 4",
    "log_level": "debug, info, warning or error",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix=PREFIX)

    port: int = Field(default=8420, ge=1, le=65535)
    requests_per_minute: int = Field(default=60, ge=1, le=60)
    parallel_downloads: int = Field(default=1, ge=1, le=4)
    log_level: Literal["debug", "info", "warning", "error"] = "info"
    # The mount points of the volumes; changed for development only.
    imports_dir: Path = Path("/data/imports")
    state_dir: Path = Path("/data/state")
    # Empty = all interfaces, IPv4 and IPv6, so "localhost" works in the pod when it resolves to
    # ::1 first. The port is reachable inside the pod only, it is not published.
    host: str = ""


def explain(error: ValidationError) -> list[str]:
    """One line per refused variable, with the values it may have."""
    lines = []
    for problem in error.errors():
        name = str(problem["loc"][0]) if problem["loc"] else ""
        allowed = ALLOWED.get(name)
        expected = f"allowed: {allowed}" if allowed else problem["msg"]
        lines.append(f"{PREFIX}{name.upper()} has a value that is not allowed ({expected})")
    return lines
