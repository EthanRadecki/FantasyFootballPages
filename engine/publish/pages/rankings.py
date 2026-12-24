"""Weekly rankings: weekly-rankings.html (rankings files; the odds chart is pages/odds.py).

Outputs
    data/v1/weekly-rankings/index.json          page model (schema "weekly-rankings-index"): every
                                                ranked week and playoff preview, newest season first
    data/v1/weekly-rankings/<season>-wNN.json   page model (schema "weekly-rankings"), one per week,
                                                keyed by manager key
    data/v1/weekly-rankings/<season>-playoff-<round>.json   page model ("weekly-rankings-preview")
    data/rankings/<season>_weekNN.json          legacy views: editorial + snapshot + derived fields
    data/rankings/<season>_playoff_<round>.json legacy views: the editorial previews as written
    data/rankings/manifest.json                 legacy view: generated from the editorial files

A preview whose round is frozen (snapshots/rankings/<season>_playoff_<round>.json, `engine rankings
freeze`) is built from the frozen analysis rows; the round results always come from the games.

Draft weeks (`"status": "draft"`, engine/publish/rankings.py) are left out of every output
until they are published; `--verify` lists them with anything that would stop publishing.

Sources: the league's editorial and snapshot folders (engine/publish/rankings.py,
decision 7.9) and `games` for the derived fields. Stage A check: the files are
rebuilt and compared with the published ones (golden `rankings/rankings_files.json`);
the generator that writes new snapshots is checked on the live season.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np

from engine.config import excluded_manager_keys
from engine.legacy import Comparison, name_to_key
from engine.publish import rankings as R
from engine.publish.build import Output
from engine.publish.diff import compare_json, diff
from engine.publish.editorial import load_editorial
from engine.publish.legacy_view import Names

SCHEMA, INDEX_SCHEMA, PREVIEW_SCHEMA = "weekly-rankings", "weekly-rankings-index", "weekly-rankings-preview"
EDITORIAL_SCHEMA, SNAPSHOT_SCHEMA = "rankings-editorial", "rankings-snapshot"
VERSION = 1
MODEL_DIR = "data/v1/weekly-rankings"
LEGACY_DIR = "data/rankings"


def model_path(name: str) -> str:
    m = R.WEEK_FILE.match(name)
    if m:
        return f"{MODEL_DIR}/{m.group(1)}-w{m.group(2)}.json"
    m = R.PREVIEW_FILE.match(name)
    return f"{MODEL_DIR}/{m.group(1)}-playoff-{m.group(2).replace('_', '-')}.json"


# ---------------------------------------------------------------- page models

def site_path(path):
    """An editorial image path as the legacy page wrote it (relative to pages/, "../images/...") made
    relative to the site root, as every path in the page models is."""
    p = str(path or "")
    while p.startswith("../"):
        p = p[3:]
    return p.lstrip("/")


def week_model(view: dict, lookup: dict[str, str], hidden: set[str], team_names: dict[str, str] | None = None,
               player_id=None) -> dict:
    """A merged week file keyed by manager key (hidden managers dropped, decision 7.3). A name that is
    neither a manager nor an alias is tried as one of the season's team names (`team_names`, lower
    case -> key), else kept as written under `manager`. Each named player gets his `player_id`
    (`player_id(name, pos)`, None when no player matches) so pages find his headshot by id;
    screenshot paths are relative to the site root."""
    team_names = team_names or {}
    pid = player_id or (lambda name, pos: None)

    def with_id(p: dict) -> dict:
        return {**p, "player_id": pid(p.get("player"), p.get("pos"))}

    def key(n):
        n = str(n).strip().lower()
        return lookup.get(n) or team_names.get(n)

    def keyed(row: dict) -> dict:
        k = key(row["manager"])
        out = {"manager_key": k} if k else {"manager": row["manager"]}
        out.update({f: v for f, v in row.items() if f != "manager"})
        return out

    out = {k: v for k, v in view.items() if k not in ("teams", R.MOTW, "undrafted_players")}
    teams = []
    for t in view.get("teams") or []:
        row = keyed(t)
        if row.get("manager_key") in hidden:
            continue
        if row.get("draft_picks"):
            row["draft_picks"] = [with_id(x) for x in row["draft_picks"]]
        if row.get("screenshots"):
            row["screenshots"] = [{**s, "file": site_path(s["file"])} if s.get("file") else dict(s)
                                  for s in row["screenshots"]]
        arch = row.get("draft_archetype")
        if arch and arch.get("comparisons"):
            row["draft_archetype"] = {**arch, "comparisons": [keyed(c) for c in arch["comparisons"]]}
        teams.append(row)
    out["teams"] = teams
    if view.get(R.MOTW):
        m = view[R.MOTW]
        side = lambda s: {**keyed(s), **({"starters": [with_id(x) for x in s["starters"]]} if s.get("starters") else {})}
        out[R.MOTW] = {**{k: v for k, v in m.items() if k not in ("team_a", "team_b")},
                       "team_a": side(m["team_a"]), "team_b": side(m["team_b"])}
    if "undrafted_players" in view:
        out["undrafted_players"] = [with_id(keyed(p) if "manager" in p else dict(p)) for p in view["undrafted_players"]]
    return out


def week_ranks(editorial: dict, lookup: dict[str, str], season: int) -> dict[int, dict[str, int]]:
    """week -> manager_key -> power rank, from the season's published weekly rankings."""
    out = {}
    for (s, w), (_, ed) in R.week_files(editorial).items():
        if s == season:
            out[int(w)] = {lookup.get(str(t["manager"]).strip().lower(), t["manager"]): int(t.get("rank") or i + 1)
                           for i, t in enumerate(ed.get("teams") or [])}
    return out


def games_table(ctx):
    return ctx.analysis.get("games")


