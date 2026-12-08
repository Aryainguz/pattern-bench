"""When does sampling start to miss? (fair: only types with >= 2 lines in the window count, the same floor exact mode would use) Take contiguous time windows of W lines
(file order = time order), sample 10k rows (ClickStack default), and count the
event types present in the window that get >= 2 sampled lines (reportable).
Exact mode sees every type present. Mean over datasets and 5 window positions."""
import csv, random, sys
from collections import Counter
csv.field_size_limit(10**9)
S = 10_000
sizes = [10_000, 50_000, 200_000, 1_000_000, 4_000_000]
data = {}
for p in sys.argv[1:]:
    with open(p, newline="", encoding="utf-8", errors="replace") as f:
        r = csv.reader(f); h = next(r); ei = h.index("EventId"); data[p] = [row[ei] for row in r]
print(f"{'window rows':>12}{'datasets':>9}{'types in window':>16}{'sample reports':>15}{'missed':>8}")
for W in sizes:
    res, tps, used = [], [], 0
    for p, truth in data.items():
        if len(truth) < W: continue
        used += 1
        rng = random.Random(W)
        for _ in range(5):
            start = rng.randrange(0, len(truth) - W + 1)
            win = truth[start:start + W]
            allc = Counter(win); present = {t: k for t, k in allc.items() if k >= 2}
            c = Counter(rng.sample(win, min(S, W)))
            rep = sum(1 for t in present if c[t] >= 2)
            res.append(rep / len(present)); tps.append(len(present))
    if used:
        m = sum(res) / len(res)
        print(f"{W:>12,}{used:>9}{sum(tps)/len(tps):>16.0f}{m:>15.0%}{1-m:>8.0%}")
