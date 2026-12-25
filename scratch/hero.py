import os, json, glob
from collections import defaultdict

OUT = os.environ["C9_OUT_DIR"]
BANDS = ["close", "mid", "long", "very_long"]
vp = defaultdict(lambda: [0, 0])      # band -> [vandal kills phantom, phantom kills vandal]
vp_patch = defaultdict(lambda: [0, 0])
c9 = defaultdict(lambda: [0, 0])      # (map, team) -> [kills, deaths]

for p in glob.glob(os.path.join(OUT, "duels_*.json")):
    d = json.load(open(p, encoding="utf-8"))
    mp = d["map"]
    c9ids = {k for k, v in d["teams"].items() if str(v).startswith("Cloud9")}
    for r in d["matchups"]:
        patch, side, kt, vt, kw, vw, kr, vr, band, gap, n = r
        if gap == "even" and band in BANDS:
            if kw == "vandal" and vw == "phantom":
                vp[band][0] += n
                vp_patch[(patch, band)][0] += n
            if kw == "phantom" and vw == "vandal":
                vp[band][1] += n
                vp_patch[(patch, band)][1] += n
        if kt in c9ids:
            c9[(mp, d["teams"][kt])][0] += n
        if vt in c9ids:
            c9[(mp, d["teams"][vt])][1] += n

print("Vandal killed Phantom-holder vs Phantom killed Vandal-holder (even loadout), by distance band:")
for b in BANDS:
    v, ph = vp[b]
    t = v + ph
    print(f"  {b:>9}: vandal {v:>5}  phantom {ph:>5}  vandal share {round(100 * v / t) if t else 0}%  (n={t})")

print("\nsame, by major patch:")
for patch in sorted({k[0] for k in vp_patch}):
    row = []
    for b in BANDS:
        v, ph = vp_patch[(patch, b)]
        t = v + ph
        row.append(f"{b}:{round(100 * v / t) if t else '-'}%(n={t})")
    print(" patch", patch, "|", "  ".join(row))

print("\nCloud9 kills/deaths by map and team:")
for (mp, name), (k, dth) in sorted(c9.items(), key=lambda x: -x[1][0] - x[1][1])[:12]:
    print(f"  {mp:>8} {name:>10}: kills {k}, deaths {dth}")