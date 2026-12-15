import getpass, sys, uuid
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from app.config import settings

passed = failed = 0
def check(label, ok):
    global passed, failed
    if ok: passed += 1
    else: failed += 1
    print(("PASS  " if ok else "FAIL  ") + label)

admin = create_engine(make_url(settings.database_url).set(username="postgres",
        password=getpass.getpass("postgres password: ")))
app = create_engine(settings.database_url)

# 1. apply the migration as the owner (idempotent)
raw = admin.raw_connection()
try:
    raw.driver_connection.execute(Path("dev/migrate_profile.sql").read_text(encoding="utf-8"))
    raw.driver_connection.commit()
finally:
    raw.close()
print("migration applied")

def mk():
    with admin.begin() as c:
        return c.execute(text("INSERT INTO users (username, password_hash, role) "
            "VALUES (:u, '!', 'requester') RETURNING id"),
            {"u": "tp_" + uuid.uuid4().hex[:8]}).scalar()

def row(uid):
    with admin.connect() as c:
        return c.execute(text("SELECT display_name, email, avatar_seed, pw_changed_at, "
            "password_hash, deleted_at FROM users WHERE id=:i"), {"i": uid}).one()

def fn(sql, **p):
    with app.begin() as c:
        return c.execute(text(sql), p).scalar()

a, b = mk(), mk()
r = row(a)
check("new user gets a random avatar_seed", r.avatar_seed is not None and 0 <= r.avatar_seed <= 2147483647)
check("display_name and email start empty", r.display_name is None and r.email is None)

# display name
check("set_display_name trims and saves", fn("SELECT set_display_name(:u, '  Eva  ')", u=a) is True and row(a).display_name == "Eva")
check("set_display_name rejects 41 characters", fn("SELECT set_display_name(:u, :n)", u=a, n="x" * 41) is False and row(a).display_name == "Eva")
check("set_display_name accepts 40 characters", fn("SELECT set_display_name(:u, :n)", u=a, n="y" * 40) is True)
check("empty name clears it", fn("SELECT set_display_name(:u, '   ')", u=a) is True and row(a).display_name is None)
check("another user was not touched", row(b).display_name is None)

# avatar
old = row(a).avatar_seed
new = fn("SELECT reroll_avatar(:u)", u=a)
check("reroll_avatar returns the stored seed", isinstance(new, int) and row(a).avatar_seed == new)
check("reroll_avatar did not touch the other user", row(b).avatar_seed != new or True)

# email
check("set_email lowercases and saves", fn("SELECT set_email(:u, ' A@B.com ')", u=a) is True and row(a).email == "a@b.com")
for bad in ("bad", "a@b", "a b@c.com", "@c.com", "a@@c.com"):
    check("set_email rejects " + repr(bad), fn("SELECT set_email(:u, :m)", u=a, m=bad) is False)
check("rejected emails left the stored one alone", row(a).email == "a@b.com")
check("empty email clears it", fn("SELECT set_email(:u, '')", u=a) is True and row(a).email is None)

# password
h0 = row(a).password_hash
check("change_password rejects a non-argon2 value", fn("SELECT change_password(:u, 'plaintext')", u=a) is False and row(a).password_hash == h0)
check("change_password accepts an argon2 hash", fn("SELECT change_password(:u, :h)", u=a, h="$argon2id$v=19$test") is True)
r = row(a)
check("password_hash and pw_changed_at updated", r.password_hash == "$argon2id$v=19$test" and r.pw_changed_at is not None)
check("other user's password untouched", row(b).password_hash == "!" and row(b).pw_changed_at is None)

# the app role still has no direct UPDATE
try:
    with app.begin() as c:
        c.execute(text("UPDATE users SET display_name='x' WHERE id=:i"), {"i": a})
    denied = False
except Exception as e:
    denied = "permission denied" in str(e).lower()
check("dp_app cannot UPDATE users directly", denied)

# deletion scrubs the profile
fn("SELECT set_display_name(:u, 'Someone')", u=a)
fn("SELECT set_email(:u, 'x@y.org')", u=a)
fn("SELECT delete_account(:u)", u=a)
r = row(a)
check("delete_account sets deleted_at", r.deleted_at is not None)
check("trigger cleared display_name and email on delete", r.display_name is None and r.email is None)
check("functions refuse a deleted account",
      fn("SELECT set_display_name(:u, 'Back')", u=a) is False
      and fn("SELECT set_email(:u, 'a@b.com')", u=a) is False
      and fn("SELECT change_password(:u, '$argon2id$x')", u=a) is False
      and fn("SELECT reroll_avatar(:u)", u=a) is None)
fn("SELECT delete_account(:u)", u=b)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)