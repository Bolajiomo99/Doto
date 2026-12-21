"""Sharing a list: inviting people, changing what they can do, joining and leaving."""

import asyncio
import hashlib
import secrets
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from ..config import get_settings
from ..security import TryLimit
from ..web import flash, go, render
from .auth import email_error, text
from .lists import SignedIn, dashboard

router = APIRouter()
MAX_PEOPLE = 20
invites_by_person = TryLimit(limit=40, window=3600)


def fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def owned_list(user, list_id: UUID) -> dict:
    """The list, if it belongs to this person. Members cannot change who is on it."""
    rows = await user.db.select(
        "list_summaries", select="id,name", id=f"eq.{list_id}", is_mine="is.true"
    )
    if not rows:
        raise HTTPException(404, "list")
    return rows[0]


@router.get("/lists/{list_id}/share")
async def share_page(user: SignedIn, list_id: UUID):
    """Refreshing the page that showed a link lands here."""
    return go(f"/lists/{list_id}?dialog=share")


@router.post("/lists/{list_id}/share")
async def invite(request: Request, user: SignedIn, list_id: UUID):
    form = await request.form()
    email = text(form, "email").strip().lower()
    can_edit = text(form, "role") != "view"
    here, people, invites = await asyncio.gather(
        owned_list(user, list_id),
        user.db.rpc("list_people", in_list=str(list_id)),
        user.db.select("list_invites", select="id,email,expires_at", list_id=f"eq.{list_id}"),
    )

    waiting = [each["id"] for each in invites if each["email"] == email]
    problem = email_error(email)
    if problem:
        pass
    elif email == user.email.lower():
        problem = "That is your own email address."
    elif any(each["email"].lower() == email for each in people):
        problem = f"{email} is already on this list."
    elif not waiting and len(people) + len(invites) > MAX_PEOPLE:
        problem = f"A list can be shared with up to {MAX_PEOPLE} people."
    elif invites_by_person.blocked(user.id):
        problem = "You have made a lot of invitations. Try again in an hour."
    if problem:
        return await dashboard(
            request, user, list_id, 422, dialog="share", error=problem, typed=email
        )

    invites_by_person.add(user.id)
    # Inviting the same person again replaces the old link.
    if waiting:
        await user.db.delete("list_invites", id=f"eq.{waiting[0]}", select="id")
    token = secrets.token_urlsafe(32)
    await user.db.insert_quietly(
        "list_invites",
        {
            "list_id": here["id"],
            "email": email,
            "can_edit": can_edit,
            "token_hash": fingerprint(token),
        },
    )
    # The link is shown on this page only. The database keeps just a fingerprint.
    link = f"{get_settings().app_base_url}/join/{token}"
    return await dashboard(request, user, list_id, dialog="share", link=link, invited=email)


@router.post("/lists/{list_id}/invites/{invite_id}/cancel")
async def cancel_invite(user: SignedIn, list_id: UUID, invite_id: UUID):
    if not await user.db.delete(
        "list_invites", id=f"eq.{invite_id}", list_id=f"eq.{list_id}", select="id,email"
    ):
        raise HTTPException(404, "list")
    return flash(go(f"/lists/{list_id}?dialog=share"), "Invitation cancelled")


@router.post("/lists/{list_id}/people/{person_id}/role")
async def change_role(request: Request, user: SignedIn, list_id: UUID, person_id: UUID):
    can_edit = text(await request.form(), "role") == "edit"
    changed = await user.db.update(
        "list_members",
        {"can_edit": can_edit},
        list_id=f"eq.{list_id}",
        user_id=f"eq.{person_id}",
    )
    if not changed:
        raise HTTPException(404, "list")
    return flash(go(f"/lists/{list_id}?dialog=share"), "Access changed")


@router.post("/lists/{list_id}/people/{person_id}/remove")
async def remove_person(user: SignedIn, list_id: UUID, person_id: UUID):
    await owned_list(user, list_id)
    if not await user.db.delete("list_members", list_id=f"eq.{list_id}", user_id=f"eq.{person_id}"):
        raise HTTPException(404, "list")
    return flash(go(f"/lists/{list_id}?dialog=share"), "Person removed", "user-round-x")


@router.post("/lists/{list_id}/leave")
async def leave_list(user: SignedIn, list_id: UUID):
    if not await user.db.delete("list_members", list_id=f"eq.{list_id}", user_id=f"eq.{user.id}"):
        raise HTTPException(404, "list")
    return flash(go("/lists"), "You left the list", "log-out")


NO_INVITE = {
    "symbol": "link-2-off",
    "title": "This invitation no longer works",
    "text": "It was used, cancelled or has expired. Ask the list owner for a new one.",
    "button": ("Go to my lists", "/lists"),
}


@router.get("/join/{token}")
async def see_invite(request: Request, user: SignedIn, token: str):
    found = await user.db.rpc("open_invite", in_hash=fingerprint(token))
    if not found:
        return render(request, "message.html", 404, **NO_INVITE)
    if found[0]["state"] == "mine":
        return go(f"/lists/{found[0]['list_id']}?dialog=share")
    return render(request, "join.html", user=user, invite=found[0], token=token)


@router.post("/join/{token}")
async def answer_invite(request: Request, user: SignedIn, token: str):
    accept = text(await request.form(), "answer") != "no"
    list_id = await user.db.rpc("answer_invite", in_hash=fingerprint(token), accept=accept)
    if not list_id:
        return render(request, "message.html", 404, **NO_INVITE)
    if not accept:
        return flash(go("/lists"), "Invitation declined")
    return flash(go(f"/lists/{list_id}"), "You joined the list", "users-round")
