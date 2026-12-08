"""Same replica test as converge.py, split by how often an event occurs.
If disagreement is only 'early training', frequent events should agree."""
import csv, logging, random, sys
from collections import defaultdict
sys.path.insert(0, ".")
from converge import new_miner, final_sets
logging.disable(logging.CRITICAL)

def main(paths, k=4, seed=7, bands=((4, 40), (40, 100), (100, 10**9))):
    agg = {b: [0, 0, 0, 0] for b in bands}  # bad events, events, bad lines, lines
    examples = []
    for path in paths:
        rows = list(csv.DictReader(open(path, newline="", encoding="utf-8", errors="replace")))
        lines = [r["Content"] for r in rows]; truth = [r["EventId"] for r in rows]
        n = len(lines); rng = random.Random(seed)
        rng.shuffle(o := list(range(n))); rng.shuffle(o); rng.shuffle(o)  # advance rng like converge.py
        assign = [rng.randrange(k) for _ in range(n)]
        rv = [final_sets(new_miner(), [i for i in range(n) if assign[i] == r], lines, truth) for r in range(k)]
        count = defaultdict(int)
        for t in truth: count[t] += 1
        for e, c in count.items():
            if not all(e in v for v in rv): continue
            bad = len({frozenset(v[e]) for v in rv}) > 1
            for b in bands:
                if b[0] <= c < b[1]:
                    a = agg[b]; a[0] += bad; a[1] += 1; a[2] += c * bad; a[3] += c
            if bad and c >= 100 and len(examples) < 4:
                examples.append((path.rsplit('/',1)[-1].split('_')[0], c, [sorted(v[e]) for v in rv]))
    for b, (be, e, bl, l) in agg.items():
        hi = "+" if b[1] > 10**8 else f"-{b[1]-1}"
        print(f"events with {b[0]}{hi} lines: {be}/{e} events disagree ({be/max(1,e):.0%}), {bl/max(1,l):.0%} of their lines")
    for name, c, sets in examples:
        print(f"\n{name} event with {c} lines, final templates per replica:")
        for r, s in enumerate(sets): print(f"  r{r}: {s[:2]}{' ...' if len(s) > 2 else ''}")

main(sys.argv[1:])
