import os, sys, glob, statistics, time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.common import read, wilson

D = os.environ["STL_DATA_DIR"]

def cname(c):
    return (c.get("name") or c.get("id")) if isinstance(c, dict) else c


den = defaultdict(int)
num = defaultdict(set)
seen = defaultdict(set)
skipped = used = 0
shown = False


def process(fpath, sid, ability):
    global shown
    rnd = defaultdict(int)
    for env in read(fpath):
        for e in env.get("events", []):
            t = e.get("type", "")
            ss = e.get("seriesState")
            if not ss or "!" in t:
                continue
            if ss.get("valid") is False:
                return False
            games = ss.get("games") or []
            if not games:
                continue
            g = games[-1]
            gid = g.get("id")
            mp = (g.get("map") or {}).get("name")
            if t == "game-started-round":
                rnd[gid] += 1
                for team in g.get("teams") or []:
                    for p in team.get("players") or []:
                        if not shown:
                            print("character field type:", type(p.get("character")).__name__)
                            shown = True
                        ch = cname(p.get("character"))
                        if ch:
                            den[(team.get("id"), mp, team.get("side"), ch)] += 1
            elif t == "player-used-ability" and e.get("id") in ability:
                actor = (e.get("actor") or {}).get("id")
                for team in g.get("teams") or []:
                    for p in team.get("players") or []:
                        if p.get("id") == actor:
                            ch = cname(p.get("character"))
                            ab = ability[e["id"]]
                            side = team.get("side")
                            num[(team.get("id"), mp, side, ch, ab)].add((sid, gid, rnd[gid]))
                            seen[(mp, side, ch)].add(ab)
    return True


MAX = int(os.environ.get("MAX_SERIES", "0"))
files = sorted(glob.glob(os.path.join(D, "events_*_grid.jsonl.zst")))
if MAX:
    files = files[:MAX]
t0 = time.time()
for i, fpath in enumerate(files, 1):
    sid = os.path.basename(fpath).split("_")[1]
    print(f"[{i}/{len(files)}] series {sid}  elapsed {round(time.time() - t0)}s", flush=True)
    spath = os.path.join(D, f"{sid}.jsonl.zst")
    if not os.path.exists(spath):
        continue
    ability = {r["grid_event_id"]: r["ability"] for r in read(spath) if r.get("in_grid")}
    if process(fpath, sid, ability):
        used += 1
    else:
        skipped += 1

print("team-map-side-agent combos:", len(den), "| with >=5 rounds:", sum(1 for n in den.values() if n >= 5))
print("ability cells with any use:", len(num))

groups = defaultdict(list)
for (team, mp, side, ch), n in den.items():
    if n < 5:
        continue
    for ab in seen.get((mp, side, ch), ()):
        x = len(num.get((team, mp, side, ch, ab), ()))
        groups[(mp, side, ch, ab)].append((n, min(x, n)))

print("groups before size filter:", len(groups))
print("groups with >=3 teams:", sum(1 for r in groups.values() if len(r) >= 3))

ratios = []
cells = flagged = 0
for key, rows in groups.items():
    if len(rows) < 3:
        continue
    sn = sum(n for n, _ in rows)
    sx = sum(x for _, x in rows)
    for n, x in rows:
        if sn > n:
            po = (sx - x) / (sn - n)
            lo, hi = wilson(x, n)
            cells += 1
            if po < lo or po > hi:
                flagged += 1
    p = sx / sn
    if 0.05 < p < 0.95:
        chi = sum((x - n * p) ** 2 / (n * p * (1 - p)) for n, x in rows)
        ratios.append((chi / (len(rows) - 1), key, len(rows)))

print("series used:", used, "skipped invalid:", skipped)
print("dispersion groups evaluated:", len(ratios))
if ratios:
    vals = sorted(r[0] for r in ratios)
    print("median dispersion ratio:", round(statistics.median(vals), 2))
    print("share of groups above 1.5:", round(sum(v > 1.5 for v in vals) / len(vals), 2))
print("team cells tested:", cells, "| flagged unusual vs the other teams:", flagged,
      "| share:", round(flagged / cells, 2) if cells else None)