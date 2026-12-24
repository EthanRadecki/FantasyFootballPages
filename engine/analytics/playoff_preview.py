"""Playoff preview: each playoff team's profile, its closest teams in league history, the
head-to-head between every pair of playoff teams, and bracket odds.

Seasons covered: every season whose regular season is over and whose playoff field is known,
with at least one earlier season to compare against. Everything is computed as of the end of
that season's regular season (point in time: the comp pool is the earlier seasons only, the
playoff record is the manager's record before that season).

Team profile (regular season, counted games; excluded games such as a forfeit are not scoring
samples):
    ppg, papg            points for / against per game
    last3                average of the last three regular-season games
    ceiling, floor       average of the best three / worst three weeks
    sd                   week-to-week standard deviation (volatility)
    all_play             record if the team had played every other team every week
    luck_w               actual wins minus the wins the all-play record expects
    star_share           share of started points from the team's top two players
    drafted_share        share of started points from players the manager drafted
    shares               share of started points by position
    top_pos              position of the team's top scorer
    resume               career playoff record, titles, finals, playoff vs regular-season PF/G,
                         all before this season (counted winners-bracket games only)

Comps: every earlier team-season (playoff team or not) is a candidate. Fifteen features, each
compared inside its own season (z-scored within the season) so a scoring environment never
decides a match, then standardized across all team-seasons; weighted Euclidean distance, made
10% shorter when both teams' top scorer plays the same position. similarity = 100 x (1 - d / (2
x median distance between two past teams)): 50 = as far apart as a typical pair. Hidden managers
count in the pool and are never shown as a comp. reasons = up to two traits both teams share and
stand out on (same side of the league average, both at least 0.4 SD from it), plus the top-scorer
position when it matches.

Later rounds compare against teams that got as far (Ethan, 2026-12-23): pool "semis" is every
earlier team that played in its season's semifinals, pool "final" every earlier finalist, with the
same distances and similarity scale as the full pool ("all"). Each pool's rate (pool_rates) counts
its ten nearest: how many reached the final and won the title.

Odds (fields of 2, 4, 8 or 16 teams with standard seeding: 1 meets the last seed, and the
winner of 1 v N meets the winner of the middle pair): 50,000 simulated brackets. A team's
score in a round is normal around its projected total for that round's week (best projected
lineup from the playoff-week projection pull) with its own regular-season SD. A week without a
usable projection for every team uses each team's regular-season PF/G instead, recorded in
odds_source. Hand overrides (league.yaml analysis.projection_overrides, for a player ESPN has not
caught up on) replace his projection before the lineups are filled, and are listed per team in
adjustments. win_prob is the first round's probability in closed form from the same numbers.

Live season, once rounds are played: every finished round is fixed at its real winners (the
simulation starts from the round being played, so a team that is out has 0 from then on), and
win_prob is the probability for the pairs meeting in the round being played, from that round's
week. Finished seasons keep the odds as of the end of the regular season (the bracket as it
looked before the playoffs).
"""

from __future__ import annotations

import json
from math import erf, log2, sqrt

import numpy as np
import pandas as pd

TRIALS = 50_000
SEED = 15
FEATURES = {   # feature: weight
    "win_pct": 1.0, "ppg_z": 1.5, "papg_z": 0.75, "sd_z": 1.0, "ceiling_z": 0.75, "floor_z": 0.75, "form": 1.0,
    "share_QB_z": 0.5, "share_RB_z": 0.5, "share_WR_z": 0.5, "share_TE_z": 0.5, "drafted_share_z": 0.5,
    "star_share_z": 0.75, "luck_w_z": 0.75, "trend_z": 0.75,
}
SAME_TOP_POS = 0.9
REASON_MIN = 0.4
N_COMPS, N_NEAR = 3, 10
MIN_PROJECTED_SHARE = 0.5     # a team's playoff-week projection counts when half its roster has one
POSITIONS = ["QB", "RB", "WR", "TE", "K", "D/ST"]

PROFILE_COLUMNS = ["season", "manager_key", "seed", "hidden", "team_name", "wins", "losses", "ties", "games", "ppg",
                   "papg", "ppg_rank", "last3", "ceiling", "floor", "sd", "luck_w", "all_play_w", "all_play_l",
                   "star_share", "drafted_share", "top_pos", "shares", "top_players", "path", "resume", "features",
                   "comp_rate", "odds_semis", "odds_final", "odds_title", "proj", "odds_source", "adjustments",
                   "pool_rates"]
