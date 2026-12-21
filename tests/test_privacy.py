"""One person can never read or change another person's data."""

import uuid

import pytest


@pytest.fixture
def private(ada):
    list_id = ada.new_list("Ada's private list")
    return list_id, ada.add(list_id, "Ada's secret task")


def unchanged(ada, list_id):
    page = ada.get(f"/lists/{list_id}").text
    return (
        "Ada&#39;s private list" in page
        and "Ada&#39;s secret task" in page
        and ("1 task · 1 open" in page)
    )


def test_someone_elses_list_looks_like_no_list(ada, tobi, private):
    list_id, _ = private
    theirs, missing = tobi.get(f"/lists/{list_id}"), tobi.get(f"/lists/{uuid.uuid4()}")
    assert theirs.status_code == missing.status_code == 404
    assert "secret" not in theirs.text and "private" not in theirs.text
    assert "private" not in tobi.get("/lists").text


def test_someone_else_cannot_change_anything_through_the_app(ada, tobi, private):
    list_id, item = private
    own = tobi.new_list("Tobi's")
    tries = [
        (f"/lists/{list_id}/rename", {"name": "Hacked"}),
        (f"/lists/{list_id}/icon", {"icon": "car"}),
        (f"/lists/{list_id}/delete", {}),
        (f"/lists/{list_id}/items", {"text": "Hacked"}),
        (f"/lists/{list_id}/items/{item}/edit", {"text": "Hacked"}),
        (f"/lists/{list_id}/items/{item}/done", {"done": "yes"}),
        (f"/lists/{list_id}/items/{item}/delete", {}),
        (f"/lists/{own}/items/{item}/edit", {"text": "Hacked"}),
        (f"/lists/{own}/items/{item}/delete", {}),
    ]
    for path, fields in tries:
        assert tobi.submit(path, **fields).status_code == 404, path
    assert unchanged(ada, list_id)


def test_someone_else_cannot_go_round_the_app(ada, tobi, private):
    list_id, item = private
    keep = {"Prefer": "return=representation"}
    assert tobi.api("GET", f"lists?id=eq.{list_id}").json() == []
    assert tobi.api("GET", f"items?id=eq.{item}").json() == []
    assert tobi.api("GET", f"list_summaries?id=eq.{list_id}").json() == []
    changes = [("lists", list_id, {"name": "Hacked"}), ("items", item, {"text": "Hacked"})]
    for table, row, change in changes:
        path = f"{table}?id=eq.{row}"
        assert tobi.api("PATCH", path, json=change, headers=keep).json() == []
        assert tobi.api("DELETE", path, headers=keep).json() == []
    put = tobi.api("POST", "items", json={"list_id": list_id, "text": "Hacked"})
    assert put.status_code >= 400
    assert unchanged(ada, list_id)


def test_owner_cannot_be_changed(ada, tobi, private):
    list_id, item = private
    me = tobi.api("GET", "profiles?select=id").json()[0]["id"]
    for path in (f"lists?id=eq.{list_id}", f"items?id=eq.{item}"):
        assert ada.api("PATCH", path, json={"user_id": me}).status_code == 403
    forged = tobi.api("POST", "lists", json={"name": "Planted", "user_id": str(uuid.uuid4())})
    assert forged.status_code == 403


def test_people_only_see_their_own_profile(ada, tobi):
    assert [row["name"] for row in tobi.api("GET", "profiles").json()] == ["Tobi"]


@pytest.mark.parametrize("table", ["lists", "items", "profiles", "list_summaries"])
def test_signed_out_requests_get_nothing(visitor, ada, table):
    ada.new_list()
    answer = visitor.api("GET", table)
    assert answer.status_code == 401
    assert visitor.api("POST", "rpc/delete_my_account").status_code >= 400


def test_support_messages_cannot_be_read(ada, visitor):
    page = ada.submit(
        "/contact", email="a@example.com", topic="An idea", message="Please keep this private"
    )
    assert "Message sent" in page.text
    for person in (ada, visitor):
        assert person.api("GET", "support_messages").status_code in (401, 403)
