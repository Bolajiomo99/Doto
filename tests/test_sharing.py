"""Sharing a list opens that list, to that person, and nothing else."""

import re
import uuid

import pytest

KEEP = {"Prefer": "return=representation"}


def me(person) -> str:
    return person.api("GET", "rpc/list_people", params={"in_list": person.new_list("Me")}).json()[
        0
    ]["user_id"]


@pytest.fixture
def study(ada):
    list_id = ada.new_list("Study")
    return list_id, ada.add(list_id, "Read chapter one")


def test_an_editor_can_do_everything_with_tasks(ada, tobi, study):
    list_id, item = study
    ada.share(list_id, tobi)
    page = tobi.get("/lists").text
    assert "Shared with me" in page and "can edit" in page
    added = tobi.add(list_id, "Added by Tobi")
    where = f"/lists/{list_id}/items/{item}"
    assert tobi.submit(f"{where}/edit", text="Read chapter two").status_code == 200
    assert tobi.submit(f"{where}/due", pick="today").status_code == 200
    assert "Read chapter two" in tobi.get("/today").text
    tobi.submit(f"/lists/{list_id}/order", ids=f"{added},{item}")
    tobi.submit(f"{where}/done", done="yes")
    page = ada.get(f"/lists/{list_id}").text
    assert "Read chapter two" in page and "Added by Tobi" in page and "2 tasks · 1 open" in page
    page = tobi.submit(f"/lists/{list_id}/items/{added}/delete").text
    undo = re.search(r'name="undo" value="([^"]+)"', page).group(1)
    assert "Added by Tobi" in tobi.submit("/undo", undo=undo).text
    assert "1 task cleared" in tobi.submit(f"/lists/{list_id}/clear").text


def test_an_editor_cannot_change_the_list_itself(ada, tobi, study):
    list_id, _ = study
    ada.share(list_id, tobi)
    for path, fields in [
        ("rename", {"name": "Mine now"}),
        ("icon", {"icon": "car"}),
        ("delete", {}),
        ("share", {"email": "someone@example.com"}),
    ]:
        assert tobi.submit(f"/lists/{list_id}/{path}", **fields).status_code == 404, path
    path = f"lists?id=eq.{list_id}"
    assert tobi.api("PATCH", path, json={"name": "Mine"}, headers=KEEP).json() == []
    assert tobi.api("DELETE", path, headers=KEEP).json() == []
    hers = {"list_id": list_id, "email": "x@example.com", "token_hash": "a" * 64}
    assert tobi.api("POST", "list_invites", json=hers).status_code == 403
    assert "Study" in ada.get(f"/lists/{list_id}").text


def test_a_viewer_can_only_look(ada, tobi, study):
    list_id, item = study
    ada.submit(f"/lists/{list_id}/items/{item}/due", pick="today")
    ada.share(list_id, tobi, "view")
    page = tobi.get(f"/lists/{list_id}").text
    assert "Read chapter one" in page and "You can see this list." in page
    assert 'name="text"' not in page and "/done" not in page and "Edit task" not in page
    assert "Read chapter one" in tobi.get("/today").text
    assert "/done" not in tobi.get("/today").text
    where = f"/lists/{list_id}/items"
    for path, fields in [
        (where, {"text": "No"}),
        (f"{where}/{item}/edit", {"text": "No"}),
        (f"{where}/{item}/done", {"done": "yes"}),
        (f"{where}/{item}/due", {"pick": "none"}),
        (f"{where}/{item}/delete", {}),
    ]:
        assert tobi.submit(path, **fields).status_code == 404, path
    tobi.submit(f"/lists/{list_id}/clear")
    tobi.submit("/today/catch-up")
    row = f"items?id=eq.{item}"
    assert tobi.api("PATCH", row, json={"text": "No"}, headers=KEEP).json() == []
    assert tobi.api("DELETE", row, headers=KEEP).json() == []
    add = tobi.api("POST", "items", json={"list_id": list_id, "text": "No"})
    assert add.status_code == 403
    page = ada.get(f"/lists/{list_id}").text
    assert "Read chapter one" in page and "1 task · 1 open" in page


def test_sharing_one_list_opens_nothing_else(ada, tobi, musa, study):
    list_id, _ = study
    other = ada.new_list("Private")
    ada.add(other, "Secret")
    ada.share(list_id, tobi)
    assert tobi.get(f"/lists/{other}").status_code == 404
    assert "Secret" not in tobi.api("GET", "items").text
    assert musa.get(f"/lists/{list_id}").status_code == 404
    assert musa.api("GET", "items").json() == []
    assert musa.api("GET", "list_members").json() == []
    assert musa.api("GET", "list_invites?select=id").json() == []
    assert musa.api("POST", "rpc/list_people", json={"in_list": list_id}).json() == []
    # Tobi sees the owner. Ada's other people are none of Tobi's business.
    ada.share(list_id, musa, "view")
    seen = tobi.api("POST", "rpc/list_people", json={"in_list": list_id}).json()
    assert [each["name"] for each in seen] == ["Ada", "Tobi"]
    assert [each["name"] for each in tobi.api("GET", "profiles").json()] != ["Musa"]
    assert len(ada.api("POST", "rpc/list_people", json={"in_list": list_id}).json()) == 3
    assert [each["name"] for each in ada.api("GET", "profiles").json()] == ["Ada"]


