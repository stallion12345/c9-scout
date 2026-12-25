import os, sys, glob, pickle

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.common import read

OUT = os.environ["C9_OUT_DIR"]
ROOT = os.environ["STL_DATA_DIR"]
skipped = []
for p in glob.glob(os.path.join(OUT, "cache", "*.pkl")):
    with open(p, "rb") as f:
        if pickle.load(f) is None:
            skipped.append(os.path.basename(p)[:-4])
print("skipped series:", len(skipped))


for sid in sorted(skipped)[:12]:
    n_total = n_false = 0
    last = None
    for env in read(os.path.join(ROOT, "val", f"events_{sid}_grid.jsonl.zst")):
        for e in env.get("events", []):
            ss = e.get("seriesState")
            if not ss:
                continue
            n_total += 1
            v = ss.get("valid")
            if v is False:
                n_false += 1
            last = v
    print(sid, "snapshots:", n_total, "| valid=False snapshots:", n_false, "| final valid:", last)