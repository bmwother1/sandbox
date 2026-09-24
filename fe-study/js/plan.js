/* Study plan builder and daily morning messages.
   Works in the browser and in Node (tools/ scripts use it to build the
   reminder schedule), so it touches no DOM. */
(function (root) {
  var FE = root.FE = root.FE || {};

  // ---- date helpers on 'YYYY-MM-DD' strings (UTC math, no DST surprises)
  function parse(s) { var p = s.split('-'); return Date.UTC(+p[0], +p[1] - 1, +p[2]); }
  function fmt(ms) { return new Date(ms).toISOString().slice(0, 10); }
  function addDays(s, n) { return fmt(parse(s) + n * 86400000); }
  function diffDays(a, b) { return Math.round((parse(b) - parse(a)) / 86400000); }
  function dow(s) { return new Date(parse(s)).getUTCDay(); } // 0 Sun .. 6 Sat
  var DOW = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function pretty(s, withDow) {
    var d = new Date(parse(s));
    return (withDow ? DOW[d.getUTCDay()].slice(0, 3) + ' ' : '') + MON[d.getUTCMonth()] + ' ' + d.getUTCDate();
  }
  function localToday() {
    var d = new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }
  FE.date = { parse: parse, fmt: fmt, addDays: addDays, diffDays: diffDays, dow: dow, pretty: pretty, today: localToday, DOW: DOW };

  function unitTitle(u) {
    var L = FE.LESSONS && FE.LESSONS[u.topic];
    var part = L && L.parts[u.part];
    var t = FE.topicById(u.topic);
    return t.short + ' ' + (u.part + 1) + '/' + (L ? L.parts.length : '?') + ': ' + (part ? part.title : '');
  }
  FE.unitTitle = unitTitle;
  FE.unitById = function (id) {
    for (var i = 0; i < FE.UNITS.length; i++) if (FE.UNITS[i].id === id) return FE.UNITS[i];
    return null;
  };

  /* Build a day-by-day plan.
     opts.start, opts.exam: 'YYYY-MM-DD'
     opts.units: unit objects still to study (defaults to all)
     opts.skipDiagnostic: true once the diagnostic is done */
  FE.buildPlan = function (opts) {
    var S = opts.start, E = opts.exam;
    var units = (opts.units || FE.UNITS).slice();
    var n = diffDays(S, E);
    var days = [];
    if (n <= 0) return { start: S, exam: E, days: [], built: localToday() };

    var dates = [];
    for (var i = 0; i < n; i++) dates.push(addDays(S, i));
    var type = {};
    if (n >= 3) type[addDays(E, -1)] = 'eve';
    if (n >= 5) type[addDays(E, -2)] = 'final';

    // Full-length mock: a Saturday 4-7 days out when there is one.
    var fullMock = null;
    if (n >= 8) {
      for (var k = 4; k <= 7; k++) {
        var c = addDays(E, -k);
        if (diffDays(S, c) >= 0 && dow(c) === 6) { fullMock = c; break; }
      }
      if (!fullMock) fullMock = addDays(E, -4);
      type[fullMock] = 'mock-full';
      var after = addDays(fullMock, 1);
      if (!type[after]) type[after] = 'mockreview';
    } else if (n >= 5) {
      fullMock = addDays(E, -3);
      type[fullMock] = 'mock-half';
    }

    // Half-length checkpoint mocks on Saturdays, every two weeks back from the full mock.
    var halfMocks = [];
    if (fullMock && n >= 8) {
      var cursor = addDays(fullMock, -7);
      while (diffDays(S, cursor) >= 6) {
        var sat = cursor;
        while (dow(sat) !== 6) sat = addDays(sat, -1);
        if (diffDays(S, sat) < 6) break;
        if (!type[sat]) { type[sat] = 'mock-half'; halfMocks.push(sat); }
        cursor = addDays(sat, -14);
      }
    }

    // Capacity (study units) per day.
    var cap = {};
    dates.forEach(function (d, idx) {
      var t = type[d];
      if (t === 'eve' || t === 'final' || t === 'mock-full' || t === 'mockreview') cap[d] = 0;
      else if (t === 'mock-half') cap[d] = 1;
      else if (idx === 0) cap[d] = 1;
      else if (dow(d) === 0) cap[d] = 1;
      else if (halfMocks.indexOf(addDays(d, -1)) >= 0) cap[d] = 1;
      else cap[d] = 2;
    });

    // Fit every unit before the full mock when possible: raise Saturdays first,
    // then alternate weekdays, to 3 units (then 4 as a last resort).
    function capBefore(limit) {
      return dates.filter(function (d) { return !limit || diffDays(d, limit) > 0; })
        .reduce(function (a, d) { return a + cap[d]; }, 0);
    }
    function raise(maxCap, limit) {
      var cands = dates.filter(function (d, idx) {
        return idx > 0 && !type[d] && dow(d) !== 0 && (!limit || diffDays(d, limit) > 0) && cap[d] >= 2;
      });
      var sats = cands.filter(function (d) { return dow(d) === 6; });
      var wk = cands.filter(function (d) { return dow(d) !== 6; });
      var ordered = sats.concat(wk.filter(function (d, i) { return i % 2 === 0; }), wk.filter(function (d, i) { return i % 2 === 1; }));
      for (var j = 0; j < ordered.length && capBefore(limit) < units.length; j++) {
        if (cap[ordered[j]] < maxCap) cap[ordered[j]]++;
      }
    }
    var limit = type[fullMock] === 'mock-full' ? fullMock : null;
    for (var mc = 3; mc <= 8 && capBefore(limit) < units.length; mc++) raise(mc, limit);
    for (var mc2 = 3; mc2 <= 8 && capBefore(null) < units.length; mc2++) raise(mc2, null);

    // Assign units in order.
    var ui = 0;
    dates.forEach(function (d, idx) {
      var t = type[d] || 'study';
      var day = { date: d, index: idx, type: t, tasks: [] };
      if (idx === 0 && !opts.skipDiagnostic && t === 'study') day.tasks.push({ kind: 'diagnostic', id: 'diag' });
      if (t === 'mock-full') day.tasks.push({ kind: 'mock', id: 'mock:full:' + d, size: 110 });
      if (t === 'mock-half') day.tasks.push({ kind: 'mock', id: 'mock:half:' + d, size: 55 });
      if (t === 'mockreview') day.tasks.push({ kind: 'mockreview', id: 'mockreview:' + d, mock: 'mock:full:' + addDays(d, -1) });
      if (halfMocks.indexOf(addDays(d, -1)) >= 0) day.tasks.push({ kind: 'mockreview', id: 'mockreview:' + d, mock: 'mock:half:' + addDays(d, -1) });
      for (var c2 = 0; c2 < cap[d]; c2++) {
        if (ui < units.length) { day.tasks.push({ kind: 'unit', id: units[ui].id, unit: units[ui].id }); ui++; }
        else day.tasks.push({ kind: 'review', id: 'review:' + d + ':' + c2 });
      }
      if (t === 'final') day.tasks.push({ kind: 'final', id: 'final:' + d });
      if (t === 'eve') day.tasks.push({ kind: 'eve', id: 'eve:' + d });
      days.push(day);
    });
    // Very short runways: anything left goes onto the non-mock days, oldest first.
    var spill = days.filter(function (d) { return d.type === 'study' || d.type === 'final' || d.type === 'mockreview' || d.type === 'mock-half'; });
    if (!spill.length) spill = days.slice(0, 1);
    for (var si = 0; ui < units.length; si++, ui++) {
      var sd = spill[si % spill.length];
      var firstReview = sd.tasks.findIndex(function (t) { return t.kind === 'review'; });
      var task = { kind: 'unit', id: units[ui].id, unit: units[ui].id };
      if (firstReview >= 0) sd.tasks.splice(firstReview, 1, task); else sd.tasks.push(task);
    }

    // Weekly quiz every Sunday (not on the first day or a mock/eve/final day),
    // covering the units scheduled in the six days before it.
    days.forEach(function (day, idx) {
      if (idx === 0 || dow(day.date) !== 0) return;
      if (day.type === 'mock-full' || day.type === 'mock-half' || day.type === 'eve' || day.type === 'final') return;
      var covers = [];
      for (var b = Math.max(0, idx - 6); b <= idx; b++) {
        days[b].tasks.forEach(function (t) { if (t.kind === 'unit') covers.push(t.unit); });
      }
      if (!covers.length) return;
      day.tasks.unshift({ kind: 'quiz', id: 'quiz:' + day.date, covers: covers, week: Math.ceil((idx + 1) / 7) });
    });

    return { start: S, exam: E, days: days, built: localToday() };
  };

  // ---------- morning messages ----------
  var PUSH = [
    'Consistency beats cramming. Show up, do the blocks, check them off.',
    'You do not need to know everything. You need to know where it is in the handbook and how to use it fast.',
    'Every problem you miss today is one you will not miss on the 15th.',
    'Two focused blocks beat six distracted hours. Phone in the other room.',
    'The FE rewards breadth. Easy points count the same as hard ones, so bank them.',
    'Work the problem with the handbook open, the way you will on exam day.',
    'If a problem takes more than 3 minutes, flag it and move on. Train that habit now.',
    'Your job today is small and specific. Do it well.',
    'Behind is fixable. Skipped is not. Start the first block.',
    'Write down every formula you had to look up twice. That list is your final-review sheet.',
    'Aim for 70%+ on practice. The FE is not a perfection exam.',
    'Momentum is built in the first ten minutes. Start with the easiest problem.',
    'Read the question stem last line first: know what they are asking before you calculate.',
    'Units and prefixes lose more points than hard theory. Check them every time.',
    'Rest is part of the plan. Sleep turns today\'s practice into tomorrow\'s recall.',
    'You are building exam stamina as much as knowledge. Finish the full set.',
    'Mistakes on practice are free. Mistakes on exam day cost you.',
    'A pass is a pass. Nobody asks your score. Keep your eye on 110 questions, one at a time.',
    'Keep the calculator you will use on exam day in your hand today.',
    'Do the review first, then the new material. Retention is the whole game.',
    'Three weeks is enough when every day counts. This one counts.',
  ];

  function weightLine(topicId) {
    var t = FE.topicById(topicId);
    var extra = {
      circuits: ' The biggest block on the exam. Every point here matters.',
      math: ' Math shows up everywhere else too, so this pays twice.',
      ethics: ' Nearly free points if you know the NCEES Model Rules.',
      econ: ' Formula-lookup points: learn the factor tables and bank them.',
      prob: ' Quick points once you know the distributions.',
      digital: ' Very pattern-based. Drill it and it becomes automatic.',
      power: ' Three-phase and power-factor problems repeat constantly.',
    }[topicId] || '';
    return t.name + ' is ' + t.min + '-' + t.max + ' of your 110 questions.' + extra;
  }

  FE.morningMessage = function (plan, date, opts) {
    opts = opts || {};
    var E = plan.exam;
    var toGo = diffDays(date, E);
    var total = diffDays(plan.start, E);
    var day = null;
    plan.days.forEach(function (d) { if (d.date === date) day = d; });
    var examPretty = pretty(E, true);
    var lines = [];

    if (toGo === 0) {
      return 'Exam day. You did the work. Eat breakfast, bring your ID and approved calculator, get to the Pearson VUE center 30 minutes early. ' +
        'Pace: about 2 min 55 s per question. Flag and move on after 3 minutes. Take the scheduled break. Go pass the FE.';
    }
    if (toGo < 0) return 'The FE is behind you. Nice work showing up for it.';
    if (!day) return 'FE Electrical and Computer: ' + toGo + ' days to go (' + examPretty + '). Open your study platform and do today\'s blocks.';

    var head = 'Day ' + (day.index + 1) + ' of ' + total + '. ' + toGo + ' day' + (toGo === 1 ? '' : 's') + ' to the FE (' + examPretty + ').';
    lines.push(head);

    var units = day.tasks.filter(function (t) { return t.kind === 'unit'; }).map(function (t) { return FE.unitById(t.unit); });
    var quiz = day.tasks.filter(function (t) { return t.kind === 'quiz'; })[0];
    var mock = day.tasks.filter(function (t) { return t.kind === 'mock'; })[0];
    var mreview = day.tasks.filter(function (t) { return t.kind === 'mockreview'; })[0];
    var reviews = day.tasks.filter(function (t) { return t.kind === 'review'; }).length;
    var diag = day.tasks.some(function (t) { return t.kind === 'diagnostic'; });

    if (day.type === 'eve') {
      lines.push('Tomorrow is the exam. Today is light: skim your error log and the equation sheet, confirm your appointment time and ID, pack your approved calculator. No new material after dinner. Sleep early.');
      return lines.join(' ');
    }
    if (day.type === 'final') {
      lines.push('Final review day. Run the whole equation sheet once, redo every question in your error log, then a short mixed set to stay sharp. Stop by early evening.');
      return lines.join(' ');
    }
    if (mock) {
      lines.push(mock.size === 110
        ? 'FULL MOCK EXAM today: 110 questions, 5 h 20 min, break after question 55. Treat it like the real thing: handbook only, approved calculator, no phone.'
        : 'Checkpoint half-mock today: 55 questions, 2 h 40 min, all topics. Real exam pace, handbook only.');
    }
    if (diag) lines.push('Start with the 20-question diagnostic so the platform learns your weak spots.');
    if (mreview) lines.push('Review every missed and flagged question from your mock first. Add each one to your error log.');
    if (quiz) lines.push('Weekly quiz today: 20 questions on this week\'s material, 58 minutes at exam pace.');
    if (units.length) {
      lines.push('Today you are learning: ' + units.map(unitTitle).join('; ') + '.');
      lines.push(weightLine(units[0].topic));
      var L = FE.LESSONS && FE.LESSONS[units[0].topic];
      var part = L && L.parts[units[0].part];
      if (part && part.recall) lines.push('Formula to know cold: ' + part.recall);
    }
    if (reviews) lines.push(reviews === 1 ? 'Plus one targeted review block on your weakest topics.' : reviews + ' targeted review blocks on your weakest topics.');
    if (opts.behind) lines.push('You have ' + opts.behind + ' unfinished block' + (opts.behind === 1 ? '' : 's') + ' from earlier days. Clear the oldest one first.');
    lines.push(PUSH[day.index % PUSH.length]);
    return lines.join(' ');
  };

  // ---------- calendar (.ics) with a morning alert per day ----------
  function icsEscape(t) {
    return String(t).replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n');
  }
  function utf8len(ch) { var c = ch.codePointAt(0); return c < 0x80 ? 1 : c < 0x800 ? 2 : c < 0x10000 ? 3 : 4; }
  function fold(line) {
    var out = [], cur = '', bytes = 0;
    for (var i = 0; i < line.length; i++) {
      var ch = line[i], b = utf8len(ch);
      if (bytes + b > 73) { out.push(cur); cur = ' '; bytes = 1; }
      cur += ch; bytes += b;
    }
    out.push(cur);
    return out.join('\r\n');
  }
  function shortSummary(day) {
    var t = day.tasks;
    if (day.type === 'mock-full') return 'FE: full mock exam today';
    if (day.type === 'eve') return 'FE tomorrow: light review, pack your bag';
    if (day.type === 'final') return 'FE: final review day';
    var units = t.filter(function (x) { return x.kind === 'unit'; }).map(function (x) { return FE.topicById(FE.unitById(x.unit).topic).short; });
    var uniq = units.filter(function (v, i) { return units.indexOf(v) === i; });
    var extra = [];
    if (t.some(function (x) { return x.kind === 'diagnostic'; })) extra.push('diagnostic');
    if (t.some(function (x) { return x.kind === 'quiz'; })) extra.push('weekly quiz');
    if (t.some(function (x) { return x.kind === 'mock'; })) extra.push('half mock');
    if (t.some(function (x) { return x.kind === 'mockreview'; })) extra.push('mock review');
    if (t.some(function (x) { return x.kind === 'review'; })) extra.push('targeted review');
    return 'FE day ' + (day.index + 1) + ': ' + uniq.concat(extra).join(', ');
  }
  FE.dayHeadline = shortSummary;
  FE.buildICS = function (plan, opts) {
    opts = opts || {};
    var time = (opts.time || '07:00').replace(':', '') + '00';
    var stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
    var L = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//FE Lock-In//Study Plan//EN', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'X-WR-CALNAME:FE Lock-In'];
    var days = plan.days.map(function (d) { return { date: d.date, summary: shortSummary(d) }; });
    days.push({ date: plan.exam, summary: 'FE Electrical and Computer exam today' });
    days.forEach(function (d) {
      var ymd = d.date.replace(/-/g, '');
      L.push('BEGIN:VEVENT', 'UID:fe-lock-in-' + ymd + '@fe-study', 'DTSTAMP:' + stamp,
        'DTSTART:' + ymd + 'T' + time, 'DURATION:PT15M',
        fold('SUMMARY:' + icsEscape(d.summary)), fold('DESCRIPTION:' + icsEscape(FE.morningMessage(plan, d.date))),
        'BEGIN:VALARM', 'ACTION:DISPLAY', 'TRIGGER:PT0M', fold('DESCRIPTION:' + icsEscape(d.summary)), 'END:VALARM', 'END:VEVENT');
    });
    L.push('END:VCALENDAR');
    return L.join('\r\n') + '\r\n';
  };
})(typeof window !== 'undefined' ? window : globalThis);
