# public_text_problem when the contact or the account holder is missing. Item needs have no payee.
# Pure function, no database needed. Run from the project root: python -m dev.test_public_text_none
import sys

from app.validation import public_text_problem as p

total, fails = 0, []


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


REASON = "The family found a wheelchair elsewhere."
check("a reason for an item need with no payee name is accepted",
      p(REASON, "reach me by phone", None, "demo_req02", max_len=500, what="reason", owner="your") is None)
check("a missing contact and a missing payee name are both accepted", p(REASON, None, None, "demo_req02") is None)
check("a part of the payee name is still refused", p("Thanks to Ayse Yilmaz for helping out.", "x", "Ayse Yilmaz", "u") is not None)
check("the contact detail is still refused", p("Please call mehmet at home now", "mehmet", None, "someone") is not None)
check("the username is still refused", p("Written by demo_req02 for you all", "zzzz", None, "demo_req02") is not None)

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
