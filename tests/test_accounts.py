import time

import jwt
import pytest

from app.session import safe_next

from .conftest import PASSWORD


def test_sign_up_then_log_out_then_log_in(ada):
    assert ada.get("/lists").status_code == 200
    page = ada.submit("/logout")
    assert "You are logged out" in page.text
    assert not ada.cookies.get("doto_access")
    page = ada.submit("/login", email=ada.email.upper(), password=PASSWORD, remember="on")
    assert page.url.path == "/lists"


def test_empty_sign_up_names_every_field(visitor):
    page = visitor.submit("/signup", name=" ", email="", password="")
    assert page.status_code == 422
    for message in ("Enter your name.", "Enter your email address.", "Choose a password."):
        assert message in page.text


@pytest.mark.parametrize("email", ["ada", "ada@example", "a b@example.com", "ada@@example.com"])
def test_sign_up_needs_a_full_email(visitor, email):
    page = visitor.submit("/signup", name="Ada", email=email, password=PASSWORD)
    assert "Enter a full email" in page.text


def test_sign_up_password_length(visitor):
    page = visitor.submit("/signup", name="Ada", email="ada@example.com", password="short")
    assert "Use at least 8 characters." in page.text
    page = visitor.submit("/signup", name="Ada", email="ada@example.com", password="x" * 73)
    assert "Use at most 72 characters." in page.text


def test_duplicate_account(ada, visitor):
    page = visitor.submit("/signup", name="Eve", email=ada.email, password=PASSWORD)
    assert page.status_code == 422
    assert "This email already has an account." in page.text


def test_wrong_details_look_the_same_for_known_and_unknown_emails(ada, visitor):
    for email in (ada.email, "nobody@example.com"):
        page = visitor.submit("/login", email=email, password="not the password")
        assert page.status_code == 422
        assert "Email or password is wrong." in page.text


def test_empty_login(visitor):
    page = visitor.submit("/login", email="", password="")
    assert "Enter your email address." in page.text
    assert "Enter your password." in page.text


def test_too_many_wrong_passwords(ada, visitor):
    for _ in range(8):
        visitor.submit("/login", email=ada.email, password="wrong wrong")
    page = visitor.submit("/login", email=ada.email, password=PASSWORD)
    assert page.status_code == 429
    assert "Too many tries." in page.text


@pytest.mark.parametrize(
    "path", ["/lists", "/lists/8b1f0d8e-0000-4000-8000-000000000000", "/settings", "/welcome"]
)
def test_signed_out_people_go_to_login(visitor, path):
    page = visitor.get(path, follow_redirects=False)
    assert page.status_code == 303
    assert page.headers["location"].startswith("/login")


def test_login_returns_to_the_page_that_was_asked_for(ada, visitor):
    list_id = ada.new_list()
    page = visitor.submit(
        "/login", email=ada.email, password=PASSWORD, next=f"/lists/{list_id}", remember="on"
    )
    assert page.url.path == f"/lists/{list_id}"


@pytest.mark.parametrize(
    "target", ["https://evil.example", "//evil.example", "/\\evil.example", "/\n/evil", "", None]
)
def test_login_never_sends_people_to_another_site(target):
    assert safe_next(target) == "/lists"


def test_a_forged_token_is_refused(ada, visitor):
    claims = jwt.decode(ada.cookies["doto_access"], options={"verify_signature": False})
    claims["exp"] = int(time.time()) + 3600
    for forged in (
        jwt.encode(claims, "x" * 40, algorithm="HS256"),
        jwt.encode(claims, None, algorithm="none"),
    ):
        visitor.cookies.set("doto_access", forged)
        page = visitor.get("/lists", follow_redirects=False)
        assert page.headers["location"].startswith("/login")


def test_session_renews_itself(ada):
    ada.cookies.set("doto_access", "gone", domain="testserver.local", path="/")
    page = ada.get("/lists", follow_redirects=False)
    assert page.status_code == 200
    assert "doto_access=" in page.headers["set-cookie"]


def test_cookies_are_hidden_from_scripts(ada, visitor):
    page = visitor.submit("/login", False, email=ada.email, password=PASSWORD, remember="on")
    cookies = [c for c in page.headers.get_list("set-cookie") if "doto_access" in c]
    assert cookies
    assert all("HttpOnly" in c and "samesite=lax" in c.lower() for c in cookies)
    assert PASSWORD not in page.text + str(page.headers)


def test_without_remember_the_session_ends_with_the_browser(ada, visitor):
    page = visitor.submit("/login", False, email=ada.email, password=PASSWORD)
    cookie = next(c for c in page.headers.get_list("set-cookie") if "doto_refresh" in c)
    assert "max-age" not in cookie.lower()


def test_change_name(ada):
    page = ada.submit("/settings/profile", name="Ada  Obi")
    assert "Profile saved" in page.text
    assert 'value="Ada Obi"' in page.text


def test_change_password(ada, visitor):
    page = ada.submit("/settings/password", current="nope", new="another password", again="other")
    assert "That is not your current password." in page.text
    assert "The two passwords do not match." in page.text
    new = "another password"
    page = ada.submit("/settings/password", current=PASSWORD, new=new, again=new)
    assert "Password changed." in page.text
    assert visitor.submit("/login", email=ada.email, password=PASSWORD).status_code == 422
    assert visitor.submit("/login", email=ada.email, password=new).url.path == "/lists"


def test_delete_account_removes_everything(ada, visitor):
    list_id = ada.new_list()
    ada.add(list_id, "Pack")
    page = ada.submit("/settings/delete-account", confirm="delete", password=PASSWORD)
    assert "Type DELETE" in page.text
    page = ada.submit("/settings/delete-account", confirm="DELETE", password="wrong password")
    assert "not your current password" in page.text
    old_token = ada.cookies["doto_access"]
    page = ada.submit("/settings/delete-account", confirm="DELETE", password=PASSWORD)
    assert "Your account is deleted" in page.text
    assert visitor.submit("/login", email=ada.email, password=PASSWORD).status_code == 422
    ada.cookies.set("doto_access", old_token)
    assert ada.api("GET", "lists").json() == []
    assert ada.api("GET", "profiles").json() == []
