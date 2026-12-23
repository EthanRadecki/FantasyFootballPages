/* Playoff preview for one round (weekly-rankings.html): the bracket, then one card per matchup.
   Reads a "weekly-rankings-preview" model: the commissioner's text (overview, each matchup's
   blurb, an optional pick) plus `analysis` from analytics.playoff_preview (profiles, comps, odds,
   head to head, round results). Names, colors and logos come from config.json through the helpers
   the page passes in. Team colors are light background tints, never edge strips. */

import { POSITION_SWATCH } from '../core/theme.js';

var RL = {
  win_pct: ['Winning record', 'Losing record'], ppg_z: ['High scoring', 'Low scoring'],
  papg_z: ['Tough schedule', 'Soft schedule'], sd_z: ['Boom or bust', 'Steady'],
  ceiling_z: ['High ceiling', 'Low ceiling'], floor_z: ['High floor', 'Low floor'], form: ['Hot finish', 'Cold finish'],
  share_QB_z: ['QB-heavy', 'Light at QB'], share_RB_z: ['RB-heavy', 'Light at RB'],
  share_WR_z: ['WR-heavy', 'Light at WR'], share_TE_z: ['TE-heavy', 'Light at TE'],
  drafted_share_z: ['Draft-built', 'Waiver-built'], star_share_z: ['Star-driven', 'Deep roster'],
  luck_w_z: ['Lucky', 'Unlucky'], trend_z: ['Improved late', 'Faded late']
};
var FL = {
  win_pct: 'Win %', ppg_z: 'Points for', papg_z: 'Points against', sd_z: 'Volatility', ceiling_z: 'Ceiling',
  floor_z: 'Floor', form: 'Late form', share_QB_z: 'QB share', share_RB_z: 'RB share', share_WR_z: 'WR share',
  share_TE_z: 'TE share', drafted_share_z: 'Drafted share', star_share_z: 'Star power', luck_w_z: 'Luck',
  trend_z: 'Second-half trend'
};
var CUP = '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round" aria-hidden="true">'
  + '<path d="M15 8h18v10a9 9 0 0 1-18 0z"/><path d="M15 11H9a6 6 0 0 0 6 8M33 11h6a6 6 0 0 1-6 8M24 27v7M17 40h14l-2-6H19z"/></svg>';

var H;                       // helpers from the page: esc, nameOf, colorOf, logoHtml, season, leagueName
var P;                       // the preview model
var byKey = {};              // manager_key -> team profile
var sparks = null;

function f1(v) { return v === null || v === undefined ? '' : Number(v).toFixed(1); }
function pc(v) { return v === null || v === undefined ? '' : (v * 100 < 1 ? '<1' : Math.round(v * 100)) + '%'; }
function first(key) { return String(H.nameOf(key)).split(' ')[0]; }
function yy(s) { return "'" + String(s).slice(2); }
function tint(key, a) {
  var h = String(H.colorOf(key) || '#8a8480').replace('#', '');
  if (h.length === 3) h = h.split('').map(function (c) { return c + c; }).join('');
  var n = parseInt(h, 16);
  return 'rgba(' + ((n >> 16) & 255) + ',' + ((n >> 8) & 255) + ',' + (n & 255) + ',' + (a === undefined ? 0.13 : a) + ')';
}
function roundName(week, fallback) { var r = (H.season(P.season).rounds || {})[String(week)]; return r || fallback; }

/* ── bracket ── */
function resultFor(roundIdx, a, b) {
  var r = (P.analysis.results || [])[roundIdx];
  if (!r) return null;
  return r.games.find(function (g) { return (g.a === a && g.b === b) || (g.a === b && g.b === a); }) || null;
}
function teamRow(t, game, first) {
  // the preview's own round keeps the title odds it was frozen with, also once its scores are in
  var cls = game ? (game.winner === t.manager_key ? ' won' : ' lost') : '';
  var score = game ? f1(game.a === t.manager_key ? game.a_points : game.b_points) : t.record;
  var odds = first && t.odds_title !== null && t.odds_title !== undefined
    ? '<span class="od num" title="Title odds">' + pc(t.odds_title) + '</span>' : '';
  return '<div class="pp-tm' + cls + '" style="background:' + tint(t.manager_key) + '"><span class="sd">' + t.seed + '</span>'
    + H.logoHtml(t.manager_key, 'pp-logo') + '<span class="nm">' + H.esc(t.team) + '</span>'
    + '<span class="rec num">' + H.esc(score) + '</span>' + odds + '</div>';
}
function slot(a, b, game, href, first) {
  var tag = href ? 'a' : 'div';
  return '<' + tag + ' class="pp-slot"' + (href ? ' href="' + href + '"' : '') + '>' + teamRow(a, game, first) + teamRow(b, game, first) + '</' + tag + '>';
}
function tbd(x, y) { return '<div class="pp-slot tbd"><div class="pp-tm">' + H.esc(x) + '</div><div class="pp-tm">' + H.esc(y) + '</div></div>'; }

