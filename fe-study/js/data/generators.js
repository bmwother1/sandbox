/* Parametric problem generators. Each produces a fresh numeric variant with a
   worked solution, so practice sets and mock exams never run out of questions.
   gen(rng) returns {q, c, a, s} (multiple choice, correct first) or
   {type:'num', q, a, tol, u, s}. */
(function (root) {
  var FE = root.FE = root.FE || {};
  var R = String.raw;

  // ---------- helpers ----------
  function mulberry32(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  FE.rng = mulberry32;
  function int(r, a, b) { return a + Math.floor(r() * (b - a + 1)); }
  function pick(r, arr) { return arr[Math.floor(r() * arr.length)]; }

  var PREF = [[1e9, 'G'], [1e6, 'M'], [1e3, 'k'], [1, ''], [1e-3, 'm'], [1e-6, 'µ'], [1e-9, 'n'], [1e-12, 'p']];
  function sig(x, n) {
    if (x === 0 || !isFinite(x)) return String(x);
    var v = Number(x.toPrecision(n || 3));
    var s = String(v);
    if (s.indexOf('e') >= 0) s = v.toFixed(Math.max(0, (n || 3) - 1 - Math.floor(Math.log10(Math.abs(v)))));
    return s;
  }
  // engineering notation: eng(0.00122,'V') -> '1.22 mV'
  function eng(x, unit, n) {
    if (x === 0) return '0 ' + unit;
    var ax = Math.abs(x);
    for (var i = 0; i < PREF.length; i++) {
      if (ax >= PREF[i][0] * 0.9995) return sig(x / PREF[i][0], n) + ' ' + PREF[i][1] + unit;
    }
    return sig(x / 1e-12, n) + ' p' + unit;
  }
  function plain(x, unit, n) { return sig(x, n) + (unit ? ' ' + unit : ''); }
  function commas(x) { return Math.round(x).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function money(x) { return '$' + commas(x); }
  function an(word) { return /^(8|11|18|[aeiou])/i.test(String(word)) ? 'An ' : 'A '; }

  /* Build 4 distinct formatted choices, correct first. Missing distractors are
     filled with scaled versions of the correct answer. */
  function choices(correct, distractors, f) {
    if (typeof f === 'string') { var unit = f; f = function (v) { return eng(v, unit); }; }
    f = f || function (v) { return sig(v); };
    var out = [f(correct)];
    var pool = distractors.concat([correct * 2, correct / 2, correct * 1.5, correct * 0.75, correct * 10, correct / 10, -correct, correct + 1, correct - 1, correct + 2, correct - 2, correct + 5]);
    for (var i = 0; i < pool.length && out.length < 4; i++) {
      var v = pool[i];
      if (v === null || v === undefined || !isFinite(v)) continue;
      var s = f(v);
      if (out.indexOf(s) < 0) out.push(s);
    }
    return out;
  }
  function uniq(list, extra) {
    var out = [];
    list.concat(extra || []).forEach(function (x) { if (out.indexOf(x) < 0 && out.length < 4) out.push(x); });
    return out;
  }
  function deg(x) { return x * 180 / Math.PI; }
  function rad(x) { return x * Math.PI / 180; }
  function polar(re, im) { return { m: Math.hypot(re, im), a: deg(Math.atan2(im, re)) }; }
  function pstr(m, a, unit) { return sig(m) + (unit ? ' ' + unit : '') + ' ∠ ' + sig(a, 4) + '°'; }
  function par(a, b) { return a * b / (a + b); }
  var E12 = [1, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2];
  function res(r, lo, hi) { return pick(r, E12) * Math.pow(10, int(r, lo, hi)); }

  // standard normal CDF (Abramowitz & Stegun 7.1.26)
  function phi(z) {
    var t = 1 / (1 + 0.3275911 * Math.abs(z) / Math.SQRT2);
    var y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-z * z / 2);
    return z >= 0 ? 0.5 * (1 + y) : 0.5 * (1 - y);
  }
  function comb(n, k) { var c = 1; for (var i = 1; i <= k; i++) c = c * (n - k + i) / i; return c; }

  var G = [];
  function gen(id, t, p, d, k, fn) { G.push({ id: 'gen-' + id, t: t, p: p, d: d, k: k, gen: fn, generated: true }); }

  // ================= Mathematics =================
  gen('cplx-polar', 'math', 0, 1, 'complex numbers', function (r) {
    var a = pick(r, [-1, 1]) * int(r, 1, 9), b = pick(r, [-1, 1]) * int(r, 1, 9);
    var P = polar(a, b), naive = deg(Math.atan(b / a));
    return {
      q: R`Convert \(${a}${b < 0 ? '-' : '+'}j${Math.abs(b)}\) to polar form.`,
      c: uniq([pstr(P.m, P.a), pstr(P.m, naive), pstr(Math.abs(a) + Math.abs(b), P.a), pstr(P.m, -P.a)], [pstr(P.m, P.a + 90), pstr(P.m, P.a - 90), pstr(P.m, 180 - P.a), pstr(P.m * P.m, P.a)]),
      s: R`\(r=\sqrt{${a}^2+${b}^2}=${sig(P.m)}\). The point is at (${a}, ${b}); atan2 gives \(${sig(P.a, 4)}^\circ\). Plain \(\tan^{-1}(b/a)=${sig(naive, 4)}^\circ\) ${Math.abs(naive - P.a) > 0.01 ? 'is in the wrong quadrant' : 'happens to be right here'}.`
    };
  });
  gen('cplx-mult', 'math', 0, 1, 'complex numbers', function (r) {
    var m1 = int(r, 2, 9), a1 = int(r, -8, 8) * 10, m2 = int(r, 2, 9), a2 = int(r, -8, 8) * 10;
    var div = r() < 0.5;
    var m = div ? m1 / m2 : m1 * m2, a = div ? a1 - a2 : a1 + a2;
    return {
      q: div ? R`\((${m1}\angle${a1}^\circ)\div(${m2}\angle${a2}^\circ)=\)` : R`\((${m1}\angle${a1}^\circ)(${m2}\angle${a2}^\circ)=\)`,
      c: uniq([pstr(m, a), pstr(m, div ? a1 + a2 : a1 - a2), pstr(div ? m1 * m2 : m1 / m2, a), pstr(div ? m1 - m2 : m1 + m2, a)], [pstr(m, -a), pstr(m, a + 90), pstr(m * 2, a), pstr(m, a - 90)]),
      s: div ? R`Divide magnitudes, subtract angles: \(${m1}/${m2}=${sig(m)}\), \(${a1}-(${a2})=${a}^\circ\).` : R`Multiply magnitudes, add angles: \(${m1}\cdot${m2}=${m}\), \(${a1}+(${a2})=${a}^\circ\).`
    };
  });
  gen('cramer', 'math', 2, 2, "Cramer's rule", function (r) {
    var x = int(r, -5, 5), y = int(r, -5, 5), a, b, c, d;
    do { a = int(r, 1, 6); b = int(r, -6, 6); c = int(r, -6, 6); d = int(r, 1, 6); } while (a * d - b * c === 0 || b === 0 || c === 0);
    var e = a * x + b * y, f = c * x + d * y, D = a * d - b * c;
    function eq(p, q, rhs) { return p + 'x ' + (q < 0 ? '- ' : '+ ') + Math.abs(q) + 'y = ' + rhs; }
    return {
      q: R`Solve for x: \(${eq(a, b, e)}\), \(${eq(c, d, f)}\).`,
      c: choices(x, [y, -x, x + 1, x - 1, (e * d + b * f) / D], function (v) { return 'x = ' + sig(v); }),
      s: R`\(\det A=${a}(${d})-(${b})(${c})=${D}\). \(x=\frac{${e}(${d})-(${b})(${f})}{${D}}=${x}\) (and \(y=${y}\)).`
    };
  });
  gen('ode1', 'math', 1, 1, 'first-order differential equation', function (r) {
    var k = int(r, 1, 5), y0 = int(r, 2, 10), t = pick(r, [0.1, 0.2, 0.25, 0.5, 1]);
    var v = y0 * Math.exp(-k * t);
    return {
      q: R`\(y'+${k}y=0\), \(y(0)=${y0}\). Find \(y(${t})\).`,
      c: choices(v, [y0 * Math.exp(k * t), y0 * (1 - Math.exp(-k * t)), y0 * Math.exp(-t / k)], function (x) { return plain(x); }),
      s: R`\(y=${y0}e^{-${k}t}\); \(y(${t})=${y0}e^{-${sig(k * t)}}=${sig(v)}\).`
    };
  });
  gen('det2', 'math', 2, 1, 'determinant', function (r) {
    var a = int(r, -9, 9), b = int(r, -9, 9), c = int(r, -9, 9), d = int(r, -9, 9);
    var D = a * d - b * c;
    return {
      q: R`\(\det\begin{bmatrix}${a}&${b}\\${c}&${d}\end{bmatrix}=\)`,
      c: choices(D, [a * d + b * c, a * b - c * d, a * c - b * d], function (x) { return String(x); }),
      s: R`\(ad-bc=(${a})(${d})-(${b})(${c})=${D}\).`
    };
  });

  // ================= Probability =================
  gen('binomial', 'prob', 0, 2, 'binomial', function (r) {
    var n = int(r, 4, 10), k = int(r, 0, 3), p = pick(r, [0.05, 0.1, 0.15, 0.2, 0.25, 0.3]);
    var v = comb(n, k) * Math.pow(p, k) * Math.pow(1 - p, n - k);
    return {
      q: R`Each unit is defective with probability ${p}. In a sample of ${n}, what is the probability that exactly ${k} ${k === 1 ? 'is' : 'are'} defective?`,
      c: choices(v, [Math.pow(p, k) * Math.pow(1 - p, n - k), comb(n, k) * Math.pow(p, k), 1 - v, k * p], function (x) { return x.toFixed(4); }),
      s: R`\(\binom{${n}}{${k}}(${p})^{${k}}(${sig(1 - p)})^{${n - k}}=${comb(n, k)}\cdot${sig(Math.pow(p, k), 4)}\cdot${sig(Math.pow(1 - p, n - k), 4)}=${v.toFixed(4)}\).`
    };
  });
  gen('normal', 'prob', 0, 2, 'normal distribution', function (r) {
    var mu = int(r, 5, 50) * 10, sd = int(r, 2, 10), z = pick(r, [0.5, 1, 1.5, 2, 2.5, -0.5, -1, -1.5]);
    var x = mu + z * sd, v = 1 - phi(z);
    return {
      q: R`A quantity is normally distributed with mean ${mu} and standard deviation ${sd}. What fraction exceeds ${sig(x, 4)}?`,
      c: choices(v, [phi(z), 1 - phi(z / 2), 2 * v > 1 ? 2 - 2 * v : 2 * v], function (t) { return t.toFixed(4); }),
      s: R`\(z=(${sig(x, 4)}-${mu})/${sd}=${z}\). \(P(Z>${z})=1-\Phi(${z})=${v.toFixed(4)}\).`
    };
  });
  gen('ci', 'prob', 0, 2, 'confidence interval', function (r) {
    var n = pick(r, [16, 25, 36, 49, 64, 100]), sd = int(r, 2, 20), xbar = int(r, 20, 200), lvl = pick(r, [[90, 1.645], [95, 1.96], [99, 2.576]]);
    var h = lvl[1] * sd / Math.sqrt(n);
    return {
      q: R`A sample of ${n} has mean ${xbar}. The population standard deviation is ${sd}. The half-width of the ${lvl[0]}% confidence interval for the mean is:`,
      c: choices(h, [lvl[1] * sd / n, lvl[1] * sd, 1.96 * sd / Math.sqrt(n) === h ? 1.645 * sd / Math.sqrt(n) : 1.96 * sd / Math.sqrt(n)], function (t) { return sig(t); }),
      s: R`\(z\sigma/\sqrt n=${lvl[1]}(${sd})/\sqrt{${n}}=${sig(h)}\).`
    };
  });

  // ================= Economics =================
  gen('econ-fp', 'econ', 0, 1, 'F/P', function (r) {
    var P = int(r, 2, 50) * 1000, i = int(r, 3, 12), n = int(r, 3, 20);
    var F = P * Math.pow(1 + i / 100, n);
    return {
      q: R`${money(P)} is invested at ${i}% compounded annually for ${n} years. The future value is closest to:`,
      c: choices(F, [P * (1 + i / 100 * n), P / Math.pow(1 + i / 100, n), P * Math.pow(1 + i / 100, n - 1)], money),
      s: R`\(F=P(1+i)^n=${commas(P)}(1.${i < 10 ? '0' + i : i})^{${n}}=${commas(F)}\).`
    };
  });
  gen('econ-pa', 'econ', 0, 2, 'P/A', function (r) {
    var A = int(r, 1, 20) * 500, i = int(r, 3, 12), n = int(r, 3, 20), g = 1 + i / 100;
    var f = (Math.pow(g, n) - 1) / (i / 100 * Math.pow(g, n));
    return {
      q: R`What is the present worth of ${money(A)} per year for ${n} years at ${i}%?`,
      c: choices(A * f, [A * n, A * n / Math.pow(g, n), A * (Math.pow(g, n) - 1) / (i / 100)], money),
      s: R`\((P/A,${i}\%,${n})=\frac{(1+i)^n-1}{i(1+i)^n}=${f.toFixed(4)}\); \(P=${commas(A)}(${f.toFixed(4)})=${commas(A * f)}\).`
    };
  });
  gen('econ-ap', 'econ', 0, 2, 'A/P', function (r) {
    var P = int(r, 5, 200) * 1000, i = int(r, 3, 12), n = int(r, 3, 20), g = 1 + i / 100;
    var f = (i / 100) * Math.pow(g, n) / (Math.pow(g, n) - 1);
    return {
      q: R`A ${money(P)} loan at ${i}% is repaid in ${n} equal annual payments. Each payment is closest to:`,
      c: choices(P * f, [P / n, P * (1 + i / 100) / n, P * (i / 100)], money),
      s: R`\((A/P,${i}\%,${n})=${f.toFixed(5)}\); \(A=${commas(P * f)}\).`
    };
  });
  gen('econ-eff', 'econ', 0, 1, 'effective interest', function (r) {
    var rn = int(r, 4, 18), m = pick(r, [[2, 'semiannually'], [4, 'quarterly'], [12, 'monthly'], [365, 'daily']]);
    var e = Math.pow(1 + rn / 100 / m[0], m[0]) - 1;
    return {
      q: R`The effective annual interest rate for ${rn}% nominal compounded ${m[1]} is:`,
      c: choices(e * 100, [rn, rn / m[0], Math.exp(rn / 100) * 100 - 100 === e * 100 ? rn + 1 : (Math.exp(rn / 100) - 1) * 100 + 0.5], function (x) { return x.toFixed(2) + '%'; }),
      s: R`\((1+${rn / 100}/${m[0]})^{${m[0]}}-1=${(e * 100).toFixed(2)}\%\).`
    };
  });
  gen('econ-breakeven', 'econ', 0, 1, 'breakeven', function (r) {
    var fixed = int(r, 10, 200) * 1000, vc = int(r, 5, 40), price = vc + int(r, 5, 40);
    var q = fixed / (price - vc);
    return {
      q: R`Fixed costs are ${money(fixed)} per year, the selling price is $${price} per unit, and the variable cost is $${vc} per unit. The breakeven volume is:`,
      c: choices(q, [fixed / price, fixed / vc, fixed / (price + vc)], function (x) { return commas(x) + ' units'; }),
      s: R`\(\text{Fixed}/(\text{price}-\text{variable})=${commas(fixed)}/${price - vc}=${commas(q)}\) units.`
    };
  });

  // ================= Materials =================
  gen('wire-r', 'materials', 0, 2, 'resistivity', function (r) {
    var mat = pick(r, [['copper', 1.72e-8], ['aluminum', 2.82e-8]]), L = int(r, 10, 500), dmm = pick(r, [1, 1.5, 2, 2.5, 3, 4]);
    var A = Math.PI * Math.pow(dmm / 2000, 2), Rv = mat[1] * L / A;
    return {
      q: R`${an(mat[0])}${mat[0]} wire (\(\rho=${sig(mat[1] * 1e8)}\times10^{-8}\ \Omega\cdot\)m) is ${L} m long with a ${dmm} mm diameter. Its resistance is:`,
      c: choices(Rv, [mat[1] * L / (Math.PI * Math.pow(dmm / 1000, 2)), mat[1] * L / (dmm / 1000), Rv / 4], function (x) { return eng(x, 'Ω'); }),
      s: R`\(A=\pi(${dmm / 2}\times10^{-3})^2=${sig(A)}\) m². \(R=\rho L/A=${eng(Rv, 'Ω')}\). (Use the radius, not the diameter.)`
    };
  });
  gen('mass-action', 'materials', 0, 2, 'mass action', function (r) {
    var e = int(r, 14, 18), ni = 1e10, type = pick(r, ['n', 'p']);
    var minority = ni * ni / Math.pow(10, e);
    return {
      q: R`Silicon at 300 K (\(n_i=10^{10}\) cm\(^{-3}\)) is doped with \(${type === 'n' ? 'N_D' : 'N_A'}=10^{${e}}\) cm\(^{-3}\). The ${type === 'n' ? 'hole' : 'electron'} concentration is:`,
      c: choices(minority, [Math.pow(10, e), ni, ni / Math.pow(10, e)], function (x) { return x.toExponential(0).replace('e+', '×10^').replace('e-', '×10^-') + ' cm⁻³'; }),
      s: R`Minority carriers: \(n_i^2/10^{${e}}=10^{20}/10^{${e}}=10^{${20 - e}}\) cm\(^{-3}\).`
    };
  });

  // ================= Circuits =================
  gen('divider', 'circuits', 0, 1, 'voltage divider', function (r) {
    var V = pick(r, [5, 9, 10, 12, 15, 24, 48]), R1 = res(r, 2, 4), R2 = res(r, 2, 4), R3 = res(r, 2, 4);
    var v = V * R2 / (R1 + R2 + R3);
    return {
      q: R`Resistors ${eng(R1, 'Ω')}, ${eng(R2, 'Ω')}, and ${eng(R3, 'Ω')} are in series across ${V} V. The voltage across the ${eng(R2, 'Ω')} resistor is:`,
      c: choices(v, [V * R2 / (R1 + R2), V * R1 / (R1 + R2 + R3), V - v], function (x) { return eng(x, 'V'); }),
      s: R`\(V_2=V\frac{R_2}{R_1+R_2+R_3}=${V}\cdot\frac{${sig(R2)}}{${sig(R1 + R2 + R3)}}=${eng(v, 'V')}\).`
    };
  });
  gen('parallel', 'circuits', 0, 1, 'parallel resistance', function (r) {
    var a = res(r, 1, 3), b = res(r, 1, 3), c = res(r, 1, 3);
    var Req = 1 / (1 / a + 1 / b + 1 / c);
    return {
      q: R`Find the equivalent resistance of ${eng(a, 'Ω')}, ${eng(b, 'Ω')}, and ${eng(c, 'Ω')} in parallel.`,
      c: choices(Req, [a + b + c, a * b * c / (a + b + c), (a + b + c) / 3], function (x) { return eng(x, 'Ω'); }),
      s: R`\(1/R=1/${sig(a)}+1/${sig(b)}+1/${sig(c)}\Rightarrow R=${eng(Req, 'Ω')}\). The result is always below the smallest resistor.`
    };
  });
  gen('thevenin', 'circuits', 2, 2, 'Thevenin', function (r) {
    var Vs = pick(r, [6, 10, 12, 15, 20, 24, 30, 48]), R1 = res(r, 0, 2), R2 = res(r, 0, 2);
    var Vth = Vs * R2 / (R1 + R2), Rth = par(R1, R2), P = Vth * Vth / (4 * Rth);
    var ask = pick(r, ['P', 'R', 'V']);
    var q = R`A ${Vs} V source with ${eng(R1, 'Ω')} series resistance drives terminals shunted by ${eng(R2, 'Ω')}. `;
    if (ask === 'R') return { q: q + 'The Thevenin resistance at the terminals is:', c: choices(Rth, [R1 + R2, R1, R2], 'Ω'), s: R`Short the source: \(R_{Th}=${sig(R1)}\|${sig(R2)}=${eng(Rth, 'Ω')}\).` };
    if (ask === 'V') return { q: q + 'The Thevenin (open-circuit) voltage is:', c: choices(Vth, [Vs, Vs * R1 / (R1 + R2), Vs / 2], 'V'), s: R`Divider: \(${Vs}\cdot\frac{${sig(R2)}}{${sig(R1 + R2)}}=${eng(Vth, 'V')}\).` };
    return { q: q + 'The maximum power a load resistor can draw from these terminals is:', c: choices(P, [Vth * Vth / Rth, Vs * Vs / (4 * R1), Vth * Vth / (2 * Rth)], 'W'), s: R`\(V_{Th}=${eng(Vth, 'V')}\), \(R_{Th}=${eng(Rth, 'Ω')}\). \(P_{max}=V_{Th}^2/(4R_{Th})=${eng(P, 'W')}\).` };
  });
  gen('node', 'circuits', 1, 2, 'nodal analysis', function (r) {
    var Vs = pick(r, [6, 10, 12, 20, 24]), Ra = int(r, 1, 10), Rb = int(r, 1, 10), Is = int(r, 1, 5);
    var V = (Vs / Ra + Is) / (1 / Ra + 1 / Rb);
    return {
      q: R`Node V connects to a ${Vs} V source through ${Ra} Ω and to ground through ${Rb} Ω. A ${Is} A current source injects current into the node. Find V.`,
      type: 'num', a: V, tol: 0.02, u: 'V',
      s: R`KCL: \(\frac{V-${Vs}}{${Ra}}+\frac{V}{${Rb}}=${Is}\Rightarrow V=\frac{${Vs}/${Ra}+${Is}}{1/${Ra}+1/${Rb}}=${sig(V)}\) V.`
    };
  });
  gen('rms', 'circuits', 3, 1, 'RMS', function (r) {
    var kind = pick(r, ['sine', 'pulse', 'dcac', 'half']);
    var Vm = int(r, 2, 20) * 10;
    if (kind === 'sine') return { q: R`The RMS value of \(${Vm}\sin(\omega t)\) V is:`, c: choices(Vm / Math.SQRT2, [Vm * 2 / Math.PI, Vm / 2, Vm], 'V'), s: R`\(V_m/\sqrt2=${sig(Vm / Math.SQRT2)}\) V.` };
    if (kind === 'half') return { q: R`The RMS value of a half-wave rectified sine with ${Vm} V peak is:`, c: choices(Vm / 2, [Vm / Math.PI, Vm / Math.SQRT2, 2 * Vm / Math.PI], 'V'), s: R`Half-wave RMS \(=V_m/2=${Vm / 2}\) V (average would be \(V_m/\pi\)).` };
    if (kind === 'pulse') {
      var D = pick(r, [0.1, 0.2, 0.25, 0.4, 0.5, 0.64, 0.75]);
      return { q: R`A pulse train switches between 0 and ${Vm} V with duty cycle ${D}. Its RMS value is:`, c: choices(Vm * Math.sqrt(D), [Vm * D, Vm / Math.SQRT2, Vm * D * D], 'V'), s: R`\(V_m\sqrt D=${Vm}\sqrt{${D}}=${sig(Vm * Math.sqrt(D))}\) V (the average is \(V_mD=${sig(Vm * D)}\) V).` };
    }
    var dc = int(r, 1, 10) * 5;
    var v = Math.sqrt(dc * dc + Vm * Vm / 2);
    return { q: R`The RMS value of \(v(t)=${dc}+${Vm}\sin\omega t\) V is:`, c: choices(v, [dc + Vm / Math.SQRT2, Math.sqrt(dc * dc + Vm * Vm), dc + Vm], 'V'), s: R`\(\sqrt{${dc}^2+(${Vm}/\sqrt2)^2}=${sig(v)}\) V.` };
  });
  gen('reactance', 'circuits', 3, 1, 'reactance', function (r) {
    var f = pick(r, [50, 60, 100, 400, 1000, 5000, 10000, 1e5]);
    if (r() < 0.5) {
      var C = pick(r, [0.01, 0.022, 0.047, 0.1, 0.22, 0.47, 1, 2.2, 4.7, 10, 22, 47, 100]) * 1e-6;
      var X = 1 / (2 * Math.PI * f * C);
      return { q: R`The reactance of a ${eng(C, 'F')} capacitor at ${eng(f, 'Hz')} is:`, c: choices(X, [2 * Math.PI * f * C, 1 / (f * C), X * 2 * Math.PI], 'Ω'), s: R`\(X_C=\frac1{2\pi fC}=${eng(X, 'Ω')}\).` };
    }
    var L = pick(r, [0.1, 0.47, 1, 2.2, 4.7, 10, 22, 47, 100, 470]) * 1e-3;
    var XL = 2 * Math.PI * f * L;
    return { q: R`The reactance of a ${eng(L, 'H')} inductor at ${eng(f, 'Hz')} is:`, c: choices(XL, [f * L, 1 / (2 * Math.PI * f * L), XL / (2 * Math.PI)], 'Ω'), s: R`\(X_L=2\pi fL=${eng(XL, 'Ω')}\).` };
  });
  gen('impedance', 'circuits', 3, 1, 'impedance', function (r) {
    var Rv = int(r, 1, 20) * 5, X = int(r, 1, 20) * 5 * pick(r, [-1, 1]);
    var P = polar(Rv, X);
    return {
      q: R`A ${Rv} Ω resistor is in series with a ${X > 0 ? 'inductive' : 'capacitive'} reactance of ${Math.abs(X)} Ω. The impedance is:`,
      c: uniq([pstr(P.m, P.a, 'Ω'), pstr(P.m, -P.a, 'Ω'), pstr(Rv + Math.abs(X), P.a, 'Ω'), pstr(P.m, Math.sign(P.a) * (90 - Math.abs(P.a)), 'Ω')], [pstr(P.m, P.a / 2, 'Ω'), pstr(P.m * 2, P.a, 'Ω'), pstr(P.m, P.a + 90, 'Ω')]),
      s: R`\(Z=${Rv}${X < 0 ? '-' : '+'}j${Math.abs(X)}\): \(|Z|=${sig(P.m)}\) Ω, angle \(${sig(P.a, 4)}^\circ\) (${X > 0 ? 'positive for inductive' : 'negative for capacitive'}).`
    };
  });
  gen('ac-power', 'circuits', 4, 2, 'average power', function (r) {
    var V = pick(r, [120, 208, 240, 277, 480]), Z = int(r, 2, 20) * 5, th = pick(r, [15, 25, 30, 36.87, 45, 53.13, 60]);
    var I = V / Z, P = V * I * Math.cos(rad(th));
    return {
      q: R`A ${V} V rms source supplies a load \(Z=${Z}\angle${th}^\circ\) Ω. The average power absorbed is:`,
      c: choices(P, [V * I, V * I * Math.sin(rad(th)), P / 2], 'W'),
      s: R`\(I=${V}/${Z}=${sig(I)}\) A. \(P=VI\cos\theta=${V}(${sig(I)})\cos${th}^\circ=${eng(P, 'W')}\).`
    };
  });

  // ================= Linear systems =================
  gen('rc-step', 'linsys', 0, 2, 'RC charging', function (r) {
    var Rv = res(r, 2, 5), C = pick(r, [0.1, 0.47, 1, 2.2, 4.7, 10, 22, 47, 100]) * 1e-6, V = pick(r, [5, 10, 12, 15, 24]);
    var tau = Rv * C, n = pick(r, [0.5, 1, 2, 3]), t = n * tau, v = V * (1 - Math.exp(-n));
    return {
      q: R`An uncharged ${eng(C, 'F')} capacitor charges from ${V} V through ${eng(Rv, 'Ω')}. What is its voltage at t = ${eng(t, 's')}?`,
      c: choices(v, [V * Math.exp(-n), V * n / 5, V * (1 - Math.exp(-1 / n))], 'V'),
      s: R`\(\tau=RC=${eng(tau, 's')}\), so \(t=${n}\tau\). \(v=${V}(1-e^{-${n}})=${eng(v, 'V')}\).`
    };
  });
  gen('rl-tau', 'linsys', 0, 1, 'RL time constant', function (r) {
    var L = pick(r, [1, 2.2, 4.7, 10, 22, 47, 100, 220, 470]) * 1e-3, Rv = res(r, 0, 3);
    var tau = L / Rv;
    return { q: R`The time constant of ${eng(L, 'H')} with ${eng(Rv, 'Ω')} Thevenin resistance is:`, c: choices(tau, [Rv / L, L * Rv, 5 * tau], 's'), s: R`\(\tau=L/R=${eng(tau, 's')}\).` };
  });
  gen('resonance', 'linsys', 0, 1, 'resonant frequency', function (r) {
    var L = pick(r, [0.1, 0.22, 0.47, 1, 2.2, 4.7, 10, 22, 47, 100]) * 1e-3, C = pick(r, [0.001, 0.01, 0.022, 0.1, 0.47, 1, 4.7, 10]) * 1e-6;
    var w = 1 / Math.sqrt(L * C), f = w / (2 * Math.PI);
    return { q: R`The resonant frequency of ${eng(L, 'H')} and ${eng(C, 'F')} is:`, c: choices(f, [w, 1 / (L * C) / (2 * Math.PI), f * Math.SQRT2], 'Hz'), s: R`\(f_0=\frac{1}{2\pi\sqrt{LC}}=${eng(f, 'Hz')}\) (\(\omega_0=${eng(w, 'rad/s')}\)).` };
  });
  gen('q-series', 'linsys', 0, 2, 'quality factor', function (r) {
    var Rv = pick(r, [1, 2, 5, 10, 20, 50]), L = pick(r, [1, 2, 5, 10, 20, 50]) * 1e-3, C = pick(r, [0.1, 0.2, 0.5, 1, 2, 5]) * 1e-6;
    var w = 1 / Math.sqrt(L * C), Q = w * L / Rv;
    return { q: R`A series RLC has R = ${Rv} Ω, L = ${eng(L, 'H')}, C = ${eng(C, 'F')}. Its quality factor Q is:`, c: choices(Q, [Rv / (w * L), w * Rv * C === Q ? Q + 1 : 1 / (w * Rv * C) * 2, Q / (2 * Math.PI)], function (x) { return sig(x); }), s: R`\(\omega_0=1/\sqrt{LC}=${sig(w)}\) rad/s; \(Q=\omega_0L/R=${sig(Q)}\). Bandwidth \(R/L=${sig(Rv / L)}\) rad/s.` };
  });
  gen('fvt', 'linsys', 1, 1, 'final value theorem', function (r) {
    var K = int(r, 2, 50), a = int(r, 1, 10), b = int(r, 1, 10);
    var v = K / (a * b);
    return { q: R`Find \(\lim_{t\to\infty}f(t)\) for \(F(s)=\dfrac{${K}}{s(s+${a})(s+${b})}\).`, c: choices(v, [K, K / (a + b), 0], function (x) { return sig(x); }), s: R`Poles of \(sF\) are at \(-${a},-${b}\) (stable). \(\lim_{s\to0}sF(s)=${K}/(${a}\cdot${b})=${sig(v)}\).` };
  });

  // ================= Signal processing =================
  gen('alias', 'dsp', 0, 2, 'aliasing', function (r) {
    var fs = pick(r, [8, 10, 12, 16, 20, 30, 40, 44]), f;
    do { f = int(r, 1, 3 * fs); } while (f % (fs / 2) === 0 || f <= fs / 2);
    var al = Math.abs(f - Math.round(f / fs) * fs);
    return { q: R`A ${f} kHz tone is sampled at ${fs} kHz without an anti-aliasing filter. At what frequency does it appear?`, c: choices(al, [f, fs - al === al ? al + 1 : fs - al, f - fs < 0 ? f + fs : f + fs], function (x) { return sig(x) + ' kHz'; }), s: R`Fold into \([0, f_s/2]=[0,${fs / 2}]\) kHz: \(|${f}-${Math.round(f / fs)}(${fs})|=${al}\) kHz.` };
  });
  gen('adc', 'dsp', 0, 1, 'ADC resolution', function (r) {
    var n = pick(r, [8, 10, 12, 14, 16]), V = pick(r, [1, 2.5, 3.3, 5, 10]);
    var lsb = V / Math.pow(2, n);
    return { q: R`${an(n)}${n}-bit ADC spans 0 to ${V} V. Its resolution (1 LSB) is:`, c: choices(lsb, [V / n, V / Math.pow(2, n - 1), V / Math.pow(10, n / 3)], 'V'), s: R`\(V_{FS}/2^n=${V}/${Math.pow(2, n)}=${eng(lsb, 'V')}\).` };
  });
  gen('rc-corner', 'dsp', 0, 1, 'RC filter corner', function (r) {
    var Rv = res(r, 2, 5), C = pick(r, [0.001, 0.01, 0.1, 1, 10]) * pick(r, [1, 2.2, 4.7]) * 1e-6;
    var fc = 1 / (2 * Math.PI * Rv * C);
    return { q: R`A first-order RC low-pass filter uses ${eng(Rv, 'Ω')} and ${eng(C, 'F')}. Its −3 dB frequency is:`, c: choices(fc, [1 / (Rv * C), 2 * Math.PI * Rv * C === fc ? fc * 3 : 1 / (Math.PI * Rv * C), fc / 10], 'Hz'), s: R`\(f_c=\frac{1}{2\pi RC}=${eng(fc, 'Hz')}\).` };
  });
  gen('dft-res', 'dsp', 1, 1, 'DFT resolution', function (r) {
    var fs = pick(r, [8000, 16000, 22050, 44100, 48000, 1000, 10000]), N = pick(r, [128, 256, 512, 1024, 2048, 4096]);
    return { q: R`${an(N)}${N}-point DFT of data sampled at ${eng(fs, 'Hz')} has a bin spacing of:`, c: choices(fs / N, [fs / (2 * N), N / fs, fs / Math.log2(N)], 'Hz'), s: R`\(\Delta f=f_s/N=${eng(fs / N, 'Hz')}\).` };
  });
  gen('iir-dc', 'dsp', 1, 2, 'difference equation', function (r) {
    var a = pick(r, [0.2, 0.25, 0.4, 0.5, 0.6, 0.75, 0.8, 0.9]), b = pick(r, [1, 2, 0.5]);
    var g = b / (1 - a);
    return { q: R`The filter \(y[n]=${a}y[n-1]+${b}x[n]\) has a DC gain of:`, c: choices(g, [b / (1 + a), b * a, b * (1 + a)], function (x) { return sig(x); }), s: R`\(H(z)=\frac{${b}}{1-${a}z^{-1}}\); at \(z=1\): \(${b}/(1-${a})=${sig(g)}\).` };
  });

  // ================= Electronics =================
  gen('opamp', 'electronics', 2, 1, 'op-amp gain', function (r) {
    var Rin = res(r, 3, 4), Rf = Rin * pick(r, [1.5, 2, 2.2, 3.3, 4.7, 5.6, 6.8, 10]), vin = pick(r, [0.05, 0.1, 0.2, 0.25, 0.5, -0.1, -0.2]);
    var inv = r() < 0.5, g = inv ? -Rf / Rin : 1 + Rf / Rin, vo = g * vin;
    if (Math.abs(vo) > 13) { vin = vin / 10; vo = g * vin; }
    return {
      q: inv ? R`An inverting amplifier has \(R_{in}=${eng(Rin, 'Ω')}\) and \(R_f=${eng(Rf, 'Ω')}\). With ${sig(vin)} V in, the output is (ideal, no saturation):` : R`A non-inverting amplifier has \(R_g=${eng(Rin, 'Ω')}\) and \(R_f=${eng(Rf, 'Ω')}\). With ${sig(vin)} V in, the output is (ideal, no saturation):`,
      c: choices(vo, inv ? [-vo, (1 + Rf / Rin) * vin * -1, -Rin / Rf * vin] : [Rf / Rin * vin, -vo, (1 + Rin / Rf) * vin], 'V'),
      s: inv ? R`\(-R_f/R_{in}=${sig(g)}\); \(v_o=${eng(vo, 'V')}\).` : R`\(1+R_f/R_g=${sig(g)}\); \(v_o=${eng(vo, 'V')}\).`
    };
  });
  gen('bjt-gm', 'electronics', 1, 1, 'transconductance', function (r) {
    var Ic = pick(r, [0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 4, 5]) * 1e-3, beta = pick(r, [50, 80, 100, 120, 150, 200]);
    var gm = Ic / 0.025, rpi = beta / gm;
    if (r() < 0.5) return { q: R`A BJT is biased at \(I_C=${eng(Ic, 'A')}\) (\(V_T=25\) mV). Its transconductance is:`, c: choices(gm, [Ic / 0.7, 0.025 / Ic, gm * beta], 'S'), s: R`\(g_m=I_C/V_T=${eng(gm, 'S')}\).` };
    return { q: R`A BJT with β = ${beta} is biased at \(I_C=${eng(Ic, 'A')}\) (\(V_T=25\) mV). Its \(r_\pi\) is:`, c: choices(rpi, [0.025 / Ic, beta * 0.025 / Ic * 2 === rpi ? rpi * 3 : rpi / beta, beta / gm / 1000 * 1000 * 10], 'Ω'), s: R`\(g_m=${eng(gm, 'S')}\); \(r_\pi=\beta/g_m=${eng(rpi, 'Ω')}\).` };
  });
  gen('bjt-dc', 'electronics', 0, 1, 'BJT current gain', function (r) {
    var beta = pick(r, [50, 75, 100, 120, 150, 200]), Ib = pick(r, [5, 10, 15, 20, 25, 40, 50]) * 1e-6;
    var Ie = (beta + 1) * Ib;
    return { q: R`A BJT in forward active mode has β = ${beta} and \(I_B=${eng(Ib, 'A')}\). The emitter current is:`, c: choices(Ie, [beta * Ib, Ib, (beta - 1) * Ib], 'A'), s: R`\(I_E=(\beta+1)I_B=${beta + 1}(${eng(Ib, 'A')})=${eng(Ie, 'A')}\).` };
  });
  gen('converter', 'electronics', 2, 1, 'DC-DC converter', function (r) {
    var Vin = pick(r, [5, 9, 12, 15, 24, 48]), D = pick(r, [0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.75]);
    var kind = pick(r, ['buck', 'boost']);
    var Vo = kind === 'buck' ? D * Vin : Vin / (1 - D);
    return { q: R`An ideal ${kind} converter in continuous conduction has ${Vin} V input and duty cycle ${D}. The output is:`, c: choices(Vo, kind === 'buck' ? [Vin / (1 - D), (1 - D) * Vin, Vin / D] : [D * Vin, Vin / D, Vin * (1 + D)], 'V'), s: kind === 'buck' ? R`\(V_o=DV_{in}=${sig(Vo)}\) V.` : R`\(V_o=V_{in}/(1-D)=${sig(Vo)}\) V.` };
  });
  gen('zener', 'electronics', 0, 2, 'Zener regulator', function (r) {
    var Vs = pick(r, [12, 15, 18, 20, 24]), Vz = pick(r, [3.3, 5.1, 6.2, 9.1]), Rs = pick(r, [47, 68, 100, 150, 220]), RL = pick(r, [330, 470, 680, 1000, 2200]);
    var Ir = (Vs - Vz) / Rs, IL = Vz / RL, Iz = Ir - IL;
    if (Iz <= 0) { RL = 10000; IL = Vz / RL; Iz = Ir - IL; }
    return { q: R`A ${Vs} V supply feeds a ${Vz} V Zener through ${Rs} Ω. The load is ${eng(RL, 'Ω')}. The Zener current is:`, c: choices(Iz, [Ir, IL, Vs / Rs - IL], 'A'), s: R`\(I_R=(${Vs}-${Vz})/${Rs}=${eng(Ir, 'A')}\); \(I_L=${Vz}/${RL}=${eng(IL, 'A')}\); \(I_Z=${eng(Iz, 'A')}\).` };
  });

  // ================= Power =================
  gen('3ph-power', 'power', 0, 1, 'three-phase power', function (r) {
    var VL = pick(r, [208, 240, 400, 480, 600, 4160]), IL = int(r, 5, 100), pf = pick(r, [0.7, 0.75, 0.8, 0.85, 0.9, 0.95]);
    var P = Math.sqrt(3) * VL * IL * pf;
    return { q: R`A balanced three-phase load on ${VL} V (line-to-line) draws ${IL} A per line at ${pf} power factor. The total real power is:`, c: choices(P, [3 * VL * IL * pf, VL * IL * pf, Math.sqrt(3) * VL * IL], 'W'), s: R`\(P=\sqrt3V_LI_L\cos\theta=\sqrt3(${VL})(${IL})(${pf})=${eng(P, 'W')}\).` };
  });
  gen('pf-correct', 'power', 0, 2, 'power factor correction', function (r) {
    var P = int(r, 10, 500), pf1 = pick(r, [0.6, 0.65, 0.7, 0.75, 0.8]), pf2 = pick(r, [0.9, 0.92, 0.95, 0.98, 1.0]);
    var t1 = Math.tan(Math.acos(pf1)), t2 = Math.tan(Math.acos(pf2)), Qc = P * (t1 - t2);
    return { q: R`A ${P} kW load at ${pf1} lagging is corrected to ${pf2 === 1 ? 'unity' : pf2 + ' lagging'}. The capacitor bank must supply:`, c: choices(Qc, [P * t1, P * (pf2 - pf1), P * (Math.sin(Math.acos(pf1)) - Math.sin(Math.acos(pf2)))], function (x) { return sig(x) + ' kvar'; }), s: R`\(Q_C=P(\tan\theta_1-\tan\theta_2)=${P}(${t1.toFixed(4)}-${t2.toFixed(4)})=${sig(Qc)}\) kvar.` };
  });
  gen('sync-speed', 'power', 2, 1, 'synchronous speed', function (r) {
    var f = pick(r, [50, 60]), P = pick(r, [2, 4, 6, 8, 10, 12]), ns = 120 * f / P;
    var s = pick(r, [0.02, 0.025, 0.03, 0.04, 0.05]), n = ns * (1 - s);
    if (r() < 0.5) return { q: R`The synchronous speed of a ${P}-pole, ${f} Hz machine is:`, c: choices(ns, [60 * f / P, 120 * f / (P / 2), 120 * f * P / 10], 'rpm'), s: R`\(n_s=120f/P=${ns}\) rpm.` };
    return { q: R`A ${P}-pole, ${f} Hz induction motor runs at ${sig(n, 4)} rpm. Its slip is:`, c: choices(s * 100, [s * 1000, (ns - n) / n * 100 === s * 100 ? s * 150 : (ns - n) / n * 100 + 0.3, 100 - s * 100], function (x) { return sig(x) + '%'; }), s: R`\(n_s=${ns}\) rpm; \(s=(${ns}-${sig(n, 4)})/${ns}=${sig(s * 100)}\%\).` };
  });
  gen('xfmr', 'power', 1, 1, 'reflected impedance', function (r) {
    var a = pick(r, [2, 4, 5, 8, 10, 20]), ZL = pick(r, [2, 4, 8, 10, 16, 50]);
    return { q: R`An ideal ${a}:1 step-down transformer has a ${ZL} Ω load on the secondary. The impedance seen at the primary is:`, c: choices(a * a * ZL, [a * ZL, ZL / (a * a), ZL / a], 'Ω'), s: R`\(Z_1=a^2Z_L=${a * a}(${ZL})=${a * a * ZL}\) Ω.` };
  });
  gen('per-unit', 'power', 1, 2, 'per unit', function (r) {
    var kV = pick(r, [4.16, 12.47, 13.8, 34.5, 69, 115, 230]), MVA = pick(r, [10, 50, 100, 200]), Z = sig(Math.pow(kV, 2) / MVA * pick(r, [0.05, 0.1, 0.2, 0.5]), 2) * 1;
    var Zb = kV * kV / MVA, zpu = Z / Zb;
    return { q: R`On a ${kV} kV, ${MVA} MVA base, an impedance of ${Z} Ω is how many per unit?`, c: choices(zpu, [Z * Zb, Z / (kV / MVA), Z * MVA / kV], function (x) { return sig(x) + ' pu'; }), s: R`\(Z_{base}=kV^2/MVA=${sig(Zb)}\) Ω; \(Z_{pu}=${Z}/${sig(Zb)}=${sig(zpu)}\).` };
  });

  // ================= Electromagnetics =================
  gen('gamma', 'em', 1, 1, 'reflection coefficient', function (r) {
    var Z0 = pick(r, [50, 75, 100, 300]), ZL = pick(r, [25, 50, 75, 100, 150, 200, 300, 600]);
    if (ZL === Z0) ZL = Z0 * 2;
    var g = (ZL - Z0) / (ZL + Z0), vswr = (1 + Math.abs(g)) / (1 - Math.abs(g));
    if (r() < 0.5) return { q: R`A ${Z0} Ω line feeds a ${ZL} Ω resistive load. The reflection coefficient is:`, c: choices(g, [-g, (ZL + Z0) / (ZL - Z0), ZL / Z0], function (x) { return sig(x); }), s: R`\(\Gamma=\frac{${ZL}-${Z0}}{${ZL}+${Z0}}=${sig(g)}\).` };
    return { q: R`A ${Z0} Ω line feeds a ${ZL} Ω resistive load. The VSWR is:`, c: choices(vswr, [Math.abs(g), 1 / vswr === vswr ? vswr + 1 : 1 + Math.abs(g), vswr * vswr], function (x) { return sig(x); }), s: R`\(|\Gamma|=${sig(Math.abs(g))}\); VSWR \(=\frac{1+|\Gamma|}{1-|\Gamma|}=${sig(vswr)}\) (equal to the larger impedance over the smaller for resistive loads).` };
  });
  gen('wire-b', 'em', 0, 1, 'magnetic field wire', function (r) {
    var I = int(r, 1, 50), d = pick(r, [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1]);
    var B = 2e-7 * I / d;
    return { q: R`A long straight wire carries ${I} A in air. The flux density ${eng(d, 'm')} away is:`, c: choices(B, [4e-7 * Math.PI * I / d, 2e-7 * I / (d * d), 2e-7 * I * d], 'T'), s: R`\(B=\frac{\mu_0I}{2\pi r}=\frac{2\times10^{-7}(${I})}{${d}}=${eng(B, 'T')}\).` };
  });
  gen('wavelength', 'em', 1, 1, 'wavelength', function (r) {
    var f = pick(r, [1, 10, 50, 100, 300, 900, 2400, 5800]) * 1e6, er = pick(r, [1, 2.25, 4, 9, 2.1]);
    var lam = 3e8 / Math.sqrt(er) / f;
    return { q: R`The wavelength of a ${eng(f, 'Hz')} wave in a lossless nonmagnetic medium with \(\varepsilon_r=${er}\) is:`, c: choices(lam, [3e8 / f, 3e8 / er / f, 3e8 * Math.sqrt(er) / f], 'm'), s: R`\(\lambda=\frac{c}{f\sqrt{\varepsilon_r}}=${eng(lam, 'm')}\).` };
  });

  // ================= Controls =================
  gen('second-order', 'controls', 0, 2, 'second-order response', function (r) {
    var wn = int(r, 2, 10), z = pick(r, [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]);
    var a = 2 * z * wn, K = wn * wn;
    var OS = 100 * Math.exp(-z * Math.PI / Math.sqrt(1 - z * z)), Ts = 4 / (z * wn);
    if (r() < 0.5) return { q: R`\(G(s)=\dfrac{${K}}{s(s+${sig(a)})}\) is placed in unity negative feedback. The percent overshoot of the step response is:`, c: choices(OS, [100 * z, 100 * Math.exp(-Math.PI / z) + 1, 100 * Math.exp(-z * Math.PI)], function (x) { return sig(x) + '%'; }), s: R`\(s^2+${sig(a)}s+${K}\): \(\omega_n=${wn}\), \(\zeta=${sig(a)}/(2\cdot${wn})=${z}\). \(\%OS=100e^{-\zeta\pi/\sqrt{1-\zeta^2}}=${sig(OS)}\%\).` };
    return { q: R`\(G(s)=\dfrac{${K}}{s(s+${sig(a)})}\) is placed in unity negative feedback. The 2% settling time is about:`, c: choices(Ts, [4 / wn, 4 * z * wn, 3 / (z * wn)], function (x) { return sig(x) + ' s'; }), s: R`\(\omega_n=${wn}\), \(\zeta=${z}\); \(T_s\approx4/(\zeta\omega_n)=${sig(Ts)}\) s.` };
  });
  gen('ess', 'controls', 0, 2, 'steady-state error', function (r) {
    var K = int(r, 2, 40), a = int(r, 1, 6), b = int(r, 1, 6);
    if (r() < 0.5) {
      var Kp = K / (a * b), e = 1 / (1 + Kp);
      return { q: R`\(G(s)=\dfrac{${K}}{(s+${a})(s+${b})}\) in unity feedback. The steady-state error to a unit step is:`, c: choices(e, [1 / Kp, 0, Kp / (1 + Kp)], function (x) { return sig(x); }), s: R`Type 0: \(K_p=G(0)=${sig(Kp)}\); \(e_{ss}=1/(1+K_p)=${sig(e)}\).` };
    }
    var Kv = K / a, ev = 1 / Kv;
    return { q: R`\(G(s)=\dfrac{${K}}{s(s+${a})}\) in unity feedback. The steady-state error to a unit ramp is:`, c: choices(ev, [0, 1 / (1 + Kv), a * K], function (x) { return sig(x); }), s: R`Type 1: \(K_v=\lim sG=${K}/${a}=${sig(Kv)}\); \(e_{ss}=1/K_v=${sig(ev)}\).` };
  });
  gen('routh-cubic', 'controls', 1, 2, 'Routh-Hurwitz', function (r) {
    var a2 = int(r, 1, 9), a1 = int(r, 1, 9);
    var Kmax = a2 * a1;
    return { q: R`For what range of K is \(s^3+${a2}s^2+${a1}s+K=0\) stable?`, c: choices(Kmax, [a2 + a1, a1, a2 * a1 * 2], function (x) { return '0 < K < ' + sig(x); }), s: R`Cubic Routh condition: \(a_2a_1>a_0\Rightarrow ${a2}\cdot${a1}>K\), with \(K>0\).` };
  });

  // ================= Communications =================
  gen('am-power', 'comms', 0, 1, 'AM power', function (r) {
    var Pc = int(r, 1, 20) * 100, m = pick(r, [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]);
    var Pt = Pc * (1 + m * m / 2);
    return { q: R`An AM transmitter has ${Pc} W carrier power and modulation index ${m}. Total transmitted power is:`, c: choices(Pt, [Pc * (1 + m), Pc * (1 + m * m), Pc * (1 + m * m / 4)], 'W'), s: R`\(P_t=P_c(1+m^2/2)=${Pc}(1+${sig(m * m / 2)})=${sig(Pt)}\) W.` };
  });
  gen('carson', 'comms', 0, 1, "Carson's rule", function (r) {
    var df = pick(r, [5, 10, 15, 25, 50, 75]), fm = pick(r, [1, 2, 3, 5, 10, 15]);
    var bw = 2 * (df + fm);
    return { q: R`An FM signal has ${df} kHz peak deviation and a ${fm} kHz modulating tone. Its Carson's-rule bandwidth is:`, c: choices(bw, [2 * fm, 2 * df, df + fm], function (x) { return x + ' kHz'; }), s: R`\(2(\Delta f+f_m)=2(${df}+${fm})=${bw}\) kHz. (β = ${sig(df / fm)}.)` };
  });
  gen('shannon', 'comms', 1, 2, 'Shannon capacity', function (r) {
    var B = pick(r, [3, 4, 10, 20, 100, 1000, 5000]) * 1e3, snrdb = pick(r, [10, 15, 20, 25, 30, 40]);
    var snr = Math.pow(10, snrdb / 10), C = B * Math.log2(1 + snr);
    return { q: R`A channel of bandwidth ${eng(B, 'Hz')} has an SNR of ${snrdb} dB. Its Shannon capacity is:`, c: choices(C, [B * Math.log2(1 + snrdb), 2 * B * Math.log2(1 + snr), B * Math.log10(1 + snr)], 'bit/s'), s: R`\(SNR=10^{${snrdb}/10}=${sig(snr)}\). \(C=B\log_2(1+SNR)=${eng(C, 'bit/s')}\). Convert dB first.` };
  });
  gen('pcm', 'comms', 1, 1, 'PCM bit rate', function (r) {
    var fmax = pick(r, [3.4, 4, 5, 8, 15, 20]), bits = pick(r, [8, 10, 12, 16]), ch = pick(r, [1, 2, 4, 8]);
    var fs = 2 * fmax, Rb = fs * bits * ch;
    return { q: R`${ch} channel${ch > 1 ? 's' : ''} of signals band-limited to ${fmax} kHz ${ch > 1 ? 'are' : 'is'} sampled at the Nyquist rate with ${bits} bits per sample. The total bit rate is:`, c: choices(Rb, [fmax * bits * ch, fs * bits, fs * Math.pow(2, bits) * ch / 1000], function (x) { return sig(x) + ' kbit/s'; }), s: R`\(f_s=2(${fmax})=${sig(fs)}\) kHz; \(R_b=${sig(fs)}\times${bits}\times${ch}=${sig(Rb)}\) kbit/s.` };
  });

  // ================= Networks =================
  gen('subnet', 'networks', 0, 2, 'subnetting', function (r) {
    var pre = int(r, 20, 30), o = [int(r, 10, 200), int(r, 0, 255), int(r, 0, 255), int(r, 1, 254)];
    if (r() < 0.5) {
      var hosts = Math.pow(2, 32 - pre) - 2;
      return { q: R`How many usable host addresses are in a /${pre} subnet?`, c: choices(hosts, [hosts + 2, Math.pow(2, pre) - 2, Math.pow(2, 31 - pre) - 2], function (x) { return commas(x); }), s: R`\(2^{32-${pre}}-2=${commas(hosts)}\).` };
    }
    var ip = ((o[0] << 24) >>> 0) + (o[1] << 16) + (o[2] << 8) + o[3];
    var mask = pre === 0 ? 0 : ((0xFFFFFFFF << (32 - pre)) >>> 0);
    function dq(x) { return [(x >>> 24) & 255, (x >>> 16) & 255, (x >>> 8) & 255, x & 255].join('.'); }
    var net = (ip & mask) >>> 0, bc = (net | (~mask >>> 0)) >>> 0;
    return { q: R`What is the network address of ${dq(ip)}/${pre}?`, c: choices(net, [bc, (ip & ((0xFFFFFFFF << (24 - Math.min(pre, 24) + 8)) >>> 0)) >>> 0 === net ? net + 256 : (ip & 0xFFFFFF00) >>> 0, net + 1], function (x) { return dq(x >>> 0); }), s: R`AND the address with the /${pre} mask (${dq(mask)}): network ${dq(net)}, broadcast ${dq(bc)}.` };
  });
  gen('tx-delay', 'networks', 0, 1, 'transmission delay', function (r) {
    var bytes = pick(r, [64, 512, 1000, 1500, 9000]), rate = pick(r, [10, 100, 1000, 10000]) * 1e6;
    var t = bytes * 8 / rate;
    return { q: R`What is the transmission delay of a ${bytes}-byte frame on a ${eng(rate, 'bit/s')} link?`, c: choices(t, [bytes / rate, bytes * 8 * rate / 1e12, t * 10], 's'), s: R`\(L/R=${bytes * 8}\text{ bits}/${eng(rate, 'bit/s')}=${eng(t, 's')}\). Convert bytes to bits.` };
  });

  // ================= Digital =================
  gen('hex-dec', 'digital', 0, 1, 'number systems', function (r) {
    var v = int(r, 16, 4095), kind = pick(r, ['h2d', 'd2h', 'b2d']);
    if (kind === 'h2d') return { q: R`\(${v.toString(16).toUpperCase()}_{16}\) in decimal is:`, c: choices(v, [parseInt(v.toString(16), 8) || v + 16, v + 10, parseInt(v.toString(16).replace(/[a-f]/g, '9'), 10)], function (x) { return String(Math.round(x)); }), s: R`Weight each hex digit by powers of 16: ${v.toString(16).toUpperCase().split('').map(function (d, i, a) { return d + '×16^' + (a.length - 1 - i); }).join(' + ')} = ${v}.` };
    if (kind === 'd2h') return { q: R`${v} in hexadecimal is:`, c: choices(v, [v + 1, v * 2, v + 16], function (x) { return x.toString(16).toUpperCase(); }).concat([]), s: R`Repeated division by 16 gives ${v.toString(16).toUpperCase()}\(_{16}\).` };
    var b = v % 256;
    return { q: R`\(${b.toString(2)}_2\) in decimal is:`, c: choices(b, [b + 1, b * 2, parseInt(b.toString(2).split('').reverse().join(''), 2)], function (x) { return String(x); }), s: R`Sum the powers of 2 where bits are 1: ${b}.` };
  });
  gen('twos', 'digital', 0, 2, "two's complement", function (r) {
    var v = int(r, -128, -1), bits = (v + 256).toString(2).padStart(8, '0');
    var unsigned = v + 256, onesc = -(255 - unsigned);
    return { q: R`The 8-bit two's complement number ${bits} equals:`, c: choices(v, [unsigned, onesc, -(unsigned & 127)], function (x) { return String(x); }), s: R`MSB weight is −128: \(-128+${unsigned - 128}=${v}\). (Or invert, add 1, and negate.)` };
  });
  gen('ff-count', 'digital', 1, 1, 'counter flip-flops', function (r) {
    var N = int(r, 3, 200), n = Math.ceil(Math.log2(N));
    return { q: R`A mod-${N} counter needs at least how many flip-flops?`, c: choices(n, [n + 1, Math.floor(Math.log2(N)) === n ? n - 1 : Math.floor(Math.log2(N)), N], function (x) { return String(x); }), s: R`\(\lceil\log_2${N}\rceil=${n}\).` };
  });
  gen('fmax', 'digital', 2, 2, 'maximum clock frequency', function (r) {
    var tcq = int(r, 1, 5), tl = int(r, 2, 20), ts = int(r, 1, 4);
    var T = (tcq + tl + ts) * 1e-9;
    return { q: R`A register-to-register path has \(t_{clk\to Q}=${tcq}\) ns, ${tl} ns of logic, and ${ts} ns setup. The maximum clock frequency is:`, c: choices(1 / T, [1 / (tl * 1e-9), 1 / ((tcq + tl) * 1e-9), 1 / ((tl + ts) * 1e-9)], 'Hz'), s: R`\(T_{min}=${tcq}+${tl}+${ts}=${tcq + tl + ts}\) ns; \(f_{max}=${eng(1 / T, 'Hz')}\).` };
  });

  // ================= Computer systems =================
  gen('amat', 'compsys', 0, 1, 'AMAT', function (r) {
    var th = pick(r, [0.5, 1, 2]), mr = pick(r, [0.02, 0.03, 0.05, 0.08, 0.1]), mp = pick(r, [20, 50, 80, 100, 200]);
    var a = th + mr * mp;
    return { q: R`A cache has ${th} ns hit time, ${mr * 100}% miss rate, and ${mp} ns miss penalty. The AMAT is:`, c: choices(a, [mr * mp, th + (1 - mr) * mp, th * (1 - mr) + mr * mp === a ? a + 1 : th * (1 - mr) + mr * mp], function (x) { return sig(x) + ' ns'; }), s: R`\(${th}+${mr}(${mp})=${sig(a)}\) ns.` };
  });
  gen('cache-bits', 'compsys', 0, 2, 'cache address fields', function (r) {
    var size = pick(r, [8, 16, 32, 64, 128, 256]) * 1024, blk = pick(r, [16, 32, 64, 128]), ways = pick(r, [1, 2, 4, 8]), A = 32;
    var off = Math.log2(blk), idx = Math.log2(size / (blk * ways)), tag = A - idx - off;
    return { q: R`A ${size / 1024} KiB ${ways === 1 ? 'direct-mapped' : ways + '-way set-associative'} cache with ${blk}-byte blocks uses 32-bit addresses. How many tag bits are there?`, c: choices(tag, [A - off, tag + Math.log2(ways) === tag ? tag + 2 : tag - Math.log2(ways) || tag + 3, idx], function (x) { return String(x); }), s: R`Offset \(\log_2${blk}=${off}\). Sets \(=${size}/(${blk}\cdot${ways})=${size / (blk * ways)}\) → index ${idx}. Tag \(=32-${idx}-${off}=${tag}\).` };
  });
  gen('cpu-time', 'compsys', 0, 1, 'CPU time', function (r) {
    var IC = pick(r, [1, 2, 5, 10]) * 1e9, cpi = pick(r, [1, 1.2, 1.5, 2, 2.5, 3]), f = pick(r, [1, 2, 2.5, 3, 4]) * 1e9;
    var t = IC * cpi / f;
    return { q: R`A program runs \(${IC / 1e9}\times10^9\) instructions at CPI ${cpi} on a ${eng(f, 'Hz')} processor. CPU time is:`, c: choices(t, [IC / f, IC * f / cpi / 1e18, IC * cpi * f / 1e18], 's'), s: R`\(IC\times CPI/f=(${IC / 1e9}\times10^9)(${cpi})/(${f / 1e9}\times10^9)=${sig(t)}\) s.` };
  });
  gen('pipeline', 'compsys', 0, 1, 'pipeline cycles', function (r) {
    var k = pick(r, [4, 5, 6, 7, 8]), n = int(r, 10, 1000);
    return { q: R`An ideal ${k}-stage pipeline (no stalls) executes ${n} instructions in how many cycles?`, c: choices(k + n - 1, [k * n, n, k + n], function (x) { return commas(x); }), s: R`\(k+n-1=${k}+${n}-1=${k + n - 1}\).` };
  });

  // ================= Software =================
  gen('bsearch', 'software', 0, 2, 'binary search comparisons', function (r) {
    var n = pick(r, [100, 500, 1000, 5000, 10000, 65536, 1e5, 1e6]);
    var c = Math.floor(Math.log2(n)) + 1;
    return { q: R`What is the maximum number of comparisons binary search needs on ${commas(n)} sorted items?`, c: choices(c, [n / 2, Math.ceil(Math.log10(n)), c + 5], function (x) { return commas(x); }), s: R`\(\lfloor\log_2${commas(n)}\rfloor+1=${c}\).` };
  });

  // Units post-processing: generators may return fmt instead of formatting their choice list.
  G.forEach(function (g) {
    var orig = g.gen;
    g.gen = function (r) {
      var out = orig(r);
      if (out.fmt) {
        var u = out.fmt;
        out.c = out.c.map(function (v) { return typeof v === 'number' ? eng(v, u) : v; });
        // re-dedupe after formatting
        var seen = [], cc = [];
        out.c.forEach(function (s) { if (seen.indexOf(s) < 0) { seen.push(s); cc.push(s); } });
        out.c = cc;
        delete out.fmt;
      }
      if (out.type !== 'num') out.a = 0;
      return out;
    };
  });

  FE.GENERATORS = G;
  FE.fmt = { eng: eng, sig: sig };

  /* Typeset units that end up inside math (e.g. "201 µV" from eng()) upright,
     with a thin space, instead of as italic variables. */
  var UNIT_RE = /(\d)\s+(µ|[pnmkMG])?(Ω|V|A|W|Hz|s|F|H|S|T|m|bit\/s|rad\/s|kvar|rpm)(?![A-Za-z])/g;
  FE.texPrep = function (src) {
    return src.replace(UNIT_RE, function (m, d, p, u) {
      var pre = p === 'µ' ? '\\mu' : p ? '\\text{' + p + '}' : '';
      var unit = u === 'Ω' ? '\\Omega' : '\\text{' + u + '}';
      return d + '\\ ' + pre + unit;
    });
  };
})(typeof window !== 'undefined' ? window : globalThis);
