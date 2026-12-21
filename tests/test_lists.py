import re

import pytest


def test_create_rename_and_delete_a_list(ada):
    list_id = ada.new_list("Study")
    page = ada.submit(f"/lists/{list_id}/rename", name="Exams")
    assert "Renamed to Exams" in page.text
    assert "Delete Exams?" in ada.get(f"/lists/{list_id}?dialog=delete").text
    page = ada.submit(f"/lists/{list_id}/delete")
    assert "Exams deleted" in page.text
    assert ada.get(f"/lists/{list_id}").status_code == 404


def test_list_names_are_checked(ada):
    list_id = ada.new_list("Study")
    other = ada.new_list("Work")
    assert "Give your list a name." in ada.submit("/lists", name="  ").text
    assert "already have a list called study" in ada.submit("/lists", name="study").text
    assert "A list needs a name." in ada.submit(f"/lists/{list_id}/rename", name="").text
    assert "already have a list" in ada.submit(f"/lists/{other}/rename", name="STUDY").text
    assert "Use at most 80" in ada.submit("/lists", name="x" * 81).text


def test_an_unknown_icon_becomes_the_plain_one(ada):
    ada.submit("/lists", name="Odd", icon='"><script>')
    assert ada.api("GET", "lists?select=icon").json() == [{"icon": "list-todo"}]


def test_starter_lists(ada):
    page = ada.submit("/welcome", starter=["Study", "Home", "Made up"])
    assert "Study" in page.text and "Home" in page.text and "Made up" not in page.text
    assert ada.get("/welcome").url.path == "/lists"


def test_add_edit_tick_and_delete_an_item(ada):
    list_id = ada.new_list()
    item = ada.add(list_id, "Read chapter 4")
    where = f"/lists/{list_id}/items/{item}"
    assert "1 task · 1 open" in ada.get(f"/lists/{list_id}").text

    page = ada.submit(f"{where}/edit", text="Read chapter 5")
    assert "Read chapter 5" in page.text and "Read chapter 4" not in page.text

    page = ada.submit(f"{where}/done", done="yes")
    assert "1 task · 0 open" in page.text and 'aria-checked="true"' in page.text
    page = ada.submit(f"{where}/done", done="no")
    assert "1 task · 1 open" in page.text and 'aria-checked="false"' in page.text

    page = ada.submit(f"{where}/delete")
    assert "Task deleted" in page.text and "0 tasks · 0 open" in page.text


def test_undo_brings_a_task_back(ada, tobi):
    list_id = ada.new_list()
    item = ada.add(list_id, "Call Mum")
    ada.submit(f"/lists/{list_id}/items/{item}/done", done="yes")
    page = ada.submit(f"/lists/{list_id}/items/{item}/delete")
    undo = re.search(r'name="undo" value="([^"]+)"', page.text).group(1)
    tobi.submit("/undo", undo=undo)
    assert tobi.api("GET", "items").json() == []
    page = ada.submit("/undo", undo=undo)
    assert "Task is back" in page.text and "1 task · 0 open" in page.text


def test_items_need_text(ada):
    list_id = ada.new_list()
    item = ada.add(list_id, "Something")
    assert "Type a task before you add it." in ada.submit(f"/lists/{list_id}/items", text=" ").text
    page = ada.submit(f"/lists/{list_id}/items/{item}/edit", text="")
    assert "A task needs some text." in page.text
    assert "Use at most 500" in ada.submit(f"/lists/{list_id}/items", text="x" * 501).text


def test_done_items_go_below_open_ones(ada):
    list_id = ada.new_list()
    first = ada.add(list_id, "First")
    ada.add(list_id, "Second")
    page = ada.submit(f"/lists/{list_id}/items/{first}/done", done="yes").text
    assert page.index('class="words">Second') < page.index('class="words">First')


def test_text_is_shown_as_text(ada):
    list_id = ada.new_list("<img src=x onerror=alert(1)>")
    ada.add(list_id, "<script>alert(1)</script>")
    page = ada.get(f"/lists/{list_id}").text
    assert "<script>alert" not in page and "<img src=x" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_the_same_lists_on_a_second_device(ada, visitor):
    from .conftest import PASSWORD

    list_id = ada.new_list("Trip")
    ada.add(list_id, "Book train")
    visitor.submit("/login", email=ada.email, password=PASSWORD)
    assert "Book train" in visitor.get(f"/lists/{list_id}").text


@pytest.mark.parametrize("path", ["/lists/not-an-id", "/lists/1 or 1=1", "/nothing-here"])
def test_odd_addresses_are_not_found(ada, path):
    assert ada.get(path).status_code == 404
