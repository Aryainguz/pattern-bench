"""Pilot: how stable are Drain pattern IDs at ingestion time?

For each Loghub 2k sample (ground-truth EventId per line), stream lines in file
order and record the template string Drain assigns *at processing time* (what an
ingestion-time processor writes into the stored row). Compare scenarios:
  single   - one miner for the whole stream
  restart  - miner restarted halfway (collector restart / deploy)
  k4, k8   - round-robin across 4 / 8 independent miners (collector replicas)
Metrics:
  GA       - grouping accuracy using the stored template string as the group key
  per_evt  - mean number of distinct stored template strings per true event
  false_new- share of 2nd-half lines whose stored template never appeared in the
             1st half although their true event did ("new pattern" false alarms)
"""
import csv
import logging
import sys
from collections import defaultdict

from drain3 import TemplateMiner
from drain3.template_miner_config import TemplateMinerConfig

logging.disable(logging.CRITICAL)


def new_miner():
    cfg = TemplateMinerConfig()
    cfg.profiling_enabled = False
    return TemplateMiner(config=cfg)


def grouping_accuracy(pred, truth):
    groups = defaultdict(list)
    for i, p in enumerate(pred):
        groups[p].append(i)
    truth_size = defaultdict(int)
    for t in truth:
        truth_size[t] += 1
    correct = 0
    for idx in groups.values():
        ts = {truth[i] for i in idx}
        if len(ts) == 1 and truth_size[next(iter(ts))] == len(idx):
            correct += len(idx)
    return correct / len(truth)


def run(lines, scenario):
    n = len(lines)
    if scenario == "single":
        miners = [new_miner()]
        pick = lambda i: miners[0]
    elif scenario == "restart":
        miners = [new_miner(), new_miner()]
        pick = lambda i: miners[0] if i < n // 2 else miners[1]
    else:
        k = int(scenario[1:])
        miners = [new_miner() for _ in range(k)]
        pick = lambda i: miners[i % k]
    out = []
    for i, line in enumerate(lines):
        r = pick(i).add_log_message(line)
        out.append(r["template_mined"])
    return out


def metrics(pred, truth):
    n = len(truth)
    ga = grouping_accuracy(pred, truth)
    per = defaultdict(set)
    for p, t in zip(pred, truth):
        per[t].add(p)
    per_evt = sum(len(s) for s in per.values()) / len(per)
    first_t = set(truth[: n // 2])
    first_p = set(pred[: n // 2])
    eligible = [i for i in range(n // 2, n) if truth[i] in first_t]
    false_new = sum(pred[i] not in first_p for i in eligible) / max(1, len(eligible))
    return ga, per_evt, false_new


def main(paths):
    scen = ["single", "restart", "k4", "k8"]
    agg = {s: [0.0, 0.0, 0.0] for s in scen}
    print(f"{'dataset':12}" + "".join(f"{s:>26}" for s in scen))
    print(f"{'':12}" + "".join(f"{'GA  per_evt false_new':>26}" for s in scen))
    for path in paths:
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            rows = list(csv.DictReader(f))
        lines = [r["Content"] for r in rows]
        truth = [r["EventId"] for r in rows]
        name = path.rsplit("/", 1)[-1].split("_")[0]
        cells = []
        for s in scen:
            ga, pe, fn = metrics(run(lines, s), truth)
            agg[s][0] += ga
            agg[s][1] += pe
            agg[s][2] += fn
            cells.append(f"{ga:6.2f} {pe:7.2f} {fn:9.1%}")
        print(f"{name:12}" + "".join(f"{c:>26}" for c in cells))
    m = len(paths)
    print(f"{'MEAN':12}" + "".join(f"{agg[s][0]/m:6.2f} {agg[s][1]/m:7.2f} {agg[s][2]/m:9.1%}".rjust(26) for s in scen))


if __name__ == "__main__":
    main(sys.argv[1:])
