# Runbook

How to run the engine. Commands run from the repo root in the Codespace. ESPN cookies come from the `ESPN_S2` and `SWID` secrets.

## Build the site (phase 4)

```
python -m engine.cli update leagues/preach/league.yaml --verify
```

`update` runs the four steps below in order and stops at the first failure. Each can also be run alone:

| Step | Command | Writes |
|---|---|---|
| pull | `python -m engine.cli pull leagues/preach/league.yaml` | `.cache/espn/<league>/<season>/` raw ESPN data (finished seasons are kept, the live season refreshed) |
| normalize | `python -m engine.cli normalize leagues/preach/league.yaml` | `.cache/canonical/...` canonical tables |
| analyze | `python -m engine.cli analyze leagues/preach/league.yaml` | `.cache/analysis/...` analysis tables |
| build | `python -m engine.cli build leagues/preach/league.yaml --verify` | `dist/` (gitignored): the site, `config.json`, generated data, `build-manifest.json` |

`update --skip-pull` rebuilds from the cached ESPN data. `build --verify` checks the build: site files copied byte for byte, every page model file against its JSON schema, every asset path in `config.json`, every data and image path referenced by the pages, and (from PR A2 on) each page's Stage A check against its golden. League editorial files the build reads live in `leagues/<league>/editorial/` (from PR A5: `archetypes.yaml`, the draft archetype names; from B3: `champions.yaml`, the photos on the champions page, each shown below the season named in `after`); every page works without them.

To look at the build: `python -m http.server 8000 --directory dist`, then open the forwarded port.

From milestone M1 (docs/PUBLISH_PLAN.md section 8) the live site is this build, made by the deploy below; the old weekly process on the PC is retired, and the data files committed in `data/` are no longer updated (the build replaces every one it generates).

## Deploy (milestone M1)

GitHub Pages deploys from `.github/workflows/deploy.yml`:

