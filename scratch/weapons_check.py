import os, sys, json
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.common import read

def skel(x):
    if isinstance(x, dict):
        return {k: skel(v) for k, v in list(x.items())[:30]}
    if isinstance(x, list):
        return [skel(x[0])] if x else []
    return type(x).__name__


def strings(x, out):
    if isinstance(x, dict):
        for v in x.values():
            strings(v, out)
    elif isinstance(x, list):
        for v in x:
            strings(v, out)
    elif isinstance(x, str) and len(x) < 30:
        out[x] += 1


sid = sys.argv[1]
path = os.path.join(os.environ["STL_DATA_DIR"], f"events_{sid}_grid.jsonl.zst")

kill_shown = False
inv_shown = False
inv_strings = Counter()
kill_strings = Counter()
freeze_seen = 0

for env in read(path):
    for e in env.get("events", []):
        t = e.get("type", "")
        if t == "player-killed-player":
            body = {k: v for k, v in e.items() if k != "seriesState"}
            if not kill_shown:
                print("KILL EVENT structure:", json.dumps(skel(body)))
                kill_shown = True
            strings(body, kill_strings)
        if t == "round-ended-freezetime" and freeze_seen < 40:
            freeze_seen += 1
            ss = e.get("seriesState") or {}
            games = ss.get("games") or []
            if not games:
                continue
            for team in games[-1].get("teams") or []:
                for p in team.get("players") or []:
                    if not inv_shown:
                        print("PLAYER inventory structure:", json.dumps(skel(p.get("inventory"))))
                        print("PLAYER character structure:", json.dumps(skel(p.get("character"))))
                        inv_shown = True
                    strings(p.get("inventory"), inv_strings)

print("inventory strings (top 40):", inv_strings.most_common(40))
print("kill-event strings (top 40):", kill_strings.most_common(40))