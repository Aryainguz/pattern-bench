"""Event-type recall of a 10,000-row random sample (ClickStack's default) vs all rows.
'seen' = event type has >= 1 sampled line; 'reportable' = >= 2 sampled lines
(emerging_signals' floor for a brand-new pattern). Mean of 5 random samples."""
import csv, random, sys
from collections import Counter
csv.field_size_limit(10**9)
S = 10_000
print(f"{'dataset':10}{'lines':>10}{'types':>6}{'seen':>7}{'reportable':>11}{'types <0.1% of lines':>22}")
tot = [0, 0]
for p in sys.argv[1:]:
    with open(p, newline="", encoding="utf-8", errors="replace") as f:
        r = csv.reader(f); h = next(r); ei = h.index("EventId"); truth = [row[ei] for row in r]
    n, types = len(truth), Counter(truth)
    seen = rep = 0
    for seed in range(5):
        c = Counter(random.Random(seed).sample(truth, min(S, n)))
        seen += sum(1 for t in types if c[t] >= 1) / len(types)
        rep += sum(1 for t in types if c[t] >= 2) / len(types)
    seen /= 5; rep /= 5; tot[0] += seen; tot[1] += rep
    rare = sum(1 for t, k in types.items() if k / n < 0.001)
    print(f"{p.rsplit('/',1)[-1].split('_')[0]:10}{n:>10,}{len(types):>6}{seen:>7.0%}{rep:>11.0%}{rare:>15} of {len(types)}")
m = len(sys.argv) - 1
print(f"{'MEAN':10}{'':>16}{tot[0]/m:>7.0%}{tot[1]/m:>11.0%}")
