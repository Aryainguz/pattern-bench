"""Drain (drain3, default config, one instance) on the same full datasets:
grouping accuracy and number of clusters it holds in memory at the end."""
import csv, logging, sys, time
sys.path.insert(0, ".")
from layer2 import ga
from stability import new_miner
csv.field_size_limit(10**9); logging.disable(logging.CRITICAL)
print(f"{'dataset':10}{'lines':>10}{'clusters':>9}{'GA':>6}{'lines/s':>9}")
for p in sys.argv[1:]:
    lines, truth = [], []
    with open(p, newline="", encoding="utf-8", errors="replace") as f:
        r = csv.reader(f); h = next(r); ci, ei = h.index("Content"), h.index("EventId")
        for row in r: lines.append(row[ci]); truth.append(row[ei])
    m = new_miner(); t = time.time()
    cids = [m.add_log_message(l)["cluster_id"] for l in lines]
    dt = time.time() - t
    print(f"{p.rsplit('/',1)[-1].split('_')[0]:10}{len(lines):>10,}{len(m.drain.clusters):>9,}{ga(cids, truth):>6.2f}{len(lines)/dt:>9,.0f}")
    sys.stdout.flush()