- on every push to `main` (a weekly rankings commit, a code change);
- on a schedule: Tuesday at 5:07 am New York time, after Monday Night Football (Ethan, 2026-10-13; two schedule lines, 09:07 and 10:07 UTC, because GitHub's schedule is UTC with no daylight saving: the `gate` job runs only the one that is 5 am in New York that day), Tuesday again at 13:23 UTC as a backup in case ESPN had not finished Monday's week by 5 am, and Friday at 13:23 UTC after ESPN's stat corrections (9:23 am New York time in summer time, 8:23 in winter); GitHub can start scheduled runs some minutes late;
- from Actions → Deploy → Run workflow, any time (tick "Start the next rankings week" to start the week by hand).

The Tuesday runs also start the next weekly rankings week (see Weekly rankings below) and commit its two files to `main`. Commits made with the workflow's own token start no new run. If `main` gets branch protection that blocks direct pushes, that commit fails (a warning on the run; the deploy still happens).

Each run is one job (2026-10-15, about 3 minutes; it was about 9): every league's `engine update --verify --skip-legacy-checks` at the same time (the Stage A comparisons with the legacy goldens run in CI on every pull request instead), with the Python packages restored from a cache and the page test on the runner's own Google Chrome. In more detail, each run does `engine update --verify` with the Actions secrets, the sanity checks against the last deploy (`deploy-stats.json`: no season loses games, the live week never goes backwards, every visible manager has its files), the change report, and the page test on the build and on the assembled site. Only when all of that passes is the build published; every published file is checked against the build (with `SITE_ROOT=legacy`, byte for byte, and every committed page, style and image is in it). When anything fails, nothing is deployed: the live site keeps the last good build and the run fails, so GitHub emails you; the first failed step's log says why.

One-time setup (done at M0): repository Settings → Secrets and variables → Actions → New repository secret, `ESPN_S2` and `SWID` (the same values as the Codespaces secrets); Settings → Pages → Build and deployment → Source: GitHub Actions.

ESPN cookies expire every few months; when the pull step reports expired cookies, update both secrets (Codespaces and Actions), then Run workflow.

What the root serves (M2, 2026-10-07): the new site (`web/`) by default. The repository variable `SITE_ROOT` picks it: `web` (or unset) for the new site, with `/next/` redirecting old preview links to the same page at the root; `legacy` for the Stage A pages on engine data, with the new site back at `/next/`. To roll the live site back: Settings → Secrets and variables → Actions → Variables → New repository variable, `SITE_ROOT` = `legacy`, then Actions → Deploy → Run workflow (about 8 minutes). Delete the variable (or set it to `web`) and run it again to go forward. The share-preview tags follow the same setting.

Undo: revert the commit that caused a problem (the push redeploys), or Run workflow once a fix is in. Each run keeps its build as the `site` artifact for 30 days and page screenshots for 14.

GitHub turns scheduled runs off in a repository with no commits for 60 days; the weekly rankings commits keep it on during the season. If the schedule stops in the offseason, Actions → Deploy → Enable workflow.

### More leagues (the family league at /family/, Calvary at /calvary/)

Every league in `LEAGUES_EXTRA` (deploy.yml, `PATH=league.yaml` pairs) is built, checked, page-tested and published at `/PATH/` after the first league, with its own `deploy-stats.json` and `changes.html` there. The ESPN cookies must be able to read every league (an ESPN account's cookies read every league that account is in). Any league failing deploys nothing; the live site keeps the last good build of all of them. To add one: write `leagues/<name>/league.yaml` (league id, first season, name, `site_path`, and the managers with their hashed ids from `python tools/espn_members.py --league ID --first YEAR --last YEAR`), build it once in the Codespace (`python -m engine.cli update leagues/<name>/league.yaml --out dist-<name> --verify`), then add `PATH=leagues/<name>/league.yaml` to `LEAGUES_EXTRA`.

A league your ESPN account is not in (the Calvary league at /calvary/) is read with its owner's cookies: set `league.credentials: NAME` in its league.yaml, save the owner's cookies as the Actions secrets `ESPN_S2_NAME` and `SWID_NAME` (and as Codespaces secrets to run it in the Codespace), and add both to the `env:` of the engine update step in deploy.yml. The owner copies them from Chrome DevTools (Application, Cookies, espn.com) as text, never from a screenshot: one changed character and ESPN refuses them (the engine names non-Latin letters it finds). If the owner signs out of ESPN, the cookies stop working and the league's updates fail until new ones are saved. Members of such a league: `ESPN_S2="$ESPN_S2_NAME" SWID="$SWID_NAME" python tools/espn_members.py ...`.

### The change report

Each deploy publishes `/changes.html` (and `changes.json`), with one line per page on the run's summary page (Actions → the Deploy run). It compares every page's data (the page models in `data/v1/`, from M2 on) in the new build with the site that was live before it, so it is the release notes of that run: values changed, filled in or left blank, records only one side has, and examples. Counted apart, not as differences: numbers that differ only in rounding, games listed with their sides the other way round, and anything in the live season, which changes every week. A difference outside the live season is a stat correction, a rule change in that commit, or something to look into.

The first M1 run compared with the PC's files and listed the reasons for each page (reviewed by Ethan, 2026-10-06). To make the report locally after a build with `--verify`:

    python tools/change_report.py --dist dist --site https://ethanradecki.github.io/FantasyFootballPages --models

(`--site .` compares with the files committed in the repo instead.)

## Images

Put a league's images (logos, champion photos, rankings screenshots) in at any size: the build makes small WebP copies of every image the site shows (`images/_opt/`, `engine/publish/images.py`: logos 192 px, league logos 256 px, photos and screenshots 1600 px) and the pages use those, so a large upload never slows a page. The originals are kept and still published.

## Page test and build provenance

`python tools/smoke_pages.py` opens every page of the site in headless Chromium, six pages at a time (`--workers`; `--channel chrome` or `SMOKE_BROWSER_CHANNEL=chrome` uses an installed Google Chrome), (needs `pip install playwright` and `python -m playwright install chromium`) and fails on JavaScript errors or a blank page; `--screenshots DIR` saves one PNG per page, `-v` lists resources that did not load. CI runs it on every push. `build-manifest.json` in each build lists what the build was made from (`provenance`): two builds with the same digests write the same data.

## The new pages (Stage B preview)

The Stage B pages live in `web/` (the template: no league data; `tools/check_web.py` checks) and read `config.json` and `data/v1/`. Every build writes them to `dist/next/` with their data, and the deploy publishes them at `/next/` beside the live site, so a moved page can be compared with the live one side by side. Pages not moved yet link to the live page. Every page moved by B7 (#56); from M2 the deploy puts the new site at the root (see Deploy above).

To look at the preview locally after a build: `python -m http.server 8000 --directory dist`, then open `/next/`.

## The synthetic league (F1)

A generated test league that is not Preach, for checking the engine end to end on another league's shape (`engine/testing/synthetic.py`):

```
python tools/synthetic_league.py --cache .cache-synthetic
python -m engine.cli normalize leagues/synthetic/league.yaml --cache .cache-synthetic
python -m engine.cli analyze leagues/synthetic/league.yaml --cache .cache-synthetic
python -m engine.cli build leagues/synthetic/league.yaml --cache .cache-synthetic --out dist-synthetic --verify
```

CI runs the same steps on every push. Both folders are gitignored. After changing the generator's managers, rewrite its config with `python tools/synthetic_league.py --yaml leagues/synthetic/league.yaml`.

## Weekly rankings

Each ranked week is an editorial file (`leagues/<league>/editorial/rankings/<season>_weekNN.json`: ranks, synopses, blurbs, the matchup of the week) plus a frozen snapshot of its computed fields (`leagues/<league>/snapshots/rankings/`); the build adds record, PPG, streak and the rank fields (docs/METRICS_REFERENCE.md, Weekly Rankings).

**Every Tuesday, automatically** (from 2026 week 6): after the 5 am update the deploy runs `engine rankings start`, which works out the next week (the week after the live season's last finished week; regular season only, once the draft is done), and when that week has no snapshot yet writes the snapshot and a **draft** editorial file (`"status": "draft"`, last week's order, empty write-ups) and commits both to `main`. It does nothing when the week is already started, so the backup run and Run workflow are safe. Only leagues with an `editorial/rankings` folder write weekly rankings. The snapshot is taken Tuesday morning, before Thursday's game.

**The rankings editor** (`/pages/rankings-editor.html` on the site; not in the nav, hidden from search engines) is the normal way to write a week. It opens the week to write next (`data/v1/editor/week.json`), one card per manager with the numbers to write from (record, PPG, last game, points left on the bench, top starters, next opponent with projections and all-time record, rest-of-season projection and schedule rank), a box for the blurb in plain text with the live preview in the page's own style, the synopsis (empty = the key sentence), ranks (type or arrows), the matchup of the week, and the checks `publish` runs. **Save draft** commits the file with `[skip ci]` (no deploy: a draft is not on the site); **Publish** sets `"status": "published"` and commits it, which deploys the week in about 8 minutes. A published week can be opened and changed (**Save changes (live)** deploys). What is typed is kept in the browser until it is saved (a restore offer after a closed tab). A week not started yet has a **Start week** button (runs the deploy with "Start the next rankings week").

One-time sign-in, per device: GitHub, Settings, Developer settings, Personal access tokens, Fine-grained tokens, Generate new token: only this repository; Repository permissions **Contents: Read and write** and **Actions: Read and write**; paste it into the editor with the repository (`EthanRadecki/FantasyFootballPages`, filled in on the live site). The token stays in that browser (localStorage) and goes only to api.github.com; anyone can open the page, only a token for the repository can save. Delete the token on GitHub to lock the editor; when it expires, make a new one. (The sellable product swaps `web/assets/js/core/editorial-store.js` for its own sign-in, decision 7.16.)

**A draft is not on the site.** Write the week (the rankings editor, or by hand in the editorial file: ranks, synopses, blurbs and the matchup of the week, `"matchup_of_the_week": {"team_a": "<manager>", "team_b": "<manager>", "blurb": "..."}`), then publish it:

```
git pull
python -m engine.cli rankings publish leagues/preach/league.yaml --week 6
git add leagues/preach/editorial/rankings/2026_week06.json && git commit -m "2026 week 6 rankings" && git push
```

Blurbs can be written as plain text: `publish` formats every blurb that has no HTML tags yet with the same rules as the rankings editor (`engine/publish/blurbs.py`, the JavaScript twin `web/assets/js/core/blurbs.js`, using the build's `data/v1/editor/vocab.json`, so run `engine update` or `build` first): team names, player names, managers (full, first and last names only one manager has, aliases, nicknames from `editorial/blurbs.yaml`), QB/RB/WR/TE (also WRs, QB11), numbers, and the key sentence (the first sentence, or one marked `**like this**`; an empty synopsis takes the key sentence). The matchup of the week has a key sentence only when one is marked. `[[img:id]]` screenshot markers stay as written.

`publish` sets `"status": "published"` and refuses while the week has errors (a manager missing or twice, a shared or missing rank, a matchup of the week naming an unknown manager or the same one twice, no blurbs at all); empty blurbs, em dashes and a missing matchup of the week are warnings. `build --verify` lists each waiting draft and whether it is ready. The push deploys the week.

By hand, as before (any week, or when the automatic start did not run):

```
python -m engine.cli update leagues/preach/league.yaml --verify
python -m engine.cli rankings new leagues/preach/league.yaml --week 6
```

writes the week's snapshot (refused if one exists; `--force` regenerates it) and, when the week has no editorial file yet, the same draft. `tools/split_rankings.py` imported the PC's weekly files before M1 and is no longer needed.

### Playoff previews

One editorial file per round, `leagues/<league>/editorial/rankings/<season>_playoff_<round>.json`
(for example `2026_playoff_quarterfinals.json`): `season`, `round`, `round_label`, optional
`overview`, and `matchups` with `matchup_label`, `higher_seed` / `lower_seed` (`seed`, `team`,
`manager`), `blurb` (formatted HTML) and an optional `pick` (the team name). Everything else on the
page (bracket, stats, comps, odds, results) is computed at build time. Commit the file and push: the
push deploys it. The live season's newest preview opens first on Weekly Rankings.

**Frozen odds.** The computed side (profiles, comps, odds, win chances, projections) is frozen once
per round, just before the fantasy week starts: the Thursday 9:07 am (New York) deploy runs
`engine rankings freeze`, which writes `leagues/<league>/snapshots/rankings/<season>_playoff_<round>.json`
for the round about to be played and commits it to main (the Friday run does it if Thursday's did not).
From then on the page shows those numbers; only the round results keep updating. In the live season
the odds start from the round being played: rounds already played are fixed at their real winners,
and the win chances are for that round's pairs from that round's week. To freeze at another time, use
Actions, Deploy, Run workflow with "Freeze the playoff preview"; to re-freeze a round on purpose,
`python -m engine.cli rankings freeze leagues/preach/league.yaml --season 2026 --round Semifinals --force`
in the Codespace (after `engine update`), then commit the snapshot. `build --verify` lists each
preview as frozen or not.

Later rounds (Ethan, 2026-12-23): a preview after the first round (its editorial file, for example
`2026_playoff_semifinals.json`, with an `overview` and one blurb per matchup) also shows the Final
Four with each team's change since the last frozen preview, the rounds already played in the
bracket, the road here (playoff odds and power rank by week), the possible finals, and in each
card a face-off, the path to the title and the comps from earlier teams that got as far
(past semifinalists for the semis, past finalists for the final). The comps, the last three
games and the trophy shelf come from finished games, so they are read from the live analysis;
the odds stay frozen.

