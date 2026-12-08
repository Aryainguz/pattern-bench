"""Ablation: does the accuracy gain come from dedup, from sorting, or both?
Same digit masks everywhere; Drain (drain3 defaults) is fed:
  A  every line, stream order            (baseline)
  B  every line, sorted
  C  distinct keys, first-seen order
  D  distinct keys, sorted               (the 0.82 result)
  E  distinct keys, reverse sorted
  F  distinct keys, hash order
  G  distinct keys, by token count then sorted
  R  distinct keys, random order (mean of 3 seeds)
Each line gets the cluster its key (or itself) landed in."""
import csv
import hashlib
import logging
import random
import sys

sys.path.insert(0, ".")
from layer2 import ga, key
from stability import new_miner

csv.field_size_limit(10**9)
logging.disable(logging.CRITICAL)


def mine(seq):
    m = new_miner()
    return {k: m.add_log_message(k)["cluster_id"] for k in seq}


def run_lines(order, keys):
    m = new_miner()
    cid = [None] * len(keys)
    for i in order:
        cid[i] = m.add_log_message(keys[i])["cluster_id"]
    return cid


def main(paths):
    cols = ["A", "B", "C", "D", "E", "F", "G", "R"]
    print(f"{'dataset':10}" + "".join(f"{c:>6}" for c in cols))
    tot = dict.fromkeys(cols, 0.0)
    for p in paths:
        lines, truth = [], []
        with open(p, newline="", encoding="utf-8", errors="replace") as f:
            r = csv.reader(f)
            h = next(r)
            ci, ei = h.index("Content"), h.index("EventId")
            for row in r:
                lines.append(row[ci])
                truth.append(row[ei])
        keys = [key(l) for l in lines]
        n = len(keys)
        first_seen = list(dict.fromkeys(keys))
        s = sorted(first_seen)
        res = {
            "A": run_lines(range(n), keys),
            "B": run_lines(sorted(range(n), key=keys.__getitem__), keys),
        }
        for c, seq in (
            ("C", first_seen),
            ("D", s),
            ("E", s[::-1]),
            ("F", sorted(first_seen, key=lambda k: hashlib.blake2b(k.encode(), digest_size=8).digest())),
            ("G", sorted(first_seen, key=lambda k: (k.count(" "), k))),
        ):
            cid = mine(seq)
            res[c] = [cid[k] for k in keys]
        g = {c: ga(v, truth) for c, v in res.items()}
        rs = []
        for seed in range(3):
            seq = first_seen[:]
            random.Random(seed).shuffle(seq)
            cid = mine(seq)
            rs.append(ga([cid[k] for k in keys], truth))
        g["R"] = sum(rs) / 3
        for c in cols:
            tot[c] += g[c]
        name = p.rsplit("/", 1)[-1].split("_")[0]
        print(f"{name:10}" + "".join(f"{g[c]:>6.2f}" for c in cols))
        sys.stdout.flush()
    m = len(paths)
    print(f"{'MEAN':10}" + "".join(f"{tot[c] / m:>6.2f}" for c in cols))


if __name__ == "__main__":
    main(sys.argv[1:])
