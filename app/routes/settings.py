"""Settings: name, password, and leaving for good."""

from fastapi import APIRouter, Request

from ..features import PROVIDERS, features
from ..security import TryLimit
from ..session import end_session, set_cookie, start_session
from ..supabase import Auth, SupabaseError
from ..web import THEMES, flash, go, render
from .auth import password_error, text
from .lists import SignedIn, my_lists, my_name, totals

router = APIRouter(prefix="/settings")
password_checks = TryLimit(limit=8, window=300)


async def page(request: Request, user, tab: str, status: int = 200, **context):
    context.setdefault("name", await my_name(user))
    context.setdefault("dialog", request.query_params.get("dialog", ""))
    if tab == "data":
        context["totals"] = totals([each for each in await my_lists(user) if each["is_mine"]])
    context.update(user=user, tab=tab, nav="settings", THEMES=THEMES)
    context.update(features=await features(), PROVIDERS=PROVIDERS)
    return render(request, "settings.html", status, **context)


async def check_password(user, password: str) -> tuple[dict | None, str]:
    """New tokens if this is really the account's password, otherwise what to say."""
    if not password:
        return None, "Enter your current password."
    if password_checks.blocked(user.id):
        return None, "Too many tries. Wait 5 minutes, then try again."
    try:
        return await Auth.log_in(user.email, password), ""
    except SupabaseError as error:
        if error.status == 429:
            return None, "Too many tries. Wait 5 minutes, then try again."
        if error.status >= 500:
            raise
        password_checks.add(user.id)
        return None, "That is not your current password."


@router.get("")
async def settings_page(request: Request, user: SignedIn):
    return await page(request, user, "profile")


@router.get("/security")
async def security_page(request: Request, user: SignedIn):
    return await page(request, user, "security")


@router.get("/appearance")
async def appearance_page(request: Request, user: SignedIn):
    return await page(request, user, "appearance")


@router.post("/appearance")
async def save_appearance(request: Request, user: SignedIn):
    theme = text(await request.form(), "theme")
    response = go("/settings/appearance")
    set_cookie(response, "theme", theme if theme in THEMES else "auto", 60 * 60 * 24 * 365)
    return flash(response, "Appearance saved")


@router.get("/data")
async def data_page(request: Request, user: SignedIn):
    return await page(request, user, "data")


@router.post("/profile")
async def save_profile(request: Request, user: SignedIn):
    name = " ".join(text(await request.form(), "name").split())
    if not name or len(name) > 80:
        problem = "Use at most 80 characters." if name else "Enter your name."
        return await page(request, user, "profile", 422, typed=name, error=problem)
    await user.db.update("profiles", {"name": name}, id=f"eq.{user.id}")
    return flash(go("/settings"), "Profile saved")


@router.post("/password")
async def change_password(request: Request, user: SignedIn):
    form = await request.form()
    new = text(form, "new")
    errors = {}
    if problem := password_error(new):
        errors["new"] = problem
    elif new != text(form, "again"):
        errors["again"] = "The two passwords do not match."
    tokens, problem = await check_password(user, text(form, "current"))
    if problem:
        errors["current"] = problem
    elif not errors:
        try:
            await Auth.update_user(tokens["access_token"], password=new)
        except SupabaseError as error:
            if error.code == "same_password":
                errors["new"] = "Choose a password you are not using now."
            elif error.code == "weak_password":
                errors["new"] = "That password is too easy to guess. Choose another."
            else:
                raise
    if errors:
        if tokens:
            await Auth.log_out(tokens["access_token"])
        return await page(request, user, "security", 422, errors=errors)
    # Whoever else was logged in with the old password is logged out.
    await Auth.log_out(tokens["access_token"], scope="others")
    response = flash(go("/settings/security"), "Password changed. Other devices are logged out.")
    start_session(response, tokens)
    return response


@router.post("/logout-others")
async def log_out_others(user: SignedIn):
    await Auth.log_out(user.token, scope="others")
    return flash(go("/settings/security"), "Other devices are logged out")


@router.post("/delete-account")
async def delete_account(request: Request, user: SignedIn):
    form = await request.form()
    errors = {}
    if text(form, "confirm").strip() != "DELETE":
        errors["confirm"] = "Type DELETE in capital letters."
    tokens = None
    if user.has_password:
        tokens, problem = await check_password(user, text(form, "password"))
        if problem:
            errors["password"] = problem
    elif not user.just_logged_in:
        # No password to ask for, so a fresh log in with Google or GitHub proves who it is.
        return go("/settings/data?dialog=delete")
    if errors:
        if tokens:
            await Auth.log_out(tokens["access_token"])
        return await page(request, user, "data", 422, dialog="delete", errors=errors)
    await user.db.rpc("delete_my_account")
    response = go("/goodbye")
    end_session(response)
    response.headers["Clear-Site-Data"] = '"cache"'
    return response
