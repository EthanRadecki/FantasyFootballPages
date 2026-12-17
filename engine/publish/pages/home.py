"""Home: the hub page's summary of the other pages (web/index.html).

Outputs
    data/v1/home.json      page model (schema "home")

Every number here is read from another page's published model in this build
(`ctx.published`), never recomputed, so the home page always agrees with the page
it links to. The publisher runs after them (last in PUBLISHERS); a section whose
source page was not built is left out, and the page hides it.

    skills     one row per visible manager (index.json's leaderboard):
                 scoring     career points per game (index.json avg_pf_per_game)
                 draft       career surplus per pick (surplus-value.json career_grades.avg_surplus)
                 trades      career trade value (trade-value.json totals.career)
                 waivers     career pickup value per week, minus the visible managers' mean, so 0 is
                             league average (waiver-value.json leaderboard.career.ALL z_per_week)
                 missed_wins career losses the best lineup would have won (lineup-efficiency.json
                             missed_wins.career n)
                 luck        mean over the manager's seasons of the wins his own schedule gave him
                             against the average of everyone else's schedules: minus schedule swap
                             wins_gained (extra-analytics.json schedule_swap), so positive = lucky
               with ranks (1 = best; luck 1 = luckiest) among the managers that have the value.
    season_skills  the same per season ({season: rows}), for the managers page's season switch:
                 scoring = that season's points per game (managers/<key>.json), draft = that season's
                 draft grade (surplus-value.json season_grades), trades = totals[season], waivers =
                 leaderboard[season].ALL z_per_week minus that season's mean, missed_wins =
                 missed_wins[season] n, luck = minus that season's wins_gained; ranks among the
                 managers with a value that season (a season's draft is graded once it is finished).
    champions  every finished season's champion, newest first (champions.json): record, team,
               and each playoff round with the opponent and both scores.
    now        the live season's current week, when the season is still being played:
               kind "playoffs" with the round's matchups, seeds and win chances when the league
               wrote a preview for that round (weekly-rankings preview), else kind "week" with
               that week's matchups from schedule.json and the all-time head-to-head record.
"""

from __future__ import annotations

from engine.config import excluded_manager_keys
from engine.publish.build import Output

SCHEMA, VERSION = "home", 1
SKILLS = (("scoring", True), ("draft", True), ("trades", True), ("waivers", True), ("missed_wins", False), ("luck", True))


def _ranks(rows: list[dict], col: str, high_good: bool) -> dict[str, int]:
    vals = [(r["manager_key"], r[col]) for r in rows if r.get(col) is not None]
    out = {}
    for k, v in vals:   # rank "min": ties share the better rank
        better = sum(1 for _, x in vals if (x > v if high_good else x < v))
        out[k] = better + 1
    return out


def _rank_rows(rows: dict) -> list[dict]:
    out = list(rows.values())
    ranks = {col: _ranks(out, col, hi) for col, hi in SKILLS}
    for r in out:
        r["ranks"] = {col: ranks[col][r["manager_key"]] for col, _ in SKILLS if r["manager_key"] in ranks[col]}
    return out