function bracketHtml() {
  var A = P.analysis, ms = P.matchups;
  var n = ms.length;
  var order = { 4: [0, 3, 1, 2], 2: [0, 1], 1: [0] }[n];
  if (!order) return '';
  var weeks = A.round_weeks.length ? A.round_weeks : [];
  // first round as written; later rounds from the results, else the winners of the slots before
  var rounds = [order.map(function (i) {
    var m = ms[i];
    return { a: byKey[m.higher_seed.manager_key], b: byKey[m.lower_seed.manager_key], href: '#pp-m' + i };
  })];
  for (var r = 1; rounds[r - 1].length > 1; r++) {
    var prev = rounds[r - 1], next = [];
    for (var j = 0; j < prev.length; j += 2) {
      var w = function (s, k) { var g = s.a && s.b && resultFor(k, s.a.manager_key, s.b.manager_key); return g ? byKey[g.winner] : null; };
      var lbl = function (s) { return s.a && s.b ? 'Winner ' + s.a.seed + '/' + s.b.seed : 'Winner ' + (s.label || ''); };
      var la = lbl(prev[j]), lb = lbl(prev[j + 1]);
      next.push({ a: w(prev[j], r - 1), b: w(prev[j + 1], r - 1), la: la, lb: lb,
                  label: la.replace('Winner ', '') + ' v ' + lb.replace('Winner ', '') });
    }
    rounds.push(next);
  }
  var cols = rounds.map(function (slots, k) {
    var label = roundName(weeks[k], k === 0 ? (P.round_label || P.round) : (k === rounds.length - 1 ? 'Championship' : 'Next round'));
    var body = slots.map(function (s) {
      if (!s.a || !s.b) return tbd(s.a ? s.a.team : s.la, s.b ? s.b.team : s.lb);
      return slot(s.a, s.b, resultFor(k, s.a.manager_key, s.b.manager_key), s.href, k === 0);
    });
    var halves = [];
    var per = k === 0 ? 2 : 1;      // first round in pairs; later slots sit between the pairs they follow
    for (var i = 0; i < body.length; i += per) halves.push('<div class="pp-half">' + body.slice(i, i + per).join('') + '</div>');
    return '<div class="pp-col' + (k === 1 && rounds.length === 3 ? ' sf' : '') + '"><h3>' + H.esc(label) + '</h3>'
      + '<div class="wk">' + (weeks[k] ? 'Week ' + weeks[k] : '') + '</div>'
      + (k === 0 ? '<div class="pp-oddkey">Title odds</div>' : '')
      + '<div class="slots">' + halves.join('') + '</div></div>';
  });
  // the title column
  var last = rounds[rounds.length - 1][0];
  var fin = last && last.a && last.b ? resultFor(rounds.length - 1, last.a.manager_key, last.b.manager_key) : null;
  var champ = fin ? byKey[fin.winner] : null;
  cols.push('<div class="pp-col"><h3>Champion</h3><div class="wk">&nbsp;</div><div class="pp-cup" style="color:var(--accent)">'
    + (champ ? H.logoHtml(champ.manager_key, 'pp-logo') + '<span class="champ">' + H.esc(champ.team) + '</span><span>' + H.esc(H.nameOf(champ.manager_key)) + '</span>'
             : CUP + '<span>' + P.season + ' Champion</span>') + '</div></div>');
  var src = A.round_weeks.map(function (w) { return 'Week ' + w + ' ' + (A.odds_source[String(w)] === 'projection' ? 'projections' : 'season scoring'); }).join(' &middot; ');
  var note = '<div class="pp-oddnote">' + (A.results.length ? 'Title odds as previewed: ' : 'Title odds: ') + A.trials.toLocaleString() + ' simulated brackets, each round scored from that week (' + src + ')</div>';
  return '<div class="glass pp-bracket cols-' + cols.length + '">' + cols.join('') + note + '</div>';
}