def preview_model(data: dict, lookup: dict[str, str]) -> dict:
    """A playoff preview with each side's manager key beside its name."""
    key = lambda n: lookup.get(str(n).strip().lower(), n)
    out = {k: v for k, v in data.items() if k != "matchups"}
    out["matchups"] = [{**m, **{side: {"manager_key": key(m[side]["manager"]), **m[side]}
                                for side in ("higher_seed", "lower_seed") if isinstance(m.get(side), dict)}}
                       for m in data.get("matchups") or []]
    return out


def _loads(x, default=None):
    import json
    if x is None or (isinstance(x, float) and x != x):
        return default
    return json.loads(x) if isinstance(x, str) else x


def _num(x):
    return None if x is None or (isinstance(x, float) and x != x) else float(x)


PREVIEW_TABLES = ("playoff_profiles", "playoff_comps", "playoff_pairs")


def freeze_tables(analysis: dict, season: int) -> dict | None:
    """The season's rows of the preview analysis tables, as JSON records (a preview snapshot)."""
    import json
    out = {}
    for t in PREVIEW_TABLES:
        df = analysis.get(t)
        if df is None:
            return None
        out[t] = json.loads(df[df["season"] == season].to_json(orient="records"))
    return out if out["playoff_profiles"] else None


def frozen_analysis(snapshot: dict) -> dict:
    """A preview snapshot back into the analysis tables preview_analysis reads."""
    import pandas as pd
    return {t: pd.DataFrame((snapshot.get("tables") or {}).get(t) or []) for t in PREVIEW_TABLES}


def round_week(cfg_json: dict, season: int, label: str) -> int | None:
    """The week a playoff round is played, from config.json's round names."""
    s = next((x for x in cfg_json.get("seasons") or [] if x["season"] == season), None)
    for w, name in ((s or {}).get("rounds") or {}).items():
        if R.round_slug(name) == R.round_slug(label):
            return int(w)
    return None


def preview_analysis(season: int, matchups: list[dict], analysis: dict, from_week: int | None = None) -> dict | None:
    """The computed side of a playoff preview (analytics.playoff_preview): every playoff team's
    profile, comps and bracket odds, the head to head and first-round history of each matchup,
    and the round results played so far. None when the analysis has nothing for the season."""
    prof, comps, pairs = (analysis.get(k) for k in ("playoff_profiles", "playoff_comps", "playoff_pairs"))
    if prof is None or not len(prof) or not (prof["season"] == season).any():
        return None
    prof = prof[prof["season"] == season].sort_values("seed")
    cs = comps[comps["season"] == season] if comps is not None else None
    if cs is not None and "pool" in cs.columns:
        cs = cs[cs["pool"].fillna("all") == "all"]
    teams = []
    for r in prof.to_dict("records"):
        mine = cs[cs["manager_key"] == r["manager_key"]].sort_values("rank") if cs is not None else []
        teams.append({
            "manager_key": r["manager_key"], "seed": int(r["seed"]), "team": r["team_name"],
            "record": f"{int(r['wins'])}-{int(r['losses'])}" + (f"-{int(r['ties'])}" if r["ties"] else ""),
            **{k: _num(r[k]) for k in ("ppg", "papg", "last3", "ceiling", "floor", "sd", "luck_w", "star_share",
                                       "drafted_share", "odds_semis", "odds_final", "odds_title")},
            "ppg_rank": int(r["ppg_rank"]), "all_play": [int(r["all_play_w"]), int(r["all_play_l"])],
            "top_pos": r["top_pos"], "shares": _loads(r["shares"], {}), "top_players": _loads(r["top_players"], []),
            "path": _loads(r["path"], {}), "profile": _loads(r["resume"], {}), "features": _loads(r["features"], {}),
            "comp_rate": _loads(r["comp_rate"], {}), "proj": _loads(r["proj"], {}),
            "adjustments": _loads(r.get("adjustments"), []),
            "comps": [{"season": int(c["comp_season"]), "manager_key": c["comp_manager_key"], "team": c["comp_team"],
                       "seed": None if c["comp_seed"] is None or c["comp_seed"] != c["comp_seed"] else int(c["comp_seed"]),
                       "record": c["comp_record"], "ppg": _num(c["comp_ppg"]), "similarity": int(c["similarity"]),
                       "outcome": c["outcome"], "deep": bool(c["deep"]), "reasons": _loads(c["reasons"], []),
                       "features": _loads(c["features"], {})}
                      for c in (mine.to_dict("records") if len(mine) else [])]})
    first = prof.iloc[0]
    src = _loads(first["odds_source"], {})
    weeks = [int(w) for w in src if from_week is None or int(w) >= from_week]   # the preview's round onward
    out = {"teams": teams, "round_weeks": weeks, "odds_source": src,
           "trials": __import__("engine.analytics.playoff_preview", fromlist=["TRIALS"]).TRIALS, "matchups": []}
    pv = pairs[pairs["season"] == season] if pairs is not None else None
    for m in matchups:
        hk, lk = (m.get("higher_seed") or {}).get("manager_key"), (m.get("lower_seed") or {}).get("manager_key")
        row = pv[(pv["higher_key"] == hk) & (pv["lower_key"] == lk)] if pv is not None else []
        flip = False
        if not len(row) and pv is not None:
            row, flip = pv[(pv["higher_key"] == lk) & (pv["lower_key"] == hk)], True
        if not len(row):
            out["matchups"].append(None)
            continue
        x = row.iloc[0]
        meets = _loads(x["meetings"], [])
        if flip:
            meets = [{**g, "a": g["b"], "b": g["a"]} for g in meets]
        wp = _num(x["win_prob"])
        out["matchups"].append({"higher_wins": int(x["lower_wins"] if flip else x["higher_wins"]),
                                "lower_wins": int(x["higher_wins"] if flip else x["lower_wins"]),
                                "meetings": meets, "seed_history": _loads(x["seed_history"], {}),
                                "win_prob": (1 - wp if flip else wp) if wp is not None else None})
    return out