def test_nobody_can_let_themselves_in(ada, tobi, study):
    list_id, _ = study
    mine = me(tobi)
    row = {"list_id": list_id, "user_id": mine, "can_edit": True}
    assert tobi.api("POST", "list_members", json=row).status_code == 403
    ada.share(list_id, tobi, "view")
    path = f"list_members?list_id=eq.{list_id}"
    up = tobi.api("PATCH", path, json={"can_edit": True}, headers=KEEP)
    assert up.json() == []
    assert tobi.submit(f"/lists/{list_id}/people/{mine}/role", role="edit").status_code == 404


def test_a_link_works_once_and_only_for_its_address(ada, tobi, musa, study):
    list_id, _ = study
    link = ada.invite(list_id, tobi)
    page = musa.get(link)
    assert "for another email address" in page.text and "Study" not in page.text
    assert musa.submit(link, answer="yes").status_code == 404
    assert "Ada invited you to Study" in tobi.get(link).text
    assert ada.get(link).url.path == f"/lists/{list_id}"
    assert tobi.submit(link, answer="yes").url.path == f"/lists/{list_id}"
    assert tobi.get(link).status_code == 404
    assert tobi.submit(link, answer="yes").status_code == 404


def test_links_stop_working(ada, tobi, study):
    list_id, _ = study
    first, second = ada.invite(list_id, tobi), ada.invite(list_id, tobi)
    assert tobi.get(first).status_code == 404
    page = ada.get(f"/lists/{list_id}?dialog=share").text
    assert tobi.email in page and second not in page
    ada.submit(re.search(rf"/lists/{list_id}/invites/[\w-]+/cancel", page).group(0))
    assert tobi.get(second).status_code == 404
    third = ada.invite(list_id, tobi)
    assert tobi.submit(third, answer="no").url.path == "/lists"
    assert tobi.get(third).status_code == 404
    assert tobi.get(f"/lists/{list_id}").status_code == 404
    assert tobi.get(f"/join/{uuid.uuid4().hex}").status_code == 404


def test_the_fingerprint_of_a_link_cannot_be_read(ada, tobi, study):
    ada.invite(study[0], tobi)
    assert ada.api("GET", "list_invites?select=token_hash").status_code == 403


def test_changing_removing_and_leaving(ada, tobi, study):
    list_id, item = study
    who = me(tobi)
    ada.share(list_id, tobi, "view")
    assert "can view" in ada.get(f"/lists/{list_id}?dialog=share").text
    ada.submit(f"/lists/{list_id}/people/{who}/role", role="edit")
    tobi.add(list_id, "Tobi was here")
    assert "will lose access" in ada.get(f"/lists/{list_id}?dialog=remove-person&item={who}").text
    ada.submit(f"/lists/{list_id}/people/{who}/remove")
    assert tobi.get(f"/lists/{list_id}").status_code == 404
    assert tobi.submit(f"/lists/{list_id}/items/{item}/done", done="yes").status_code == 404
    assert "Tobi was here" in ada.get(f"/lists/{list_id}").text
    ada.share(list_id, tobi)
    assert "Leave this list?" in tobi.get(f"/lists/{list_id}?dialog=leave").text
    assert tobi.submit(f"/lists/{list_id}/leave").url.path == "/lists"
    assert tobi.get(f"/lists/{list_id}").status_code == 404


@pytest.mark.parametrize(
    ("email", "message"),
    [
        ("", "Enter your email address."),
        ("tobi@example", "Enter a full email"),
        ("own", "your own email"),
        ("member", "already on this list"),
    ],
)
def test_invitations_that_cannot_be_made(ada, tobi, study, email, message):
    if email == "member":
        ada.share(study[0], tobi)
    address = {"own": ada.email, "member": tobi.email}.get(email, email)
    page = ada.submit(f"/lists/{study[0]}/share", email=address, role="edit")
    assert page.status_code == 422 and message in page.text


def test_someone_new_signs_up_from_a_link(ada, visitor, study):
    visitor.email = f"{uuid.uuid4().hex}@example.com"
    link = ada.invite(study[0], visitor)
    page = visitor.get(link)
    assert page.url.path == "/login" and "You have an invitation." in page.text
    onward = re.search(r'href="(/signup\?next=[^"]+)"', page.text).group(1)
    assert f'name="next" value="{link}"' in visitor.get(onward).text
    page = visitor.submit(
        "/signup", name="New", email=visitor.email, password="a long enough password", next=link
    )
    assert "Ada invited you to Study" in page.text


def test_deleting_accounts(ada, tobi, study):
    list_id, _ = study
    ada.share(list_id, tobi)
    tobi.add(list_id, "Stays behind")
    password = "a long enough password"
    assert "your 0 lists and 0 tasks" in tobi.get("/settings/data?dialog=delete").text
    tobi.submit("/settings/delete-account", confirm="DELETE", password=password)
    page = ada.get(f"/lists/{list_id}").text
    assert "Stays behind" in page and "Shared with" not in page


@pytest.mark.parametrize("table", ["list_members", "list_invites"])
def test_signed_out_requests_get_nothing(visitor, table):
    assert visitor.api("GET", table).status_code == 401
    for name in ("list_people", "open_invite", "answer_invite"):
        assert visitor.api("POST", f"rpc/{name}", json={}).status_code >= 400
