"""analyze.py - compare one team with the league and print evidence-backed findings.

Reads LOCAL files from C9_OUT_DIR (rounds_*.json, duels_*.json). Never commit its output.
Settings (environment variables): TEAM (exact team name), MAP (for the duel map), PATCHES (e.g. 11,12,13),
Z (interval strictness, default 2.58 = 99%), MIN_N (minimum sample, default 20).
"""
import os, sys, json, glob, math
from collections import defaultdict

if __package__:
    from .common import CLASS, wilson
else:
    from common import CLASS, wilson

OUT = os.environ.get("C9_OUT_DIR", "out")
TEAM = os.environ.get("TEAM", "Cloud9")
MAPN = os.environ.get("MAP", "lotus")
PATCHES = {p for p in os.environ.get("PATCHES", "").split(",") if p}
Z = float(os.environ.get("Z", "2.58"))
MIN_N = int(os.environ.get("MIN_N", "20"))
CELL = int(os.environ.get("CELL_MERGE", "2"))

OPP = {"attacker": "defender", "defender": "attacker"}


def verdict(x, n, base):
    if n < MIN_N or base is None:
        return "too little data"
    if not 0 < base < 1:
        return "n/a"
    lo, hi = wilson(x, n, Z)
    return "ABOVE league" if base < lo else ("BELOW league" if base > hi else "in line")


def pct(a, b):
    return "-" if not b else f"{100 * a / b:.0f}%"


def keep(p):
    return not PATCHES or p in PATCHES


def load(prefix):
    out = {}
    for p in glob.glob(os.path.join(OUT, prefix + "_*.json")):
        d = json.load(open(p, encoding="utf-8"))
        out[d["map"]] = d
    return out


R, D = load("rounds"), load("duels")
if not R:
    sys.exit("No rounds_*.json found in " + OUT)
teams = next(iter(R.values()))["teams"]
tids = {k for k, v in teams.items() if v == TEAM}
if not tids:
    sys.exit(f"No team named exactly '{TEAM}'. Example names: {sorted(set(teams.values()))[:8]}")
print(f"TEAM {TEAM} (ids {sorted(tids)}) | patches: {sorted(PATCHES) or 'all'} | interval z={Z}, min sample={MIN_N}")
print("Verdicts compare the team with the whole league in the same situation. 'too little data' means no claim.\n")

# ---- 1. round situations -------------------------------------------------
lg, tm = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
for d in R.values():
    for patch, side, team, ot, pt, prev, fk, n, w in d["rounds"]:
        if not keep(patch):
            continue
        for k in (("buy", side, ot, pt), ("fk", side, fk), ("after", side, prev, ot)):
            lg[k][0] += n
            lg[k][1] += w
            if team in tids:
                tm[k][0] += n
                tm[k][1] += w
print("== ROUND WIN RATE BY BUY MATCHUP (own buy vs opponent buy) ==")
for side in ("attacker", "defender"):
    ks = sorted([k for k in tm if k[0] == "buy" and k[1] == side and tm[k][0] >= MIN_N], key=lambda k: -tm[k][0])
    for k in ks:
        n, w = tm[k]
        ln, lw = lg[k]
        print(f"  {side:8} {k[2]:>6} vs {k[3]:<6} rounds {n:>4}  team {pct(w, n):>4}  league {pct(lw, ln):>4}  {verdict(w, n, lw / ln if ln else None)}")
print("\n== FIRST KILL OF THE ROUND (team win rate when it got / gave the first kill) ==")
for side in ("attacker", "defender"):
    for fk in ("got", "gave"):
        k = ("fk", side, fk)
        n, w = tm[k]
        ln, lw = lg[k]
        print(f"  {side:8} {fk:>4} first kill  rounds {n:>4}  team {pct(w, n):>4}  league {pct(lw, ln):>4}  {verdict(w, n, lw / ln if ln else None)}")
print("\n== WHAT THEY BUY AFTER LOSING THE PREVIOUS ROUND (share of rounds, not pistol rounds) ==")
for side in ("attacker", "defender"):
    tn = sum(tm[("after", side, "L", t)][0] for t in ("full", "mixed", "light"))
    ln = sum(lg[("after", side, "L", t)][0] for t in ("full", "mixed", "light"))
    for t in ("full", "mixed", "light"):
        x, y = tm[("after", side, "L", t)][0], lg[("after", side, "L", t)][0]
        print(f"  {side:8} buys {t:>5}: team {pct(x, tn):>4} of {tn:>4}  league {pct(y, ln):>4}  {verdict(x, tn, y / ln if ln else None)}")

# ---- 2. plant timing -------------------------------------------------------
atk_t = sum(tm[k][0] for k in tm if k[0] == "buy" and k[1] == "attacker")
atk_l = sum(lg[k][0] for k in lg if k[0] == "buy" and k[1] == "attacker")
pl, pt_ = defaultdict(int), defaultdict(int)
for d in R.values():
    for patch, team, b, n in d["plants"]:
        if keep(patch):
            pl[b] += n
            if team in tids:
                pt_[b] += n
tp, lp = sum(pt_.values()), sum(pl.values())
print("\n== PLANT TIMING (attack rounds) ==")
print(f"  attack rounds with a plant: team {pct(tp, atk_t)} of {atk_t}  league {pct(lp, atk_l)}  {verdict(tp, atk_t, lp / atk_l if atk_l else None)}")
e_t, e_l = sum(v for b, v in pt_.items() if b < 40), sum(v for b, v in pl.items() if b < 40)
print(f"  plants before 40s into the round: team {pct(e_t, tp)} of {tp}  league {pct(e_l, lp)}  {verdict(e_t, tp, e_l / lp if lp else None)}")

