"""My Lists, one list, and everything that changes them."""

import asyncio
from datetime import date, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from ..security import signer, unsign
from ..session import User, require_user
from ..supabase import SupabaseError
from ..web import LIST_ICONS, flash, go, greeting, local_today, plural, render
from .auth import text

router = APIRouter()
SignedIn = Annotated[User, Depends(require_user)]

FILTERS = ("all", "open", "done")
STARTER_LISTS = {
    "Study": "graduation-cap",
    "Work": "briefcase",
    "Personal": "user-round",
    "Health": "heart-pulse",
    "Shopping": "shopping-cart",
    "Home": "house",
}
MAX_NAME = 80
MAX_TEXT = 500


async def my_name(user: User) -> str:
    rows = await user.db.select("profiles", select="name", id=f"eq.{user.id}")
    return rows[0]["name"] if rows else user.email.split("@")[0]


async def my_lists(user: User) -> list[dict]:
    return await user.db.select("list_summaries", select="*", order="is_mine.desc,created_at,id")


async def items_in(user: User, list_id: str) -> list[dict]:
    return await user.db.select(
        "items", select="*", list_id=f"eq.{list_id}", order="is_done,position,id"
    )


async def count_due(user: User, today: date) -> int:
    rows = await user.db.select("items", select="id", is_done="is.false", due_on=f"eq.{today}")
    return len(rows)


def totals(lists: list[dict]) -> dict:
    total = sum(each["total_count"] for each in lists)
    still_open = sum(each["open_count"] for each in lists)
    return {"total": total, "open": still_open, "done": total - still_open, "lists": len(lists)}


async def dashboard(
    request: Request, user: User, list_id: UUID | None = None, status: int = 200, **context
):
    """The My Lists screen, with one list open beside it on wide screens."""
    show = request.query_params.get("show", "all")
    context.setdefault("dialog", request.query_params.get("dialog", ""))
    context.setdefault("editing", request.query_params.get("edit", ""))
    context.setdefault("picked", request.query_params.get("item", ""))

    # A signed-in person usually opens the list itself, so ask for it at the same time.
    today = local_today(request)
    items_job = items_in(user, str(list_id)) if list_id else asyncio.sleep(0, None)
    lists, name, due_today, items = await asyncio.gather(
        my_lists(user), my_name(user), count_due(user, today), items_job
    )

    current = None
    if list_id:
        current = next((each for each in lists if each["id"] == str(list_id)), None)
        if current is None:
            raise HTTPException(404, "list")
    elif lists:
        current = lists[0]
        items = await items_in(user, current["id"])

    people, invites = [], []
    if current and current["is_mine"] and context["dialog"] in ("share", "person", "remove-person"):
        people, invites = await asyncio.gather(
            user.db.rpc("list_people", in_list=current["id"]),
            user.db.select(
                "list_invites",
                select="id,email,can_edit,expires_at",
                list_id=f"eq.{current['id']}",
                order="created_at,id",
            ),
        )

    items = items or []
    show = show if show in FILTERS else "all"
    shown = [each for each in items if show == "all" or each["is_done"] == (show == "done")]
    return render(
        request,
        "lists.html",
        status,
        user=user,
        name=name,
        greeting=greeting(request),
        lists=lists,
        totals=totals(lists),
        current=current,
        chosen=list_id is not None,
        items=items,
        people=people,
        invites=invites,
        shown_items=shown,
        today=today,
        due_today=due_today,
        show=show,
        nav="lists",
        **context,
    )


async def change_list(user: User, list_id: UUID, changes: dict) -> dict:
    rows = await user.db.update("lists", changes, id=f"eq.{list_id}")
    if not rows:
        raise HTTPException(404, "list")
    return rows[0]


def name_error(name: str, missing: str) -> str:
    if not name:
        return missing
    return f"Use at most {MAX_NAME} characters." if len(name) > MAX_NAME else ""


def is_duplicate(error: SupabaseError) -> bool:
    return error.code == "23505"


@router.get("/welcome")
async def welcome(request: Request, user: SignedIn):
    lists, name = await asyncio.gather(my_lists(user), my_name(user))
    if any(each["is_mine"] for each in lists):
        return go("/lists")
    return render(request, "welcome.html", user=user, name=name, starters=STARTER_LISTS)


