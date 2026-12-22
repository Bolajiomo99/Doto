"""Who is signed in, kept in cookies that page scripts cannot read."""

import asyncio
import time
from dataclasses import dataclass, field
from urllib.parse import quote

import jwt
from fastapi import Request, Response

from .config import get_settings
from .supabase import Auth, Db, SupabaseError

REMEMBER_FOR = 60 * 60 * 24 * 30
REFRESH_EARLY = 60
KEYS_FRESH_FOR = 600


class LoginRequired(Exception):
    def __init__(self, reason: str = "private"):
        self.reason = reason


@dataclass
class User:
    id: str
    email: str
    token: str
    claims: dict = field(default_factory=dict, repr=False)

    @property
    def providers(self) -> list[str]:
        """How this account can log in: email, google, github."""
        return self.claims.get("app_metadata", {}).get("providers") or ["email"]

    @property
    def has_password(self) -> bool:
        return "email" in self.providers

    @property
    def just_logged_in(self) -> bool:
        times = [m.get("timestamp", 0) for m in self.claims.get("amr", []) if isinstance(m, dict)]
        return bool(times) and time.time() - max(times) < 600

    @property
    def db(self) -> Db:
        return Db(self.token)


def cookie_name(name: str) -> str:
    # __Host- makes the browser insist on HTTPS and on this exact site.
    return f"__Host-doto_{name}" if get_settings().is_production else f"doto_{name}"


def set_cookie(response: Response, name: str, value: str, max_age: int | None = None) -> None:
    response.set_cookie(
        cookie_name(name),
        value,
        max_age=max_age,
        path="/",
        secure=get_settings().is_production,
        httponly=True,
        samesite="lax",
    )


def clear_cookie(response: Response, name: str) -> None:
    response.delete_cookie(
        cookie_name(name),
        path="/",
        secure=get_settings().is_production,
        httponly=True,
        samesite="lax",
    )


def start_session(response: Response, tokens: dict, remember: bool = True) -> None:
    max_age = REMEMBER_FOR if remember else None
    set_cookie(response, "access", tokens["access_token"], max_age)
    set_cookie(response, "refresh", tokens["refresh_token"], max_age)
    set_cookie(response, "remember", "1" if remember else "0", max_age)


def end_session(response: Response) -> None:
    for name in ("access", "refresh", "remember"):
        clear_cookie(response, name)


_keys: dict[str, jwt.PyJWK] = {}
_keys_at = 0.0
_keys_lock = asyncio.Lock()


async def _signing_key(kid: str) -> jwt.PyJWK | None:
    """Supabase's public key for this token, fetched again every ten minutes."""
    global _keys, _keys_at
    age = time.monotonic() - _keys_at
    if not _keys or age > KEYS_FRESH_FOR or (kid not in _keys and age > 30):
        async with _keys_lock:
            if time.monotonic() - _keys_at > 30 or not _keys:
                found = await Auth.signing_keys()
                _keys = {k["kid"]: jwt.PyJWK(k) for k in found.get("keys", []) if "kid" in k}
                _keys_at = time.monotonic()
    return _keys.get(kid)


async def check_token(token: str) -> dict | None:
    """The token's claims if Supabase signed it and it is still valid, otherwise None."""
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") in ("ES256", "RS256") and header.get("kid"):
            key = await _signing_key(header["kid"])
            if key is None:
                return None
            return jwt.decode(
                token,
                key,
                algorithms=[header["alg"]],
                audience="authenticated",
                options={"require": ["exp", "sub"]},
            )
        # Older projects sign with a shared secret Doto does not hold, so ask Supabase.
        claims = jwt.decode(token, options={"verify_signature": False})
        user = await Auth.user(token)
        return {**claims, "sub": user["id"], "email": user.get("email", "")}
    except jwt.PyJWTError:
        return None
    except SupabaseError as error:
        if error.status >= 500:
            raise
        return None


async def find_user(request: Request) -> User | None:
    """The signed-in person, renewing their session when it is about to run out."""
    if hasattr(request.state, "user"):
        return request.state.user
    request.state.user = None
    token = request.cookies.get(cookie_name("access"))
    refresh_token = request.cookies.get(cookie_name("refresh"))
    claims = await check_token(token) if token else None

    if refresh_token and (not claims or claims["exp"] - time.time() < REFRESH_EARLY):
        try:
            tokens = await Auth.refresh(refresh_token)
            claims = await check_token(tokens["access_token"])
            token = tokens["access_token"]
            request.state.new_tokens = tokens
        except SupabaseError as error:
            if not claims:
                if error.status >= 500 or error.status == 429:
                    raise
                request.state.session_ended = True

    if claims and token:
        request.state.user = User(claims["sub"], claims.get("email", ""), token, claims)
    return request.state.user


async def require_user(request: Request) -> User:
    user = await find_user(request)
    if user is None:
        ended = getattr(request.state, "session_ended", False)
        raise LoginRequired("expired" if ended else "private")
    return user


def save_renewed_session(request: Request, response: Response) -> None:
    """Send renewed tokens to the browser, unless this response already changed them."""
    tokens = getattr(request.state, "new_tokens", None)
    changed = any(
        value.startswith(f"{cookie_name('access')}=")
        for value in response.headers.getlist("set-cookie")
    )
    if tokens and not changed:
        start_session(response, tokens, request.cookies.get(cookie_name("remember")) != "0")
    elif getattr(request.state, "session_ended", False) and not changed:
        end_session(response)


def safe_next(path: str | None) -> str:
    """Only ever send people to a page of this site after they log in."""
    if (
        not path
        or not path.startswith("/")
        or path.startswith("//")
        or "\\" in path
        or any(ord(c) < 32 for c in path)
    ):
        return "/lists"
    return path


def login_url(request: Request, reason: str) -> str:
    target = request.url.path
    if request.method == "GET" and request.url.query:
        target += f"?{request.url.query}"
    if reason == "private" and target.startswith("/join/"):
        reason = "invited"
    if request.method != "GET" or target == "/lists":
        return f"/login?reason={reason}"
    return f"/login?reason={reason}&next={quote(target, safe='')}"
