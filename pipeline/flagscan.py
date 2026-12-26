"""flagscan.py - does ANY team differ from the league more than chance would explain?
Reads LOCAL files from C9_OUT_DIR. Never commit its output.
"""
import os
import json
import glob
import math
from collections import defaultdict

if __package__:
    from .common import CLASS
else:
    from common import CLASS

OUT = os.environ.get("C9_OUT_DIR", "out")
PATCHES = {p for p in os.environ.get("PATCHES", "").split(",") if p}
Z = float(os.environ.get("Z", "2.58"))
MIN_N = int(os.environ.get("MIN_N", "30"))


def keep(patch):
    return not PATCHES or patch in PATCHES


def load(prefix):
    data_by_map = {}
    pattern = os.path.join(OUT, prefix + "_*.json")
    for path in glob.glob(pattern):
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        data_by_map[data["map"]] = data
    return data_by_map


R = load("rounds")
D = load("duels")

if not R:
    raise SystemExit(f"No rounds JSON files found in {OUT!r}")

teams = next(iter(R.values()))["teams"]
names = {}
for data in R.values():
    names.update(data.get("player_names", {}))

fam = defaultdict(list)  # family -> [(z, team, label, x, n, base)]


def test(family, team, label, x, n, base):
    if n < MIN_N or not 0 < base < 1:
        return
    z = (x / n - base) / math.sqrt(base * (1 - base) / n)
    fam[family].append((z, team, label, x, n, base))


# Rounds
buy = defaultdict(lambda: [0, 0])
fk = defaultdict(lambda: [0, 0])
aft = defaultdict(int)

for data in R.values():
    for patch, side, team, ot, pt, prev, k, n, w in data["rounds"]:
        if not keep(patch):
            continue

        buy[(team, side, ot, pt)][0] += n
        buy[(team, side, ot, pt)][1] += w
        fk[(team, side, k)][0] += n
        fk[(team, side, k)][1] += w

        if prev == "L" and ot in ("full", "mixed", "light"):
            aft[(team, side, ot)] += n

lb = defaultdict(lambda: [0, 0])
lf = defaultdict(lambda: [0, 0])
la = defaultdict(int)

for (team, side, ot, pt), (n, w) in buy.items():
    lb[(side, ot, pt)][0] += n
    lb[(side, ot, pt)][1] += w

for (team, side, k), (n, w) in fk.items():
    lf[(side, k)][0] += n
    lf[(side, k)][1] += w

for (team, side, ot), n in aft.items():
    la[(side, ot)] += n

for (team, side, ot, pt), (n, w) in buy.items():
    league_n, league_w = lb.get((side, ot, pt), (0, 0))
    if league_n:
        test(
            "round win rate by buy matchup",
            team,
            f"{side} {ot} vs {pt}",
            w,
            n,
            league_w / league_n,
        )

for (team, side, k), (n, w) in fk.items():
    league_n, league_w = lf.get((side, k), (0, 0))
    if k in ("got", "gave") and league_n:
        test(
            "round win rate by first kill",
            team,
            f"{side} {k} first kill",
            w,
            n,
            league_w / league_n,
        )

for (team, side, ot), n in aft.items():
    team_n = sum(
        aft.get((team, side, tier), 0)
        for tier in ("full", "mixed", "light")
    )
    league_n = sum(
        la.get((side, tier), 0)
        for tier in ("full", "mixed", "light")
    )
    if league_n:
        test(
            "what they buy after a loss",
            team,
            f"{side} buys {ot} after a loss",
            n,
            team_n,
            la.get((side, ot), 0) / league_n,
        )


# Plants
atk = defaultdict(int)
pl = defaultdict(int)
early = defaultdict(int)

for data in R.values():
    for patch, side, team, ot, pt, prev, k, n, w in data["rounds"]:
        if keep(patch) and side == "attacker":
            atk[team] += n

    for patch, team, plant_time, n in data["plants"]:
        if keep(patch):
            pl[team] += n
            if plant_time < 40:
                early[team] += n

league_attack_rounds = sum(atk.values())
league_plants = sum(pl.values())
league_early_plants = sum(early.values())

for team in atk:
    test(
        "plant behaviour",
        team,
        "attack rounds with a plant",
        pl[team],
        atk[team],
        league_plants / league_attack_rounds if league_attack_rounds else 0,
    )
    test(
        "plant behaviour",
        team,
        "plants before 40s",
        early[team],
        pl[team],
        league_early_plants / league_plants if league_plants else 0,
    )


# Players (role-adjusted)
lr = defaultdict(lambda: [0] * 6)
pr = defaultdict(lambda: defaultdict(lambda: [0] * 6))