def preview_results(season: int, games) -> list[dict]:
    """Winners-bracket games of the season played so far, by round (for the bracket)."""
    if games is None or not len(games):
        return []
    po = games[(games["season"] == season) & games["is_playoff"].astype(bool)].sort_values(["week", "game_id"])
    rounds = []
    for (week, label), g in po.groupby(["week", "week_label"], sort=True):
        rounds.append({"week": int(week), "label": label, "games": [
            {"a": x["team_a_key"], "b": x["team_b_key"], "a_points": round(float(x["team_a_points"]), 2),
             "b_points": round(float(x["team_b_points"]), 2),
             "winner": x["team_a_key"] if x["team_a_result"] == "W" else x["team_b_key"]}
            for x in g.to_dict("records")]})
    return rounds


def _phi(z: float) -> float:
    from math import erf, sqrt
    return 0.5 * (1 + erf(z / sqrt(2)))


def late_round(model: dict, computed: dict, analysis: dict, snaps: dict, cfg_json: dict,
               week_ranks: dict[int, dict[str, int]]) -> None:
    """What a preview after the first round adds (Ethan, 2026-12-23), in place on `computed`:
    round_index (0 = the first round), comps from the pool of earlier teams that got this far
    (comps_pool "semis" or "final", from the live analysis: they read only finished seasons),
    each team's last three games counting the playoff weeks already played (last3_live), its
    title odds in the previous round's frozen preview (was_title), its trophy shelf (titles and
    lost finals before this season), each matchup's seed history in this round, the possible
    finals (semifinal round: each final's chance from the frozen odds, and the favorite's chance
    in it from the final week's projections and volatility), and the road here (playoff odds
    and power rank after each regular-season week). The first round gets round_index 0 only."""
    import json
    season = int(model["season"])
    all_weeks = sorted(int(w) for w in computed.get("odds_source") or {})
    k = all_weeks.index(computed["round_weeks"][0]) if computed["round_weeks"] and computed["round_weeks"][0] in all_weeks else 0
    computed["round_index"] = k
    if k == 0:
        return
    n = len(all_weeks)
    week = all_weeks[k]
    teams = computed["teams"]
    by = {t["manager_key"]: t for t in teams}
    pool = "final" if k == n - 1 else "semis" if k == n - 2 else None
    comps, prof = analysis.get("playoff_comps"), analysis.get("playoff_profiles")
    if pool and comps is not None and "pool" in comps.columns and prof is not None:
        cs = comps[(comps["season"] == season) & (comps["pool"] == pool)].sort_values("rank")
        pr = prof[prof["season"] == season].set_index("manager_key")
        computed["comps_pool"] = pool
        for t in teams:
            mine = cs[cs["manager_key"] == t["manager_key"]]
            t["comps"] = [{"season": int(c["comp_season"]), "manager_key": c["comp_manager_key"], "team": c["comp_team"],
                           "seed": None if c["comp_seed"] is None or c["comp_seed"] != c["comp_seed"] else int(c["comp_seed"]),
                           "record": c["comp_record"], "ppg": _num(c["comp_ppg"]), "similarity": int(c["similarity"]),
                           "outcome": c["outcome"], "deep": bool(c["deep"]), "reasons": _loads(c["reasons"], []),
                           "features": _loads(c["features"], {})} for c in mine.to_dict("records")]
            rates = _loads(pr.loc[t["manager_key"], "pool_rates"], {}) if t["manager_key"] in pr.index and "pool_rates" in pr.columns else {}
            t["comp_rate"] = rates.get(pool) or {}
    games, ms = analysis.get("games"), analysis.get("manager_seasons")
    if games is not None and len(games):
        g = games[(games["season"] == season) & (games["week"] < week)]
        for t in teams:
            key = t["manager_key"]
            mine = g[(g["team_a_key"] == key) | (g["team_b_key"] == key)].sort_values("week")
            pts = [float(x.team_a_points if x.team_a_key == key else x.team_b_points) for x in mine.itertuples()][-3:]
            weeks = [int(w) for w in mine["week"]][-3:]
            t["last3_live"] = round(sum(pts) / len(pts), 2) if pts else None
            t["last3_weeks"] = weeks
    prev_label = (next((x for x in cfg_json.get("seasons") or [] if x["season"] == season), {}).get("rounds") or {}).get(str(all_weeks[k - 1]))
    prev = snaps.get(f"{season}_playoff_{R.round_slug(prev_label)}.json") if prev_label else None
    if prev:
        was = {r["manager_key"]: r.get("odds_title") for r in (prev.get("tables") or {}).get("playoff_profiles") or [] if r.get("season") == season}
        computed["was_round"] = prev_label
        for t in teams:
            t["was_title"] = was.get(t["manager_key"])
    if ms is not None and len(ms):
        past = ms[ms["season"] < season]
        for t in teams:
            mine = past[past["manager_key"] == t["manager_key"]].sort_values("season")
            t["shelf"] = [{"season": int(x.season), "kind": "title" if bool(x.champion) else "final"}
                          for x in mine.itertuples() if (bool(x.champion) if x.champion == x.champion else False)
                          or (x.final_rank == 2)]
    # seed history in this round, for fields of the same size
    if games is not None and ms is not None and len(games):
        po = games[games["is_playoff"].astype(bool) & (games["season"] < season)]
        size = len(teams)
        seed_of = ms.set_index(["season", "manager_key"])["playoff_seed"]
        made = ms[ms["made_playoffs"].fillna(False).astype(bool)].groupby("season").size()
        hist = {}
        for s_, gs in po.groupby("season"):
            if int(made.get(s_, 0)) != size:
                continue
            ws = sorted(gs["week"].unique())
            if len(ws) == n:
                hist[int(s_)] = gs[gs["week"] == ws[k]]
        for m, x in zip(model["matchups"], computed["matchups"]):
            if not x:
                continue
            sa, sb = m["higher_seed"]["seed"], m["lower_seed"]["seed"]
            rows = []
            for s_, gs in sorted(hist.items()):
                for y in gs.itertuples():
                    ka, kb = seed_of.get((s_, y.team_a_key)), seed_of.get((s_, y.team_b_key))
                    if {ka, kb} == {sa, sb}:
                        hp, lp = (y.team_a_points, y.team_b_points) if ka == sa else (y.team_b_points, y.team_a_points)
                        rows.append({"season": s_, "higher": round(float(hp), 2), "lower": round(float(lp), 2)})
            x["seed_history"] = {"since": min(hist) if hist else None, "games": rows, "round": k}
    # possible finals
    if k == n - 2 and len(model["matchups"]) == 2:
        fw = str(all_weeks[-1])
        sides = [[m["higher_seed"]["manager_key"], m["lower_seed"]["manager_key"]] for m in model["matchups"]]
        finals = []
        for a in sides[0]:
            for b in sides[1]:
                ta, tb = by.get(a), by.get(b)
                if not ta or not tb:
                    continue
                pa, pb = (ta.get("proj") or {}).get(fw), (tb.get("proj") or {}).get(fw)
                sa_, sb_ = max(ta.get("sd") or 1.0, 1.0), max(tb.get("sd") or 1.0, 1.0)
                aw = _phi((pa - pb) / ((sa_ ** 2 + sb_ ** 2) ** 0.5)) if pa is not None and pb is not None else None
                finals.append({"a": a, "b": b, "prob": round((ta.get("odds_final") or 0) * (tb.get("odds_final") or 0), 4),
                               "a_win": round(aw, 4) if aw is not None else None})
        computed["finals"] = finals
    # the road here
    po_odds = analysis.get("playoff_odds")
    alive = [m[s]["manager_key"] for m in model["matchups"] for s in ("higher_seed", "lower_seed")]
    road = {"weeks": [], "odds": {}, "ranks": {}}
    if po_odds is not None and len(po_odds):
        o = po_odds[po_odds["season"] == season]
        road["weeks"] = sorted(int(w) for w in o["week"].unique())
        for key in alive:
            mine = o[o["manager_key"] == key].set_index("week")["odds"]
            road["odds"][key] = [None if w not in mine.index else round(float(mine[w]), 1) for w in road["weeks"]]
    rk_weeks = sorted(w for w in week_ranks)
    if rk_weeks:
        road["rank_weeks"] = rk_weeks
        for key in alive:
            road["ranks"][key] = [week_ranks[w].get(key) for w in rk_weeks]
    road["of"] = len(next(iter(week_ranks.values()))) if week_ranks else None
    computed["road"] = road


