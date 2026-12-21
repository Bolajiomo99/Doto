import re
from datetime import UTC, datetime, timedelta

import pytest

TODAY = datetime.now(UTC).date()


def order_of(person, list_id, show="all"):
    page = person.get(f"/lists/{list_id}?show={show}").text
    return re.findall(r'<span class="words">([^<]+)</span>', page)


def due(person, list_id, item_id, day=None, **fields):
    if day:
        fields["due_on"] = day.isoformat()
    return person.submit(f"/lists/{list_id}/items/{item_id}/due", **fields)


def test_set_change_and_remove_a_due_date(ada):
    list_id = ada.new_list()
    item = ada.add(list_id, "Essay")
    assert "Due </span>Today" in due(ada, list_id, item, pick="today").text
    assert "Due </span>Tomorrow" in due(ada, list_id, item, TODAY + timedelta(days=1)).text
    assert 'class="chip' not in due(ada, list_id, item, pick="none").text


def test_overdue_stands_out_until_it_is_done(ada):
    list_id = ada.new_list()
    item = ada.add(list_id, "Essay")
    assert "Overdue, " in due(ada, list_id, item, TODAY - timedelta(days=2)).text
    page = ada.submit(f"/lists/{list_id}/items/{item}/done", done="yes")
    assert "Overdue" not in page.text


@pytest.mark.parametrize("value", ["", "soon", "2026-02-31", "0001-01-01"])
def test_a_bad_date_is_explained(ada, value):
    list_id = ada.new_list()
    item = ada.add(list_id, "Essay")
    page = ada.submit(f"/lists/{list_id}/items/{item}/due", due_on=value)
    assert page.status_code == 422
    assert "Choose a" in page.text


def test_today_gathers_every_list(ada):
    study, home = ada.new_list("Study"), ada.new_list("Home")
    for list_id, words, days in [(study, "Late", -1), (home, "Now", 0), (study, "Soon", 3),
                                 (home, "Far off", 30)]:  # fmt: skip
        due(ada, list_id, ada.add(list_id, words), TODAY + timedelta(days=days))
    page = ada.get("/today").text
    assert page.index("Late") < page.index("Now") < page.index("Soon")
    assert "Far off" not in page
    assert "1 task is overdue." in page
    page = ada.submit("/today/catch-up").text
    assert "1 task moved to today" in page
    assert "Overdue" not in page


def test_ticking_on_today_stays_there_and_fills_completed(ada):
    list_id = ada.new_list()
    item = ada.add(list_id, "Essay")
    due(ada, list_id, item, pick="today")
    page = ada.submit(f"/lists/{list_id}/items/{item}/done", done="yes", **{"from": "today"})
    assert page.url.path == "/today"
    assert "Nothing due today" in page.text
    assert "Essay" in ada.get("/completed").text


def test_filters(ada):
    list_id = ada.new_list()
    ada.add(list_id, "Open one")
    done = ada.add(list_id, "Done one")
    ada.submit(f"/lists/{list_id}/items/{done}/done", done="yes")
    assert order_of(ada, list_id) == ["Open one", "Done one"]
    assert order_of(ada, list_id, "open") == ["Open one"]
    assert order_of(ada, list_id, "done") == ["Done one"]


def test_clear_completed_keeps_open_tasks(ada):
    list_id = ada.new_list()
    ada.add(list_id, "Open one")
    for words in ("Done one", "Done two"):
        ada.submit(f"/lists/{list_id}/items/{ada.add(list_id, words)}/done", done="yes")
    assert "Clear 2 completed tasks?" in ada.get(f"/lists/{list_id}?show=done&dialog=clear").text
    assert "2 tasks cleared" in ada.submit(f"/lists/{list_id}/clear").text
    assert order_of(ada, list_id) == ["Open one"]


def test_reorder(ada):
    list_id = ada.new_list()
    a, b, c = (ada.add(list_id, words) for words in "abc")
    ada.submit(f"/lists/{list_id}/order", ids=f"{c},{a},{b}")
    assert order_of(ada, list_id) == ["c", "a", "b"]
    ada.submit(f"/lists/{list_id}/items/{b}/move", way="up")
    assert order_of(ada, list_id) == ["c", "b", "a"]
    ada.submit(f"/lists/{list_id}/items/{c}/move", way="down")
    assert order_of(ada, list_id) == ["b", "c", "a"]
    ada.add(list_id, "d")
    assert order_of(ada, list_id) == ["b", "c", "a", "d"]


def test_undo_puts_a_task_back_where_it_was(ada):
    list_id = ada.new_list()
    ids = [ada.add(list_id, words) for words in "abc"]
    due(ada, list_id, ids[0], pick="today")
    page = ada.submit(f"/lists/{list_id}/items/{ids[0]}/delete")
    undo = re.search(r'name="undo" value="([^"]+)"', page.text).group(1)
    page = ada.submit("/undo", undo=undo)
    assert order_of(ada, list_id) == ["a", "b", "c"]
    assert "Due </span>Today" in page.text


def test_nobody_else_can_plan_your_tasks(ada, tobi):
    list_id = ada.new_list()
    a, b = ada.add(list_id, "a"), ada.add(list_id, "b")
    assert due(tobi, list_id, a, pick="today").status_code == 404
    assert tobi.submit(f"/lists/{list_id}/items/{b}/move", way="up").status_code == 404
    tobi.submit(f"/lists/{list_id}/order", ids=f"{b},{a}")
    tobi.api("POST", "rpc/reorder_items", json={"in_list": list_id, "ids": [b, a]})
    tobi.submit(f"/lists/{list_id}/clear")
    tobi.submit("/today/catch-up")
    assert order_of(ada, list_id) == ["a", "b"]
    assert "Essay" not in tobi.get("/today").text


def test_dark_mode_is_remembered(ada):
    assert 'data-theme="auto"' in ada.get("/lists").text
    ada.submit("/settings/appearance", theme="dark")
    assert 'data-theme="dark"' in ada.get("/lists").text
    ada.submit("/settings/appearance", theme="nonsense")
    assert 'data-theme="auto"' in ada.get("/lists").text


@pytest.mark.parametrize("path", ["/today", "/completed", "/settings/appearance"])
def test_new_pages_need_a_login(visitor, path):
    assert visitor.get(path).url.path == "/login"
