"""Links sent by email, and signing in with Google or GitHub."""

import base64
import hashlib
import logging
import re
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, Request
from starlette.background import BackgroundTask

from ..features import PROVIDERS, features
from ..security import TryLimit, client_ip
from ..session import clear_cookie, cookie_name, end_session, safe_next, set_cookie, start_session
from ..supabase import Auth, SupabaseError
from ..web import go, render
from .auth import BANNERS, email_error, form_page, password_error, text

router = APIRouter()
log = logging.getLogger("doto")

TOKEN = re.compile(r"[\w-]{10,200}")
emails_by_person = TryLimit(limit=3, window=900)
emails_by_address = TryLimit(limit=10, window=3600)


async def needs_email() -> None:
    if not (await features()).email:
        raise HTTPException(404)


async def send(ask, email: str) -> None:
    """Ask Supabase to send an email, after the page has already gone out.

    Doto never says whether an address has an account. Waiting for the answer
    would give it away, because sending takes longer than not sending.
    """
    try:
        await ask(email)
    except SupabaseError as error:
        log.warning("Supabase did not send an email: %s", error)


def too_many_emails(request: Request, email: str) -> bool:
    ip = client_ip(request)
    person = f"{ip} {email}"
    if emails_by_person.blocked(person) or emails_by_address.blocked(ip):
        return True
    emails_by_person.add(person)
    emails_by_address.add(ip)
    return False


# Forgotten password ----------------------------------------------------------


@router.get("/forgot")
async def forgot_page(request: Request):
    await needs_email()
    return render(request, "forgot.html")


@router.post("/forgot")
async def forgot(request: Request):
    await needs_email()
    email = text(await request.form(), "email").strip().lower()
    if problem := email_error(email):
        return render(request, "forgot.html", 422, email=email, error=problem)
    if too_many_emails(request, email):
        banner = ("bad", "timer", "Too many tries.", "Wait 15 minutes, then try again.")
        return render(request, "forgot.html", 429, email=email, banner=banner)
    response = render(
        request,
        "notice.html",
        symbol="send",
        title="Check your email",
        text=f"If {email} has an account, a reset link is on its way. Look in spam too.",
        again=("/forgot", "Send it again", {"email": email}),
        link=("Back to log in", "/login"),
    )
    response.background = BackgroundTask(send, Auth.recover, email)
    return response


def reset_link_expired(request: Request):
    return render(
        request,
        "notice.html",
        410,
        symbol="link-2-off",
        title="This reset link has expired",
        text="Reset links work once and only for a short time.",
        button=("Get a new link", "/forgot"),
        link=("Back to log in", "/login"),
    )


@router.get("/reset")
async def reset_page(request: Request, token_hash: str = ""):
    # Opening the link does not use it up, because some mail services open links to scan them.
    if not TOKEN.fullmatch(token_hash):
        return reset_link_expired(request)
    return render(request, "reset.html", token_hash=token_hash)


@router.post("/reset")
async def reset(request: Request):
    form = await request.form()
    token_hash, new = text(form, "token_hash"), text(form, "new")
    if not TOKEN.fullmatch(token_hash):
        return reset_link_expired(request)
    errors = {}
    if problem := password_error(new):
        errors["new"] = problem
    elif new != text(form, "again"):
        errors["again"] = "The two passwords do not match."
    if errors:
        return render(request, "reset.html", 422, token_hash=token_hash, errors=errors)

    try:
        tokens = await Auth.verify(token_hash, "recovery")
    except SupabaseError as error:
        if error.status >= 500 or error.status == 429:
            raise
        return reset_link_expired(request)
    try:
        await Auth.update_user(tokens["access_token"], password=new)
    except SupabaseError as error:
        if error.code == "weak_password":
            await Auth.log_out(tokens["access_token"])
            return render(
                request,
                "notice.html",
                422,
                symbol="shield-x",
                title="That password is too easy to guess",
                text="It was not saved. Get a new link and choose another password.",
                button=("Get a new link", "/forgot"),
            )
        # Choosing the password they already had is fine. They know it now.
        if error.code != "same_password":
            raise
    await Auth.log_out(tokens["access_token"], scope="global")
    response = go("/login?reason=password-changed")
    end_session(response)
    return response


# Confirming an email address -------------------------------------------------


@router.post("/resend")
async def resend(request: Request):
    await needs_email()
    email = text(await request.form(), "email").strip().lower()
    if email_error(email):
        return go("/signup")
    if too_many_emails(request, email):
        return await form_page(request, "login.html", 429, email=email, banner=BANNERS["too-many"])
    response = render(
        request,
        "notice.html",
        symbol="mail-check",
        title="Sent again",
        text=f"If {email} still needs confirming, a new link is on its way. Look in spam too.",
        again=("/resend", "Send it again", {"email": email}),
        link=("Back to log in", "/login"),
    )
    response.background = BackgroundTask(send, Auth.resend, email)
    return response


def confirm_link_expired(request: Request):
    return render(
        request,
        "notice.html",
        410,
        symbol="link-2-off",
        title="This link has expired",
        text="If you already confirmed your email, just log in. If not, logging in lets you ask "
        "for a new link.",
        button=("Log in", "/login"),
    )


@router.get("/confirm")
async def confirm_page(request: Request, token_hash: str = ""):
    if not TOKEN.fullmatch(token_hash):
        return confirm_link_expired(request)
    return render(
        request,
        "notice.html",
        symbol="badge-check",
        title="One last step",
        text="Confirm your email address to finish signing up.",
        form=("/confirm", "Confirm my email", {"token_hash": token_hash}),
    )


@router.post("/confirm")
async def confirm(request: Request):
    token_hash = text(await request.form(), "token_hash")
    if not TOKEN.fullmatch(token_hash):
        return confirm_link_expired(request)
    try:
        tokens = await Auth.verify(token_hash, "email")
    except SupabaseError as error:
        if error.status >= 500 or error.status == 429:
            raise
        return confirm_link_expired(request)
    return signed_in(request, tokens, is_new=True)


def signed_in(request: Request, tokens: dict, is_new: bool):
    target = safe_next(request.cookies.get(cookie_name("next")))
    response = go("/welcome" if is_new and target == "/lists" else target)
    start_session(response, tokens)
    clear_cookie(response, "next")
    clear_cookie(response, "pkce")
    return response


# Google and GitHub -----------------------------------------------------------


@router.get("/auth/callback")
async def callback(request: Request, code: str = ""):
    verifier = request.cookies.get(cookie_name("pkce"))
    if not code or not verifier:
        return not_signed_in(request)
    try:
        tokens = await Auth.exchange(code, verifier)
    except SupabaseError as error:
        if error.status >= 500:
            raise
        return not_signed_in(request)
    created = datetime.fromisoformat(tokens["user"]["created_at"])
    return signed_in(request, tokens, is_new=datetime.now(UTC) - created < timedelta(minutes=2))


def not_signed_in(request: Request):
    response = render(
        request,
        "notice.html",
        400,
        symbol="user-round-x",
        title="We could not sign you in",
        text="The sign-in was cancelled or did not finish. No account was changed.",
        button=("Try again", "/login"),
    )
    clear_cookie(response, "pkce")
    return response


@router.get("/auth/{provider}")
async def start(request: Request, provider: str, next: str = ""):
    if provider not in PROVIDERS or provider not in (await features()).providers:
        raise HTTPException(404)
    # The verifier stays in this browser, so a stolen code is no use anywhere else.
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    response = go(Auth.provider_url(provider, challenge))
    set_cookie(response, "pkce", verifier, 600)
    set_cookie(response, "next", safe_next(next), 600)
    return response
