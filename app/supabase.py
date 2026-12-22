"""The only place Doto talks to Supabase.

`Auth` handles accounts. `Db` reads and writes data, always with the signed-in
person's own token, so row level security applies to every query. There is no
secret key anywhere in the app.
"""

import time
from typing import Any
from urllib.parse import urlencode

import httpx

from .config import get_settings


class SupabaseError(Exception):
    """Supabase said no, or did not answer."""

    def __init__(self, status: int, code: str = "", message: str = ""):
        super().__init__(f"{status} {code} {message}".strip())
        self.status = status
        self.code = code


class SessionExpired(Exception):
    """The token was refused, so the person has to log in again."""


_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        settings = get_settings()
        _client = httpx.AsyncClient(
            base_url=settings.supabase_url,
            headers={"apikey": settings.supabase_publishable_key},
            timeout=10,
        )
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def _send(
    method: str, path: str, *, token: str | None = None, headers: dict | None = None, **kwargs
) -> Any:
    headers = dict(headers or {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        response = await client().request(method, path, headers=headers, **kwargs)
    except httpx.HTTPError as error:
        raise SupabaseError(503, "unreachable", type(error).__name__) from error
    if response.is_success:
        return response.json() if response.content else None
    try:
        body = response.json()
    except ValueError:
        body = {}
    code = body.get("error_code") or body.get("code") or ""
    message = body.get("msg") or body.get("message") or ""
    raise SupabaseError(response.status_code, str(code), message)


class Auth:
    """Supabase Auth. Passwords go straight there and are never kept by Doto."""

    @staticmethod
    async def sign_up(name: str, email: str, password: str) -> dict:
        body = {"email": email, "password": password, "data": {"name": name}}
        return await _send("POST", "/auth/v1/signup", json=body)

    @staticmethod
    async def log_in(email: str, password: str) -> dict:
        return await _send(
            "POST",
            "/auth/v1/token",
            params={"grant_type": "password"},
            json={"email": email, "password": password},
        )

    @staticmethod
    async def refresh(refresh_token: str) -> dict:
        return await _send(
            "POST",
            "/auth/v1/token",
            params={"grant_type": "refresh_token"},
            json={"refresh_token": refresh_token},
        )

    @staticmethod
    async def log_out(token: str, scope: str = "local") -> None:
        await _send("POST", "/auth/v1/logout", token=token, params={"scope": scope})

    @staticmethod
    async def user(token: str) -> dict:
        return await _send("GET", "/auth/v1/user", token=token)

    @staticmethod
    async def update_user(token: str, **changes: Any) -> dict:
        return await _send("PUT", "/auth/v1/user", token=token, json=changes)

    @staticmethod
    async def settings() -> dict:
        return await _send("GET", "/auth/v1/settings")

    @staticmethod
    async def recover(email: str) -> None:
        await _send("POST", "/auth/v1/recover", json={"email": email})

    @staticmethod
    async def resend(email: str) -> None:
        await _send("POST", "/auth/v1/resend", json={"type": "signup", "email": email})

    @staticmethod
    async def verify(token_hash: str, kind: str) -> dict:
        """Use up the token from an email link. Gives back a session."""
        body = {"type": kind, "token_hash": token_hash}
        return await _send("POST", "/auth/v1/verify", json=body)

    @staticmethod
    def provider_url(provider: str, challenge: str) -> str:
        """Where to send someone who wants to log in with Google or GitHub."""
        settings = get_settings()
        query = {
            "provider": provider,
            "redirect_to": f"{settings.app_base_url}/auth/callback",
            "code_challenge": challenge,
            "code_challenge_method": "s256",
            "prompt": "select_account",
        }
        return f"{settings.supabase_url}/auth/v1/authorize?{urlencode(query)}"

    @staticmethod
    async def exchange(code: str, verifier: str) -> dict:
        return await _send(
            "POST",
            "/auth/v1/token",
            params={"grant_type": "pkce"},
            json={"auth_code": code, "code_verifier": verifier},
        )

    @staticmethod
    async def signing_keys() -> dict:
        return await _send("GET", "/auth/v1/.well-known/jwks.json")


class Db:
    """Postgres through the Supabase Data API, as one signed-in person.

    Filters are passed as query parameters, for example `id="eq.<uuid>"`.
    Only put checked values such as UUIDs in them. Free text goes in the body.
    """

    def __init__(self, token: str | None):
        self.token = token

    async def _call(self, method: str, path: str, **kwargs) -> Any:
        try:
            return await _send(method, f"/rest/v1/{path}", token=self.token, **kwargs)
        except SupabaseError as error:
            if error.status == 401 and self.token:
                raise SessionExpired from error
            raise

    async def select(self, table: str, **params: str) -> list[dict]:
        return await self._call("GET", table, params=params)

    async def insert(self, table: str, rows: dict | list[dict]) -> list[dict]:
        headers = {"Prefer": "return=representation"}
        return await self._call("POST", table, json=rows, headers=headers)

    async def insert_quietly(self, table: str, row: dict) -> None:
        """Insert where the sender may not read the row back."""
        await self._call("POST", table, json=row, headers={"Prefer": "return=minimal"})

    async def update(self, table: str, changes: dict, **filters: str) -> list[dict]:
        assert filters, "refusing to update a whole table"
        headers = {"Prefer": "return=representation"}
        return await self._call("PATCH", table, json=changes, params=filters, headers=headers)

    async def delete(self, table: str, **filters: str) -> list[dict]:
        assert filters, "refusing to delete a whole table"
        headers = {"Prefer": "return=representation"}
        return await self._call("DELETE", table, params=filters, headers=headers)

    async def rpc(self, function: str, **arguments: Any) -> Any:
        return await self._call("POST", f"rpc/{function}", json=arguments)


_answered = False
_check_after = 0.0


async def database_answers() -> bool:
    """Whether Postgres is up. Asks at most once a minute, however often it is called.

    Someone who is not logged in may not read any table, so a working database
    answers "permission denied" (42501). Nothing but Postgres sends that code.
    """
    global _answered, _check_after
    if time.monotonic() >= _check_after:
        _check_after = time.monotonic() + 60
        try:
            await Db(None).select("lists", select="id", limit="1")
            _answered = True
        except SupabaseError as error:
            _answered = error.code == "42501"
    return _answered
