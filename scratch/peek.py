import os, sys, json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.common import read

def skel(x):
    if isinstance(x, dict):
        return {k: skel(v) for k, v in list(x.items())[:25]}
    if isinstance(x, list):
        return [skel(x[0])] if x else []
    return type(x).__name__


WANT = ["team-won-round", "game-ended-round", "player-completed-plantBomb",
        "player-completed-defuseBomb", "player-completed-explodeBomb"]
root = os.environ["STL_DATA_DIR"]
sid = sys.argv[1]
seen = set()
first_env = True
for env in read(os.path.join(root, "val", f"events_{sid}_grid.jsonl.zst")):
    if first_env:
        print("ENVELOPE keys:", sorted(k for k in env if k != "events"))
        print("occurredAt example:", env.get("occurredAt"))
        first_env = False
    for e in env.get("events", []):
        t = e.get("type")
        if t in WANT and t not in seen:
            seen.add(t)
            body = {k: v for k, v in e.items() if k not in ("seriesState", "seriesStateDelta")}
            print(t, "->", json.dumps(skel(body)))
    if len(seen) == len(WANT):
        break
print("not found:", [w for w in WANT if w not in seen])