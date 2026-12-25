import csv, os
from collections import defaultdict, Counter
rows = [r for r in csv.DictReader(open(os.path.join(os.environ["STL_DATA_DIR"], "games.csv"), encoding="utf-8")) if r.get("title") == "val"]

def num(x):
    try: return int(x)
    except: return None

per = defaultdict(lambda: [0, 0])
for r in rows:
    s1, s2 = num(r.get("team1_score")), num(r.get("team2_score"))
    if s1 is None or s2 is None:
        continue
    for k in ("team1", "team2"):
        key = (r[k + "_name"], r.get("map"))
        per[key][0] += 1
        per[key][1] += s1 + s2

print("team-map pairs:", len(per))
for n in (2, 3, 5, 8):
    print(f"pairs with >= {n} games:", sum(1 for v in per.values() if v[0] >= n))
print("Cloud9 teams by map (games, rounds):")
for (team, m), v in sorted(per.items()):
    if "Cloud9" in team:
        print(" ", team, m, v)