"""
Password hashing, session tokens and a small rate limiter.

- Passwords: Argon2id (argon2-cffi). Plaintext passwords are never stored or logged.
- Sessions: a random 256-bit token in an HttpOnly cookie; the database only
  stores its SHA-256 hash, so a database leak does not reveal live tokens.
- Rate limiting: in-memory sliding window per key. It is per process: with
  several worker processes each has its own counters (documented limitation).
"""

import hashlib
import secrets
import time
from collections import defaultdict, deque
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()  # Argon2id with library defaults

# Used to spend the same time when the email does not exist (user enumeration)
_DUMMY_HASH = _hasher.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def burn_password_check(password: str) -> None:
    """Run a hash verification against a dummy hash (constant-ish timing)."""
    verify_password(_DUMMY_HASH, password)


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class RateLimiter:
    """Sliding-window limiter: at most `limit` hits per `window` seconds per key."""

    def __init__(self):
        self._hits = defaultdict(deque)
        self._lock = Lock()

    # Keys are pruned once there are this many, so memory stays bounded
    # even when requests come from very many addresses
    PRUNE_AT = 10_000
    MAX_WINDOW = 3600.0

    def hit(self, key: str, limit: int, window: float = 60.0) -> bool:
        """Record a hit; return False when the limit is exceeded."""
        now = time.monotonic()
        with self._lock:
            if len(self._hits) >= self.PRUNE_AT:
                self._prune(now)
            hits = self._hits[key]
            while hits and now - hits[0] > window:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            return True

    def _prune(self, now: float) -> None:
        """Drop keys whose newest hit is older than the longest window in use."""
        stale = [k for k, hits in self._hits.items() if not hits or now - hits[-1] > self.MAX_WINDOW]
        for key in stale:
            del self._hits[key]

    def size(self) -> int:
        return len(self._hits)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = RateLimiter()
