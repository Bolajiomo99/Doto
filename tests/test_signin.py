"""Password reset, email confirmation, and signing in with Google or GitHub."""

import base64
import hashlib
import re
import time
import uuid
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from app import features
from app.features import Features, read
from app.supabase import Auth, SupabaseError

from .conftest import PASSWORD

MAILBOX = "http://127.0.0.1:54324"  # where a local Supabase keeps the emails it "sends"
NEW = "a brand new password"
TOKEN = "t" * 56


@pytest.fixture
def switched_on(monkeypatch):
    monkeypatch.setattr(features, "_known", Features(True, ("google", "github")))
    monkeypatch.setattr(features, "_ask_after", float("inf"))


@pytest.fixture
def switched_off(monkeypatch):
    monkeypatch.setattr(features, "_known", Features())
    monkeypatch.setattr(features, "_ask_after", float("inf"))


def emailed_link(email: str, path: str) -> str:
    for _ in range(50):
        found = httpx.get(f"{MAILBOX}/api/v1/search", params={"query": f'to:"{email}"'}).json()
        for message in found["messages"]:
            html = httpx.get(f"{MAILBOX}/api/v1/message/{message['ID']}").json()["HTML"]
            if link := re.search(rf"{path}\?token_hash=[\w-]+", html):
                return link.group(0)
        time.sleep(0.1)
    pytest.fail(f"no email with a {path} link reached {email}")


def session_like(person) -> dict:
    return {
        "access_token": person.cookies["doto_access"],
        "refresh_token": person.cookies["doto_refresh"],
        "user": {"created_at": "2026-01-01T00:00:00.123456Z"},
    }


# What is switched on ---------------------------------------------------------


def test_nothing_is_offered_until_addresses_are_confirmed():
    both = {"google": True, "github": True}
    assert read({"mailer_autoconfirm": True, "external": both}) == Features()
    assert read({"external": both}) == Features()
    on = read({"mailer_autoconfirm": False, "external": {"google": False, "github": True}})
    assert on == Features(True, ("github",))


def test_buttons_show_only_when_switched_on(visitor, switched_off):
    page = visitor.get("/login")
    assert "/auth/google" not in page.text and "/forgot" not in page.text
    for path in ("/forgot", "/auth/google", "/auth/github"):
        assert visitor.get(path).status_code == 404


def test_buttons_are_on_both_pages(visitor, switched_on):
    for path in ("/login", "/signup"):
        page = visitor.get(path, params={"next": "/today"})
        assert "/auth/google?next=/today" in page.text
        assert "/auth/github?next=/today" in page.text
    assert "/forgot" in visitor.get("/login").text


# Password reset --------------------------------------------------------------


def test_reset_a_forgotten_password(ada, visitor, switched_on):
    page = visitor.submit("/forgot", email=ada.email.upper())
    assert "Check your email" in page.text
    link = emailed_link(ada.email, "/reset")

    # Opening the link, as a mail scanner might, does not use it up.
    for _ in range(2):
        assert "Set a new password" in visitor.get(link).text
    token = link.split("=")[1]
    page = visitor.submit("/reset", token_hash=token, new=NEW, again="something else")
    assert "The two passwords do not match." in page.text
    page = visitor.submit("/reset", token_hash=token, new="short", again="short")
    assert "Use at least 8 characters." in page.text
    page = visitor.submit("/reset", token_hash=token, new=NEW, again=NEW)
    assert page.url.path == "/login" and "Password changed." in page.text

    page = visitor.submit("/reset", token_hash=token, new=PASSWORD, again=PASSWORD)
    assert page.status_code == 410 and "This reset link has expired" in page.text
    assert visitor.submit("/login", email=ada.email, password=PASSWORD).status_code == 422
    assert visitor.submit("/login", email=ada.email, password=NEW).url.path == "/lists"
    # Whoever was logged in before the reset cannot renew their session.
    ada.cookies.set("doto_access", "gone", domain="testserver.local", path="/")
    assert ada.get("/lists").url.path == "/login"


def test_forgot_looks_the_same_for_known_and_unknown_emails(ada, visitor, switched_on):
    pages = []
    for email in (ada.email, f"{uuid.uuid4().hex}@example.com"):
        page = visitor.submit("/forgot", email=email)
        pages.append((page.status_code, page.text.replace(email, "EMAIL")))
    assert pages[0] == pages[1]


def test_forgot_hides_a_refusal_from_supabase(visitor, switched_on, monkeypatch):
    async def refuse(_):
        raise SupabaseError(429, "over_email_send_rate_limit")

    monkeypatch.setattr(Auth, "recover", refuse)
    page = visitor.submit("/forgot", email="ada@example.com")
    assert page.status_code == 200 and "Check your email" in page.text


def test_forgot_needs_an_email_and_has_a_limit(visitor, switched_on, monkeypatch):
    async def nothing(_):
        pass

    monkeypatch.setattr(Auth, "recover", nothing)
    assert "Enter a full email" in visitor.submit("/forgot", email="ada").text
    for _ in range(3):
        assert visitor.submit("/forgot", email="ada@example.com").status_code == 200
    page = visitor.submit("/forgot", email="ada@example.com")
    assert page.status_code == 429 and "Too many tries." in page.text


