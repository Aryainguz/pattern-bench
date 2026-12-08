"""Drain run only on the distinct keys, in sorted order (a canonical order), so the
result depends only on the set of keys: same on any replica, query or day.
Each line gets the cluster of its key. Compare GA with Drain on raw lines."""
import csv, logging, sys
sys.path.insert(0, ".")
from layer2 import ga, key
from stability import new_miner
csv.field_size_limit(10**9); logging.disable(logging.CRITICAL)
print(f"{'dataset':10}{'keys':>7}{'clusters':>9}{'GA':>6}")
tot = 0
for p in sys.argv[1:]:
    lines, truth = [], []
    with open(p, newline="", encoding="utf-8", errors="replace") as f:
        r = csv.reader(f); h = next(r); ci, ei = h.index("Content"), h.index("EventId")
        for row in r: lines.append(row[ci]); truth.append(row[ei])
    keys = [key(l) for l in lines]
    m = new_miner()
    cid = {k: m.add_log_message(k)["cluster_id"] for k in sorted(set(keys))}
    g = ga([cid[k] for k in keys], truth); tot += g
    print(f"{p.rsplit('/',1)[-1].split('_')[0]:10}{len(cid):>7,}{len(m.drain.clusters):>9,}{g:>6.2f}")
print(f"{'MEAN':10}{'':>16}{tot/(len(sys.argv)-1):>6.2f}")