def season_skills(pub: dict, keys: list[str]) -> dict[str, list[dict]]:
    seasons: dict[str, dict] = {}
    row = lambda s, k: seasons.setdefault(str(s), {}).setdefault(k, {"manager_key": k})
    for k in keys:
        for s in (pub.get(f"data/v1/managers/{k}.json") or {}).get("seasons") or []:
            if s.get("pf_per_game") is not None:
                row(s["season"], k)["scoring"] = float(s["pf_per_game"])
    for r in (pub.get("data/v1/surplus-value.json") or {}).get("season_grades") or []:
        if r["manager_key"] in keys and r.get("grade") is not None:
            row(r["season"], r["manager_key"])["draft"] = float(r["grade"])
    for s, d in ((pub.get("data/v1/trade-value.json") or {}).get("totals") or {}).items():
        if str(s) == "career":
            continue
        for k, v in d.items():
            if k in keys and v is not None:
                row(s, k)["trades"] = float(v)
    for s, d in ((pub.get("data/v1/waiver-value.json") or {}).get("leaderboard") or {}).items():
        if str(s) == "career":
            continue
        z = {r["manager_key"]: r["z_per_week"] for r in (d or {}).get("ALL") or []
             if r["manager_key"] in keys and r.get("z_per_week") is not None}
        if z:
            mean = sum(z.values()) / len(z)
            for k, v in z.items():
                row(s, k)["waivers"] = float(v) - mean
    for s, d in ((pub.get("data/v1/lineup-efficiency.json") or {}).get("missed_wins") or {}).items():
        if str(s) == "career":
            continue
        for r in d or []:
            if r.get("manager") in keys:
                row(s, r["manager"])["missed_wins"] = int(r["n"])
    for s, d in ((pub.get("data/v1/extra-analytics.json") or {}).get("schedule_swap") or {}).items():
        for k, v in d.items():
            if k in keys and v.get("wins_gained") is not None:
                row(s, k)["luck"] = -float(v["wins_gained"])
    return {s: _rank_rows(rows) for s, rows in sorted(seasons.items())}


def skills(pub: dict, keys: list[str]) -> list[dict]:
    rows = {k: {"manager_key": k} for k in keys}
    for r in (pub.get("data/v1/index.json") or {}).get("leaderboard") or []:
        if r["manager_key"] in rows and r.get("avg_pf_per_game") is not None:
            rows[r["manager_key"]]["scoring"] = float(r["avg_pf_per_game"])
    sv = pub.get("data/v1/surplus-value.json")
    if sv:
        for r in sv.get("career_grades") or []:
            if r["manager_key"] in rows:
                rows[r["manager_key"]]["draft"] = float(r["avg_surplus"])
    tv = pub.get("data/v1/trade-value.json")
    if tv:
        for k, v in ((tv.get("totals") or {}).get("career") or {}).items():
            if k in rows and v is not None:
                rows[k]["trades"] = float(v)
    wv = pub.get("data/v1/waiver-value.json")
    if wv:
        z = {r["manager_key"]: r["z_per_week"] for r in ((wv.get("leaderboard") or {}).get("career") or {}).get("ALL") or []
             if r["manager_key"] in rows and r.get("z_per_week") is not None}
        if z:
            mean = sum(z.values()) / len(z)
            for k, v in z.items():
                rows[k]["waivers"] = float(v) - mean
    le = pub.get("data/v1/lineup-efficiency.json")
    if le:
        for r in (le.get("missed_wins") or {}).get("career") or []:
            if r.get("manager") in rows:
                rows[r["manager"]]["missed_wins"] = int(r["n"])
    ea = pub.get("data/v1/extra-analytics.json")
    if ea:
        gained: dict[str, list[float]] = {}
        for season in (ea.get("schedule_swap") or {}).values():
            for k, d in season.items():
                if k in rows and d.get("wins_gained") is not None:
                    gained.setdefault(k, []).append(float(d["wins_gained"]))
        for k, g in gained.items():
            rows[k]["luck"] = -sum(g) / len(g)
            rows[k]["luck_seasons"] = len(g)
    return _rank_rows(rows)


def champions(pub: dict) -> list[dict] | None:
    ch = pub.get("data/v1/champions.json")
    if not ch:
        return None
    out = []
    for s in sorted(ch.get("seasons") or [], key=lambda x: -x["season"]):
        out.append({"season": s["season"], "manager_key": s["manager_key"], "team_name": s.get("team_name"),
                    "wins": s["wins"], "losses": s["losses"], "ties": s["ties"],
                    "rounds": [{"label": r["label"], "week": r["week"], "points": r["points"],
                                "opponent_key": r["opponent_key"], "opponent_points": r["opponent_points"]}
                               for r in s.get("rounds") or []]})
    return out


def _live_week(cfg_json: dict) -> tuple[dict, int] | None:
    live = [s for s in cfg_json.get("seasons") or [] if s.get("live")]
    if not live:
        return None
    s = live[-1]
    week = (s.get("last_completed_week") or 0) + 1
    final = s.get("final_week") or s.get("regular_season_weeks")
    if final and week > final:
        return None
    return s, week