/* ── matchup card ── */
var TA, TB;
function row(label, a, b, show, higherIsBetter) {
  var ab = false, bb = false;
  if (higherIsBetter !== undefined && a !== null && b !== null && a !== b) { ab = higherIsBetter ? a > b : a < b; bb = !ab; }
  return '<div class="v a ' + (ab ? 'g' : bb ? 'r' : '') + '" style="background:' + tint(TA, 0.09) + '">' + show(a, 'a') + '</div>'
    + '<div class="k">' + label + '</div>'
    + '<div class="v ' + (bb ? 'g' : ab ? 'r' : '') + '" style="background:' + tint(TB, 0.09) + '">' + show(b, 'b') + '</div>';
}
function stack(t) {
  return '<div class="pp-stk">' + Object.keys(POSITION_SWATCH).filter(function (p) { return (t.shares[p] || 0) > 0; }).map(function (p) {
    return '<span style="width:' + (t.shares[p] * 100) + '%;background:' + POSITION_SWATCH[p] + '" title="' + p + ' ' + Math.round(t.shares[p] * 100) + '%"></span>';
  }).join('') + '</div>';
}
function reason(r) { return r[0] === 'top_pos' ? r[1] + '-led' : (RL[r[0]] || [r[0], r[0]])[r[1] === 'high' ? 0 : 1]; }
function compsList(t) {
  var cr = t.comp_rate || {};
  return '<ul class="pp-cl">' + t.comps.map(function (c) {
    var oc = c.outcome === 'Won title' ? 't' : c.deep ? 'w' : '';
    return '<li style="background:' + tint(t.manager_key, 0.1) + '"><div class="who">' + c.season + ' ' + H.esc(H.nameOf(c.manager_key)) + ' <span>' + H.esc(c.record) + '</span></div>'
      + '<div class="pct">' + c.similarity + '%</div><div class="what">' + H.esc(c.team) + '</div><div class="oc ' + oc + '">' + H.esc(c.outcome) + '</div>'
      + (c.reasons.length ? '<div class="why">' + c.reasons.map(function (r) { return '<span>' + H.esc(reason(r)) + '</span>'; }).join('') + '</div>' : '')
      + '</li>';
  }).join('') + '</ul><div class="pp-sum">' + (cr.n || 0) + ' closest: <b>' + (cr.made || 0) + '</b> made playoffs &middot; <b>' + (cr.deep || 0)
    + '</b> reached the semis &middot; <b>' + (cr.titles || 0) + '</b> title' + (cr.titles === 1 ? '' : 's') + '</div>';
}
function strip(a, b) {
  var x = function (z) { return Math.max(3, Math.min(97, 50 + z * 20)); };
  return '<div class="pp-dkey"><span><i style="background:' + H.colorOf(a.manager_key) + '"></i>' + H.esc(first(a.manager_key)) + '</span>'
    + '<span><i style="background:' + H.colorOf(b.manager_key) + '"></i>' + H.esc(first(b.manager_key)) + '</span></div>'
    + '<div class="pp-strip">' + Object.keys(FL).map(function (f) {
      return '<div class="l">' + FL[f] + '</div><div class="pp-trk">'
        + [a, b].map(function (t) {
          var v = (t.features || {})[f] || 0;
          return '<span class="pp-dt" style="left:' + x(v) + '%;background:' + H.colorOf(t.manager_key) + '" title="' + H.esc(first(t.manager_key)) + ' ' + v.toFixed(2) + '"></span>';
        }).join('') + '</div>';
    }).join('') + '<div class="pp-ax"><span>Low</span><span>League avg</span><span>High</span></div></div>';
}

