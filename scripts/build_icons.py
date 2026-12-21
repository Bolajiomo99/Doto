"""Make app/static/icons.svg from Lucide (https://lucide.dev, ISC licence).

    npm pack lucide-static && tar xf lucide-static-*.tgz
    python scripts/build_icons.py package/icons

Only needed when an icon is added to NAMES.
"""

import re
import sys
from pathlib import Path

NAMES = """
arrow-left arrow-up-down badge-check bell book-open briefcase bug calendar calendar-clock
calendar-days camera car check check-check chevron-down chevron-left chevron-right chevron-up
circle circle-alert circle-check circle-question-mark clipboard-list clock clock-alert cloud-alert
code-xml corner-down-left database download dumbbell ellipsis ellipsis-vertical eye eye-off
folder-input folder-search funnel gift globe graduation-cap grip-vertical hand heart-pulse
history house info keyboard laptop link link-2-off list-checks list-plus list-todo
lock-keyhole log-in log-out mail mail-check map-pin-off menu moon music palette party-popper
paw-print pencil plane plus refresh-cw repeat rotate-ccw search search-x send server-crash
settings shield-check shield-x shopping-cart sprout square square-check-big stethoscope sun
sun-moon timer trash-2 triangle-alert user-round user-round-plus user-round-x users-round
utensils wallet wifi-off x
""".split()

source = Path(sys.argv[1])
symbols = []
for name in NAMES:
    svg = re.sub(r"<!--.*?-->", "", (source / f"{name}.svg").read_text(), flags=re.S)
    body = re.search(r"<svg[^>]*>(.*)</svg>", svg, re.S).group(1)
    body = re.sub(r"\s*\n\s*", "", body)
    symbols.append(f'<symbol id="{name}" viewBox="0 0 24 24">{body}</symbol>')

target = Path(__file__).parent.parent / "app" / "static" / "icons.svg"
target.write_text('<svg xmlns="http://www.w3.org/2000/svg">\n' + "\n".join(symbols) + "\n</svg>\n")
print(f"{len(symbols)} icons -> {target}")
