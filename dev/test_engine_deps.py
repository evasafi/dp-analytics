# The live analytics engine (needs_engine.py) owns its Spec and MAX_CELLS and imports nothing from the old engine,
# and no live module under app/ imports app.engine or app.engine_noise. No database needed.
# Run from the project root: python -m dev.test_engine_deps
import re
import sys
from pathlib import Path

import app.main  # noqa: F401  (importing it loads every route, so a broken import shows up here)
import app.needs_engine as ne
import app.routes.analytics as ra

total, fails = 0, []


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


OLD = re.compile(r"^\s*(?:from|import)\s+app\.engine(?:_noise)?\b", re.M)
live = [p for folder in ("app", "dev") for p in Path(folder).rglob("*.py")]
offenders = sorted(str(p) for p in live if OLD.search(p.read_text(encoding="utf-8")))
ne_src = Path("app/needs_engine.py").read_text(encoding="utf-8")
main_src = Path("app/main.py").read_text(encoding="utf-8")

check("Spec is defined in needs_engine.py", ne.Spec.__module__ == "app.needs_engine")
check("MAX_CELLS is defined there and is still 150", ne.MAX_CELLS == 150 and bool(re.search(r"^MAX_CELLS = 150\b", ne_src, re.M)))
check("the analytics route uses that Spec", ra.Spec is ne.Spec)
check("main.py takes SUPPRESS_BELOW from needs_engine", "from app.needs_engine import SUPPRESS_BELOW" in main_src)
check("nothing in app/ or dev/ imports the old engine or engine_noise: " + str(offenders), not offenders)
check("the old engine files are gone", not Path("app/engine.py").exists() and not Path("app/engine_noise.py").exists())

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
