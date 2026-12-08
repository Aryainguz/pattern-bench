import csv, logging, sys
sys.path.insert(0, sys.argv[1])
from stability import new_miner, grouping_accuracy
logging.disable(logging.CRITICAL)
tot = [0, 0]
for path in sys.argv[2:]:
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8", errors="replace")))
    truth = [r["EventId"] for r in rows]
    m = new_miner()
    ids, stored = [], []
    for r in rows:
        res = m.add_log_message(r["Content"])
        ids.append(res["cluster_id"]); stored.append(res["template_mined"])
    a, b = grouping_accuracy(ids, truth), grouping_accuracy(stored, truth)
    tot[0] += a; tot[1] += b
    print(f"{path.rsplit('/',1)[-1].split('_')[0]:12} final-cluster GA {a:.2f}   stored-template GA {b:.2f}")
print(f"{'MEAN':12} final-cluster GA {tot[0]/(len(sys.argv)-2):.2f}   stored-template GA {tot[1]/(len(sys.argv)-2):.2f}")
