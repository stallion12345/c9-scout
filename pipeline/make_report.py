"""make_report.py - build a small LOCAL report for one team from stage 1 and stage 2 output.

Reads C9_OUT_DIR (rounds_*.json, duels_*.json). Writes report_<team>.json there.
The report is derived from licensed data: never commit it.
Settings (environment variables): TEAM (exact name), PATCHES (e.g. 11,12,13), Z (default 2.58), MIN_N (default 30).
"""
import os, sys, json, glob, math, re
from collections import defaultdict

if __package__:
    from .common import CLASS, wilson
else:
    from common import CLASS, wilson

OUT = os.environ.get("C9_OUT_DIR", "out")
TEAM = os.environ.get("TEAM", "Cloud9")
PATCHES = {p for p in os.environ.get("PATCHES", "").split(",") if p}
Z = float(os.environ.get("Z", "2.58"))
MIN_N = int(os.environ.get("MIN_N", "30"))

CAUTION = {
    "round win rate by buy matchup": "Mostly reflects overall team strength, not a habit.",
    "round win rate by first kill": "Partly reflects overall team strength.",
    "round win rate after losing the previous round": "Compares the after-loss versus after-win change with the same-side league difference.",
    "player: team wins when this player dies first": "Small samples per player; treat as a lead, not a verdict.",
}


def keep(p):
    return not PATCHES or p in PATCHES


def load(prefix):
    out = {}
    for p in sorted(glob.glob(os.path.join(OUT, prefix + "_*.json"))):
        d = json.load(open(p, encoding="utf-8"))
        out[d["map"]] = d
    return out


def stat(x, n, base):
    out = {"x": x, "n": n, "team": (x / n if n else None), "league": base}
    if n < MIN_N or base is None or not 0 < base < 1:
        out.update(verdict="too little data", ci=None, z=None)
        return out
    lo, hi = wilson(x, n, Z)
    z = (x / n - base) / math.sqrt(base * (1 - base) / n)
    out.update(ci=[lo, hi], z=z, verdict="ABOVE league" if base < lo else ("BELOW league" if base > hi else "in line"))
    return out


R, D = load("rounds"), load("duels")
if not R:
    sys.exit("No rounds_*.json found in " + OUT)
teams = next(iter(R.values()))["teams"]
tids = {k for k, v in teams.items() if v == TEAM}
if not tids:
    sys.exit(f"No team named exactly '{TEAM}'. Examples: {sorted(set(teams.values()))[:8]}")
names = {}
for d in R.values():
    names.update(d.get("player_names", {}))

fam = defaultdict(list)  # family -> [(z, team, label, x, n, base)]


def test(family, team, label, x, n, base):
    if n < MIN_N or not 0 < base < 1:
        return
    fam[family].append(((x / n - base) / math.sqrt(base * (1 - base) / n), team, label, x, n, base))


# ---- round families -------------------------------------------------------
bounce_lg, bounce_tm = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
buy, fk, aft = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), defaultdict(int)
atk, atk_all = defaultdict(int), 0
for d in R.values():
    for patch, side, team, ot, pt, prev, k, n, w in d["rounds"]:
        if not keep(patch):
            continue
        if ot == "full" and pt == "full" and prev in ("W", "L"):
            bounce_tm[(team, side, prev)][0] += n
            bounce_tm[(team, side, prev)][1] += w
            bounce_lg[(side, prev)][0] += n
            bounce_lg[(side, prev)][1] += w
        buy[(team, side, ot, pt)][0] += n
        buy[(team, side, ot, pt)][1] += w
        fk[(team, side, k)][0] += n
        fk[(team, side, k)][1] += w
        if prev == "L" and ot in ("full", "mixed", "light"):
            aft[(team, side, ot)] += n
        if side == "attacker":
            atk[team] += n
lb, lf, la = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), defaultdict(int)
for (team, *k), v in buy.items():
    lb[tuple(k)][0] += v[0]
    lb[tuple(k)][1] += v[1]
for (team, *k), v in fk.items():
    lf[tuple(k)][0] += v[0]
    lf[tuple(k)][1] += v[1]
for (team, *k), v in aft.items():
    la[tuple(k)] += v
for (team, side, ot, pt), (n, w) in buy.items():
    ln, lw = lb[(side, ot, pt)]
    if ln:
        test("round win rate by buy matchup", team, f"{side}: {ot} buy vs {pt} buy", w, n, lw / ln)
for (team, side, k), (n, w) in fk.items():
    ln, lw = lf[(side, k)]
    if k in ("got", "gave") and ln:
        test("round win rate by first kill", team, f"{side}: when they {k} the first kill", w, n, lw / ln)
