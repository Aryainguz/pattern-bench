"""Accuracy with the cheap key (digit runs deleted, like ClickHouse
replaceRegexpAll(Body, '\\d+', '')): Drain on distinct cheap keys, sorted and
random order (mean of 3), vs Drain on every line with the two-pass key masks."""
import csv, logging, random, re, sys
sys.path.insert(0, ".")
from layer2 import ga, key
from stability import new_miner
csv.field_size_limit(10**9); logging.disable(logging.CRITICAL)
DIG = re.compile(r"[0-9]+")
def mine(seq):
    m = new_miner(); return {k: m.add_log_message(k)["cluster_id"] for k in seq}
print(f"{'dataset':10}{'keys':>8}{'stream':>8}{'sorted':>8}{'random':>8}")
tot = [0, 0, 0]
for p in sys.argv[1:]:
    lines, truth = [], []
    with open(p, newline="", encoding="utf-8", errors="replace") as f:
        r = csv.reader(f); h = next(r); ci, ei = h.index("Content"), h.index("EventId")
        for row in r: lines.append(row[ci]); truth.append(row[ei])
    m = new_miner(); base = ga([m.add_log_message(key(l))["cluster_id"] for l in lines], truth)
    ck = [DIG.sub("", l) for l in lines]
    first = list(dict.fromkeys(ck))
    cid = mine(sorted(first)); s = ga([cid[k] for k in ck], truth)
    rs = 0
    for seed in range(3):
        q = first[:]; random.Random(seed).shuffle(q); cid = mine(q); rs += ga([cid[k] for k in ck], truth) / 3
    for j, v in enumerate((base, s, rs)): tot[j] += v
    print(f"{p.rsplit('/',1)[-1].split('_')[0]:10}{len(first):>8,}{base:>8.2f}{s:>8.2f}{rs:>8.2f}"); sys.stdout.flush()
n = len(sys.argv) - 1
print(f"{'MEAN':10}{'':>8}{tot[0]/n:>8.2f}{tot[1]/n:>8.2f}{tot[2]/n:>8.2f}")
