"""Sign up, log in and log out."""

import asyncio
import contextlib
import re

from fastapi import APIRouter, Request
from starlette.datastructures import FormData

from ..features import PROVIDERS, features
from ..security import TryLimit, client_ip
from ..session import (
    cookie_name,
    end_session,
    find_user,
    safe_next,
    set_cookie,
    start_session,
)
from ..supabase import Auth, SupabaseError
from ..web import go, render

router = APIRouter()

EMAIL = re.compile(r"[^@\s]+@[^@\s.]+(\.[^@\s.]+)+")
MIN_PASSWORD = 8
MAX_PASSWORD_BYTES = 72  # bcrypt ignores anything after this, so do not accept it

login_by_person = TryLimit(limit=8, window=300)
login_by_address = TryLimit(limit=40, window=300)
signup_by_address = TryLimit(limit=20, window=3600)

BANNERS = {
    "private": ("", "lock-keyhole", "", "Log in to open that page."),
    "invited": (
        "", "users-round", "You have an invitation.", "Log in or create an account to see it.",
    ),
    "expired": (
        "warn", "clock-alert", "Your session ended.", "Log in again to pick up where you left off.",
    ),
    "logged-out": ("ok", "circle-check", "", "You are logged out."),
    "wrong": (
        "bad", "circle-alert", "Email or password is wrong.", "Check both and try again.",
    ),
    "unconfirmed": (
        "warn", "mail", "Confirm your email first.", "Open the link we sent when you signed up.",
    ),
    "too-many": ("bad", "timer", "Too many tries.", "Wait 5 minutes, then try again."),
    "password-changed": (
        "ok", "shield-check", "Password changed.", "Log in with your new password.",
    ),
}  # fmt: skip


def text(form: FormData, name: str) -> str:
    value = form.get(name)
    return value if isinstance(value, str) else ""


def email_error(email: str) -> str:
    if not email:
        return "Enter your email address."
    if len(email) > 254 or not EMAIL.fullmatch(email):
        return "Enter a full email, like name@example.com."
    return ""


def password_error(password: str) -> str:
    if not password:
        return "Choose a password."
    if len(password) < MIN_PASSWORD:
        return f"Use at least {MIN_PASSWORD} characters."
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        return f"Use at most {MAX_PASSWORD_BYTES} characters."
    return ""


async def form_page(request: Request, template: str, status: int = 200, **context):
    """The log in or sign up page, with the buttons for what is switched on."""
    context.update(features=await features(), PROVIDERS=PROVIDERS)
    return render(request, template, status, **context)


@router.get("/login")
async def login_page(request: Request, reason: str = "", next: str = ""):
    if await find_user(request):
        return go(safe_next(next))
    return await form_page(request, "login.html", banner=BANNERS.get(reason), next=safe_next(next))


@router.post("/login")
async def log_in(request: Request):
    form = await request.form()
    email, password = text(form, "email").strip().lower(), text(form, "password")
    page = {"email": email, "next": safe_next(text(form, "next"))}

    errors = {}
    if problem := email_error(email):
        errors["email"] = problem
    if not password:
        errors["password"] = "Enter your password."
    if errors:
        return await form_page(request, "login.html", 422, errors=errors, **page)

    ip = client_ip(request)
    person = f"{ip} {email}"
    if login_by_person.blocked(person) or login_by_address.blocked(ip):
        return await form_page(request, "login.html", 429, banner=BANNERS["too-many"], **page)

    try:
        tokens = await Auth.log_in(email, password)
    except SupabaseError as error:
        if error.status == 429:
            reason = "too-many"
        elif error.code == "email_not_confirmed":
            reason = "unconfirmed"
        elif error.status in (400, 401, 403, 422):
            login_by_person.add(person)
            login_by_address.add(ip)
            reason = "wrong"
        else:
            raise
        status = 429 if reason == "too-many" else 422
        page["unconfirmed"] = reason == "unconfirmed"
        return await form_page(request, "login.html", status, banner=BANNERS[reason], **page)

    login_by_person.clear(person)
    response = go(page["next"])
    start_session(response, tokens, remember=form.get("remember") == "on")
    return response


@router.get("/signup")
async def signup_page(request: Request, next: str = ""):
    if await find_user(request):
        return go(safe_next(next))
    return await form_page(request, "signup.html", next=safe_next(next))


@router.post("/signup")
async def sign_up(request: Request):
    form = await request.form()
    name = " ".join(text(form, "name").split())
    email, password = text(form, "email").strip().lower(), text(form, "password")
    page = {"name": name, "email": email, "next": safe_next(text(form, "next"))}

    errors = {}
    if not name:
        errors["name"] = "Enter your name."
    elif len(name) > 80:
        errors["name"] = "Use at most 80 characters."
    if problem := email_error(email):
        errors["email"] = problem
    if problem := password_error(password):
        errors["password"] = problem
    if errors:
        return await form_page(request, "signup.html", 422, errors=errors, **page)

    ip = client_ip(request)
    if signup_by_address.blocked(ip):
        banner = ("bad", "timer", "Too many new accounts from here.", "Try again in an hour.")
        return await form_page(request, "signup.html", 429, banner=banner, **page)
    signup_by_address.add(ip)

    try:
        result = await Auth.sign_up(name, email, password)
    except SupabaseError as error:
        if error.code in ("user_already_exists", "email_exists"):
            errors["email_used"] = True
        elif error.code == "weak_password":
            errors["password"] = "That password is too easy to guess. Choose another."
        elif error.code in ("email_address_invalid", "validation_failed"):
            errors["email"] = "That email address cannot be used. Check it for typos."
        elif error.status == 429:
            banner = ("bad", "timer", "Doto is busy.", "Wait a few minutes, then try again.")
            return await form_page(request, "signup.html", 429, banner=banner, **page)
        else:
            raise
        return await form_page(request, "signup.html", 422, errors=errors, **page)

    if result.get("access_token"):
        response = go("/welcome" if page["next"] == "/lists" else page["next"])
        start_session(response, result)
        return response

    # With email confirmation on, Supabase hides that an address is taken by
    # returning a person with no sign-in methods.
    person = result.get("user") or result
    if person.get("identities") == []:
        return await form_page(request, "signup.html", 422, errors={"email_used": True}, **page)
    response = render(
        request,
        "notice.html",
        symbol="mail",
        title="Check your email",
        text=f"We sent a link to {email}. Open it to finish signing up. Look in spam too.",
        again=("/resend", "Send it again", {"email": email}),
        link=("Back to log in", "/login"),
    )
    # Someone who came from an invitation goes back to it after confirming.
    set_cookie(response, "next", page["next"], 60 * 60 * 24)
    return response


@router.post("/logout")
async def log_out(request: Request):
    token = request.cookies.get(cookie_name("access"))
    user = await find_user(request)
    if user or token:
        # The cookies go either way, so this browser is logged out.
        with contextlib.suppress(SupabaseError, TimeoutError):
            await asyncio.wait_for(Auth.log_out(user.token if user else token), 5)
    response = go("/login?reason=logged-out")
    end_session(response)
    response.headers["Clear-Site-Data"] = '"cache"'
    return response
