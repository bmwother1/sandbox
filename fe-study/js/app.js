/* FE Lock-In: study platform app. Plain JS, no build step.
   State lives in localStorage and, inside the Claude artifact viewer, is synced
   to the viewer's private database document so phone and laptop agree. */
(function () {
  'use strict';
  var FE = window.FE;
  var D = FE.date;
  var KEY = 'fe-lockin-v1';
  var MAX_ATTEMPTS = 1500;
  var MAX_ERRORS = 250;
  var KEEP_RESULT_ITEMS = 15;
  var PACE_MS = FE.EXAM.minutes * 60000 / FE.EXAM.questions; // ~2 min 55 s

  // ------------------------------------------------------------------ utils
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  var texCache = new Map();
  function texOne(src, display) {
    var k = (display ? 'D' : 'I') + src;
    if (texCache.has(k)) return texCache.get(k);
    var out;
    if (window.katex) {
      try { out = window.katex.renderToString(FE.texPrep ? FE.texPrep(src) : src, { displayMode: display, output: 'mathml', throwOnError: false, strict: 'ignore' }); }
      catch (e) { out = '<span class="tex-fallback">' + esc(src) + '</span>'; }
    } else {
      out = '<span class="tex-fallback">' + esc(src) + '</span>';
    }
    if (display) out = '<div class="eq">' + out + '</div>';
    texCache.set(k, out);
    return out;
  }
  // Render \( \) and \[ \] inside trusted authored HTML.
  function tex(html) {
    if (html == null) return '';
    return String(html)
      .replace(/\\\[([\s\S]+?)\\\]/g, function (m, t) { return texOne(t, true); })
      .replace(/\\\(([\s\S]+?)\\\)/g, function (m, t) { return texOne(t, false); });
  }
  function pct(a, b) { return b ? Math.round(100 * a / b) : 0; }
  function now() { return Date.now(); }
  function today() { return D.today(); }
  function plural(n, w) { return n + ' ' + w + (n === 1 ? '' : 's'); }
  function fmtDur(ms) {
    ms = Math.max(0, Math.round(ms / 1000));
    var h = Math.floor(ms / 3600), m = Math.floor((ms % 3600) / 60), s = ms % 60;
    return (h ? h + ':' + String(m).padStart(2, '0') : String(m)) + ':' + String(s).padStart(2, '0');
  }
  function shuffle(a, rng) {
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(rng() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  function topicMid(t) { return (t.min + t.max) / 2; }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  var toastTimer = null;
  function toast(msg) {
    var t = document.getElementById('toast');
    if (!t) return;
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.hidden = true; }, 2600);
  }

  // ------------------------------------------------------------------ state
  var S = null;
  function fresh() {
    var t = today();
    var start = D.diffDays(FE.EXAM.defaultStartDate, t) > 0 ? t : FE.EXAM.defaultStartDate;
    var s = {
      v: 1,
      settings: { examDate: FE.EXAM.defaultExamDate, startDate: start, reminder: '07:00', theme: 'system' },
      plan: null, lessonRead: {}, practiceDone: {}, done: {}, attempts: [], errors: [], results: [],
      session: null, seed: Math.floor(Math.random() * 1e9), activity: {}, createdAt: now(), updatedAt: 0
    };
    s.plan = FE.buildPlan({ start: start, exam: s.settings.examDate });
    return s;
  }
  function loadLocal() {
    var raw = null;
    try { raw = localStorage.getItem(KEY); } catch (e) { raw = null; }
    if (raw) { try { return JSON.parse(raw); } catch (e) { /* fall through */ } }
    return null;
  }
  function normalize(s) {
    var f = fresh();
    Object.keys(f).forEach(function (k) { if (s[k] === undefined) s[k] = f[k]; });
    Object.keys(f.settings).forEach(function (k) { if (s.settings[k] === undefined) s.settings[k] = f.settings[k]; });
    if (!s.plan || !s.plan.days) s.plan = FE.buildPlan({ start: s.settings.startDate, exam: s.settings.examDate });
    // One-time fix: the first published version assumed Oct 15; the exam is Oct 14.
    if (!s.settings.dateFix1) {
      if (s.settings.examDate === '2026-10-15') {
        s.settings.examDate = FE.EXAM.defaultExamDate;
        s.plan = FE.buildPlan({ start: s.plan.start, exam: s.settings.examDate, skipDiagnostic: !!s.done.diag });
      }
      s.settings.dateFix1 = true;
    }
    return s;
  }
  function persistLocal() { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* storage unavailable */ } }
  function save() {
    S.updatedAt = now();
    if (S.attempts.length > MAX_ATTEMPTS) S.attempts = S.attempts.slice(-MAX_ATTEMPTS);
    if (S.errors.length > MAX_ERRORS) S.errors = S.errors.slice(-MAX_ERRORS);
    var withItems = 0;
    for (var i = S.results.length - 1; i >= 0; i--) {
      if (S.results[i].items) { withItems++; if (withItems > KEEP_RESULT_ITEMS) delete S.results[i].items; }
    }
    persistLocal();
    Sync.schedule();
  }
  function bumpActivity(n) {
    var d = today();
    S.activity[d] = (S.activity[d] || 0) + (n || 1);
  }
  function nextSeed() { S.seed = (S.seed + 1) >>> 0; return (Math.imul(S.seed, 2654435761) >>> 0) % 2147483647; }

  // ------------------------------------------------------------------ sync (artifact db)
  var Sync = {
    ref: null, status: 'local', writing: false, pending: false, timer: null,
    init: function () {
      if (!window.claude || typeof window.claude.use !== 'function') return;
      Promise.all([window.claude.use('db'), window.claude.use('user')]).then(function (r) {
        var db = r[0], user = r[1];
        if (!db || !user) return null;
        return user.id().then(function (uid) {
          if (!uid) return;
          Sync.ref = db.doc('data/users/' + uid + '/state');
          return Sync.ref.get().then(function (snap) {
            var remote = snap.exists ? snap.data() : null;
            if (remote && remote.json && remote.updatedAt > (S.updatedAt || 0)) {
              adopt(remote.json);
            } else if (!remote || (S.updatedAt || 0) > (remote.updatedAt || 0)) {
              Sync.write();
            }
            Sync.setStatus('synced');
            Sync.ref.onSnapshot(function (s) {
              if (!s.exists || s.metadata.hasPendingWrites) return;
              var d = s.data();
              if (d && d.json && d.updatedAt > (S.updatedAt || 0) && !(S.session && route().name === 'session')) adopt(d.json);
            }, function () { Sync.setStatus('local'); });
          });
        });
      }).catch(function () { Sync.setStatus('local'); });
    },
    schedule: function () {
      if (!Sync.ref) return;
      clearTimeout(Sync.timer);
      Sync.timer = setTimeout(Sync.write, 2500);
    },
    write: function () {
      if (!Sync.ref) return;
      if (Sync.writing) { Sync.pending = true; return; }
      Sync.writing = true;
      Sync.setStatus('saving');
      Sync.ref.set({ updatedAt: S.updatedAt || now(), json: JSON.stringify(S) }).then(function () {
        Sync.setStatus('synced');
      }).catch(function (e) {
        Sync.setStatus(e && e.code === 'unavailable' ? 'retry' : 'local');
        if (e && e.code === 'unavailable') setTimeout(Sync.write, 4000 + Math.random() * 2000);
      }).then(function () {
        Sync.writing = false;
        if (Sync.pending) { Sync.pending = false; Sync.write(); }
      });
    },
    setStatus: function (s) {
      Sync.status = s;
      var el = document.getElementById('sync-status');
      if (el) el.textContent = Sync.label();
    },
    label: function () {
      return {
        local: 'Progress saved in this browser',
        synced: 'Progress synced to your account',
        saving: 'Saving…',
        retry: 'Sync paused, retrying…'
      }[Sync.status] || '';
    }
  };
  function adopt(json) {
    try {
      var incoming = normalize(JSON.parse(json));
      S = incoming;
      persistLocal();
      render();
    } catch (e) { /* ignore malformed remote */ }
  }

  // ------------------------------------------------------------------ questions
  var PROB = {}; FE.PROBLEMS.forEach(function (p) { PROB[p.id] = p; });
  var GEN = {}; FE.GENERATORS.forEach(function (g) { GEN[g.id] = g; });
  var qCache = {};
  function resolve(ref) {
    if (qCache[ref]) return qCache[ref];
    var q = null, h = ref.indexOf('#');
    if (h > 0) {
      var g = GEN[ref.slice(0, h)];
      if (g) {
        var o = g.gen(FE.rng(+ref.slice(h + 1)));
        q = { id: ref, t: g.t, p: g.p, d: g.d, k: g.k, generated: true, type: o.type, q: o.q, c: o.c, a: o.a, s: o.s, tol: o.tol, u: o.u };
      }
    } else if (PROB[ref]) {
      q = PROB[ref];
    }
    if (q) qCache[ref] = q;
    return q;
  }
  function parseQty(s) {
    var m = String(s).replace(/[$,]/g, '').replace(/−/g, '-').match(/^\s*(-?\d*\.?\d+(?:e-?\d+)?)\s*([pnµukMG]?)(\S*)/);
    if (!m) return null;
    var v = parseFloat(m[1]);
    var mult = { p: 1e-12, n: 1e-9, 'µ': 1e-6, u: 1e-6, m: 1e-3, k: 1e3, M: 1e6, G: 1e9 };
    if (m[2] && m[3] && /^[A-Za-zΩ°%]/.test(m[3])) v *= mult[m[2]];
    return v;
  }
  function displayOrder(q, seed) {
    if (!q.c) return null;
    var idx = q.c.map(function (_, i) { return i; });
    var vals = q.c.map(function (c) { return /^[\s$−-]*\d/.test(c) ? parseQty(c) : null; });
    var numeric = vals.every(function (v) { return v !== null && isFinite(v); });
    var distinct = numeric && new Set(vals).size === vals.length;
    if (numeric && distinct) return idx.sort(function (a, b) { return vals[a] - vals[b]; });
    return shuffle(idx, FE.rng(seed));
  }
  function isCorrect(q, ans) {
    if (ans === null || ans === undefined || ans === '') return false;
    if (q.type === 'num') {
      var x = parseFloat(String(ans).replace(/,/g, '').replace(/−/g, '-'));
      if (!isFinite(x)) return false;
      var tol = q.tol == null ? 0.02 : q.tol;
      if (tol === 0) return Math.abs(x - q.a) < 1e-9 * Math.max(1, Math.abs(q.a));
      return Math.abs(x - q.a) <= tol * Math.abs(q.a) + 1e-12;
    }
    if (q.type === 'multi') {
      if (!Array.isArray(ans)) return false;
      var a = q.a.slice().sort(), b = ans.slice().sort();
      return a.length === b.length && a.every(function (v, i) { return v === b[i]; });
    }
    return ans === q.a;
  }
  function answerText(q, ans) {
    if (ans === null || ans === undefined || ans === '' || (Array.isArray(ans) && !ans.length)) return '<span class="faint">No answer</span>';
    if (q.type === 'num') return esc(ans) + (q.u ? ' ' + esc(q.u) : '');
    if (q.type === 'multi') return ans.map(function (i) { return tex(q.c[i]); }).join('; ');
    return tex(q.c[ans]);
  }
  function correctText(q) {
    if (q.type === 'num') return esc(FE.fmt.sig(q.a, 4)) + (q.u ? ' ' + esc(q.u) : '');
    if (q.type === 'multi') return q.a.map(function (i) { return tex(q.c[i]); }).join('; ');
    return tex(q.c[q.a]);
  }

  // How often each question (or generator) has been answered.
  function seenMap() {
    var m = {};
    S.attempts.forEach(function (a) { var k = a[0], h = k.indexOf('#'); if (h > 0) k = k.slice(0, h); m[k] = (m[k] || 0) + 1; });
    return m;
  }
  /* Choose n questions for a topic. Unseen static questions first, then fresh
     generated variants, then the least-seen static ones. */
  function selectFor(topic, n, o) {
    var rng = o.rng, seen = o.seen, used = o.used, parts = o.parts;
    var stat = FE.PROBLEMS.filter(function (p) { return p.t === topic && (!parts || parts.indexOf(p.p) >= 0) && !used.has(p.id); });
    var gens = FE.GENERATORS.filter(function (g) { return g.t === topic && (!parts || parts.indexOf(g.p) >= 0); });
    if (parts && stat.length + gens.length === 0) return selectFor(topic, n, { rng: rng, seen: seen, used: used, parts: null, genShare: o.genShare });
    var keyed = stat.map(function (p) { return { p: p, r: rng(), s: seen[p.id] || 0 }; });
    keyed.sort(function (a, b) { return a.s - b.s || a.r - b.r; });
    var unseen = keyed.filter(function (k) { return k.s === 0; }).map(function (k) { return k.p; });
    var seenList = keyed.filter(function (k) { return k.s > 0; }).map(function (k) { return k.p; });
    var genShare = o.genShare == null ? 0.3 : o.genShare;
    var targetStatic = gens.length ? n - Math.round(n * genShare) : n;
    var out = unseen.slice(0, targetStatic).map(function (p) { return p.id; });
    var gOrder = shuffle(gens.slice(), rng).sort(function (a, b) { return (seen[a.id] || 0) - (seen[b.id] || 0); });
    var gi = 0;
    while (out.length < n && gOrder.length && gi < n * 2) { out.push(gOrder[gi % gOrder.length].id + '#' + nextSeed()); gi++; }
    var si = 0;
    while (out.length < n && si < seenList.length) { out.push(seenList[si].id); si++; }
    out.forEach(function (r) { used.add(r); });
    return out;
  }
  function allocate(n, weights) {
    var keys = Object.keys(weights).filter(function (k) { return weights[k] > 0; });
    var sum = keys.reduce(function (a, k) { return a + weights[k]; }, 0);
    var raw = keys.map(function (k) { return n * weights[k] / sum; });
    var out = {}; var tot = 0;
    keys.forEach(function (k, i) { out[k] = Math.floor(raw[i]); tot += out[k]; });
    var order = keys.map(function (k, i) { return [raw[i] - Math.floor(raw[i]), k]; }).sort(function (a, b) { return b[0] - a[0]; });
    for (var j = 0; tot < n; j = (j + 1) % order.length) { out[order[j][1]]++; tot++; }
    return out;
  }
  function buildSet(alloc, opts) {
    opts = opts || {};
    var rng = FE.rng(nextSeed());
    var seen = seenMap(), used = new Set(), refs = [];
    Object.keys(alloc).forEach(function (t) {
      if (!alloc[t]) return;
      refs = refs.concat(selectFor(t, alloc[t], { rng: rng, seen: seen, used: used, parts: opts.parts ? opts.parts[t] : null, genShare: opts.genShare }));
    });
    if (opts.shuffle !== false) shuffle(refs, rng);
    return refs;
  }

  // ------------------------------------------------------------------ stats
  function topicStats() {
    var by = {};
    FE.TOPICS.forEach(function (t) { by[t.id] = { n: 0, ok: 0, recent: [] }; });
    S.attempts.forEach(function (a) { var b = by[a[1]]; if (!b) return; b.n++; b.ok += a[2]; b.recent.push(a[2]); });
    FE.TOPICS.forEach(function (t) {
      var b = by[t.id], r = b.recent.slice(-40);
      b.rn = r.length; b.rok = r.reduce(function (x, y) { return x + y; }, 0);
      b.acc = b.rn ? b.rok / b.rn : null;
      b.smooth = (b.rok + 1) / (b.rn + 2);
      b.priority = topicMid(t) * (1 - b.smooth);
    });
    return by;
  }
  function weakTopics(k) {
    var st = topicStats();
    return FE.TOPICS.slice().sort(function (a, b) { return st[b.id].priority - st[a.id].priority; }).slice(0, k).map(function (t) { return t.id; });
  }
  function streak() {
    var d = today(), n = 0;
    if (!S.activity[d]) d = D.addDays(d, -1);
    while (S.activity[d]) { n++; d = D.addDays(d, -1); }
    return n;
  }

  // ------------------------------------------------------------------ plan status
  function allTasks() {
    var out = [];
    S.plan.days.forEach(function (d) { d.tasks.forEach(function (t) { out.push({ day: d, task: t }); }); });
    return out;
  }
  function taskDone(t) {
    if (t.kind === 'unit') return !!(S.lessonRead[t.unit] && S.practiceDone[t.unit]);
    return !!S.done[t.id];
  }
  function behindTasks() {
    var d0 = today();
    return allTasks().filter(function (x) { return D.diffDays(x.day.date, d0) > 0 && !taskDone(x.task); });
  }
  function planProgress() {
    var all = allTasks();
    var done = all.filter(function (x) { return taskDone(x.task); }).length;
    return { done: done, total: all.length };
  }
  function dayFor(date) {
    for (var i = 0; i < S.plan.days.length; i++) if (S.plan.days[i].date === date) return S.plan.days[i];
    return null;
  }
  function taskLabel(t) {
    switch (t.kind) {
      case 'unit': return FE.unitTitle(FE.unitById(t.unit));
      case 'diagnostic': return 'Diagnostic quiz: 20 questions, all topics';
      case 'quiz': return 'Weekly quiz ' + t.week + ': 20 questions on this week';
      case 'mock': return t.size === 110 ? 'Full mock exam: 110 questions, 5 h 20 min' : 'Checkpoint half-mock: 55 questions, 2 h 40 min';
      case 'mockreview': return 'Review your mock: every missed and flagged question';
      case 'review': return 'Targeted review: 15 questions on your weakest topics';
      case 'final': return 'Final review: equation sheet pass + 25 mixed questions';
      case 'eve': return 'Exam eve: light review and logistics';
    }
    return t.kind;
  }
  function rebuildPlan() {
    var remaining = FE.UNITS.filter(function (u) { return !(S.lessonRead[u.id] && S.practiceDone[u.id]); });
    var start = today();
    if (D.diffDays(start, S.settings.examDate) <= 0) { toast('The exam date is today or earlier. Update it in Settings.'); return; }
    S.settings.startDate = start;
    S.plan = FE.buildPlan({ start: start, exam: S.settings.examDate, units: remaining, skipDiagnostic: !!S.done.diag });
    save();
  }

  // ------------------------------------------------------------------ sessions
  function startSession(o) {
    var items = o.refs.map(function (r) {
      var q = resolve(r);
      return { ref: r, order: q ? displayOrder(q, nextSeed()) : null, ans: null, flag: false, checked: false, ok: null };
    }).filter(function (it) { return resolve(it.ref); });
    var s = {
      id: 's' + now().toString(36), kind: o.kind, title: o.title, taskId: o.taskId || null, unitId: o.unitId || null,
      mode: o.mode || 'practice', items: items, idx: 0, startedAt: now(),
      timed: !!o.minutes, limitMs: o.minutes ? o.minutes * 60000 : 0, endsAt: o.minutes ? now() + o.minutes * 60000 : 0,
      remainingMs: 0, sections: o.sections || [[0, items.length]], section: 0, lockedBefore: 0, stage: 'q', breakEndsAt: 0
    };
    if (S.session) { toast('Finish or discard the session in progress first.'); go('session'); return; }
    S.session = s;
    save();
    go('session');
  }
  function sessionSection(s) { return s.sections[s.section]; }
  function setAnswer(i, val) {
    var s = S.session, it = s.items[i];
    if (!it || it.checked) return;
    it.ans = val;
    persistLocal();
    Sync.schedule();
  }
  function recordAttempt(it, src) {
    var q = resolve(it.ref), ok = isCorrect(q, it.ans) ? 1 : 0;
    it.ok = ok;
    S.attempts.push([it.ref, q.t, ok, now(), src]);
    var e = S.errors.filter(function (x) { return x.ref === it.ref; })[0];
    var blank = it.ans === null || it.ans === '' || (Array.isArray(it.ans) && !it.ans.length);
    if (!ok && blank) return ok;
    if (!ok) {
      if (e) { e.misses++; e.resolved = false; e.ts = now(); }
      else S.errors.push({ ref: it.ref, t: q.t, ts: now(), misses: 1, resolved: false });
    } else if (e && !e.resolved) {
      e.resolved = true; e.fixedTs = now();
    }
    return ok;
  }
  function finishSession(silent) {
    var s = S.session;
    if (!s) return null;
    var answered = function (it) { return !(it.ans === null || it.ans === '' || (Array.isArray(it.ans) && !it.ans.length)); };
    if (s.mode === 'practice') s.items = s.items.filter(function (it) { return it.checked || answered(it); });
    if (!s.items.length) { S.session = null; save(); if (!silent) go('today'); return null; }
    var by = {}, ok = 0, total = s.items.length;
    s.items.forEach(function (it) {
      var q = resolve(it.ref);
      if (!it.checked) { recordAttempt(it, s.kind); }
      by[q.t] = by[q.t] || [0, 0];
      by[q.t][0] += it.ok; by[q.t][1]++;
      ok += it.ok;
    });
    var res = {
      id: 'r' + now().toString(36), kind: s.kind, title: s.title, taskId: s.taskId, unitId: s.unitId, mode: s.mode,
      ts: now(), score: ok, total: total, byTopic: by, secs: Math.round((now() - s.startedAt) / 1000),
      items: s.items.map(function (it) { return { ref: it.ref, order: it.order, ans: it.ans, ok: it.ok, flag: it.flag }; })
    };
    S.results.push(res);
    if (s.taskId) S.done[s.taskId] = now();
    if (s.unitId && s.kind === 'unit') S.practiceDone[s.unitId] = { score: ok, total: total, ts: now() };
    bumpActivity(total);
    S.session = null;
    save();
    if (!silent) go('result-' + res.id);
    return res;
  }
  function abandonSession() {
    var s = S.session;
    if (!s) return;
    // Practice answers already checked still count; unanswered exam items are dropped.
    S.session = null;
    save();
    go('today');
  }

  // Starters for plan tasks and quick sets
  function startUnitPractice(unitId) {
    var u = FE.unitById(unitId);
    var parts = {}; parts[u.topic] = [u.part];
    var alloc = {}; alloc[u.topic] = 12;
    startSession({ kind: 'unit', unitId: unitId, title: 'Practice: ' + FE.unitTitle(u), mode: 'practice', refs: buildSet(alloc, { parts: parts, genShare: 0.35 }) });
  }
  function startTask(task, date) {
    var alloc, refs;
    switch (task.kind) {
      case 'unit': return startUnitPractice(task.unit);
      case 'diagnostic':
        return startSession({ kind: 'diagnostic', taskId: task.id, title: 'Diagnostic quiz', mode: 'exam', minutes: Math.round(20 * PACE_MS / 60000), refs: buildSet(FE.mockAllocation(20), { genShare: 0.2 }) });
      case 'quiz': {
        var parts = {}, w = {};
        task.covers.forEach(function (uid) { var u = FE.unitById(uid); (parts[u.topic] = parts[u.topic] || []).push(u.part); });
        Object.keys(parts).forEach(function (t) { w[t] = topicMid(FE.topicById(t)); });
        alloc = allocate(20, w);
        return startSession({ kind: 'quiz', taskId: task.id, title: 'Weekly quiz ' + task.week, mode: 'exam', minutes: Math.round(20 * PACE_MS / 60000), refs: buildSet(alloc, { parts: parts, genShare: 0.35 }) });
      }
      case 'mock': return startMock(task.size, task.id);
      case 'review': return startWeakSet(task.id);
      case 'final': {
        return startSession({ kind: 'final', taskId: task.id, title: 'Final review set', mode: 'exam', minutes: Math.round(25 * PACE_MS / 60000), refs: buildSet(FE.mockAllocation(25), { genShare: 0.5 }) });
      }
      case 'mockreview': {
        var res = lastResultFor(task.mock) || lastResultOfKind('mock');
        if (res) return go('result-' + res.id);
        return toast('Take the mock first; its review shows up here.');
      }
      case 'eve': return go('library');
    }
  }
  function startMock(size, taskId) {
    var full = size === 110;
    startSession({
      kind: 'mock', taskId: taskId || null, title: full ? 'Full mock exam' : 'Half mock exam', mode: 'exam',
      minutes: full ? FE.EXAM.minutes : FE.EXAM.minutes / 2,
      sections: full ? [[0, 55], [55, 110]] : [[0, 55]],
      refs: buildSet(FE.mockAllocation(size), { genShare: 0.3 })
    });
  }
  function startWeakSet(taskId) {
    var weak = weakTopics(3), w = {};
    weak.forEach(function (t) { w[t] = topicMid(FE.topicById(t)); });
    var refs = buildSet(allocate(12, w), { genShare: 0.4 });
    var errs = S.errors.filter(function (e) { return !e.resolved && refs.indexOf(e.ref) < 0; }).slice(-3).map(function (e) { return e.ref; });
    refs = refs.concat(errs);
    while (refs.length < 15) refs = refs.concat(buildSet(allocate(15 - refs.length, w), { genShare: 0.6 }));
    startSession({ kind: 'review', taskId: taskId || null, title: 'Targeted review: ' + weak.map(function (t) { return FE.topicById(t).short; }).join(', '), mode: 'practice', refs: refs.slice(0, 15) });
  }
  function lastResultFor(taskId) {
    for (var i = S.results.length - 1; i >= 0; i--) if (S.results[i].taskId === taskId) return S.results[i];
    return null;
  }
  function lastResultOfKind(kind) {
    for (var i = S.results.length - 1; i >= 0; i--) if (S.results[i].kind === kind) return S.results[i];
    return null;
  }

  // ------------------------------------------------------------------ routing
  function route() {
    var h = '';
    try { h = (location.hash || '').replace(/^#/, ''); } catch (e) { h = ''; }
    if (!h) h = currentRoute || 'today';
    var parts = h.split('-');
    return { name: parts[0], args: parts.slice(1), raw: h };
  }
  var currentRoute = 'today';
  function go(r) {
    currentRoute = r;
    try {
      if (location.hash.replace(/^#/, '') !== r) { location.hash = r; return; }
    } catch (e) { /* hash not writable */ }
    render();
  }

  // ------------------------------------------------------------------ views
  var ICON = {
    today: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/></svg>',
    learn: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 21V5"/></svg>',
    practice: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>',
    mock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="13" r="8"/><path d="M12 9v4l2 2M10 2h4"/></svg>',
    more: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/></svg>'
  };
  var CHECK = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5L20 7"/></svg>';
  var NAV = [
    ['today', 'Today'], ['plan', 'Study plan'], ['learn', 'Lessons'], ['practice', 'Practice'], ['quizzes', 'Weekly quizzes'],
    ['mock', 'Mock exams'], ['equations', 'Equation sheet'], ['library', 'Textbooks'], ['progress', 'Progress'], ['errors', 'Error log'], ['settings', 'Settings']
  ];

  function daysLeft() { return D.diffDays(today(), S.settings.examDate); }
  function examPretty() { return D.pretty(S.settings.examDate, true); }

  function railInner() {
    var behind = behindTasks().length;
    var dl = daysLeft();
    var nav = NAV.map(function (n) {
      var badge = '';
      if (n[0] === 'today' && behind) badge = '<span class="badge">' + behind + ' late</span>';
      if (n[0] === 'errors') { var open = S.errors.filter(function (e) { return !e.resolved; }).length; if (open) badge = '<span class="badge">' + open + '</span>'; }
      if (n[0] === 'mock' && S.session) badge = '<span class="badge">live</span>';
      return '<button data-act="nav" data-to="' + n[0] + '">' + esc(n[1]) + badge + '</button>';
    }).join('');
    return '<div class="brand"><b>FE Lock-In</b><span>E&amp;C</span></div>' +
      '<div class="rail-count"><div class="big num">' + Math.max(dl, 0) + '</div><div class="small muted">' + (dl === 1 ? 'day' : 'days') + ' to the exam<br>' + esc(examPretty()) + '</div></div>' +
      '<nav class="nav">' + nav + '</nav>' +
      '<div class="rail-foot" id="sync-status">' + esc(Sync.label()) + '</div>';
  }
  function topChip() { var dl = daysLeft(); return Math.max(dl, 0) + ' days · ' + esc(D.pretty(S.settings.examDate)); }
  function shell() {
    return '' +
      '<div class="shell">' +
      '<aside class="rail" aria-label="Main navigation" id="rail">' + railInner() + '</aside>' +
      '<div>' +
      '<header class="topbar"><b>FE Lock-In</b><span class="chip accent num" id="top-chip">' + topChip() + '</span></header>' +
      '<main class="main" id="view" tabindex="-1"></main>' +
      '</div>' +
      '</div>' +
      '<nav class="tabbar" aria-label="Sections">' +
      tab('today', 'Today') + tab('learn', 'Learn') + tab('practice', 'Practice') + tab('mock', 'Mock') + tab('more', 'More') +
      '</nav>' +
      '<div id="sheet-root"></div>' +
      '<div id="toast" class="toast" role="status" hidden></div>';
  }
  function tab(to, label) { return '<button data-act="' + (to === 'more' ? 'more' : 'nav') + '" data-to="' + to + '">' + ICON[to] + '<span>' + label + '</span></button>'; }

  // ---------- Today
  function viewToday() {
    var d0 = today(), dl = daysLeft();
    var day = dayFor(d0);
    var early = !day && D.diffDays(d0, S.plan.start) > 0;
    if (early) day = S.plan.days[0];
    var behind = behindTasks();
    var prog = planProgress();
    var msg = FE.morningMessage(S.plan, dayFor(d0) ? d0 : S.plan.days.length && D.diffDays(d0, S.plan.start) > 0 ? S.plan.days[0].date : d0, { behind: behind.length });
    var h = '<div class="page">';
    if (S.session) h += sessionBanner();
    h += '<section class="hero">' +
      '<div class="countdown"><span class="n num">' + Math.max(dl, 0) + '</span><span class="u">' + (dl === 1 ? 'day' : 'days') + ' to the FE</span></div>' +
      '<div class="stack">' +
      '<div class="eyebrow">' + esc(D.DOW[D.dow(d0)]) + ', ' + esc(D.pretty(d0)) + (day && !early ? ' · Day ' + (day.index + 1) + ' of ' + S.plan.days.length : early ? ' · plan starts tomorrow' : '') + '</div>' +
      '<h1>' + (early ? 'Tomorrow\'s work' : dl > 0 ? 'Today\'s work' : dl === 0 ? 'Exam day' : 'Exam complete') + '</h1>' +
      '<div class="row small muted"><span>Plan ' + pct(prog.done, prog.total) + '% complete</span><span>·</span><span>' + plural(streak(), 'day') + ' streak</span>' +
      (behind.length ? '<span class="chip warn">' + plural(behind.length, 'block') + ' behind</span>' : '<span class="chip good">On track</span>') + '</div>' +
      '<div class="meter" aria-label="Plan progress"><i style="width:' + pct(prog.done, prog.total) + '%"></i></div>' +
      '</div></section>';
    h += '<section class="message"><div class="eyebrow">' + (early ? 'Tomorrow morning\'s message' : 'This morning\'s message') + '</div><p style="margin:.35em 0 0">' + esc(msg) + '</p></section>';

    h += '<section class="card"><div class="row between"><h2>' + (early ? 'Day 1 starts ' + esc(D.pretty(day.date, true)) : 'Today') + '</h2>' + (day ? '<span class="chip">' + esc(early ? 'Get a head start tonight' : dayTypeLabel(day.type)) + '</span>' : '') + '</div>';
    if (!day || !day.tasks.length) {
      h += '<p class="muted">' + (dl <= 0 ? 'No study blocks today. Good luck on the exam.' : 'Nothing scheduled today. Knock out a practice set or catch up below.') + '</p>';
    } else {
      h += '<div>' + day.tasks.map(function (t) { return taskRow(t, day.date); }).join('') + '</div>';
    }
    h += '</section>';

    if (behind.length) {
      h += '<section class="card"><div class="row between"><h2>Catch up</h2><span class="chip warn">' + plural(behind.length, 'block') + '</span></div>' +
        '<p class="muted small">Clear the oldest first. If the backlog is too big, rebuild the plan: every unfinished lesson is spread over the days you have left.</p>' +
        '<div>' + behind.slice(0, 6).map(function (x) { return taskRow(x.task, x.day.date, true); }).join('') + '</div>' +
        (behind.length > 6 ? '<p class="small muted">+ ' + (behind.length - 6) + ' more in the study plan.</p>' : '') +
        confirmBlock('rebuild', 'Rebuild plan from today', 'This reschedules every unfinished lesson between today and ' + examPretty() + '. Finished work is kept.') +
        '</section>';
    }

    var next = S.plan.days.filter(function (d) { return D.diffDays(d0, d.date) > 0; }).slice(0, 3);
    if (next.length) {
      h += '<section class="card"><h2>Coming up</h2><div class="stack" style="margin-top:10px">' + next.map(function (d) {
        return '<div class="row" style="align-items:baseline;gap:14px"><span class="num small" style="min-width:86px">' + esc(D.pretty(d.date, true)) + '</span><span class="small">' + d.tasks.map(function (t) { return esc(shortTask(t)); }).join(' · ') + '</span></div>';
      }).join('') + '</div></section>';
    }
    h += '<section class="card"><div class="row between"><h2>Topic readiness</h2><button class="btn small" data-act="nav" data-to="progress">Details</button></div>' + readiness() + '</section>';
    h += '</div>';
    return h;
  }
  function dayTypeLabel(t) {
    return { study: 'Study day', 'mock-full': 'Mock exam day', 'mock-half': 'Checkpoint mock', mockreview: 'Mock review', final: 'Final review', eve: 'Exam eve' }[t] || t;
  }
  function shortTask(t) {
    if (t.kind === 'unit') { var u = FE.unitById(t.unit); return FE.topicById(u.topic).short + ' ' + (u.part + 1) + '/' + FE.LESSONS[u.topic].parts.length; }
    return { diagnostic: 'Diagnostic', quiz: 'Weekly quiz', mock: t.size === 110 ? 'Full mock' : 'Half mock', mockreview: 'Mock review', review: 'Targeted review', final: 'Final review', eve: 'Exam eve' }[t.kind];
  }
  function sessionBanner() {
    var s = S.session;
    var answered = s.items.filter(function (it) { return it.ans !== null && it.ans !== '' && !(Array.isArray(it.ans) && !it.ans.length); }).length;
    return '<section class="card" style="border-color:var(--copper)"><div class="row between"><div><div class="eyebrow">In progress</div><h3>' + esc(s.title) + '</h3><div class="small muted">' + answered + ' of ' + s.items.length + ' answered' + (s.timed ? ' · <span data-timer>' + fmtDur(timeLeft(s)) + '</span> left' : '') + '</div></div><button class="btn primary" data-act="nav" data-to="session">Resume</button></div></section>';
  }
  function taskRow(t, date, late) {
    var done = taskDone(t);
    var tick = '<span class="tick ' + (done ? 'on' : '') + '">' + (done ? CHECK : '') + '</span>';
    var sub = '', actions = '';
    if (t.kind === 'unit') {
      var u = FE.unitById(t.unit), read = S.lessonRead[t.unit], pr = S.practiceDone[t.unit];
      if (!done && (read || pr)) tick = '<span class="tick half"></span>';
      var L = FE.LESSONS[u.topic], part = L.parts[u.part];
      sub = '<div class="small muted">' + (read ? '<span class="chip good">Lesson read</span> ' : '') + (pr ? '<span class="chip ' + (pr.score / pr.total >= 0.7 ? 'good' : 'warn') + '">Practice ' + pr.score + '/' + pr.total + '</span> ' : '') + 'Recall: ' + esc(part.recall) + '</div>';
      actions = '<button class="btn small' + (read ? '' : ' primary') + '" data-act="lesson" data-topic="' + u.topic + '" data-part="' + u.part + '">' + (read ? 'Reread' : 'Read lesson') + '</button>' +
        '<button class="btn small' + (read && !pr ? ' primary' : '') + '" data-act="unit-practice" data-unit="' + t.unit + '">' + (pr ? 'Practice again' : 'Practice set (12)') + '</button>';
    } else if (t.kind === 'eve') {
      sub = '<div class="small muted">Skim your error log and the equation sheet, confirm your appointment, pack your ID and calculator. No new material tonight.</div>';
      actions = '<button class="btn small" data-act="nav" data-to="library">Exam-day checklist</button>' + (done ? '' : '<button class="btn small primary" data-act="mark" data-id="' + t.id + '">Mark done</button>');
    } else if (t.kind === 'mockreview') {
      sub = '<div class="small muted">Open the results, rework every miss with the handbook, then redo the missed set.</div>';
      actions = '<button class="btn small primary" data-act="task" data-id="' + t.id + '" data-date="' + date + '">Open mock results</button>' + (done ? '' : '<button class="btn small" data-act="mark" data-id="' + t.id + '">Mark reviewed</button>');
    } else if (t.kind === 'final') {
      sub = '<div class="small muted">Run the whole equation sheet in quiz-yourself mode, redo your error log, then a 25-question mixed set.</div>';
      actions = '<button class="btn small" data-act="nav" data-to="equations">Equation sheet</button><button class="btn small primary" data-act="task" data-id="' + t.id + '" data-date="' + date + '">' + (done ? 'Take again' : 'Start set') + '</button>';
    } else {
      var res = lastResultFor(t.id);
      if (res) sub = '<div class="small"><span class="chip ' + (res.score / res.total >= 0.7 ? 'good' : 'warn') + '">Scored ' + res.score + '/' + res.total + ' (' + pct(res.score, res.total) + '%)</span></div>';
      else if (t.kind === 'mock') sub = '<div class="small muted">Exam conditions: handbook PDF only, approved calculator, no phone.' + (t.size === 110 ? ' Optional 25-minute break after question 55.' : '') + '</div>';
      else if (t.kind === 'quiz' || t.kind === 'diagnostic') sub = '<div class="small muted">Exam pace: ' + Math.round(20 * PACE_MS / 60000) + ' minutes. Answers are revealed at the end.</div>';
      else if (t.kind === 'review') sub = '<div class="small muted">Picked from your lowest-scoring, highest-weight topics plus open error-log items.</div>';
      actions = (res ? '<button class="btn small" data-act="nav" data-to="result-' + res.id + '">Results</button>' : '') +
        '<button class="btn small' + (done ? '' : ' primary') + '" data-act="task" data-id="' + t.id + '" data-date="' + date + '">' + (done ? 'Take again' : 'Start') + '</button>';
    }
    return '<div class="task">' + tick + '<div class="stack" style="gap:4px"><div class="title">' + esc(taskLabel(t)) + (late ? ' <span class="chip warn">' + esc(D.pretty(date, true)) + '</span>' : '') + '</div>' + sub + '</div><div class="actions">' + actions + '</div></div>';
  }
  function confirmBlock(id, label, text) {
    var open = pendingConfirm === id;
    if (!open) return '<div class="row" style="margin-top:12px"><button class="btn" data-act="confirm-open" data-id="' + id + '">' + esc(label) + '</button></div>';
    return '<div class="confirm" style="margin-top:12px"><div>' + esc(text) + '</div><div class="row"><button class="btn primary" data-act="confirm-yes" data-id="' + id + '">' + esc(label) + '</button><button class="btn ghost" data-act="confirm-no">Cancel</button></div></div>';
  }
  var pendingConfirm = null;

  function readiness() {
    var st = topicStats();
    var rows = FE.TOPICS.map(function (t) {
      var b = st[t.id];
      var acc = b.acc === null ? null : Math.round(b.acc * 100);
      return '<span>' + esc(t.short) + '</span><span class="num small muted">' + t.min + '–' + t.max + ' Q</span>' +
        '<span class="bar' + (acc !== null && acc < 70 ? ' low' : '') + '" title="' + (acc === null ? 'No attempts yet' : acc + '% of last ' + b.rn) + '"><i style="width:' + (acc || 0) + '%"></i><b></b></span>' +
        '<span class="num small ' + (acc === null ? 'faint' : '') + '" style="text-align:right">' + (acc === null ? '—' : acc + '%') + '</span>';
    }).join('');
    return '<div class="readiness" style="margin-top:12px"><span class="hd">Topic</span><span class="hd">On exam</span><span class="hd">Accuracy (target line 70%)</span><span class="hd" style="text-align:right">Recent</span>' + rows + '</div>';
  }

  // ---------- Plan
  function viewPlan() {
    var d0 = today();
    var h = '<div class="page"><div class="row between"><div><div class="eyebrow">' + esc(D.pretty(S.plan.start, true)) + ' → ' + esc(examPretty()) + '</div><h1>Study plan</h1></div>' +
      '<div class="row small"><span class="chip">1 block ≈ 75–90 min</span><span class="chip warn">' + plural(behindTasks().length, 'late block') + '</span></div></div>';
    h += '<p class="muted" style="margin:0">Every knowledge area on the NCEES E&amp;C spec, front-loaded by exam weight, with a weekly quiz each Sunday, a half-length checkpoint mock, a full mock on the last Saturday, and a light final two days.</p>';
    var weeks = [], cur = null;
    S.plan.days.forEach(function (d, i) {
      if (!cur || i % 7 === 0) { cur = []; weeks.push(cur); }
      cur.push(d);
    });
    weeks.forEach(function (w, wi) {
      h += '<section class="week"><h2>Week ' + (wi + 1) + '</h2>' + w.map(function (d) {
        var diff = D.diffDays(d.date, d0);
        var cls = 'day' + (diff === 0 ? ' today' : diff > 0 ? ' past' : '');
        return '<div class="' + cls + '"><div class="date"><b>' + esc(D.pretty(d.date)) + '</b>' + esc(D.DOW[D.dow(d.date)]) + (diff === 0 ? ' · today' : '') + '</div><ul>' + d.tasks.map(function (t) {
          var dn = taskDone(t), late = !dn && diff > 0;
          return '<li class="' + (dn ? 'done' : late ? 'late' : '') + '"><span class="dot"></span><span class="t">' + esc(taskLabel(t)) + '</span></li>';
        }).join('') + '</ul></div>';
      }).join('') + '</section>';
    });
    h += '<section class="card"><h2>Exam day</h2><p class="muted">' + esc(examPretty()) + '. ' + esc(FE.morningMessage(S.plan, S.settings.examDate)) + '</p>' +
      confirmBlock('rebuild', 'Rebuild plan from today', 'This reschedules every unfinished lesson between today and ' + examPretty() + '. Finished work is kept.') + '</section>';
    return h + '</div>';
  }

  // ---------- Lessons
  function viewLearn() {
    var h = '<div class="page"><div><div class="eyebrow">17 knowledge areas · 35 lesson blocks</div><h1>Lessons</h1></div>' +
      '<p class="muted" style="margin:0">Ordered like the NCEES specification. Question counts are the exam\'s range for each area out of 110.</p><div class="topic-grid">';
    FE.TOPICS.forEach(function (t) {
      var L = FE.LESSONS[t.id];
      h += '<article class="card topic-card"><div class="row between"><h3>' + esc(t.name) + '</h3><span class="chip num">' + t.min + '–' + t.max + '</span></div><div class="parts">' +
        L.parts.map(function (p, i) {
          var uid = 'u:' + t.id + ':' + i, read = S.lessonRead[uid], pr = S.practiceDone[uid];
          return '<button data-act="lesson" data-topic="' + t.id + '" data-part="' + i + '"><span>' + (i + 1) + '. ' + esc(p.title) + '</span><span>' + (read ? '<span class="chip good">Read</span>' : '') + (pr ? ' <span class="chip ' + (pr.score / pr.total >= 0.7 ? 'good' : 'warn') + '">' + pr.score + '/' + pr.total + '</span>' : '') + '</span></button>';
        }).join('') + '</div></article>';
    });
    return h + '</div></div>';
  }
  function viewLesson(args) {
    var t = FE.topicById(args[0]);
    if (!t) return viewLearn();
    var L = FE.LESSONS[t.id], i = Math.min(+args[1] || 0, L.parts.length - 1), part = L.parts[i];
    var uid = 'u:' + t.id + ':' + i, read = S.lessonRead[uid], pr = S.practiceDone[uid];
    var prev = i > 0 ? [t.id, i - 1] : null, next = i < L.parts.length - 1 ? [t.id, i + 1] : null;
    var h = '<div class="page">' +
      '<div class="row"><button class="btn small ghost" data-act="nav" data-to="learn">← All lessons</button></div>' +
      '<header class="stack" style="gap:6px"><div class="eyebrow">' + esc(t.name) + ' · part ' + (i + 1) + ' of ' + L.parts.length + ' · ' + t.min + '–' + t.max + ' exam questions</div><h1>' + esc(part.title) + '</h1>' +
      '<div class="small muted">Handbook: ' + esc(L.handbook) + '</div></header>' +
      '<details class="card"><summary><b>What the exam covers in ' + esc(t.short) + '</b></summary><ul class="small" style="margin:.6em 0 0">' + t.subs.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('') + '</ul></details>' +
      '<article class="card lesson">' + tex(part.html) + '</article>' +
      '<section class="recall"><div class="eyebrow">Know this cold</div><div style="margin-top:4px;font-weight:600">' + esc(part.recall) + '</div></section>' +
      '<section class="card"><div class="row between"><div><h3>Lock it in</h3><div class="small muted">' + (pr ? 'Last practice: ' + pr.score + '/' + pr.total + '. ' : '') + 'Twelve questions on this part, with worked solutions after each.</div></div>' +
      '<div class="row">' + (read ? '<span class="chip good">Lesson read</span>' : '<button class="btn" data-act="read" data-unit="' + uid + '">Mark lesson read</button>') +
      '<button class="btn primary" data-act="unit-practice" data-unit="' + uid + '">' + (pr ? 'Practice again' : 'Start practice set') + '</button></div></div></section>' +
      '<div class="row between">' + (prev ? '<button class="btn" data-act="lesson" data-topic="' + prev[0] + '" data-part="' + prev[1] + '">← Part ' + (prev[1] + 1) + '</button>' : '<span></span>') +
      (next ? '<button class="btn" data-act="lesson" data-topic="' + next[0] + '" data-part="' + next[1] + '">Part ' + (next[1] + 1) + ' →</button>' : '<span></span>') + '</div>' +
      '</div>';
    return h;
  }

  // ---------- Practice builder
  var practiceSel = { topics: [], n: 20, mode: 'practice' };
  function viewPractice() {
    var st = topicStats();
    var open = S.errors.filter(function (e) { return !e.resolved; }).length;
    var weak = weakTopics(3).map(function (t) { return FE.topicById(t).short; }).join(', ');
    var h = '<div class="page"><div><div class="eyebrow">' + FE.PROBLEMS.length + ' worked problems + ' + FE.GENERATORS.length + ' generators with fresh numbers every time</div><h1>Practice</h1></div>';
    if (S.session) h += sessionBanner();
    h += '<section class="grid3">' +
      quick('weak', 'Weakest topics', '15 questions on ' + weak + '.') +
      quick('mixed', 'Mixed 20', 'Weighted like the real exam. Instant feedback.') +
      quick('errors', 'Redo error log', open ? plural(open, 'open miss') + ' waiting.' : 'Nothing open. Nice.', !open) +
      '</section>';
    h += '<section class="card stack"><h2>Build a set</h2><div class="row">' + FE.TOPICS.map(function (t) {
      var on = practiceSel.topics.indexOf(t.id) >= 0;
      return '<button class="chip chip-toggle" aria-pressed="' + on + '" data-act="ptopic" data-topic="' + t.id + '">' + esc(t.short) + (st[t.id].acc !== null ? ' <span class="faint num">' + Math.round(st[t.id].acc * 100) + '%</span>' : '') + '</button>';
    }).join('') + '</div>' +
      '<div class="row"><div class="field"><label for="p-n">Questions</label><select id="p-n" data-act="pn">' + [10, 15, 20, 30, 40].map(function (n) { return '<option' + (n === practiceSel.n ? ' selected' : '') + '>' + n + '</option>'; }).join('') + '</select></div>' +
      '<div class="field"><label for="p-mode">Mode</label><select id="p-mode" data-act="pmode"><option value="practice"' + (practiceSel.mode === 'practice' ? ' selected' : '') + '>Instant feedback, untimed</option><option value="exam"' + (practiceSel.mode === 'exam' ? ' selected' : '') + '>Exam pace, answers at the end</option></select></div></div>' +
      '<div class="row"><button class="btn primary" data-act="pstart">' + (practiceSel.topics.length ? 'Start set' : 'Start set (all topics)') + '</button>' + (practiceSel.topics.length ? '<button class="btn ghost" data-act="pclear">Clear topics</button>' : '') + '</div></section>';
    var recent = S.results.filter(function (r) { return ['unit', 'custom', 'review', 'errors'].indexOf(r.kind) >= 0; }).slice(-8).reverse();
    if (recent.length) h += '<section class="card"><h2>Recent sets</h2>' + resultsTable(recent) + '</section>';
    return h + '</div>';
  }
  function quick(id, title, text, disabled) {
    return '<button class="card" style="text-align:left;cursor:pointer" data-act="quick" data-id="' + id + '"' + (disabled ? ' disabled' : '') + '><span class="qtitle">' + esc(title) + '</span><span class="small muted" style="display:block;margin-top:.4em">' + esc(text) + '</span></button>';
  }
  function resultsTable(list) {
    return '<div class="table-wrap"><table><thead><tr><th>Date</th><th>Set</th><th class="num">Score</th><th class="num">Time</th><th></th></tr></thead><tbody>' + list.map(function (r) {
      var d = new Date(r.ts);
      return '<tr><td class="num small">' + (d.getMonth() + 1) + '/' + d.getDate() + '</td><td>' + esc(r.title) + '</td><td class="num"><span class="chip ' + (r.score / r.total >= 0.7 ? 'good' : 'warn') + '">' + r.score + '/' + r.total + ' · ' + pct(r.score, r.total) + '%</span></td><td class="num small">' + fmtDur(r.secs * 1000) + '</td><td><button class="btn small" data-act="nav" data-to="result-' + r.id + '">Open</button></td></tr>';
    }).join('') + '</tbody></table></div>';
  }

  // ---------- Quizzes
  function viewQuizzes() {
    var qs = allTasks().filter(function (x) { return x.task.kind === 'quiz' || x.task.kind === 'diagnostic'; });
    var d0 = today();
    var h = '<div class="page"><div><div class="eyebrow">Every Sunday · 20 questions · ' + Math.round(20 * PACE_MS / 60000) + ' minutes at exam pace</div><h1>Weekly quizzes</h1></div>' +
      '<p class="muted" style="margin:0">Each quiz covers exactly what the plan scheduled that week, so it tells you whether the week actually stuck. Answers and solutions come at the end, like the real exam.</p>';
    h += '<section class="card">' + (qs.length ? qs.map(function (x) {
      var res = lastResultFor(x.task.id), diff = D.diffDays(x.day.date, d0);
      var topics = x.task.covers ? Array.from(new Set(x.task.covers.map(function (u) { return FE.topicById(FE.unitById(u).topic).short; }))).join(', ') : 'All topics';
      return '<div class="task"><span class="tick ' + (res ? 'on' : '') + '">' + (res ? CHECK : '') + '</span><div class="stack" style="gap:3px"><div class="title">' + esc(taskLabel(x.task)) + '</div><div class="small muted">' + esc(D.pretty(x.day.date, true)) + ' · ' + esc(topics) + '</div>' +
        (res ? '<div><span class="chip ' + (res.score / res.total >= 0.7 ? 'good' : 'warn') + '">' + res.score + '/' + res.total + ' (' + pct(res.score, res.total) + '%)</span></div>' : diff < 0 ? '<div class="small faint">Unlocks with the week\'s lessons; you can take it early.</div>' : '') + '</div>' +
        '<div class="actions">' + (res ? '<button class="btn small" data-act="nav" data-to="result-' + res.id + '">Results</button>' : '') + '<button class="btn small' + (res ? '' : ' primary') + '" data-act="task" data-id="' + x.task.id + '" data-date="' + x.day.date + '">' + (res ? 'Retake' : 'Start') + '</button></div></div>';
    }).join('') : '<div class="empty">No quizzes left in the plan.</div>') + '</section>';
    h += '<section class="card row between"><div><h3>Quiz me on the last 7 days</h3><div class="small muted">Anytime check on whatever you studied most recently.</div></div><button class="btn" data-act="quick" data-id="last7">Start 20-question quiz</button></section>';
    return h + '</div>';
  }

  // ---------- Mock
  function viewMock() {
    var mocks = S.results.filter(function (r) { return r.kind === 'mock'; });
    var h = '<div class="page"><div><div class="eyebrow">Built to the NCEES E&amp;C blueprint</div><h1>Mock exams</h1></div>';
    if (S.session) h += sessionBanner();
    var alloc = FE.mockAllocation(110);
    h += '<section class="grid2">' +
      '<article class="card stack"><h2>Full mock</h2><p class="muted small" style="margin:0">110 questions · 5 h 20 min · two sections of 55 with an optional 25-minute break that does not use exam time. Once you submit section 1 you cannot go back, same as the real exam.</p><div><button class="btn primary" data-act="mock" data-size="110">Start full mock</button></div></article>' +
      '<article class="card stack"><h2>Half mock</h2><p class="muted small" style="margin:0">55 questions · 2 h 40 min · same topic weighting. Good for a weekday evening checkpoint.</p><div><button class="btn" data-act="mock" data-size="55">Start half mock</button></div></article>' +
      '</section>';
    h += '<section class="card"><h2>How questions are split</h2><p class="small muted">Midpoint of each NCEES range, scaled to 110. Unseen questions come first; generated variants fill the rest so every mock is different.</p><div class="table-wrap"><table><thead><tr><th>Knowledge area</th><th class="num">NCEES range</th><th class="num">Full mock</th></tr></thead><tbody>' +
      FE.TOPICS.map(function (t) { return '<tr><td>' + esc(t.name) + '</td><td class="num">' + t.min + '–' + t.max + '</td><td class="num">' + alloc[t.id] + '</td></tr>'; }).join('') + '</tbody></table></div></section>';
    if (mocks.length) h += '<section class="card"><h2>Your mocks</h2>' + resultsTable(mocks.slice().reverse()) + '</section>';
    return h + '</div>';
  }

  // ---------- Session
  function timeLeft(s) {
    if (!s.timed) return 0;
    if (s.stage === 'break' || !s.endsAt) return s.remainingMs;
    return s.endsAt - now();
  }
  function viewSession() {
    var s = S.session;
    if (!s) return '<div class="page"><div class="empty">No session in progress.</div><div class="row" style="justify-content:center"><button class="btn primary" data-act="nav" data-to="practice">Practice</button></div></div>';
    if (s.stage === 'break') return viewBreak(s);
    if (s.stage === 'review') return viewSubmitReview(s);
    var it = s.items[s.idx], q = resolve(it.ref), sec = sessionSection(s);
    var head = '<div class="session-head"><div><div class="eyebrow">' + esc(s.title) + (s.sections.length > 1 ? ' · section ' + (s.section + 1) + ' of ' + s.sections.length : '') + '</div><b class="num">Question ' + (s.idx + 1) + ' of ' + s.items.length + '</b></div>' +
      '<div class="row">' + (s.timed ? '<span class="timer" data-timer>' + fmtDur(timeLeft(s)) + '</span>' : '<span class="timer faint" data-elapsed>' + fmtDur(now() - s.startedAt) + '</span>') +
      (s.mode === 'exam' ? '<button class="btn small" data-act="flag">' + (it.flag ? 'Unflag' : 'Flag') + '</button>' : '') +
      '<button class="btn small ghost" data-act="toggle-grid">Questions</button></div></div>';
    var grid = showGrid ? '<div class="card"><div class="navgrid">' + s.items.map(function (x, i) {
      if (i < sec[0] || i >= sec[1]) return '';
      var cls = [];
      if (i === s.idx) cls.push('cur');
      if (x.checked) cls.push(x.ok ? 'ok' : 'no');
      else if (x.ans !== null && x.ans !== '' && !(Array.isArray(x.ans) && !x.ans.length)) cls.push('ans');
      if (x.flag) cls.push('flag');
      return '<button class="' + cls.join(' ') + '" data-act="jump" data-i="' + i + '">' + (i + 1) + '</button>';
    }).join('') + '</div></div>' : '';
    var topic = FE.topicById(q.t);
    var body = '<div class="card qcard"><div class="row small"><span class="chip">' + esc(topic.short) + '</span>' + (q.type === 'multi' ? '<span class="chip accent">Select all that apply</span>' : '') + (q.type === 'num' ? '<span class="chip accent">Enter a number</span>' : '') + (q.generated ? '<span class="chip">Fresh numbers</span>' : '') + '</div>' +
      '<div class="qstem">' + tex(q.q) + '</div>' + answerInput(q, it, s) + '</div>';
    var fb = '';
    if (it.checked) {
      fb = '<div class="solution"><div class="verdict ' + (it.ok ? 'ok' : 'no') + '">' + (it.ok ? 'Correct.' : 'Not quite. Correct answer: ') + (it.ok ? '' : correctText(q)) + '</div><div style="margin-top:6px">' + tex(q.s) + '</div>' +
        (q.k ? '<div class="small muted" style="margin-top:8px">Handbook search: <code>' + esc(q.k) + '</code></div>' : '') + '</div>';
    }
    var nav = '<div class="row between"><div class="row">' +
      (s.idx > sec[0] ? '<button class="btn" data-act="prev">← Back</button>' : '') + '</div><div class="row">';
    if (s.mode === 'practice') {
      nav += it.checked ? (s.idx < s.items.length - 1 ? '<button class="btn primary" data-act="next">Next →</button>' : '<button class="btn primary" data-act="finish">Finish set</button>')
        : '<button class="btn primary" data-act="check">Check answer</button>' + (s.idx < s.items.length - 1 ? '<button class="btn ghost" data-act="next">Skip</button>' : '');
    } else {
      nav += s.idx < sec[1] - 1 ? '<button class="btn primary" data-act="next">Next →</button>' : '<button class="btn primary" data-act="to-review">Review section</button>';
    }
    nav += '</div></div>';
    var foot = '<div class="row between small muted"><span>' + (s.mode === 'exam' ? 'Keys: A–E choose, → next, ← back, F flag' : 'Keys: A–E choose, Enter check / next') + '</span>' +
      '<span class="row">' + (s.mode === 'practice' ? '<button class="btn small ghost" data-act="finish">End set now</button>' : '<button class="btn small ghost" data-act="to-review">Review &amp; submit</button>') +
      confirmBlock('abandon', 'Discard session', 'Answers you have not checked will be lost. Checked practice answers still count.') + '</span></div>';
    return '<div class="page">' + head + grid + body + fb + nav + foot + '</div>';
  }
  var showGrid = false;
  function answerInput(q, it, s) {
    var locked = it.checked;
    if (q.type === 'num') {
      return '<div class="row"><input type="text" inputmode="decimal" id="num-ans" data-act="num" value="' + esc(it.ans || '') + '" placeholder="Your answer"' + (locked ? ' disabled' : '') + ' style="width:12rem"><span class="muted">' + esc(q.u || '') + '</span></div>';
    }
    var keys = 'ABCDEFGH';
    return '<div class="choices" role="group">' + it.order.map(function (ci, k) {
      var pressed = q.type === 'multi' ? (Array.isArray(it.ans) && it.ans.indexOf(ci) >= 0) : it.ans === ci;
      var cls = 'choice';
      if (locked) {
        var right = q.type === 'multi' ? q.a.indexOf(ci) >= 0 : q.a === ci;
        if (right) cls += ' correct'; else if (pressed) cls += ' wrong';
      }
      return '<button class="' + cls + '" aria-pressed="' + pressed + '" data-act="choose" data-c="' + ci + '"' + (locked ? ' disabled' : '') + '><span class="key">' + keys[k] + '</span><span class="choice-body">' + tex(q.c[ci]) + '</span></button>';
    }).join('') + '</div>';
  }
  function viewSubmitReview(s) {
    var sec = sessionSection(s);
    var idx = []; for (var i = sec[0]; i < sec[1]; i++) idx.push(i);
    var unanswered = idx.filter(function (i) { var a = s.items[i].ans; return a === null || a === '' || (Array.isArray(a) && !a.length); });
    var flagged = idx.filter(function (i) { return s.items[i].flag; });
    var last = s.section === s.sections.length - 1;
    return '<div class="page"><div class="session-head"><div><div class="eyebrow">' + esc(s.title) + '</div><b>Review ' + (s.sections.length > 1 ? 'section ' + (s.section + 1) : 'before submitting') + '</b></div>' + (s.timed ? '<span class="timer" data-timer>' + fmtDur(timeLeft(s)) + '</span>' : '') + '</div>' +
      '<section class="card stack"><div class="row"><span class="chip ' + (unanswered.length ? 'warn' : 'good') + '">' + plural(unanswered.length, 'unanswered question') + '</span><span class="chip">' + plural(flagged.length, 'flagged') + '</span></div>' +
      (unanswered.length ? '<p class="small muted" style="margin:0">There is no penalty for guessing. Fill every blank before you submit.</p>' : '') +
      '<div class="navgrid">' + idx.map(function (i) {
        var x = s.items[i], cls = [];
        if (x.ans !== null && x.ans !== '' && !(Array.isArray(x.ans) && !x.ans.length)) cls.push('ans');
        if (x.flag) cls.push('flag');
        return '<button class="' + cls.join(' ') + '" data-act="jump" data-i="' + i + '">' + (i + 1) + '</button>';
      }).join('') + '</div>' +
      '<div class="row"><button class="btn" data-act="back-to-q">Return to questions</button><button class="btn primary" data-act="submit-section">' + (last ? 'Submit and see results' : 'Submit section ' + (s.section + 1)) + '</button></div>' +
      (!last ? '<p class="small muted" style="margin:0">After you submit section 1 you cannot return to it.</p>' : '') + '</section></div>';
  }
  function viewBreak(s) {
    return '<div class="page"><section class="card stack" style="text-align:center;align-items:center;padding:32px"><div class="eyebrow">Section 1 submitted</div><h1>Scheduled break</h1>' +
      '<div class="timer" style="font-size:2.4rem" data-break>' + fmtDur(s.breakEndsAt - now()) + '</div>' +
      '<p class="muted" style="max-width:48ch">The break does not use exam time. You have ' + fmtDur(s.remainingMs) + ' left for section 2. Stand up, drink water, look away from the screen.</p>' +
      '<button class="btn primary" data-act="end-break">Start section 2 now</button></section></div>';
  }

  // ---------- Results
  function viewResult(args) {
    var r = S.results.filter(function (x) { return x.id === args[0]; })[0];
    if (!r) return '<div class="page"><div class="empty">That result is no longer stored.</div></div>';
    var p = pct(r.score, r.total);
    var h = '<div class="page"><div class="row"><button class="btn small ghost" data-act="nav" data-to="today">← Today</button></div>' +
      '<header class="hero"><div class="countdown"><span class="n num">' + p + '%</span><span class="u">' + r.score + ' of ' + r.total + ' correct</span></div>' +
      '<div class="stack"><div class="eyebrow">' + esc(new Date(r.ts).toLocaleString()) + ' · ' + fmtDur(r.secs * 1000) + '</div><h1>' + esc(r.title) + '</h1>' +
      '<div class="row">' + (p >= 70 ? '<span class="chip good">At or above the 70% target</span>' : p >= 55 ? '<span class="chip warn">Close: aim for 70%</span>' : '<span class="chip bad">Below target: review the misses below</span>') + '</div></div></header>';
    var rows = Object.keys(r.byTopic).map(function (t) { return [t, r.byTopic[t][0], r.byTopic[t][1]]; }).sort(function (a, b) { return a[1] / a[2] - b[1] / b[2]; });
    h += '<section class="card"><h2>By topic</h2><div class="table-wrap"><table><thead><tr><th>Topic</th><th class="num">Score</th><th style="width:40%">Accuracy</th></tr></thead><tbody>' + rows.map(function (x) {
      var a = pct(x[1], x[2]);
      return '<tr><td>' + esc(FE.topicById(x[0]).name) + '</td><td class="num">' + x[1] + '/' + x[2] + '</td><td><span class="bar' + (a < 70 ? ' low' : '') + '"><i style="width:' + a + '%"></i><b></b></span></td></tr>';
    }).join('') + '</tbody></table></div></section>';
    var missed = r.items ? r.items.filter(function (it) { return !it.ok; }) : [];
    h += '<section class="row">' + (missed.length ? '<button class="btn primary" data-act="redo" data-id="' + r.id + '">Redo the ' + plural(missed.length, 'missed question') + '</button>' : '') +
      (r.kind === 'mock' ? '<button class="btn" data-act="mark-mockreview" data-id="' + r.id + '">Mark this mock reviewed</button>' : '') +
      '<button class="btn" data-act="nav" data-to="today">Back to today</button></section>';
    if (r.items) {
      h += '<section class="stack"><h2>Every question</h2>' + r.items.map(function (it, i) {
        var q = resolve(it.ref);
        if (!q) return '';
        return '<details class="card"' + (!it.ok ? ' open' : '') + '><summary class="row between" style="cursor:pointer"><span><b class="num">' + (i + 1) + '.</b> <span class="chip">' + esc(FE.topicById(q.t).short) + '</span> ' + (it.flag ? '<span class="chip warn">Flagged</span> ' : '') + '</span><span class="verdict ' + (it.ok ? 'ok' : 'no') + '">' + (it.ok ? 'Correct' : 'Missed') + '</span></summary>' +
          '<div class="stack" style="margin-top:10px"><div>' + tex(q.q) + '</div><div class="small"><b>Your answer:</b> ' + answerText(q, it.ans) + '</div><div class="small"><b>Correct:</b> ' + correctText(q) + '</div>' +
          '<div class="solution small">' + tex(q.s) + (q.k ? '<div class="muted" style="margin-top:6px">Handbook search: <code>' + esc(q.k) + '</code></div>' : '') + '</div></div></details>';
      }).join('') + '</section>';
    }
    return h + '</div>';
  }

  // ---------- Equations
  var eqState = { q: '', topic: 'all', hide: false, revealed: {} };
  function viewEquations() {
    var q = eqState.q.trim().toLowerCase();
    var secs = FE.EQUATIONS.filter(function (s) { return eqState.topic === 'all' || s.topic === eqState.topic; });
    var total = FE.EQUATIONS.reduce(function (a, s) { return a + s.items.length; }, 0);
    var h = '<div class="page"><div><div class="eyebrow">' + total + ' formulas · every E&amp;C knowledge area</div><h1>Equation sheet</h1></div>' +
      '<p class="muted" style="margin:0">On exam day you get only the NCEES FE Reference Handbook PDF. Use this sheet to learn the formulas, then practice finding each one in the handbook by searching its name.</p>' +
      '<section class="card stack"><div class="row"><input type="search" id="eq-q" data-act="eq-q" placeholder="Search formulas (e.g. slip, VSWR, Thevenin)" value="' + esc(eqState.q) + '" style="flex:1;min-width:200px">' +
      '<select id="eq-t" data-act="eq-t"><option value="all">All topics</option>' + [{ id: 'general', short: 'Constants' }].concat(FE.TOPICS).map(function (t) { return '<option value="' + t.id + '"' + (eqState.topic === t.id ? ' selected' : '') + '>' + esc(t.short) + '</option>'; }).join('') + '</select>' +
      '<button class="btn chip-toggle" aria-pressed="' + eqState.hide + '" data-act="eq-hide">' + (eqState.hide ? 'Quiz mode on: tap to reveal' : 'Quiz yourself') + '</button></div></section>';
    var shown = 0;
    secs.forEach(function (s, si) {
      var items = s.items.filter(function (e) { return !q || (e[0] + ' ' + s.title + ' ' + e[1]).toLowerCase().indexOf(q) >= 0; });
      if (!items.length) return;
      shown += items.length;
      h += '<section class="stack"><h2>' + esc(s.title) + '</h2><div class="eq-list">' + items.map(function (e) {
        var key = s.title + '|' + e[0];
        var hidden = eqState.hide && !eqState.revealed[key];
        return '<div class="eq-item' + (hidden ? ' hidden-eq' : '') + '" data-act="eq-reveal" data-key="' + esc(key) + '"><span class="lbl">' + esc(e[0]) + '</span><span class="f">' + texOne(e[1], false) + '</span></div>';
      }).join('') + '</div></section>';
    });
    if (!shown) h += '<div class="empty">No formula matches “' + esc(eqState.q) + '”.</div>';
    return h + '</div>';
  }

  // ---------- Library
  var libFilter = 'all';
  function viewLibrary() {
    var kinds = [['official', 'Official NCEES'], ['free', 'Free textbooks'], ['video', 'Free courses and lectures'], ['reference', 'Standard textbooks']];
    var h = '<div class="page"><div><div class="eyebrow">Where to go deeper</div><h1>Textbooks and references</h1></div>' +
      '<div class="row">' + [{ id: 'all', short: 'All' }].concat(FE.TOPICS).map(function (t) { return '<button class="chip chip-toggle" aria-pressed="' + (libFilter === t.id) + '" data-act="lib-f" data-topic="' + t.id + '">' + esc(t.short) + '</button>'; }).join('') + '</div>';
    kinds.forEach(function (k) {
      var items = FE.LIBRARY.filter(function (b) { return b.kind === k[0] && (libFilter === 'all' || b.topics.indexOf(libFilter) >= 0 || b.topics.indexOf('all') >= 0); });
      if (!items.length) return;
      h += '<section class="stack"><h2>' + k[1] + '</h2><div class="grid2">' + items.map(function (b) {
        return '<article class="card stack" style="gap:6px"><h3>' + (b.url ? '<a href="' + esc(b.url) + '" target="_blank" rel="noopener">' + esc(b.title) + ' ↗</a>' : esc(b.title)) + '</h3><div class="small muted">' + esc(b.author) + '</div><p class="small" style="margin:0">' + esc(b.note) + '</p><div class="row">' +
          b.topics.map(function (t) { return '<span class="chip">' + esc(t === 'all' ? 'All topics' : FE.topicById(t).short) + '</span>'; }).join('') + '</div></article>';
      }).join('') + '</div></section>';
    });
    h += '<section class="card"><h2>Exam-day checklist</h2><ul>' + FE.EXAM_DAY.map(function (x) { return '<li style="margin-top:.35em">' + esc(x) + '</li>'; }).join('') + '</ul></section>';
    return h + '</div>';
  }

  // ---------- Progress
  function viewProgress() {
    var total = S.attempts.length;
    var recent = S.attempts.slice(-200), ok = recent.reduce(function (a, x) { return a + x[2]; }, 0);
    var prog = planProgress();
    var graded = S.results.filter(function (r) { return ['diagnostic', 'quiz', 'mock', 'final', 'review'].indexOf(r.kind) >= 0; });
    var h = '<div class="page"><div><div class="eyebrow">Where you stand</div><h1>Progress</h1></div>' +
      '<section class="grid3">' +
      stat(total ? pct(ok, recent.length) + '%' : '—', 'accuracy, last ' + Math.min(200, total) + ' questions') +
      stat(String(total), 'questions answered') +
      stat(pct(prog.done, prog.total) + '%', 'of the plan complete') +
      stat(String(streak()), 'day study streak') +
      '</section>';
    h += '<section class="card"><h2>Quiz and mock scores</h2>' + (graded.length ? historyChart(graded) + '<details style="margin-top:10px"><summary class="small">Table view</summary>' + resultsTable(graded.slice().reverse()) + '</details>' : '<p class="muted">Take the diagnostic or a weekly quiz and your scores will chart here.</p>') + '</section>';
    var st = topicStats();
    var ranked = FE.TOPICS.slice().sort(function (a, b) { return st[b.id].priority - st[a.id].priority; });
    h += '<section class="card"><h2>Where the points are</h2><p class="small muted">Ranked by exam weight × how often you miss. The top rows are the best use of your next hour.</p><div class="table-wrap"><table><thead><tr><th>#</th><th>Topic</th><th class="num">On exam</th><th class="num">Answered</th><th class="num">Accuracy</th><th></th></tr></thead><tbody>' +
      ranked.map(function (t, i) {
        var b = st[t.id];
        return '<tr><td class="num">' + (i + 1) + '</td><td>' + esc(t.name) + '</td><td class="num">' + t.min + '–' + t.max + '</td><td class="num">' + b.n + '</td><td class="num">' + (b.acc === null ? '—' : '<span class="chip ' + (b.acc >= 0.7 ? 'good' : 'warn') + '">' + Math.round(b.acc * 100) + '%</span>') + '</td><td><button class="btn small" data-act="topic-practice" data-topic="' + t.id + '">Practice</button></td></tr>';
      }).join('') + '</tbody></table></div></section>';
    h += '<section class="card"><h2>Topic readiness</h2>' + readiness() + '</section>';
    return h + '</div>';
  }
  function stat(big, label) { return '<div class="card"><div class="countdown"><span class="n num" style="font-size:2.6rem">' + esc(big) + '</span></div><div class="small muted">' + esc(label) + '</div></div>'; }
  function historyChart(list) {
    var W = 640, H = 200, L = 36, Rr = 12, T = 12, B = 26;
    var n = list.length;
    var x = function (i) { return n === 1 ? L + (W - L - Rr) / 2 : L + i * (W - L - Rr) / (n - 1); };
    var y = function (v) { return T + (100 - v) * (H - T - B) / 100; };
    var pts = list.map(function (r, i) { return [x(i), y(pct(r.score, r.total)), r]; });
    var grid = [0, 25, 50, 75, 100].map(function (v) { return '<line class="gridline" x1="' + L + '" x2="' + (W - Rr) + '" y1="' + y(v) + '" y2="' + y(v) + '"/><text class="axis-label" x="' + (L - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + v + '%</text>'; }).join('');
    var target = '<line class="target" x1="' + L + '" x2="' + (W - Rr) + '" y1="' + y(70) + '" y2="' + y(70) + '"/><text class="axis-label" x="' + (W - Rr) + '" y="' + (y(70) + 14) + '" text-anchor="end">70% target</text>';
    var path = pts.length > 1 ? '<path class="series" d="M' + pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join('L') + '"/>' : '';
    var dots = pts.map(function (p, i) {
      var d = new Date(p[2].ts);
      var tip = esc(p[2].title) + ' · ' + (d.getMonth() + 1) + '/' + d.getDate() + ' · ' + p[2].score + '/' + p[2].total + ' (' + pct(p[2].score, p[2].total) + '%)';
      return '<circle class="dot" cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="4.5"/><circle class="hit" cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="14" data-tip="' + tip + '" data-act="nav" data-to="result-' + p[2].id + '"/>';
    }).join('');
    var xl = '<text class="axis-label" x="' + L + '" y="' + (H - 6) + '">' + esc(new Date(list[0].ts).toLocaleDateString()) + '</text>' + (n > 1 ? '<text class="axis-label" x="' + (W - Rr) + '" y="' + (H - 6) + '" text-anchor="end">' + esc(new Date(list[n - 1].ts).toLocaleDateString()) + '</text>' : '');
    return '<div class="chart" id="hist"><svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Score history">' + grid + target + path + dots + xl + '</svg><div class="tooltip" hidden></div></div>';
  }

  // ---------- Error log
  function viewErrors() {
    var open = S.errors.filter(function (e) { return !e.resolved; }).slice().reverse();
    var fixed = S.errors.filter(function (e) { return e.resolved; }).slice(-20).reverse();
    var h = '<div class="page"><div><div class="eyebrow">Every miss, until you get it right</div><h1>Error log</h1></div>' +
      '<p class="muted" style="margin:0">Missed questions land here automatically. Answer one correctly on a redo and it moves to Fixed. This list is your final-review material.</p>';
    h += '<section class="row"><button class="btn primary" data-act="quick" data-id="errors"' + (open.length ? '' : ' disabled') + '>Redo open misses (' + Math.min(open.length, 25) + ')</button></section>';
    h += '<section class="stack"><h2>Open (' + open.length + ')</h2>' + (open.length ? open.map(errItem).join('') : '<div class="card empty">No open misses.</div>') + '</section>';
    if (fixed.length) h += '<section class="stack"><h2>Fixed recently</h2>' + fixed.map(errItem).join('') + '</section>';
    return h + '</div>';
  }
  function errItem(e) {
    var q = resolve(e.ref);
    if (!q) return '';
    return '<details class="card"><summary class="row between" style="cursor:pointer"><span class="row"><span class="chip">' + esc(FE.topicById(q.t).short) + '</span>' + (e.misses > 1 ? '<span class="chip warn">Missed ' + e.misses + '×</span>' : '') + (e.resolved ? '<span class="chip good">Fixed</span>' : '') + '</span><span class="small muted">' + esc(new Date(e.ts).toLocaleDateString()) + '</span></summary>' +
      '<div class="stack" style="margin-top:10px"><div>' + tex(q.q) + '</div><div class="small"><b>Answer:</b> ' + correctText(q) + '</div><div class="solution small">' + tex(q.s) + (q.k ? '<div class="muted" style="margin-top:6px">Handbook search: <code>' + esc(q.k) + '</code></div>' : '') + '</div>' +
      (e.resolved ? '' : '<div><button class="btn small" data-act="err-resolve" data-ref="' + esc(e.ref) + '">Mark understood</button></div>') + '</div></details>';
  }

  // ---------- Settings
  var importText = '';
  function viewSettings() {
    var h = '<div class="page"><div><div class="eyebrow">Your exam, your plan</div><h1>Settings</h1></div>';
    h += '<section class="card stack"><h2>Exam</h2><div class="row"><div class="field"><label for="set-exam">Exam date</label><input type="date" id="set-exam" value="' + esc(S.settings.examDate) + '"></div>' +
      '<div class="field"><label>Plan runs</label><div class="num" style="padding:8px 0">' + esc(D.pretty(S.plan.start, true)) + ' → ' + esc(D.pretty(D.addDays(S.settings.examDate, -1), true)) + '</div></div></div>' +
      '<div class="row"><button class="btn primary" data-act="save-exam">Save date and rebuild plan</button></div>' +
      '<p class="small muted" style="margin:0">Rebuilding keeps everything you finished and spreads the rest over the days left.</p></section>';
    h += '<section class="card stack"><h2>Morning reminders</h2><p style="margin:0">Claude sends your reminder every morning at <b>7:00 AM Pacific</b> as a phone notification and email, with that day\'s topics, the formula to know cold, and a push to get started. The same message is on the Today page.</p>' +
      '<p class="small muted" style="margin:0">If you change the exam date or rebuild the plan, ask Claude to update the reminder schedule so it matches.</p>' +
      '<div class="row"><button class="btn" data-act="ics">Download calendar reminders (.ics)</button></div><p class="small muted" style="margin:0" id="ics-note">Adds a 7:00 AM calendar alert for every study day as a backup.</p></section>';
    h += '<section class="card stack"><h2>Appearance</h2><div class="row">' + ['system', 'light', 'dark'].map(function (t) { return '<button class="chip chip-toggle" aria-pressed="' + (S.settings.theme === t) + '" data-act="theme" data-theme="' + t + '">' + t[0].toUpperCase() + t.slice(1) + '</button>'; }).join('') + '</div></section>';
    h += '<section class="card stack"><h2>Backup</h2><p class="small muted" style="margin:0" id="sync-status-2">' + esc(Sync.label()) + '. Export a backup before clearing browser data or switching browsers.</p>' +
      '<div class="row"><button class="btn" data-act="export">Export progress</button><button class="btn" data-act="copy-export">Copy progress to clipboard</button></div>' +
      '<div class="field"><label for="imp">Import: paste an exported backup</label><textarea id="imp" rows="3" data-act="imp">' + esc(importText) + '</textarea></div>' +
      '<div class="row"><button class="btn" data-act="import">Import backup</button></div></section>';
    h += '<section class="card stack"><h2>Start over</h2>' + confirmBlock('reset', 'Erase all progress', 'This deletes every answer, score, and plan checkmark on this device and in your synced copy. It cannot be undone.') + '</section>';
    return h + '</div>';
  }

  // ------------------------------------------------------------------ render
  var mounted = false;
  function render() {
    applyTheme();
    if (!mounted) { document.getElementById('app').innerHTML = shell(); mounted = true; }
    else refreshShell();
    var r = route();
    var v = {
      today: viewToday, plan: viewPlan, learn: viewLearn, lesson: viewLesson, practice: viewPractice, quizzes: viewQuizzes,
      mock: viewMock, session: viewSession, result: viewResult, equations: viewEquations, library: viewLibrary,
      progress: viewProgress, errors: viewErrors, settings: viewSettings
    }[r.name] || viewToday;
    var main = document.getElementById('view');
    main.innerHTML = v(r.args);
    var active = r.name === 'lesson' ? 'learn' : r.name === 'session' ? (S.session && S.session.kind === 'mock' ? 'mock' : 'practice') : r.name === 'result' ? 'progress' : r.name;
    document.querySelectorAll('[data-act="nav"][data-to]').forEach(function (b) {
      if (b.closest('#view')) return;
      if (b.dataset.to === active) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
    });
    if (lastRendered !== r.raw) { window.scrollTo(0, 0); lastRendered = r.raw; }
    bindChart();
  }
  var lastRendered = null;
  function refreshShell() {
    document.getElementById('rail').innerHTML = railInner();
    document.getElementById('top-chip').innerHTML = topChip();
  }
  var hostTheme;
  function applyTheme() {
    var root = document.documentElement, t = S.settings.theme;
    if (hostTheme === undefined) hostTheme = root.getAttribute('data-theme');
    if (t === 'light' || t === 'dark') root.setAttribute('data-theme', t);
    else if (hostTheme) root.setAttribute('data-theme', hostTheme);
    else root.removeAttribute('data-theme');
  }
  function bindChart() {
    var c = document.getElementById('hist');
    if (!c) return;
    var tip = c.querySelector('.tooltip');
    c.addEventListener('pointerover', function (e) {
      var t = e.target.closest('[data-tip]');
      if (!t) return;
      var box = c.getBoundingClientRect(), b = t.getBoundingClientRect();
      tip.textContent = t.getAttribute('data-tip');
      tip.style.left = (b.left + b.width / 2 - box.left) + 'px';
      tip.style.top = (b.top + b.height / 2 - box.top) + 'px';
      tip.hidden = false;
    });
    c.addEventListener('pointerout', function (e) { if (e.target.closest('[data-tip]')) tip.hidden = true; });
  }

  // ------------------------------------------------------------------ actions
  function onClick(e) {
    var t = e.target.closest('[data-act]');
    if (!t || t.tagName === 'SELECT' || t.tagName === 'INPUT' || t.tagName === 'TEXTAREA') return;
    if (t.disabled) return;
    var a = t.dataset.act, s = S.session;
    switch (a) {
      case 'nav': closeSheet(); go(t.dataset.to); break;
      case 'more': openSheet(); break;
      case 'sheet-close': closeSheet(); break;
      case 'lesson': go('lesson-' + t.dataset.topic + '-' + t.dataset.part); break;
      case 'read': S.lessonRead[t.dataset.unit] = now(); bumpActivity(1); save(); toast('Lesson marked read.'); render(); break;
      case 'unit-practice': startUnitPractice(t.dataset.unit); break;
      case 'task': {
        var task = allTasks().filter(function (x) { return x.task.id === t.dataset.id; })[0];
        if (task) startTask(task.task, task.day.date);
        break;
      }
      case 'mark': S.done[t.dataset.id] = now(); save(); render(); break;
      case 'confirm-open': pendingConfirm = t.dataset.id; render(); break;
      case 'confirm-no': pendingConfirm = null; render(); break;
      case 'confirm-yes': {
        var id = t.dataset.id; pendingConfirm = null;
        if (id === 'rebuild') { rebuildPlan(); toast('Plan rebuilt from today.'); render(); }
        else if (id === 'abandon') abandonSession();
        else if (id === 'reset') { S = fresh(); save(); Sync.write(); toast('All progress erased.'); go('today'); }
        break;
      }
      case 'ptopic': {
        var tp = t.dataset.topic, i = practiceSel.topics.indexOf(tp);
        if (i >= 0) practiceSel.topics.splice(i, 1); else practiceSel.topics.push(tp);
        render(); break;
      }
      case 'pclear': practiceSel.topics = []; render(); break;
      case 'pstart': {
        var w = {};
        (practiceSel.topics.length ? practiceSel.topics : FE.TOPICS.map(function (x) { return x.id; })).forEach(function (id2) { w[id2] = topicMid(FE.topicById(id2)); });
        var n = practiceSel.n;
        startSession({ kind: 'custom', title: 'Custom set: ' + (practiceSel.topics.length ? practiceSel.topics.map(function (x) { return FE.topicById(x).short; }).join(', ') : 'all topics'), mode: practiceSel.mode, minutes: practiceSel.mode === 'exam' ? Math.round(n * PACE_MS / 60000) : 0, refs: buildSet(allocate(n, w), { genShare: 0.35 }) });
        break;
      }
      case 'quick': quickStart(t.dataset.id); break;
      case 'topic-practice': {
        var al = {}; al[t.dataset.topic] = 15;
        startSession({ kind: 'custom', title: 'Practice: ' + FE.topicById(t.dataset.topic).name, mode: 'practice', refs: buildSet(al, { genShare: 0.35 }) });
        break;
      }
      case 'mock': startMock(+t.dataset.size); break;
      // session controls
      case 'choose': {
        if (!s) break;
        var it = s.items[s.idx], q = resolve(it.ref), c = +t.dataset.c;
        if (q.type === 'multi') {
          var arr = Array.isArray(it.ans) ? it.ans.slice() : [];
          var k = arr.indexOf(c); if (k >= 0) arr.splice(k, 1); else arr.push(c);
          setAnswer(s.idx, arr);
        } else setAnswer(s.idx, c);
        render(); break;
      }
      case 'check': checkCurrent(); break;
      case 'next': moveTo(s.idx + 1); break;
      case 'prev': moveTo(s.idx - 1); break;
      case 'jump': if (s) { s.stage = 'q'; moveTo(+t.dataset.i); } break;
      case 'flag': if (s) { s.items[s.idx].flag = !s.items[s.idx].flag; save(); render(); } break;
      case 'toggle-grid': showGrid = !showGrid; render(); break;
      case 'to-review': if (s) { s.stage = 'review'; save(); render(); } break;
      case 'back-to-q': if (s) { s.stage = 'q'; save(); render(); } break;
      case 'submit-section': submitSection(); break;
      case 'end-break': endBreak(); break;
      case 'finish': finishSession(); break;
      case 'redo': {
        var r = S.results.filter(function (x) { return x.id === t.dataset.id; })[0];
        if (r && r.items) startSession({ kind: 'errors', title: 'Redo: ' + r.title, mode: 'practice', refs: r.items.filter(function (x) { return !x.ok; }).map(function (x) { return x.ref; }) });
        break;
      }
      case 'mark-mockreview': {
        var mr = allTasks().filter(function (x) { return x.task.kind === 'mockreview'; });
        var r2 = S.results.filter(function (x) { return x.id === t.dataset.id; })[0];
        var match = mr.filter(function (x) { return r2 && x.task.mock === r2.taskId; })[0] || mr.filter(function (x) { return !taskDone(x.task); })[0];
        if (match) { S.done[match.task.id] = now(); save(); toast('Mock review checked off.'); } else toast('No mock review task in the plan.');
        render(); break;
      }
      case 'err-resolve': {
        S.errors.forEach(function (e2) { if (e2.ref === t.dataset.ref) { e2.resolved = true; e2.fixedTs = now(); } });
        save(); render(); break;
      }
      case 'eq-hide': eqState.hide = !eqState.hide; eqState.revealed = {}; render(); break;
      case 'eq-reveal': if (eqState.hide) { eqState.revealed[t.dataset.key] = true; t.classList.remove('hidden-eq'); } break;
      case 'lib-f': libFilter = t.dataset.topic; render(); break;
      case 'theme': S.settings.theme = t.dataset.theme; save(); render(); break;
      case 'save-exam': {
        var v = document.getElementById('set-exam').value;
        if (!/^\d{4}-\d{2}-\d{2}$/.test(v)) { toast('Pick a valid date.'); break; }
        if (D.diffDays(today(), v) <= 0) { toast('The exam date has to be after today.'); break; }
        S.settings.examDate = v; rebuildPlan(); toast('Plan rebuilt for ' + D.pretty(v, true) + '.'); render(); break;
      }
      case 'ics': downloadICS(); break;
      case 'export': exportProgress(); break;
      case 'copy-export': copyText(JSON.stringify(S)); break;
      case 'import': importProgress(); break;
    }
  }
  function onInput(e) {
    var t = e.target, a = t.dataset && t.dataset.act;
    if (!a) return;
    if (a === 'num' && S.session) setAnswer(S.session.idx, t.value.trim());
    if (a === 'eq-q') {
      eqState.q = t.value;
      var pos = t.selectionStart;
      render();
      var inp = document.getElementById('eq-q');
      if (inp) { inp.focus(); try { inp.setSelectionRange(pos, pos); } catch (x) { /* ignore */ } }
    }
    if (a === 'imp') importText = t.value;
  }
  function onChange(e) {
    var t = e.target, a = t.dataset && t.dataset.act;
    if (a === 'pn') { practiceSel.n = +t.value; }
    if (a === 'pmode') { practiceSel.mode = t.value; }
    if (a === 'eq-t') { eqState.topic = t.value; render(); }
  }
  function onKey(e) {
    if (route().name !== 'session' || !S.session || S.session.stage !== 'q') return;
    if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.tagName === 'SELECT')) {
      if (e.key === 'Enter' && S.session.mode === 'practice') { e.preventDefault(); S.session.items[S.session.idx].checked ? moveTo(S.session.idx + 1) : checkCurrent(); }
      return;
    }
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    var s = S.session, it = s.items[s.idx], q = resolve(it.ref), k = e.key.toUpperCase();
    var n = 'ABCDEFGH'.indexOf(k);
    if (n >= 0 && k.length === 1 && it.order && n < it.order.length && !it.checked) {
      var c = it.order[n];
      if (q.type === 'multi') { var arr = Array.isArray(it.ans) ? it.ans.slice() : []; var j = arr.indexOf(c); if (j >= 0) arr.splice(j, 1); else arr.push(c); setAnswer(s.idx, arr); }
      else setAnswer(s.idx, c);
      render(); e.preventDefault(); return;
    }
    if (e.key === 'Enter' && s.mode === 'practice') { e.preventDefault(); it.checked ? (s.idx < s.items.length - 1 ? moveTo(s.idx + 1) : finishSession()) : checkCurrent(); return; }
    if (e.key === 'ArrowRight') { e.preventDefault(); moveTo(s.idx + 1); }
    if (e.key === 'ArrowLeft') { e.preventDefault(); moveTo(s.idx - 1); }
    if (k === 'F' && s.mode === 'exam') { it.flag = !it.flag; save(); render(); }
  }
  function moveTo(i) {
    var s = S.session;
    if (!s) return;
    var sec = sessionSection(s);
    if (i < sec[0]) return;
    if (i >= sec[1]) { if (s.mode === 'exam') { s.stage = 'review'; save(); render(); } else finishSession(); return; }
    s.idx = i; s.stage = 'q';
    save();
    render();
    window.scrollTo(0, 0);
  }
  function checkCurrent() {
    var s = S.session;
    if (!s) return;
    var it = s.items[s.idx];
    if (it.checked) return;
    if (it.ans === null || it.ans === '' || (Array.isArray(it.ans) && !it.ans.length)) { toast('Pick an answer first, or skip.'); return; }
    it.checked = true;
    recordAttempt(it, s.kind);
    bumpActivity(1);
    save();
    render();
  }
  function submitSection() {
    var s = S.session;
    if (!s) return;
    if (s.section < s.sections.length - 1) {
      s.section++;
      s.lockedBefore = s.sections[s.section][0];
      s.idx = s.sections[s.section][0];
      s.remainingMs = s.endsAt - now();
      s.endsAt = 0;
      s.stage = 'break';
      s.breakEndsAt = now() + 25 * 60000;
      save(); render();
    } else finishSession();
  }
  function endBreak() {
    var s = S.session;
    if (!s || s.stage !== 'break') return;
    s.endsAt = now() + s.remainingMs;
    s.stage = 'q';
    save(); render();
  }
  function quickStart(id) {
    if (id === 'weak') return startWeakSet(null);
    if (id === 'mixed') return startSession({ kind: 'custom', title: 'Mixed 20', mode: 'practice', refs: buildSet(FE.mockAllocation(20), { genShare: 0.35 }) });
    if (id === 'errors') {
      var refs = S.errors.filter(function (e) { return !e.resolved; }).slice(-25).map(function (e) { return e.ref; });
      if (!refs.length) return toast('No open misses to redo.');
      return startSession({ kind: 'errors', title: 'Error log redo', mode: 'practice', refs: shuffle(refs, FE.rng(nextSeed())) });
    }
    if (id === 'last7') {
      var d0 = today(), parts = {}, w = {};
      S.plan.days.forEach(function (d) {
        var diff = D.diffDays(d.date, d0);
        if (diff < 0 || diff > 7) return;
        d.tasks.forEach(function (t) { if (t.kind === 'unit') { var u = FE.unitById(t.unit); (parts[u.topic] = parts[u.topic] || []).push(u.part); } });
      });
      if (!Object.keys(parts).length) { FE.TOPICS.forEach(function (t) { w[t.id] = topicMid(t); }); parts = null; }
      else Object.keys(parts).forEach(function (t) { w[t] = topicMid(FE.topicById(t)); });
      return startSession({ kind: 'quiz', title: 'Quiz: last 7 days', mode: 'exam', minutes: Math.round(20 * PACE_MS / 60000), refs: buildSet(allocate(20, w), { parts: parts, genShare: 0.35 }) });
    }
  }
  function openSheet() {
    var items = [['plan', 'Study plan'], ['quizzes', 'Weekly quizzes'], ['equations', 'Equation sheet'], ['library', 'Textbooks'], ['progress', 'Progress'], ['errors', 'Error log'], ['settings', 'Settings'], ['learn', 'Lessons']];
    document.getElementById('sheet-root').innerHTML = '<div class="sheet-backdrop" data-act="sheet-close"><div class="sheet" role="menu">' + items.map(function (x) { return '<button data-act="nav" data-to="' + x[0] + '">' + x[1] + '</button>'; }).join('') + '</div></div>';
  }
  function closeSheet() { var r = document.getElementById('sheet-root'); if (r) r.innerHTML = ''; }

  // ------------------------------------------------------------------ files
  function saveFile(name, data, mime, noteId) {
    var note = noteId && document.getElementById(noteId);
    var viaBlob = function () {
      try {
        var url = URL.createObjectURL(new Blob([data], { type: mime }));
        var a = document.createElement('a'); a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
      } catch (e) { toast('Could not save the file here.'); }
    };
    if (window.claude && typeof window.claude.use === 'function') {
      window.claude.use('downloads').then(function (dl) {
        if (!dl) { viaBlob(); return; }
        dl.save({ filename: name, data: data }).then(function () { toast('Saved ' + name); }).catch(function (e) {
          if (e && e.code === 'declined') return;
          if (e && (e.code === 'rejected_extension' || e.code === 'extension_not_enabled') && note) {
            note.textContent = 'This viewer cannot save calendar files. Your 7:00 AM reminders already come from Claude; for calendar alerts, open fe-study/reminders.ics from the GitHub repository.';
            return;
          }
          toast('Could not save the file here.');
        });
      });
    } else viaBlob();
  }
  function downloadICS() { saveFile('fe-lock-in-reminders.ics', FE.buildICS(S.plan, { time: S.settings.reminder }), 'text/calendar', 'ics-note'); }
  function exportProgress() { saveFile('fe-lock-in-backup-' + today() + '.json', JSON.stringify(S), 'application/json'); }
  function copyText(text) {
    try {
      navigator.clipboard.writeText(text).then(function () { toast('Copied to clipboard.'); }, function () { importText = text; render(); toast('Copy blocked here; the backup is in the import box, select it and copy.'); });
    } catch (e) { importText = text; render(); }
  }
  function importProgress() {
    try {
      var s = JSON.parse(importText);
      if (!s || !s.settings || !s.plan) throw new Error('bad');
      S = normalize(s);
      importText = '';
      save(); Sync.write();
      toast('Backup imported.');
      go('today');
    } catch (e) { toast('That is not an FE Lock-In backup.'); }
  }

  // ------------------------------------------------------------------ timers
  function tick() {
    var s = S && S.session;
    if (s && s.timed) {
      if (s.stage === 'break') {
        var bl = s.breakEndsAt - now();
        document.querySelectorAll('[data-break]').forEach(function (el) { el.textContent = fmtDur(bl); });
        if (bl <= 0) endBreak();
      } else {
        var left = s.endsAt - now();
        document.querySelectorAll('[data-timer]').forEach(function (el) {
          el.textContent = fmtDur(left);
          el.classList.toggle('warn', left < 5 * 60000);
        });
        if (left <= 0) { toast('Time is up. Your answers were submitted.'); finishSession(); }
      }
    } else if (s) {
      document.querySelectorAll('[data-elapsed]').forEach(function (el) { el.textContent = fmtDur(now() - s.startedAt); });
    }
  }

  // ------------------------------------------------------------------ boot
  function boot() {
    var loaded = loadLocal();
    S = normalize(loaded || fresh());
    persistLocal();
    var app = document.getElementById('app');
    app.addEventListener('click', onClick);
    app.addEventListener('input', onInput);
    app.addEventListener('change', onChange);
    document.addEventListener('keydown', onKey);
    window.addEventListener('hashchange', function () { currentRoute = route().raw; render(); });
    render();
    setInterval(tick, 1000);
    Sync.init();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