def index_model(editorial: dict[str, dict], cfg_json: dict | None = None) -> dict:
    """The weekly rankings index: each season's weeks and playoff previews, the previews in the
    order the rounds are played (from config.json's round names; a round it does not name keeps
    its place after the named ones)."""
    seasons = []
    for s in R.manifest(editorial):
        labels = s.get("weekLabels") or {}
        rounds = s.get("playoffRounds") or []
        if cfg_json:
            at = {r: round_week(cfg_json, s["season"], r) for r in rounds}
            rounds = sorted(rounds, key=lambda r: (at[r] is None, at[r] or 0, rounds.index(r)))
        seasons.append({"season": s["season"],
                        "weeks": [{"week": w, "label": labels.get(str(w)), "file": model_path(R.week_stem(s["season"], w) + ".json").split("/")[-1]}
                                  for w in s["weeks"]],
                        "previews": [{"round": r, "file": model_path(f"{s['season']}_playoff_{r}.json").split("/")[-1]}
                                     for r in rounds]})
    return {"seasons": seasons}


# ---------------------------------------------------------------- Stage A check helpers

def rank_alternatives(files: dict[str, dict]) -> dict[tuple[str, int], set]:
    """(file, team index) -> avg_rank values the older files' rules give (the prior weeks' average
    to 2 places, the running average to 2 places, and both rounded either way at a .x5 tie)."""
    by_season: dict = {}
    for name, d in files.items():
        if R.WEEK_FILE.match(name):
            by_season.setdefault(d["season"], []).append((d["week"], name, d))
    out = {}
    for season, weeks in by_season.items():
        hist: dict = {}
        for _, name, d in sorted(weeks):
            for i, t in enumerate(d["teams"]):
                h = hist.setdefault(t["manager"], [])
                prior = list(h)
                h.append(t["rank"])
                alts = set()
                for seq in (prior, h):
                    if seq:
                        m = sum(seq) / len(seq)
                        alts |= {round(m, 2), round(m, 1), float(np.floor(m * 10) / 10), float(np.ceil(m * 10) / 10)}
                out[(name, i)] = alts
    return out


def known_fn(files: dict[str, dict], regular_weeks: dict[int, int]):
    from engine.publish.blurbs import week_markup_before

    alts = rank_alternatives(files)

    def known(path: str, eng, leg):
        parts = path.strip("/").split("/")
        name, field = parts[0], parts[-1]
        idx = int(parts[1].split("[")[1].rstrip("]")) if len(parts) > 2 and parts[1].startswith("teams[") else None
        d = files.get(name) or {}
        if field == "avg_rank" and idx is not None and (leg is None or leg in alts.get((name, idx), ())):
            return ("avg_rank by the older rules (the prior weeks' average, blank, or a .x5 tie rounded the other "
                    "way); every week now uses the running average including the week, 1 place (Ethan, 2026-10-05)")
        if field in ("ppg_to_date", "last_score") and isinstance(leg, (int, float)) and isinstance(eng, (int, float)) \
                and leg in (round(eng, 1), float(Decimal(str(eng)).quantize(Decimal("0.1"), ROUND_HALF_UP))):
            return "typed to 1 decimal place (2023 week 15, 2026 week 2)"
        if isinstance(eng, str) and isinstance(leg, str) and eng != leg and week_markup_before(eng) == leg:
            return "\"Week N\" highlighted as one stat, the word with its number (Ethan, 2026-12-15)"
        if field in ("last_score", "streak") and leg is None and d.get("week", 0) > regular_weeks.get(d.get("season"), 99):
            return "the end-of-season file left last score and streak blank"
        return None
    return known


