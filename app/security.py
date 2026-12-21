"""Form tokens, try limits and response headers."""

import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from .config import get_settings
from .session import cookie_name


def csrf_seed(request: Request) -> str:
    """A random value per browser. The form token is made from it and the app's secret."""
    if not hasattr(request.state, "csrf_seed"):
        seed = request.cookies.get(cookie_name("csrf"))
        if not seed or len(seed) > 100:
            seed = secrets.token_urlsafe(32)
            request.state.new_csrf_seed = seed
        request.state.csrf_seed = seed
    return request.state.csrf_seed


def csrf_token(request: Request) -> str:
    secret = get_settings().app_secret_key.encode()
    return hmac.new(secret, b"csrf:" + csrf_seed(request).encode(), hashlib.sha256).hexdigest()


async def check_csrf(request: Request) -> None:
    """Refuse a change that did not come from one of Doto's own forms."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    form = await request.form()
    sent = form.get("csrf")
    known = request.cookies.get(cookie_name("csrf"))
    if (
        not known
        or not isinstance(sent, str)
        or not hmac.compare_digest(sent.encode(), csrf_token(request).encode())
    ):
        raise HTTPException(403, "form-expired")


def signer(purpose: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().app_secret_key, salt=f"doto-{purpose}")


def unsign(purpose: str, value: str | None, max_age: int):
    try:
        return signer(purpose).loads(value or "", max_age=max_age)
    except BadSignature:
        return None


class TryLimit:
    """At most `limit` tries per `window` seconds for each key.

    Kept in memory, which is enough while Doto runs as one process.
    """

    def __init__(self, limit: int, window: int):
        self.limit = limit
        self.window = window
        self._tries: dict[str, deque[float]] = defaultdict(deque)

    def _recent(self, key: str) -> deque[float]:
        tries, oldest = self._tries[key], time.monotonic() - self.window
        while tries and tries[0] < oldest:
            tries.popleft()
        return tries

    def blocked(self, *keys: str) -> bool:
        return any(len(self._recent(key)) >= self.limit for key in keys)

    def add(self, *keys: str) -> None:
        if len(self._tries) > 10_000:
            for key in list(self._tries):
                if not self._recent(key):
                    del self._tries[key]
        for key in keys:
            self._recent(key).append(time.monotonic())

    def clear(self, *keys: str) -> None:
        for key in keys:
            self._tries.pop(key, None)


def client_ip(request: Request) -> str:
    # Railway's proxy sets X-Real-IP itself. Elsewhere a visitor could fake it.
    if get_settings().is_production and (ip := request.headers.get("x-real-ip")):
        return ip
    return request.client.host if request.client else "unknown"


SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "font-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; "
        "manifest-src 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}
