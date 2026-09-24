/* Lessons: Electronics, Power Systems, Electromagnetics, Control Systems, Communications. */
(function (root) {
  var FE = root.FE = root.FE || {};
  FE.LESSONS = FE.LESSONS || {};
  var R = String.raw;

  FE.LESSONS.electronics = {
    handbook: 'Electrical and Computer Engineering chapter: Electronics (diodes, BJT, FET tables, op-amps) and Instrumentation',
    parts: [
      {
        title: 'Diodes, rectifiers, BJTs and MOSFETs',
        recall: 'BJT active: IC = βIB, IE = (β + 1)IB, VBE ≈ 0.7 V. MOSFET saturation: ID = K(VGS − Vt)².',
        html: R`
<h3>Diodes</h3>
<ul>
<li>Shockley equation: \(I_D=I_S\left(e^{V_D/(nV_T)}-1\right)\), \(V_T=kT/q\approx 25.9\) mV at 300 K. Every 60 mV (n = 1) of forward voltage multiplies current by about 10.</li>
<li>Models: ideal (short when forward, open when reverse); constant-drop (0.7 V for Si, about 0.3 V for Schottky or Ge); piecewise-linear (drop + series resistance).</li>
<li>Method: assume a state for each diode, solve, then check (forward current > 0, reverse voltage < turn-on). Fix and repeat if inconsistent.</li>
<li>Zener diode in breakdown holds \(V_Z\). Regulator check: the Zener must stay above its minimum current at the heaviest load and lowest input.</li>
<li>LED forward drops are about 1.8-3.3 V depending on color. Series resistor \(R=(V_s-V_F)/I_F\).</li>
</ul>

<h3>Rectifiers</h3>
<table><tr><th>Circuit</th><th>DC out (no filter)</th><th>Ripple frequency</th><th>Peak inverse voltage</th></tr>
<tr><td>Half-wave</td><td>\(V_m/\pi\)</td><td>\(f\)</td><td>\(V_m\)</td></tr>
<tr><td>Full-wave center-tap</td><td>\(2V_m/\pi\)</td><td>\(2f\)</td><td>\(2V_m\)</td></tr>
<tr><td>Full-wave bridge</td><td>\(2V_m/\pi\) (minus two drops)</td><td>\(2f\)</td><td>\(V_m\)</td></tr></table>
<p>With a filter capacitor, peak-to-peak ripple \(V_r\approx\dfrac{V_p}{f_rRC}\) where \(f_r\) is the ripple frequency (f for half-wave, 2f for full-wave).</p>

<h3>BJTs</h3>
<ul>
<li>Regions: cutoff (both junctions reverse), forward active (BE forward, BC reverse; amplifier), saturation (both forward; switch on, \(V_{CE,sat}\approx0.2\) V).</li>
<li>Active: \(I_C=\beta I_B\), \(I_E=(\beta+1)I_B\), \(\alpha=I_C/I_E=\beta/(\beta+1)\), \(V_{BE}\approx0.7\) V (npn).</li>
<li>Saturation check: if the computed \(V_{CE}<0.2\) V, the transistor is saturated; then \(I_C<\beta I_B\).</li>
</ul>

<h3>MOSFETs</h3>
<ul>
<li>n-channel enhancement: off when \(V_{GS}<V_t\).</li>
<li>Triode (\(V_{DS}<V_{GS}-V_t\)): \(I_D=K[2(V_{GS}-V_t)V_{DS}-V_{DS}^2]\).</li>
<li>Saturation (\(V_{DS}\ge V_{GS}-V_t\)): \(I_D=K(V_{GS}-V_t)^2\).</li>
<li>Some books write \(K=\tfrac12\mu_nC_{ox}W/L\) and others \(k_n'/2\). Match the handbook form to the constant you are given.</li>
<li>Gate current is essentially zero, which makes MOSFET bias circuits easy.</li>
<li>CMOS inverter: a PMOS pull-up and NMOS pull-down; only one conducts in steady state, so static power is nearly zero. Dynamic power \(P=\alpha CV_{DD}^2f\).</li>
</ul>
<div class="example"><b>Example.</b> npn, \(\beta=100\), \(V_{BB}=5\) V through \(R_B=430\) kΩ, \(V_{CC}=10\) V, \(R_C=2\) kΩ. \(I_B=(5-0.7)/430k=10\) µA, \(I_C=1\) mA, \(V_{CE}=10-2=8\) V: forward active.</div>
`
      },
      {
        title: 'Bias circuits and small-signal amplifiers',
        recall: 'gm = IC/VT. rπ = β/gm. CE gain ≈ −gm·RC (−RC/RE with an unbypassed emitter resistor).',
        html: R`
<h3>Voltage-divider bias (the standard FE circuit)</h3>
<ol>
<li>Thevenin the base: \(V_{BB}=V_{CC}\frac{R_2}{R_1+R_2}\), \(R_B=R_1\|R_2\).</li>
<li>\(I_B=\dfrac{V_{BB}-V_{BE}}{R_B+(\beta+1)R_E}\), then \(I_C=\beta I_B\).</li>
<li>Stiff divider shortcut (\((\beta+1)R_E\gg R_B\)): \(V_E\approx V_{BB}-0.7\), \(I_E\approx V_E/R_E\).</li>
<li>\(V_{CE}=V_{CC}-I_CR_C-I_ER_E\).</li>
</ol>
<p>Emitter resistance stabilizes the operating point against \(\beta\) and temperature changes.</p>

<h3>BJT small-signal model</h3>
<div class="eq">\[g_m=\frac{I_C}{V_T}\qquad r_\pi=\frac{\beta}{g_m}\qquad r_e=\frac{V_T}{I_E}\approx\frac1{g_m}\qquad r_o=\frac{V_A}{I_C}\]</div>
<table><tr><th>Configuration</th><th>Voltage gain</th><th>Input resistance</th><th>Output resistance</th></tr>
<tr><td>Common emitter (CE)</td><td>\(-g_m(R_C\|R_L)\)</td><td>\(R_B\|r_\pi\)</td><td>\(R_C\)</td></tr>
<tr><td>CE with unbypassed \(R_E\)</td><td>\(\approx-\dfrac{R_C\|R_L}{r_e+R_E}\)</td><td>\(R_B\|(\beta+1)(r_e+R_E)\)</td><td>\(R_C\)</td></tr>
<tr><td>Common collector (follower)</td><td>\(\approx1\)</td><td>High</td><td>Low (\(\approx r_e+R_s/(\beta+1)\))</td></tr>
<tr><td>Common base</td><td>\(+g_m(R_C\|R_L)\)</td><td>\(\approx r_e\) (low)</td><td>\(R_C\)</td></tr></table>
<p>For DC analysis capacitors are open; for small-signal (midband) analysis coupling and bypass capacitors are shorts and DC supplies are AC ground.</p>

<h3>MOSFET small-signal</h3>
<p>\(g_m=2K(V_{GS}-V_t)=\dfrac{2I_D}{V_{GS}-V_t}=2\sqrt{KI_D}\). Common source gain \(\approx-g_m(R_D\|R_L)\); source follower gain \(\approx1\).</p>

<h3>Differential amplifier</h3>
<ul>
<li>Output \(v_o=A_d(v_1-v_2)+A_{cm}\frac{v_1+v_2}{2}\).</li>
<li>\(\text{CMRR}=|A_d/A_{cm}|\), in dB \(20\log\text{CMRR}\). A high-impedance tail current source raises CMRR.</li>
</ul>

<h3>Frequency response and cascades</h3>
<p>Overall gain of cascaded stages multiplies (dB values add), but each stage loads the previous one: use the next stage's input resistance as the load. Coupling capacitors set the low-frequency corner; device and Miller capacitances set the high-frequency corner. Miller effect: a capacitance \(C\) from input to output of an inverting gain \(-A\) looks like \(C(1+A)\) at the input.</p>
<div class="example"><b>Example.</b> \(I_C=1\) mA: \(g_m=1/0.025=40\) mS. With \(R_C=5\) kΩ and no load, CE gain \(=-200\). With an unbypassed \(R_E=500\) Ω: gain \(\approx -5000/(25+500)\approx-9.5\).</div>
`
      },
      {
        title: 'Op-amps, instrumentation, power electronics',
        recall: 'Inverting gain = −Rf/Rin. Non-inverting gain = 1 + Rf/Rg. Buck: Vo = D·Vin. Boost: Vo = Vin/(1 − D).',
        html: R`
<h3>Ideal op-amp rules (with negative feedback)</h3>
<ol><li>No current into either input.</li><li>\(v_+=v_-\) (virtual short).</li></ol>
<table><tr><th>Circuit</th><th>Output</th></tr>
<tr><td>Inverting</td><td>\(v_o=-\frac{R_f}{R_{in}}v_{in}\)</td></tr>
<tr><td>Non-inverting</td><td>\(v_o=\left(1+\frac{R_f}{R_g}\right)v_{in}\)</td></tr>
<tr><td>Voltage follower</td><td>\(v_o=v_{in}\)</td></tr>
<tr><td>Summing (inverting)</td><td>\(v_o=-R_f\sum\frac{v_i}{R_i}\)</td></tr>
<tr><td>Difference (matched ratios)</td><td>\(v_o=\frac{R_2}{R_1}(v_2-v_1)\)</td></tr>
<tr><td>Integrator</td><td>\(v_o=-\frac1{RC}\int v_{in}dt\)</td></tr>
<tr><td>Differentiator</td><td>\(v_o=-RC\frac{dv_{in}}{dt}\)</td></tr></table>
<p>The output cannot exceed the supply rails; if the formula exceeds them, the output saturates.</p>

<h3>Non-ideal op-amps</h3>
<ul>
<li>Gain-bandwidth product (GBW) is constant: closed-loop bandwidth ≈ GBW / noise gain. Noise gain is \(1+R_f/R_{in}\) for both inverting and non-inverting stages.</li>
<li>Slew rate limits large signals: undistorted if \(SR\ge2\pi fV_p\).</li>
<li>Input offset voltage appears at the output multiplied by the noise gain.</li>
<li>Finite open-loop gain \(A\): non-inverting closed-loop gain \(=\frac{A}{1+A\beta}\) with \(\beta=R_g/(R_g+R_f)\).</li>
<li>Comparator (no negative feedback): output swings to a rail. Positive feedback adds hysteresis (Schmitt trigger).</li>
</ul>

<h3>Instrumentation and measurement</h3>
<ul>
<li>Wheatstone bridge balanced when \(R_1/R_2=R_3/R_4\) (products of opposite arms equal). Small imbalance output ≈ \(\frac{V_s}{4}\frac{\Delta R}{R}\) for a quarter bridge.</li>
<li>Strain gauge: \(GF=\frac{\Delta R/R}{\varepsilon}\).</li>
<li>RTD: \(R=R_0(1+\alpha\Delta T)\). Thermocouple: voltage from the junction temperature difference, needs cold-junction compensation. Thermistor: large, nonlinear, usually negative coefficient.</li>
<li>ADC resolution \(V_{FS}/2^N\). DAC output \(=\text{code}\times V_{ref}/2^N\).</li>
<li>Instrumentation amplifier: high input impedance, high CMRR; gain set by one resistor.</li>
<li>Loading: a voltmeter with resistance \(R_m\) across a source with resistance \(R_s\) reads \(V\frac{R_m}{R_m+R_s}\). Ammeters should have very low resistance.</li>
<li>Accuracy = closeness to the true value; precision = repeatability; resolution = smallest detectable change.</li>
</ul>

<h3>Power electronics</h3>
<ul>
<li>DC-DC converters in continuous conduction (ideal): buck \(V_o=DV_{in}\); boost \(V_o=\frac{V_{in}}{1-D}\); buck-boost \(V_o=-\frac{D}{1-D}V_{in}\). Power in = power out when lossless.</li>
<li>Controlled rectifier (SCR) average output for a single-phase full-wave: \(V_{dc}=\frac{V_m}{\pi}(1+\cos\alpha)\) with a resistive load.</li>
<li>Three-phase full-wave diode bridge: \(V_{dc}=\frac{3\sqrt2}{\pi}V_{LL,rms}\approx1.35V_{LL}\).</li>
<li>Inverters turn DC into AC; PWM controls the fundamental amplitude.</li>
<li>Switch devices: diode (uncontrolled), SCR (turn-on only), MOSFET (fast, low voltage), IGBT (high voltage/current).</li>
</ul>
<div class="example"><b>Example.</b> Inverting amp, \(R_{in}=10\) kΩ, \(R_f=100\) kΩ, 0.2 V in: \(v_o=-2\) V. On an op-amp with GBW = 1 MHz, noise gain 11 gives about 91 kHz bandwidth.</div>
`
      }
    ]
  };

  FE.LESSONS.power = {
    handbook: 'Electrical and Computer Engineering chapter: AC Power, Three-Phase Circuits, Transformers, Electric Machines',
    parts: [
      {
        title: 'Complex power, power factor, three-phase',
        recall: 'P = √3·VL·IL·cos θ. Wye: VL = √3·Vph. Delta: IL = √3·Iph. PF correction Qc = P(tan θ1 − tan θ2).',
        html: R`
<h3>Complex power</h3>
<div class="eq">\[\mathbf S=\mathbf V_{rms}\mathbf I_{rms}^*=P+jQ\qquad |\mathbf S|=V_{rms}I_{rms}\ (\text{VA})\]</div>
<ul>
<li>\(P=|S|\cos\theta\) (W), \(Q=|S|\sin\theta\) (var), with \(\theta=\theta_v-\theta_i\) = impedance angle.</li>
<li>Power factor \(=\cos\theta\). Lagging (inductive, \(Q>0\)) or leading (capacitive, \(Q<0\)).</li>
<li>For an impedance: \(S=I_{rms}^2Z=|V_{rms}|^2/Z^*\).</li>
<li>Complex powers of loads add: \(S_{total}=\sum S_k\) (add P's and Q's separately, never the |S| values).</li>
</ul>

<h3>Power factor correction</h3>
<div class="eq">\[Q_C=P(\tan\theta_{old}-\tan\theta_{new})\qquad C=\frac{Q_C}{\omega V_{rms}^2}\]</div>
<p>A shunt capacitor supplies reactive power locally, lowering the line current and \(I^2R\) losses. Real power is unchanged.</p>
<div class="example"><b>Example.</b> 100 kW at 0.8 lagging corrected to 0.95 lagging: \(Q_C=100(0.75-0.3287)=42.1\) kvar.</div>

<h3>Balanced three-phase</h3>
<table><tr><th></th><th>Wye (Y)</th><th>Delta (Δ)</th></tr>
<tr><td>Line voltage</td><td>\(V_L=\sqrt3V_{ph}\), leads phase voltage by 30° (abc sequence)</td><td>\(V_L=V_{ph}\)</td></tr>
<tr><td>Line current</td><td>\(I_L=I_{ph}\)</td><td>\(I_L=\sqrt3I_{ph}\), lags phase current by 30°</td></tr></table>
<div class="eq">\[P_{3\phi}=\sqrt3V_LI_L\cos\theta=3V_{ph}I_{ph}\cos\theta\qquad S_{3\phi}=\sqrt3V_LI_L\]</div>
<ul>
<li>\(\theta\) is always the load impedance angle (phase voltage to phase current), not the angle between line quantities.</li>
<li>Per-phase method: convert everything to an equivalent Y, solve one phase with line-to-neutral voltage, multiply power by 3.</li>
<li>Balanced Δ load → Y equivalent: \(Z_Y=Z_\Delta/3\).</li>
<li>Two-wattmeter method: \(P=W_1+W_2\); \(\tan\theta=\sqrt3\frac{W_2-W_1}{W_2+W_1}\) (sign depends on sequence).</li>
</ul>

<h3>Voltage regulation and efficiency</h3>
<div class="eq">\[VR=\frac{V_{no\,load}-V_{full\,load}}{V_{full\,load}}\times100\%\qquad \eta=\frac{P_{out}}{P_{out}+\text{losses}}\]</div>
<div class="example"><b>Example.</b> 480 V line-to-line Y load, 20 A line current, pf 0.85: \(P=\sqrt3(480)(20)(0.85)=14.1\) kW.</div>
`
      },
      {
        title: 'Transformers, per-unit, transmission',
        recall: 'a = N1/N2 = V1/V2 = I2/I1. Referred impedance Z1 = a²·Z2. Z_base = V_base²/S_base.',
        html: R`
<h3>Ideal transformer</h3>
<div class="eq">\[a=\frac{N_1}{N_2}=\frac{V_1}{V_2}=\frac{I_2}{I_1}\qquad Z_{in}=a^2Z_L\]</div>
<p>Power in equals power out. Impedances referred to the high-voltage side get larger. Dot convention: currents entering dotted terminals produce aiding flux.</p>

<h3>Real transformers</h3>
<ul>
<li>Equivalent circuit: winding resistances and leakage reactances in series; core-loss resistance and magnetizing reactance in shunt.</li>
<li>Open-circuit test (rated voltage, one side open): measures core loss and magnetizing branch.</li>
<li>Short-circuit test (rated current, reduced voltage): measures copper loss and series impedance.</li>
<li>Copper loss scales with load current squared; core loss is roughly constant. Maximum efficiency occurs where copper loss equals core loss.</li>
<li>Autotransformer: part of the winding is shared; higher kVA rating for the same size, no isolation.</li>
</ul>

<h3>Three-phase transformer connections</h3>
<ul>
<li>Y-Y and Δ-Δ: no phase shift. Δ-Y and Y-Δ: 30° phase shift between primary and secondary line voltages.</li>
<li>Line voltage ratio for Δ-Y with turns ratio \(N_1:N_2\): \(V_{L2}/V_{L1}=\sqrt3N_2/N_1\).</li>
<li>Δ windings trap third-harmonic currents; grounded Y provides a neutral.</li>
</ul>

<h3>Per-unit system</h3>
<div class="eq">\[Z_{pu}=\frac{Z_{actual}}{Z_{base}}\qquad Z_{base}=\frac{V_{base}^2}{S_{base}}\qquad Z_{pu,new}=Z_{pu,old}\left(\frac{V_{old}}{V_{new}}\right)^2\frac{S_{new}}{S_{old}}\]</div>
<p>Per-unit transformer impedance is the same on both sides. Three-phase: use line-to-line kV and three-phase MVA in \(Z_{base}=kV_{LL}^2/MVA_{3\phi}\). Short-circuit current in per unit \(=1/Z_{pu}\) with a 1.0 pu source.</p>

<h3>Transmission and distribution</h3>
<ul>
<li>Series R and inductive reactance per unit length; shunt capacitance. Short lines (under about 80 km) ignore shunt capacitance.</li>
<li>For the same power, raising voltage lowers current and \(I^2R\) loss by the square of the ratio. That is why transmission is at high voltage.</li>
<li>Real power flow across a mostly inductive line: \(P=\frac{V_SV_R}{X}\sin\delta\). Reactive power flows from higher to lower voltage magnitude.</li>
<li>Protection: fuses, circuit breakers, relays (overcurrent, differential, distance). Faults: three-phase (symmetrical) and unsymmetrical (line-to-ground is most common).</li>
</ul>
<div class="example"><b>Example.</b> A 10:1 transformer feeds a 4 Ω load. Seen from the primary: \(100\times4=400\) Ω.</div>
`
      },
      {
        title: 'Motors and generators',
        recall: 'ns = 120f/P rpm. Slip s = (ns − n)/ns. Rotor frequency = s·f. DC motor: V = E + Ia·Ra, E = Kφω.',
        html: R`
<h3>Rotating field basics</h3>
<div class="eq">\[n_s=\frac{120f}{P}\ \text{rpm}\qquad T=\frac{P_{mech}}{\omega}\qquad \omega=\frac{2\pi n}{60}\]</div>
<p>\(P\) is the number of poles. At 60 Hz: 2-pole 3600 rpm, 4-pole 1800, 6-pole 1200, 8-pole 900. 1 hp = 746 W.</p>

<h3>Induction motors</h3>
<ul>
<li>Slip \(s=(n_s-n)/n_s\), typically 1-5% at full load. Rotor current frequency \(f_r=sf\).</li>
<li>Power flow: air-gap power \(P_{ag}\); rotor copper loss \(=sP_{ag}\); developed mechanical power \(=(1-s)P_{ag}\).</li>
<li>Starting current is 5-8 times rated. Torque is roughly proportional to \(V^2\).</li>
<li>Induction motors always run below synchronous speed and draw lagging current.</li>
</ul>

<h3>Synchronous machines</h3>
<ul>
<li>Run exactly at synchronous speed. Per-phase model: \(\mathbf E_a=\mathbf V_\phi+jX_s\mathbf I_a\) (generator), \(\mathbf V_\phi=\mathbf E_a+jX_s\mathbf I_a\) (motor).</li>
<li>Power angle equation: \(P=\frac{3V_\phi E_a}{X_s}\sin\delta\); maximum (pull-out) at \(\delta=90^\circ\).</li>
<li>Field current controls reactive power: over-excited machines supply vars (motor acts like a capacitor, the "synchronous condenser"); under-excited absorb vars.</li>
</ul>

<h3>DC machines</h3>
<div class="eq">\[E_a=K\phi\omega\qquad T=K\phi I_a\qquad \text{motor: }V_t=E_a+I_aR_a\qquad \text{generator: }V_t=E_a-I_aR_a\]</div>
<ul>
<li>Speed \(\omega=(V_t-I_aR_a)/(K\phi)\). Weakening the field raises speed.</li>
<li>Shunt motor: nearly constant speed. Series motor: high starting torque, dangerous at no load (runaway).</li>
<li>Speed regulation \(=(n_{NL}-n_{FL})/n_{FL}\).</li>
</ul>
<div class="example"><b>Example.</b> 4-pole, 60 Hz induction motor at 1746 rpm: \(n_s=1800\), \(s=54/1800=0.03\), rotor frequency 1.8 Hz.</div>
`
      }
    ]
  };

  FE.LESSONS.em = {
    handbook: 'Electrical and Computer Engineering chapter: Electromagnetic Dynamic Fields, Transmission Lines',
    parts: [
      {
        title: 'Electrostatics and magnetostatics',
        recall: 'Point charge E = q/(4πεr²). Wire B = μI/(2πr). Faraday: emf = −N·dΦ/dt. Reluctance ℛ = ℓ/(μA).',
        html: R`
<h3>Electrostatics</h3>
<div class="eq">\[F=\frac{q_1q_2}{4\pi\varepsilon r^2}\qquad E=\frac{q}{4\pi\varepsilon r^2}\qquad V=\frac{q}{4\pi\varepsilon r}\qquad \mathbf F=q\mathbf E\]</div>
<ul>
<li>Infinite line charge: \(E=\frac{\rho_L}{2\pi\varepsilon r}\). Infinite sheet: \(E=\frac{\rho_S}{2\varepsilon}\) (independent of distance).</li>
<li>Gauss's law: \(\oint\mathbf D\cdot d\mathbf S=Q_{enc}\), \(\mathbf D=\varepsilon\mathbf E\).</li>
<li>\(\mathbf E=-\nabla V\); in a uniform field \(E=V/d\).</li>
<li>Work to move charge: \(W=qV_{ab}\). Energy stored \(W=\frac12CV^2=\frac12\int\varepsilon E^2dv\).</li>
<li>Capacitance: parallel plate \(\varepsilon A/d\); coaxial per length \(\frac{2\pi\varepsilon}{\ln(b/a)}\); isolated sphere \(4\pi\varepsilon a\).</li>
<li>\(k=1/(4\pi\varepsilon_0)\approx8.99\times10^9\) N·m²/C².</li>
</ul>

<h3>Magnetostatics</h3>
<ul>
<li>Long straight wire: \(B=\frac{\mu I}{2\pi r}\). Center of a circular loop: \(B=\frac{\mu I}{2a}\). Long solenoid: \(B=\mu nI\) (\(n\) = turns per meter). Toroid: \(B=\frac{\mu NI}{2\pi r}\).</li>
<li>Ampère's law: \(\oint\mathbf H\cdot d\mathbf l=I_{enc}\), \(\mathbf B=\mu\mathbf H\).</li>
<li>Force on a charge: \(\mathbf F=q(\mathbf E+\mathbf v\times\mathbf B)\). On a wire: \(\mathbf F=I\mathbf L\times\mathbf B\). Between parallel wires: \(F/L=\frac{\mu I_1I_2}{2\pi d}\), attractive for currents in the same direction.</li>
<li>Faraday's law: \(emf=-N\frac{d\Phi}{dt}\), \(\Phi=\int\mathbf B\cdot d\mathbf S\). Motional emf \(=BLv\). Lenz: the induced current opposes the change.</li>
<li>Inductance \(L=N\Phi/I\). Solenoid \(L=\mu N^2A/\ell\). Coax per length \(\frac{\mu}{2\pi}\ln\frac ba\). Energy \(\tfrac12LI^2\).</li>
</ul>

<h3>Magnetic circuits</h3>
<div class="eq">\[\mathcal F=NI\qquad \mathcal R=\frac{\ell}{\mu A}\qquad \Phi=\frac{\mathcal F}{\mathcal R}\]</div>
<p>Reluctances in series add like resistors. An air gap usually dominates because \(\mu_0\) is thousands of times smaller than iron's permeability.</p>

<h3>Maxwell's equations (point form)</h3>
<div class="eq">\[\nabla\cdot\mathbf D=\rho_v\quad \nabla\cdot\mathbf B=0\quad \nabla\times\mathbf E=-\frac{\partial\mathbf B}{\partial t}\quad \nabla\times\mathbf H=\mathbf J+\frac{\partial\mathbf D}{\partial t}\]</div>
<div class="example"><b>Example.</b> 10 A in a long wire, 5 cm away in air: \(B=\frac{4\pi\times10^{-7}(10)}{2\pi(0.05)}=40\) µT.</div>
`
      },
      {
        title: 'Waves, transmission lines, EMC',
        recall: 'Γ = (ZL − Z0)/(ZL + Z0). VSWR = (1 + |Γ|)/(1 − |Γ|). Quarter-wave: Zin = Z0²/ZL. v = c/√εr.',
        html: R`
<h3>Plane waves</h3>
<ul>
<li>Speed \(v=\frac{1}{\sqrt{\mu\varepsilon}}=\frac{c}{\sqrt{\mu_r\varepsilon_r}}\); wavelength \(\lambda=v/f\); phase constant \(\beta=2\pi/\lambda\).</li>
<li>Intrinsic impedance \(\eta=\sqrt{\mu/\varepsilon}\); free space \(\eta_0\approx377\) Ω (\(120\pi\)). \(E/H=\eta\).</li>
<li>Poynting vector \(\mathbf S=\mathbf E\times\mathbf H\). Average power density of a plane wave: \(\frac{E_0^2}{2\eta}\) (peak amplitude) \(=\frac{E_{rms}^2}{\eta}\).</li>
<li>Skin depth in a good conductor: \(\delta=\frac{1}{\sqrt{\pi f\mu\sigma}}\). Copper at 60 Hz ≈ 8.5 mm; at 1 MHz ≈ 66 µm.</li>
<li>Normal incidence reflection: \(\Gamma=\frac{\eta_2-\eta_1}{\eta_2+\eta_1}\).</li>
<li>Isotropic source power density \(\frac{P_t}{4\pi r^2}\); with antenna gain multiply by \(G\).</li>
</ul>

<h3>Transmission lines</h3>
<div class="eq">\[Z_0=\sqrt{\frac{R+j\omega L}{G+j\omega C}}\approx\sqrt{\frac LC}\ (\text{lossless})\qquad v_p=\frac1{\sqrt{LC}}\]</div>
<div class="eq">\[\Gamma_L=\frac{Z_L-Z_0}{Z_L+Z_0}\qquad VSWR=\frac{1+|\Gamma|}{1-|\Gamma|}\qquad Z_{in}=Z_0\frac{Z_L+jZ_0\tan\beta\ell}{Z_0+jZ_L\tan\beta\ell}\]</div>
<ul>
<li>Matched load (\(Z_L=Z_0\)): \(\Gamma=0\), VSWR = 1. Short: \(\Gamma=-1\). Open: \(\Gamma=+1\). VSWR → ∞ for both.</li>
<li>Fraction of power reflected \(=|\Gamma|^2\); return loss \(=-20\log|\Gamma|\) dB.</li>
<li>Quarter-wave line: \(Z_{in}=Z_0^2/Z_L\) (impedance inverter; matching two real impedances needs \(Z_0=\sqrt{Z_1Z_2}\)). Half-wave line: \(Z_{in}=Z_L\).</li>
<li>Shorted stub shorter than \(\lambda/4\) looks inductive; open stub shorter than \(\lambda/4\) looks capacitive.</li>
<li>Coax cable velocity factor \(=1/\sqrt{\varepsilon_r}\) (about 0.66 for solid polyethylene).</li>
<li>Treat a trace or cable as a transmission line when its length exceeds about \(\lambda/10\) or when the signal rise time is comparable to the propagation delay.</li>
</ul>

<h3>Electromagnetic compatibility (EMC)</h3>
<ul>
<li>Emissions (conducted, radiated) versus susceptibility/immunity.</li>
<li>Coupling paths: conductive (shared impedance, ground loops), capacitive (electric field, fixed by distance and shielding), inductive (magnetic field, fixed by twisted pair and small loop area), radiative.</li>
<li>Fixes: shielding (grounded at one end for low-frequency electric fields, both ends for high-frequency), twisted pairs, ferrite beads, filtering, decoupling capacitors near IC power pins, single-point grounding at low frequency and multipoint grounding at high frequency, short return paths.</li>
<li>Shielding effectiveness \(SE=20\log(E_{without}/E_{with})\) dB.</li>
</ul>
<div class="example"><b>Example.</b> 50 Ω line into a 100 Ω load: \(\Gamma=50/150=1/3\), VSWR = 2, reflected power 11.1%.</div>
`
      }
    ]
  };

  FE.LESSONS.controls = {
    handbook: 'Instrumentation, Measurement, and Control chapter (block diagrams, second-order response, Routh test, steady-state error)',
    parts: [
      {
        title: 'Block diagrams, time response, steady-state error',
        recall: 'Closed loop T = G/(1 + GH). %OS = 100·e^(−ζπ/√(1 − ζ²)). Ts(2%) ≈ 4/(ζωn).',
        html: R`
<h3>Block diagram algebra</h3>
<ul>
<li>Series blocks multiply; parallel blocks add.</li>
<li>Negative feedback: \(T(s)=\frac{G(s)}{1+G(s)H(s)}\). Positive feedback: \(\frac{G}{1-GH}\).</li>
<li>Open-loop (loop) transfer function: \(G(s)H(s)\). Characteristic equation: \(1+GH=0\).</li>
<li>Moving a summing point or pickoff point requires compensating blocks. For complex diagrams, use Mason's gain rule: \(T=\frac{\sum_kP_k\Delta_k}{\Delta}\).</li>
<li>Feed-forward adds a parallel path from the reference or disturbance to reduce error before feedback acts.</li>
</ul>

<h3>First-order response</h3>
<p>\(G(s)=\frac{K}{\tau s+1}\): step response \(K(1-e^{-t/\tau})\), reaches 63.2% at \(\tau\), 2% settling at \(4\tau\).</p>

<h3>Second-order response</h3>
<div class="eq">\[T(s)=\frac{\omega_n^2}{s^2+2\zeta\omega_ns+\omega_n^2}\qquad s=-\zeta\omega_n\pm j\omega_n\sqrt{1-\zeta^2}\]</div>
<table><tr><th>Specification</th><th>Formula</th></tr>
<tr><td>Percent overshoot</td><td>\(100e^{-\zeta\pi/\sqrt{1-\zeta^2}}\)</td></tr>
<tr><td>Peak time</td><td>\(T_p=\frac{\pi}{\omega_n\sqrt{1-\zeta^2}}=\pi/\omega_d\)</td></tr>
<tr><td>Settling time (2%)</td><td>\(T_s\approx\frac{4}{\zeta\omega_n}\)</td></tr>
<tr><td>Rise time (approx.)</td><td>\(\approx\frac{1.8}{\omega_n}\) (10-90%, \(\zeta\approx0.5\))</td></tr></table>
<p>\(\zeta=0\) undamped oscillation; \(0<\zeta<1\) underdamped; \(\zeta=1\) critically damped; \(\zeta>1\) overdamped. \(\zeta=0.5\to16.3\%\), \(\zeta=0.707\to4.3\%\), \(\zeta=0.6\to9.5\%\).</p>

<h3>Steady-state error (unity feedback)</h3>
<p>System type = number of pure integrators (poles at \(s=0\)) in \(G(s)\).</p>
<table><tr><th>Input</th><th>Error constant</th><th>\(e_{ss}\)</th><th>Type 0</th><th>Type 1</th><th>Type 2</th></tr>
<tr><td>Step \(A\)</td><td>\(K_p=\lim_{s\to0}G\)</td><td>\(\frac{A}{1+K_p}\)</td><td>finite</td><td>0</td><td>0</td></tr>
<tr><td>Ramp \(At\)</td><td>\(K_v=\lim sG\)</td><td>\(\frac{A}{K_v}\)</td><td>∞</td><td>finite</td><td>0</td></tr>
<tr><td>Parabola \(At^2/2\)</td><td>\(K_a=\lim s^2G\)</td><td>\(\frac{A}{K_a}\)</td><td>∞</td><td>∞</td><td>finite</td></tr></table>

<h3>Controllers</h3>
<ul>
<li>P: faster response, less (but not zero) steady-state error, more overshoot.</li>
<li>I: removes steady-state error to a step (adds a type), can reduce stability.</li>
<li>D: adds damping and anticipation, amplifies noise.</li>
<li>PID: \(G_c(s)=K_p+\frac{K_i}{s}+K_ds\). Lead compensation adds phase margin; lag compensation improves steady-state error.</li>
</ul>
<div class="example"><b>Example.</b> \(G=\frac{25}{s(s+6)}\), unity feedback: \(T=\frac{25}{s^2+6s+25}\), \(\omega_n=5\), \(\zeta=0.6\), overshoot 9.5%, \(T_s\approx4/3=1.33\) s, ramp error \(1/K_v=6/25=0.24\).</div>
`
      },
      {
        title: 'Stability, Bode plots, state variables',
        recall: 'Routh: sign changes in first column = RHP poles. Bode: −20 dB/decade per pole, +20 per zero. Poles = eigenvalues of A.',
        html: R`
<h3>Stability</h3>
<ul>
<li>BIBO stable when all closed-loop poles have negative real parts (left half-plane). Poles on the \(j\omega\) axis: marginally stable (sustained oscillation).</li>
<li>Necessary condition: all characteristic-polynomial coefficients present and the same sign.</li>
</ul>

<h3>Routh-Hurwitz</h3>
<p>For \(a_ns^n+a_{n-1}s^{n-1}+\dots\), fill the first two rows with alternating coefficients, then each new entry \(b_1=\frac{a_{n-1}a_{n-2}-a_na_{n-3}}{a_{n-1}}\). The number of sign changes in the first column equals the number of right-half-plane poles.</p>
<p>Cubic shortcut: \(s^3+a_2s^2+a_1s+a_0\) (all positive) is stable iff \(a_2a_1>a_0\).</p>
<div class="example"><b>Example.</b> \(s^3+3s^2+2s+K\): stable for \(0<K<6\). At \(K=6\) it oscillates at \(\omega=\sqrt2\) rad/s.</div>

<h3>Bode plots</h3>
<ul>
<li>Magnitude in dB: \(20\log|G(j\omega)|\). Each real pole bends the slope by −20 dB/decade at its corner; each zero by +20 dB/decade. An integrator \(1/s\) is −20 dB/decade through 0 dB at \(\omega=1\).</li>
<li>Phase: each real LHP pole contributes 0 to −90° (−45° at the corner); each zero 0 to +90°.</li>
<li>Complex pole pair: −40 dB/decade, a resonant peak when \(\zeta<0.707\), phase 0 to −180°.</li>
<li>Gain crossover: \(|GH|=0\) dB. Phase margin \(=180^\circ+\angle GH\) at gain crossover.</li>
<li>Phase crossover: \(\angle GH=-180^\circ\). Gain margin \(=-20\log|GH|\) there.</li>
<li>Positive margins mean a stable closed loop (for minimum-phase systems). Phase margin relates to damping: \(\zeta\approx PM/100\) for PM under about 70°.</li>
</ul>

<h3>Root locus (quick rules)</h3>
<ul>
<li>Branches start at open-loop poles (K = 0) and end at open-loop zeros or infinity.</li>
<li>On the real axis, the locus exists to the left of an odd number of real poles plus zeros.</li>
<li>Asymptote angles \(\frac{(2k+1)180^\circ}{n-m}\), centroid \(\sigma=\frac{\sum p-\sum z}{n-m}\).</li>
</ul>

<h3>State variables</h3>
<div class="eq">\[\dot{\mathbf x}=A\mathbf x+B\mathbf u\qquad \mathbf y=C\mathbf x+D\mathbf u\qquad G(s)=C(sI-A)^{-1}B+D\]</div>
<ul>
<li>Poles of the system are the eigenvalues of \(A\): \(\det(sI-A)=0\).</li>
<li>Controllable canonical form of \(\frac{b_0}{s^2+a_1s+a_0}\): \(A=\begin{bmatrix}0&1\\-a_0&-a_1\end{bmatrix}\), \(B=\begin{bmatrix}0\\1\end{bmatrix}\), \(C=[b_0\ \ 0]\).</li>
<li>Number of state variables = order of the system = number of independent energy-storage elements.</li>
<li>Controllability matrix \([B\ AB\ \dots]\) must be full rank.</li>
</ul>
`
      }
    ]
  };

  FE.LESSONS.comms = {
    handbook: 'Electrical and Computer Engineering chapter: Communication Theory (AM, FM, PCM, Fourier) and Signal Processing tables',
    parts: [
      {
        title: 'Fourier analysis and analog modulation',
        recall: 'AM: BW = 2fm, Pt = Pc(1 + m²/2). FM Carson: BW ≈ 2(Δf + fm) = 2(β + 1)fm.',
        html: R`
<h3>Fourier series</h3>
<div class="eq">\[f(t)=a_0+\sum_{n=1}^{\infty}\left[a_n\cos n\omega_0t+b_n\sin n\omega_0t\right]\]</div>
<ul>
<li>\(a_0\) is the average (DC) value.</li>
<li>Even functions have only cosine terms; odd functions only sine terms. Half-wave symmetry means odd harmonics only.</li>
<li>Square wave (±A): \(\frac{4A}{\pi}\sum_{n\ odd}\frac{\sin n\omega_0t}{n}\). Harmonic amplitudes fall as \(1/n\); a triangle wave's fall as \(1/n^2\).</li>
<li>Power (Parseval): \(P=a_0^2+\sum\frac{a_n^2+b_n^2}{2}\).</li>
</ul>

<h3>Fourier transform</h3>
<ul>
<li>Rectangular pulse of width \(\tau\) ↔ sinc with first nulls at \(\pm1/\tau\) Hz. Narrow pulse ↔ wide spectrum.</li>
<li>Time shift ↔ linear phase: \(x(t-t_0)\leftrightarrow X(f)e^{-j2\pi ft_0}\).</li>
<li>Modulation: \(x(t)\cos2\pi f_ct\leftrightarrow\frac12[X(f-f_c)+X(f+f_c)]\).</li>
<li>Convolution in time ↔ multiplication in frequency, and vice versa.</li>
<li>Impulse ↔ constant; constant ↔ impulse at DC.</li>
</ul>

<h3>Amplitude modulation</h3>
<div class="eq">\[s(t)=A_c[1+m\cos2\pi f_mt]\cos2\pi f_ct\qquad m=\frac{A_{max}-A_{min}}{A_{max}+A_{min}}\]</div>
<ul>
<li>Bandwidth \(=2f_m\) (DSB). Spectral lines at \(f_c\) and \(f_c\pm f_m\), sidebands of amplitude \(mA_c/2\).</li>
<li>Total power \(P_t=P_c(1+m^2/2)\). Efficiency (sideband fraction) \(=\frac{m^2}{2+m^2}\), at most 33% for \(m=1\).</li>
<li>\(m>1\) is overmodulation (envelope distortion with an envelope detector).</li>
<li>DSB-SC: no carrier, needs coherent detection. SSB: bandwidth \(f_m\). VSB: in between (analog TV).</li>
</ul>

<h3>Angle modulation (FM, PM)</h3>
<ul>
<li>FM modulation index \(\beta=\Delta f/f_m\) (peak frequency deviation over modulating frequency).</li>
<li>Carson's rule: \(BW\approx2(\Delta f+f_m)=2(\beta+1)f_m\).</li>
<li>Narrowband FM (\(\beta\ll1\)): \(BW\approx2f_m\), like AM.</li>
<li>Commercial FM: \(\Delta f=75\) kHz, \(f_m=15\) kHz → about 180 kHz; channels spaced 200 kHz.</li>
<li>FM trades bandwidth for noise immunity; power stays constant regardless of modulation.</li>
</ul>

<h3>Receivers</h3>
<p>Superheterodyne: mix the RF with a local oscillator to a fixed IF, \(f_{IF}=|f_{LO}-f_{RF}|\). The image frequency is \(2f_{IF}\) away from the desired signal (\(f_{image}=f_{RF}+2f_{IF}\) for high-side injection). AM broadcast IF 455 kHz; FM IF 10.7 MHz.</p>
<div class="example"><b>Example.</b> AM carrier 1 kW, \(m=0.6\): \(P_t=1000(1+0.18)=1180\) W; each sideband 90 W.</div>
`
      },
      {
        title: 'Digital communications, PCM, multiplexing, noise',
        recall: 'Shannon: C = B·log2(1 + S/N). Nyquist: max symbol rate 2B, bit rate 2B·log2(M). Thermal noise N = kTB.',
        html: R`
<h3>Pulse code modulation</h3>
<ul>
<li>Sample at \(f_s\ge2f_{max}\), quantize with \(n\) bits (\(2^n\) levels), encode. Bit rate \(R_b=nf_s\).</li>
<li>Telephone voice: 8 kHz × 8 bits = 64 kbit/s (DS0). T1 carries 24 DS0 channels plus framing = 1.544 Mbit/s.</li>
<li>SQNR ≈ \(6.02n+1.76\) dB for a full-scale sine. Companding (µ-law, A-law) improves SNR for small signals.</li>
<li>Minimum baseband bandwidth for PCM (Nyquist) \(=R_b/2\).</li>
</ul>

<h3>Channel capacity and bandwidth</h3>
<div class="eq">\[C=B\log_2\!\left(1+\frac SN\right)\ \text{bit/s}\qquad R_{max}=2B\log_2M\ \text{(noiseless Nyquist)}\]</div>
<ul>
<li>Convert SNR from dB first: 30 dB → 1000.</li>
<li>Raised-cosine pulses with roll-off \(\alpha\): baseband \(BW=\frac{R_s}{2}(1+\alpha)\); passband (e.g., PSK) \(BW=R_s(1+\alpha)\).</li>
<li>Symbol rate \(R_s=R_b/\log_2M\). QPSK carries 2 bits per symbol, 16-QAM 4, 64-QAM 6.</li>
<li>\(E_b/N_0=\frac{S}{N}\cdot\frac{B}{R_b}\).</li>
</ul>

<h3>Digital modulation</h3>
<ul>
<li>ASK (on-off keying), FSK (frequency), PSK (phase: BPSK, QPSK), QAM (amplitude and phase).</li>
<li>For the same \(E_b/N_0\), BPSK and QPSK have the same bit error rate; coherent FSK needs 3 dB more; higher-order QAM needs more power per bit but uses less bandwidth.</li>
<li>Gray coding the constellation makes adjacent-symbol errors cost only one bit.</li>
<li>Line codes: NRZ (simple, DC content), Manchester (a transition every bit, self-clocking, twice the bandwidth), AMI (no DC).</li>
</ul>

<h3>Multiplexing</h3>
<ul>
<li>FDM: each user gets a frequency band (radio, cable TV). Guard bands separate channels.</li>
<li>TDM: each user gets time slots in a frame. Rate = sum of channel rates + framing.</li>
<li>CDM/CDMA: all users share time and frequency, separated by orthogonal spreading codes. Processing gain \(=\) chip rate / bit rate.</li>
<li>WDM: FDM on optical fiber.</li>
</ul>

<h3>Noise and link budgets</h3>
<ul>
<li>Thermal noise power \(N=kTB\); at 290 K, \(-174\) dBm/Hz. \(k=1.38\times10^{-23}\) J/K.</li>
<li>Noise figure \(F=\frac{SNR_{in}}{SNR_{out}}\); \(NF=10\log F\). Friis for cascades: \(F=F_1+\frac{F_2-1}{G_1}+\frac{F_3-1}{G_1G_2}+\dots\). Put the low-noise amplifier first.</li>
<li>dBm \(=10\log(P/1\,\text{mW})\): 0 dBm = 1 mW, 30 dBm = 1 W.</li>
<li>Free-space path loss \(=\left(\frac{4\pi d}{\lambda}\right)^2\). Friis transmission: \(P_r=P_tG_tG_r\left(\frac{\lambda}{4\pi d}\right)^2\).</li>
</ul>
<div class="example"><b>Example.</b> \(B=3\) kHz, SNR 30 dB: \(C=3000\log_2(1001)\approx29.9\) kbit/s.</div>
`
      }
    ]
  };
})(typeof window !== 'undefined' ? window : globalThis);