NAME_SUFFIXES = (" Jr.", " Sr.", " II", " III", " IV", " V")


def _strip(n):
    n = str(n or "")
    for s in NAME_SUFFIXES:
        if n.endswith(s):
            return n[: -len(s)]
    return n


# ---------------------------------------------------------------- publisher

class RankingsPublisher:
    name = "rankings"
    pages = {"weekly-rankings": None}

    def _inputs(self, ctx):
        base = R.league_dir(ctx)
        editorial = R.published(R.load_folder(base, R.EDITORIAL_DIR))
        snaps = R.load_folder(base, R.SNAPSHOT_DIR)
        games = ctx.analysis.get("games")
        if not editorial or games is None:
            return None
        lookup = name_to_key(ctx.cfg)
        weeks = {k: ed for k, (_, ed) in R.week_files(editorial).items()}
        der = R.derived_fields(weeks, R.results_from_games(games, ctx.cfg), lookup)
        views = {name: R.merge(ed, snaps.get(name), der[k], lookup)
                 for k, (name, ed) in R.week_files(editorial).items()}
        return editorial, snaps, lookup, views

    def outputs(self, ctx) -> list[Output]:
        got = self._inputs(ctx)
        if got is None:
            return []
        editorial, snaps, lookup, views = got
        hidden = excluded_manager_keys(ctx.cfg)
        teams = ctx.tables["teams"]
        from engine.publish.pages.headshots import id_resolver, name_rows
        resolve = id_resolver(name_rows(ctx.tables))
        outs = []
        for name, view in views.items():
            tn = {str(n).strip().lower(): k for n, k in zip(teams.loc[teams["season"] == view["season"], "team_name"],
                                                            teams.loc[teams["season"] == view["season"], "manager_key"])}
            outs.append(Output(f"{LEGACY_DIR}/{name}", view))
            outs.append(Output(model_path(name), week_model(view, lookup, hidden, tn, resolve), SCHEMA, VERSION))
        for name, data in R.preview_files(editorial).items():
            outs.append(Output(f"{LEGACY_DIR}/{name}", data))
            model = preview_model(data, lookup)
            frozen = snaps.get(name)
            season = int(model["season"])
            computed = preview_analysis(season, model["matchups"], frozen_analysis(frozen) if frozen else ctx.analysis,
                                        round_week(ctx.config, season, model.get("round_label") or model.get("round") or ""))
            if computed is not None:
                computed["results"] = preview_results(int(model["season"]), games_table(ctx))
                late_round(model, computed, ctx.analysis, snaps, ctx.config, week_ranks(editorial, lookup, season))
                model["analysis"] = computed
            outs.append(Output(model_path(name), model, PREVIEW_SCHEMA, VERSION))
        outs.append(Output(f"{LEGACY_DIR}/manifest.json", R.manifest(editorial)))
        outs.append(Output(f"{MODEL_DIR}/index.json", index_model(editorial, ctx.config), INDEX_SCHEMA, VERSION))
        return outs

    # ------------------------------------------------------------ verify

    def verify(self, ctx) -> list:
        got = self._inputs(ctx)
        if got is None:
            return []
        editorial, snaps, lookup, views = got
        gold = ctx.golden.get("rankings_files") or {}
        all_files = R.load_folder(R.league_dir(ctx), R.EDITORIAL_DIR)
        checks: list = [self._check_inputs(all_files, snaps)]
        regular = {s["season"]: s["regular_season_weeks"] for s in ctx.config["seasons"]}
        known = known_fn(gold, regular)
        seasons = sorted({d["season"] for n, d in gold.items() if R.WEEK_FILE.match(n)})
        for season in seasons:
            names = [n for n in gold if R.WEEK_FILE.match(n) and gold[n]["season"] == season]
            checks += compare_json(f"legacy view data/rankings/{season}_week*.json ({len(names)} weeks; editorial "
                                   f"+ snapshot + derived)", {n: views.get(n) for n in names},
                                   {n: gold[n] for n in names}, known, by_section=False)
        shared = {n: d for n, d in editorial.items() if n in gold}
        if "manifest.json" in gold:
            checks += compare_json("legacy view data/rankings/manifest.json (from the editorial files)",
                                   R.manifest(shared), gold["manifest.json"], by_section=False)
        for name, data in R.preview_files(editorial).items():
            if name in gold:
                checks += compare_json(f"legacy view data/rankings/{name}", data, gold[name], by_section=False)
        checks += self._check_generator(ctx, gold, snaps, lookup)
        checks += self._info_live(ctx, editorial, snaps)
        checks += self._info_drafts(all_files, snaps, lookup)
        checks += self._info_previews(editorial, snaps)
        return checks

    def _info_previews(self, editorial: dict, snaps: dict) -> list[str]:
        """Which playoff previews show frozen numbers and which still move with every build."""
        out = []
        for name in R.preview_files(editorial):
            snap = snaps.get(name)
            out.append(f"INFO  preview {name}: " + (f"frozen {snap.get('frozen_at', '')}" if snap else
                                                     "not frozen: its odds move with every build until `engine rankings freeze`"))
        return out

    def _info_drafts(self, files: dict, snaps: dict, lookup: dict) -> list[str]:
        """Draft weeks waiting to be published, and what would stop each one."""
        out = []
        for name, ed in R.drafts(files).items():
            expected = [t["manager"] for t in (snaps.get(name) or {}).get("teams") or []]
            errors, warnings = R.problems(ed, expected, lookup)
            state = (f"cannot publish yet: {'; '.join(errors[:3])}" if errors else "ready to publish") + (
                f" ({len(warnings)} warnings)" if warnings else "")
            out.append(f"INFO  rankings draft {name} is not on the site: {state}")
        return out

    def _check_inputs(self, editorial: dict, snaps: dict) -> Comparison:
        import jsonschema
        from engine.publish.build import _schema
        ed_v = jsonschema.Draft202012Validator(_schema(EDITORIAL_SCHEMA))
        sn_v = jsonschema.Draft202012Validator(_schema(SNAPSHOT_SCHEMA))
        files = [(n, d, ed_v) for n, d in R.week_files(editorial).values()] + \
            [(n, d, sn_v) for n, d in R.week_snapshots(snaps).items()]
        c = Comparison("rankings editorial and snapshot files vs their JSON schemas", len(files), len(files))
        bad = []
        for n, d, v in files:
            errs = list(v.iter_errors(d))
            if errs:
                bad.append(f"{n}: {errs[0].message[:120]}")
        c.mismatched["files"] = len(bad)
        c.examples = bad[:4]
        return c

    def _season_names(self, ctx, editorial_teams: list[dict]):
        return Names(ctx, [t["manager"] for t in editorial_teams])

    def _check_generator(self, ctx, gold: dict, snaps: dict, lookup: dict) -> list:
        """The snapshot generator on the live season: the draft-day fields from the tables against the
        season's first published week (exact where the inputs still exist), the week-one measures from
        that week's published picks (exact), and INFO lines for what can only drift (projections,
        surplus to date, rosters)."""
        live = ctx.config.get("live_season")
        weeks = sorted(w for (s, w) in R.week_files({n: d for n, d in gold.items()}) if s == live)
        if not weeks or ctx.tables.get("draft_picks") is None:
            return []
        out: list = []
        first = gold[R.week_stem(live, weeks[0]) + ".json"]
        names = self._season_names(ctx, first["teams"])
        key = lambda n: lookup.get(str(n).strip().lower(), n)

        # week-one measures from the published picks (layered check: the file's own inputs)
        c = Comparison(f"rankings generator: adp_value and position_spend from the {live} week {weeks[0]} picks "
                       "vs published", 2 * len(first["teams"]), 2 * len(first["teams"]))
        bad = []
        for t in first["teams"]:
            for f, fn in (("adp_value", R.adp_value), ("position_spend", R.position_spend)):
                if f in t and diff(fn(t["draft_picks"]), t[f], tol=1e-9):
                    bad.append(f"{t['manager']} {f}: legacy={t[f]!r} engine={fn(t['draft_picks'])!r}")
        c.mismatched["values"] = len(bad)
        c.examples = bad[:4]
        out.append(c)

        # draft-day record from the tables
        fresh = R.draft_record(ctx.tables, ctx.analysis, live, names)
        fields = ("player", "pos", "round", "pick_in_round", "overall")
        n = sum(len(t["draft_picks"]) for t in first["teams"]) * len(fields)
        c = Comparison(f"rankings generator: draft record ({', '.join(fields)}) vs the {live} week {weeks[0]} "
                       "file", n, sum(len(v) for v in fresh.values()) * len(fields))
        bad, suffix, adp_diff, team_diff = [], 0, 0, 0
        for t in first["teams"]:
            mine = {p["overall"]: p for p in fresh.get(key(t["manager"]), [])}
            for p in t["draft_picks"]:
                e = mine.get(p["overall"])
                if e is None:
                    bad.append(f"{t['manager']} pick {p['overall']}: missing")
                    continue
                for f in fields:
                    if e[f] == p[f]:
                        continue
                    if f == "player" and _strip(e[f]) == _strip(p[f]):
                        suffix += 1
                    else:
                        bad.append(f"{t['manager']} pick {p['overall']} {f}: legacy={p[f]!r} engine={e[f]!r}")
                adp_diff += e["espn_adp"] != p.get("espn_adp")
                team_diff += e["nfl_team"] != p.get("nfl_team")
        if suffix:
            c.known["ESPN's player name now carries a suffix (Jr., Sr., III)"] = suffix
        c.mismatched["values"] = len(bad)
        c.examples = bad[:4]
        out.append(c)
        out.append(f"INFO  rankings draft record: {adp_diff} of {n // len(fields)} picks' ADP differ from the "
                   f"published draft-day ESPN ADP (the engine's {live} ADP is "
                   f"{'/'.join(sorted(set(ctx.tables['adp'].loc[ctx.tables['adp']['season'] == live, 'source'])))}; "
                   f"published weeks keep their frozen copy), {team_diff} NFL teams differ (players who moved since "
                   "the draft)")

        # the latest week: generated now vs its frozen snapshot
        last = R.week_stem(live, weeks[-1]) + ".json"
        frozen = snaps.get(last)
        if frozen is None:
            return out
        earlier = snaps.get(R.week_stem(live, weeks[0]) + ".json")
        meta = self._archetypes(ctx)
        gen = R.generate_snapshot(ctx, live, weeks[-1], earlier, names, meta)
        out.append(self._drift_info(live, weeks[-1], gen, frozen, gold.get(last) or {}, lookup))
        return out

    def _archetypes(self, ctx) -> dict:
        from engine.publish.pages.fingerprints import archetype_meta
        a = ctx.analysis
        if a.get("draft_archetypes") is None or a.get("draft_profile_seasons") is None:
            return {}
        return archetype_meta(a["draft_archetypes"], a["draft_profile_seasons"], load_editorial(ctx, "archetypes"))

    def _drift_info(self, season, week, gen: dict, frozen: dict, published: dict, lookup) -> str:
        key = lambda n: lookup.get(str(n).strip().lower(), n)
        g = {key(t["manager"]): t for t in gen["teams"]}
        f = {key(t["manager"]): t for t in frozen.get("teams") or []}

        def mad(field):
            vals = [abs(g[k][field] - f[k][field]) for k in f if k in g and g[k].get(field) is not None
                    and f[k].get(field) is not None]
            return f"{np.mean(vals):.2f}" if vals else "n/a"

        same_sos = sum(1 for k in f if k in g and g[k].get("sos_rank") == f[k].get("sos_rank"))
        sv = [abs((pg.get("surplus_value") or 0) - (pf.get("surplus_value") or 0))
              for k in f if k in g for pg, pf in zip(g[k]["draft_picks"], f[k].get("draft_picks") or [])]
        motw = published.get(R.MOTW) or {}
        same_st = tot_st = 0
        gl = {key(m): v for m, v in gen["lineups"].items()}
        for side in ("team_a", "team_b"):
            s = motw.get(side) or {}
            mine = {p["player"] for p in (gl.get(key(s.get("manager"))) or {}).get("starters", [])}
            theirs = {p["player"] for p in s.get("starters") or []}
            same_st += len(mine & theirs)
            tot_st += len(theirs)
        with_opp = sum(1 for v in gen["lineups"].values() for p in v["starters"] if p.get("opp"))
        n_st = sum(len(v["starters"]) for v in gen["lineups"].values())
        und_g = {(p["player"], p.get("manager")) for p in gen["undrafted_players"]}
        und_f = {(p["player"], p.get("manager")) for p in frozen.get("undrafted_players") or []}
        tg, tf = gen["player_season_totals"], frozen.get("player_season_totals") or {}
        same_tot = sum(1 for k in tf if k in tg and tg[k] is not None and abs(tg[k] - tf[k]) < 0.005)
        return (f"INFO  rankings generator on {season} week {week}, today's data vs the published snapshot "
                f"(projections and stats moved since): mean |diff| proj_ppg {mad('proj_ppg')}, proj_ppg_ros "
                f"{mad('proj_ppg_ros')}, sos_avg_opp_ppg {mad('sos_avg_opp_ppg')} (ESPN's current schedule), "
                f"sos_rank same {same_sos} of {len(f)}, draft_grade {mad('draft_grade')}, pick surplus "
                f"{(np.mean(sv) if sv else 0):.2f}; matchup of the week starters {same_st} of {tot_st} the same, "
                f"{with_opp} of {n_st} starters with an NFL opponent; undrafted players {len(und_g)} "
                f"(published {len(und_f)}, {len(und_g & und_f)} in both); season totals {len(tg)} players "
                f"(published {len(tf)}), {same_tot} published totals equal")

    def _info_live(self, ctx, editorial: dict, snaps: dict) -> list[str]:
        """Weekly files on the live site that the editorial folder does not have yet (or has
        differently): run tools/split_rankings.py after a PC update until M1."""
        src = Path(ctx.site_root) / LEGACY_DIR
        if not src.is_dir():
            return []
        missing, differ = [], []
        for p in sorted(src.glob("*.json")):
            if not R.WEEK_FILE.match(p.name):
                continue
            ed, sn = R.split(R.read_json(p))
            if p.name not in editorial:
                missing.append(p.name)
            elif editorial[p.name] != ed or snaps.get(p.name) != sn:
                differ.append(p.name)
        if not missing and not differ:
            return [f"INFO  rankings: every week file in {LEGACY_DIR}/ has its editorial file and snapshot"]
        return [f"INFO  rankings: {len(missing)} week files in {LEGACY_DIR}/ not imported yet "
                f"({', '.join(missing[:4])}), {len(differ)} differ from their editorial file or snapshot "
                f"({', '.join(differ[:4])}); run `python tools/split_rankings.py leagues/<league>/league.yaml`"]


