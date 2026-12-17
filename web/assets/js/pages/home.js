/* Home: the league's hub. This week (the live round or week), the Rafters (every champion, the
   reigning one largest), Best at what (the all-time leader in each skill), the all-time leaderboard
   and the table of contents.
   Reads config.json, data/v1/index.json (schema "index") and data/v1/home.json (schema "home",
   optional: without it the page shows the leaderboard's record columns and the contents only). */

import { config, load, show } from '../core/data.js';
import { managers } from '../core/managers.js';
import { fixed, signed as signedRaw, record } from '../core/format.js';
import { drawNav, drawFooter } from '../core/nav.js';
import { url, esc } from '../core/site.js';
import { sortTable } from '../components/sort-table.js';

/* The table of contents: template text per page id; a line shows only when the league has that page. */
var CONTENTS = [
  { id: 'weekly-rankings', text: 'Power rankings and playoff previews' },
  { id: 'managers', text: 'Every manager, every season' },
  { id: 'champions', text: 'Title runs since the first season' },
  { id: 'matchups', text: 'Every game, sortable' },
  { id: 'draft-analysis', text: 'Hits, steals, surplus, fingerprints' },
  { id: 'transaction-analysis', text: 'Lineups, waivers, trades' },
  { id: 'extra-analytics', text: 'Luck, rivalries, the gauntlet' },
  { id: 'schedule-release', text: 'This season\u2019s slate and head-to-head' },
];

/* The skill columns home.json may carry: label, number format, whether higher is better, key text. */
var SKILLS = [
  { id: 'draft', label: 'Draft', fmt: function (v) { return signed(v, 2); }, high: true, key: 'surplus per pick' },
  { id: 'trades', label: 'Trades', fmt: function (v) { return signed(v, 1); }, high: true, key: 'total trade value' },
  { id: 'waivers', label: 'Waivers', fmt: function (v) { return signed(v, 2); }, high: true,
    key: 'pickup value per week vs league average' },
  { id: 'missed_wins', label: 'Missed W', fmt: function (v) { return String(v); }, high: false,
    key: 'losses your best lineup would have won' },
  { id: 'luck', label: 'Luck/Yr', fmt: function (v) { return signed(v, 1); }, high: true,
    key: 'average wins a season your schedule gave you vs everyone else\u2019s (Schedule Swap)' },
];

/* signed() without a negative zero ("-0.0" for -0.04 shown to one place) */
function signed(v, places) {
  var s = signedRaw(v, places);
  return /^-0\.?0*$/.test(s) ? s.slice(1) : s;
}

var TROPHY = '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M7 3h10v3h3v3a5 5 0 0 1-4.6 5A5 5 0 0 1 13 16.9V19h3v2H8v-2h3v-2.1A5 5 0 0 1 8.6 14 5 5 0 0 1 4 9V6h3V3zm0 5H6v1a3 3 0 0 0 1.3 2.5A7 7 0 0 1 7 9V8zm10 0v1a7 7 0 0 1-.3 2.5A3 3 0 0 0 18 9V8h-1z"/></svg>';
var ORDINAL = ['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth'];
var ROUND_SHORT = { 'Championship': 'Final', 'Semifinal': 'SF', 'Quarterfinal': 'QF', 'First Round': 'R1' };

function pageHref(cfg, id) {
  var p = cfg.pages.find(function (x) { return x.id === id; });
  return p ? url(p.href || p.path) : null;
}

function initials(name) {
  return String(name || '?').split(/\s+/).map(function (w) { return w[0] || ''; }).join('').slice(0, 2).toUpperCase();
}

/* A manager's logo (the season's championship logo when asked and there is one), else initials on
   the manager's color. */
function logo(mgr, key, cls, season) {
  var m = mgr.get(key);
  var src = m && season && m.championship_logos && m.championship_logos[season] ? url(m.championship_logos[season])
    : mgr.logo(key);
  if (src) return '<img class="' + cls + '" src="' + esc(src) + '" alt="" loading="lazy">';
  return '<span class="' + cls + ' logo-initials" style="background:' + esc(mgr.color(key) || '#8a8480') + '">' +
    esc(initials(mgr.name(key))) + '</span>';
}

function tintStyle(mgr, key) {
  return '--tint:' + esc(mgr.color(key, 'light') || mgr.color(key) || '#c8c0b8') + ';';
}

function nameSpan(mgr, key, cls) {
  return '<span class="' + (cls || 'mgr-name') + '" style="color:' + esc(mgr.color(key) || 'inherit') + '">' +
    esc(mgr.name(key)) + '</span>';
}

