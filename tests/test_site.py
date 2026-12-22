import re

import pytest

from app import supabase

PUBLIC = [
    "/", "/features", "/about", "/help", "/help/make-a-list", "/contact", "/privacy", "/terms",
    "/login", "/signup",
]  # fmt: skip


@pytest.mark.parametrize("path", PUBLIC)
def test_public_pages(visitor, path):
    page = visitor.get(path)
    assert page.status_code == 200
    assert page.text.count("<h1") == 1
    assert "default-src 'none'" in page.headers["content-security-policy"]
    assert "style=" not in page.text  # the policy above would block it


@pytest.mark.parametrize("path", ["/login", "/signup", "/contact", "/logout"])
def test_forms_need_their_token(visitor, path):
    assert visitor.post(path, data={"email": "a@example.com"}).status_code == 403
    visitor.get("/login")
    assert visitor.post(path, data={"csrf": "0" * 64}).status_code == 403


def test_a_token_from_another_browser_is_refused(ada, visitor):
    visitor.get("/login")
    page = visitor.post("/login", data={"csrf": ada.token(), "email": "a@example.com"})
    assert page.status_code == 403


def test_every_icon_used_exists(ada):
    list_id = ada.new_list()
    ada.add(list_id, "Task")
    names = set(re.findall(r'id="([^"]+)"', ada.get("/static/icons.svg").text))
    pages = [*PUBLIC, "/lists", f"/lists/{list_id}?dialog=icon", "/settings", "/settings/data"]
    for path in pages:
        used = set(re.findall(r'icons\.svg[^"#]*#([^"]+)"', ada.get(path).text))
        assert used <= names, (path, used - names)


def test_pages_are_never_cached(ada):
    assert ada.get("/lists").headers["cache-control"] == "no-store"


def test_help_search(visitor):
    assert "Your data" in visitor.get("/help?q=delete+account").text
    assert "No match for" in visitor.get("/help?q=zebra").text


def test_contact_checks_every_field(visitor):
    page = visitor.submit("/contact", email="", topic="", message="")
    for message in ("Enter your email", "Choose what it is about.", "Write your message."):
        assert message in page.text


def test_database_check_asks_the_database(visitor, monkeypatch):
    monkeypatch.setattr(supabase, "_check_after", 0.0)
    page = visitor.get("/health/database")
    assert (page.status_code, page.text) == (200, "database ok")


def test_database_check_notices_a_database_that_is_down(visitor, monkeypatch):
    asked = []

    async def down(*_, **__):
        asked.append(1)
        raise supabase.SupabaseError(503, "unreachable")

    monkeypatch.setattr(supabase, "_send", down)
    monkeypatch.setattr(supabase, "_check_after", 0.0)
    monkeypatch.setattr(supabase, "_answered", True)
    assert visitor.get("/health/database").status_code == 503
    assert visitor.get("/health/database").status_code == 503
    assert len(asked) == 1  # not once per visit
