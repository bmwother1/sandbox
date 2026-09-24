#!/usr/bin/env node
/* Builds the morning-reminder schedule from the default study plan.
   node fe-study/tools/reminders.js            -> writes fe-study/reminders.ics
   node fe-study/tools/reminders.js --text     -> prints one line per day (date: message)
   Options: --start YYYY-MM-DD --exam YYYY-MM-DD */
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.join(__dirname, '..');
globalThis.window = globalThis;
['js/data/spec.js', 'js/data/lessons-1.js', 'js/data/lessons-2.js', 'js/data/lessons-3.js', 'js/data/lessons-4.js', 'js/plan.js']
  .forEach((f) => vm.runInThisContext(fs.readFileSync(path.join(root, f), 'utf8'), { filename: f }));
const FE = globalThis.FE;

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const start = opt('--start', FE.EXAM.defaultStartDate);
const exam = opt('--exam', FE.EXAM.defaultExamDate);
const plan = FE.buildPlan({ start, exam });

if (args.includes('--text')) {
  const dates = plan.days.map((d) => d.date).concat([exam]);
  for (const d of dates) {
    const day = plan.days.find((x) => x.date === d);
    console.log(d + ' | ' + (day ? FE.dayHeadline(day) : 'FE exam day') + ' | ' + FE.morningMessage(plan, d));
  }
} else {
  const out = path.join(root, 'reminders.ics');
  fs.writeFileSync(out, FE.buildICS(plan, { time: '07:00' }));
  console.log('wrote', path.relative(process.cwd(), out), plan.days.length + 1, 'events');
}
