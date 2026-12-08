"""Event types FOUND: a type counts as found when some Drain group holds only that
type's lines (a clean group it can be reported from).
  sample : Drain on a 10k random sample of raw lines (ClickStack's default size);
           group needs >= 2 sampled lines (emerging_signals' floor). Mean of 3 seeds.
  exact  : Drain on all distinct keys (sorted), every line mapped through its key.
           key2 = two-pass key, cheap = digit runs deleted."""
import csv, logging, random, re, sys
from collections import defaultdict
sys.path.insert(0, ".")
from layer2 import key
from stability import new_miner
csv.field_size_limit(10**9); logging.disable(logging.CRITICAL)
DIG = re.compile(r"[0-9]+")

def found(groups, truth_of, min_lines):
    """groups: {cluster: [line idx]}. Types with a clean group of >= min_lines."""
    out = set()
    for idx in groups.values():
        ts = {truth_of[i] for i in idx}
        if len(ts) == 1 and len(idx) >= min_lines:
            out |= ts
    return out

def exact(keys):
    m = new_miner(); cid = {k: m.add_log_message(k)["cluster_id"] for k in sorted(set(keys))}
    g = defaultdict(list)
    for i, k in enumerate(keys): g[cid[k]].append(i)
    return g

print(f"{'dataset':10}{'types':>6}{'sample':>8}{'exact key2':>11}{'exact cheap':>12}")
tot = [0, 0, 0]
for p in sys.argv[1:]:
    lines, truth = [], []
    with open(p, newline="", encoding="utf-8", errors="replace") as f:
        r = csv.reader(f); h = next(r); ci, ei = h.index("Content"), h.index("EventId")
        for row in r: lines.append(row[ci]); truth.append(row[ei])
    n, T = len(lines), len(set(truth))
    s = 0
    for seed in range(3):
        idx = random.Random(seed).sample(range(n), min(10_000, n))
        m = new_miner(); g = defaultdict(list)
        for i in idx: g[m.add_log_message(lines[i])["cluster_id"]].append(i)
        s += len(found(g, truth, 2)) / T / 3
    e2 = len(found(exact([key(l) for l in lines]), truth, 1)) / T
    ec = len(found(exact([DIG.sub("", l) for l in lines]), truth, 1)) / T
    for j, v in enumerate((s, e2, ec)): tot[j] += v
    print(f"{p.rsplit('/',1)[-1].split('_')[0]:10}{T:>6}{s:>8.0%}{e2:>11.0%}{ec:>12.0%}"); sys.stdout.flush()
k = len(sys.argv) - 1
print(f"{'MEAN':10}{'':>6}{tot[0]/k:>8.0%}{tot[1]/k:>11.0%}{tot[2]/k:>12.0%}")
