"""Playoff preview analytics (engine/analytics/playoff_preview.py), the playoff-week projection rows
(normalize), the schedule season once the regular season is over, and the preview model's computed
side (publish/pages/rankings.preview_analysis)."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from engine.analytics import playoff_preview as PP
from engine.normalize.espn import playoff_projection_rows
from engine.publish.pages.rankings import preview_analysis, preview_results
from engine.publish.pages.schedule import schedule_season


def test_bracket_pairs_follow_standard_seeding():
    assert PP.bracket_pairs(list(range(1, 9))) == [(1, 8), (4, 5), (2, 7), (3, 6)]
    assert PP.bracket_pairs([1, 2, 3, 4]) == [(1, 4), (2, 3)]
    assert PP.bracket_pairs([1, 2]) == [(1, 2)]
    assert PP.bracket_pairs(list(range(1, 7))) is None          # six teams: byes, no odds
    assert PP.bracket_pairs(list(range(1, 10))) is None


def test_simulate_uses_each_rounds_own_numbers():
    pairs = [(1, 4), (2, 3)]
    sd = {s: 10.0 for s in (1, 2, 3, 4)}
    even = [{s: 100.0 for s in sd}, {s: 100.0 for s in sd}]
    odds = PP.simulate(pairs, even, sd, trials=20_000)
    assert abs(sum(o[-1] for o in odds.values()) - 1.0) < 1e-9
    assert all(abs(o[-1] - 0.25) < 0.02 for o in odds.values())
    # seed 4 projects far higher in the final only: first round unchanged, title odds up
    later = [even[0], {**even[1], 4: 160.0}]
    odds2 = PP.simulate(pairs, later, sd, trials=20_000)
    assert abs(odds2[4][0] - odds[4][0]) < 0.02
    assert odds2[4][-1] > odds[4][-1] + 0.15


def _league(seasons=(2024, 2025, 2026), teams=8, weeks=6):
    """A small league: `teams` managers, `weeks` regular-season weeks, a 4-team bracket."""
    rng = np.random.default_rng(1)
    keys = [f"m_{i:012x}" for i in range(1, teams + 1)]
    mx, lu, ms, games = [], [], [], []
    for season in seasons:
        strength = {k: 90 + 5 * i + rng.normal(0, 3) for i, k in enumerate(keys)}
        wins = {k: 0 for k in keys}
        pts = {k: [] for k in keys}
        for week in range(1, weeks + 1):
            order = list(rng.permutation(keys))
            for a, b in zip(order[::2], order[1::2]):
                pa, pb = strength[a] + rng.normal(0, 15), strength[b] + rng.normal(0, 15)
                for k, p, o, opp in ((a, pa, pb, b), (b, pb, pa, a)):
                    mx.append({"season": season, "week": week, "manager_key": k, "opponent_manager_key": opp,
                               "points": round(p, 2), "opponent_points": round(o, 2), "result": "W" if p > o else "L",
                               "is_playoff_week": False, "is_bye": False})
                    for pos, share in (("QB", 0.2), ("RB", 0.4), ("WR", 0.4)):
                        lu.append({"season": season, "week": week, "team_id": keys.index(k) + 1, "manager_key": k, "player_id": hash((k, pos)) % 10_000,
                                   "player_name": f"{k[-2:]} {pos}", "position": pos, "slot": pos, "started": True,
                                   "points": round(p * share, 2)})
                    wins[k] += p > o
                    pts[k].append(p)
                games.append({"season": season, "week": week, "week_label": f"Week {week}", "is_playoff": False,
                              "team_a_key": a, "team_b_key": b, "team_a_points": pa, "team_b_points": pb,
                              "team_a_result": "W" if pa > pb else "L", "team_b_result": "L" if pa > pb else "W",
                              "game_id": len(games)})
        ranked = sorted(keys, key=lambda k: (-wins[k], -np.mean(pts[k])))
        live = season == max(seasons)
        for i, k in enumerate(ranked):
            ms.append({"season": season, "manager_key": k, "team_name": f"Team {k[-2:]}", "playoff_seed": i + 1,
                       "made_playoffs": None if live else i < 4, "final_rank": None if live else i + 1,
                       "champion": None if live else i == 0, "is_live": live, "hidden": False})
        if not live:      # seeds 1 and 2 win the semis, 1 wins the final
            for w, (a, b) in ((weeks + 1, (ranked[0], ranked[3])), (weeks + 1, (ranked[1], ranked[2])),
                              (weeks + 2, (ranked[0], ranked[1]))):
                games.append({"season": season, "week": w, "week_label": f"Playoff Round {w - weeks}", "is_playoff": True,
                              "team_a_key": a, "team_b_key": b, "team_a_points": 120.0, "team_b_points": 100.0,
                              "team_a_result": "W", "team_b_result": "L", "game_id": len(games)})
    seasons_t = pd.DataFrame([{"season": s, "regular_season_periods": weeks, "final_scoring_period": weeks + 2,
                               "playoff_team_count": 4, "is_active": s == max(seasons)} for s in seasons])
    tables = {"matchups": pd.DataFrame(mx), "lineups": pd.DataFrame(lu), "seasons": seasons_t,
              "draft_picks": pd.DataFrame(columns=["season", "manager_key", "player_id"])}
    results = {"manager_seasons": pd.DataFrame(ms), "games": pd.DataFrame(games)}
    return tables, results, keys


def test_analyze_covers_finished_and_live_seasons_point_in_time():
    tables, results, keys = _league()
    out = PP.analyze_playoff_preview(tables, results)
    prof, comps, pairs = out["playoff_profiles"], out["playoff_comps"], out["playoff_pairs"]
    assert sorted(prof["season"].unique()) == [2025, 2026]            # 2024 has nothing earlier to compare with
    live = prof[prof["season"] == 2026]
    assert list(live["seed"].sort_values()) == [1, 2, 3, 4]
    assert abs(live["odds_title"].sum() - 1.0) < 1e-6
    assert all(json.loads(s) == {"7": "season", "8": "season"} for s in live["odds_source"])
    # comps come from earlier seasons only, three each, outcomes named by round
    c = comps[(comps["season"] == 2026) & (comps["pool"] == "all")]
    assert (c["comp_season"] < 2026).all() and c.groupby("manager_key").size().eq(3).all()
    assert set(c["outcome"]) <= {"Won title", "Lost final", "Lost semis", "Missed playoffs"}
    c25 = comps[(comps["season"] == 2025) & (comps["pool"] == "all")]
    assert (c25["comp_season"] == 2024).all()
    # the 2025 playoff record counts only games before 2025
    top25 = prof[(prof["season"] == 2025)].sort_values("seed").iloc[0]
    assert json.loads(top25["resume"])["w"] in (0, 1, 2)
    p = pairs[(pairs["season"] == 2026) & (pairs["higher_seed"] == 1) & (pairs["lower_seed"] == 4)].iloc[0]
    assert 0 < p["win_prob"] < 1
    assert p["higher_wins"] + p["lower_wins"] == len(json.loads(p["meetings"]))


def test_later_rounds_compare_against_teams_that_got_as_far():
    tables, results, keys = _league()
    out = PP.analyze_playoff_preview(tables, results)
    comps, prof = out["playoff_comps"], out["playoff_profiles"]
    semis, final = PP.deep_runs(results["games"][results["games"]["is_playoff"].astype(bool)]).values()
    for pool, reached in (("semis", semis), ("final", final)):
        c = comps[(comps["season"] == 2026) & (comps["pool"] == pool)]
        assert len(c) and all((int(s), k) in reached for s, k in zip(c["comp_season"], c["comp_manager_key"]))
    assert set(comps[comps["pool"] == "final"]["outcome"]) <= {"Won title", "Lost final"}
    rates = json.loads(prof[prof["season"] == 2026].iloc[0]["pool_rates"])
    assert set(rates) == {"semis", "final"} and rates["final"]["n"] <= rates["final"]["size"]
    assert rates["final"]["final"] == rates["final"]["n"]          # every finalist reached the final


def test_projections_drive_the_round_when_every_team_has_one():
    tables, results, keys = _league()
    live = results["manager_seasons"][results["manager_seasons"]["season"] == 2026]
    rows = []
    for week in (7, 8):
        for k in live["manager_key"]:
            for pos in ("QB", "RB", "WR"):
                rows.append({"season": 2026, "week": week, "source": "roster", "team_id": 1, "manager_key": k,
                             "player_id": hash((k, pos)) % 10_000, "player_name": pos, "position": pos, "slot": pos,
                             "projected_points": 40.0})
    tables["projections"] = pd.DataFrame(rows)
    tables["lineups"] = tables["lineups"]
    out = PP.analyze_playoff_preview(tables, results)
    prof = out["playoff_profiles"]
    live = prof[prof["season"] == 2026]
    assert all(json.loads(s) == {"7": "projection", "8": "projection"} for s in live["odds_source"])
    assert all(json.loads(p) == {"7": 120.0, "8": 120.0} for p in live["proj"])


def test_playoff_week_rosters_normalize_to_projection_rows():
    player = {"id": 7, "fullName": "A Player", "defaultPositionId": 2, "proTeamId": 3,
              "stats": [{"statSourceId": 1, "scoringPeriodId": 16, "seasonId": 2026, "appliedTotal": 14.5}]}
    rosters = {"teams": [{"id": 4, "roster": {"entries": [{"playerId": 7, "lineupSlotId": 2,
                                                            "playerPoolEntry": {"player": player}}]}}]}
    rows = playoff_projection_rows(2026, 16, rosters, {"players": []})
    assert len(rows) == 1 and rows[0]["team_id"] == 4 and rows[0]["projected_points"] == 14.5
    assert rows[0]["source"] == "roster" and rows[0]["week"] == 16


def test_schedule_season_after_the_regular_season():
    seasons = pd.DataFrame([{"season": 2025, "is_active": False}, {"season": 2026, "is_active": True}])
    matchups = pd.DataFrame([{"season": 2026, "week": 1}])
    assert schedule_season({"future_matchups": pd.DataFrame(columns=["season"]), "seasons": seasons,
                            "matchups": matchups}) == 2026
    assert schedule_season({"future_matchups": pd.DataFrame([{"season": 2026}])}) == 2026
    assert schedule_season({"future_matchups": pd.DataFrame(columns=["season"])}) is None


def test_preview_model_gets_the_computed_side():
    tables, results, keys = _league()
    analysis = {**results, **PP.analyze_playoff_preview(tables, results)}
    prof = analysis["playoff_profiles"]
    s1, s4 = (prof[(prof["season"] == 2026) & (prof["seed"] == n)]["manager_key"].iloc[0] for n in (1, 4))
    matchups = [{"higher_seed": {"manager_key": s1}, "lower_seed": {"manager_key": s4}},
                {"higher_seed": {"manager_key": s4}, "lower_seed": {"manager_key": s1}}]     # written the other way round
    out = preview_analysis(2026, matchups, analysis)
    assert len(out["teams"]) == 4 and out["trials"] == PP.TRIALS
    a, b = out["matchups"]
    assert abs(a["win_prob"] + b["win_prob"] - 1.0) < 1e-9 and a["higher_wins"] == b["lower_wins"]
    assert all(len(t["comps"]) == 3 for t in out["teams"])
    assert preview_analysis(2019, matchups, analysis) is None
    rounds = preview_results(2025, analysis["games"])
    assert [len(r["games"]) for r in rounds] == [2, 1]


def test_projection_override_takes_a_player_out_of_the_lineup():
    tables, results, keys = _league()
    live = results["manager_seasons"][results["manager_seasons"]["season"] == 2026]
    k0 = live.sort_values("playoff_seed")["manager_key"].iloc[0]
    rows = []
    for week in (7, 8):
        for k in live["manager_key"]:
            for pos in ("QB", "RB", "WR"):
                rows.append({"season": 2026, "week": week, "source": "roster", "team_id": 1, "manager_key": k,
                             "player_id": hash((k, pos)) % 10_000, "player_name": pos, "position": pos, "slot": pos,
                             "projected_points": 40.0})
    tables["projections"] = pd.DataFrame(rows)
    rb = hash((k0, "RB")) % 10_000
    ov = [{"player_id": rb, "season": 2026, "from_week": 8, "to_week": None, "points": 0.0, "name": "Some Back", "note": "retired"}]
    prof = PP.analyze_playoff_preview(tables, results, overrides=ov)["playoff_profiles"]
    me = prof[(prof["season"] == 2026) & (prof["manager_key"] == k0)].iloc[0]
    assert json.loads(me["proj"]) == {"7": 120.0, "8": 80.0}        # week 7 untouched, week 8 without him
    assert [a["week"] for a in json.loads(me["adjustments"])] == [8]
    other = prof[(prof["season"] == 2026) & (prof["manager_key"] != k0)]
    assert all(json.loads(a) == [] for a in other["adjustments"])


def test_projection_overrides_config():
    from engine.config import projection_overrides
    cfg = {"analysis": {"projection_overrides": [{"player_id": 4596448, "name": "Bucky Irving", "season": 2026,
                                                  "from_week": 15, "points": 0, "note": "retired"}]}}
    assert projection_overrides(cfg) == [{"player_id": 4596448, "season": 2026, "from_week": 15, "to_week": None,
                                          "points": 0.0, "same_as_week": None, "name": "Bucky Irving", "note": "retired"}]
    assert projection_overrides({}) == []


def test_projection_override_can_copy_another_weeks_projection():
    proj = pd.DataFrame([{"season": 2026, "week": w, "source": "roster", "manager_key": "m_000000000001",
                          "player_id": 9, "projected_points": p} for w, p in ((15, 14.0), (16, 3.0), (17, 2.5))])
    ov = [{"player_id": 9, "season": 2026, "from_week": 16, "to_week": 17, "points": None, "same_as_week": 15,
           "name": "Backup", "note": "starting now"}]
    out, applied = PP.apply_overrides(proj, ov)
    assert out.set_index("week")["projected_points"].to_dict() == {15: 14.0, 16: 14.0, 17: 14.0}
    assert [(a["week"], a["points"]) for a in applied] == [(16, 14.0), (17, 14.0)]


def test_simulate_fixes_rounds_already_played():
    pairs = [(1, 4), (2, 3)]
    sd = {s: 10.0 for s in (1, 2, 3, 4)}
    even = [{s: 100.0 for s in sd}, {s: 100.0 for s in sd}]
    odds = PP.simulate(pairs, even, sd, trials=20_000, played=[{4, 2}])     # the 4 and 2 seeds won round one
    assert odds[1][-1] == 0.0 and odds[3][-1] == 0.0 and odds[4][0] == 1.0
    assert abs(odds[4][-1] - 0.5) < 0.02 and abs(odds[2][-1] - 0.5) < 0.02
    assert PP.round_pairs(pairs, [{4, 2}]) == [(2, 4)]
    assert PP.round_pairs(pairs, []) == pairs


def test_live_season_odds_start_from_the_round_being_played():
    tables, results, keys = _league()
    ms = results["manager_seasons"]
    live = ms[ms["season"] == 2026].sort_values("playoff_seed")
    s = {int(r.playoff_seed): r.manager_key for r in live.itertuples()}
    extra = [{"season": 2026, "week": 7, "week_label": "Playoff Round 1", "is_playoff": True, "team_a_key": s[1],
              "team_b_key": s[4], "team_a_points": 90.0, "team_b_points": 110.0, "team_a_result": "L", "team_b_result": "W",
              "game_id": 900},
             {"season": 2026, "week": 7, "week_label": "Playoff Round 1", "is_playoff": True, "team_a_key": s[2],
              "team_b_key": s[3], "team_a_points": 120.0, "team_b_points": 100.0, "team_a_result": "W", "team_b_result": "L",
              "game_id": 901}]
    results["games"] = pd.concat([results["games"], pd.DataFrame(extra)], ignore_index=True)
    out = PP.analyze_playoff_preview(tables, results)
    prof = out["playoff_profiles"].set_index(["season", "seed"])
    assert prof.loc[(2026, 1), "odds_title"] == 0.0 and prof.loc[(2026, 3), "odds_title"] == 0.0
    assert prof.loc[(2026, 4), "odds_final"] == 1.0 and prof.loc[(2026, 2), "odds_final"] == 1.0
    assert abs(prof.loc[(2026, 2), "odds_title"] + prof.loc[(2026, 4), "odds_title"] - 1.0) < 1e-6
    pairs = out["playoff_pairs"]
    p = pairs[pairs["season"] == 2026].set_index(["higher_seed", "lower_seed"])
    assert pd.notna(p.loc[(2, 4), "win_prob"]) and pd.isna(p.loc[(1, 4), "win_prob"])   # the final's pair now
    # a finished season keeps the odds from before its bracket
    f = prof.loc[2025]
    assert 0 < f.loc[1, "odds_title"] < 1


def test_frozen_preview_is_read_back_unchanged():
    from engine.publish.pages.rankings import freeze_tables, frozen_analysis
    from engine.publish import rankings as R
    tables, results, keys = _league()
    analysis = {**results, **PP.analyze_playoff_preview(tables, results)}
    prof = analysis["playoff_profiles"]
    s1, s4 = (prof[(prof["season"] == 2026) & (prof["seed"] == n)]["manager_key"].iloc[0] for n in (1, 4))
    matchups = [{"higher_seed": {"manager_key": s1}, "lower_seed": {"manager_key": s4}}]
    snap = json.loads(json.dumps({"tables": freeze_tables(analysis, 2026)}))        # through a file
    assert preview_analysis(2026, matchups, frozen_analysis(snap)) == preview_analysis(2026, matchups, analysis)
    assert freeze_tables(analysis, 2019) is None
    assert preview_analysis(2026, matchups, analysis, from_week=8)["round_weeks"] == [8]
    assert R.round_slug("Quarterfinals") == "quarterfinals" and R.round_slug("The Round of 15") == "round_of_15"


def test_freeze_writes_the_round_about_to_be_played_once(tmp_path):
    from types import SimpleNamespace
    from engine.publish.pages.rankings import freeze_preview
    tables, results, keys = _league()
    analysis = {**results, **PP.analyze_playoff_preview(tables, results)}
    (tmp_path / "editorial" / "rankings").mkdir(parents=True)
    cfg = {"seasons": [{"season": 2026, "live": True, "last_completed_week": 6, "regular_season_weeks": 6,
                        "rounds": {"7": "Semifinals", "8": "Championship"}}]}
    ctx = SimpleNamespace(config=cfg, analysis=analysis, league_dir=tmp_path)
    written, what = freeze_preview(ctx)
    assert what == "froze 2026 Semifinals" and written[0].endswith("2026_playoff_semifinals.json")
    snap = json.loads((tmp_path / "snapshots" / "rankings" / "2026_playoff_semifinals.json").read_text())
    assert snap["week"] == 7 and len(snap["tables"]["playoff_profiles"]) == 4
    assert freeze_preview(ctx)[1] == "2026 Semifinals is already frozen"
    assert freeze_preview(ctx, force=True)[1] == "froze 2026 Semifinals"
    assert freeze_preview(ctx, 2026, "Championship")[0][0].endswith("2026_playoff_championship.json")
    cfg["seasons"][0]["last_completed_week"] = 5
    assert freeze_preview(ctx)[1] == "2026 week 6 is not a playoff round"


def test_same_as_week_keeps_the_frozen_value_once_its_week_is_played(tmp_path):
    from engine.publish import rankings as R
    rows = [{"season": 2026, "week": 17, "source": "roster", "manager_key": "m_aaaaaaaaaaaa", "player_id": 7,
             "projected_points": 3.0}]
    o = [{"player_id": 7, "season": 2026, "from_week": 16, "to_week": 17, "points": None, "same_as_week": 16,
          "name": "Back", "note": "role"}]
    proj, applied = PP.apply_overrides(pd.DataFrame(rows), o)                 # week 16 gone, nothing remembered
    assert proj["projected_points"].iloc[0] == 3.0 and applied == []
    proj, applied = PP.apply_overrides(pd.DataFrame(rows), o, {(7, 2026, 17): 11.5})
    assert proj["projected_points"].iloc[0] == 11.5 and applied[0]["week"] == 17 and applied[0]["manager_key"] == "m_aaaaaaaaaaaa"
    # with week 16 still in the pull it is copied, and week 16 itself keeps ESPN's own number
    both = pd.DataFrame(rows + [{**rows[0], "week": 16, "projected_points": 9.0}])
    proj, applied = PP.apply_overrides(both, o)
    assert sorted(proj["projected_points"]) == [9.0, 9.0] and [a["week"] for a in applied] == [17]
    # remembered values come from the frozen previews' adjustments, newest freeze winning
    snaps = tmp_path / "snapshots" / "rankings"
    snaps.mkdir(parents=True)
    for name, at, pts in (("2026_playoff_quarterfinals.json", "2026-12-17T14:00:00Z", 5.0),
                          ("2026_playoff_semifinals.json", "2026-12-24T14:07:00Z", 9.0)):
        R.write_json(snaps / name, {"frozen_at": at, "tables": {"playoff_profiles": [
            {"season": 2026, "adjustments": json.dumps([{"week": 17, "player_id": 7, "points": pts}])}]}})
    assert R.remembered_overrides(tmp_path) == {(7, 2026, 17): 9.0}
    assert R.remembered_overrides(None) == {}


def test_a_later_round_adds_comps_that_got_as_far_and_the_road_here():
    from engine.publish.pages.rankings import late_round, freeze_tables
    tables, results, keys = _league()
    ms = results["manager_seasons"]
    live = ms[ms["season"] == 2026].sort_values("playoff_seed")
    s = {int(r.playoff_seed): r.manager_key for r in live.itertuples()}
    before = {**results, **PP.analyze_playoff_preview(tables, results)}       # the first round's frozen preview
    snaps = {"2026_playoff_semifinals.json": {"tables": freeze_tables(before, 2026)}}
    extra = [{"season": 2026, "week": 7, "week_label": "Playoff Round 1", "is_playoff": True, "team_a_key": a,
              "team_b_key": b, "team_a_points": 90.0, "team_b_points": 110.0, "team_a_result": "L", "team_b_result": "W",
              "game_id": 900 + i} for i, (a, b) in enumerate(((s[1], s[4]), (s[3], s[2])))]
    results["games"] = pd.concat([results["games"], pd.DataFrame(extra)], ignore_index=True)
    analysis = {**results, **PP.analyze_playoff_preview(tables, results)}
    model = {"season": 2026, "matchups": [{"higher_seed": {"manager_key": s[2], "seed": 2},
                                           "lower_seed": {"manager_key": s[4], "seed": 4}}]}
    computed = preview_analysis(2026, model["matchups"], analysis, from_week=8)
    cfg = {"seasons": [{"season": 2026, "rounds": {"7": "Semifinals", "8": "Championship"}}]}
    late_round(model, computed, analysis, snaps, cfg, {1: {s[2]: 3, s[4]: 1}, 2: {s[2]: 2, s[4]: 4}})
    assert computed["round_index"] == 1 and computed["comps_pool"] == "final"
    by = {t["manager_key"]: t for t in computed["teams"]}
    assert all(c["outcome"] in ("Won title", "Lost final") for t in computed["teams"] for c in t["comps"])
    assert by[s[4]]["last3_weeks"][-1] == 7 and by[s[4]]["last3_live"] is not None
    assert by[s[2]]["was_title"] == before["playoff_profiles"].set_index(["season", "seed"]).loc[(2026, 2), "odds_title"]
    assert all(set(x) == {"season", "kind"} for t in computed["teams"] for x in t["shelf"])
    assert computed["matchups"][0]["seed_history"]["round"] == 1
    assert computed["road"]["ranks"][s[4]] == [1, 4] and computed["road"]["of"] == 2


def test_the_semifinal_round_lists_every_possible_final():
    from engine.publish.pages.rankings import late_round
    keys = ["m_%012d" % i for i in range(4)]
    teams = [{"manager_key": k, "seed": i + 1, "odds_final": f, "proj": {"17": p}, "sd": 25.0}
             for i, (k, f, p) in enumerate(zip(keys, (0.6, 0.7, 0.3, 0.4), (130.0, 120.0, 110.0, 100.0)))]
    computed = {"teams": teams, "matchups": [None, None], "round_weeks": [16, 17],
                "odds_source": {"15": "projection", "16": "projection", "17": "projection"}}
    model = {"season": 2026, "matchups": [
        {"higher_seed": {"manager_key": keys[0], "seed": 1}, "lower_seed": {"manager_key": keys[3], "seed": 4}},
        {"higher_seed": {"manager_key": keys[1], "seed": 2}, "lower_seed": {"manager_key": keys[2], "seed": 3}}]}
    late_round(model, computed, {}, {}, {"seasons": []}, {})
    f = computed["finals"]
    assert computed["round_index"] == 1 and len(f) == 4
    assert abs(sum(x["prob"] for x in f) - 1.0) < 1e-9          # one final is played
    top = next(x for x in f if x["a"] == keys[0] and x["b"] == keys[1])
    assert top["prob"] == 0.42 and 0.5 < top["a_win"] < 1