function card(m, i) {
  var A = P.analysis, a = byKey[m.higher_seed.manager_key], b = byKey[m.lower_seed.manager_key], x = A.matchups[i];
  if (!a || !b) return '';
  TA = a.manager_key; TB = b.manager_key;
  var w0 = A.round_weeks[0], projected = A.odds_source[String(w0)] === 'projection';
  var pa = projected ? a.proj[String(w0)] : m.higher_seed.projection, pb = projected ? b.proj[String(w0)] : m.lower_seed.projection;
  var side = function (t) {
    return '<div class="side" style="background:' + tint(t.manager_key, 0.14) + '">' + H.logoHtml(t.manager_key, 'pp-logo')
      + '<div class="nm">' + H.esc(t.team) + '</div><div class="mg">' + t.seed + ' seed &middot; ' + H.esc(H.nameOf(t.manager_key)) + '</div>'
      + (t.odds_title !== null && t.odds_title !== undefined ? '<div class="odds">Title odds ' + pc(t.odds_title) + '</div>' : '') + '</div>';
  };
  var rk = function (k) { return function (v, s) { var t = s === 'a' ? a : b; return s === 'a' ? '<span class="rk">#' + t[k] + '</span>' + f1(v) : f1(v) + '<span class="rk">#' + t[k] + '</span>'; }; };
  var winp = x && x.win_prob !== null && x.win_prob !== undefined ? x.win_prob : null;
  var apct = function (t) { var w = t.all_play[0], l = t.all_play[1]; return w + l ? w / (w + l) : 0; };
  var ppct = function (t) { var p = t.profile || {}; return p.w + p.l ? p.w / (p.w + p.l) : 0; };
  var pd = function (t) { var p = t.profile || {}; return p.po_ppg === null || p.po_ppg === undefined ? null : p.po_ppg - p.rs_ppg; };
  var html = '<article class="glass pp-card" id="pp-m' + i + '"><div class="lbl">' + H.esc(m.matchup_label || (a.seed + ' vs ' + b.seed)) + '</div>'
    + '<div class="pp-vs">' + side(a) + '<div class="x">vs</div>' + side(b) + '</div>';
  if (winp !== null) {
    html += '<div class="pp-wp"><div class="bar"><span style="flex:' + winp + ';background:' + tint(a.manager_key, 0.38) + '">' + pc(winp) + '</span>'
      + '<span style="flex:' + (1 - winp) + ';background:' + tint(b.manager_key, 0.38) + '">' + pc(1 - winp) + '</span></div>'
      + '<div class="cap">Win probability &middot; ' + (projected ? 'Week ' + w0 + ' projections' : 'season scoring') + '</div></div>';
  }
  html += '<div class="pp-tape">'
    + row('Record', a.wins_pct || parseFloat(a.record), b.wins_pct || parseFloat(b.record), function (v, s) { return H.esc((s === 'a' ? a : b).record); }, true)
    + row('All-play record', apct(a), apct(b), function (v, s) { var t = s === 'a' ? a : b; return t.all_play[0] + '-' + t.all_play[1]; }, true)
    + row('Points for / game', a.ppg, b.ppg, rk('ppg_rank'), true)
    + row('Points against / game', a.papg, b.papg, f1)
    + row('Last 3 weeks', a.last3, b.last3, f1, true)
    + row('Ceiling', a.ceiling, b.ceiling, f1, true)
    + row('Floor', a.floor, b.floor, f1, true)
    + row('Volatility', a.sd, b.sd, f1)
    + row('Luck (wins vs all-play)', a.luck_w, b.luck_w, function (v) { return (v > 0 ? '+' : '') + f1(v); })
    + (pa !== undefined && pa !== null && pb !== undefined && pb !== null ? row('Week ' + w0 + ' projection', pa, pb, f1, true) : '')
    + '<div class="sec">Playoff Profile</div>'
    + row('Playoff record', ppct(a), ppct(b), function (v, s) { var p = (s === 'a' ? a : b).profile; return p.w + '-' + p.l; }, true)
    + row('Titles', a.profile.titles, b.profile.titles, function (v, s) { var p = (s === 'a' ? a : b).profile; return p.titles ? p.titles + ' <span class="rk">(' + p.title_years.map(yy).join(', ') + ')</span>' : '0'; }, true)
    + row('Playoff PF/G (vs season)', pd(a), pd(b), function (v, s) {
      var p = (s === 'a' ? a : b).profile; if (p.po_ppg === null || p.po_ppg === undefined) return '<span class="rk">none yet</span>';
      var d = p.po_ppg - p.rs_ppg; return f1(p.po_ppg) + ' <span class="rk">' + (d >= 0 ? '+' : '') + f1(d) + '</span>';
    }, true)
    + '</div>';
  // head to head + season path
  var h2h = '';
  if (x) {
    var lead = x.higher_wins === x.lower_wins ? 'Tied ' + x.higher_wins + '-' + x.lower_wins
      : first(x.higher_wins > x.lower_wins ? a.manager_key : b.manager_key) + ' ' + Math.max(x.higher_wins, x.lower_wins) + '-' + Math.min(x.higher_wins, x.lower_wins);
    var leadColor = x.higher_wins === x.lower_wins ? 'var(--text)' : H.colorOf(x.higher_wins > x.lower_wins ? a.manager_key : b.manager_key);
    var npo = x.meetings.filter(function (g) { return g.playoff; }).length;
    var sh = x.seed_history || {}, sg = sh.games || [];
    var held = sg.filter(function (g) { return g.higher > g.lower; }).length;
    h2h = '<div class="pp-box"><h4>Head to head</h4><div class="pp-big num" style="color:' + H.esc(leadColor) + '">' + H.esc(lead) + '</div>'
      + '<div class="pp-sub">' + (npo ? npo + ' playoff meeting' + (npo > 1 ? 's' : '') : 'First playoff meeting') + '</div>'
      + (sg.length ? '<div class="pp-sub">' + a.seed + ' seeds are ' + held + '-' + (sg.length - held) + ' vs ' + b.seed + ' seeds since ' + sh.since + '</div>' : '')
      + '<div class="pp-meets">' + x.meetings.slice().reverse().map(function (g) {
        var aw = g.a > g.b;
        return '<span class="num' + (g.playoff ? ' po' : '') + '" style="background:' + tint(aw ? a.manager_key : b.manager_key, 0.15) + '">'
          + yy(g.season) + ' ' + (g.playoff ? 'PO' : 'W' + g.week) + ' ' + (aw ? '<b>' + f1(g.a) + '</b>-' + f1(g.b) : f1(g.a) + '-<b>' + f1(g.b) + '</b>') + '</span>';
      }).join('') + '</div></div>';
  }
  html += '<div class="pp-grid2">' + h2h + '<div class="pp-box pp-spark"><h4>Season path</h4>'
    + [a, b].map(function (t, j) { return '<h5 style="color:' + H.esc(H.colorOf(t.manager_key)) + '">' + H.esc(first(t.manager_key)) + '</h5><svg data-pp-spark="' + i + '-' + j + '"></svg>'; }).join('')
    + '<div class="pp-key"><span><i style="background:#8a8480;height:2px;vertical-align:3px"></i>League average</span></div></div></div>';
  html += '<div class="pp-box pp-bars"><h4>Points by position</h4>'
    + [a, b].map(function (t) { return '<div class="r"><span style="color:' + H.esc(H.colorOf(t.manager_key)) + '">' + H.esc(first(t.manager_key)) + '</span>' + stack(t) + '</div>'; }).join('')
    + '<div class="pp-key">' + Object.keys(POSITION_SWATCH).map(function (p) { return '<span><i style="background:' + POSITION_SWATCH[p] + '"></i>' + p + '</span>'; }).join('') + '</div>'
    + '<div class="pp-sub" style="margin-top:0.5rem">From drafted players: ' + H.esc(first(a.manager_key)) + ' ' + Math.round(a.drafted_share * 100) + '% &middot; ' + H.esc(first(b.manager_key)) + ' ' + Math.round(b.drafted_share * 100) + '%</div>'
    + '<div class="pp-sub">Star power (top 2 players): ' + H.esc(first(a.manager_key)) + ' ' + Math.round(a.star_share * 100) + '% &middot; ' + H.esc(first(b.manager_key)) + ' ' + Math.round(b.star_share * 100) + '%</div></div>';
  html += '<div class="pp-box"><h4>History’s closest matches</h4><div class="pp-seg"><button class="on" data-pp-view="list" data-pp-card="' + i + '">Comps</button>'
    + '<button data-pp-view="strip" data-pp-card="' + i + '">Profiles</button></div><div id="pp-cv' + i + '"></div></div>';
  if (m.blurb) {
    var pickHtml = '';
    if (m.pick) {
      var g = resultFor(0, a.manager_key, b.manager_key), pickKey = m.pick === a.team ? a.manager_key : m.pick === b.team ? b.manager_key : null;
      var cls = g && pickKey ? (g.winner === pickKey ? ' right' : ' wrong') : '';
      pickHtml = '<div class="pp-pick' + cls + '">My pick: ' + H.esc(m.pick) + (cls === ' right' ? ' &#10003;' : cls === ' wrong' ? ' &#10007;' : '') + '</div>';
    }
    html += '<div class="pp-take"><h4>Matchup Preview</h4><div class="matchup-pick-text">' + m.blurb + '</div>' + pickHtml + '</div>';
  }
  return html + '</article>';
}

