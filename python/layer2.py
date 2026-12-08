"""Read-time merge, storage and rollup size for the stateless pattern key.

Per dataset (Loghub-2.0 full, labeled, file order = time order):
  keys       distinct v1 keys (digit tokens -> <*>)
  merged     groups after the read-time merge: keys that differ in exactly one
             position are joined when that position has >= T distinct values
             (many values = a variable). Linear: one signature per key position.
  unsure     positions with 2..T-1 values: too few to call a variable by rule
  GA         grouping accuracy of keys, then of merged groups
  key B/row  estimated stored bytes per row of a UInt64 key vs Body, ZSTD(3)
             on ~1 MB blocks like ClickHouse column files (not a ClickHouse run)
  rollup     rows a (key, chunk) rollup needs per 100k-line chunk vs raw rows
"""
import csv
import hashlib
import re
import struct
import sys
from collections import Counter, defaultdict

from compression import zstd

csv.field_size_limit(10**9)
SPLIT = re.compile(r"[\s=:,()\[\]{}\"']+")
T = 5
BLOCK = 1 << 20
CHUNK = 100_000


def key(line):
    return " ".join("<*>" if any(c.isdigit() for c in t) else t for t in SPLIT.split(line.strip()) if t)


def ga(pred, truth):
    by = defaultdict(list)
    for i, p in enumerate(pred):
        by[p].append(i)
    size = Counter(truth)
    ok = 0
    for idx in by.values():
        ts = {truth[i] for i in idx}
        if len(ts) == 1 and size[truth[idx[0]]] == len(idx):
            ok += len(idx)
    return ok / len(truth)


def merge(keys):
    parent = {k: k for k in keys}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    sig = defaultdict(list)
    for k in keys:
        toks = k.split(" ")
        for i in range(len(toks)):
            if toks[i] != "<*>":
                sig[(len(toks), i, tuple(toks[:i]), tuple(toks[i + 1 :]))].append(k)
    ask = 0
    for group in sig.values():
        if len(group) >= T:
            root = find(group[0])
            for k in group[1:]:
                parent[find(k)] = root
        elif len(group) >= 2:
            ask += 1
    return {k: find(k) for k in keys}, ask


def zbytes(buf):
    return sum(len(zstd.compress(buf[i : i + BLOCK], level=3)) for i in range(0, len(buf), BLOCK))


def main(paths):
    print(f"{'dataset':10}{'lines':>10}{'events':>7}{'keys':>7}{'merged':>7}{'unsure':>8}"
          f"{'GA key':>7}{'GA mrg':>7}{'key B/row':>10}{'body B/row':>11}{'rollup':>8}")
    for p in paths:
        lines, truth = [], []
        with open(p, newline="", encoding="utf-8", errors="replace") as f:
            r = csv.reader(f)
            h = next(r)
            ci, ei = h.index("Content"), h.index("EventId")
            for row in r:
                lines.append(row[ci])
                truth.append(row[ei])
        n = len(lines)
        keys = [key(l) for l in lines]
        distinct = set(keys)
        root, ask = merge(distinct)
        merged = [root[k] for k in keys]

        h8 = {k: hashlib.blake2b(k.encode(), digest_size=8).digest() for k in distinct}
        key_col = b"".join(h8[k] for k in keys)
        body_col = b"".join(struct.pack("<I", len(b)) + b for b in (l.encode() for l in lines))
        kb, bb = zbytes(key_col) / n, zbytes(body_col) / n

        rollup_rows = sum(len(set(keys[i : i + CHUNK])) for i in range(0, n, CHUNK))
        name = p.rsplit("/", 1)[-1].split("_")[0]
        print(f"{name:10}{n:>10,}{len(set(truth)):>7}{len(distinct):>7,}{len(set(root.values())):>7,}{ask:>8,}"
              f"{ga(keys, truth):>7.2f}{ga(merged, truth):>7.2f}{kb:>10.2f}{bb:>11.1f}{n / rollup_rows:>7,.0f}x")
        sys.stdout.flush()


if __name__ == "__main__":
    main(sys.argv[1:])
