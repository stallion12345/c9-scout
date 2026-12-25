import os, json, glob
from collections import defaultdict

OUT = os.environ["C9_OUT_DIR"]
tot = defaultdict(int)
unk = {k: defaultdict(int) for k in ("gap", "victim_weapon", "distance", "killer_weapon")}
for p in glob.glob(os.path.join(OUT, "duels_*.json")):
    d = json.load(open(p, encoding="utf-8"))
    for r in d["matchups"]:
        patch, side, kt, vt, kw, vw, kr, vr, band, gap, n = r
        tot[patch] += n
        if gap == "unknown":
            unk["gap"][patch] += n
        if vw == "unknown":
            unk["victim_weapon"][patch] += n
        if band == "unknown":
            unk["distance"][patch] += n
        if kw == "unknown":
            unk["killer_weapon"][patch] += n

print("patch | kills | % gap unknown | % victim weapon unknown | % distance unknown | % killer weapon unknown")
for patch in sorted(tot):
    t = tot[patch]
    pct = lambda k: str(round(100 * unk[k][patch] / t)) + "%"
    print(patch, "|", t, "|", pct("gap"), "|", pct("victim_weapon"), "|", pct("distance"), "|", pct("killer_weapon"))