COMP_COLUMNS = ["season", "manager_key", "rank", "comp_season", "comp_manager_key", "comp_team", "comp_seed",
                "comp_record", "comp_ppg", "similarity", "outcome", "deep", "reasons", "features", "pool"]
PAIR_COLUMNS = ["season", "higher_key", "lower_key", "higher_seed", "lower_seed", "higher_wins", "lower_wins",
                "meetings", "seed_history", "win_prob"]


def _j(x) -> str:
    return json.dumps(x, separators=(",", ":"))


def _z(s: pd.Series) -> pd.Series:
    sd = s.std(ddof=0)
    return (s - s.mean()) / sd if sd and sd > 0 else s * 0.0


def regular_games(tables: dict, excluded: set) -> pd.DataFrame:
    """Counted regular-season games with a score, one row per team and week."""
    mx, se = tables["matchups"], tables["seasons"].set_index("season")
    reg = mx[(~mx["is_playoff_week"].astype(bool)) & (~mx["is_bye"].astype(bool))].copy()
    reg = reg[reg["week"] <= reg["season"].map(se["regular_season_periods"])]
    played = reg.groupby(["season", "week"])["points"].transform("max") > 0      # unplayed live weeks
    reg = reg[played]
    keys = list(zip(reg["season"], reg["week"], reg["manager_key"]))
    reg = reg[[k not in excluded for k in keys]].copy()
    g = reg.groupby(["season", "week"])["points"]
    reg["rank_wk"] = g.rank(ascending=False, method="average")
    reg["n_wk"] = g.transform("count")
    mu, sd = g.transform("mean"), g.transform(lambda s: s.std(ddof=0))
    reg["wk_z"] = ((reg["points"] - mu) / sd.replace(0, np.nan)).fillna(0.0)
    return reg


