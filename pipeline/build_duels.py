"""build_duels.py - first real pipeline stage.

Reads the GRID starter repo (STL_DATA_DIR = repo root containing val/ and meta/),
counts kills as weapon duels, and writes ONE local JSON file per map into ./out.
./out is for local use only. Never commit it (it is derived from licensed data).
"""
import os, sys, glob, csv, json, math, time, pickle
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed

if __package__:
    from .common import CLASS, ROLE, norm, read
else:
    from common import CLASS, ROLE, norm, read

OUT = os.environ.get("C9_OUT_DIR", "out")
MAX = int(os.environ.get("MAX_SERIES", "0"))
BIN = int(os.environ.get("POS_BIN", "500"))
WORKERS = int(os.environ.get("WORKERS", "3"))

PRIORITY = ["sniper", "rifle", "mg", "smg", "shotgun", "pistol"]


def primary(items):
    best = None
    for it in items or []:
        n = norm(it.get("name", ""))
        c = CLASS.get(n)
        if c and (best is None or PRIORITY.index(c) < PRIORITY.index(best[0])):
            best = (c, n)
    return best


def dist_band(d):
    if d < 1000:
        return "close"
    if d < 2000:
        return "mid"
    if d < 3000:
        return "long"
    return "very_long"


def gap_band(g):
    if g is None:
        return "unknown"
    if g > 500:
        return "ahead"
    if g < -500:
        return "behind"
    return "even"


