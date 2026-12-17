"""The home page model (engine/publish/pages/home.py): read from the other pages' models."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from engine.publish.pages.home import home_model

A, B, C = "m_aaaaaaaaaaaa", "m_bbbbbbbbbbbb", "m_cccccccccccc"
SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "publish" / "schemas" / "home.schema.json").read_text())


def _published(live_week: int = 15) -> tuple[dict, dict]:
    pub = {
        "data/v1/index.json": {"leaderboard": [{"manager_key": k} for k in (A, B, C)]},
        "data/v1/surplus-value.json": {"career_grades": [{"manager_key": A, "avg_surplus": 0.4},
                                                         {"manager_key": B, "avg_surplus": -0.1}]},
        "data/v1/trade-value.json": {"totals": {"career": {A: 2.0, B: 5.0, C: -1.0}}},
        "data/v1/waiver-value.json": {"leaderboard": {"career": {"ALL": [
            {"manager_key": A, "z_per_week": -0.1}, {"manager_key": B, "z_per_week": -0.2},
            {"manager_key": C, "z_per_week": -0.3}]}}},
        "data/v1/lineup-efficiency.json": {"missed_wins": {"career": [{"manager": A, "n": 8}, {"manager": B, "n": 8},
                                                                       {"manager": C, "n": 20}]}},
        "data/v1/extra-analytics.json": {
            "schedule_swap": {"2024": {A: {"wins_gained": -2.0}, B: {"wins_gained": 1.0}},
                              "2025": {A: {"wins_gained": 0.0}, B: {"wins_gained": 2.0}, C: {"wins_gained": 0.5}}},
            "head_to_head": [{"manager_key": A, "opponent_key": B, "wins": 3, "losses": 1, "ties": 0}]},
        "data/v1/champions.json": {"seasons": [
            {"season": 2024, "manager_key": A, "team_name": "T", "wins": 9, "losses": 5, "ties": 0,
             "rounds": [{"label": "Championship", "week": 17, "points": 120.5, "opponent_key": B,
                         "opponent_points": 99.0, "starters": []}]},
            {"season": 2025, "manager_key": B, "team_name": None, "wins": 7, "losses": 7, "ties": 0, "rounds": []}]},
        "data/v1/weekly-rankings/index.json": {"seasons": [{"season": 2026, "weeks": [],
                                                             "previews": [{"round": "quarterfinals", "file": "2026-playoff-quarterfinals.json"}]}]},
        "data/v1/weekly-rankings/2026-playoff-quarterfinals.json": {
            "round_label": "Quarterfinals",
            "matchups": [{"higher_seed": {"manager_key": A, "seed": 1}, "lower_seed": {"manager_key": C, "seed": 4}}],
            "analysis": {"trials": 50000, "matchups": [{"win_prob": 0.6}],
                         "teams": [{"manager_key": A, "odds_title": 0.3}, {"manager_key": C, "odds_title": 0.1}]}},
        "data/v1/schedule.json": {"season": 2026, "weeks": [{"week": 3, "theme": None, "matchups": [
            {"manager_key": A, "opponent_key": B}]}]},
    }
    cfg = {"seasons": [{"season": 2026, "live": True, "last_completed_week": live_week - 1, "final_week": 17,
                        "regular_season_weeks": 14, "rounds": {"15": "Quarterfinals", "16": "Semifinals",
                                                               "17": "Championship"}}]}
    return pub, cfg


def test_skills_come_from_the_other_models():
    pub, cfg = _published()
    m = home_model(pub, cfg, set())
    by = {r["manager_key"]: r for r in m["skills"]}
    assert by[A]["draft"] == 0.4 and "draft" not in by[C]
    assert by[B]["trades"] == 5.0 and by[B]["ranks"]["trades"] == 1
    assert abs(by[A]["waivers"] - 0.1) < 1e-9 and abs(by[C]["waivers"] + 0.1) < 1e-9   # centred on the mean
    assert by[A]["ranks"]["missed_wins"] == 1 and by[B]["ranks"]["missed_wins"] == 1 and by[C]["ranks"]["missed_wins"] == 3
    assert by[A]["luck"] == 1.0 and by[A]["luck_seasons"] == 2   # minus the mean wins gained by swapping
    assert by[B]["luck"] == -1.5 and by[A]["ranks"]["luck"] == 1
    jsonschema.validate({"meta": {"schema": "home", "schema_version": 1}} | m, SCHEMA)


def test_season_skills_rank_within_each_season():
    pub, cfg = _published()
    pub["data/v1/managers/" + A + ".json"] = {"seasons": [{"season": 2024, "pf_per_game": 110.0}]}
    pub["data/v1/managers/" + B + ".json"] = {"seasons": [{"season": 2024, "pf_per_game": 120.0}]}
    pub["data/v1/surplus-value.json"]["season_grades"] = [{"season": 2024, "manager_key": A, "grade": 3.0}]
    pub["data/v1/trade-value.json"]["totals"]["2025"] = {A: 1.0, C: 2.0}
    pub["data/v1/waiver-value.json"]["leaderboard"]["2025"] = {"ALL": [{"manager_key": A, "z_per_week": -0.1},
                                                                       {"manager_key": B, "z_per_week": -0.3}]}
    pub["data/v1/lineup-efficiency.json"]["missed_wins"]["2025"] = [{"manager": A, "n": 2}, {"manager": B, "n": 1}]
    ss = home_model(pub, cfg, set())["season_skills"]
    assert list(ss) == ["2024", "2025"]
    y24 = {r["manager_key"]: r for r in ss["2024"]}
    assert y24[B]["ranks"]["scoring"] == 1 and y24[A]["ranks"]["scoring"] == 2 and y24[A]["draft"] == 3.0
    assert y24[A]["luck"] == 2.0 and y24[B]["luck"] == -1.0 and y24[A]["ranks"]["luck"] == 1
    y25 = {r["manager_key"]: r for r in ss["2025"]}
    assert y25[C]["ranks"]["trades"] == 1 and abs(y25[A]["waivers"] - 0.1) < 1e-9 and y25[B]["ranks"]["missed_wins"] == 1
    m = home_model(pub, cfg, set())
    jsonschema.validate({"meta": {"schema": "home", "schema_version": 1}} | m, SCHEMA)


def test_champions_newest_first_without_starters():
    pub, cfg = _published()
    ch = home_model(pub, cfg, set())["champions"]
    assert [c["season"] for c in ch] == [2025, 2024]
    assert ch[1]["rounds"][0] == {"label": "Championship", "week": 17, "points": 120.5, "opponent_key": B,
                                  "opponent_points": 99.0}


def test_now_in_the_playoffs_reads_the_preview():
    pub, cfg = _published(15)
    now = home_model(pub, cfg, set())["now"]
    assert now["kind"] == "playoffs" and now["label"] == "Quarterfinals" and now["preview"]
    assert now["matchups"] == [{"manager_key": A, "seed": 1, "opponent_key": C, "opponent_seed": 4, "win_prob": 0.6}]
    assert now["favorite"] == {"manager_key": A, "odds_title": 0.3}


def test_now_in_the_playoffs_without_a_preview():
    pub, cfg = _published(16)
    now = home_model(pub, cfg, set())["now"]
    assert now["kind"] == "playoffs" and now["label"] == "Semifinals" and now["matchups"] == [] and "preview" not in now


def test_now_in_the_regular_season_and_after_it():
    pub, cfg = _published(3)
    now = home_model(pub, cfg, set())["now"]
    assert now["kind"] == "week" and now["matchups"][0]["h2h"] == {"wins": 3, "losses": 1, "ties": 0}
    assert home_model(pub, cfg, {B})["now"]["matchups"] == []          # hidden managers left out
    pub, cfg = _published(18)
    assert home_model(pub, cfg, set())["now"] is None                  # season over
    cfg["seasons"][0]["live"] = False
    assert home_model(pub, cfg, set())["now"] is None


def test_nothing_without_the_leaderboard_and_partial_sources():
    assert home_model({}, {}, set()) is None
    m = home_model({"data/v1/index.json": {"leaderboard": [{"manager_key": A}]}}, {}, set())
    assert m == {"skills": [{"manager_key": A, "ranks": {}}], "season_skills": {}, "champions": None, "now": None}