def _team_features(reg: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (season, key), g in reg.groupby(["season", "manager_key"]):
        g = g.sort_values("week")
        half = g["week"].max() / 2
        res = g["result"].astype(str)
        wins, losses, ties = int((res == "W").sum()), int((res == "L").sum()), int((res == "T").sum())
        ap_w = float((g["n_wk"] - g["rank_wk"]).sum())
        ap_l = float((g["rank_wk"] - 1).sum())
        per = (g["n_wk"] - 1).mean()
        rows.append({"season": int(season), "manager_key": key, "games": len(g), "wins": wins, "losses": losses,
                     "ties": ties, "win_pct": (wins + 0.5 * ties) / len(g), "ppg": g["points"].mean(),
                     "papg": g["opponent_points"].mean(), "sd": g["points"].std(ddof=0),
                     "ceiling": g["points"].nlargest(3).mean(), "floor": g["points"].nsmallest(3).mean(),
                     "form": g.tail(4)["wk_z"].mean(), "last3": g.tail(3)["points"].mean(),
                     "trend": g[g["week"] > half]["wk_z"].mean() - g[g["week"] <= half]["wk_z"].mean(),
                     "all_play_w": ap_w, "all_play_l": ap_l,
                     "luck_w": (wins + 0.5 * ties) - (ap_w / per if per else 0.0)})
    return pd.DataFrame(rows)


def _roster_features(tables: dict, reg: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Position shares, drafted share, star share, top-scorer position; and each team's top 3 players."""
    lu = tables["lineups"]
    st = lu[lu["started"].astype(bool) & ~lu["slot"].isin(["BE", "IR"])]
    st = st.merge(reg[["season", "week", "manager_key"]], on=["season", "week", "manager_key"])
    st = st.assign(pos=st["position"].replace({"DST": "D/ST"}))
    dp = tables.get("draft_picks")
    drafted = set(map(tuple, dp[["season", "manager_key", "player_id"]].values)) if dp is not None else set()
    pp = (st.groupby(["season", "manager_key", "player_id", "pos"], as_index=False)
          .agg(points=("points", "sum"), player_name=("player_name", "last")))
    rows, tops = [], []
    for (season, key), g in pp.groupby(["season", "manager_key"]):
        tot = g["points"].sum()
        if tot <= 0:
            continue
        g = g.sort_values("points", ascending=False)
        row = {"season": int(season), "manager_key": key,
               "star_share": g["points"].head(2).sum() / tot, "top_pos": g["pos"].iloc[0],
               "drafted_share": g.loc[[(season, key, p) in drafted for p in g["player_id"]], "points"].sum() / tot}
        for p in POSITIONS:
            row["share_" + p] = g.loc[g["pos"] == p, "points"].sum() / tot
        rows.append(row)
        tops.append({"season": int(season), "manager_key": key, "top_players": [
            {"player_id": int(r.player_id), "player_name": r.player_name, "pos": r.pos, "points": round(float(r.points), 1)}
            for r in g.head(3).itertuples()]})
    return pd.DataFrame(rows), pd.DataFrame(tops)


def _outcomes(ms: pd.DataFrame, po: pd.DataFrame) -> dict:
    """(season, key) -> outcome label for finished seasons, named by the round the team lost in."""
    rounds = {s: sorted(g["week"].unique()) for s, g in po.groupby("season")}
    out = {}
    for r in ms.itertuples():
        if bool(r.is_live) if pd.notna(r.is_live) else False:
            continue
        if not bool(r.made_playoffs) if pd.notna(r.made_playoffs) else True:
            out[(r.season, r.manager_key)] = {"label": "Missed playoffs", "deep": False, "made": False, "title": False}
            continue
        mine = po[(po["season"] == r.season) & ((po["team_a_key"] == r.manager_key) | (po["team_b_key"] == r.manager_key))]
        lost = mine[((mine["team_a_key"] == r.manager_key) & (mine["team_a_result"] == "L"))
                    | ((mine["team_b_key"] == r.manager_key) & (mine["team_b_result"] == "L"))]
        rs = rounds.get(r.season, [])
        if bool(r.champion) or not len(lost) or not rs:
            label = "Won title" if bool(r.champion) else "Made playoffs"
        else:
            k = len(rs) - 1 - rs.index(lost["week"].max())       # 0 = final
            label = (["Lost final", "Lost semis", "Lost quarters"][k] if k < 3 else
                     "Lost " + str(lost["week_label"].iloc[0]).lower().replace("playoff ", ""))
        out[(r.season, r.manager_key)] = {"label": label, "made": True, "title": bool(r.champion),
                                          "deep": label in ("Won title", "Lost final", "Lost semis")}
    return out


def deep_runs(po: pd.DataFrame) -> dict[str, set]:
    """(season, key) of every team that played in its season's semifinals ("semis") and final
    ("final"): the last two winners-bracket weeks of the season."""
    out = {"semis": set(), "final": set()}
    for season, g in po.groupby("season"):
        weeks = sorted(g["week"].unique())
        for name, wk in (("final", weeks[-1]), ("semis", weeks[-2] if len(weeks) > 1 else None)):
            if wk is None:
                continue
            x = g[g["week"] == wk]
            out[name] |= {(int(season), k) for k in pd.concat([x["team_a_key"], x["team_b_key"]])}
    return out


def _resume(key: str, season: int, ms: pd.DataFrame, po: pd.DataFrame, reg_all: pd.DataFrame) -> dict:
    past = po[po["season"] < season]
    mine = past[(past["team_a_key"] == key) | (past["team_b_key"] == key)]
    w = l = 0
    pts = []
    for x in mine.itertuples():
        p, res = (x.team_a_points, x.team_a_result) if x.team_a_key == key else (x.team_b_points, x.team_b_result)
        pts.append(float(p))
        w += res == "W"
        l += res == "L"
    hist = ms[(ms["manager_key"] == key) & (ms["season"] < season)]
    rs = reg_all[(reg_all["manager_key"] == key) & (reg_all["season"] < season)]["points"]
    champ = hist[hist["champion"].fillna(False).astype(bool)]
    return {"apps": int(hist["made_playoffs"].fillna(False).astype(bool).sum()), "w": int(w), "l": int(l),
            "titles": len(champ), "finals": int((hist["final_rank"] <= 2).sum()),
            "title_years": [int(s) for s in champ["season"]],
            "po_ppg": round(float(np.mean(pts)), 1) if pts else None,
            "rs_ppg": round(float(rs.mean()), 1) if len(rs) else None}


def apply_overrides(proj: pd.DataFrame, overrides: list[dict],
                    remembered: dict | None = None) -> tuple[pd.DataFrame, list[dict]]:
    """Hand overrides of ESPN projections (config.projection_overrides): set the player's projection
    for the weeks named. Returns the projections and, per override and week, which team rostered the
    player (None when nobody did). same_as_week copies ESPN's projection for him that week; once
    that week is played it leaves the projection pull, and the value the override had when a preview
    was last frozen is used instead (remembered: (player_id, season, week) -> points)."""
    applied = []
    if not overrides or proj is None or not len(proj):
        return proj, applied
    proj = proj.copy()
    for o in overrides:
        last = o["to_week"] if o["to_week"] is not None else 10 ** 6
        hit = (proj["player_id"] == o["player_id"]) & (proj["season"] == o["season"]) & proj["week"].between(o["from_week"], last)
        if not hit.any():
            continue
        points = o.get("points")
        if o.get("same_as_week"):            # ESPN's projection for him in another week
            src = proj[(proj["player_id"] == o["player_id"]) & (proj["season"] == o["season"])
                       & (proj["week"] == o["same_as_week"]) & proj["projected_points"].notna()]
            hit &= proj["week"] != o["same_as_week"]
            if not len(src):                 # that week is played: the value frozen with a preview
                for week in sorted(set(proj.loc[hit, "week"])):
                    v = (remembered or {}).get((o["player_id"], o["season"], int(week)))
                    if v is None:
                        continue
                    wk = hit & (proj["week"] == week)
                    proj.loc[wk, "projected_points"] = v
                    on = proj[wk & (proj["source"] == "roster")]
                    keys = sorted(set(on["manager_key"].dropna()))
                    applied.append({"season": o["season"], "week": int(week), "player_id": o["player_id"], "name": o["name"],
                                    "points": round(float(v), 2), "note": o["note"], "manager_key": keys[0] if keys else None})
                continue
            points = float(src["projected_points"].iloc[0])
        proj.loc[hit, "projected_points"] = points
        on = proj[hit & (proj["source"] == "roster")]
        for week, g in proj[hit].groupby("week"):
            keys = sorted(set(on[on["week"] == week]["manager_key"].dropna()))
            applied.append({"season": o["season"], "week": int(week), "player_id": o["player_id"], "name": o["name"],
                            "points": round(points, 2), "note": o["note"], "manager_key": keys[0] if keys else None})
    return proj, applied


def playoff_week_totals(tables: dict, overrides: list[dict] | None = None, remembered: dict | None = None) -> pd.DataFrame:
    """(season, week, manager_key, proj_points, coverage) for playoff weeks in the projection pull:
    each team's best projected lineup (analytics.projected_sos rules), after any hand overrides."""
    from engine.analytics.projected_sos import _fill, _slots
    proj, se = tables.get("projections"), tables["seasons"].set_index("season")
    cols = ["season", "week", "manager_key", "proj_points", "coverage"]
    if proj is None or not len(proj):
        return pd.DataFrame(columns=cols)
    proj = proj[proj["week"] > proj["season"].map(se["regular_season_periods"])]
    proj, _ = apply_overrides(proj, overrides or [], remembered)
    out = []
    for (season, week), wk in proj.groupby(["season", "week"]):
        slots = _slots(tables, int(season))
        available = wk[wk["source"] == "available"].assign(projected_points=lambda d: d["projected_points"].fillna(0.0))
        for key, roster in wk[(wk["source"] == "roster") & wk["manager_key"].notna()].groupby("manager_key"):
            coverage = float(roster["projected_points"].notna().mean())
            rows = _fill(roster.assign(projected_points=roster["projected_points"].fillna(0.0)), available, slots)
            out.append({"season": int(season), "week": int(week), "manager_key": key,
                        "proj_points": round(sum(r["projected_points"] for r in rows), 2), "coverage": coverage})
    return pd.DataFrame(out, columns=cols)


def bracket_pairs(seeds: list[int]) -> list[tuple[int, int]] | None:
    """First-round pairs in bracket order for a power-of-two field (1 v N, then the pair whose
    winner meets it, ...): 8 teams -> (1,8), (4,5), (2,7), (3,6)."""
    n = len(seeds)
    if n < 2 or n & (n - 1):
        return None
    order = [1]
    while len(order) < n:
        m = len(order) * 2
        order = [x for s in order for x in (s, m + 1 - s)]
    return [(order[i], order[i + 1]) for i in range(0, n, 2)]


def simulate(pairs: list[tuple[int, int]], mu: list[dict], sd: dict, trials: int = TRIALS, seed: int = SEED,
             played: list[set] | None = None) -> dict:
    """mu[r][seed] = expected score in round r. Returns seed -> share of brackets reaching each
    later round and winning the title: {"r1": ..., ..., "title": ...}. played[r], when given, is the
    set of seeds that won round r: those rounds are not simulated, their real winners go through."""
    rng = np.random.default_rng(seed)
    seeds = sorted(sd)
    idx = {s: i for i, s in enumerate(seeds)}
    alive = [(np.full(trials, a), np.full(trials, b)) for a, b in pairs]
    reached = {s: [] for s in seeds}
    for r in range(int(log2(len(pairs) * 2))):
        draws = np.stack([rng.normal(mu[min(r, len(mu) - 1)][s], sd[s], trials) for s in seeds])
        cols = np.arange(trials)
        winners = []
        fixed = played[r] if played and r < len(played) else None
        for a, b in alive:
            if fixed is not None:
                winners.append(np.where(np.isin(a, list(fixed)), a, b))
                continue
            sa, sb = draws[np.vectorize(idx.get)(a), cols], draws[np.vectorize(idx.get)(b), cols]
            winners.append(np.where(sa >= sb, a, b))
        for s in seeds:
            reached[s].append(float(sum(np.mean(w == s) for w in winners)))
        alive = [(winners[i], winners[i + 1]) for i in range(0, len(winners) - 1, 2)]
    return reached


def played_rounds(po: pd.DataFrame, season: int, rweeks: list[int], pairs: list[tuple[int, int]],
                  seed_of: dict[str, int]) -> list[set]:
    """The seeds that won each finished round of the season, in order, stopping at the first round
    not finished (a round is finished when all its games are in the games table)."""
    out, size = [], len(pairs) * 2
    for r, wk in enumerate(rweeks):
        g = po[(po["season"] == season) & (po["week"] == wk)]
        if len(g) != size // 2 ** (r + 1):
            break
        won = set()
        for x in g.itertuples():
            a, b = seed_of.get(x.team_a_key), seed_of.get(x.team_b_key)
            if a is None or b is None:
                return out
            won.add(a if x.team_a_points >= x.team_b_points else b)
        out.append(won)
    return out


def round_pairs(pairs: list[tuple[int, int]], played: list[set]) -> list[tuple[int, int]]:
    """The pairs meeting in the first round not yet played, from the bracket and its winners so far."""
    cur = list(pairs)
    for won in played:
        w = [a if a in won else b for a, b in cur]
        cur = [tuple(sorted((w[i], w[i + 1]))) for i in range(0, len(w) - 1, 2)]
    return cur


def analyze_playoff_preview(tables: dict, results: dict, exclude: set = frozenset(),
                            excluded_games: set = frozenset(), overrides: list[dict] | None = None,
                            remembered: dict | None = None) -> dict[str, pd.DataFrame]:
    ms, games = results.get("manager_seasons"), results.get("games")
    empty = {"playoff_profiles": pd.DataFrame(columns=PROFILE_COLUMNS),
             "playoff_comps": pd.DataFrame(columns=COMP_COLUMNS),
             "playoff_pairs": pd.DataFrame(columns=PAIR_COLUMNS)}
    if ms is None or games is None or not len(ms) or "lineups" not in tables:
        return empty
    se = tables["seasons"].set_index("season")
    reg = regular_games(tables, set(excluded_games))
    if not len(reg):
        return empty
    T = _team_features(reg)
    roster, tops = _roster_features(tables, reg)
    if not len(roster):
        return empty
    T = T.merge(roster, on=["season", "manager_key"]).merge(tops, on=["season", "manager_key"], how="left")
    for c in ["ppg", "papg", "sd", "ceiling", "floor", "share_QB", "share_RB", "share_WR", "share_TE",
              "drafted_share", "star_share", "luck_w", "trend"]:
        T[c + "_z"] = T.groupby("season")[c].transform(_z)
    T = T.merge(ms[["season", "manager_key", "team_name", "playoff_seed", "made_playoffs", "final_rank",
                    "champion", "is_live", "hidden"]], on=["season", "manager_key"], how="left")
    T["hidden"] = T["hidden"].fillna(False).astype(bool) | T["manager_key"].isin(exclude)
    T = T.reset_index(drop=True)
    X = T[list(FEATURES)].fillna(0.0)
    X = ((X - X.mean()) / X.std(ddof=0).replace(0, 1.0)).fillna(0.0)
    w = np.array(list(FEATURES.values()))
    po = games[games["is_playoff"].astype(bool)]
    outcomes = _outcomes(ms, po)
    reached = deep_runs(po)
    ptw = playoff_week_totals(tables, overrides, remembered)
    proj_all = tables.get("projections")
    applied = apply_overrides(proj_all[proj_all["week"] > proj_all["season"].map(se["regular_season_periods"])], overrides or [],
                              remembered)[1] \
        if proj_all is not None and len(proj_all) else []

    profiles, comps, pairs_out = [], [], []
    for season in sorted(T["season"].unique()):
        season = int(season)
        if season not in se.index:
            continue
        cut = se.loc[season, "playoff_team_count"]
        made = T["made_playoffs"].fillna(False).astype(bool)
        live = T["is_live"].fillna(False).astype(bool)
        in_field = made | (live & pd.notna(cut) & (T["playoff_seed"] <= (cut if pd.notna(cut) else 0)))
        field = T[(T["season"] == season) & T["playoff_seed"].notna() & in_field]
        if not len(field):
            continue
        reg_weeks = int(se.loc[season, "regular_season_periods"])
        if reg[reg["season"] == season]["week"].max() < reg_weeks:          # regular season not over
            continue
        pool = T.index[T["season"] < season]
        if not len(pool):
            continue
        Xp = X.loc[pool].values
        pd_all = np.concatenate([np.sqrt((((Xp[i + 1:] - Xp[i]) ** 2) * w).sum(axis=1) / w.sum())
                                 for i in range(len(Xp) - 1)]) if len(Xp) > 1 else np.array([1.0])
        med = float(np.median(pd_all)) or 1.0
        lv = reg[reg["season"] == season]
        avg = lv.groupby("week")["points"].mean()
        rank = T.loc[T["season"] == season, "ppg"].rank(ascending=False, method="min")
        field = field.sort_values("playoff_seed")
        seeds = [int(s) for s in field["playoff_seed"]]
        bp = bracket_pairs(seeds) if seeds == list(range(1, len(seeds) + 1)) else None
        # projections per round week
        final = se.loc[season, "final_scoring_period"]
        rweeks = list(range(reg_weeks + 1, int(final) + 1)) if pd.notna(final) else []
        if bp and rweeks:
            n_rounds = int(log2(len(seeds)))
            step = max(1, len(rweeks) // n_rounds)
            rweeks = [rweeks[min(i * step, len(rweeks) - 1)] for i in range(n_rounds)]
        by_seed = {int(r.playoff_seed): r for r in field.itertuples()}
        mu, src = [], {}
        for wk in rweeks:
            got = ptw[(ptw["season"] == season) & (ptw["week"] == wk) & (ptw["coverage"] >= MIN_PROJECTED_SHARE)]
            got = dict(zip(got["manager_key"], got["proj_points"]))
            have = all(r.manager_key in got for r in by_seed.values())
            src[str(wk)] = "projection" if have else "season"
            mu.append({s: float(got[r.manager_key]) if have else float(r.ppg) for s, r in by_seed.items()})
        sd = {s: max(float(r.sd), 1.0) for s, r in by_seed.items()}
        live_season = bool(field["is_live"].fillna(False).astype(bool).any())
        played = played_rounds(po, season, rweeks, bp, {r.manager_key: s for s, r in by_seed.items()}) \
            if bp and live_season else []
        odds = simulate(bp, mu, sd, played=played) if bp and mu else {}
        now = round_pairs(bp, played) if bp else []        # the pairs meeting in the round being played
        now_r = min(len(played), len(mu) - 1) if mu else 0

        pools = {"all": pool}
        for name in ("semis", "final"):
            pools[name] = pd.Index([j for j in pool if (int(T.loc[j, "season"]), T.loc[j, "manager_key"]) in reached[name]])
        for i, r in field.iterrows():
            seed = int(r.playoff_seed)
            d_all = np.sqrt((((X.loc[pool] - X.loc[i]) ** 2) * w).sum(axis=1) / w.sum())
            d_all = d_all * np.where(T.loc[pool, "top_pos"].values == r.top_pos, SAME_TOP_POS, 1.0)
            pool_rates = {}
            for pname, pidx in pools.items():
                d = d_all.loc[pidx]
                order = d.sort_values().index
                near = [outcomes.get((int(T.loc[j, "season"]), T.loc[j, "manager_key"])) for j in order[:N_NEAR]]
                near = [o for o in near if o]
                if pname == "all":
                    all_near = near
                else:
                    pool_rates[pname] = {"n": len(near), "size": len(pidx), "final": sum(x["label"] in ("Lost final", "Won title") for x in near),
                                         "titles": sum(x["title"] for x in near)}
                shown = 0
                for j in order:
                    c = T.loc[j]
                    if bool(c["hidden"]):
                        continue
                    shown += 1
                    xi, xj = X.loc[i], X.loc[j]
                    sc = {f: FEATURES[f] * min(abs(xi[f]), abs(xj[f])) - 0.5 * abs(xi[f] - xj[f])
                          for f in FEATURES if np.sign(xi[f]) == np.sign(xj[f]) and min(abs(xi[f]), abs(xj[f])) >= REASON_MIN}
                    reasons = [[f, "high" if xi[f] > 0 else "low"] for f, v in sorted(sc.items(), key=lambda kv: -kv[1]) if v > 0][:2]
                    if c["top_pos"] == r.top_pos:
                        reasons.append(["top_pos", r.top_pos])
                    o = outcomes.get((int(c["season"]), c["manager_key"])) or {"label": "", "deep": False}
                    comps.append({"season": season, "manager_key": r.manager_key, "rank": shown,
                                  "comp_season": int(c["season"]), "comp_manager_key": c["manager_key"],
                                  "comp_team": c["team_name"], "comp_seed": int(c["playoff_seed"]) if pd.notna(c["playoff_seed"]) else None,
                                  "comp_record": f"{int(c['wins'])}-{int(c['losses'])}" + (f"-{int(c['ties'])}" if c["ties"] else ""),
                                  "comp_ppg": round(float(c["ppg"]), 1),
                                  "similarity": int(np.clip(round(100 * (1 - d[j] / (2 * med))), 0, 100)),
                                  "outcome": o["label"], "deep": bool(o["deep"]), "reasons": _j(reasons),
                                  "features": _j({f: round(float(xj[f]), 2) for f in FEATURES}), "pool": pname})
                    if shown == N_COMPS:
                        break
            g = lv[lv["manager_key"] == r.manager_key].sort_values("week")
            o = odds.get(seed)
            profiles.append({
                "season": season, "manager_key": r.manager_key, "seed": seed, "hidden": bool(r.hidden),
                "team_name": r.team_name, "wins": int(r.wins), "losses": int(r.losses), "ties": int(r.ties),
                "games": int(r.games), "ppg": round(float(r.ppg), 2), "papg": round(float(r.papg), 2),
                "ppg_rank": int(rank[i]), "last3": round(float(r.last3), 2), "ceiling": round(float(r.ceiling), 2),
                "floor": round(float(r.floor), 2), "sd": round(float(r.sd), 2), "luck_w": round(float(r.luck_w), 2),
                "all_play_w": int(round(r.all_play_w)), "all_play_l": int(round(r.all_play_l)),
                "star_share": round(float(r.star_share), 4), "drafted_share": round(float(r.drafted_share), 4),
                "top_pos": r.top_pos, "shares": _j({p: round(float(r["share_" + p]), 4) for p in POSITIONS}),
                "top_players": _j(r.top_players if isinstance(r.top_players, list) else []),
                "path": _j({"weeks": [int(x) for x in g["week"]], "points": [round(float(x), 2) for x in g["points"]],
                            "league_avg": [round(float(avg[x]), 2) for x in g["week"]]}),
                "resume": _j(_resume(r.manager_key, season, ms, po, reg)),
                "features": _j({f: round(float(X.loc[i, f]), 2) for f in FEATURES}),
                "comp_rate": _j({"n": len(all_near), "made": sum(x["made"] for x in all_near),
                                 "deep": sum(x["deep"] for x in all_near), "titles": sum(x["title"] for x in all_near)}),
                "odds_semis": round(o[-3], 4) if o and len(o) >= 3 else None,
                "odds_final": round(o[-2], 4) if o and len(o) >= 2 else None,
                "odds_title": round(o[-1], 4) if o else None,
                "proj": _j({str(wk): round(m[seed], 2) for wk, m in zip(rweeks, mu)}),
                "odds_source": _j(src),
                "adjustments": _j([{k: a[k] for k in ("week", "player_id", "name", "points", "note")}
                                   for a in applied if a["season"] == season and a["manager_key"] == r.manager_key]),
                "pool_rates": _j(pool_rates)})

        # every pair in the field: head to head, first-round seed history, first-round win probability
        size = len(seeds)
        hist_seasons = [s for s in se.index if s < season and s in set(po["season"]) and
                        int(ms[(ms["season"] == s)]["made_playoffs"].fillna(False).astype(bool).sum()) == size]
        r1 = {s: po[(po["season"] == s) & (po["week"] == po[po["season"] == s]["week"].min())] for s in hist_seasons}
        seeds_of = ms.set_index(["season", "manager_key"])["playoff_seed"]
        recs = list(by_seed.items())
        for ai in range(len(recs)):
            for bi in range(ai + 1, len(recs)):
                (sa, a), (sb, b) = recs[ai], recs[bi]
                gm = games[(games["season"] <= season) & (((games["team_a_key"] == a.manager_key) & (games["team_b_key"] == b.manager_key))
                                                         | ((games["team_a_key"] == b.manager_key) & (games["team_b_key"] == a.manager_key)))]
                gm = gm[~((gm["season"] == season) & gm["is_playoff"].astype(bool))]
                meets, aw, bw = [], 0, 0
                for x in gm.sort_values(["season", "week"]).itertuples():
                    ap, bpts = (x.team_a_points, x.team_b_points) if x.team_a_key == a.manager_key else (x.team_b_points, x.team_a_points)
                    aw += ap > bpts
                    bw += bpts > ap
                    meets.append({"season": int(x.season), "week": int(x.week), "label": x.week_label,
                                  "playoff": bool(x.is_playoff), "a": round(float(ap), 2), "b": round(float(bpts), 2)})
                rows = []
                for s, g1 in r1.items():
                    for x in g1.itertuples():
                        ka, kb = seeds_of.get((s, x.team_a_key)), seeds_of.get((s, x.team_b_key))
                        if {ka, kb} == {sa, sb}:
                            hp, lp = (x.team_a_points, x.team_b_points) if ka == sa else (x.team_b_points, x.team_a_points)
                            rows.append({"season": int(s), "higher": round(float(hp), 2), "lower": round(float(lp), 2)})
                wp = None
                if bp and (sa, sb) in now and mu:
                    z = (mu[now_r][sa] - mu[now_r][sb]) / sqrt(sd[sa] ** 2 + sd[sb] ** 2)
                    wp = round(0.5 * (1 + erf(z / sqrt(2))), 4)
                pairs_out.append({"season": season, "higher_key": a.manager_key, "lower_key": b.manager_key,
                                  "higher_seed": sa, "lower_seed": sb, "higher_wins": int(aw), "lower_wins": int(bw),
                                  "meetings": _j(meets),
                                  "seed_history": _j({"since": min(r1) if r1 else None, "games": rows}),
                                  "win_prob": wp})
    return {"playoff_profiles": pd.DataFrame(profiles, columns=PROFILE_COLUMNS),
            "playoff_comps": pd.DataFrame(comps, columns=COMP_COLUMNS),
            "playoff_pairs": pd.DataFrame(pairs_out, columns=PAIR_COLUMNS)}
