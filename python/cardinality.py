"""Cardinality of a stateless pattern key on Loghub-2.0 (full, labeled).

For each dataset: lines, true event types (bounded by the code), distinct keys
under two masking rule sets, growth of keys from the first 10% of lines to all
lines, keys per event, grouping accuracy, and the event that splits the most
(with the words that make it split).

  v1: a token with a digit becomes <*>
  v2: v1, plus tokens that are long (>= 20 chars), paths/URLs ('/'), emails ('@'),
      or dotted names with 3+ parts (hosts, domains)
"""
import csv
import re
import sys
from collections import Counter, defaultdict

csv.field_size_limit(10**9)
SPLIT = re.compile(r"[\s=:,()\[\]{}\"']+")


def v1(t):
    return any(c.isdigit() for c in t)


def v2(t):
    return v1(t) or len(t) >= 20 or "/" in t or "@" in t or t.count(".") >= 2


def key(line, rule):
    return " ".join("<*>" if rule(t) else t for t in SPLIT.split(line.strip()) if t)


def grouping_accuracy(pred, truth):
    by_pred = defaultdict(list)
    for i, p in enumerate(pred):
        by_pred[p].append(i)
    size = Counter(truth)
    ok = 0
    for idx in by_pred.values():
        ts = {truth[i] for i in idx}
        if len(ts) == 1 and size[truth[idx[0]]] == len(idx):
            ok += len(idx)
    return ok / len(truth)


def worst_event(keys, truth):
    per = defaultdict(set)
    for k, t in zip(keys, truth):
        per[t].add(k)
    e, ks = max(per.items(), key=lambda kv: len(kv[1]))
    ks = list(ks)
    # Positions where same-length keys differ: those words are the unmasked variables.
    toks = [k.split(" ") for k in ks]
    n = Counter(len(t) for t in toks).most_common(1)[0][0]
    toks = [t for t in toks if len(t) == n]
    varying = [i for i in range(n) if len({t[i] for t in toks}) > 1]
    examples = [sorted({t[i] for t in toks})[:4] for i in varying[:2]]
    return e, len(ks), examples


def main(paths):
    hdr = f"{'dataset':10}{'lines':>10}{'events':>7}  {'rule':4}{'keys@10%':>10}{'keys':>8}{'growth':>7}{'keys/evt':>9}{'GA':>6}"
    print(hdr)
    for p in paths:
        with open(p, newline="", encoding="utf-8", errors="replace") as f:
            rows = list(csv.DictReader(f))
        lines = [r["Content"] for r in rows]
        truth = [r["EventId"] for r in rows]
        n = len(lines)
        name = p.rsplit("/", 1)[-1].split("_")[0]
        ev = len(set(truth))
        for rname, rule in (("v1", v1), ("v2", v2)):
            keys = [key(l, rule) for l in lines]
            k10 = len(set(keys[: n // 10]))
            k = len(set(keys))
            ga = grouping_accuracy(keys, truth)
            print(f"{name:10}{n:>10,}{ev:>7}  {rname:4}{k10:>10,}{k:>8,}{k / max(1, k10):>6.1f}x{k / ev:>9.1f}{ga:>6.2f}")
            e, nk, ex = worst_event(keys, truth)
            print(f"{'':10}  worst event {e}: {nk:,} keys; varying words e.g. {ex}")
        sys.stdout.flush()


if __name__ == "__main__":
    main(sys.argv[1:])
