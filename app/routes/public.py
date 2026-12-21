"""Pages anyone can open without an account."""

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from ..security import TryLimit, client_ip
from ..session import find_user
from ..supabase import Db
from ..web import go, render
from .auth import email_error, text

router = APIRouter()
CONTENT = Path(__file__).parent.parent / "content"
LEGAL = json.loads((CONTENT / "legal.json").read_text("utf-8"))
HELP = json.loads((CONTENT / "help.json").read_text("utf-8"))
TOPICS = (
    "A problem with a list",
    "My account or logging in",
    "My data or privacy",
    "Something is broken",
    "An idea",
    "Something else",
)
messages_by_address = TryLimit(limit=5, window=3600)


@router.get("/")
async def landing(request: Request):
    if await find_user(request):
        return go("/lists")
    return render(request, "landing.html")


@router.get("/features")
async def features(request: Request):
    await find_user(request)
    return render(request, "features.html")


@router.get("/about")
async def about(request: Request):
    await find_user(request)
    return render(request, "about.html")


@router.get("/help")
async def help_centre(request: Request, q: str = ""):
    await find_user(request)
    words = q.lower().split()
    found = {
        slug: article
        for slug, article in HELP.items()
        if all(word in json.dumps(article).lower() for word in words)
    }
    return render(request, "help.html", articles=found, q=q[:100])


@router.get("/help/{slug}")
async def help_article(request: Request, slug: str):
    if slug not in HELP:
        raise HTTPException(404)
    await find_user(request)
    return render(request, "article.html", article=HELP[slug])


@router.get("/privacy")
async def privacy(request: Request):
    await find_user(request)
    return render(request, "legal.html", page=LEGAL["privacy"])


@router.get("/terms")
async def terms(request: Request):
    await find_user(request)
    return render(request, "legal.html", page=LEGAL["terms"])


@router.get("/contact")
async def contact(request: Request):
    user = await find_user(request)
    return render(request, "contact.html", topics=TOPICS, email=user.email if user else "")


@router.post("/contact")
async def send_message(request: Request):
    user = await find_user(request)
    form = await request.form()
    email, topic = text(form, "email").strip(), text(form, "topic")
    message = text(form, "message").strip()
    errors = {}
    if problem := email_error(email):
        errors["email"] = problem
    if topic not in TOPICS:
        errors["topic"] = "Choose what it is about."
    if not message:
        errors["message"] = "Write your message."
    elif len(message) > 4000:
        errors["message"] = "Use at most 4,000 characters."
    ip = client_ip(request)
    status, banner = 422, None
    if not errors and messages_by_address.blocked(ip):
        status = 429
        banner = ("bad", "timer", "Too many messages from here.", "Try again in an hour.")
    if errors or banner:
        return render(
            request, "contact.html", status,
            topics=TOPICS, email=email, topic=topic, message=message, errors=errors, banner=banner,
        )  # fmt: skip
    messages_by_address.add(ip)
    row = {"email": email, "topic": topic, "message": message}
    await Db(user.token if user else None).insert_quietly("support_messages", row)
    return go("/contact/sent")


@router.get("/contact/sent")
async def message_sent(request: Request):
    await find_user(request)
    return render(
        request,
        "message.html",
        symbol="mail-check",
        title="Message sent",
        text="We will reply to the email address you gave.",
        button=("Back to help", "/help"),
    )


@router.get("/goodbye")
async def goodbye(request: Request):
    return render(
        request,
        "message.html",
        symbol="hand",
        title="Your account is deleted",
        text="Your lists and tasks are gone. Thanks for using Doto.",
        button=("Back to home", "/"),
    )
