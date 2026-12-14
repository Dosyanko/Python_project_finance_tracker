import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

logger = logging.getLogger("finance.password_reset")

CODE_TTL = timedelta(minutes=15)
MAX_ATTEMPTS = 5


@dataclass
class ResetEntry:
    code_hash: str
    expires_at: datetime
    attempts: int = 0


def _now() -> datetime:
    return datetime.now(UTC)


def _key(email: str) -> str:
    return email.strip().lower()


def _hash(code: str) -> str:
    return hashlib.sha256(code.strip().encode()).hexdigest()


class PasswordResetCodes:
    def __init__(self, ttl: timedelta = CODE_TTL, max_attempts: int = MAX_ATTEMPTS) -> None:
        self.ttl = ttl
        self.max_attempts = max_attempts
        self._entries: dict[str, ResetEntry] = {}

    def issue(self, email: str, now: datetime | None = None) -> str:
        code = f"{secrets.randbelow(1_000_000):06d}"
        expires_at = (now or _now()) + self.ttl
        self._entries[_key(email)] = ResetEntry(_hash(code), expires_at)
        return code

    def verify(self, email: str, code: str, now: datetime | None = None) -> bool:
        key = _key(email)
        entry = self._entries.get(key)
        if entry is None:
            return False
        if (now or _now()) > entry.expires_at:
            del self._entries[key]
            return False
        entry.attempts += 1
        if entry.attempts > self.max_attempts:
            del self._entries[key]
            return False
        if hmac.compare_digest(entry.code_hash, _hash(code)):
            del self._entries[key]
            return True
        return False


reset_codes = PasswordResetCodes()


def send_reset_code(email: str, code: str) -> None:
    logger.warning("Код сброса пароля для %s: %s (действует 15 минут)", email, code)
