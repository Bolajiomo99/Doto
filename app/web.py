"""Helpers shared by every page: rendering, redirects and short messages."""

import hashlib
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Request, Response
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape

from .config import get_settings
from .security import csrf_token, signer, unsign
from .session import cookie_name, set_cookie

HERE = Path(__file__).parent
templates = Jinja2Templates(HERE / "templates")

# Icons a person can pick for a list, with the name a screen reader says.
LIST_ICONS = {
    "list-todo": "List",
    "graduation-cap": "Study",
    "book-open": "Book",
    "briefcase": "Work",
    "stethoscope": "Medical",
    "heart-pulse": "Health",
    "user-round": "Person",
    "shopping-cart": "Shopping",
    "house": "Home",
    "plane": "Travel",
    "music": "Music",
    "dumbbell": "Exercise",
    "utensils": "Food",
    "paw-print": "Pet",
    "gift": "Gift",
    "wallet": "Money",
    "car": "Car",
    "sprout": "Garden",
}


@lru_cache
def _fingerprint(path: str) -> str:
    return hashlib.sha256((HERE / "static" / path).read_bytes()).hexdigest()[:12]


def static(path: str) -> str:
    """A link that changes when the file does, so browsers can keep it for good."""
    if not get_settings().is_production:
        _fingerprint.cache_clear()
    return f"/static/{path}?v={_fingerprint(path)}"


def icon(name: str, size: int = 22, label: str = "") -> Markup:
    meaning = f'role="img" aria-label="{escape(label)}"' if label else 'aria-hidden="true"'
    return Markup(  # noqa: S704 (names come from our own templates and are escaped)
        f'<svg class="i" width="{size}" height="{size}" {meaning}>'
        f'<use href="{static("icons.svg")}#{escape(name)}"></use></svg>'
    )


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


templates.env.globals.update(
    static=static, icon=icon, plural=plural, LIST_ICONS=LIST_ICONS, base_url=get_settings
)
templates.env.trim_blocks = True
templates.env.lstrip_blocks = True


def time_zone(request: Request) -> ZoneInfo | None:
    """The visitor's time zone, as told by their browser."""
    name = request.cookies.get("doto_tz", "").replace("%2F", "/")
    try:
        return ZoneInfo(name) if name else None
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return None


def greeting(request: Request) -> str:
    zone = time_zone(request)
    if zone is None:
        return "Hello,"
    hour = datetime.now(zone).hour
    if 4 <= hour < 12:
        return "Good morning,"
    return "Good afternoon," if 12 <= hour < 17 else "Good evening,"


def render(request: Request, template: str, status_code: int = 200, /, **context) -> Response:
    context.setdefault("user", getattr(request.state, "user", None))
    context["csrf"] = csrf_token(request)
    context["toast"] = unsign("flash", request.cookies.get(cookie_name("flash")), 60)
    response = templates.TemplateResponse(request, template, context, status_code=status_code)
    if request.cookies.get(cookie_name("flash")):
        request.state.flash_shown = True
    return response


def go(path: str) -> RedirectResponse:
    """After a change, send the browser to a normal page so a refresh is harmless."""
    return RedirectResponse(path, status_code=303)


def flash(response: Response, text: str, icon: str = "circle-check", undo: str = "") -> Response:
    """Show one short message on the next page."""
    value = signer("flash").dumps({"text": text, "icon": icon, "undo": undo})
    set_cookie(response, "flash", value, 60)
    return response