@router.post("/welcome")
async def add_starter_lists(request: Request, user: SignedIn):
    form = await request.form()
    chosen = [name for name in STARTER_LISTS if name in form.getlist("starter")]
    if chosen:
        rows = [{"name": name, "icon": STARTER_LISTS[name]} for name in chosen]
        try:
            await user.db.insert("lists", rows)
        except SupabaseError as error:
            if not is_duplicate(error):
                raise
    return go("/lists")


@router.get("/lists")
async def lists_page(request: Request, user: SignedIn):
    return await dashboard(request, user)


@router.post("/lists")
async def create_list(request: Request, user: SignedIn):
    form = await request.form()
    name = " ".join(text(form, "name").split())
    icon = text(form, "icon")
    icon = icon if icon in LIST_ICONS else "list-todo"
    problem = name_error(name, "Give your list a name.")
    if not problem:
        try:
            made = await user.db.insert("lists", {"name": name, "icon": icon})
            return flash(go(f"/lists/{made[0]['id']}"), f"{name} created")
        except SupabaseError as error:
            if not is_duplicate(error):
                raise
            problem = f"You already have a list called {name}."
    return await dashboard(
        request, user, status=422, dialog="new", error=problem, typed=name, typed_icon=icon
    )


@router.get("/lists/{list_id}")
async def list_page(request: Request, user: SignedIn, list_id: UUID):
    return await dashboard(request, user, list_id)


@router.post("/lists/{list_id}/rename")
async def rename_list(request: Request, user: SignedIn, list_id: UUID):
    name = " ".join(text(await request.form(), "name").split())
    problem = name_error(name, "A list needs a name.")
    if not problem:
        try:
            await change_list(user, list_id, {"name": name})
            return flash(go(f"/lists/{list_id}"), f"Renamed to {name}")
        except SupabaseError as error:
            if not is_duplicate(error):
                raise
            problem = f"You already have a list called {name}."
    return await dashboard(request, user, list_id, 422, dialog="rename", error=problem, typed=name)


@router.post("/lists/{list_id}/icon")
async def change_icon(request: Request, user: SignedIn, list_id: UUID):
    icon = text(await request.form(), "icon")
    await change_list(user, list_id, {"icon": icon if icon in LIST_ICONS else "list-todo"})
    return flash(go(f"/lists/{list_id}"), "Icon changed")


@router.post("/lists/{list_id}/delete")
async def delete_list(user: SignedIn, list_id: UUID):
    gone = await user.db.delete("lists", id=f"eq.{list_id}")
    if not gone:
        raise HTTPException(404, "list")
    return flash(go("/lists"), f"{gone[0]['name']} deleted", "trash-2")


# Items ------------------------------------------------------------------------


def back_to(list_id: UUID | str, form) -> str:
    """The page the person was looking at, with the same filter still on."""
    if (page := text(form, "from")) in ("today", "completed"):
        return f"/{page}"
    show = text(form, "show")
    return f"/lists/{list_id}" + (f"?show={show}" if show in ("open", "done") else "")


def text_error(value: str, missing: str) -> str:
    if not value:
        return missing
    return f"Use at most {MAX_TEXT} characters." if len(value) > MAX_TEXT else ""


@router.post("/lists/{list_id}/items")
async def add_item(request: Request, user: SignedIn, list_id: UUID):
    form = await request.form()
    value = " ".join(text(form, "text").split())
    if problem := text_error(value, "Type a task before you add it."):
        return await dashboard(request, user, list_id, 422, add_error=problem, add_typed=value)
    try:
        await user.db.insert("items", {"list_id": str(list_id), "text": value})
    except SupabaseError as error:
        # 23503: no such list for this person, so there is nothing to add to.
        if error.code in ("23503", "42501"):
            raise HTTPException(404, "list") from error
        raise
    where = f"/lists/{list_id}" if text(form, "show") == "done" else back_to(list_id, form)
    return go(where)


async def change_item(user: User, list_id: UUID, item_id: UUID, changes: dict) -> dict:
    rows = await user.db.update("items", changes, id=f"eq.{item_id}", list_id=f"eq.{list_id}")
    if not rows:
        raise HTTPException(404)
    return rows[0]


@router.post("/lists/{list_id}/items/{item_id}/done")
async def mark_item(request: Request, user: SignedIn, list_id: UUID, item_id: UUID):
    form = await request.form()
    await change_item(user, list_id, item_id, {"is_done": text(form, "done") == "yes"})
    return go(back_to(list_id, form))


