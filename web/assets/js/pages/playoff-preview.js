/* Playoff preview for one round (weekly-rankings.html): the bracket, then one card per matchup.
   Reads a "weekly-rankings-preview" model: the commissioner's text (overview, each matchup's
   blurb, an optional pick) plus `analysis` from analytics.playoff_preview (profiles, comps, odds,
   head to head, round results). Names, colors and logos come from config.json through the helpers
   the page passes in. Team colors are light background tints, never edge strips.
   A round after the first (analysis.round_index > 0, Ethan 2026-12-23) adds the Final Four cards
   (title odds, the change since the last frozen preview, trophy shelf), the rounds already played
   in the bracket, the road here, the possible finals, and in each card a face-off, the path to
   the title and the comps that got as far; the points-by-position box is left out. */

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
function pc1(v) { return v === null || v === undefined ? '' : (v * 100 < 0.1 && v > 0 ? '<0.1' : (v * 100).toFixed(1)) + '%'; }
function late() { return (P.analysis.round_index || 0) > 0; }
function allWeeks() { return Object.keys(P.analysis.odds_source || {}).map(Number).sort(function (x, y) { return x - y; }); }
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
    ? '<span class="od num" title="Title odds">' + (late() ? pc1(t.odds_title) : pc(t.odds_title)) + '</span>' : '';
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
  var n = ms.length, K = A.round_index || 0, L = late();
  var order = { 4: [0, 3, 1, 2], 2: [0, 1], 1: [0] }[n];
  if (!order) return '';
  // this round as written; later rounds from the results, else the winners of the slots before
  var cur = order.map(function (i) {
    var m = ms[i];
    return { a: byKey[m.higher_seed.manager_key], b: byKey[m.lower_seed.manager_key], href: '#pp-m' + i };
  });
  var rounds = [cur], base = K;
  if (L) {                          // the rounds already played, back from this one, from their results
    for (var r0 = K - 1; r0 >= 0; r0--) {
      var res = (A.results[r0] || {}).games || [], next = rounds[0], prev = [];
      next.forEach(function (sl) {
        [sl.a, sl.b].forEach(function (t) {
          var g = t && res.find(function (x) { return x.a === t.manager_key || x.b === t.manager_key; });
          if (!g) return;
          var ga = byKey[g.a], gb = byKey[g.b];
          if (ga && gb) prev.push(ga.seed <= gb.seed ? { a: ga, b: gb } : { a: gb, b: ga });
        });
      });
      if (prev.length !== next.length * 2) break;
      rounds.unshift(prev);
      base = r0;
    }
  }
  var at = rounds.length - 1;       // rounds[at] is this round
  for (var r = at + 1; rounds[r - 1].length > 1; r++) {
    var prevR = rounds[r - 1], nxt = [];
    for (var j = 0; j < prevR.length; j += 2) {
      var w = function (s, k) { var g = s.a && s.b && resultFor(k, s.a.manager_key, s.b.manager_key); return g ? byKey[g.winner] : null; };
      var lbl = function (s) { return s.a && s.b ? 'Winner ' + s.a.seed + '/' + s.b.seed : 'Winner ' + (s.label || ''); };
      var la = lbl(prevR[j]), lb = lbl(prevR[j + 1]);
      nxt.push({ a: w(prevR[j], base + r - 1), b: w(prevR[j + 1], base + r - 1), la: la, lb: lb,
                 label: la.replace('Winner ', '') + ' v ' + lb.replace('Winner ', '') });
    }
    rounds.push(nxt);
  }
  var weeks = L ? allWeeks().slice(base) : A.round_weeks;     // a later round shows the rounds already played too
  var cols = rounds.map(function (slots, k) {
    var abs = base + k, here = k === at;
    var label = roundName(weeks[k], here ? (P.round_label || P.round) : (k === rounds.length - 1 ? 'Championship' : 'Next round'));
    var body = slots.map(function (s) {
      if (!s.a || !s.b) return tbd(s.a ? s.a.team : s.la, s.b ? s.b.team : s.lb);
      return slot(s.a, s.b, resultFor(abs, s.a.manager_key, s.b.manager_key), s.href, here);
    });
    var halves = [];
    var per = slots.length >= 4 || (!L && here) ? 2 : 1;   // first round in pairs; later slots sit between the pairs they follow
    for (var i = 0; i < body.length; i += per) halves.push('<div class="pp-half">' + body.slice(i, i + per).join('') + '</div>');
    var sf = L ? slots.length === 2 : (k === 1 && rounds.length === 3);
    return '<div class="pp-col' + (sf ? ' sf' : '') + (per === 2 ? ' pairs' : '') + (k ? ' fed' : '') + '"><h3>' + H.esc(label) + '</h3>'
      + '<div class="wk">' + (weeks[k] ? 'Week ' + weeks[k] + (k < at ? ' &middot; Final' : '') : '') + '</div>'
      + (here ? '<div class="pp-oddkey">Title odds</div>' : '')
      + '<div class="slots">' + halves.join('') + '</div></div>';
  });
  // the title column
  var last = rounds[rounds.length - 1][0];
  var fin = last && last.a && last.b ? resultFor(base + rounds.length - 1, last.a.manager_key, last.b.manager_key) : null;
  var champ = fin ? byKey[fin.winner] : null;
  cols.push('<div class="pp-col pp-champ"><h3>Champion</h3><div class="wk">&nbsp;</div><div class="pp-cup" style="color:var(--accent)">'
    + (champ ? H.logoHtml(champ.manager_key, 'pp-logo') + '<span class="champ">' + H.esc(champ.team) + '</span><span>' + H.esc(H.nameOf(champ.manager_key)) + '</span>'
             : CUP + '<span>' + P.season + ' Champion</span>') + '</div></div>');
  var src = A.round_weeks.map(function (w) { return 'Week ' + w + ' ' + (A.odds_source[String(w)] === 'projection' ? 'projections' : 'season scoring'); }).join(' &middot; ');
  var played = (A.results || []).length > K;
  var note = '<div class="pp-oddnote">' + (played ? 'Title odds as previewed: ' : 'Title odds: ') + A.trials.toLocaleString() + ' simulated brackets, each round scored from that week (' + src + ')</div>';
  return '<div class="glass pp-bracket cols-' + cols.length + '">' + cols.join('') + note + '</div>';
}

