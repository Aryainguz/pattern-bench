"""Do Drain's FINAL templates converge across replicas and input orders?

The OTel drainprocessor README says instances "converge on identical templates
because the Drain algorithm is deterministic". This checks that on Loghub 2k
samples using drain3 (same algorithm; not the Go port).

For each true event E, collect the set of final templates its lines end up in:
  order test   - one miner, same lines fed in 4 orders (file, reversed, 2 shuffles)
  replica test - 4 miners, lines dealt randomly (like a load balancer)
An event "disagrees" if the template sets are not all equal.
Only events seen by every replica count in the replica test.
"""
import csv
import logging
import random
import sys
from collections import defaultdict

from drain3 import TemplateMiner
from drain3.template_miner_config import TemplateMinerConfig

logging.disable(logging.CRITICAL)


def new_miner():
    cfg = TemplateMinerConfig()
    cfg.profiling_enabled = False
    return TemplateMiner(config=cfg)


def final_sets(miner, idxs, lines, truth):
    """Mine lines[idxs] in that order; return {event: set(final templates)}."""
    cids = [(i, miner.add_log_message(lines[i])["cluster_id"]) for i in idxs]
    out = defaultdict(set)
    for i, cid in cids:
        out[truth[i]].add(miner.drain.id_to_cluster[cid].get_template())
    return out


def disagreement(views, truth):
    """views: list of {event: set}. Return (% events disagreeing, % lines in them)."""
    count = defaultdict(int)
    for t in truth:
        count[t] += 1
    events = [e for e in count if all(e in v for v in views)]
    bad = [e for e in events if len({frozenset(v[e]) for v in views}) > 1]
    lines_bad = sum(count[e] for e in bad)
    lines_all = sum(count[e] for e in events)
    return len(bad) / max(1, len(events)), lines_bad / max(1, lines_all), len(events)


def main(paths, k=4, seed=7):
    print(f"{'dataset':12}{'order: events  lines':>24}{f'{k} replicas: events  lines':>32}")
    tot = [0.0, 0.0, 0.0, 0.0]
    for path in paths:
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            rows = list(csv.DictReader(f))
        lines = [r["Content"] for r in rows]
        truth = [r["EventId"] for r in rows]
        n = len(lines)
        rng = random.Random(seed)

        orders = [list(range(n)), list(range(n))[::-1]]
        for _ in range(2):
            o = list(range(n))
            rng.shuffle(o)
            orders.append(o)
        ov = [final_sets(new_miner(), o, lines, truth) for o in orders]
        oe, ol, _ = disagreement(ov, truth)

        assign = [rng.randrange(k) for _ in range(n)]
        rv = [
            final_sets(new_miner(), [i for i in range(n) if assign[i] == r], lines, truth)
            for r in range(k)
        ]
        re_, rl, _ = disagreement(rv, truth)

        name = path.rsplit("/", 1)[-1].split("_")[0]
        print(f"{name:12}{oe:>14.0%}{ol:>8.0%}{re_:>22.0%}{rl:>8.0%}")
        for j, v in enumerate((oe, ol, re_, rl)):
            tot[j] += v
    m = len(paths)
    print(f"{'MEAN':12}{tot[0]/m:>14.0%}{tot[1]/m:>8.0%}{tot[2]/m:>22.0%}{tot[3]/m:>8.0%}")


if __name__ == "__main__":
    main(sys.argv[1:])