for data in R.values():
    for patch, side, team, pid, role, rounds, won, deaths, traded, fd, fdw in data["players"]:
        if not keep(patch):
            continue

        for i, value in enumerate((rounds, won, deaths, traded, fd, fdw)):
            lr[role][i] += value
            pr[(team, pid)][role][i] += value

for (team, pid), roles in pr.items():
    rounds = sum(values[0] for values in roles.values())
    if rounds < 200:
        continue

    deaths = sum(values[2] for values in roles.values())
    traded = sum(values[3] for values in roles.values())
    fd = sum(values[4] for values in roles.values())

    expected_traded = sum(
        values[2] * lr[role][3] / lr[role][2]
        for role, values in roles.items()
        if lr[role][2]
    )
    expected_first_deaths = sum(
        values[0] * lr[role][4] / lr[role][0]
        for role, values in roles.items()
        if lr[role][0]
    )

    name = names.get(pid) or pid
    test(
        "player: share of deaths traded",
        team,
        name,
        traded,
        deaths,
        expected_traded / deaths if deaths else 0,
    )
    test(
        "player: share of rounds dying first",
        team,
        name,
        fd,
        rounds,
        expected_first_deaths / rounds if rounds else 0,
    )


# Weapon duels
pair_totals = defaultdict(int)
team_duels = defaultdict(lambda: [0, 0, 0.0])  # wins, duels, expected wins

for data in D.values():
    for patch, ks, kt, vt, kw, vw, kr, vr, band, gap, n in data["matchups"]:
        winner_class = CLASS.get(kw)
        loser_class = CLASS.get(vw)
        if not winner_class or not loser_class or not keep(patch):
            continue
        if winner_class == loser_class:
            continue

        pair = tuple(sorted((winner_class, loser_class)))
        pair_totals[(winner_class, loser_class)] += n

        # The league baseline is the win rate for the team's own weapon
        # class against the opponent's class.
        total = (
            pair_totals[(winner_class, loser_class)]
            + pair_totals[(loser_class, winner_class)]
        )
        # Baselines are calculated after all matchups have been accumulated below.
        team_duels[(kt, pair)][0] += n
        team_duels[(kt, pair)][1] += n
        team_duels[(kt, pair)][2] += n  # replaced with expected wins below

        team_duels[(vt, pair)][1] += n

# Rebuild weapon-duel observations with complete league totals.
# This keeps the expected win rate correct regardless of matchup file order.
team_duels = defaultdict(lambda: [0, 0, 0.0])

for data in D.values():
    for patch, ks, kt, vt, kw, vw, kr, vr, band, gap, n in data["matchups"]:
        winner_class = CLASS.get(kw)
        loser_class = CLASS.get(vw)
        if not winner_class or not loser_class or not keep(patch):
            continue
        if winner_class == loser_class:
            continue

        pair = tuple(sorted((winner_class, loser_class)))
        total = (
            pair_totals[(winner_class, loser_class)]
            + pair_totals[(loser_class, winner_class)]
        )
        if not total:
            continue

        winner_base = pair_totals[(winner_class, loser_class)] / total
        loser_base = pair_totals[(loser_class, winner_class)] / total

        team_duels[(kt, pair)][0] += n
        team_duels[(kt, pair)][1] += n
        team_duels[(kt, pair)][2] += n * winner_base

        team_duels[(vt, pair)][1] += n
        team_duels[(vt, pair)][2] += n * loser_base

for (team, pair), (wins, n, expected_wins) in team_duels.items():
    test(
        "weapon-class duel win rate",
        team,
        f"{pair[0]} vs {pair[1]}",
        wins,
        n,
        expected_wins / n if n else 0,
    )


print(
    f"patches: {sorted(PATCHES) or 'all'} | "
    f"flag if |z| >= {Z} | minimum sample {MIN_N}"
)
print(
    "sd of z: about 1.0 means teams differ only by chance; "
    "well above 1.0 means real differences between teams.\n"
)

for family, rows in fam.items():
    zs = [row[0] for row in rows]
    flagged = [row for row in rows if abs(row[0]) >= Z]
    mean = sum(zs) / len(zs)
    sd = math.sqrt(sum((z - mean) ** 2 for z in zs) / len(zs))
    chance = 2 * (1 - 0.5 * (1 + math.erf(Z / math.sqrt(2))))

    print(
        f"== {family}: {len(rows)} tests, {len(flagged)} flagged "
        f"({100 * len(flagged) / len(rows):.1f}%, "
        f"chance alone ~{100 * chance:.1f}%), sd of z = {sd:.2f}"
    )
    for z, team, label, x, n, base in sorted(
        flagged, key=lambda row: -abs(row[0])
    )[:5]:
        print(
            f"     {teams.get(team, team)} | {label}: "
            f"{100 * x / n:.0f}% of {n} vs league {100 * base:.0f}% "
            f"(z {z:+.1f})"
        )