for (team, side, ot), x in list(aft.items()):
    tn = sum(aft.get((team, side, t), 0) for t in ("full", "mixed", "light"))
    ln = sum(la.get((side, t), 0) for t in ("full", "mixed", "light"))
    if ln:
        test("what they buy after a loss", team, f"{side}: buys {ot} after a loss", x, tn, la.get((side, ot), 0) / ln)

for team, side in sorted({(team, side) for team, side, prev in bounce_tm if prev == "L"}):
    n_loss, w_loss = bounce_tm[(team, side, "L")]
    n_win, w_win = bounce_tm.get((team, side, "W"), (0, 0))
    league_n_loss, league_w_loss = bounce_lg[(side, "L")]
    league_n_win, league_w_win = bounce_lg[(side, "W")]
    if min(n_loss, n_win) < MIN_N or not league_n_loss or not league_n_win:
        continue
    p_loss, p_win = w_loss / n_loss, w_win / n_win
    league_diff = league_w_loss / league_n_loss - league_w_win / league_n_win
    se = math.sqrt(p_loss * (1 - p_loss) / n_loss + p_win * (1 - p_win) / n_win)
    if se == 0:
        continue
    team_diff = p_loss - p_win
    z = (team_diff - league_diff) / se
    fam["round win rate after losing the previous round"].append(
        (z, team, f"{side}: after-loss vs after-win win-rate change", team_diff, 1, league_diff)
    )

# ---- plants ----------------------------------------------------------------
BUCKETS = list(range(0, 130, 10))
pl, early = defaultdict(int), defaultdict(int)
hist = defaultdict(lambda: defaultdict(int))
for d in R.values():
    for patch, team, b, n in d["plants"]:
        if keep(patch):
            pl[team] += n
            hist[team][b] += n
            if b < 40:
                early[team] += n
la_, lp_, le_ = sum(atk.values()), sum(pl.values()), sum(early.values())
for team in atk:
    test("plant behaviour", team, "attack rounds with a plant", pl[team], atk[team], lp_ / la_)
    if pl[team]:
        test("plant behaviour", team, "plants before 40s", early[team], pl[team], le_ / lp_ if lp_ else 0)

# ---- players ---------------------------------------------------------------
lr = defaultdict(lambda: [0] * 6)
pr = defaultdict(lambda: defaultdict(lambda: [0] * 6))
for d in R.values():
    for patch, side, team, pid, role, rounds, won, deaths, traded, fd, fdw in d["players"]:
        if not keep(patch):
            continue
        for i, v in enumerate((rounds, won, deaths, traded, fd, fdw)):
            lr[role][i] += v
            pr[(team, pid)][role][i] += v


def player_numbers(roles):
    rounds = sum(v[0] for v in roles.values())
    deaths = sum(v[2] for v in roles.values())
    traded = sum(v[3] for v in roles.values())
    fd = sum(v[4] for v in roles.values())
    fdw = sum(v[5] for v in roles.values())
    e_tr = sum(v[2] * lr[r][3] / lr[r][2] for r, v in roles.items() if lr[r][2])
    e_fd = sum(v[0] * lr[r][4] / lr[r][0] for r, v in roles.items() if lr[r][0])
    e_fw = sum(v[4] * lr[r][5] / lr[r][4] for r, v in roles.items() if lr[r][4])
    return rounds, deaths, traded, e_tr, fd, e_fd, fdw, e_fw


for (team, pid), roles in pr.items():
    rounds, deaths, traded, e_tr, fd, e_fd, fdw, e_fw = player_numbers(roles)
    if rounds < 200:
        continue
    nm = names.get(pid) or pid
    test("player: share of deaths traded", team, nm, traded, deaths, e_tr / deaths if deaths else 0)
    test("player: share of rounds dying first", team, nm, fd, rounds, e_fd / rounds)
    test("player: team wins when this player dies first", team, nm, fdw, fd, e_fw / fd if fd else 0)

# ---- weapon duels ------------------------------------------------------------
P, TW, TL = defaultdict(int), defaultdict(int), defaultdict(int)
for d in D.values():
    for patch, ks, kt, vt, kw, vw, kr, vr, band, gap, n in d["matchups"]:
        a, b = CLASS.get(kw), CLASS.get(vw)
        if not a or not b or not keep(patch):
            continue
        P[(a, b)] += n
        TW[(kt, a, b)] += n
        TL[(vt, b, a)] += n
for team, a, b in sorted(set(list(TW) + list(TL)), key=repr):
    if a < b:
        n = TW.get((team, a, b), 0) + TL.get((team, a, b), 0)
        tot = P[(a, b)] + P[(b, a)]
        if tot:
            test("weapon-class duel win rate", team, f"{a} vs {b}", TW.get((team, a, b), 0), n, P[(a, b)] / tot)