/* ---------------------------------------------------------------- this week */

function drawNow(cfg, mgr, now) {
  var el = document.getElementById('now');
  if (!now) { el.remove(); return; }
  var rankings = pageHref(cfg, 'weekly-rankings'), schedule = pageHref(cfg, 'schedule-release');
  var playoffs = now.kind === 'playoffs';
  var title = playoffs ? (now.label ? 'The ' + now.label : 'The Playoffs') : 'Week ' + now.week;
  var eyebrow = 'This week · ' + now.season + ' Week ' + now.week + (!playoffs && now.theme ? ' · ' + now.theme : '');
  var buttons = [];
  if (rankings) buttons.push('<a class="btn btn-dark" href="' + esc(rankings) + '">' +
    (now.preview ? 'Read the preview' : 'Latest rankings') + '</a>');
  if (!playoffs && schedule) buttons.push('<a class="btn btn-light" href="' + esc(schedule) + '">Schedule</a>');

  var side = function (key, seed, pct) {
    return '<div class="mu-side">' + (seed != null ? '<span class="mu-seed">' + esc(seed) + '</span>' : '') +
      logo(mgr, key, 'mu-logo') + nameSpan(mgr, key, 'mu-name') +
      (pct != null ? '<span class="mu-pct">' + pct + '%</span>' : '') + '</div>';
  };
  var cards = now.matchups.map(function (m) {
    var p = m.win_prob != null ? Math.round(m.win_prob * 100) : null;
    var mid = p != null
      ? '<div class="mu-bar" role="img" aria-label="' + esc(mgr.name(m.manager_key)) + ' ' + p + '% to win">' +
        '<span style="width:' + p + '%;' + tintStyle(mgr, m.manager_key) + '"></span>' +
        '<span style="width:' + (100 - p) + '%;' + tintStyle(mgr, m.opponent_key) + '"></span></div>'
      : '<div class="mu-vs">' + (m.h2h ? 'All-time ' + esc(record(m.h2h.wins, m.h2h.losses, m.h2h.ties)) : 'First meeting') + '</div>';
    return '<div class="mu">' + side(m.manager_key, m.seed, p) + mid +
      side(m.opponent_key, m.opponent_seed, p != null ? 100 - p : null) + '</div>';
  }).join('');
  var fav = now.favorite ? '<p class="now-note">' + (now.trials ? 'Win chances from ' +
    Number(now.trials).toLocaleString('en-US') + ' simulations. ' : '') + 'Title favorite: ' +
    '<strong style="color:' + esc(mgr.color(now.favorite.manager_key) || 'inherit') + '">' +
    esc(mgr.name(now.favorite.manager_key)) + ', ' + Math.round(now.favorite.odds_title * 100) + '%</strong>.</p>' : '';
  el.innerHTML = '<div class="now-head"><div><span class="eyebrow">' + esc(eyebrow) + '</span>' +
    '<h1 id="now-title">' + esc(title) + '</h1></div>' +
    (buttons.length ? '<div class="now-buttons">' + buttons.join('') + '</div>' : '') + '</div>' +
    (cards ? '<div class="mu-grid">' + cards + '</div>' : '') + fav;
  el.hidden = false;
}

/* ---------------------------------------------------------------- the rafters */