def _h2h(pub: dict) -> dict[tuple[str, str], dict]:
    ea = pub.get("data/v1/extra-analytics.json") or {}
    return {(r["manager_key"], r["opponent_key"]): r for r in ea.get("head_to_head") or []}


def now(pub: dict, cfg_json: dict, hidden: set[str]) -> dict | None:
    lw = _live_week(cfg_json)
    if not lw:
        return None
    s, week = lw
    season = s["season"]
    rounds = {str(k): v for k, v in (s.get("rounds") or {}).items()}
    reg = s.get("regular_season_weeks") or 0
    if week > reg:
        label = rounds.get(str(week))
        block = {"kind": "playoffs", "season": season, "week": week, "label": label, "matchups": []}
        idx = pub.get("data/v1/weekly-rankings/index.json") or {}
        entry = next((e for e in idx.get("seasons") or [] if e["season"] == season), None)
        for p in (entry or {}).get("previews") or []:
            model = pub.get(f"data/v1/weekly-rankings/{p['file']}")
            if not model or model.get("round_label") != label:
                continue
            an = model.get("analysis") or {}
            probs = an.get("matchups") or []
            for i, m in enumerate(model.get("matchups") or []):
                hi, lo = m["higher_seed"], m["lower_seed"]
                pr = probs[i].get("win_prob") if i < len(probs) else None
                block["matchups"].append({"manager_key": hi["manager_key"], "seed": hi.get("seed"),
                                          "opponent_key": lo["manager_key"], "opponent_seed": lo.get("seed"),
                                          "win_prob": pr})
            teams = [t for t in an.get("teams") or [] if t.get("odds_title") is not None]
            if teams:
                fav = max(teams, key=lambda t: t["odds_title"])
                block["favorite"] = {"manager_key": fav["manager_key"], "odds_title": fav["odds_title"]}
                block["trials"] = an.get("trials")
            block["preview"] = True
            break
        return block
    sched = pub.get("data/v1/schedule.json") or {}
    if sched.get("season") != season:
        return None
    wk = next((w for w in sched.get("weeks") or [] if w["week"] == week), None)
    if not wk:
        return None
    h2h = _h2h(pub)
    ms = []
    for m in wk.get("matchups") or []:
        a, b = m["manager_key"], m["opponent_key"]
        if a in hidden or b in hidden:
            continue
        r = h2h.get((a, b))
        ms.append({"manager_key": a, "opponent_key": b,
                   "h2h": {"wins": r["wins"], "losses": r["losses"], "ties": r["ties"]} if r else None})
    return {"kind": "week", "season": season, "week": week, "label": f"Week {week}", "theme": wk.get("theme"),
            "matchups": ms}


def home_model(pub: dict, cfg_json: dict, hidden: set[str]) -> dict | None:
    index = pub.get("data/v1/index.json")
    if not index:
        return None
    keys = [r["manager_key"] for r in index.get("leaderboard") or []]
    return {"skills": skills(pub, keys), "season_skills": season_skills(pub, keys), "champions": champions(pub),
            "now": now(pub, cfg_json, hidden)}


class HomePublisher:
    name = "home"

    def outputs(self, ctx) -> list[Output]:
        model = home_model(ctx.published, ctx.config, excluded_manager_keys(ctx.cfg))
        return [Output(f"data/v1/{SCHEMA}.json", model, SCHEMA, VERSION)] if model else []

    def verify(self, ctx) -> list:
        model = home_model(ctx.published, ctx.config, set())
        if not model:
            return []
        have = [c for c, _ in SKILLS if any(c in r for r in model["skills"])]
        now_ = model["now"]
        return [f"INFO  home.json: skills {', '.join(have) or 'none'}; "
                f"{len(model['champions'] or [])} champions; now = "
                f"{(now_['kind'] + ' ' + str(now_['label'])) if now_ else 'none (no live week)'}"]
