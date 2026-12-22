"""Which ways of signing in the Supabase project has switched on.

Doto asks Supabase instead of keeping its own switches, so a button can never
appear for something that is not set up.
"""

import logging
import time
from dataclasses import dataclass

from .supabase import Auth, SupabaseError

log = logging.getLogger("doto")

PROVIDERS = {"google": "Google", "github": "GitHub"}
FRESH_FOR = 60


@dataclass(frozen=True)
class Features:
    email: bool = False
    providers: tuple[str, ...] = ()


_known = Features()
_ask_after = 0.0


async def features() -> Features:
    global _known, _ask_after
    if time.monotonic() >= _ask_after:
        _ask_after = time.monotonic() + FRESH_FOR
        try:
            _known = read(await Auth.settings())
        except SupabaseError as error:
            log.warning("Could not ask Supabase which sign-ins are on: %s", error)
    return _known


def read(settings: dict) -> Features:
    # Supabase joins a Google or GitHub login to the account with the same address.
    # That is only safe when addresses are confirmed. Otherwise a stranger could sign
    # up with your address first, and still know the password after you join with Google.
    if settings.get("mailer_autoconfirm", True):
        return Features()
    external = settings.get("external", {})
    return Features(email=True, providers=tuple(p for p in PROVIDERS if external.get(p)))