function drawRafters(cfg, mgr, champs) {
  var sec = document.getElementById('rafters');
  if (!champs || !champs.length) { sec.remove(); return; }
  var href = pageHref(cfg, 'champions');
  var titles = function (c) {
    var n = champs.filter(function (x) { return x.manager_key === c.manager_key && x.season <= c.season; }).length;
    return (ORDINAL[n - 1] || n + 'th') + ' title';
  };
  var score = function (r) { return fixed(r.points, 1) + '-' + fixed(r.opponent_points, 1); };
  var tag = href ? 'a' : 'div', link = href ? ' href="' + esc(href) + '"' : '';
  var top = champs[0];
  var chips = top.rounds.map(function (r) {
    return '<span class="chip"><span>' + esc(ROUND_SHORT[r.label] || r.label) + '</span> <strong>' + score(r) + '</strong></span>';
  }).join('');
  var current = '<' + tag + link + ' class="banner banner-current" style="' + tintStyle(mgr, top.manager_key) + '">' +
    '<span class="banner-cord"></span><span class="banner-gold"><span class="banner-cloth">' +
    logo(mgr, top.manager_key, 'banner-logo', top.season) +
    '<span class="banner-info"><span class="eyebrow">Reigning Champion · ' + esc(top.season) + '</span>' +
    '<span class="banner-name">' + esc(mgr.name(top.manager_key)) + '</span>' +
    '<span class="banner-team">' + (top.team_name ? esc(top.team_name) + ' · ' : '') + esc(titles(top)) + '</span>' +
    (chips ? '<span class="chips">' + chips + '</span>' : '') + '</span></span></span></' + tag + '>';
  var past = champs.slice(1).map(function (c) {
    var fin = c.rounds.length ? c.rounds[c.rounds.length - 1] : null;
    return '<' + tag + link + ' class="banner banner-past" style="' + tintStyle(mgr, c.manager_key) + '">' +
      '<span class="banner-cord"></span><span class="banner-gold"><span class="banner-cloth">' +
      '<span class="banner-year">' + esc(c.season) + '</span>' + logo(mgr, c.manager_key, 'banner-logo', c.season) +
      nameSpan(mgr, c.manager_key, 'banner-who') +
      '<span class="banner-x">' + esc(record(c.wins, c.losses, c.ties)) + (fin ? ' · Final ' + score(fin) : '') + '</span>' +
      '</span></span></' + tag + '>';
  }).join('');
  document.getElementById('rafters-row').innerHTML = current + (past ? '<div class="rafters-past">' + past + '</div>' : '');
  sec.hidden = false;
}

/* ---------------------------------------------------------------- best at what */

function leader(rows, value, high) {
  var best = null;
  rows.forEach(function (r) {
    var v = value(r);
    if (v == null) return;
    if (!best || (high ? v > best.v : v < best.v)) best = { r: r, v: v };
  });
  return best;
}

function drawPlaques(mgr, board, skills) {
  var sec = document.getElementById('best');
  var by = new Map((skills || []).map(function (s) { return [s.manager_key, s]; }));
  var sk = function (id) { return function (r) { var s = by.get(r.manager_key); return s && s[id] != null ? s[id] : null; }; };
  var items = [
    ['Scoring', leader(board, function (r) { return r.avg_pf_per_game; }, true), function (v) { return fixed(v, 1); }, 'PF per game'],
    ['Drafting', leader(board, sk('draft'), true), function (v) { return signed(v, 2); }, 'surplus per pick'],
    ['Trading', leader(board, sk('trades'), true), function (v) { return signed(v, 1); }, 'trade value'],
    ['Waivers', leader(board, sk('waivers'), true), function (v) { return signed(v, 2); }, 'per week vs avg'],
    ['Lineups', leader(board, sk('missed_wins'), false), function (v) { return String(v); }, 'missed wins'],
    ['Luckiest', leader(board, sk('luck'), true), function (v) { return signed(v, 1); }, 'wins a season'],
  ].filter(function (x) { return x[1]; });
  if (items.length < 2) { sec.remove(); return; }
  document.getElementById('plaques').innerHTML = items.map(function (x) {
    var k = x[1].r.manager_key;
    return '<div class="plaque">' + logo(mgr, k, 'plaque-logo') + '<div class="plaque-text">' +
      '<span class="plaque-label">' + esc(x[0]) + '</span>' + nameSpan(mgr, k, 'plaque-name') +
      '<span class="plaque-val">' + esc(x[2](x[1].v)) + ' <span>' + esc(x[3]) + '</span></span></div></div>';
  }).join('');
  sec.hidden = false;
}

/* ---------------------------------------------------------------- leaderboard */

/* Green for the top three and red for the bottom three of a column, a tied group only when it fits
   inside the three (five managers tied at the top are not all "best"). */
function tiers(rows, value, high) {
  var vals = rows.map(value).filter(function (v) { return v != null; });
  return function (v) {
    if (v == null || vals.length < 6) return '';
    var better = vals.filter(function (x) { return high ? x > v : x < v; }).length;
    var same = vals.filter(function (x) { return x === v; }).length;
    var worse = vals.length - better - same;
    if (better + same <= 3) return 'cell-good';
    if (worse + same <= 3) return 'cell-bad';
    return '';
  };
}

