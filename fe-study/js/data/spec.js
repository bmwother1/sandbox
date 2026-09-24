/* FE Electrical and Computer exam blueprint.
   Knowledge areas and question ranges follow the NCEES FE Electrical and
   Computer CBT specification (effective July 2020). 110 questions total. */
window.FE = window.FE || {};

FE.EXAM = {
  name: 'FE Electrical and Computer',
  questions: 110,
  minutes: 320, // 5 h 20 min of exam time inside a 6 h appointment
  sectionSplit: 55, // scheduled 25-minute break is offered after the first half
  defaultExamDate: '2026-10-15',
  defaultStartDate: '2026-09-24',
};

FE.TOPICS = [
  { id: 'math', name: 'Mathematics', short: 'Math', min: 11, max: 17,
    subs: ['Algebra and trigonometry', 'Complex numbers', 'Discrete mathematics', 'Analytic geometry', 'Calculus', 'Differential equations', 'Linear algebra', 'Vector analysis'] },
  { id: 'prob', name: 'Probability and Statistics', short: 'Prob & Stats', min: 4, max: 6,
    subs: ['Measures of central tendency and dispersion', 'Probability distributions', 'Expected value in decision making', 'Estimation for a single mean (point, confidence intervals)'] },
  { id: 'ethics', name: 'Ethics and Professional Practice', short: 'Ethics', min: 3, max: 5,
    subs: ['Codes of ethics (professional and technical societies)', 'NCEES Model Law and Model Rules', 'Intellectual property (copyright, trade secrets, patents, trademarks)', 'Safety'] },
  { id: 'econ', name: 'Engineering Economics', short: 'Econ', min: 3, max: 5,
    subs: ['Time value of money', 'Cost estimation', 'Risk identification', 'Analysis (cost-benefit, trade-off, breakeven)'] },
  { id: 'materials', name: 'Properties of Electrical Materials', short: 'Materials', min: 4, max: 6,
    subs: ['Semiconductor materials (tunneling, diffusion/drift current, energy bands, doping bands, p-n theory)', 'Electrical (conductivity, resistivity, permittivity, magnetic permeability)', 'Thermal (conductivity, expansion)'] },
  { id: 'circuits', name: 'Circuit Analysis (DC and AC Steady State)', short: 'Circuits', min: 15, max: 23,
    subs: ['KCL, KVL', 'Series/parallel equivalent circuits', 'Thevenin and Norton theorems', 'Node and loop analysis', 'Waveform analysis (RMS, average, frequency, phase, wavelength)', 'Phasors', 'Impedance'] },
  { id: 'linsys', name: 'Linear Systems', short: 'Linear Systems', min: 5, max: 8,
    subs: ['Frequency/transient response', 'Resonance', 'Laplace transforms', 'Transfer functions'] },
  { id: 'dsp', name: 'Signal Processing', short: 'Signal Proc.', min: 5, max: 8,
    subs: ['Sampling (aliasing, Nyquist theorem)', 'Analog filters', 'Digital filters (difference equations, Z-transforms)'] },
  { id: 'electronics', name: 'Electronics', short: 'Electronics', min: 7, max: 11,
    subs: ['Solid-state fundamentals', 'Discrete devices (diodes, transistors, BJT, CMOS) and models', 'Bias circuits', 'Amplifiers (single-stage/common emitter, differential)', 'Operational amplifiers (ideal, non-ideal)', 'Instrumentation (measurements, data acquisition, transducers)', 'Power electronics'] },
  { id: 'power', name: 'Power Systems', short: 'Power', min: 8, max: 12,
    subs: ['Power theory (power factor, single and three phase, voltage regulation)', 'Transmission and distribution', 'Transformers (single-phase and three-phase, connections)', 'Motors and generators (synchronous, induction, DC)'] },
  { id: 'em', name: 'Electromagnetics', short: 'EM', min: 5, max: 8,
    subs: ['Electrostatics/magnetostatics', 'Wave propagation', 'Transmission lines (high frequency)', 'Electromagnetic compatibility'] },
  { id: 'controls', name: 'Control Systems', short: 'Controls', min: 6, max: 9,
    subs: ['Block diagrams (feed-forward, feedback)', 'Bode plots', 'Closed-loop and open-loop response', 'Controller performance (steady-state error, settling time, overshoot)', 'Stability', 'State variables'] },
  { id: 'comms', name: 'Communications', short: 'Comms', min: 5, max: 8,
    subs: ['Basic modulation/demodulation (AM, FM, PCM)', 'Fourier transforms/Fourier series', 'Multiplexing (TDM, FDM, CDM)', 'Digital communications'] },
  { id: 'networks', name: 'Computer Networks', short: 'Networks', min: 4, max: 6,
    subs: ['Routing and switching', 'Network topologies/frameworks/models', 'Local area networks'] },
  { id: 'digital', name: 'Digital Systems', short: 'Digital', min: 8, max: 12,
    subs: ['Number systems', 'Boolean logic', 'Logic gates and circuits', 'Logic minimization (SOP, POS, Karnaugh maps)', 'Flip-flops and counters', 'Programmable logic devices and gate arrays', 'State machine design', 'Data path/controller design', 'Timing (diagrams, asynchronous inputs, races, hazards)'] },
  { id: 'compsys', name: 'Computer Systems', short: 'Computer Sys.', min: 5, max: 8,
    subs: ['Architecture (pipelining, cache memory)', 'Microprocessors', 'Memory technology and systems', 'Interfacing'] },
  { id: 'software', name: 'Software Engineering', short: 'Software', min: 4, max: 6,
    subs: ['Algorithms (sorting, searching, complexity, big-O)', 'Data structures', 'Software implementation (iteration, recursion, flow charts, pseudocode)', 'Software design methods'] },
];