# ---- 3. players ------------------------------------------------------------
lr = defaultdict(lambda: [0] * 6)
names, plyr = {}, defaultdict(lambda: defaultdict(lambda: [0] * 6))
for d in R.values():
    names.update(d.get("player_names", {}))
    for patch, side, team, pid, role, rounds, won, deaths, traded, fd, fdw in d["players"]:
        if not keep(patch):
            continue
        for i, v in enumerate((rounds, won, deaths, traded, fd, fdw)):
            lr[role][i] += v
            if team in tids:
                plyr[pid][role][i] += v
print("\n== PLAYER FACTS (compared with the league for the same roles; 100+ rounds only) ==")
out_rows = []
for pid, roles in plyr.items():
    rounds = sum(v[0] for v in roles.values())
    if rounds < 100:
        continue
    deaths = sum(v[2] for v in roles.values())
    traded = sum(v[3] for v in roles.values())
    fd = sum(v[4] for v in roles.values())
    fdw = sum(v[5] for v in roles.values())
    e_tr = sum(v[2] * lr[r][3] / lr[r][2] for r, v in roles.items() if lr[r][2])
    e_fd = sum(v[0] * lr[r][4] / lr[r][0] for r, v in roles.items() if lr[r][0])
    e_fw = sum(v[4] * lr[r][5] / lr[r][4] for r, v in roles.items() if lr[r][4])
    out_rows.append((names.get(pid) or pid, rounds, deaths, traded, e_tr, fd, e_fd, fdw, e_fw))
for nm, rounds, deaths, traded, e_tr, fd, e_fd, fdw, e_fw in sorted(out_rows, key=lambda r: -r[1]):
    print(f"  {nm} ({rounds} rounds)")
    print(f"    deaths that were traded: {pct(traded, deaths)} of {deaths} (league for same roles {pct(e_tr, deaths)})  {verdict(traded, deaths, e_tr / deaths if deaths else None)}")
    print(f"    dies first in their team: {pct(fd, rounds)} of rounds (league {pct(e_fd, rounds)})  {verdict(fd, rounds, e_fd / rounds)}")
    print(f"    team wins when this player dies first: {pct(fdw, fd)} of {fd} (league {pct(e_fw, fd)})  {verdict(fdw, fd, e_fw / fd if fd else None)}")

# ---- 4. weapon matchups ---------------------------------------------------
P, TW, TL = defaultdict(int), defaultdict(int), defaultdict(int)
for d in D.values():
    for patch, ks, kt, vt, kw, vw, kr, vr, band, gap, n in d["matchups"]:
        a, b = CLASS.get(kw), CLASS.get(vw)
        if not a or not b or not keep(patch):
            continue
        P[(a, b)] += n
        if kt in tids:
            TW[(a, b)] += n
        if vt in tids:
            TL[(b, a)] += n
print("\n== DUELS BY WEAPON CLASS (team weapon vs opponent weapon; kill weapon vs victim's weapon at round start) ==")
pairs = sorted({k for k in list(TW) + list(TL)}, key=lambda k: -(TW[k] + TL[k]))
for a, b in pairs:
    n = TW[(a, b)] + TL[(a, b)]
    if n < MIN_N or a == b:
        continue
    lrate = P[(a, b)] / (P[(a, b)] + P[(b, a)]) if P[(a, b)] + P[(b, a)] else None
    print(f"  team {a:>7} vs {b:<7} duels {n:>4}  team wins {pct(TW[(a, b)], n):>4}  league {('-' if lrate is None else f'{100 * lrate:.0f}%'):>4}  {verdict(TW[(a, b)], n, lrate)}")

# ---- 5. where on the map -------------------------------------------------
print(f"\n== WHERE DUELS ARE WON OR LOST ON {MAPN.upper()} (merged cells of {CELL}x{CELL} grid squares) ==")
d = D.get(MAPN)
if not d or "killer_side" not in d["place_columns"]:
    print("  skipped: duels file for this map is missing or was built before the side column was added. Rerun build_duels.py.")
else:
    L = defaultdict(lambda: {"attacker": 0, "defender": 0})
    T = defaultdict(lambda: {"win": 0, "loss": 0})
    for patch, ks, kt, vt, kc, band, cx, cy, n in d["places"]:
        if not keep(patch):
            continue
        c = (cx // CELL, cy // CELL)
        L[c][ks] += n
        if kt in tids:
            T[(ks, c)]["win"] += n
        if vt in tids:
            T[(OPP[ks], c)]["loss"] += n
    for side in ("attacker", "defender"):
        res = []
        tested = 0
        for (s, c), v in T.items():
            if s != side:
                continue
            n = v["win"] + v["loss"]
            lw, ll = L[c][side], L[c][OPP[side]]
            if n < MIN_N or lw + ll == 0:
                continue
            tested += 1
            base = lw / (lw + ll)
            res.append((v["win"] / n - base, c, v["win"], n, base, verdict(v["win"], n, base)))
        flagged = [r for r in res if r[5] in ("ABOVE league", "BELOW league")]
        print(f"  {side}: cells tested {tested}, flagged {len(flagged)} (strict interval; a few flags can still be chance)")
        for gap, c, w, n, base, vd in sorted(flagged, key=lambda r: r[0])[:6] + sorted(flagged, key=lambda r: -r[0])[:3]:
            print(f"    cell {c}: team won {w} of {n} ({pct(w, n)}), league {100 * base:.0f}%  {vd}")