function drawLeaderboard(cfg, mgr, index, skills) {
  var rows = index.leaderboard || [];
  var table = document.getElementById('leaderboardTable');
  if (!rows.length) { show(table.querySelector('tbody'), 'empty'); return; }
  var by = new Map((skills || []).map(function (s) { return [s.manager_key, s]; }));
  var managersHref = pageHref(cfg, 'managers');
  var first = (cfg.seasons || [])[0];
  document.getElementById('leaderboard-note').textContent =
    (first ? first.season + ' to now · ' : '') + 'Tap a column to sort';

  var cols = [
    { label: 'Manager', text: true, value: function (r) { return mgr.name(r.manager_key); },
      cell: function (r) {
        var name = esc(mgr.name(r.manager_key));
        var inner = logo(mgr, r.manager_key, 'lb-logo') + '<span style="color:' + esc(mgr.color(r.manager_key) || 'inherit') + '">' + name + '</span>';
        return '<th scope="row" class="lb-manager">' + (managersHref ? '<a href="' + esc(managersHref) + '?manager=' +
          encodeURIComponent(mgr.name(r.manager_key)) + '" class="manager-link">' + inner + '</a>' : inner) + '</th>';
      } },
    { label: 'Record', value: function (r) { return r.wins - r.losses; },
      cell: function (r) { return '<td>' + esc(record(r.wins, r.losses, r.ties)) + '</td>'; } },
    { label: 'Win %', value: function (r) { return r.win_pct; }, high: true, show: function (v) { return fixed(v, 3).replace(/^0/, ''); } },
    { label: 'Playoffs', value: function (r) { return r.playoffs; }, high: true, show: String },
    { label: 'Titles', value: function (r) { return r.championships; },
      cell: function (r) {
        return '<td class="lb-titles">' + (r.championships ? '<span class="trophies" aria-label="' + r.championships +
          ' titles">' + new Array(r.championships + 1).join(TROPHY) + '</span>' : '<span class="muted">-</span>') + '</td>';
      } },
    { label: 'PF/G', value: function (r) { return r.avg_pf_per_game; }, high: true, show: function (v) { return fixed(v, 1); } },
  ];
  var present = SKILLS.filter(function (s) { return rows.some(function (r) { var x = by.get(r.manager_key); return x && x[s.id] != null; }); });
  present.forEach(function (s, i) {
    var get = function (r) { var x = by.get(r.manager_key); return x && x[s.id] != null ? x[s.id] : null; };
    cols.push({ label: s.label, raw: get, high: s.high, show: s.fmt, first: i === 0,
                value: function (r) { var v = get(r); return v == null ? null : (s.high ? v : -v); } });
  });
  cols.forEach(function (c) {
    if (c.cell) return;
    var src = c.raw || c.value, tier = tiers(rows, src, c.high);
    c.cell = function (r) {
      var v = src(r);
      var cls = [tier(v), c.first ? 'lb-skill-start' : ''].filter(Boolean).join(' ');
      return '<td' + (cls ? ' class="' + cls + '"' : '') + '>' + (v == null ? '<span class="muted">-</span>' : esc(c.show(v))) + '</td>';
    };
  });
  sortTable(table, rows, cols, function (r) {
    return cols.map(function (c) { return c.cell(r); }).join('');
  }, { col: 2, asc: false });
  document.getElementById('leaderboard-key').textContent = present.map(function (s) {
    return s.label + ': ' + s.key + '.';
  }).join(' ');
}

/* ---------------------------------------------------------------- contents */

function drawContents(cfg) {
  var have = new Map(cfg.pages.map(function (p) { return [p.id, p]; }));
  var n = 0;
  document.getElementById('toc').innerHTML = CONTENTS.filter(function (c) { return have.has(c.id); }).map(function (c) {
    var p = have.get(c.id);
    n += 1;
    return '<a class="toc-item toc-' + esc(c.id) + '" href="' + esc(url(p.href || p.path)) + '">' +
      '<span class="toc-num">' + n + '</span><span class="toc-text"><span class="toc-title">' + esc(p.title) +
      '</span><span class="toc-sub">' + esc(c.text) + '</span></span><span class="toc-arrow" aria-hidden="true">&#8594;</span></a>';
  }).join('');
}

config().then(function (cfg) {
  var mgr = managers(cfg);
  drawNav(cfg, 'home');
  drawFooter(cfg);
  drawContents(cfg);
  var home = load('data/v1/home.json').catch(function () { return null; });   // optional
  return Promise.all([load('data/v1/index.json'), home]).then(function (res) {
    var index = res[0], h = res[1] || {};
    drawNow(cfg, mgr, h.now);
    drawRafters(cfg, mgr, h.champions);
    drawPlaques(mgr, index.leaderboard || [], h.skills);
    drawLeaderboard(cfg, mgr, index, h.skills);
  }).catch(function (err) {
    console.error(err);
    show(document.querySelector('#leaderboardTable tbody'), 'error');
  });
}).catch(function (err) {
  console.error(err);
  show(document.querySelector('#leaderboardTable tbody'), 'error', 'The site configuration could not be loaded.');
});