/* ── a later round: Final Four, road here, possible finals ── */
function alive() {
  var out = [];
  P.matchups.forEach(function (m) { [m.higher_seed, m.lower_seed].forEach(function (x) { if (byKey[x.manager_key]) out.push(byKey[x.manager_key]); }); });
  return out;
}
function pennants(t) {
  return (t.shelf || []).length ? '<div class="pp-shelf" aria-label="Trophy shelf">' + t.shelf.map(function (x) {
    return '<span class="pp-pen ' + (x.kind === 'title' ? 'champ' : 'final') + '" title="' + x.season + (x.kind === 'title' ? ' champion' : ' runner-up') + '"><span>'
      + yy(x.season) + '<small>' + (x.kind === 'title' ? 'CHAMP' : 'FINAL') + '</small></span></span>';
  }).join('') + '</div>' : '';
}
function eyebrow() {
  var n = allWeeks().length, k = P.analysis.round_index || 0;
  return k === n - 1 ? 'The Title Game' : k === n - 2 ? 'The Final Four' : 'The Final ' + (P.matchups.length * 2);
}
function fourHtml() {
  var A = P.analysis, ts = alive().slice().sort(function (x, y) { return (y.odds_title || 0) - (x.odds_title || 0); });
  var wasRound = A.was_round || null;
  var html = '<section class="pp-four" aria-label="Title odds">' + ts.map(function (t) {
    var d = t.was_title === null || t.was_title === undefined ? null : (t.odds_title - t.was_title) * 100;
    var chip = d === null ? '' : '<span class="was">was ' + pc1(t.was_title) + ' <b class="' + (d >= 0 ? 'up' : 'dn') + '">' + (d >= 0 ? '&#9650; ' : '&#9660; ') + Math.abs(d).toFixed(1) + '</b></span>';
    return '<div class="pp-ff" style="background:' + tint(t.manager_key, 0.15) + '">' + H.logoHtml(t.manager_key, 'pp-logo')
      + '<span class="nm">' + H.esc(t.team) + '</span><span class="mg">' + t.seed + ' seed &middot; ' + H.esc(first(t.manager_key)) + '</span>'
      + '<span class="big num">' + pc1(t.odds_title) + '</span><span class="cap">Title odds</span>' + chip + pennants(t) + '</div>';
  }).join('') + '</section>';
  var gone = A.teams.filter(function (t) { return !alive().some(function (x) { return x.manager_key === t.manager_key; }) && t.was_title; })
    .sort(function (x, y) { return y.was_title - x.was_title; });
  if (wasRound) {
    html += '<div class="pp-fnote">&ldquo;Was&rdquo; is the frozen ' + H.esc(String(wasRound).toLowerCase()) + ' preview.'
      + (gone.length ? ' Out: ' + gone.map(function (t) { return H.esc(first(t.manager_key)) + ' ' + pc1(t.was_title); }).join(', ') + '.' : '') + '</div>';
  }
  return html;
}
var roadView = 'odds';
function roadSvg() {
  var R = P.analysis.road || {}, ranks = roadView === 'ranks';
  var weeks = ranks ? R.rank_weeks || [] : R.weeks || [], data = ranks ? R.ranks || {} : R.odds || {};
  if (weeks.length < 2) return '';
  var of = R.of || 14, W = 760, Hh = 230, l = 36, r = 86, t = 12, b = 26;
  var X = function (i) { return l + i * (W - l - r) / (weeks.length - 1); };
  var Y = ranks ? function (v) { return t + (v - 1) * (Hh - t - b) / (of - 1); } : function (v) { return t + (100 - v) * (Hh - t - b) / 100; };
  var ticks = ranks ? [1, Math.round(of / 2), of] : [0, 50, 100];
  var out = '<svg viewBox="0 0 ' + W + ' ' + Hh + '" role="img" aria-label="' + (ranks ? 'Power ranking' : 'Playoff odds') + ' by week">';
  ticks.forEach(function (v) {
    out += '<line x1="' + l + '" x2="' + (W - r) + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '" stroke="rgba(60,50,45,0.12)"/>'
      + '<text x="' + (l - 6) + '" y="' + (Y(v) + 3).toFixed(1) + '" text-anchor="end">' + (ranks ? '#' + v : v + '%') + '</text>';
  });
  weeks.forEach(function (w, i) { out += '<text x="' + X(i).toFixed(1) + '" y="' + (Hh - 8) + '" text-anchor="middle">' + w + '</text>'; });
  var ends = [];
  alive().forEach(function (tm) {
    var vals = data[tm.manager_key] || [], pts = [];
    vals.forEach(function (v, i) { if (v !== null && v !== undefined) pts.push([X(i), Y(v), v]); });
    if (pts.length < 2) return;
    var c = H.esc(H.colorOf(tm.manager_key) || '#5a5550');
    out += '<polyline points="' + pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ') + '" fill="none" stroke="' + c + '" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>';
    if (ranks) out += pts.map(function (p) { return '<circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="2.6" fill="' + c + '"/>'; }).join('');
    var e = pts[pts.length - 1];
    out += '<circle cx="' + e[0].toFixed(1) + '" cy="' + e[1].toFixed(1) + '" r="4" fill="' + c + '" stroke="#fbf8f4" stroke-width="2"/>';
    ends.push({ y: e[1], x: e[0], c: c, txt: first(tm.manager_key) + (ranks ? ' #' + e[2] : '') });
  });
  ends.sort(function (p, q) { return p.y - q.y; });
  for (var i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 13) ends[i].y = ends[i - 1].y + 13;
  ends.forEach(function (e) { out += '<text class="end" x="' + (e.x + 9).toFixed(1) + '" y="' + (e.y + 4).toFixed(1) + '" style="fill:' + e.c + '">' + H.esc(e.txt) + '</text>'; });
  return out + '</svg>';
}
function roadHtml() {
  var R = P.analysis.road || {};
  if ((R.weeks || []).length < 2 && (R.rank_weeks || []).length < 2) return '';
  return '<section class="glass pp-road" aria-labelledby="pp-road-h"><h2 id="pp-road-h" class="pp-h2">The Road Here</h2>'
    + '<div class="pp-h2sub" id="pp-road-sub"></div><div class="pp-seg pp-seg-c"><button data-pp-road="odds">Playoff odds</button><button data-pp-road="ranks">Power rankings</button></div>'
    + '<div class="pp-roadc" id="pp-road"></div></section>';
}
function drawRoad() {
  var el = document.getElementById('pp-road');
  if (!el) return;
  el.innerHTML = roadSvg();
  document.getElementById('pp-road-sub').textContent = roadView === 'ranks' ? 'Weekly power ranking after each regular-season week' : 'Playoff odds after each regular-season week';
  document.querySelectorAll('[data-pp-road]').forEach(function (bt) { bt.classList.toggle('on', bt.dataset.ppRoad === roadView); });
}
function finalsHtml() {
  var F = P.analysis.finals || [];
  if (F.length !== 4 || P.matchups.length !== 2) return '';
  var rowsK = [P.matchups[0].higher_seed.manager_key, P.matchups[0].lower_seed.manager_key];
  var colsK = [P.matchups[1].higher_seed.manager_key, P.matchups[1].lower_seed.manager_key];
  var top = F.reduce(function (m, f) { return f.prob > m ? f.prob : m; }, 0);
  var head = function (k) { return '<div class="hd">' + H.logoHtml(k, 'pp-logo') + '<span style="color:' + H.esc(H.colorOf(k)) + '">' + H.esc(first(k)) + '</span></div>'; };
  var html = '<div class="pp-fgrid"><div></div>' + colsK.map(head).join('');
  rowsK.forEach(function (ra) {
    html += head(ra);
    colsK.forEach(function (cb) {
      var f = F.find(function (x) { return x.a === ra && x.b === cb; });
      if (!f) { html += '<div></div>'; return; }
      var fav = f.a_win === null || f.a_win === undefined ? '' : (f.a_win >= 0.5 ? first(ra) + ' favored, ' + pc(f.a_win) : first(cb) + ' favored, ' + pc(1 - f.a_win));
      var best = f.prob === top;
      html += '<div class="cell' + (best ? ' best' : '') + '" style="background:linear-gradient(135deg,' + tint(ra, best ? 0.26 : 0.17) + ' 50%,' + tint(cb, best ? 0.26 : 0.17) + ' 50%)">'
        + (best ? '<span class="tag">Most likely</span>' : '') + '<span class="p num" style="font-size:' + (1.5 + Math.min(1.3, f.prob * 2.6)).toFixed(2) + 'rem">' + pc1(f.prob) + '</span>'
        + '<span class="fav">' + H.esc(fav) + '</span></div>';
    });
  });
  return '<section class="glass pp-finals" aria-labelledby="pp-pf-h"><h2 id="pp-pf-h" class="pp-h2">Possible Finals</h2>'
    + '<div class="pp-h2sub">How likely each title game is, and who&rsquo;d be favored in it</div>' + html + '</div></section>';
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
  }).join('') + '</ul>' + compsSum(cr);
}
function compsSum(cr) {
  var pool = P.analysis.comps_pool, ts = (cr.titles || 0) + '</b> title' + (cr.titles === 1 ? '' : 's');
  if (pool === 'semis') return '<div class="pp-sum">' + (cr.n || 0) + ' closest past semifinalists: <b>' + (cr.final || 0) + '</b> reached the final &middot; <b>' + ts + '</div>';
  if (pool === 'final') return '<div class="pp-sum">' + (cr.n || 0) + ' closest past finalists: <b>' + ts + '</div>';
  return '<div class="pp-sum">' + (cr.n || 0) + ' closest: <b>' + (cr.made || 0) + '</b> made playoffs &middot; <b>' + (cr.deep || 0)
    + '</b> reached the semis &middot; <b>' + ts + '</div>';
}
function seasonPlayoff(key) {
  var w = 0, l = 0;
  if (!late()) return [0, 0];
  (P.analysis.results || []).slice(0, P.analysis.round_index).forEach(function (r) {
    r.games.forEach(function (g) { if (g.a === key || g.b === key) { if (g.winner === key) w++; else l++; } });
  });
  return [w, l];
}
function lastPlayed() {
  var r = (P.analysis.results || [])[(P.analysis.round_index || 1) - 1], nm = r ? roundName(r.week, r.label) : 'playoffs';
  return { Quarterfinals: 'QF', Semifinals: 'semis', 'Wild Card': 'WC' }[nm] || nm;
}
function pathHtml(a, b) {
  var team = function (t) {
    var semi = t.odds_final || 0, title = t.odds_title || 0, fin = semi ? title / semi : 0;
    var bar = function (lab, v, txt, cls) {
      return '<div class="ptt"><span>' + lab + '</span><div class="b"><span style="width:' + (v * 100).toFixed(1) + '%;background:' + tint(t.manager_key, 0.55) + '"></span></div><b class="num' + (cls ? ' ' + cls : '') + '">' + txt + '</b></div>';
    };
    return '<div><h5 style="color:' + H.esc(H.colorOf(t.manager_key)) + '">' + H.esc(first(t.manager_key)) + '</h5>'
      + bar('Win the ' + (allWeeks().length - (P.analysis.round_index || 0) === 2 ? 'semi' : 'round'), semi, pc(semi)) + bar('Win the final', fin, pc(fin)) + bar('Title', title, pc1(title), 't') + '</div>';
  };
  return '<div class="pp-box pp-path"><h4>Path to the title</h4><div class="pp-grid2" style="margin-top:0">' + team(a) + team(b) + '</div>'
    + '<div class="pp-sub" style="margin-top:0.4rem">Win the final: the chance of winning it once there, against either possible opponent</div></div>';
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
  var pw = function (t) { return seasonPlayoff(t.manager_key); };
  var ppct = function (t) { var p = t.profile || {}, q = pw(t), w = p.w + q[0], l = p.l + q[1]; return w + l ? w / (w + l) : 0; };
  var pd = function (t) { var p = t.profile || {}; return p.po_ppg === null || p.po_ppg === undefined ? null : p.po_ppg - p.rs_ppg; };
  var L = late(), sh0 = x && x.seed_history || {}, sg0 = sh0.games || [];
  var html = '<article class="glass pp-card' + (L ? ' late' : '') + '" id="pp-m' + i + '"><div class="lbl">' + H.esc(m.matchup_label || (a.seed + ' vs ' + b.seed)) + '</div>';
  if (L) {
    var held0 = sg0.filter(function (g) { return g.higher > g.lower; }).length, rn = String(P.round_label || P.round).toLowerCase();
    if (sg0.length) html += '<div class="pp-pill">' + a.seed + ' seeds are ' + held0 + '-' + (sg0.length - held0) + ' vs ' + b.seed + ' seeds in the ' + H.esc(rn) + ' since ' + sh0.since + '</div>';
    else if (sh0.since) html += '<div class="pp-pill">First ' + a.seed + ' vs ' + b.seed + ' seed matchup in the ' + H.esc(rn) + ' since ' + sh0.since + '</div>';
    var fside = function (t) {
      return '<div>' + H.logoHtml(t.manager_key, 'pp-logo') + '<div class="nm">' + H.esc(t.team) + '</div><div class="mg">' + t.seed + ' seed &middot; ' + H.esc(H.nameOf(t.manager_key)) + '</div>'
        + (t.odds_title !== null && t.odds_title !== undefined ? '<div class="odds">Title odds ' + pc1(t.odds_title) + '</div>' : '') + '</div>';
    };
    var hi = pa !== null && pb !== null && pa !== undefined && pb !== undefined ? (pa >= pb ? 'a' : 'b') : null;
    var mid = hi ? '<div class="mid"><span class="k">Week ' + w0 + ' proj.</span><span class="sc num' + (hi === 'a' ? ' g' : '') + '">' + f1(pa) + '</span><span class="x">vs</span><span class="sc num' + (hi === 'b' ? ' g' : '') + '">' + f1(pb) + '</span></div>'
                 : '<div class="mid"><span class="x">vs</span></div>';
    html += '<div class="pp-fo" style="background:linear-gradient(115deg,' + tint(a.manager_key, 0.2) + ' 0%,' + tint(a.manager_key, 0.12) + ' 49.7%,' + tint(b.manager_key, 0.12) + ' 50.3%,' + tint(b.manager_key, 0.22) + ' 100%)">'
      + fside(a) + mid + fside(b) + '</div>';
  } else {
    html += '<div class="pp-vs">' + side(a) + '<div class="x">vs</div>' + side(b) + '</div>';
  }
  if (winp !== null) {
    html += '<div class="pp-wp"><div class="bar"><span style="flex:' + winp + ';background:' + tint(a.manager_key, 0.38) + '">' + pc(winp) + '</span>'
      + '<span style="flex:' + (1 - winp) + ';background:' + tint(b.manager_key, 0.38) + '">' + pc(1 - winp) + '</span></div>'
      + '<div class="cap">Win probability &middot; ' + (projected ? 'Week ' + w0 + ' projections' : 'season scoring') + '</div></div>';
  }
  if (L && allWeeks().length - (P.analysis.round_index || 0) >= 2) html += pathHtml(a, b);
  html += '<div class="pp-tape">'
    + row('Record', a.wins_pct || parseFloat(a.record), b.wins_pct || parseFloat(b.record), function (v, s) { return H.esc((s === 'a' ? a : b).record); }, true)
    + row('All-play record', apct(a), apct(b), function (v, s) { var t = s === 'a' ? a : b; return t.all_play[0] + '-' + t.all_play[1]; }, true)
    + row('Points for / game', a.ppg, b.ppg, rk('ppg_rank'), true)
    + row('Points against / game', a.papg, b.papg, f1)
    + (L && a.last3_live !== undefined ? row('Last 3 weeks (incl. ' + H.esc(lastPlayed()) + ')', a.last3_live, b.last3_live, f1, true) : row('Last 3 weeks', a.last3, b.last3, f1, true))
    + row('Ceiling', a.ceiling, b.ceiling, f1, true)
    + row('Floor', a.floor, b.floor, f1, true)
    + row('Volatility', a.sd, b.sd, f1)
    + row('Luck (wins vs all-play)', a.luck_w, b.luck_w, function (v) { return (v > 0 ? '+' : '') + f1(v); })
    + (L ? row('Star power (top 2)', a.star_share, b.star_share, function (v) { return Math.round(v * 100) + '%'; })
         + row('Drafted share', a.drafted_share, b.drafted_share, function (v) { return Math.round(v * 100) + '%'; }) : '')
    + (pa !== undefined && pa !== null && pb !== undefined && pb !== null ? row('Week ' + w0 + ' projection', pa, pb, f1, true) : '')
    + '<div class="sec">Playoff Profile</div>'
    + row('Playoff record', ppct(a), ppct(b), function (v, s) { var t = s === 'a' ? a : b, p = t.profile, q = pw(t); return (p.w + q[0]) + '-' + (p.l + q[1]); }, true)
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
      + (sg.length && !L ? '<div class="pp-sub">' + a.seed + ' seeds are ' + held + '-' + (sg.length - held) + ' vs ' + b.seed + ' seeds since ' + sh.since + '</div>' : '')
      + '<div class="pp-meets">' + x.meetings.slice().reverse().map(function (g) {
        var aw = g.a > g.b;
        return '<span class="num' + (g.playoff ? ' po' : '') + '" style="background:' + tint(aw ? a.manager_key : b.manager_key, 0.15) + '">'
          + yy(g.season) + ' ' + (g.playoff ? 'PO' : 'W' + g.week) + ' ' + (aw ? '<b>' + f1(g.a) + '</b>-' + f1(g.b) : f1(g.a) + '-<b>' + f1(g.b) + '</b>') + '</span>';
      }).join('') + '</div></div>';
  }
  html += '<div class="pp-grid2">' + h2h + '<div class="pp-box pp-spark"><h4>Season path</h4>'
    + [a, b].map(function (t, j) { return '<h5 style="color:' + H.esc(H.colorOf(t.manager_key)) + '">' + H.esc(first(t.manager_key)) + '</h5><svg data-pp-spark="' + i + '-' + j + '"></svg>'; }).join('')
    + '<div class="pp-key"><span><i style="background:#8a8480;height:2px;vertical-align:3px"></i>League average</span></div></div></div>';
  if (!L) html += '<div class="pp-box pp-bars"><h4>Points by position</h4>'
    + [a, b].map(function (t) { return '<div class="r"><span style="color:' + H.esc(H.colorOf(t.manager_key)) + '">' + H.esc(first(t.manager_key)) + '</span>' + stack(t) + '</div>'; }).join('')
    + '<div class="pp-key">' + Object.keys(POSITION_SWATCH).map(function (p) { return '<span><i style="background:' + POSITION_SWATCH[p] + '"></i>' + p + '</span>'; }).join('') + '</div>'
    + '<div class="pp-sub" style="margin-top:0.5rem">From drafted players: ' + H.esc(first(a.manager_key)) + ' ' + Math.round(a.drafted_share * 100) + '% &middot; ' + H.esc(first(b.manager_key)) + ' ' + Math.round(b.drafted_share * 100) + '%</div>'
    + '<div class="pp-sub">Star power (top 2 players): ' + H.esc(first(a.manager_key)) + ' ' + Math.round(a.star_share * 100) + '% &middot; ' + H.esc(first(b.manager_key)) + ' ' + Math.round(b.star_share * 100) + '%</div></div>';
  var pool = P.analysis.comps_pool;
  html += '<div class="pp-box"><h4>' + (pool === 'semis' ? 'History’s closest semifinalists' : pool === 'final' ? 'History’s closest finalists' : 'History’s closest matches') + '</h4><div class="pp-seg"><button class="on" data-pp-view="list" data-pp-card="' + i + '">Comps</button>'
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
  var extra = [];
  if (late()) (P.analysis.results || []).slice(0, P.analysis.round_index).forEach(function (r) {
    r.games.forEach(function (g) { if (g.a === t.manager_key) extra.push(g.a_points); else if (g.b === t.manager_key) extra.push(g.b_points); });
  });
  var W = svg.clientWidth || 300, Hh = 56, pad = 6;
  var all = P.analysis.teams.reduce(function (acc, x) { return acc.concat((x.path || {}).points || []); }, []);
  all = all.concat(extra);
  var lo = Math.min.apply(null, all) - 5, hi = Math.max.apply(null, all) + 5;
  var X = function (k) { return pad + k * (W - 2 * pad) / (p.points.length + extra.length - 1); };
  var Y = function (v) { return Hh - pad - (v - lo) * (Hh - 2 * pad) / (hi - lo); };
  var line = function (arr) { return arr.map(function (v, k) { return (k ? 'L' : 'M') + X(k).toFixed(1) + ' ' + Y(v).toFixed(1); }).join(''); };
  svg.setAttribute('viewBox', '0 0 ' + W + ' ' + Hh);
  svg.innerHTML = '<path d="' + line(p.league_avg) + '" fill="none" stroke="#8a8480" stroke-width="1.5" stroke-dasharray="3 3"/>'
    + '<path d="' + line(p.points) + '" fill="none" stroke="' + H.esc(H.colorOf(t.manager_key) || '#5a5550') + '" stroke-width="2" stroke-linejoin="round"/>'
    + p.points.map(function (v, k) {
      var up = v > p.league_avg[k];
      return '<circle cx="' + X(k) + '" cy="' + Y(v) + '" r="' + (up ? 3.5 : 3) + '" fill="' + (up ? '#3f7a3f' : '#a14a4a') + '" stroke="#fbf8f4" stroke-width="1.5">'
        + '<title>Week ' + p.weeks[k] + ': ' + v.toFixed(1) + ' (league avg ' + p.league_avg[k].toFixed(1) + ')</title></circle>';
    }).join('')
    + extra.map(function (v, j) {
      var k = p.points.length + j, k0 = k - 1, v0 = j ? extra[j - 1] : p.points[p.points.length - 1];
      return '<path d="M' + X(k0).toFixed(1) + ' ' + Y(v0).toFixed(1) + 'L' + X(k).toFixed(1) + ' ' + Y(v).toFixed(1) + '" stroke="' + H.esc(H.colorOf(t.manager_key) || '#5a5550') + '" stroke-width="2" stroke-dasharray="4 3"/>'
        + '<circle cx="' + X(k) + '" cy="' + Y(v) + '" r="4.5" fill="#d4af37" stroke="#fbf8f4" stroke-width="2"><title>Playoffs: ' + v.toFixed(1) + '</title></circle>';
    }).join('');
}