def process(path, bad_games, known_games, patch_by_game):
    stats, bang, patches = Counter(), Counter(), Counter()
    unlisted = Counter()
    last_valid = True
    matchups, places = Counter(), Counter()
    info, buf = {}, []
    cur_game = cur_map = patch = None

    def flush():
        for mk, pk in buf:
            matchups[mk] += 1
            if pk:
                places[pk] += 1
        buf.clear()

    for env in read(path):
        for e in env.get("events", []):
            t = e.get("type", "")
            if "!" in t:
                bang[t] += 1
                stats["rollback_events"] += 1
                stats["kills_dropped_by_rollback"] += len(buf)
                buf.clear()
                continue
            ss = e.get("seriesState")
            if ss and "valid" in ss:
                last_valid = ss.get("valid")
            if t == "round-ended-freezetime" and ss:
                games = ss.get("games") or []
                if not games:
                    continue
                g = games[-1]
                cur_game = str(g.get("id"))
                cur_map = (g.get("map") or {}).get("name")
                patch = str(g.get("titleVersion"))
                info = {}
                for team in g.get("teams") or []:
                    for p in team.get("players") or []:
                        ch = norm((p.get("character") or {}).get("name", ""))
                        pr = primary((p.get("inventory") or {}).get("items"))
                        info[p.get("id")] = {"wpn": pr[1] if pr else None,
                                             "role": ROLE.get(ch, "unknown"), "char": ch}
            elif t == "game-ended-round":
                flush()
            elif t == "player-killed-player":
                if cur_map is None:
                    stats["kill_before_first_round"] += 1
                    continue
                stats["kills"] += 1
                if ss and ss.get("valid") is False:
                    stats["kills_in_invalid_snapshot"] += 1
                    continue
                if cur_game in known_games:
                    stats["kills_game_id_in_games_csv"] += 1
                if cur_game in bad_games:
                    stats["kills_in_invalid_session"] += 1
                    continue
                actor = e.get("actor") or {}
                target = e.get("target") or {}
                ast, tst = actor.get("state") or {}, target.get("state") or {}
                kteam, vteam, kside = ast.get("teamId"), tst.get("teamId"), ast.get("side")
                wk = (((actor.get("stateDelta") or {}).get("round") or {}).get("weaponKills")) or {}
                if len(wk) > 1:
                    stats["multi_weapon_key"] += 1
                kw = norm(next(iter(wk))) if wk else "unknown"
                if kw not in CLASS:
                    stats["killer_weapon_not_in_class_list"] += 1
                    unlisted[kw] += 1
                k, v = info.get(actor.get("id")) or {}, info.get(target.get("id")) or {}
                vw = v.get("wpn") or "unknown"
                krole, vrole = k.get("role", "unknown"), v.get("role", "unknown")
                ag, tg = ast.get("game") or {}, tst.get("game") or {}
                ap, tp = ag.get("position") or {}, tg.get("position") or {}
                db, cell = "unknown", None
                if ap.get("x") is not None and tp.get("x") is not None:
                    db = dist_band(math.hypot(ap["x"] - tp["x"], ap["y"] - tp["y"]))
                    cell = (int(tp["x"] // BIN), int(tp["y"] // BIN))
                kl, vl = ag.get("loadoutValue"), tg.get("loadoutValue")
                gb = gap_band(kl - vl) if isinstance(kl, (int, float)) and isinstance(vl, (int, float)) else "unknown"
                pm = str(patch_by_game.get(cur_game, "?")).split(".")[0]
                mk = (cur_map, pm, kside, kteam, vteam, kw, vw, krole, vrole, db, gb)
                pk = (cur_map, pm, kside, kteam, vteam, CLASS.get(kw, "other"), db, cell[0], cell[1]) if cell else None
                buf.append((mk, pk))
                patches[(cur_map, patch)] += 1
    flush()
    if last_valid is False:
        return None
    return {"matchups": matchups, "places": places, "stats": stats, "bang": bang,
            "patches": patches, "unlisted": unlisted}


def work(args):
    path, bad_games, known_games, patch_by_game = args
    return path, process(path, bad_games, known_games, patch_by_game)


def main():
    root = os.environ.get("STL_DATA_DIR")
    if not root or not os.path.isdir(os.path.join(root, "val")):
        sys.exit("Set STL_DATA_DIR to the starter repo root (the folder that contains val/ and meta/).")
    bad_games, known_games, teams, patch_by_game = set(), set(), {}, {}
    with open(os.path.join(root, "meta", "games.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("title") != "val":
                continue
            gid = str(r.get("game_id"))
            known_games.add(gid)
            patch_by_game[gid] = r.get("patch") or "?"
            if str(r.get("session_valid", "")).strip().lower() in ("false", "0", "no", "f"):
                bad_games.add(gid)
            for k in ("team1", "team2"):
                if r.get(k + "_id"):
                    teams[str(r[k + "_id"])] = r.get(k + "_name")
    files = sorted(glob.glob(os.path.join(root, "val", "events_*_grid.jsonl.zst")))
    if MAX:
        files = files[:MAX]
    os.makedirs(os.path.join(OUT, "cache_v3"), exist_ok=True)

    matchups, places = Counter(), Counter()
    stats, bang, patches, unlisted = Counter(), Counter(), Counter(), Counter()
    skipped = used = 0
    todo = []
    results = []
    for fp in files:
        sid = os.path.basename(fp).split("_")[1]
        cp = os.path.join(OUT, "cache_v3", f"{sid}.pkl")
        if os.path.exists(cp):
            with open(cp, "rb") as f:
                results.append((fp, pickle.load(f)))
        else:
            todo.append((fp, bad_games, known_games, patch_by_game))
    print(f"{len(files)} series: {len(results)} cached, {len(todo)} to process, workers={WORKERS}", flush=True)
    t0 = time.time()
    if todo:
        with ProcessPoolExecutor(max_workers=WORKERS) as ex:
            futs = [ex.submit(work, a) for a in todo]
            for i, fu in enumerate(as_completed(futs), 1):
                fp, res = fu.result()
                sid = os.path.basename(fp).split("_")[1]
                with open(os.path.join(OUT, "cache_v3", f"{sid}.pkl"), "wb") as f:
                    pickle.dump(res, f)
                results.append((fp, res))
                print(f"  processed {i}/{len(todo)}  elapsed {round(time.time() - t0)}s", flush=True)
    for fp, res in results:
        if res is None:
            skipped += 1
            continue
        used += 1
        matchups.update(res["matchups"])
        places.update(res["places"])
        stats.update(res["stats"])
        bang.update(res["bang"])
        patches.update(res["patches"])
        unlisted.update(res["unlisted"])

    by_map = defaultdict(lambda: {"matchups": [], "places": []})
    for k, n in sorted(matchups.items(), key=lambda item: repr(item[0])):
        by_map[k[0]]["matchups"].append(list(k[1:]) + [n])
    for k, n in sorted(places.items(), key=lambda item: repr(item[0])):
        by_map[k[0]]["places"].append(list(k[1:]) + [n])
    for mp, d in sorted(by_map.items()):
        doc = {
            "map": mp, "bin_size": BIN,
            "note": "Local derived output. Do not commit. Victim weapon = primary weapon at end of buy phase (approximation).",
            "matchup_columns": ["patch_major", "killer_side", "killer_team", "victim_team", "killer_weapon", "victim_weapon",
                                "killer_role", "victim_role", "distance_band", "loadout_gap", "count"],
            "place_columns": ["patch_major", "killer_side", "killer_team", "victim_team", "killer_weapon_class", "distance_band",
                              "victim_cell_x", "victim_cell_y", "count"],
            "teams": teams, "matchups": d["matchups"], "places": d["places"],
        }
        with open(os.path.join(OUT, f"duels_{mp}.json"), "w", encoding="utf-8") as f:
            json.dump(doc, f, separators=(",", ":"))

    print("\nseries used:", used, "| skipped (valid=false):", skipped)
    print("stats:", dict(stats))
    print("rollback event types seen:", dict(bang))
    print("weapons not in my class list (top 10):", unlisted.most_common(10))
    print("kills per map:", {mp: sum(r[-1] for r in d["matchups"]) for mp, d in sorted(by_map.items())})
    print("distinct patch values per map:", {mp: len({p for (m, p) in patches if m == mp}) for mp in sorted(by_map)})
    print("files written to:", os.path.abspath(OUT))


if __name__ == "__main__":
    main()