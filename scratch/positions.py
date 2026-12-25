import os, sys, statistics
from datetime import datetime
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.common import read

def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()

sid = sys.argv[1]
feed = os.path.join(os.environ["STL_DATA_DIR"], f"events_{sid}_grid.jsonl.zst")
shown = False
snaps = withpos = 0
last, changes, types_pos = {}, {}, Counter()

for env in read(feed):
    t = ts(env["occurredAt"])
    for e in env.get("events", []):
        ss = e.get("seriesState")
        if not ss:
            continue
        snaps += 1
        found = False
        for g in ss.get("games") or []:
            for team in g.get("teams") or []:
                for p in team.get("players") or []:
                    if not shown:
                        print("seriesState keys:", sorted(ss.keys()))
                        print("game keys:", sorted(g.keys()))
                        print("team keys:", sorted(team.keys()))
                        print("player keys:", sorted(p.keys()))
                        shown = True
                    pos = p.get("position")
                    if isinstance(pos, dict) and pos.get("x") is not None:
                        found = True
                        xy = (round(pos["x"]), round(pos["y"]))
                        pid = p.get("id")
                        if last.get(pid) != xy:
                            changes.setdefault(pid, []).append(t)
                            last[pid] = xy
        if found:
            withpos += 1
            types_pos[e.get("type")] += 1

print("snapshots:", snaps, "with any player position:", withpos)
print("event types with positions:", types_pos.most_common(8))
gaps = []
for ts_list in changes.values():
    gaps += [b - a for a, b in zip(ts_list, ts_list[1:]) if b > a]
if gaps:
    gaps.sort()
    print("seconds between position changes: median", round(statistics.median(gaps), 2),
          "p90", round(gaps[int(len(gaps) * 0.9)], 2))