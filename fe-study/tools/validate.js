#!/usr/bin/env node
/* Validates the study content: problem bank integrity, generator output over
   many seeds, lesson/problem math parses in KaTeX (if installed), and the
   default study plan. Run: node fe-study/tools/validate.js [--plan] */
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.join(__dirname, '..');
globalThis.window = globalThis;
const files = ['js/data/spec.js', 'js/data/lessons-1.js', 'js/data/lessons-2.js', 'js/data/lessons-3.js', 'js/data/lessons-4.js',
  'js/data/problems-1.js', 'js/data/problems-2.js', 'js/data/problems-3.js', 'js/data/problems-4.js',
  'js/data/generators.js', 'js/data/equations.js', 'js/data/library.js', 'js/plan.js'];
for (const f of files) {
  const p = path.join(root, f);
  if (!fs.existsSync(p)) { console.log('skip (missing):', f); continue; }
  vm.runInThisContext(fs.readFileSync(p, 'utf8'), { filename: f });
}
const FE = globalThis.FE;
let katex = null;
try { katex = require('katex'); } catch (e) { console.log('katex not installed; skipping TeX parse checks'); }

const errors = [];
const err = (m) => errors.push(m);
const topics = new Set(FE.TOPICS.map((t) => t.id));

function checkTex(where, s) {
  if (!katex || typeof s !== 'string') return;
  const re = /\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)/g;
  let m;
  while ((m = re.exec(s))) {
    const tex = m[1] || m[2];
    try { katex.renderToString(FE.texPrep ? FE.texPrep(tex) : tex, { throwOnError: true, strict: 'error', displayMode: !!m[1], output: 'mathml' }); }
    catch (e) { err(where + ': TeX error: ' + e.message.split('\n')[0] + ' in ' + tex.slice(0, 80)); }
  }
}
function checkText(where, s) {
  if (typeof s !== 'string') return;
  if (/undefined|NaN|Infinity|\[object/.test(s.replace(/\\infty/g, ''))) err(where + ': suspicious text: ' + s.slice(0, 120));
}

// Lessons
for (const t of FE.TOPICS) {
  const L = FE.LESSONS[t.id];
  if (!L) { err('missing lesson for ' + t.id); continue; }
  L.parts.forEach((p, i) => {
    if (!p.title || !p.html || !p.recall) err(`lesson ${t.id}/${i} missing title/html/recall`);
    checkTex(`lesson ${t.id}/${i}`, p.html);
  });
}
for (const u of FE.UNITS) {
  if (!FE.LESSONS[u.topic] || !FE.LESSONS[u.topic].parts[u.part]) err('unit without lesson part: ' + u.id);
}
for (const t of FE.TOPICS) {
  const n = FE.LESSONS[t.id] ? FE.LESSONS[t.id].parts.length : 0;
  const u = FE.UNITS.filter((x) => x.topic === t.id).length;
  if (n !== u) err(`topic ${t.id}: ${n} lesson parts but ${u} units`);
}

// Static problems
const ids = new Set();
const perTopic = {};
for (const p of FE.PROBLEMS) {
  const w = 'problem ' + p.id;
  if (ids.has(p.id)) err(w + ': duplicate id');
  ids.add(p.id);
  if (!topics.has(p.t)) err(w + ': bad topic ' + p.t);
  perTopic[p.t] = (perTopic[p.t] || 0) + 1;
  if (!FE.LESSONS[p.t] || p.p >= FE.LESSONS[p.t].parts.length) err(w + ': part ' + p.p + ' out of range');
  if (!p.q || !p.s) err(w + ': missing q or s');
  checkTex(w + ' q', p.q); checkTex(w + ' s', p.s);
  checkText(w, p.q); checkText(w, p.s);
  if (p.type === 'num') {
    if (typeof p.a !== 'number' || !isFinite(p.a)) err(w + ': num answer not finite');
  } else {
    if (!Array.isArray(p.c) || p.c.length < 2) err(w + ': needs choices');
    else {
      if (new Set(p.c).size !== p.c.length) err(w + ': duplicate choices');
      p.c.forEach((c, i) => checkTex(w + ' c' + i, c));
      const as = Array.isArray(p.a) ? p.a : [p.a];
      as.forEach((a) => { if (!(a >= 0 && a < p.c.length)) err(w + ': answer index out of range'); });
    }
  }
}

// Generators
const gperTopic = {};
for (const g of FE.GENERATORS) {
  gperTopic[g.t] = (gperTopic[g.t] || 0) + 1;
  if (!topics.has(g.t)) err(g.id + ': bad topic');
  for (let seed = 1; seed <= 400; seed++) {
    let out;
    try { out = g.gen(FE.rng(seed * 7919 + 13)); }
    catch (e) { err(`${g.id} seed ${seed}: threw ${e.message}`); break; }
    const w = `${g.id} seed ${seed}`;
    checkText(w + ' q', out.q); checkText(w + ' s', out.s);
    if (seed <= 5) { checkTex(w + ' q', out.q); checkTex(w + ' s', out.s); }
    if (out.type === 'num') {
      if (!isFinite(out.a)) err(w + ': num answer not finite');
    } else {
      if (!Array.isArray(out.c) || out.c.length < 4) { err(w + ': fewer than 4 choices: ' + JSON.stringify(out.c)); break; }
      if (new Set(out.c).size !== out.c.length) { err(w + ': duplicate choices ' + JSON.stringify(out.c)); break; }
      for (const c of out.c) { if (typeof c !== 'string') { err(w + ': non-string choice ' + c); break; } checkText(w + ' choice', c); }
      if (seed <= 5) out.c.forEach((c, i) => checkTex(w + ' c' + i, c));
    }
  }
}

// Equations
if (FE.EQUATIONS) {
  for (const sec of FE.EQUATIONS) {
    if (!topics.has(sec.topic) && sec.topic !== 'general') err('equation section bad topic ' + sec.topic);
    for (const e of sec.items) checkTex('equation ' + sec.title + ' / ' + e[0], '\\[' + e[1] + '\\]');
  }
}

console.log('Static problems per topic:', perTopic, 'total', FE.PROBLEMS.length);
console.log('Generators per topic:', gperTopic, 'total', FE.GENERATORS.length);
const alloc = FE.mockAllocation();
console.log('Mock allocation:', alloc, 'sum', Object.values(alloc).reduce((a, b) => a + b, 0));

// Plan
const plan = FE.buildPlan({ start: FE.EXAM.defaultStartDate, exam: FE.EXAM.defaultExamDate });
const unitIds = plan.days.flatMap((d) => d.tasks.filter((t) => t.kind === 'unit').map((t) => t.unit));
if (new Set(unitIds).size !== FE.UNITS.length) err('plan does not schedule every unit exactly once: ' + unitIds.length);
if (process.argv.includes('--plan')) {
  for (const d of plan.days) {
    console.log(d.date, FE.date.DOW[FE.date.dow(d.date)].slice(0, 3), d.type.padEnd(10), d.tasks.map((t) => t.kind === 'unit' ? t.unit : t.kind + (t.size ? '(' + t.size + ')' : '')).join(', '));
  }
  console.log('\n' + FE.morningMessage(plan, plan.days[0].date));
  console.log('\n' + FE.morningMessage(plan, plan.days[5].date));
}
// Plans for a range of lengths must not throw and must schedule every unit.
for (let n = 1; n <= 120; n += 1) {
  const e = FE.date.addDays('2026-09-24', n);
  try {
    const pl = FE.buildPlan({ start: '2026-09-24', exam: e });
    const u = pl.days.flatMap((d) => d.tasks.filter((t) => t.kind === 'unit').map((t) => t.unit));
    if (new Set(u).size !== FE.UNITS.length && n >= 3) err(`plan of ${n} days schedules ${new Set(u).size} units`);
    pl.days.forEach((d) => FE.morningMessage(pl, d.date));
  } catch (x) { err(`plan of ${n} days threw ${x.message}`); }
}

if (errors.length) {
  console.log('\n' + errors.length + ' problem(s):');
  errors.slice(0, 80).forEach((e) => console.log(' - ' + e));
  process.exit(1);
}
console.log('\nAll checks passed.');
