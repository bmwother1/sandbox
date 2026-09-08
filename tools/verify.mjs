/* Differential test for the Regex Machine engine.
   Pulls the engine straight out of the page and checks its automata against
   the platform's own RegExp on thousands of strings. Run: node tools/verify.mjs */
import fs from 'node:fs';
import path from 'node:path';
import url from 'node:url';

const root = path.resolve(path.dirname(url.fileURLToPath(import.meta.url)), '..');
const html = fs.readFileSync(path.join(root, 'regex-machine/index.html'), 'utf8');
const src = html.match(/<script id="engine">([\s\S]*?)<\/script>/);
if(!src) throw new Error('engine script not found in regex-machine/index.html');
const RM = new Function(src[1] + '\nreturn RM;')();

let pass = 0, fail = 0;
const bad = [];
function check(ok, what){ if(ok) pass++; else { fail++; if(bad.length < 12) bad.push(what); } }

const PATTERNS = [
  '(a|b)*abb', '(0|1(01*0)*1)*', 'a?a?a?aaa', '(ab|ba)+', '[A-Za-z_]\\w*',
  '\\d{3}-\\d{2}-\\d{4}', 'a{2,4}b', 'a*', '', 'a|', '(a*)*b', '[^ab]c',
  'x(y|z)*w?', '\\d+\\.\\d*', '(a|ab)(c|bcd)', '[a-c]{1,3}', 'a.b',
  '(?:ab)+c', 'a\\|b', '[\\d-]{2,}', '\\s+\\w', '(a|b|c)(?:d|e)f?', 'a{0,2}',
  '((a|b)(c|d))*', '[abc]*[bcd]*'
];
const POOL = 'ab01c.-_ dxyzw\n';

function randStr(n){
  let s = '';
  for(let i=0;i<n;i++) s += POOL[(Math.random()*POOL.length)|0];
  return s;
}

for(const p of PATTERNS){
  let unit, ref;
  try{ unit = RM.compileAll([p]).units[0]; }
  catch(e){ check(false, `compile threw on /${p}/: ${e.message}`); continue; }
  try{ ref = new RegExp('^(?:' + p + ')$'); }
  catch(e){ continue; }

  const cases = ['', 'a', 'b', 'ab', 'abb', 'aabb', 'abab', '110', '1001',
                 '078-05-1120', 'x9_ok', 'aaaa', 'abba', 'a.b', 'zzz'];
  for(let i=0;i<600;i++) cases.push(randStr((Math.random()*9)|0));

  for(const s of cases){
    const mine = RM.tableRun(unit.min, unit.alpha, s, unit.nsym);
    const theirs = ref.test(s);
    check(mine === theirs, `/${p}/ on ${JSON.stringify(s)}: machine=${mine} RegExp=${theirs}`);
    // the three machines must agree with each other, always
    for(const k of ['nfa', 'dfa', 'min']){
      const m = unit.machines[k];
      const steps = RM.runTrace(m, RM.symbolise(unit.alpha, s));
      const got = RM.accepts(m, steps[steps.length-1].set);
      check(got === theirs, `/${p}/ ${k} on ${JSON.stringify(s)}: ${got} != ${theirs}`);
    }
  }

  // minimal DFA is minimal: no two states may be equivalent
  const d = unit.min;
  const sig = new Set();
  for(let i=0;i<d.n;i++) sig.add(d.acc[i] + '|' + Array.from(d.rows[i]).join(','));
  check(sig.size === d.n, `/${p}/ has duplicate states after minimisation`);

  // every match found is a string the machine accepts, and is locally longest
  const text = 'ab abb 110 x9_ok 078-05-1120 aaaa abba a.b zz';
  for(const m of RM.matchAll(unit.min, unit.alpha, text, 100)){
    check(RM.tableRun(unit.min, unit.alpha, m.text, unit.nsym),
      `/${p}/ reported a match it does not accept: ${JSON.stringify(m.text)}`);
    const cps = Array.from(text);
    const longer = cps.slice(m.start, m.end + 1).join('');
    if(m.end < cps.length)
      check(!RM.tableRun(unit.min, unit.alpha, longer, unit.nsym),
        `/${p}/ match ${JSON.stringify(m.text)} was not the longest one`);
  }
}

// equivalence: pairs that are the same language, and pairs that are not
const SAME = [
  ['(a|b)*abb', '[ab]*abb'], ['a{2,3}', 'aa|aaa'], ['(ab)*', '(ab)*(ab)?'],
  ['a*a*', 'a*'], ['(a|b)+', '[ab][ab]*'], ['\\d', '[0-9]'], ['x?', '|x']
];
const DIFF = [
  ['(a|b)*abb', '[ab]*ab'], ['a{2,3}', 'a{2,4}'], ['a*', 'a+'],
  ['[abc]', '[ab]'], ['ab|ba', '(a|b){2}']
];
for(const [x, y] of SAME){
  const r = RM.compileAll([x, y]);
  const res = RM.compare(r.units[0].min, r.units[1].min, r.alpha, r.nsym);
  check(res.same, `/${x}/ and /${y}/ should be equivalent, witness ${JSON.stringify(res.witness)}`);
}
for(const [x, y] of DIFF){
  const r = RM.compileAll([x, y]);
  const res = RM.compare(r.units[0].min, r.units[1].min, r.alpha, r.nsym);
  check(!res.same, `/${x}/ and /${y}/ should differ`);
  if(!res.same){
    const a = RM.tableRun(r.units[0].min, r.alpha, res.witness, r.nsym);
    const b = RM.tableRun(r.units[1].min, r.alpha, res.witness, r.nsym);
    check(a !== b, `witness ${JSON.stringify(res.witness)} does not actually separate /${x}/ and /${y}/`);
  }
}

// finiteness
for(const [p, inf] of [['a*', true], ['a{2,4}', false], ['(ab)+', true], ['[abc]', false],
                       ['a?b?', false], ['(a|b)*abb', true]]){
  const u = RM.compileAll([p]).units[0];
  check(u.infinite === inf, `/${p}/ finiteness: got ${u.infinite}`);
}

// patterns that must be rejected, with a position to point at
for(const p of ['(a', '[a', 'a{2,1}', 'a\\1', '(?=a)', '^a', 'a$', '*a', 'a\\', ')x', '[]']){
  let threw = false;
  try{ RM.compileAll([p]); }catch(e){ threw = true; check(typeof e.pos === 'number', `/${p}/ error has no position`); }
  check(threw, `/${p}/ should not compile`);
}

console.log(`${pass} checks passed, ${fail} failed`);
for(const b of bad) console.log('  x ' + b);
process.exit(fail ? 1 : 0);
