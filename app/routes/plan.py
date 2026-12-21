"""Today and Completed: tasks from every list, by date."""

import asyncio
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Request

from ..web import flash, go, local_today, plural, render, time_zone
from .lists import SignedIn, my_name

router = APIRouter()
WITH_LIST = "*,lists(name,icon)"
COMPLETED_SHOWN = 200


async def view_only(user) -> set[str]:
    """Lists shared with this person that they may look at but not change."""
    rows = await user.db.select("list_summaries", select="id", can_edit="is.false")
    return {row["id"] for row in rows}


def long_date(day: date) -> str:
    return f"{day:%A}, {day:%B} {day.day}"


@router.get("/today")
async def today_page(request: Request, user: SignedIn):
    today = local_today(request)
    name, locked, items = await asyncio.gather(
        my_name(user),
        view_only(user),
        user.db.select(
            "items",
            select=WITH_LIST,
            is_done="is.false",
            due_on=f"lte.{today + timedelta(days=7)}",
            order="due_on,position,id",
        ),
    )
    groups = {"Overdue": [], "Due today": [], "Coming up": []}
    for item in items:
        due = date.fromisoformat(item["due_on"])
        title = "Overdue" if due < today else "Due today" if due == today else "Coming up"
        groups[title].append(item)
    return render(
        request, "plan.html", user=user, name=name, nav="today", title="Today",
        subtitle=long_date(today), today=today, locked=locked, overdue=len(groups["Overdue"]),
        groups={title: rows for title, rows in groups.items() if rows},
    )  # fmt: skip


@router.post("/today/catch-up")
async def move_overdue_to_today(request: Request, user: SignedIn):
    today = local_today(request)
    moved = await user.db.update(
        "items", {"due_on": today.isoformat()}, is_done="is.false", due_on=f"lt.{today}"
    )
    return flash(go("/today"), f"{plural(len(moved), 'task')} moved to today", "calendar")


@router.get("/completed")
async def completed_page(request: Request, user: SignedIn):
    today = local_today(request)
    name, locked, items = await asyncio.gather(
        my_name(user),
        view_only(user),
        user.db.select(
            "items", select=WITH_LIST, is_done="is.true", order="done_at.desc,id",
            limit=str(COMPLETED_SHOWN),
        ),
    )  # fmt: skip
    groups: dict[str, list] = {"Today": [], "Earlier this week": [], "Before that": []}
    for item in items:
        done = datetime.fromisoformat(item["done_at"]).astimezone(time_zone(request)).date()
        if done >= today:
            groups["Today"].append(item)
        elif done > today - timedelta(days=7):
            groups["Earlier this week"].append(item)
        else:
            groups["Before that"].append(item)
    more = "The last " if len(items) == COMPLETED_SHOWN else ""
    return render(
        request, "plan.html", user=user, name=name, nav="completed", title="Completed",
        subtitle=f"{more}{plural(len(items), 'task')} finished", today=today, locked=locked,
        overdue=0,
        groups={title: rows for title, rows in groups.items() if rows},
    )  # fmt: skip
