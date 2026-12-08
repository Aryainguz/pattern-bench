"""Fair baseline: Drain on every line, in stream order, after the same digit masks."""
import csv, logging, sys
sys.path.insert(0, ".")
from layer2 import ga, key
from stability import new_miner
csv.field_size_limit(10**9); logging.disable(logging.CRITICAL)
tot = 0
print(f"{'dataset':10}{'GA masked stream':>17}")
for p in sys.argv[1:]:
    lines, truth = [], []
    with open(p, newline="", encoding="utf-8", errors="replace") as f:
        r = csv.reader(f); h = next(r); ci, ei = h.index("Content"), h.index("EventId")
        for row in r: lines.append(row[ci]); truth.append(row[ei])
    m = new_miner(); cids = [m.add_log_message(key(l))["cluster_id"] for l in lines]
    g = ga(cids, truth); tot += g
    print(f"{p.rsplit('/',1)[-1].split('_')[0]:10}{g:>17.2f}"); sys.stdout.flush()
print(f"{'MEAN':10}{tot/(len(sys.argv)-1):>17.2f}")