@router.post("/lists/{list_id}/items/{item_id}/edit")
async def edit_item(request: Request, user: SignedIn, list_id: UUID, item_id: UUID):
    form = await request.form()
    value = " ".join(text(form, "text").split())
    if problem := text_error(value, "A task needs some text."):
        return await dashboard(
            request, user, list_id, 422, editing=str(item_id), edit_error=problem, edit_typed=value
        )
    await change_item(user, list_id, item_id, {"text": value})
    return go(back_to(list_id, form))


def chosen_date(form, today: date) -> tuple[date | None, str]:
    """The date a form asks for, or what is wrong with it."""
    quick = {"today": 0, "tomorrow": 1, "next-week": 7}
    pick = text(form, "pick")
    if pick == "none":
        return None, ""
    if pick in quick:
        return today + timedelta(days=quick[pick]), ""
    try:
        day = date.fromisoformat(text(form, "due_on"))
    except ValueError:
        return None, "Choose a date."
    if not 2000 <= day.year <= 2100:
        return None, "Choose a year between 2000 and 2100."
    return day, ""


@router.post("/lists/{list_id}/items/{item_id}/due")
async def set_due_date(request: Request, user: SignedIn, list_id: UUID, item_id: UUID):
    form = await request.form()
    day, problem = chosen_date(form, local_today(request))
    if problem:
        return await dashboard(
            request, user, list_id, 422, dialog="due", picked=str(item_id), error=problem
        )
    await change_item(user, list_id, item_id, {"due_on": day.isoformat() if day else None})
    return flash(
        go(back_to(list_id, form)),
        f"Due {day:%A}, {day:%b} {day.day}" if day else "Due date removed",
        "calendar",
    )


@router.post("/lists/{list_id}/items/{item_id}/move")
async def move_item(request: Request, user: SignedIn, list_id: UUID, item_id: UUID):
    """One step up or down, for anyone who does not drag."""
    form = await request.form()
    ids = [each["id"] for each in await items_in(user, str(list_id)) if not each["is_done"]]
    if str(item_id) not in ids:
        raise HTTPException(404)
    here = ids.index(str(item_id))
    there = here + (-1 if text(form, "way") == "up" else 1)
    if 0 <= there < len(ids):
        pair = [ids[there], ids[here]] if there > here else [ids[here], ids[there]]
        await user.db.rpc("reorder_items", in_list=str(list_id), ids=pair)
    return go(back_to(list_id, form))


@router.post("/lists/{list_id}/order")
async def reorder(request: Request, user: SignedIn, list_id: UUID):
    form = await request.form()
    try:
        ids = [str(UUID(each)) for each in text(form, "ids").split(",")][:1000]
    except ValueError as error:
        raise HTTPException(404) from error
    await user.db.rpc("reorder_items", in_list=str(list_id), ids=ids)
    return go(back_to(list_id, form))


@router.post("/lists/{list_id}/clear")
async def clear_completed(user: SignedIn, list_id: UUID):
    gone = await user.db.delete("items", list_id=f"eq.{list_id}", is_done="is.true")
    return flash(go(f"/lists/{list_id}"), f"{plural(len(gone), 'task')} cleared", "check-check")


@router.post("/lists/{list_id}/items/{item_id}/delete")
async def delete_item(request: Request, user: SignedIn, list_id: UUID, item_id: UUID):
    form = await request.form()
    gone = await user.db.delete("items", id=f"eq.{item_id}", list_id=f"eq.{list_id}")
    if not gone:
        raise HTTPException(404)
    kept = {key: gone[0][key] for key in ("text", "due_on", "position")}
    undo = signer("undo").dumps(
        {"by": user.id, "list": str(list_id), "item": kept, "done": gone[0]["is_done"]}
    )
    return flash(go(back_to(list_id, form)), "Task deleted", "trash-2", undo)


@router.post("/undo")
async def undo_delete(request: Request, user: SignedIn):
    kept = unsign("undo", text(await request.form(), "undo"), 120)
    if not kept or kept["by"] != user.id:
        return go("/lists")
    try:
        made = await user.db.insert("items", {"list_id": kept["list"], **kept["item"]})
    except SupabaseError as error:
        if error.code in ("23503", "42501"):
            raise HTTPException(404, "list") from error
        raise
    if kept["done"]:
        await change_item(user, kept["list"], made[0]["id"], {"is_done": True})
    return flash(go(f"/lists/{kept['list']}"), "Task is back")