function view(i, v) {
  var m = P.matchups[i], a = byKey[m.higher_seed.manager_key], b = byKey[m.lower_seed.manager_key];
  var el = document.getElementById('pp-cv' + i);
  if (!el || !a || !b) return;
  el.innerHTML = v === 'list'
    ? '<div class="pp-grid2" style="margin-top:0">' + [a, b].map(function (t) {
      return '<div><div class="pp-sub" style="margin-bottom:0.4rem;font-weight:600;color:' + H.esc(H.colorOf(t.manager_key)) + '">' + H.esc(first(t.manager_key)) + '</div>' + compsList(t) + '</div>';
    }).join('') + '</div>'
    : strip(a, b);
  document.querySelectorAll('[data-pp-card="' + i + '"]').forEach(function (bt) { bt.classList.toggle('on', bt.dataset.ppView === v); });
}

function drawSpark(svg) {
  var parts = svg.dataset.ppSpark.split('-').map(Number), m = P.matchups[parts[0]];
  var t = byKey[parts[1] ? m.lower_seed.manager_key : m.higher_seed.manager_key], p = t && t.path;
  if (!p || !p.points || p.points.length < 2) return;
  var W = svg.clientWidth || 300, Hh = 56, pad = 6;
  var all = P.analysis.teams.reduce(function (acc, x) { return acc.concat((x.path || {}).points || []); }, []);
  var lo = Math.min.apply(null, all) - 5, hi = Math.max.apply(null, all) + 5;
  var X = function (k) { return pad + k * (W - 2 * pad) / (p.points.length - 1); };
  var Y = function (v) { return Hh - pad - (v - lo) * (Hh - 2 * pad) / (hi - lo); };
  var line = function (arr) { return arr.map(function (v, k) { return (k ? 'L' : 'M') + X(k).toFixed(1) + ' ' + Y(v).toFixed(1); }).join(''); };
  svg.setAttribute('viewBox', '0 0 ' + W + ' ' + Hh);
  svg.innerHTML = '<path d="' + line(p.league_avg) + '" fill="none" stroke="#8a8480" stroke-width="1.5" stroke-dasharray="3 3"/>'
    + '<path d="' + line(p.points) + '" fill="none" stroke="' + H.esc(H.colorOf(t.manager_key) || '#5a5550') + '" stroke-width="2" stroke-linejoin="round"/>'
    + p.points.map(function (v, k) {
      var up = v > p.league_avg[k];
      return '<circle cx="' + X(k) + '" cy="' + Y(v) + '" r="' + (up ? 3.5 : 3) + '" fill="' + (up ? '#3f7a3f' : '#a14a4a') + '" stroke="#fbf8f4" stroke-width="1.5">'
        + '<title>Week ' + p.weeks[k] + ': ' + v.toFixed(1) + ' (league avg ' + p.league_avg[k].toFixed(1) + ')</title></circle>';
    }).join('');
}

