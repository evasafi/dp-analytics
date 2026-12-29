# Statistical check of the needs engine's own noise (ne.noisy_counts) at its real sensitivity, CAP (3).
# Two tables that differ by one person's largest possible effect (CAP needs in one cell) must give output
# distributions whose log-ratio stays within epsilon. Two controls show the check can fail: data that differ by
# ten times that, and an engine whose noise is cut to a twelfth. Also checks that noise is independent between cells.
# No database needed; takes about half a minute. Run from the project root: python -m dev.test_needs_dp
import sys

import numpy as np

from app import needs_engine as ne
from app.config import settings

N = 200_000          # samples per table
N_SMALL = 50_000     # for the mis-calibrated control: its noise is narrow, so fewer samples are enough
MIN_COUNT = 400      # a bin needs this many samples in both tables to be compared
Z = 4.0              # excess, in standard errors, above which a log-ratio counts as a violation
EPS = settings.epsilon_per_count
CAP = ne.CAP
total, fails = 0, []


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


def run(table, n=N):
    # suppressed cells come back as None; they become nan so rows stay paired
    a, b = np.empty(n), np.empty(n)
    for i in range(n):
        out = ne.noisy_counts(table, EPS)
        a[i] = np.nan if out[("a",)] is None else out[("a",)]
        b[i] = np.nan if out[("b",)] is None else out[("b",)]
    return a, b


def shown(x):
    return x[~np.isnan(x)]


def excess(x, y):
    x, y = shown(x), shown(y)
    lo, hi = min(x.min(), y.min()), max(x.max(), y.max())
    edges = np.arange(np.floor(lo), np.ceil(hi) + 2, 1.0)
    hx, _ = np.histogram(x, edges)
    hy, _ = np.histogram(y, edges)
    ok = (hx >= MIN_COUNT) & (hy >= MIN_COUNT)
    if ok.sum() == 0:
        return float("inf"), float("nan"), 0
    lr = np.abs(np.log(hx[ok] / hy[ok]))
    se = np.sqrt(1 / hx[ok] + 1 / hy[ok])
    z = (lr - EPS) / se
    i = int(np.argmax(z))
    return float(z[i]), float(lr[i]), int(ok.sum())


def compare(label, x, y, should_violate):
    z, lr, bins = excess(x, y)
    violated = z > Z
    check(f"{label}: worst |log ratio| {lr:.3f} against epsilon {EPS}, excess {z:.1f} SE, {bins} bins, "
          f"violation {violated}", violated == should_violate and bins >= 10)


print(f"epsilon {EPS}, sensitivity {ne.SENSITIVITY} (CAP {CAP}), {N} samples per table")
base_a, base_b = run({("a",): 193, ("b",): 500})
plus_a, plus_b = run({("a",): 193 + CAP, ("b",): 500})
far_a, _ = run({("a",): 193 + 10 * CAP, ("b",): 500})

compare(f"a cell that gains {CAP} needs", base_a, plus_a, False)
compare("a cell that did not change", base_b, plus_b, False)
compare(f"CONTROL, a cell that differs by {10 * CAP}", base_a, far_a, True)

both = ~np.isnan(base_a) & ~np.isnan(base_b)
m = int(both.sum())
corr = float(np.corrcoef(base_a[both] - 193, base_b[both] - 500)[0, 1])
limit = 4 / np.sqrt(m)
check(f"noise is independent between cells: correlation {corr:.4f}, limit {limit:.4f}", abs(corr) < limit)

original = ne.SENSITIVITY
try:
    ne.SENSITIVITY = original / 12
    small_a, _ = run({("a",): 193, ("b",): 500}, N_SMALL)
    small_plus_a, _ = run({("a",): 193 + CAP, ("b",): 500}, N_SMALL)
finally:
    ne.SENSITIVITY = original
compare("CONTROL, an engine with its noise cut to a twelfth", small_a, small_plus_a, True)
check("the engine's sensitivity was restored after the control", ne.SENSITIVITY == original)

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