def write_week(ctx, season: int, week: int, force: bool = False) -> list[str]:
    """`engine rankings new` / `start`: the live week's snapshot (frozen from now on) and, when the week
    has no editorial file yet, an editorial draft (last week's ranks, empty write-ups, status draft:
    off the site until published) to fill in."""
    base = R.league_dir(ctx)
    stem = R.week_stem(season, week) + ".json"
    snap_path = base / R.SNAPSHOT_DIR / stem
    ed_path = base / R.EDITORIAL_DIR / stem
    if snap_path.exists() and not force:
        raise SystemExit(f"error: {snap_path} exists (snapshots are frozen once published); pass --force to "
                         "regenerate it")
    editorial = R.load_folder(base, R.EDITORIAL_DIR)
    snaps = R.load_folder(base, R.SNAPSHOT_DIR)
    season_weeks = sorted(w for (s, w) in R.week_files(editorial) if s == season and w < week)
    prev = R.week_files(editorial).get((season, season_weeks[-1]))[1] if season_weeks else None
    first_snap = next((snaps[R.week_stem(season, w) + ".json"] for w in season_weeks
                       if R.week_stem(season, w) + ".json" in snaps), None)
    names = Names(ctx, [t["manager"] for t in (prev or {}).get("teams") or []])
    pub = RankingsPublisher()
    snap = R.generate_snapshot(ctx, season, week, first_snap, names, pub._archetypes(ctx))
    R.write_json(snap_path, snap)
    written = [str(snap_path)]
    if not ed_path.exists():
        teams = sorted(snap["teams"], key=lambda t: next((p["rank"] for p in (prev or {}).get("teams") or []
                                                          if name_to_key(ctx.cfg).get(p["manager"].lower()) ==
                                                          name_to_key(ctx.cfg).get(t["manager"].lower())), 99))
        draft = {"season": season, "week": week, "status": R.STATUS_DRAFT,
                 **({"hide_archetype_link": prev["hide_archetype_link"]} if prev and "hide_archetype_link" in prev
                    else {}),
                 "teams": [{"manager": t["manager"], "rank": i + 1, "synopsis": "", "blurb": "", "screenshots": []}
                           for i, t in enumerate(teams)]}
        R.write_json(ed_path, draft)
        written.append(str(ed_path))
    return written


