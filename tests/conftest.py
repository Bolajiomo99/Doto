"""The tests drive the real app against a real Supabase, usually `supabase start`.

They create throwaway accounts, so they refuse to run against anything that is
not on this machine.
"""

import os
import re
import uuid

import pytest

os.environ.setdefault("APP_SECRET_KEY", "only-for-tests-only-for-tests-only-for-tests")
os.environ.setdefault("SUPABASE_URL", "http://127.0.0.1:54321")

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.routes import auth, public, signin  # noqa: E402
from app.routes import settings as settings_routes  # noqa: E402
from app.routes import share as share_routes  # noqa: E402

if not re.match(r"https?://(localhost|127\.0\.0\.1)[:/]", get_settings().supabase_url + "/"):
    pytest.exit("SUPABASE_URL is not on this machine. Tests only run against a local Supabase.")

PASSWORD = "a long enough password"


class Person(TestClient):
    """A browser with its own cookies."""

    email = ""

    def token(self) -> str:
        if not self.cookies.get("doto_csrf"):
            self.get("/login")
        page = self.get("/contact")
        return re.search(r'name="csrf" value="([0-9a-f]+)"', page.text).group(1)

    def submit(self, path: str, follow: bool = True, **fields):
        fields["csrf"] = self.token()
        return self.post(path, data=fields, follow_redirects=follow)

    def sign_up(self, name: str = "Ada") -> "Person":
        self.email = f"{uuid.uuid4().hex}@example.com"
        page = self.submit("/signup", name=name, email=self.email, password=PASSWORD)
        assert page.url.path == "/welcome", page.text
        return self

    def new_list(self, name: str = "Study") -> str:
        page = self.submit("/lists", name=name, icon="book-open")
        assert page.status_code == 200, page.text
        return page.url.path.rsplit("/", 1)[1]

    def add(self, list_id: str, text: str) -> str:
        page = self.submit(f"/lists/{list_id}/items", text=text)
        assert page.status_code == 200, page.text
        rows = self.api("GET", f"items?select=id,text&list_id=eq.{list_id}").json()
        return next(row["id"] for row in rows if row["text"] == text)

    def invite(self, list_id: str, other: "Person", role: str = "edit") -> str:
        """Invite someone and give back the path of their link."""
        page = self.submit(f"/lists/{list_id}/share", email=other.email, role=role)
        assert page.status_code == 200, page.text
        return re.search(r"/join/[\w-]+", page.text).group(0)

    def share(self, list_id: str, other: "Person", role: str = "edit") -> None:
        page = other.submit(self.invite(list_id, other, role), answer="yes")
        assert page.url.path == f"/lists/{list_id}", page.text

    def api(self, method: str, path: str, **kwargs):
        """Go round the app and call Supabase directly, as an attacker would."""
        import httpx

        headers = {"apikey": get_settings().supabase_publishable_key, **kwargs.pop("headers", {})}
        if token := self.cookies.get("doto_access"):
            headers["Authorization"] = f"Bearer {token}"
        url = f"{get_settings().supabase_url}/rest/v1/{path}"
        return httpx.request(method, url, headers=headers, **kwargs)


@pytest.fixture(scope="session", autouse=True)
def running_app():
    with TestClient(app) as running:
        yield running


@pytest.fixture(autouse=True)
def no_limits_between_tests():
    limits = (
        auth.login_by_person,
        auth.login_by_address,
        auth.signup_by_address,
        public.messages_by_address,
        settings_routes.password_checks,
        share_routes.invites_by_person,
        signin.emails_by_person,
        signin.emails_by_address,
    )
    for limit in limits:
        limit._tries.clear()


@pytest.fixture
def visitor(running_app):
    person = Person(app)
    person.portal = running_app.portal  # one event loop, so connections can be shared
    return person


@pytest.fixture
def ada(running_app):
    person = Person(app)
    person.portal = running_app.portal
    return person.sign_up("Ada")


@pytest.fixture
def tobi(running_app):
    person = Person(app)
    person.portal = running_app.portal
    return person.sign_up("Tobi")


@pytest.fixture
def musa(running_app):
    person = Person(app)
    person.portal = running_app.portal
    return person.sign_up("Musa")