@pytest.mark.parametrize("token", ["", "short", "<script>alert(1)</script>", TOKEN + "'"])
def test_broken_links_say_so(visitor, token):
    for path in ("/reset", "/confirm"):
        page = visitor.get(path, params={"token_hash": token})
        assert page.status_code == 410
        assert "<script>alert" not in page.text


def test_a_made_up_token_is_refused(visitor):
    assert visitor.submit("/reset", token_hash=TOKEN, new=NEW, again=NEW).status_code == 410
    assert visitor.submit("/confirm", token_hash=TOKEN).status_code == 410
    assert not visitor.cookies.get("doto_access")


# Confirming an address -------------------------------------------------------


def test_sign_up_waits_for_the_email(visitor, tobi, switched_on, monkeypatch):
    async def wait(*_):
        return {"id": str(uuid.uuid4()), "identities": [{"provider": "email"}]}

    async def verify(token_hash, kind):
        assert (token_hash, kind) == (TOKEN, "email")
        return session_like(tobi)

    monkeypatch.setattr(Auth, "sign_up", wait)
    monkeypatch.setattr(Auth, "verify", verify)
    page = visitor.submit(
        "/signup", name="Ada", email="ada@example.com", password=PASSWORD, next="/today"
    )
    assert "Check your email" in page.text and not visitor.cookies.get("doto_access")
    assert "Confirm my email" in visitor.get(f"/confirm?token_hash={TOKEN}").text
    assert not visitor.cookies.get("doto_access")
    assert visitor.submit("/confirm", token_hash=TOKEN).url.path == "/today"
    assert visitor.cookies.get("doto_access")


def test_log_in_before_confirming_offers_the_link_again(visitor, switched_on, monkeypatch):
    sent = []

    async def refuse(*_):
        raise SupabaseError(400, "email_not_confirmed")

    async def resend(email):
        sent.append(email)

    monkeypatch.setattr(Auth, "log_in", refuse)
    monkeypatch.setattr(Auth, "resend", resend)
    page = visitor.submit("/login", email="ada@example.com", password=PASSWORD)
    assert "Confirm your email first." in page.text and 'action="/resend"' in page.text
    assert "Sent again" in visitor.submit("/resend", email="ada@example.com").text
    assert sent == ["ada@example.com"]


# Google and GitHub -----------------------------------------------------------


@pytest.mark.parametrize("provider", ["google", "github"])
def test_sign_in_with_a_provider(visitor, tobi, switched_on, monkeypatch, provider):
    page = visitor.get(f"/auth/{provider}?next=/today", follow_redirects=False)
    target = urlsplit(page.headers["location"])
    query = {key: value[0] for key, value in parse_qs(target.query).items()}
    assert target.path == "/auth/v1/authorize"
    assert query["provider"] == provider
    assert query["redirect_to"].endswith("/auth/callback")

    async def exchange(code, verifier):
        digest = hashlib.sha256(verifier.encode()).digest()
        assert code == "the-code"
        assert base64.urlsafe_b64encode(digest).decode().rstrip("=") == query["code_challenge"]
        return session_like(tobi)

    monkeypatch.setattr(Auth, "exchange", exchange)
    assert visitor.get("/auth/callback?code=the-code").url.path == "/today"
    assert not visitor.cookies.get("doto_pkce")
    # The same address again, for example from the history, does nothing.
    assert visitor.get("/auth/callback?code=the-code").status_code == 400


def test_cancelled_or_forged_sign_in(visitor, switched_on):
    page = visitor.get("/auth/callback?code=stolen")
    assert page.status_code == 400 and "We could not sign you in" in page.text
    visitor.get("/auth/google", follow_redirects=False)
    assert visitor.get("/auth/callback?error=access_denied").status_code == 400
    visitor.get("/auth/google", follow_redirects=False)
    assert visitor.get(f"/auth/callback?code={uuid.uuid4()}").status_code == 400
    assert not visitor.cookies.get("doto_access")


def test_sign_in_never_leads_to_another_site(visitor, switched_on):
    visitor.get("/auth/google?next=https://evil.example", follow_redirects=False)
    assert "evil" not in str(visitor.cookies)
    assert visitor.get("/auth/evil").status_code == 404


def test_deleting_without_a_password_needs_a_fresh_log_in(tobi, switched_on, monkeypatch):
    from app import session

    real = session.check_token
    logged_in = time.time()

    async def with_google(token):
        claims = await real(token)
        amr = [{"method": "oauth", "timestamp": logged_in}]
        return claims and {**claims, "app_metadata": {"providers": ["google"]}, "amr": amr}

    monkeypatch.setattr(session, "check_token", with_google)
    assert "You log in with Google" in tobi.get("/settings/security").text
    logged_in -= 3600
    page = tobi.submit("/settings/delete-account", confirm="DELETE")
    assert "Make sure it is you" in page.text and "/auth/google?next=" in page.text
    logged_in += 3600
    assert "Type DELETE" in tobi.submit("/settings/delete-account", confirm="no").text
    page = tobi.submit("/settings/delete-account", confirm="DELETE")
    assert "Your account is deleted" in page.text