def freeze_preview(ctx, season: int | None = None, round_label: str | None = None, force: bool = False,
                   note: str | None = None) -> tuple[list[str], str]:
    """`engine rankings freeze`, run by the Thursday-morning deploy: freeze the preview analysis of the
    playoff round about to be played (the live season's next week, when it is a playoff week), or of
    the season and round given. Never rewrites a frozen round unless forced. (paths written, what happened)."""
    from datetime import datetime, timezone
    base = R.league_dir(ctx)
    if base is None or not (base / R.EDITORIAL_DIR).is_dir():
        return [], "this league writes no weekly rankings (no editorial/rankings folder)"
    seasons = ctx.config.get("seasons") or []
    if season is None or round_label is None:
        live = [s for s in seasons if s.get("live")]
        if not live:
            return [], "no live season"
        s = live[-1]
        week = (s.get("last_completed_week") or 0) + 1
        label = (s.get("rounds") or {}).get(str(week))
        if week <= (s.get("regular_season_weeks") or 0) or not label:
            return [], f"{s['season']} week {week} is not a playoff round"
        season, round_label = s["season"], label
    else:
        week = round_week(ctx.config, int(season), round_label)
    name = f"{int(season)}_playoff_{R.round_slug(round_label)}.json"
    path = base / R.SNAPSHOT_DIR / name
    if path.exists() and not force:
        return [], f"{season} {round_label} is already frozen"
    tables = freeze_tables(ctx.analysis, int(season))
    if tables is None:
        return [], f"{season}: no playoff preview analysis to freeze yet"
    snap = {"season": int(season), "round": R.round_slug(round_label), "round_label": round_label, "week": week,
            "frozen_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            **({"note": note} if note else {}), "tables": tables}
    R.write_json(path, snap)
    return [str(path)], f"froze {season} {round_label}"


def start_week(ctx) -> tuple[list[str], str]:
    """`engine rankings start`, run by the Tuesday deploy: start the next week (R.next_week) when the
    league writes weekly rankings (it has an editorial rankings folder) and the week has no snapshot.
    Safe to run any number of times. (paths written, what happened)."""
    base = R.league_dir(ctx)
    if base is None or not (base / R.EDITORIAL_DIR).is_dir():
        return [], "this league writes no weekly rankings (no editorial/rankings folder)"
    nxt, why = R.next_week(ctx.tables)
    if nxt is None:
        return [], f"no week to start: {why}"
    season, week = nxt
    if (base / R.SNAPSHOT_DIR / (R.week_stem(season, week) + ".json")).exists():
        return [], f"{season} week {week} is already started"
    return write_week(ctx, season, week), f"started {season} week {week}"


def format_plain(ed: dict, vocab: dict) -> dict:
    """Blurbs written as plain text (no tags) formatted with the editor's rules (engine/publish/blurbs.py):
    a manager's blurb takes its first sentence (or its **marked** one) as the key and, when the
    synopsis is empty, as the synopsis; the matchup of the week keys only a **marked** sentence."""
    from engine.publish.blurbs import format_blurb
    out = dict(ed)
    teams = []
    for t in ed.get("teams") or []:
        t = dict(t)
        if str(t.get("blurb") or "").strip() and "<" not in t["blurb"]:
            t["blurb"], syn = format_blurb(t["blurb"], vocab, True)
            if not str(t.get("synopsis") or "").strip():
                t["synopsis"] = syn
        teams.append(t)
    out["teams"] = teams
    m = ed.get(R.MOTW)
    if m and str(m.get("blurb") or "").strip() and "<" not in m["blurb"]:
        out[R.MOTW] = {**m, "blurb": format_blurb(m["blurb"], vocab, False)[0]}
    return out


def publish_week(base: Path, season: int | None, week: int, lookup: dict[str, str],
                 force: bool = False, vocab: dict | None = None) -> tuple[Path, list[str], list[str]]:
    """`engine rankings publish`: mark a week's editorial file published (the push deploys it).
    Refused while R.problems finds errors, unless force. season None: the latest season with the week.
    With `vocab` (data/v1/editor/vocab.json), plain-text blurbs are formatted first (format_plain).
    (path, errors, warnings); the file is written only when there are no errors (or force)."""
    folder = base / R.EDITORIAL_DIR
    if season is None:
        found = sorted(folder.glob(f"*_week{int(week):02d}.json"))
        if not found:
            raise SystemExit(f"error: no editorial file for week {week} in {folder}")
        path = found[-1]
    else:
        path = folder / (R.week_stem(season, week) + ".json")
        if not path.exists():
            raise SystemExit(f"error: {path} does not exist")
    ed = R.read_json(path)
    if vocab is not None:
        ed = format_plain(ed, vocab)
    snap_path = base / R.SNAPSHOT_DIR / path.name
    expected = [t["manager"] for t in (R.read_json(snap_path).get("teams") or [])] if snap_path.exists() else None
    errors, warnings = R.problems(ed, expected, lookup)
    if errors and not force:
        return path, errors, warnings
    out = {}
    for k, v in ed.items():               # status right after week, as drafts are written
        if k != "status":
            out[k] = v
        if k == "week":
            out["status"] = R.STATUS_PUBLISHED
    R.write_json(path, out)
    return path, errors, warnings
