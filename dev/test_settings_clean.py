"""Settings: every setting is read somewhere, .env.example matches the settings, unknown keys are refused."""
import re
import sys
import tempfile
from pathlib import Path

from app.config import Settings

results = []


def check(label, ok):
    results.append(bool(ok))
    print(("ok" if ok else "FAIL"), "%d. %s" % (len(results), label))


FIELDS = set(Settings.model_fields)
REMOVED = {"epsilon_per_histogram", "epsilon_per_mean", "field_daily_cap"}
check("the three settings of the old analytics engine are gone: " + str(sorted(REMOVED & FIELDS)), not (REMOVED & FIELDS))

texts = [p.read_text(encoding="utf-8", errors="ignore") for p in Path("app").rglob("*.py") if p.name != "config.py"]
unused = sorted(n for n in FIELDS if not any(re.search(r"\." + n + r"\b", t) for t in texts))
check("every setting is read somewhere in app/: unused = " + str(unused), not unused)

example = Path(".env.example").read_text(encoding="utf-8").splitlines()
keys = [m.group(1) for m in (re.match(r"([A-Z_]+)=", line) for line in example) if m]
stray = sorted(k for k in keys if not k.startswith("DP_") or k[3:].lower() not in FIELDS)
check(".env.example names only real settings: stray = " + str(stray), not stray)
check(".env.example lists the two required settings", {"DP_DATABASE_URL", "DP_SECRET_KEY"} <= set(keys))

FAKE = {"DP_DATABASE_URL": "postgresql+psycopg://x:y@localhost/z", "DP_SECRET_KEY": "k" * 40}


def load(lines):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "t.env"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return Settings(_env_file=str(p))


filled = []
for line in example:
    m = re.match(r"([A-Z_]+)=", line)
    filled.append(m.group(1) + "=" + FAKE[m.group(1)] if m and m.group(1) in FAKE else line)
try:
    load(filled)
    loads = True
except Exception:
    loads = False
check(".env.example, with real values filled in, loads", loads)

try:
    load(filled + ["DP_NOT_A_SETTING=1"])
    refused = False
except Exception as e:
    refused = "extra" in str(e).lower()
check("an unknown DP_ key in an env file is still refused", refused)

passed = sum(results)
print("%d of %d checks passed" % (passed, len(results)))
sys.exit(0 if passed == len(results) else 1)