/* Renders the preview into `root`; returns false when the model has no analysis (the page then
   keeps its older layout). */
export function renderPlayoffPreview(root, data, helpers) {
  if (!data || !data.analysis || !data.analysis.teams || !data.analysis.teams.length) return false;
  H = helpers; P = data; byKey = {};
  if (!P.analysis.results) P.analysis.results = [];
  P.analysis.teams.forEach(function (t) { byKey[t.manager_key] = t; });
  var html = '<div class="pp"><div class="playoff-banner"><span class="trophy">&#127942;</span><span>' + H.esc(P.round_label || P.round)
    + '</span><span class="trophy">&#127942;</span></div><div class="playoff-subtitle">' + P.season + ' ' + H.esc(H.leagueName) + ' Playoffs</div>'
    + (P.overview ? '<div class="glass pp-overview matchup-pick-text">' + P.overview + '</div>' : '')
    + bracketHtml() + P.matchups.map(card).join('') + '</div>';
  root.innerHTML = html;
  P.matchups.forEach(function (m, i) { view(i, 'list'); });
  root.querySelectorAll('.pp-seg button').forEach(function (bt) {
    bt.addEventListener('click', function () { view(Number(bt.dataset.ppCard), bt.dataset.ppView); });
  });
  if (sparks) sparks.disconnect();
  sparks = new ResizeObserver(function (es) { es.forEach(function (e) { drawSpark(e.target); }); });
  root.querySelectorAll('svg[data-pp-spark]').forEach(function (s) { sparks.observe(s); drawSpark(s); });
  return true;
}
