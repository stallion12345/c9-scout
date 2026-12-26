"""build_rounds.py - pipeline stage 2: round-level and player-level metrics.

STL_DATA_DIR = starter repo root (contains val/ and meta/). Writes LOCAL files to C9_OUT_DIR.
Never commit the output (derived from licensed data).
Metrics: trade rate, first-death collapse inputs, first-kill conversion, buy tiers, plant timing.
"""
import os, sys, glob, csv, json, time, pickle
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed

if __package__:
    from .common import CLASS, ROLE, norm, parse_ts, read
else:
    from common import CLASS, ROLE, norm, parse_ts, read

OUT = os.environ.get("C9_OUT_DIR", "out")
MAX = int(os.environ.get("MAX_SERIES", "0"))
WORKERS = int(os.environ.get("WORKERS", "3"))
TRADE_WINDOW = float(os.environ.get("TRADE_WINDOW", "3.0"))

FULL = ("rifle", "sniper", "mg")


def has_full_weapon(items):
    for it in items or []:
        if CLASS.get(norm(it.get("name", ""))) in FULL:
            return True
    return False


def finish(ctx, last_res, player, rows, plant, S):
    teams, winner, info = ctx["teams"], ctx["winner"], ctx["info"]
    if ctx["invalid"]:
        S["rounds_invalid_snapshot"] += 1
        return
    if winner not in teams or len(teams) != 2:
        S["rounds_no_winner_match"] += 1
        return
    ids = list(teams)
    kills = sorted(ctx["kills"], key=lambda k: k[0])
    traded = set()
    for i, (t1, k1, v1) in enumerate(kills):
        vt = (info.get(v1) or {}).get("team")
        for t2, k2, v2 in kills[i + 1:]:
            if t2 - t1 > TRADE_WINDOW:
                break
            if v2 == k1 and (info.get(k2) or {}).get("team") == vt:
                traded.add(i)
                break
    first_dead, deaths, tr = {}, Counter(), Counter()
    for i, (t1, k1, v1) in enumerate(kills):
        vt = (info.get(v1) or {}).get("team")
        if vt is None:
            continue
        deaths[v1] += 1
        if i in traded:
            tr[v1] += 1
        first_dead.setdefault(vt, v1)
    fk_team = (info.get(kills[0][1]) or {}).get("team") if kills else None
    mp, pm, rnd = ctx["map"], ctx["pm"], ctx["rnd"]
    prev = last_res.get(ctx["game"], {})
    for pid, d in info.items():
        row = player.setdefault((mp, pm, d["side"], d["team"], pid, d["role"]), [0] * 6)
        won = d["team"] == winner
        row[0] += 1
        row[1] += won
        row[2] += deaths.get(pid, 0)
        row[3] += tr.get(pid, 0)
        if first_dead.get(d["team"]) == pid:
            row[4] += 1
            row[5] += won
    for tid, td in teams.items():
        opp = teams[[x for x in ids if x != tid][0]]
        own_t = "pistol" if rnd in (1, 13) else td["tier"]
        opp_t = "pistol" if rnd in (1, 13) else opp["tier"]
        fk = "none" if fk_team is None else ("got" if fk_team == tid else "gave")
        r = rows.setdefault((mp, pm, td["side"], tid, own_t, opp_t, prev.get(tid, "start"), fk), [0, 0])
        r[0] += 1
        r[1] += tid == winner
    if ctx["plant"] is not None and ctx["plant_team"] in teams:
        b = max(0, min(int(ctx["plant"] // 10) * 10, 120))
        plant[(mp, pm, ctx["plant_team"], b)] += 1
    last_res[ctx["game"]] = {t: ("W" if t == winner else "L") for t in ids}
    S["rounds_finished"] += 1


def process(path, bad_games, patch_by_game):
    S, wins = Counter(), Counter()
    player, rows, plant, names = {}, {}, Counter(), {}
    last_res, ctx, last_valid = {}, None, True
    cur_ts = None
    for env in read(path):
        cur_ts = parse_ts(env.get("occurredAt", "")) or cur_ts
        for e in env.get("events", []):
            t = e.get("type", "")
            if "!" in t:
                S["rollback_events"] += 1
                if ctx is not None:
                    S["rounds_dropped_by_rollback"] += 1
                    ctx = None
                continue
            ss = e.get("seriesState")
            if ss and "valid" in ss:
                last_valid = ss.get("valid")
                if ss.get("valid") is False and ctx is not None:
                    ctx["invalid"] = True
            if t == "round-ended-freezetime" and ss:
                games = ss.get("games") or []
                if not games:
                    continue
                if ctx is not None:
                    finish(ctx, last_res, player, rows, plant, S)
                    ctx = None
                g = games[-1]
                gid = str(g.get("id"))
                if gid in bad_games:
                    S["rounds_bad_session"] += 1
                    continue
                info, teams = {}, {}
                score = 0
                for team in g.get("teams") or []:
                    tid, nfull = team.get("id"), 0
                    score += int(team.get("score") or 0)
                    for p in team.get("players") or []:
                        ch = norm((p.get("character") or {}).get("name", ""))
                        if has_full_weapon((p.get("inventory") or {}).get("items")):
                            nfull += 1
                        info[p.get("id")] = {"team": tid, "side": team.get("side"),
                                             "role": ROLE.get(ch, "unknown")}
                        names[p.get("id")] = p.get("name")
                    teams[tid] = {"side": team.get("side"),
                                  "tier": "full" if nfull >= 4 else ("mixed" if nfull >= 2 else "light")}
                pm = str(patch_by_game.get(gid, "?")).split(".")[0]
                ctx = {"game": gid, "map": (g.get("map") or {}).get("name"), "pm": pm, "rnd": score + 1,
                       "info": info, "teams": teams, "kills": [], "plant": None, "plant_team": None,
                       "winner": None, "invalid": False, "live": cur_ts}
                S["rounds_opened"] += 1
            elif ctx is None:
                continue
            elif t == "player-killed-player" and cur_ts is not None and ctx["live"] is not None:
                ctx["kills"].append((cur_ts - ctx["live"], (e.get("actor") or {}).get("id"),
                                     (e.get("target") or {}).get("id")))
            elif t == "player-completed-plantBomb" and ctx["plant"] is None and ctx["live"] is not None and cur_ts:
                a = e.get("actor") or {}
                ctx["plant"] = cur_ts - ctx["live"]
                ctx["plant_team"] = (a.get("state") or {}).get("teamId") or (ctx["info"].get(a.get("id")) or {}).get("team")
            elif t == "team-won-round":
                a = e.get("actor") or {}
                ctx["winner"] = a.get("id")
                wt = (((a.get("stateDelta") or {}).get("round") or {}).get("winType"))
                if wt:
                    wins[str(wt)] += 1
    if ctx is not None:
        finish(ctx, last_res, player, rows, plant, S)
    if last_valid is False:
        return None
    return {"player": player, "rows": rows, "plant": plant, "stats": S, "wins": wins, "names": names}


def work(args):
    path, bad_games, patch_by_game = args
    return path, process(path, bad_games, patch_by_game)


def add_lists(dst, src):
    for k, v in src.items():
        cur = dst.setdefault(k, [0] * len(v))
        for i, x in enumerate(v):
            cur[i] += x


def main():
    root = os.environ.get("STL_DATA_DIR")
    if not root or not os.path.isdir(os.path.join(root, "val")):
        sys.exit("Set STL_DATA_DIR to the starter repo root (the folder that contains val/ and meta/).")
    bad_games, teams_names, patch_by_game = set(), {}, {}
    with open(os.path.join(root, "meta", "games.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("title") != "val":
                continue
            gid = str(r.get("game_id"))
            patch_by_game[gid] = r.get("patch") or "?"
            if str(r.get("session_valid", "")).strip().lower() in ("false", "0", "no", "f"):
                bad_games.add(gid)
            for k in ("team1", "team2"):
                if r.get(k + "_id"):
                    teams_names[str(r[k + "_id"])] = r.get(k + "_name")
    files = sorted(glob.glob(os.path.join(root, "val", "events_*_grid.jsonl.zst")))
    if MAX:
        files = files[:MAX]
    cdir = os.path.join(OUT, "cache_rounds")
    os.makedirs(cdir, exist_ok=True)
    results, todo = [], []
    for fp in files:
        sid = os.path.basename(fp).split("_")[1]
        cp = os.path.join(cdir, f"{sid}.pkl")
        if os.path.exists(cp):
            with open(cp, "rb") as f:
                results.append(pickle.load(f))
        else:
            todo.append((fp, bad_games, patch_by_game))
    print(f"{len(files)} series: {len(results)} cached, {len(todo)} to process, workers={WORKERS}", flush=True)
    t0 = time.time()
    if todo:
        with ProcessPoolExecutor(max_workers=WORKERS) as ex:
            futs = [ex.submit(work, a) for a in todo]
            for i, fu in enumerate(as_completed(futs), 1):
                fp, res = fu.result()
                sid = os.path.basename(fp).split("_")[1]
                with open(os.path.join(cdir, f"{sid}.pkl"), "wb") as f:
                    pickle.dump(res, f)
                results.append(res)
                print(f"  processed {i}/{len(todo)}  elapsed {round(time.time() - t0)}s", flush=True)
    player, rows, plant = {}, {}, Counter()
    S, wins, names = Counter(), Counter(), {}
    used = skipped = 0
    for res in results:
        if res is None:
            skipped += 1
            continue
        used += 1
        add_lists(player, res["player"])
        add_lists(rows, res["rows"])
        plant.update(res["plant"])
        S.update(res["stats"])
        wins.update(res["wins"])
        names.update(res["names"])

    by_map = defaultdict(lambda: {"players": [], "rounds": [], "plants": []})
    for k, v in sorted(player.items(), key=lambda item: repr(item[0])):
        by_map[k[0]]["players"].append(list(k[1:]) + v)
    for k, v in sorted(rows.items(), key=lambda item: repr(item[0])):
        by_map[k[0]]["rounds"].append(list(k[1:]) + v)
    for k, n in sorted(plant.items(), key=lambda item: repr(item[0])):
        by_map[k[0]]["plants"].append(list(k[1:]) + [n])
    for mp, d in sorted(by_map.items()):
        used_players = {r[3] for r in d["players"]}
        doc = {
            "map": mp, "trade_window_seconds": TRADE_WINDOW,
            "note": "Local derived output. Do not commit.",
            "player_columns": ["patch_major", "side", "team", "player", "role", "rounds", "rounds_won",
                               "deaths", "traded_deaths", "first_dead_rounds", "first_dead_rounds_won"],
            "round_columns": ["patch_major", "side", "team", "own_tier", "opp_tier", "prev_round",
                              "first_kill", "rounds", "rounds_won"],
            "plant_columns": ["patch_major", "team", "seconds_since_live_bucket", "count"],
            "teams": teams_names, "player_names": {p: names.get(p) for p in sorted(used_players)},
            "players": d["players"], "rounds": d["rounds"], "plants": d["plants"],
        }
        with open(os.path.join(OUT, f"rounds_{mp}.json"), "w", encoding="utf-8") as f:
            json.dump(doc, f, separators=(",", ":"))

    dths = sum(v[2] for v in player.values())
    trd = sum(v[3] for v in player.values())
    fkg = sum(v[0] for k, v in rows.items() if k[7] == "got")
    fkw = sum(v[1] for k, v in rows.items() if k[7] == "got")
    atk = sum(v[0] for k, v in rows.items() if k[2] == "attacker")
    print("\nseries used:", used, "| skipped:", skipped)
    print("stats:", dict(S))
    print("win types:", dict(wins))
    print("sanity: league trade rate:", round(trd / dths, 3) if dths else None,
          "| first-kill team wins round:", round(fkw / fkg, 3) if fkg else None,
          "| attacker rounds with plant:", round(sum(plant.values()) / atk, 3) if atk else None)
    print("files written to:", os.path.abspath(OUT))


if __name__ == "__main__":
    main()