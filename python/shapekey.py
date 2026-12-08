"""How far does a stateless key get? key(line) = tokens with every digit-bearing
token replaced by <*>. Pure function of the line: same on every replica, restart,
day and query. Compare grouping accuracy (GA) with Drain's final clusters."""
import csv, logging, re, sys
from collections import defaultdict
sys.path.insert(0, ".")
from stability import grouping_accuracy, new_miner
logging.disable(logging.CRITICAL)
SPLIT = re.compile(r"[\s=:,()\[\]{}\"']+")
def key(line):
    return " ".join("<*>" if any(c.isdigit() for c in t) else t for t in SPLIT.split(line.strip()) if t)
def drain_final(lines):
    m = new_miner(); cids = [m.add_log_message(l)["cluster_id"] for l in lines]; return cids
print(f"{'dataset':12}{'drain GA':>9}{'key GA':>8}{'keys/event':>11}{'events/key':>11}")
s = [0, 0, 0, 0]
for p in sys.argv[1:]:
    rows = list(csv.DictReader(open(p, newline="", encoding="utf-8", errors="replace")))
    lines = [r["Content"] for r in rows]; truth = [r["EventId"] for r in rows]
    k = [key(l) for l in lines]
    per_e = defaultdict(set); per_k = defaultdict(set)
    for a, t in zip(k, truth): per_e[t].add(a); per_k[a].add(t)
    v = (grouping_accuracy(drain_final(lines), truth), grouping_accuracy(k, truth),
         sum(map(len, per_e.values())) / len(per_e), sum(map(len, per_k.values())) / len(per_k))
    s = [x + y for x, y in zip(s, v)]
    print(f"{p.rsplit('/',1)[-1].split('_')[0]:12}{v[0]:>9.2f}{v[1]:>8.2f}{v[2]:>11.2f}{v[3]:>11.2f}")
n = len(sys.argv) - 1
print(f"{'MEAN':12}{s[0]/n:>9.2f}{s[1]/n:>8.2f}{s[2]/n:>11.2f}{s[3]/n:>11.2f}")
