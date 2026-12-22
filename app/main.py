"""Doto: the app, its middleware and its error pages."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from . import supabase
from .config import get_settings
from .routes import auth, lists, plan, public, settings, share, signin
from .security import SECURITY_HEADERS, check_csrf
from .session import (
    LoginRequired,
    clear_cookie,
    end_session,
    login_url,
    save_renewed_session,
    set_cookie,
)
from .supabase import SessionExpired, SupabaseError
from .web import go, render

log = logging.getLogger("doto")


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await supabase.close()


app = FastAPI(
    title="Doto",
    lifespan=lifespan,
    dependencies=[Depends(check_csrf)],
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")


@app.get("/health")
async def health():
    return PlainTextResponse("ok")


@app.get("/health/database")
async def database_health():
    if await supabase.database_answers():
        return PlainTextResponse("database ok")
    return PlainTextResponse("database not answering", 503)


app.include_router(public.router)
app.include_router(auth.router)
app.include_router(signin.router)
app.include_router(lists.router)
app.include_router(plan.router)
app.include_router(share.router)
app.include_router(settings.router)


@app.middleware("http")
async def finish_response(request: Request, call_next):
    production = get_settings().is_production
    if (
        production
        and request.headers.get("x-forwarded-proto") == "http"
        and request.url.path != "/health"
    ):
        query = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse(f"{get_settings().app_base_url}{request.url.path}{query}", 308)

    response = await call_next(request)

    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"

    if request.url.path.startswith("/static/"):
        if response.status_code == 200 and request.url.query and production:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response

    # Pages can hold someone's lists, so no cache may keep them.
    response.headers["Cache-Control"] = "no-store"
    save_renewed_session(request, response)
    if seed := getattr(request.state, "new_csrf_seed", None):
        set_cookie(response, "csrf", seed)
    if getattr(request.state, "flash_shown", False):
        clear_cookie(response, "flash")
    return response


@app.exception_handler(LoginRequired)
async def to_login(request: Request, error: LoginRequired):
    return go(login_url(request, error.reason))


@app.exception_handler(SessionExpired)
async def to_login_again(request: Request, _: SessionExpired):
    response = go(login_url(request, "expired"))
    end_session(response)
    return response


ERROR_PAGES = {
    404: {
        "symbol": "map-pin-off",
        "title": "We cannot find that page",
        "text": "The link may be old, or the address has a typo.",
        "button": ("Go to my lists", "/lists"),
    },
    403: {
        "symbol": "shield-x",
        "title": "That form has expired",
        "text": "Nothing was changed. Go back, refresh the page and try again.",
        "button": ("Go to my lists", "/lists"),
    },
    500: {
        "symbol": "server-crash",
        "title": "Something went wrong on our side",
        "text": "Your lists are safe. Wait a moment and try again.",
        "button": ("Go to my lists", "/lists"),
    },
}
NO_LIST = {
    "symbol": "folder-search",
    "title": "We cannot find that list",
    "text": "It may have been deleted, or it belongs to another account.",
    "button": ("Back to my lists", "/lists"),
}


@app.exception_handler(HTTPException)
async def http_error(request: Request, error: HTTPException):
    if error.status_code == 404 and error.detail == "list":
        return render(request, "message.html", 404, **NO_LIST)
    page = ERROR_PAGES.get(error.status_code) or ERROR_PAGES[404]
    return render(request, "message.html", error.status_code, **page)


@app.exception_handler(RequestValidationError)
async def bad_address(request: Request, _: RequestValidationError):
    # A malformed id in the address looks the same as one that does not exist.
    return render(request, "message.html", 404, **ERROR_PAGES[404])


@app.exception_handler(SupabaseError)
async def supabase_error(request: Request, error: SupabaseError):
    log.error("Supabase failed on %s %s: %s", request.method, request.url.path, error)
    return render(request, "message.html", 503, **ERROR_PAGES[500])


@app.exception_handler(Exception)
async def server_error(request: Request, _: Exception):
    response = render(request, "message.html", 500, **ERROR_PAGES[500])
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    response.headers["Cache-Control"] = "no-store"
    return response
