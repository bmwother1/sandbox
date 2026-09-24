/* Lessons: Electrical Materials, Circuit Analysis, Linear Systems, Signal Processing. */
(function (root) {
  var FE = root.FE = root.FE || {};
  FE.LESSONS = FE.LESSONS || {};
  var R = String.raw;

  FE.LESSONS.materials = {
    handbook: 'Electrical and Computer Engineering chapter (Electrical properties; Semiconductor) and Materials Science',
    parts: [
      {
        title: 'Conductors, dielectrics, magnetics, semiconductors',
        recall: 'R = ρL/A. Conductivity σ = q(nμn + pμp). Mass action: n·p = ni².',
        html: R`
<h3>Resistivity and conductivity</h3>
<div class="eq">\[R=\frac{\rho L}{A}\qquad \sigma=\frac1\rho\qquad R_T=R_0[1+\alpha(T-T_0)]\]</div>
<ul>
<li>Copper \(\rho\approx1.72\times10^{-8}\ \Omega\cdot\text{m}\), aluminum \(\approx2.8\times10^{-8}\ \Omega\cdot\text{m}\). Metals have positive \(\alpha\) (resistance rises with temperature); intrinsic semiconductors have negative \(\alpha\).</li>
<li>Doubling the length doubles \(R\). Doubling the diameter quarters \(R\) (area goes as \(d^2\)).</li>
<li>Circular mil: area of a wire 1 mil in diameter. \(A_{cmil}=d_{mil}^2\).</li>
</ul>

<h3>Dielectrics: permittivity</h3>
<p>\(\varepsilon=\varepsilon_r\varepsilon_0\) with \(\varepsilon_0=8.854\times10^{-12}\) F/m. Parallel plates: \(C=\varepsilon A/d\). Inserting a dielectric multiplies capacitance by \(\varepsilon_r\). Dielectric strength is the field at breakdown (V/m).</p>

<h3>Magnetic materials: permeability</h3>
<p>\(\mu=\mu_r\mu_0\) with \(\mu_0=4\pi\times10^{-7}\) H/m. Diamagnetic \(\mu_r\) slightly below 1, paramagnetic slightly above 1, ferromagnetic \(\mu_r\gg1\) (iron, nickel, cobalt) with hysteresis and saturation. Above the Curie temperature a ferromagnet becomes paramagnetic. Soft magnetic materials (narrow hysteresis loop) suit transformer cores; hard materials suit permanent magnets.</p>

<h3>Semiconductors</h3>
<ul>
<li>Band gaps at 300 K: Si ≈ 1.12 eV, Ge ≈ 0.66 eV, GaAs ≈ 1.42 eV. Insulators have large gaps; metals have overlapping bands.</li>
<li>Intrinsic carrier concentration of Si ≈ \(10^{10}\) cm\(^{-3}\) at 300 K (older texts use \(1.5\times10^{10}\)).</li>
<li>Donors (group V: P, As, Sb) make n-type; acceptors (group III: B, Ga, In) make p-type.</li>
<li>Mass action law: \(np=n_i^2\). For n-type with \(N_D\gg n_i\): \(n\approx N_D\), \(p\approx n_i^2/N_D\).</li>
<li>Drift current density \(J=q(n\mu_n+p\mu_p)E\), so \(\sigma=q(n\mu_n+p\mu_p)\). Electron mobility exceeds hole mobility (Si: about 1350 vs 480 cm²/V·s).</li>
<li>Diffusion current \(J_n=qD_n\,dn/dx\). Einstein relation \(D/\mu=kT/q=V_T\approx25.9\) mV at 300 K.</li>
<li>p-n junction: diffusion builds a depletion region with built-in potential \(V_{bi}=V_T\ln(N_AN_D/n_i^2)\) (≈0.6-0.8 V for Si). Forward bias shrinks the barrier; reverse bias widens it.</li>
<li>Tunneling: with very heavy doping the depletion region is thin enough for carriers to tunnel (Zener breakdown at low voltages, tunnel diodes). Higher-voltage breakdown is avalanche.</li>
</ul>

<h3>Thermal properties</h3>
<p>Thermal expansion \(\Delta L=\alpha L\Delta T\). Heat conduction \(\dot Q=kA\,\Delta T/L\); thermal resistance \(R_{th}=L/(kA)\), so junction temperature \(T_J=T_A+P\,R_{\theta JA}\).</p>
<div class="example"><b>Example.</b> Si doped with \(N_D=10^{16}\) cm\(^{-3}\): \(n=10^{16}\), \(p=10^{20}/10^{16}=10^4\) cm\(^{-3}\). \(\sigma\approx qn\mu_n=1.6\times10^{-19}(10^{16})(1350)=2.16\) S/cm.</div>
`
      }
    ]
  };

  FE.LESSONS.circuits = {
    handbook: 'Electrical and Computer Engineering chapter: DC Circuits, AC Circuits',
    parts: [
      {
        title: 'DC fundamentals, KCL/KVL, dividers',
        recall: 'Voltage divider: Vx = V·Rx/ΣR. Current divider (two branches): I1 = I·R2/(R1 + R2).',
        html: R`
<h3>The basics, precisely</h3>
<ul>
<li>Ohm's law \(V=IR\). Power \(P=VI=I^2R=V^2/R\).</li>
<li>Passive sign convention: if current enters the + terminal, \(P=VI\) is absorbed. Negative absorbed power means the element supplies power.</li>
<li><b>KCL:</b> the sum of currents leaving a node is zero. <b>KVL:</b> the sum of voltage drops around any loop is zero.</li>
<li>Energy \(W=Pt\). 1 kWh = 3.6 MJ.</li>
</ul>

<h3>Series and parallel</h3>
<div class="eq">\[R_{series}=\sum R_i\qquad \frac{1}{R_{par}}=\sum\frac1{R_i}\qquad R_1\|R_2=\frac{R_1R_2}{R_1+R_2}\]</div>
<p>Series elements share current; parallel elements share voltage. \(n\) equal resistors in parallel: \(R/n\).</p>
<div class="eq">\[V_x=V\frac{R_x}{R_1+R_2+\dots}\qquad I_1=I\frac{R_2}{R_1+R_2}\]</div>
<p>The current divider sends more current through the <em>smaller</em> resistor.</p>

<h3>Delta-wye conversion</h3>
<div class="eq">\[R_{Y,a}=\frac{R_{ab}R_{ca}}{R_{ab}+R_{bc}+R_{ca}}\qquad R_{\Delta,ab}=\frac{R_aR_b+R_bR_c+R_cR_a}{R_c}\]</div>
<p>Balanced: \(R_Y=R_\Delta/3\).</p>

<h3>Sources</h3>
<ul>
<li>Ideal voltage source: fixed voltage, any current. Ideal current source: fixed current, any voltage. Never put ideal voltage sources in parallel or current sources in series unless they agree.</li>
<li>Dependent sources (VCVS, CCCS, VCCS, CCVS) stay in the circuit when you find Thevenin resistance.</li>
<li>Practical source: voltage source \(V_s\) with series \(R_s\) is equivalent to current source \(V_s/R_s\) with parallel \(R_s\) (source transformation).</li>
</ul>
<div class="example"><b>Example.</b> 12 V across 2 kΩ in series with (6 kΩ ‖ 3 kΩ). \(6\|3=2\) kΩ, total 4 kΩ, \(I=3\) mA, voltage across the parallel pair \(=6\) V, current in the 3 kΩ = 2 mA.</div>
<div class="tip"><b>Speed:</b> redraw messy circuits by labeling nodes first. Resistors between the same two nodes are in parallel no matter how they are drawn.</div>
`
      },
      {
        title: 'Node and mesh analysis, superposition',
        recall: 'Node: Σ (Vn − Vk)/R = source currents out. Mesh: Σ IR drops = Σ source voltages around the loop.',
        html: R`
<h3>Nodal analysis (preferred for most FE problems)</h3>
<ol>
<li>Pick a reference (ground) node, usually the one with most connections.</li>
<li>Label unknown node voltages. Nodes tied to ground through a voltage source are known.</li>
<li>Write KCL at each unknown node: sum of currents leaving = 0, with each resistor current \((V_n-V_k)/R\).</li>
<li>Solve (Cramer's rule or calculator equation solver).</li>
</ol>
<p><b>Supernode:</b> when a voltage source sits between two unknown nodes, enclose both in one KCL equation and add the constraint \(V_a-V_b=V_s\).</p>
<div class="example"><b>Example.</b> Node \(V\) connects to a 10 V source through 2 Ω, to ground through 4 Ω, and a 1 A source injects into the node. KCL: \((V-10)/2+V/4=1\Rightarrow 3V/4=6\Rightarrow V=8\) V.</div>

<h3>Mesh analysis</h3>
<ol>
<li>Assign clockwise mesh currents in each window of a planar circuit.</li>
<li>KVL in each mesh; a resistor shared by meshes 1 and 2 carries \(I_1-I_2\).</li>
<li>A current source on the outside of a mesh fixes that mesh current. A current source shared by two meshes forms a <b>supermesh</b>.</li>
</ol>
<p>Rule of thumb: fewer nodes than meshes → nodal; fewer meshes → mesh.</p>

<h3>Superposition</h3>
<p>For linear circuits, the response equals the sum of responses to each independent source acting alone. Turn off voltage sources by shorting them, current sources by opening them. Dependent sources stay on. Superposition works for voltage and current, not power (power is quadratic).</p>
<div class="trap"><b>Trap:</b> an answer choice built from adding powers computed per source is wrong. Add the currents first, then compute power.</div>
<p>Superposition is also how you handle circuits with a DC source and an AC source at different frequencies: solve each separately and add in the time domain.</p>
`
      },
      {
        title: 'Thevenin, Norton, max power, C and L',
        recall: 'R_Th = V_oc / I_sc. Max power when R_L = R_Th, P_max = V_Th² / (4R_Th).',
        html: R`
<h3>Thevenin and Norton equivalents</h3>
<ul>
<li>\(V_{Th}\) = open-circuit voltage at the terminals.</li>
<li>\(I_N\) = short-circuit current at the terminals.</li>
<li>\(R_{Th}=V_{oc}/I_{sc}\). With independent sources only, \(R_{Th}\) = resistance seen with all independent sources turned off.</li>
<li>With dependent sources: turn off independent sources, apply a test source \(V_t\) and find \(I_t\); \(R_{Th}=V_t/I_t\). Or use \(V_{oc}/I_{sc}\).</li>
<li>Norton: \(I_N=V_{Th}/R_{Th}\) in parallel with \(R_{Th}\).</li>
</ul>

<h3>Maximum power transfer</h3>
<div class="eq">\[R_L=R_{Th}\quad\Rightarrow\quad P_{max}=\frac{V_{Th}^2}{4R_{Th}}\]</div>
<p>Efficiency at maximum power transfer is only 50%. For AC, the load for maximum power is the complex conjugate \(Z_L=Z_{Th}^*\).</p>

<h3>Capacitors and inductors</h3>
<table><tr><th></th><th>Capacitor</th><th>Inductor</th></tr>
<tr><td>i-v</td><td>\(i=C\,dv/dt\)</td><td>\(v=L\,di/dt\)</td></tr>
<tr><td>Energy</td><td>\(\tfrac12CV^2\)</td><td>\(\tfrac12LI^2\)</td></tr>
<tr><td>DC steady state</td><td>Open circuit</td><td>Short circuit</td></tr>
<tr><td>Cannot change instantly</td><td>Voltage</td><td>Current</td></tr>
<tr><td>Series</td><td>\(1/C=\sum 1/C_i\)</td><td>\(L=\sum L_i\)</td></tr>
<tr><td>Parallel</td><td>\(C=\sum C_i\)</td><td>\(1/L=\sum1/L_i\)</td></tr></table>
<p>Capacitors combine like conductances (opposite of resistors); inductors combine like resistors.</p>
<div class="example"><b>Example.</b> 24 V source, 4 Ω series, 12 Ω to ground at the output. \(V_{Th}=24\cdot12/16=18\) V, \(R_{Th}=4\|12=3\) Ω, \(P_{max}=18^2/(4\cdot3)=27\) W.</div>
<div class="tip"><b>DC steady state:</b> replace capacitors with opens and inductors with shorts, then solve a resistor circuit. This is the setup for every transient problem.</div>
`
      },
      {
        title: 'AC waveforms, phasors, impedance',
        recall: 'Sine RMS = Vm/√2. Z_L = jωL, Z_C = 1/(jωC) = −j/(ωC). ω = 2πf.',
        html: R`
<h3>Sinusoids</h3>
<p>\(v(t)=V_m\cos(\omega t+\phi)\): amplitude \(V_m\), angular frequency \(\omega=2\pi f\) (rad/s), period \(T=1/f\), phase \(\phi\). Wavelength \(\lambda=v/f\) (in free space \(v=c=3\times10^8\) m/s).</p>
<p>Phase comparisons: convert both signals to the same function (cos or sin) and the same sign first. \(\sin\omega t=\cos(\omega t-90^\circ)\). "Leads" means reaches its peak earlier (larger phase angle).</p>

<h3>Average and RMS</h3>
<div class="eq">\[F_{avg}=\frac1T\int_0^T f\,dt\qquad F_{rms}=\sqrt{\frac1T\int_0^T f^2\,dt}\]</div>
<table><tr><th>Waveform (peak \(V_m\))</th><th>Average</th><th>RMS</th></tr>
<tr><td>Sine (full cycle)</td><td>0</td><td>\(V_m/\sqrt2\)</td></tr>
<tr><td>Full-wave rectified sine</td><td>\(2V_m/\pi\)</td><td>\(V_m/\sqrt2\)</td></tr>
<tr><td>Half-wave rectified sine</td><td>\(V_m/\pi\)</td><td>\(V_m/2\)</td></tr>
<tr><td>Symmetric square (±\(V_m\))</td><td>0</td><td>\(V_m\)</td></tr>
<tr><td>Triangle / sawtooth</td><td>0 (symmetric)</td><td>\(V_m/\sqrt3\)</td></tr>
<tr><td>Pulse train, 0 to \(V_m\), duty \(D\)</td><td>\(DV_m\)</td><td>\(V_m\sqrt D\)</td></tr></table>
<p>RMS of a sum of a DC value and sinusoids at different frequencies: \(\sqrt{V_{dc}^2+V_{1,rms}^2+V_{2,rms}^2+\dots}\).</p>

<h3>Phasors</h3>
<p>\(V_m\cos(\omega t+\phi)\leftrightarrow \mathbf V=V_m\angle\phi\) (or \(V_{rms}\angle\phi\), check the handbook convention and be consistent). Differentiation becomes multiplication by \(j\omega\); integration becomes division by \(j\omega\).</p>

<h3>Impedance</h3>
<div class="eq">\[Z_R=R\qquad Z_L=j\omega L\qquad Z_C=\frac{1}{j\omega C}=-\frac{j}{\omega C}\]</div>
<ul>
<li>\(Z=R+jX\). Inductive reactance is positive (current lags voltage); capacitive reactance is negative (current leads). Mnemonic: <b>ELI the ICE man</b>.</li>
<li>Admittance \(Y=1/Z=G+jB\).</li>
<li>All DC techniques (dividers, node, mesh, Thevenin, superposition) work with complex impedances.</li>
</ul>
<div class="example"><b>Example.</b> \(R=30\) Ω in series with \(L=0.1\) H at 60 Hz: \(X_L=2\pi(60)(0.1)=37.7\) Ω, \(Z=30+j37.7=48.2\angle51.5^\circ\) Ω. With 120 V rms applied, \(I=2.49\) A rms lagging by 51.5°.</div>
`
      },
      {
        title: 'AC circuit analysis and AC Thevenin',
        recall: 'AC max power: Z_L = Z_Th*. Series RLC: Z = R + j(ωL − 1/(ωC)).',
        html: R`
<h3>Working AC problems fast</h3>
<ol>
<li>Convert every source to a phasor and every element to an impedance at the source frequency.</li>
<li>Combine impedances (series add; parallel \(Z_1Z_2/(Z_1+Z_2)\)).</li>
<li>Solve with dividers, node or mesh equations in complex arithmetic.</li>
<li>Convert back to the time domain only if asked.</li>
</ol>
<p>If sources have different frequencies you must use superposition, one frequency at a time.</p>

<h3>Series and parallel RLC at a single frequency</h3>
<ul>
<li>Series RLC: \(Z=R+j(\omega L-1/\omega C)\). Below resonance it looks capacitive, above resonance inductive.</li>
<li>Parallel RLC: \(Y=1/R+j(\omega C-1/\omega L)\). Below resonance it looks inductive, above resonance capacitive.</li>
<li>At resonance \(\omega_0=1/\sqrt{LC}\), reactances cancel: series \(Z=R\) (minimum), parallel \(Z=R\) (maximum).</li>
</ul>

<h3>AC Thevenin and maximum power</h3>
<p>Find \(\mathbf V_{Th}\) (open-circuit phasor) and \(Z_{Th}\) exactly as in DC. For maximum average power:</p>
<div class="eq">\[Z_L=Z_{Th}^*\quad\Rightarrow\quad P_{max}=\frac{|V_{Th,rms}|^2}{4R_{Th}}\]</div>
<p>If the load must be purely resistive, the best choice is \(R_L=|Z_{Th}|\).</p>

<h3>Average power in AC circuits</h3>
<p>\(P=V_{rms}I_{rms}\cos(\theta_v-\theta_i)\). Only resistors absorb average power; ideal L and C absorb none. (Complex power, power factor, and three-phase are in Power Systems.)</p>
<div class="example"><b>Example.</b> Source \(10\angle0^\circ\) V rms with \(Z_{Th}=4+j3\) Ω. Best load \(4-j3\) Ω: current \(=10/8=1.25\) A, \(P=1.25^2\cdot4=6.25\) W \(=10^2/(4\cdot4)\).</div>
<div class="trap"><b>Trap:</b> peak versus RMS. \(P=\tfrac12V_mI_m\cos\theta\) with peak phasors, \(P=V_{rms}I_{rms}\cos\theta\) with RMS. Mixing them gives an answer off by exactly 2, and that answer is always among the choices.</div>
`
      }
    ]
  };

  FE.LESSONS.linsys = {
    handbook: 'Electrical and Computer Engineering chapter (RC and RL transients, resonance) and Mathematics (Laplace transforms)',
    parts: [
      {
        title: 'Transients and resonance',
        recall: 'x(t) = x(∞) + [x(0+) − x(∞)]e^(−t/τ). τ = RC or L/R. ω0 = 1/√(LC).',
        html: R`
<h3>First-order transients (RC and RL)</h3>
<div class="eq">\[x(t)=x(\infty)+\big[x(0^+)-x(\infty)\big]e^{-t/\tau}\qquad \tau_{RC}=R_{Th}C\qquad \tau_{RL}=\frac{L}{R_{Th}}\]</div>
<ol>
<li>Find \(v_C(0^-)\) or \(i_L(0^-)\) from the DC steady state before switching.</li>
<li>Continuity: \(v_C(0^+)=v_C(0^-)\), \(i_L(0^+)=i_L(0^-)\).</li>
<li>Find \(x(\infty)\) from the DC steady state after switching.</li>
<li>\(R_{Th}\) is seen by the C or L with sources off, in the post-switch circuit.</li>
</ol>
<p>After \(1\tau\): 63.2% of the change complete; \(3\tau\): 95%; \(5\tau\): 99.3%.</p>
<div class="example"><b>Example.</b> A 10 µF capacitor charges through 1 kΩ from 0 to 5 V. \(\tau=10\) ms; \(v(10\text{ ms})=5(1-e^{-1})=3.16\) V.</div>

<h3>Second-order (RLC) transients</h3>
<p>Series RLC: \(\alpha=R/(2L)\); parallel RLC: \(\alpha=1/(2RC)\). Both: \(\omega_0=1/\sqrt{LC}\), \(\zeta=\alpha/\omega_0\).</p>
<ul>
<li>\(\alpha>\omega_0\): overdamped (two real roots).</li>
<li>\(\alpha=\omega_0\): critically damped.</li>
<li>\(\alpha<\omega_0\): underdamped, rings at \(\omega_d=\sqrt{\omega_0^2-\alpha^2}\).</li>
</ul>
<p>Roots: \(s=-\alpha\pm\sqrt{\alpha^2-\omega_0^2}\).</p>

<h3>Resonance and frequency response</h3>
<div class="eq">\[\omega_0=\frac1{\sqrt{LC}}\qquad Q_{series}=\frac{\omega_0L}{R}=\frac{1}{R}\sqrt{\frac LC}\qquad Q_{parallel}=\frac{R}{\omega_0L}=R\sqrt{\frac CL}\qquad BW=\frac{\omega_0}{Q}\]</div>
<ul>
<li>Series RLC: \(BW=R/L\) rad/s. Parallel RLC: \(BW=1/(RC)\) rad/s.</li>
<li>Half-power (−3 dB) frequencies satisfy \(\omega_1\omega_2=\omega_0^2\) and \(\omega_2-\omega_1=BW\).</li>
<li>At series resonance the voltage across L (or C) is \(Q\) times the source voltage.</li>
</ul>
<div class="trap"><b>Trap:</b> hertz versus rad/s. \(f_0=1/(2\pi\sqrt{LC})\). Check which one the answers use.</div>
`
      },
      {
        title: 'Laplace transforms and transfer functions',
        recall: 'Final value: f(∞) = lim s→0 of sF(s) (only if stable). Initial value: f(0+) = lim s→∞ of sF(s).',
        html: R`
<h3>Transform pairs you must recognize</h3>
<table><tr><th>\(f(t)\), \(t\ge0\)</th><th>\(F(s)\)</th></tr>
<tr><td>\(\delta(t)\)</td><td>1</td></tr>
<tr><td>\(u(t)\)</td><td>\(1/s\)</td></tr>
<tr><td>\(t\)</td><td>\(1/s^2\)</td></tr>
<tr><td>\(e^{-at}\)</td><td>\(1/(s+a)\)</td></tr>
<tr><td>\(te^{-at}\)</td><td>\(1/(s+a)^2\)</td></tr>
<tr><td>\(\sin\omega t\)</td><td>\(\omega/(s^2+\omega^2)\)</td></tr>
<tr><td>\(\cos\omega t\)</td><td>\(s/(s^2+\omega^2)\)</td></tr>
<tr><td>\(e^{-at}\sin\omega t\)</td><td>\(\omega/((s+a)^2+\omega^2)\)</td></tr>
<tr><td>\(e^{-at}\cos\omega t\)</td><td>\((s+a)/((s+a)^2+\omega^2)\)</td></tr></table>
<p>Properties: \(\mathcal L\{f'\}=sF(s)-f(0)\); \(\mathcal L\{\int f\}=F(s)/s\); time shift \(f(t-T)u(t-T)\leftrightarrow e^{-sT}F(s)\); frequency shift \(e^{-at}f(t)\leftrightarrow F(s+a)\); convolution in time ↔ multiplication in \(s\).</p>

<h3>Initial and final value theorems</h3>
<div class="eq">\[f(0^+)=\lim_{s\to\infty}sF(s)\qquad f(\infty)=\lim_{s\to0}sF(s)\]</div>
<p>The final value theorem is valid only if all poles of \(sF(s)\) are in the left half-plane.</p>

<h3>Partial fractions</h3>
<p>\(\frac{s+3}{(s+1)(s+2)}=\frac{A}{s+1}+\frac{B}{s+2}\), with \(A=\left.\frac{s+3}{s+2}\right|_{s=-1}=2\) and \(B=\left.\frac{s+3}{s+1}\right|_{s=-2}=-1\), so \(f(t)=2e^{-t}-e^{-2t}\).</p>

<h3>Transfer functions</h3>
<ul>
<li>\(H(s)=Y(s)/X(s)\) with zero initial conditions. The impulse response is \(h(t)=\mathcal L^{-1}\{H(s)\}\); the step response is \(\mathcal L^{-1}\{H(s)/s\}\).</li>
<li>s-domain impedances: \(R\), \(sL\), \(1/(sC)\). Initial conditions appear as extra sources (\(Li(0)\) in series with \(sL\); \(v(0)/s\) in series with \(1/sC\)).</li>
<li>Poles (roots of the denominator) set the natural response; zeros shape it. Stable when all poles have negative real parts.</li>
<li>Frequency response: set \(s=j\omega\). \(|H(j\omega)|\) is gain, \(\angle H(j\omega)\) is phase shift. A sinusoidal input \(A\cos(\omega t)\) to a stable LTI system produces \(A|H|\cos(\omega t+\angle H)\) in steady state.</li>
</ul>
<div class="example"><b>Example.</b> RC low-pass: \(H(s)=\frac{1}{1+sRC}\). With \(R=1\) kΩ, \(C=1\) µF, at \(\omega=1000\) rad/s: \(H=1/(1+j)\), gain \(0.707\) (−3 dB), phase \(-45^\circ\).</div>
`
      }
    ]
  };

  FE.LESSONS.dsp = {
    handbook: 'Electrical and Computer Engineering chapter: Signal Processing (sampling, z-transforms, filters)',
    parts: [
      {
        title: 'Sampling, aliasing, analog filters',
        recall: 'Nyquist: fs > 2·fmax. Alias of f appears at |f − k·fs| (closest to 0). RC corner: fc = 1/(2πRC).',
        html: R`
<h3>Sampling</h3>
<ul>
<li>Nyquist theorem: a band-limited signal with highest frequency \(f_{max}\) is recoverable if \(f_s>2f_{max}\). \(2f_{max}\) is the Nyquist rate; \(f_s/2\) is the Nyquist (folding) frequency.</li>
<li>Aliasing: a tone at \(f\) sampled at \(f_s\) shows up at \(|f-kf_s|\) for the integer \(k\) that puts it in \([0,f_s/2]\).</li>
<li>Anti-aliasing filters are analog low-pass filters placed <em>before</em> the ADC.</li>
</ul>
<div class="example"><b>Example.</b> A 7 kHz tone sampled at 10 kHz aliases to \(|7-10|=3\) kHz.</div>

<h3>Quantization</h3>
<ul>
<li>\(N\) bits give \(2^N\) levels. Step (resolution) \(\Delta=V_{FS}/2^N\) (some texts use \(2^N-1\); check the choices).</li>
<li>Maximum quantization error \(\pm\Delta/2\).</li>
<li>Ideal SQNR for a full-scale sine: \(6.02N+1.76\) dB. Each extra bit adds about 6 dB.</li>
<li>Bit rate of a sampled signal: \(f_s\times N\) bits/s per channel.</li>
</ul>

<h3>Analog filters</h3>
<ul>
<li>First-order RC low-pass: \(H(s)=\frac{1}{1+sRC}\), corner \(f_c=\frac1{2\pi RC}\), −20 dB/decade roll-off, −45° at \(f_c\).</li>
<li>First-order high-pass: \(H(s)=\frac{sRC}{1+sRC}\), same corner.</li>
<li>An \(n\)th-order filter rolls off at \(20n\) dB/decade (6\(n\) dB/octave).</li>
<li>Band-pass from series RLC (output across R): center \(\omega_0=1/\sqrt{LC}\), \(BW=R/L\).</li>
<li>Butterworth: maximally flat passband. Chebyshev: ripple, sharper transition. Bessel: nearly linear phase.</li>
<li>Ideal filters: low-pass, high-pass, band-pass, band-stop (notch). The −3 dB point is where power drops to half and gain to \(1/\sqrt2\).</li>
</ul>
<div class="tip"><b>Quick check:</b> at the corner frequency of a first-order filter the gain is 0.707 and the phase is ±45°. One decade past the corner, the gain is about 0.1 (−20 dB).</div>
`
      },
      {
        title: 'Digital filters and z-transforms',
        recall: 'x[n − k] ↔ z^(−k)X(z). Stable (causal) if all poles satisfy |z| < 1. DFT resolution = fs/N.',
        html: R`
<h3>Discrete-time signals</h3>
<p>\(x[n]=x(nT_s)\). Digital frequency \(\Omega=\omega T_s=2\pi f/f_s\) rad/sample; \(\Omega=\pi\) corresponds to \(f_s/2\).</p>

<h3>Difference equations</h3>
<div class="eq">\[y[n]=\sum_{k=0}^{M}b_kx[n-k]-\sum_{k=1}^{N}a_ky[n-k]\]</div>
<ul>
<li><b>FIR</b> (no feedback, all \(a_k=0\)): finite impulse response, always stable, can have exactly linear phase. The impulse response is the coefficient list \(b_0,b_1,\dots\).</li>
<li><b>IIR</b> (feedback): infinite impulse response, fewer coefficients for a sharp response, can be unstable.</li>
<li>A moving average \(y[n]=\frac1M\sum_{k=0}^{M-1}x[n-k]\) is a low-pass FIR filter.</li>
</ul>

<h3>z-transform</h3>
<table><tr><th>\(x[n]\)</th><th>\(X(z)\)</th></tr>
<tr><td>\(\delta[n]\)</td><td>1</td></tr>
<tr><td>\(u[n]\)</td><td>\(\frac{1}{1-z^{-1}}\)</td></tr>
<tr><td>\(a^nu[n]\)</td><td>\(\frac{1}{1-az^{-1}}\) (ROC \(|z|>|a|\))</td></tr>
<tr><td>\(x[n-k]\)</td><td>\(z^{-k}X(z)\)</td></tr></table>
<p>Transfer function: take the z-transform of the difference equation:</p>
<div class="eq">\[H(z)=\frac{Y(z)}{X(z)}=\frac{b_0+b_1z^{-1}+\dots}{1+a_1z^{-1}+\dots}\]</div>
<ul>
<li>Causal system stable when all poles are inside the unit circle \(|z|<1\).</li>
<li>Frequency response: \(H(e^{j\Omega})\). DC gain \(=H(1)\) (\(z=1\)); gain at \(f_s/2\) \(=H(-1)\).</li>
<li>Final value: \(x[\infty]=\lim_{z\to1}(1-z^{-1})X(z)\).</li>
</ul>
<div class="example"><b>Example.</b> \(y[n]=0.5y[n-1]+x[n]\): \(H(z)=\frac{1}{1-0.5z^{-1}}\), pole at 0.5 (stable), impulse response \(h[n]=0.5^n\), DC gain \(1/(1-0.5)=2\).</div>

<h3>DFT and FFT</h3>
<ul>
<li>An \(N\)-point DFT of data sampled at \(f_s\) has bin spacing (resolution) \(\Delta f=f_s/N\). Bin \(k\) is at \(kf_s/N\).</li>
<li>Direct DFT costs \(O(N^2)\); a radix-2 FFT costs \(O(N\log_2N)\).</li>
<li>Convolution: \(y[n]=\sum_kx[k]h[n-k]\). Output length for lengths \(L\) and \(M\) is \(L+M-1\).</li>
<li>Windowing reduces spectral leakage at the cost of wider main lobes.</li>
</ul>
`
      }
    ]
  };
})(typeof window !== 'undefined' ? window : globalThis);
