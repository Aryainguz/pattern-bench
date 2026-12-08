"""Attacker-controlled usernames: real OpenSSH keys plus N synthetic
'Invalid user <name> from <*> port <*>' keys (letters only, so the digit mask
does not catch them). Cost of the read path: sort distinct keys + Drain on them."""
import csv, logging, os, random, resource, string, sys, time
sys.path.insert(0, ".")
from layer2 import key
from stability import new_miner
csv.field_size_limit(10**9); logging.disable(logging.CRITICAL)
with open(os.path.join(os.environ.get("DATA", "../data"), "OpenSSH_full.log_structured.csv"), newline="", encoding="utf-8", errors="replace") as f:
    r = csv.reader(f); h = next(r); ci = h.index("Content"); base = {key(row[ci]) for row in r}
rng = random.Random(1)
N = int(sys.argv[1])
names = {"".join(rng.choices(string.ascii_lowercase + "._-", k=rng.randint(3, 14))) for _ in range(N)}
keys = base | {f"Invalid user {u} from <*> port <*>" for u in names}
t = time.time(); s = sorted(keys); ts = time.time() - t
m = new_miner(); t = time.time()
for k in s: m.add_log_message(k)
td = time.time() - t
rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20
print(f"N={N:>9,}  keys={len(keys):>9,}  sort={ts:6.2f}s  drain={td:7.2f}s  clusters={len(m.drain.clusters):>5}  peak_rss={rss:6.0f} MB")
