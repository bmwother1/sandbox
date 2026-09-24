/* Lessons: Mathematics, Probability and Statistics, Ethics, Engineering Economics.
   Inline math \( \), display math \[ \]. */
(function (root) {
  var FE = root.FE = root.FE || {};
  FE.LESSONS = FE.LESSONS || {};
  var R = String.raw;

  FE.LESSONS.math = {
    handbook: 'Mathematics chapter',
    parts: [
      {
        title: 'Algebra, trig, complex numbers',
        recall: 'Euler: e^(jθ) = cos θ + j sin θ. |a + jb| = √(a² + b²), angle = atan2(b, a).',
        html: R`
<h3>Algebra you will use constantly</h3>
<ul>
<li>Quadratic roots: \[x = \frac{-b \pm \sqrt{b^2-4ac}}{2a}\] The discriminant \(b^2-4ac\) tells you real/distinct (\(>0\)), repeated (\(=0\)) or complex (\(<0\)) roots. This same test decides over/critical/under-damping later.</li>
<li>Logs: \(\log(ab)=\log a+\log b\), \(\log(a^n)=n\log a\), change of base \(\log_b x = \ln x/\ln b\). \(\ln 2 \approx 0.693\), \(\ln 10\approx 2.303\).</li>
<li>Decibels: power ratio \(10\log_{10}(P_2/P_1)\), voltage ratio \(20\log_{10}(V_2/V_1)\). +3 dB ≈ ×2 power, +6 dB ≈ ×2 voltage, +10 dB = ×10 power, +20 dB = ×10 voltage.</li>
</ul>

<h3>Trigonometry</h3>
<div class="eq">\[\sin^2\theta+\cos^2\theta=1\qquad \sin 2\theta = 2\sin\theta\cos\theta\qquad \cos 2\theta=\cos^2\theta-\sin^2\theta\]</div>
<div class="eq">\[\sin(\alpha\pm\beta)=\sin\alpha\cos\beta\pm\cos\alpha\sin\beta\qquad \cos(\alpha\pm\beta)=\cos\alpha\cos\beta\mp\sin\alpha\sin\beta\]</div>
<p>Product-to-sum is how mixing and AM create sum and difference frequencies:</p>
<div class="eq">\[\cos A\cos B = \tfrac12[\cos(A-B)+\cos(A+B)]\]</div>
<p>Law of sines \(a/\sin A = b/\sin B\); law of cosines \(c^2=a^2+b^2-2ab\cos C\). Phase shifts: \(\sin\theta = \cos(\theta-90^\circ)\).</p>

<h3>Complex numbers (the heart of AC analysis)</h3>
<p>Rectangular \(z=a+jb\); polar \(z = r\angle\theta = re^{j\theta}\) with \(r=\sqrt{a^2+b^2}\), \(\theta=\operatorname{atan2}(b,a)\). Back again: \(a=r\cos\theta\), \(b=r\sin\theta\).</p>
<ul>
<li>Add and subtract in rectangular form.</li>
<li>Multiply: multiply magnitudes, add angles. Divide: divide magnitudes, subtract angles.</li>
<li>Conjugate \(z^* = a-jb = r\angle{-\theta}\); \(zz^*=r^2\).</li>
<li>\(j^2=-1\), \(1/j=-j\), \(j = 1\angle 90^\circ\).</li>
<li>Roots: the \(n\) roots of \(z\) are \(r^{1/n}\angle\frac{\theta+360^\circ k}{n}\), \(k=0..n-1\).</li>
</ul>
<div class="example"><b>Example.</b> \((3+j4)/(1-j1)\). Polar: \(5\angle 53.13^\circ\) over \(\sqrt2\angle{-45^\circ}\) gives \(3.536\angle 98.13^\circ = -0.5+j3.5\).</div>
<div class="trap"><b>Trap:</b> \(\tan^{-1}(b/a)\) loses the quadrant. \(-3-j4\) is at \(-126.87^\circ\), not \(53.13^\circ\). Sketch the point first.</div>

<h3>Analytic geometry</h3>
<ul>
<li>Line: \(y=mx+b\); slope \(m=(y_2-y_1)/(x_2-x_1)\); perpendicular slopes multiply to \(-1\).</li>
<li>Distance \(d=\sqrt{(x_2-x_1)^2+(y_2-y_1)^2}\).</li>
<li>Circle \((x-h)^2+(y-k)^2=r^2\). Complete the square to find center and radius.</li>
<li>Conics from \(Ax^2+Cy^2+\dots\): same sign = ellipse, opposite sign = hyperbola, one squared term = parabola.</li>
</ul>
<div class="tip"><b>Calculator:</b> learn your calculator's complex mode now (TI-36X Pro or Casio fx-991EX). Polar/rectangular conversion in one keystroke saves minutes on every AC problem.</div>
`
      },
      {
        title: 'Calculus and differential equations',
        recall: 'ay″ + by′ + cy = 0 → roots r = (−b ± √(b² − 4ac)) / 2a. Real distinct: overdamped. Repeated: critical. Complex: underdamped.',
        html: R`
<h3>Derivatives</h3>
<div class="eq">\[\frac{d}{dx}x^n=nx^{n-1}\quad \frac{d}{dx}e^{ax}=ae^{ax}\quad \frac{d}{dx}\ln x=\frac1x\quad \frac{d}{dx}\sin ax=a\cos ax\quad \frac{d}{dx}\cos ax=-a\sin ax\]</div>
<p>Product \((uv)'=u'v+uv'\); quotient \((u/v)'=(u'v-uv')/v^2\); chain \(\frac{d}{dx}f(g(x))=f'(g)g'\).</p>
<ul>
<li>Maxima/minima: set \(f'(x)=0\). \(f''<0\) max, \(f''>0\) min, \(f''=0\) test further (inflection candidate).</li>
<li>L'Hôpital: for \(0/0\) or \(\infty/\infty\), \(\lim f/g=\lim f'/g'\).</li>
<li>Partial derivative: differentiate with the other variables held constant.</li>
</ul>

<h3>Integrals</h3>
<div class="eq">\[\int x^n dx=\frac{x^{n+1}}{n+1}+C\ (n\ne-1)\quad \int\frac{dx}{x}=\ln|x|+C\quad \int e^{ax}dx=\frac{e^{ax}}{a}+C\]</div>
<div class="eq">\[\int u\,dv = uv-\int v\,du\qquad \bar f=\frac{1}{b-a}\int_a^b f(x)\,dx\]</div>
<p>Average value and RMS are both integrals: \(F_{rms}=\sqrt{\frac1T\int_0^T f^2\,dt}\). Area between curves: \(\int (f_{top}-f_{bottom})dx\).</p>
<p>Taylor series about 0: \(e^x=1+x+x^2/2!+\dots\), \(\sin x = x - x^3/3!+\dots\), \(\cos x=1-x^2/2!+\dots\). Small-angle: \(\sin x\approx x\).</p>

<h3>First-order linear ODEs</h3>
<p>\(\tau\,y' + y = K\) has solution</p>
<div class="eq">\[y(t)=K + (y(0)-K)e^{-t/\tau}\]</div>
<p>This one form covers every RC and RL transient. After \(5\tau\) the response is within 1% of final.</p>

<h3>Second-order constant-coefficient ODEs</h3>
<p>For \(ay''+by'+cy=0\), try \(y=e^{rt}\): characteristic equation \(ar^2+br+c=0\).</p>
<table><tr><th>Roots</th><th>Solution</th><th>Name</th></tr>
<tr><td>Real, distinct \(r_1,r_2\)</td><td>\(c_1e^{r_1t}+c_2e^{r_2t}\)</td><td>Overdamped</td></tr>
<tr><td>Repeated \(r\)</td><td>\((c_1+c_2t)e^{rt}\)</td><td>Critically damped</td></tr>
<tr><td>\(\alpha\pm j\beta\)</td><td>\(e^{\alpha t}(c_1\cos\beta t+c_2\sin\beta t)\)</td><td>Underdamped</td></tr></table>
<p>Nonhomogeneous: total = homogeneous + particular. For a constant forcing term, the particular solution is a constant; for \(\cos\omega t\), try \(A\cos\omega t+B\sin\omega t\). Laplace transforms (Linear Systems) solve these fastest on the exam.</p>
<div class="example"><b>Example.</b> \(y''+5y'+6y=0\): \(r^2+5r+6=(r+2)(r+3)\), so \(y=c_1e^{-2t}+c_2e^{-3t}\), overdamped.</div>
<div class="tip"><b>Exam habit:</b> many calculus questions are faster by checking answer choices (differentiate each candidate) than by solving from scratch.</div>
`
      },
      {
        title: 'Linear algebra, vectors, discrete math',
        recall: 'A·B = |A||B|cos θ ; |A×B| = |A||B|sin θ ; 2×2 inverse = (1/det)[d −b; −c a].',
        html: R`
<h3>Matrices</h3>
<ul>
<li>\((m\times n)(n\times p)=(m\times p)\). Inner dimensions must match. \(AB\ne BA\) in general.</li>
<li>\(\det\begin{bmatrix}a&b\\c&d\end{bmatrix}=ad-bc\). For 3×3 expand along any row or use the diagonal (Sarrus) rule.</li>
<li>2×2 inverse: \[A^{-1}=\frac{1}{ad-bc}\begin{bmatrix}d&-b\\-c&a\end{bmatrix}\] Singular (no inverse) when \(\det A=0\).</li>
<li>Cramer's rule: \(x_i=\det A_i/\det A\), where \(A_i\) has column \(i\) replaced by the right-hand side. Handy for 2- and 3-node circuits.</li>
<li>Eigenvalues: solve \(\det(A-\lambda I)=0\). Sum of eigenvalues = trace, product = determinant. For state-space systems the eigenvalues are the poles.</li>
<li>Rank = number of linearly independent rows. \((AB)^T=B^TA^T\).</li>
</ul>

<h3>Vectors</h3>
<div class="eq">\[\mathbf A\cdot\mathbf B = A_xB_x+A_yB_y+A_zB_z = |A||B|\cos\theta\]</div>
<div class="eq">\[\mathbf A\times\mathbf B=\begin{vmatrix}\hat i&\hat j&\hat k\\A_x&A_y&A_z\\B_x&B_y&B_z\end{vmatrix},\qquad |\mathbf A\times\mathbf B|=|A||B|\sin\theta\]</div>
<ul>
<li>Unit vector \(\hat a=\mathbf A/|\mathbf A|\). Projection of A on B: \((\mathbf A\cdot\hat b)\hat b\).</li>
<li>Perpendicular vectors: dot product zero. Parallel: cross product zero.</li>
<li>Gradient \(\nabla f\) points to steepest increase; divergence \(\nabla\cdot\mathbf F\) is a scalar (sources); curl \(\nabla\times\mathbf F\) is a vector (rotation). These reappear in Maxwell's equations.</li>
</ul>

<h3>Discrete mathematics</h3>
<ul>
<li>Sets: \(|A\cup B|=|A|+|B|-|A\cap B|\). A set of \(n\) elements has \(2^n\) subsets.</li>
<li>Logic: \(p\to q\) is false only when \(p\) true and \(q\) false; it equals \(\lnot p\lor q\). Contrapositive \(\lnot q\to\lnot p\) is equivalent; converse is not.</li>
<li>Counting: permutations \(P(n,r)=\frac{n!}{(n-r)!}\) (order matters); combinations \(C(n,r)=\frac{n!}{r!(n-r)!}\) (order does not).</li>
<li>Graphs: sum of vertex degrees \(=2|E|\). A tree with \(n\) vertices has \(n-1\) edges. A complete graph \(K_n\) has \(n(n-1)/2\) edges. Euler circuit exists iff connected and every vertex has even degree.</li>
<li>Relations: reflexive, symmetric, transitive (all three = equivalence relation). Functions: one-to-one (injective), onto (surjective), both (bijective).</li>
</ul>
<div class="example"><b>Example.</b> Solve \(2x+y=5,\ x-y=1\) by Cramer: \(\det A = 2(-1)-1(1)=-3\); \(x = \det\begin{bmatrix}5&1\\1&-1\end{bmatrix}/(-3) = (-6)/(-3)=2\); then \(y=1\).</div>
`
      }
    ]
  };

  FE.LESSONS.prob = {
    handbook: 'Engineering Probability and Statistics chapter',
    parts: [
      {
        title: 'Statistics, distributions, confidence intervals',
        recall: 'CI for a mean: x̄ ± z(α/2)·σ/√n. Use t with n − 1 degrees of freedom when σ is unknown.',
        html: R`
<h3>Central tendency and dispersion</h3>
<ul>
<li>Mean \(\bar x=\frac1n\sum x_i\). Median: middle value when sorted (average the two middle values for even \(n\)). Mode: most frequent.</li>
<li>Sample variance \(s^2=\frac{1}{n-1}\sum(x_i-\bar x)^2\); population variance divides by \(N\). Standard deviation is the square root.</li>
<li>Coefficient of variation \(=s/\bar x\). Range = max − min.</li>
</ul>
<div class="trap"><b>Trap:</b> the FE is precise about sample (\(n-1\)) versus population (\(N\)). Read which one is asked. Calculators label them \(s_x\) and \(\sigma_x\).</div>

<h3>Probability rules</h3>
<ul>
<li>\(P(A\cup B)=P(A)+P(B)-P(A\cap B)\); independent events: \(P(A\cap B)=P(A)P(B)\).</li>
<li>Conditional: \(P(A|B)=P(A\cap B)/P(B)\). Bayes: \(P(A|B)=\frac{P(B|A)P(A)}{P(B)}\).</li>
<li>Complement: \(P(\text{at least one})=1-P(\text{none})\).</li>
</ul>

<h3>Distributions</h3>
<table><tr><th>Distribution</th><th>PMF / PDF</th><th>Mean</th><th>Variance</th></tr>
<tr><td>Binomial (n trials, p)</td><td>\(\binom{n}{x}p^x(1-p)^{n-x}\)</td><td>\(np\)</td><td>\(np(1-p)\)</td></tr>
<tr><td>Poisson (rate \(\lambda\))</td><td>\(\lambda^x e^{-\lambda}/x!\)</td><td>\(\lambda\)</td><td>\(\lambda\)</td></tr>
<tr><td>Uniform \([a,b]\)</td><td>\(1/(b-a)\)</td><td>\((a+b)/2\)</td><td>\((b-a)^2/12\)</td></tr>
<tr><td>Exponential (rate \(\lambda\))</td><td>\(\lambda e^{-\lambda x}\)</td><td>\(1/\lambda\)</td><td>\(1/\lambda^2\)</td></tr>
<tr><td>Normal</td><td>bell curve</td><td>\(\mu\)</td><td>\(\sigma^2\)</td></tr></table>
<p>Normal problems: standardize \(z=(x-\mu)/\sigma\), then use the unit normal table in the handbook. Memorize: ±1σ ≈ 68%, ±2σ ≈ 95%, ±3σ ≈ 99.7%. \(z_{0.025}=1.96\), \(z_{0.05}=1.645\).</p>
<p>Reliability: exponential failure model \(R(t)=e^{-\lambda t}\), MTTF \(=1/\lambda\). Series system \(R=\prod R_i\); parallel system \(R=1-\prod(1-R_i)\).</p>

<h3>Expected value in decisions</h3>
<p>\(E[X]=\sum x_i p_i\). Pick the alternative with the best expected value (highest profit or lowest cost). \(E[aX+b]=aE[X]+b\), \(\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X)\).</p>

<h3>Estimating a single mean</h3>
<div class="eq">\[\bar x \pm z_{\alpha/2}\frac{\sigma}{\sqrt n}\ \ (\sigma\text{ known})\qquad \bar x \pm t_{\alpha/2,\,n-1}\frac{s}{\sqrt n}\ \ (\sigma\text{ unknown})\]</div>
<p>Required sample size for margin \(E\): \(n=(z_{\alpha/2}\sigma/E)^2\), rounded up.</p>
<div class="example"><b>Example.</b> \(n=25\), \(\bar x=50\), \(\sigma=10\), 95%: \(50\pm1.96(10/5)=50\pm3.92\).</div>
`
      }
    ]
  };

  FE.LESSONS.ethics = {
    handbook: 'Ethics and Professional Practice chapter (NCEES Model Law and Model Rules)',
    parts: [
      {
        title: 'Model Rules, intellectual property, safety',
        recall: 'The public\'s safety, health, and welfare come first. Always.',
        html: R`
<h3>How ethics questions are scored</h3>
<p>The right answer is almost always the one that protects the public, is honest, stays within your competence, and follows the NCEES Model Rules. When two answers look ethical, pick the one that acts on the Model Rules directly (report, disclose, refuse to seal).</p>

<h3>NCEES Model Rules: licensee obligations</h3>
<p><b>To society</b></p>
<ul>
<li>Safety, health, and welfare of the public are paramount. If your judgment is overruled where life or property is endangered, notify your employer or client and other authorities as appropriate.</li>
<li>Approve and seal only work that conforms to accepted engineering standards and that you prepared or directly supervised (responsible charge).</li>
<li>Be objective and truthful in reports, statements, and testimony. Include all relevant information.</li>
<li>Express public opinions only when founded on knowledge of the facts and competence in the subject.</li>
<li>Do not permit use of your name or firm in business with anyone you believe is engaged in fraud.</li>
<li>If you know of a Model Rule violation by another licensee, report it to the board and cooperate with the board.</li>
</ul>
<p><b>To employers and clients</b></p>
<ul>
<li>Undertake assignments only when qualified by education or experience in the specific technical field.</li>
<li>Do not reveal facts, data, or information without prior consent of the client or employer, except as authorized or required by law or rules.</li>
<li>Do not solicit or accept gifts or valuable consideration from contractors, suppliers, or others in connection with work for employers or clients.</li>
<li>Disclose conflicts of interest. Do not accept compensation from more than one party for the same project unless all parties agree after full disclosure.</li>
<li>Do not solicit or accept a contract from a governmental body on which a principal or officer of your organization serves.</li>
</ul>
<p><b>To other licensees</b></p>
<ul>
<li>Do not falsify or misrepresent qualifications or past assignments.</li>
<li>Do not offer or pay gifts or political contributions to secure work.</li>
<li>Do not maliciously injure the reputation or business of another licensee.</li>
</ul>

<h3>The license</h3>
<ul>
<li>The purpose of licensure is protecting the public, not the profession.</li>
<li>State boards issue licenses. The Model Law is a template states adopt in part.</li>
<li>A firm offering engineering services generally must have a licensed engineer in responsible charge.</li>
<li>Grounds for discipline include negligence, incompetence, misconduct, fraud, conviction of certain crimes, and aiding unlicensed practice.</li>
</ul>

<h3>Intellectual property</h3>
<table><tr><th>Type</th><th>Protects</th><th>Duration (U.S.)</th></tr>
<tr><td>Utility patent</td><td>New, useful, non-obvious invention</td><td>20 years from filing</td></tr>
<tr><td>Design patent</td><td>Ornamental design</td><td>15 years from grant</td></tr>
<tr><td>Copyright</td><td>Original expression (software code, drawings, text)</td><td>Author's life + 70 years</td></tr>
<tr><td>Trademark</td><td>Names, logos identifying source</td><td>Indefinite while used and renewed</td></tr>
<tr><td>Trade secret</td><td>Confidential business information</td><td>Indefinite while kept secret</td></tr></table>
<p>Ideas themselves are not copyrightable. Work you do for an employer within your job usually belongs to the employer (work made for hire).</p>

<h3>Electrical safety</h3>
<ul>
<li>Current through the body does the harm: about 1 mA is perceptible, roughly 10-20 mA is the let-go threshold, around 100 mA can cause ventricular fibrillation.</li>
<li>GFCIs trip at about 5 mA of ground-fault current. Grounding gives fault current a low-impedance path so breakers trip.</li>
<li>Lockout/tagout before servicing: de-energize, lock, tag, verify zero energy.</li>
<li>Arc flash hazards are managed with an arc flash risk assessment and PPE (NFPA 70E). The NEC (NFPA 70) governs installation.</li>
</ul>
`
      }
    ]
  };

  FE.LESSONS.econ = {
    handbook: 'Engineering Economics chapter (factor table and interest tables)',
    parts: [
      {
        title: 'Time value of money and comparing alternatives',
        recall: 'P/A factor = [(1+i)^n − 1] / [i(1+i)^n]. F/P = (1+i)^n.',
        html: R`
<h3>Cash flow notation</h3>
<p>\(P\) present value at time 0, \(F\) future value at year \(n\), \(A\) uniform end-of-year series for years 1..n, \(G\) arithmetic gradient starting in year 2. Factor notation \((P/A,i,n)\) reads "find P given A".</p>
<table><tr><th>Factor</th><th>Formula</th></tr>
<tr><td>\((F/P,i,n)\)</td><td>\((1+i)^n\)</td></tr>
<tr><td>\((P/F,i,n)\)</td><td>\((1+i)^{-n}\)</td></tr>
<tr><td>\((P/A,i,n)\)</td><td>\(\frac{(1+i)^n-1}{i(1+i)^n}\)</td></tr>
<tr><td>\((A/P,i,n)\)</td><td>\(\frac{i(1+i)^n}{(1+i)^n-1}\)</td></tr>
<tr><td>\((F/A,i,n)\)</td><td>\(\frac{(1+i)^n-1}{i}\)</td></tr>
<tr><td>\((A/F,i,n)\)</td><td>\(\frac{i}{(1+i)^n-1}\)</td></tr>
<tr><td>\((P/G,i,n)\)</td><td>\(\frac{(1+i)^n-1}{i^2(1+i)^n}-\frac{n}{i(1+i)^n}\)</td></tr></table>
<p>The handbook has these formulas and tables of values. Practice finding them fast.</p>

<h3>Interest</h3>
<ul>
<li>Effective annual rate from nominal \(r\) compounded \(m\) times per year: \(i_e=(1+r/m)^m-1\). Continuous: \(i_e=e^r-1\).</li>
<li>Match the period: monthly payments need the monthly rate \(r/12\) and \(n\) in months.</li>
<li>Inflation \(f\) with real rate \(i\): combined rate \(d = i + f + if\).</li>
</ul>

<h3>Comparing alternatives</h3>
<ul>
<li><b>Present worth (PW / NPW):</b> convert everything to time 0. Highest PW of net benefit (or lowest PW of cost) wins. Alternatives must be compared over the same study period (use the least common multiple of lives, or use annual worth).</li>
<li><b>Annual worth (EUAW / EUAC):</b> \(A = P(A/P,i,n)\). Works directly with unequal lives.</li>
<li><b>Rate of return (IRR):</b> the \(i\) that makes PW = 0. Accept if IRR ≥ MARR. For mutually exclusive choices, use incremental analysis.</li>
<li><b>Benefit-cost ratio:</b> PW(benefits)/PW(costs); accept if ≥ 1.</li>
<li><b>Payback period:</b> time to recover the investment (ignores money after payback and usually time value).</li>
<li><b>Breakeven:</b> set the costs of two options equal and solve for the variable (units, hours, years). Fixed cost / (price − variable cost) = breakeven units.</li>
<li><b>Capitalized cost</b> of a perpetual series: \(P=A/i\).</li>
</ul>

<h3>Depreciation and costs</h3>
<ul>
<li>Straight line: \(D=(C-S_n)/n\) per year; book value \(BV_j=C-jD\).</li>
<li>MACRS uses the percentage table in the handbook (salvage ignored).</li>
<li>Sunk costs are already spent and never affect a decision. Opportunity cost is the value of the best alternative given up.</li>
<li>Risk: use expected values; sensitivity analysis shows which input changes the decision.</li>
</ul>
<div class="example"><b>Example.</b> A $10,000 machine saves $2,500/yr for 5 years with no salvage. At 8%, \(PW=-10{,}000+2{,}500(P/A,8\%,5)=-10{,}000+2{,}500(3.9927)=-18\) (slightly negative), so it barely fails at 8%.</div>
`
      }
    ]
  };
})(typeof window !== 'undefined' ? window : globalThis);