FE.topicById = function (id) {
  for (var i = 0; i < FE.TOPICS.length; i++) if (FE.TOPICS[i].id === id) return FE.TOPICS[i];
  return null;
};

/* Study units: one unit is a focused 75-90 minute block (lesson part + practice).
   Order front-loads the heaviest, most foundational areas and slots the quick
   point-earners (prob, econ, ethics) between heavy blocks. */
FE.UNITS = [
  ['math', 0], ['math', 1], ['math', 2],
  ['circuits', 0], ['circuits', 1], ['circuits', 2], ['circuits', 3], ['circuits', 4],
  ['econ', 0],
  ['linsys', 0], ['linsys', 1],
  ['materials', 0],
  ['electronics', 0], ['electronics', 1], ['electronics', 2],
  ['prob', 0],
  ['digital', 0], ['digital', 1], ['digital', 2],
  ['ethics', 0],
  ['power', 0], ['power', 1], ['power', 2],
  ['controls', 0], ['controls', 1],
  ['compsys', 0], ['compsys', 1],
  ['software', 0],
  ['networks', 0],
  ['dsp', 0], ['dsp', 1],
  ['comms', 0], ['comms', 1],
  ['em', 0], ['em', 1],
].map(function (u) { return { id: 'u:' + u[0] + ':' + u[1], topic: u[0], part: u[1] }; });

/* Questions per topic on a 110-question mock, from range midpoints scaled to 110
   with largest-remainder rounding. */
FE.mockAllocation = function (total) {
  total = total || FE.EXAM.questions;
  var mids = FE.TOPICS.map(function (t) { return (t.min + t.max) / 2; });
  var sum = mids.reduce(function (a, b) { return a + b; }, 0);
  var raw = mids.map(function (m) { return m * total / sum; });
  var alloc = raw.map(Math.floor);
  var left = total - alloc.reduce(function (a, b) { return a + b; }, 0);
  var order = raw.map(function (r, i) { return [r - Math.floor(r), i]; }).sort(function (a, b) { return b[0] - a[0]; });
  for (var k = 0; k < left; k++) alloc[order[k][1]]++;
  var out = {};
  FE.TOPICS.forEach(function (t, i) { out[t.id] = alloc[i]; });
  return out;
};
