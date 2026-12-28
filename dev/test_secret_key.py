# The session-signing key must be at least 32 characters, so the CHANGE_ME placeholder in .env.example
# (or any short key) stops the app from starting. No database needed.
# Run from the project root: python -m dev.test_secret_key
import sys
from pathlib import Path

from pydantic import ValidationError

from app.config import settings

Settings = type(settings)
total, fails = 0, []


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


def accepts(key):
    try:
        Settings(secret_key=key)
        return True
    except ValidationError:
        return False


example = ""
for line in Path(".env.example").read_text(encoding="utf-8").splitlines():
    if line.startswith("DP_SECRET_KEY="):
        example = line.split("=", 1)[1].strip()

check("a 32-character key is accepted", accepts("k" * 32))
check("a 31-character key is refused", not accepts("k" * 31))
check("the CHANGE_ME placeholder is refused", not accepts("CHANGE_ME"))
check("an empty key is refused", not accepts(""))
check(".env.example has a value and it is refused", example != "" and not accepts(example))
check("the key in use is at least 32 characters", len(settings.secret_key) >= 32)

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