# ---- assemble report ---------------------------------------------------------
chance = 2 * (1 - 0.5 * (1 + math.erf(Z / math.sqrt(2))))
typical, flagged_out = [], []
for family, rows in sorted(fam.items()):
    zs = [r[0] for r in rows]
    mean = sum(zs) / len(zs)
    sd = math.sqrt(sum((z - mean) ** 2 for z in zs) / len(zs))
    lg_flag = sum(1 for z in zs if abs(z) >= Z) / len(zs)
    mine = [r for r in rows if r[1] in tids]
    mine_flag = [r for r in mine if abs(r[0]) >= Z]
    typical.append({"family": family, "league_tests": len(rows), "league_flagged_share": lg_flag,
                    "chance_share": chance, "league_sd_z": sd,
                    "teams_differ_here": sd >= 1.5, "team_tests": len(mine), "team_flagged": len(mine_flag),
                    "caution": CAUTION.get(family)})
    for z, team, label, x, n, base in sorted(mine_flag, key=lambda r: (-abs(r[0]), r[1], r[2])):
        flagged_out.append({"family": family, "label": label, "x": x, "n": n, "team": x / n, "league": base, "z": z,
                            "caution": CAUTION.get(family)})

atk_t = sum(atk[t] for t in tids)
pl_t = sum(pl[t] for t in tids)
early_t = sum(early[t] for t in tids)
hist_t = {b: sum(hist[t][b] for t in tids) for b in BUCKETS}
tempo = {
    "attack_rounds": atk_t,
    "plant_rate": stat(pl_t, atk_t, lp_ / la_ if la_ else None),
    "early_plant_share": stat(early_t, pl_t, le_ / lp_ if lp_ else None),
    "histogram": {"bucket_start_seconds": BUCKETS,
                  "team_share": [hist_t[b] / pl_t if pl_t else 0 for b in BUCKETS],
                  "league_share": [sum(hist[t][b] for t in hist) / lp_ if lp_ else 0 for b in BUCKETS],
                  "team_plants": pl_t, "league_plants": lp_},
}
players_out = []
for (team, pid), roles in pr.items():
    if team not in tids:
        continue
    rounds, deaths, traded, e_tr, fd, e_fd, fdw, e_fw = player_numbers(roles)
    if rounds < 100:
        continue
    players_out.append({
        "name": names.get(pid) or pid, "rounds": rounds,
        "roles": {r: v[0] for r, v in roles.items()},
        "dies_first": stat(fd, rounds, e_fd / rounds),
        "deaths_traded": stat(traded, deaths, e_tr / deaths if deaths else None),
        "team_wins_when_dies_first": stat(fdw, fd, e_fw / fd if fd else None),
    })
players_out.sort(key=lambda p: (-p["rounds"], p["name"]))

report = {
    "schema": 1, "team": TEAM, "team_ids": sorted(tids),
    "patches": sorted(PATCHES) or "all", "settings": {"z": Z, "min_sample": MIN_N},
    "tempo": tempo, "exposure": {"players": players_out},
    "standout_behaviours": flagged_out, "checked_families": typical,
    "limitations": [
        "Rounds inside one match are not independent, so intervals are somewhat optimistic.",
        "The league baseline mixes VCT and Game Changers teams and all included patches.",
        "A death counts as traded if the killer is killed by a teammate within 3 seconds.",
        "Roles come from general game knowledge, not from the data.",
        "Win-rate families mostly reflect overall team strength.",
    ],
}
fn = os.path.join(OUT, "report_" + re.sub(r"[^A-Za-z0-9]+", "_", TEAM).strip("_") + ".json")
json.dump(report, open(fn, "w", encoding="utf-8"), indent=1)


def f(p):
    return "-" if p is None else f"{100 * p:.0f}%"


print(f"report for {TEAM} (ids {sorted(tids)}), patches {report['patches']}  ->  {fn}")
for k, label in (("plant_rate", "attack rounds with a plant"), ("early_plant_share", "plants before 40s")):
    s = tempo[k]
    print(f"  {label}: team {f(s['team'])} of {s['n']} vs league {f(s['league'])}  {s['verdict']}")
for p in players_out:
    s, t = p["dies_first"], p["deaths_traded"]
    print(f"  {p['name']} ({p['rounds']} rounds): dies first {f(s['team'])} vs {f(s['league'])} {s['verdict']} | deaths traded {f(t['team'])} vs {f(t['league'])} {t['verdict']}")
print(f"  standout behaviours: {len(flagged_out)}")
for c in typical:
    print(f"  {c['family']}: league sd {c['league_sd_z']:.2f}, team flagged {c['team_flagged']}/{c['team_tests']}, teams differ here: {c['teams_differ_here']}")