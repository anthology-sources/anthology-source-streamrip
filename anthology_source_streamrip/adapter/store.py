"""The session on the state volume (spec: session, Session kept and renewed; service, No secrets
outside the state volume)."""

import contextlib
import json
import logging
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Session:
    """Tokens are left out of the representation, so they cannot reach a log by accident."""

    user_id: str
    country_code: str
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    # Seconds since 1970.
    expires_at: float
    renew_at: float


class SessionStore:
    def __init__(self, state_dir: Path) -> None:
        self._file = state_dir / "session.json"
        self._part = state_dir / ".session.json.part"

    def load(self) -> Session | None:
        """The stored session, or None if there is none or it cannot be read."""
        # Left behind by a write that was interrupted; it holds tokens.
        with contextlib.suppress(OSError):
            self._part.unlink(missing_ok=True)
        try:
            stored = json.loads(self._file.read_text())
            return Session(
                user_id=str(stored["user_id"]),
                country_code=str(stored["country_code"]),
                access_token=str(stored["access_token"]),
                refresh_token=str(stored["refresh_token"]),
                expires_at=float(stored["expires_at"]),
                renew_at=float(stored["renew_at"]),
            )
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError) as error:
            # The type only: the text of the error may quote the file.
            logger.error("The stored session cannot be read (%s).", type(error).__name__)
            return None

    def save(self, session: Session) -> None:
        """Replace the stored session in one step, so a complete one exists at any time."""
        # Also when the file is left over with other rights: they are set before the content.
        descriptor = os.open(self._part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w") as part:
            os.fchmod(part.fileno(), 0o600)
            json.dump(asdict(session), part)
            part.flush()
            os.fsync(part.fileno())
        os.replace(self._part, self._file)

    def delete(self) -> None:
        """Raises OSError if anything of the session is still stored."""
        try:
            self._part.unlink(missing_ok=True)
        finally:
            self._file.unlink(missing_ok=True)