/* Renders the preview into `root`; returns false when the model has no analysis (the page then
   keeps its older layout). */
export function renderPlayoffPreview(root, data, helpers) {
  if (!data || !data.analysis || !data.analysis.teams || !data.analysis.teams.length) return false;
  H = helpers; P = data; byKey = {};
  if (!P.analysis.results) P.analysis.results = [];
  P.analysis.teams.forEach(function (t) { byKey[t.manager_key] = t; });
  var L = late();
  var html = '<div class="pp' + (L ? ' late' : '') + '">' + (L ? '<div class="pp-eyebrow">' + eyebrow() + '</div>' : '')
    + '<div class="playoff-banner"><span class="trophy">&#127942;</span><span>' + H.esc(P.round_label || P.round)
    + '</span><span class="trophy">&#127942;</span></div><div class="playoff-subtitle">' + P.season + ' ' + H.esc(H.leagueName) + ' Playoffs</div>'
    + (P.overview ? '<div class="glass pp-overview matchup-pick-text">' + P.overview + '</div>' : '')
    + (L ? fourHtml() : '') + bracketHtml() + (L ? roadHtml() + finalsHtml() : '') + P.matchups.map(card).join('') + '</div>';
  root.innerHTML = html;
  if (L) {
    drawRoad();
    root.querySelectorAll('[data-pp-road]').forEach(function (bt) {
      bt.addEventListener('click', function () { roadView = bt.dataset.ppRoad; drawRoad(); });
    });
  }
  P.matchups.forEach(function (m, i) { view(i, 'list'); });
  root.querySelectorAll('.pp-seg button').forEach(function (bt) {
    bt.addEventListener('click', function () { view(Number(bt.dataset.ppCard), bt.dataset.ppView); });
  });
  if (sparks) sparks.disconnect();
  sparks = new ResizeObserver(function (es) { es.forEach(function (e) { drawSpark(e.target); }); });
  root.querySelectorAll('svg[data-pp-spark]').forEach(function (s) { sparks.observe(s); drawSpark(s); });
  return true;
}
