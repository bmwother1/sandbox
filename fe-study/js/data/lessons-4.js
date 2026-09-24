/* Lessons: Computer Networks, Digital Systems, Computer Systems, Software Engineering. */
(function (root) {
  var FE = root.FE = root.FE || {};
  FE.LESSONS = FE.LESSONS || {};
  var R = String.raw;

  FE.LESSONS.networks = {
    handbook: 'Electrical and Computer Engineering chapter: Computer Networks (OSI model, IP addressing, error coding)',
    parts: [
      {
        title: 'Layers, addressing, routing, LANs',
        recall: 'Usable hosts per subnet = 2^(32 − prefix) − 2. Transmission delay = L/R; propagation delay = d/s.',
        html: R`
<h3>Models</h3>
<table><tr><th>#</th><th>OSI layer</th><th>Unit</th><th>Examples</th><th>Device</th></tr>
<tr><td>7</td><td>Application</td><td>Data</td><td>HTTP, DNS, SMTP, FTP, SSH</td><td></td></tr>
<tr><td>6</td><td>Presentation</td><td>Data</td><td>Encryption, compression, encoding</td><td></td></tr>
<tr><td>5</td><td>Session</td><td>Data</td><td>Session setup and teardown</td><td></td></tr>
<tr><td>4</td><td>Transport</td><td>Segment</td><td>TCP, UDP (ports)</td><td></td></tr>
<tr><td>3</td><td>Network</td><td>Packet</td><td>IP, ICMP, routing protocols</td><td>Router</td></tr>
<tr><td>2</td><td>Data link</td><td>Frame</td><td>Ethernet, Wi-Fi MAC, ARP, PPP</td><td>Switch, bridge</td></tr>
<tr><td>1</td><td>Physical</td><td>Bit</td><td>Cables, signaling, connectors</td><td>Hub, repeater</td></tr></table>
<p>TCP/IP model collapses this to Application, Transport, Internet, Link (Network access). Mnemonic top-down: "All People Seem To Need Data Processing".</p>

<h3>TCP versus UDP</h3>
<ul>
<li>TCP: connection-oriented (three-way handshake SYN, SYN-ACK, ACK), reliable, ordered, flow control (sliding window) and congestion control.</li>
<li>UDP: connectionless, no guarantees, low overhead. Used for DNS queries, streaming, VoIP.</li>
<li>Well-known ports: HTTP 80, HTTPS 443, DNS 53, SSH 22, Telnet 23, FTP 20/21, SMTP 25, DHCP 67/68.</li>
</ul>

<h3>IPv4 addressing</h3>
<ul>
<li>32-bit addresses in dotted decimal. CIDR prefix /n means the first n bits are the network.</li>
<li>Block size \(2^{32-n}\); usable hosts \(2^{32-n}-2\) (network and broadcast addresses reserved).</li>
<li>Network address: AND the address with the mask. Broadcast: set all host bits to 1.</li>
<li>Private ranges: 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16. Loopback 127.0.0.0/8.</li>
<li>IPv6 addresses are 128 bits, written as eight groups of four hex digits.</li>
<li>MAC addresses are 48 bits. ARP maps IP to MAC on a LAN. DHCP assigns addresses. DNS maps names to IPs. NAT lets private addresses share a public one.</li>
</ul>
<div class="example"><b>Example.</b> 192.168.10.77/26: block size 64, so the network is 192.168.10.64, broadcast 192.168.10.127, usable hosts .65-.126 (62 hosts).</div>

<h3>Routing and switching</h3>
<ul>
<li>Switches forward frames by MAC address using a learned table; each switch port is its own collision domain. Routers forward packets by IP and separate broadcast domains. VLANs split broadcast domains on one switch.</li>
<li>Distance-vector routing (RIP, Bellman-Ford): neighbors exchange distance tables; hop-count metric; slow convergence (count to infinity).</li>
<li>Link-state routing (OSPF, Dijkstra): every router learns the full topology and computes shortest paths.</li>
<li>BGP: path-vector routing between autonomous systems.</li>
<li>Circuit switching reserves a path (telephone); packet switching shares links (Internet). Store-and-forward switches receive a whole frame before sending.</li>
</ul>

<h3>Topologies and LANs</h3>
<ul>
<li>Bus, star (most Ethernet LANs today), ring, mesh (full mesh of \(n\) nodes needs \(n(n-1)/2\) links), tree/hybrid.</li>
<li>Ethernet (IEEE 802.3) historically used CSMA/CD; switched full-duplex Ethernet has no collisions. Wi-Fi (802.11) uses CSMA/CA.</li>
</ul>

<h3>Performance and error control</h3>
<ul>
<li>Transmission delay \(=L/R\) (bits over link rate). Propagation delay \(=d/s\) (distance over signal speed, about \(2\times10^8\) m/s in copper or fiber).</li>
<li>Bandwidth-delay product = bits in flight.</li>
<li>Parity detects single-bit errors. CRC detects burst errors. Hamming codes correct single-bit errors: with \(r\) check bits and \(m\) data bits, need \(2^r\ge m+r+1\).</li>
<li>A code with minimum Hamming distance \(d\) detects \(d-1\) errors and corrects \(\lfloor(d-1)/2\rfloor\).</li>
</ul>
`
      }
    ]
  };

  FE.LESSONS.digital = {
    handbook: 'Electrical and Computer Engineering chapter: Digital Systems (number systems, Boolean algebra, flip-flops, K-maps)',
    parts: [
      {
        title: 'Number systems, Boolean algebra, K-maps',
        recall: 'n-bit two\'s complement range: −2^(n−1) to 2^(n−1) − 1. De Morgan: (AB)′ = A′ + B′.',
        html: R`
<h3>Number systems</h3>
<ul>
<li>Binary ↔ hex: group 4 bits. Binary ↔ octal: group 3 bits.</li>
<li>Decimal → binary: repeated division by 2 (remainders, read bottom up). Fractions: repeated multiplication by 2.</li>
<li>Unsigned n-bit range \(0\) to \(2^n-1\).</li>
<li>Two's complement: invert all bits and add 1 to negate. Range \(-2^{n-1}\) to \(2^{n-1}-1\). The MSB has weight \(-2^{n-1}\).</li>
<li>Overflow in signed addition: adding two numbers of the same sign gives a result of the opposite sign (carry into MSB ≠ carry out).</li>
<li>Sign-magnitude and one's complement both have two zeros.</li>
<li>BCD: each decimal digit in 4 bits (1010-1111 unused). Gray code: consecutive values differ in one bit; binary to Gray \(g_i=b_i\oplus b_{i+1}\).</li>
</ul>
<div class="example"><b>Example.</b> 8-bit 11110110 in two's complement: invert → 00001001, add 1 → 00001010 = 10, so the value is −10.</div>

<h3>Boolean algebra</h3>
<table><tr><th>Law</th><th>AND form</th><th>OR form</th></tr>
<tr><td>Identity</td><td>\(A\cdot1=A\)</td><td>\(A+0=A\)</td></tr>
<tr><td>Null</td><td>\(A\cdot0=0\)</td><td>\(A+1=1\)</td></tr>
<tr><td>Idempotent</td><td>\(AA=A\)</td><td>\(A+A=A\)</td></tr>
<tr><td>Complement</td><td>\(A\bar A=0\)</td><td>\(A+\bar A=1\)</td></tr>
<tr><td>Absorption</td><td>\(A(A+B)=A\)</td><td>\(A+AB=A\)</td></tr>
<tr><td>De Morgan</td><td>\(\overline{AB}=\bar A+\bar B\)</td><td>\(\overline{A+B}=\bar A\bar B\)</td></tr>
<tr><td>Useful</td><td>\(A+\bar AB=A+B\)</td><td>Consensus: \(AB+\bar AC+BC=AB+\bar AC\)</td></tr></table>
<p>XOR \(A\oplus B=A\bar B+\bar AB\) is 1 when inputs differ. XNOR is equality. NAND and NOR are each universal (can build any function).</p>

<h3>Canonical forms</h3>
<ul>
<li>SOP (sum of minterms, \(\sum m\)): OR of the rows where F = 1.</li>
<li>POS (product of maxterms, \(\prod M\)): AND of the rows where F = 0. \(\sum m(\dots)\) and \(\prod M(\text{the other rows})\) are the same function.</li>
<li>Minterm numbering: with inputs ABC, row 5 is \(A\bar BC\).</li>
</ul>

<h3>Karnaugh maps</h3>
<ul>
<li>Rows and columns in Gray order (00, 01, 11, 10), so adjacent cells differ by one variable. Edges wrap.</li>
<li>Group 1s in rectangles of size 1, 2, 4, 8 (powers of 2), as large as possible, as few groups as possible. Overlap is fine.</li>
<li>A group of \(2^k\) cells eliminates \(k\) variables.</li>
<li>Don't cares (X) can be treated as 1 or 0, whichever makes bigger groups.</li>
<li>Group the 0s to get a minimal POS.</li>
</ul>
<div class="example"><b>Example.</b> \(F(A,B,C)=\sum m(0,2,4,6)\): these are all cells with \(C=0\), so \(F=\bar C\).</div>
`
      },
      {
        title: 'Combinational blocks, flip-flops, counters',
        recall: 'JK: Q+ = JQ′ + K′Q. T: Q+ = T ⊕ Q. D: Q+ = D. A mod-N counter needs ⌈log2 N⌉ flip-flops.',
        html: R`
<h3>Combinational building blocks</h3>
<ul>
<li><b>Multiplexer</b> (\(2^n\):1): \(n\) select lines choose one of \(2^n\) inputs. A \(2^n\):1 mux can implement any \(n\)-variable function directly (and any \(n+1\)-variable function with inputs of 0, 1, x, x').</li>
<li><b>Decoder</b> (n-to-\(2^n\)): exactly one output active per input code; with an OR gate it implements any SOP.</li>
<li><b>Encoder / priority encoder</b>: reverse of a decoder.</li>
<li><b>Half adder</b>: \(S=A\oplus B\), \(C=AB\). <b>Full adder</b>: \(S=A\oplus B\oplus C_{in}\), \(C_{out}=AB+C_{in}(A\oplus B)\).</li>
<li>Ripple-carry adder delay grows linearly with bit width; carry-lookahead reduces it.</li>
<li>Subtraction: \(A-B=A+\bar B+1\) (two's complement).</li>
<li>Comparator, parity generator (XOR chain), magnitude comparator.</li>
</ul>

<h3>Latches and flip-flops</h3>
<table><tr><th>Type</th><th>Characteristic equation</th><th>Behavior</th></tr>
<tr><td>SR</td><td>\(Q^+=S+\bar RQ\) (SR = 0)</td><td>Set, reset, hold; S = R = 1 invalid</td></tr>
<tr><td>D</td><td>\(Q^+=D\)</td><td>Copies D on the clock edge</td></tr>
<tr><td>JK</td><td>\(Q^+=J\bar Q+\bar KQ\)</td><td>00 hold, 01 reset, 10 set, 11 toggle</td></tr>
<tr><td>T</td><td>\(Q^+=T\oplus Q\)</td><td>Toggle when T = 1</td></tr></table>
<ul>
<li>A latch is level-sensitive (transparent while enabled). A flip-flop is edge-triggered.</li>
<li>Excitation table for JK: 0→0: J=0, K=X; 0→1: J=1, K=X; 1→0: J=X, K=1; 1→1: J=X, K=0.</li>
<li>Asynchronous preset and clear act immediately, independent of the clock.</li>
</ul>

<h3>Counters and registers</h3>
<ul>
<li>n flip-flops count up to \(2^n\) states. Mod-N counter needs \(\lceil\log_2N\rceil\) flip-flops.</li>
<li>Ripple (asynchronous) counter: each flip-flop clocked by the previous output; simple but accumulates delay. Each stage divides the frequency by 2.</li>
<li>Synchronous counter: all flip-flops share one clock; design with excitation tables.</li>
<li>Ring counter (n flip-flops, n states, one-hot). Johnson (twisted ring) counter: n flip-flops, 2n states.</li>
<li>Shift registers: SISO, SIPO, PISO, PIPO. Shifting left multiplies by 2; shifting right divides by 2.</li>
</ul>
<div class="example"><b>Example.</b> A JK flip-flop with J = K = 1 toggles on every edge, so its output is half the clock frequency. Four of them rippled divide by 16.</div>
`
      },
      {
        title: 'State machines, PLDs, timing and hazards',
        recall: 'fmax = 1 / (t_clk→Q + t_logic + t_setup). Moore outputs depend on state only; Mealy on state and inputs.',
        html: R`
<h3>Finite state machines</h3>
<ul>
<li><b>Moore:</b> outputs depend only on the current state (outputs change only after a clock edge).</li>
<li><b>Mealy:</b> outputs depend on the state and current inputs (often fewer states, output reacts within the same cycle).</li>
<li>Design flow: state diagram → state table → state assignment (binary, Gray, one-hot) → next-state and output equations (K-maps) → flip-flop implementation.</li>
<li>Number of flip-flops: \(\lceil\log_2(\text{states})\rceil\) with binary encoding; one per state with one-hot.</li>
<li>Sequence detector problems: decide overlapping vs non-overlapping detection first.</li>
</ul>

<h3>Datapath and controller</h3>
<p>Split the design into a datapath (registers, ALU, multiplexers, buses) and a controller (FSM) that issues control signals such as load, select, and enable, and reads status signals such as zero or carry flags. Register-transfer notation: \(R1\leftarrow R1+R2\).</p>

<h3>Programmable logic</h3>
<table><tr><th>Device</th><th>AND array</th><th>OR array</th></tr>
<tr><td>ROM (PROM)</td><td>Fixed (full decoder)</td><td>Programmable</td></tr>
<tr><td>PLA</td><td>Programmable</td><td>Programmable</td></tr>
<tr><td>PAL</td><td>Programmable</td><td>Fixed</td></tr></table>
<ul>
<li>A ROM with \(n\) address lines and \(m\) outputs implements any \(m\) functions of \(n\) variables; size \(2^n\times m\) bits.</li>
<li>CPLD: several PAL-like blocks with an interconnect. FPGA: configurable logic blocks built from look-up tables (a k-input LUT implements any k-input function) plus flip-flops, routing, block RAM, and DSP slices; configuration is usually SRAM-based.</li>
</ul>

<h3>Timing</h3>
<ul>
<li>Propagation delay: input change to output change. Contamination delay: minimum delay.</li>
<li>Setup time: data stable before the clock edge. Hold time: data stable after the edge.</li>
<li>Maximum clock frequency: \(T_{clk}\ge t_{clk\to Q}+t_{logic,max}+t_{setup}\) (+ skew).</li>
<li>Hold constraint: \(t_{clk\to Q}+t_{logic,min}\ge t_{hold}\) (+ skew).</li>
<li>Metastability: an asynchronous input that violates setup/hold can leave a flip-flop undecided. Fix with a two-flip-flop synchronizer.</li>
</ul>

<h3>Hazards and races</h3>
<ul>
<li>Static-1 hazard: output should stay 1 but glitches to 0 when an input changes between two K-map groups that do not overlap. Fix by adding the redundant consensus term that covers the transition.</li>
<li>Static-0 hazard: the dual, in POS circuits. Dynamic hazard: output toggles several times on one change.</li>
<li>Race: in asynchronous circuits, two state variables change "simultaneously" and the result depends on which wins. Critical races lead to wrong final states.</li>
</ul>
<div class="example"><b>Example.</b> \(t_{clk\to Q}=2\) ns, logic 6 ns, setup 2 ns: \(T\ge10\) ns, \(f_{max}=100\) MHz.</div>
`
      }
    ]
  };

  FE.LESSONS.compsys = {
    handbook: 'Electrical and Computer Engineering chapter: Computer Systems (memory, cache, pipelining)',
    parts: [
      {
        title: 'Architecture, performance, pipelining, cache',
        recall: 'CPU time = IC × CPI × Tclk. AMAT = hit time + miss rate × miss penalty. Pipeline: (k + n − 1) cycles.',
        html: R`
<h3>Architecture basics</h3>
<ul>
<li>Von Neumann: one memory for instructions and data (the von Neumann bottleneck). Harvard: separate instruction and data memories (common in DSPs and microcontrollers).</li>
<li>CPU: datapath (ALU, registers) + control unit. Instruction cycle: fetch, decode, execute, memory, write back.</li>
<li>RISC: simple fixed-length instructions, load/store architecture, many registers, easy pipelining. CISC: complex variable-length instructions, memory operands.</li>
</ul>

<h3>Performance</h3>
<div class="eq">\[\text{CPU time}=IC\times CPI\times T_{clk}=\frac{IC\times CPI}{f_{clk}}\qquad \text{MIPS}=\frac{f_{clk}}{CPI\times10^6}\]</div>
<p>Average CPI \(=\sum(\text{fraction}_i\times CPI_i)\). Amdahl's law: speeding up a fraction \(F\) of the work by \(S\) gives overall speedup</p>
<div class="eq">\[\text{Speedup}=\frac{1}{(1-F)+F/S}\]</div>

<h3>Pipelining</h3>
<ul>
<li>A \(k\)-stage pipeline finishes \(n\) instructions in \(k+n-1\) cycles (ideal). Speedup over non-pipelined \(=\frac{nk}{k+n-1}\to k\).</li>
<li>Clock period is set by the slowest stage plus register overhead.</li>
<li>Hazards: <b>structural</b> (resource conflict), <b>data</b> (RAW dependency; fixed with forwarding/bypassing or stalls; a load-use hazard still needs one stall with forwarding), <b>control</b> (branches; fixed with prediction, delay slots, or flushing).</li>
<li>Effective CPI \(=1+\) stall cycles per instruction.</li>
</ul>

<h3>Cache memory</h3>
<ul>
<li>Locality: temporal (reuse soon) and spatial (nearby addresses soon).</li>
<li>\(\text{AMAT}=t_{hit}+\text{miss rate}\times\text{miss penalty}\). Multi-level: \(t_{L1}+m_1(t_{L2}+m_2\,t_{mem})\).</li>
<li>Address split: <b>offset</b> bits \(=\log_2(\text{block size in bytes})\); <b>index</b> bits \(=\log_2(\text{number of sets})\); <b>tag</b> = the rest.</li>
<li>Number of sets \(=\frac{\text{cache size}}{\text{block size}\times\text{associativity}}\). Direct-mapped: 1 way. Fully associative: 1 set (no index bits).</li>
<li>Misses: compulsory (first access), capacity (cache too small), conflict (mapping collisions; reduced by associativity).</li>
<li>Write-through writes memory every time (often with a write buffer); write-back writes on eviction (dirty bit).</li>
<li>Replacement: LRU, FIFO, random.</li>
</ul>
<div class="example"><b>Example.</b> 32-bit addresses, 16 KiB direct-mapped cache, 64-byte blocks: offset 6 bits, sets \(=16384/64=256\) → index 8 bits, tag \(32-8-6=18\) bits.</div>
`
      },
      {
        title: 'Memory systems, microprocessors, interfacing',
        recall: 'Address lines = log2(number of addressable words). Page offset bits = log2(page size).',
        html: R`
<h3>Memory technology</h3>
<ul>
<li>Hierarchy (fast/small/expensive → slow/large/cheap): registers, cache (SRAM), main memory (DRAM), SSD/flash, disk.</li>
<li>SRAM: 6-transistor cell, fast, no refresh, used for caches. DRAM: 1 transistor + 1 capacitor, dense, needs periodic refresh.</li>
<li>Non-volatile: ROM (mask), PROM (one-time), EPROM (UV erase), EEPROM (electrically erasable by byte), Flash (block erase, limited write cycles).</li>
<li>Memory size: \(2^{\text{address lines}}\times\text{word width}\). A 64K × 8 memory has 16 address lines and 8 data lines.</li>
<li>Building larger memories: chips in parallel widen the word; extra address bits drive a decoder that selects chips to add depth.</li>
</ul>

<h3>Virtual memory</h3>
<ul>
<li>Virtual address = virtual page number + page offset. Offset bits \(=\log_2(\text{page size})\).</li>
<li>Page table entries per process \(=2^{\text{VPN bits}}\). The TLB caches recent translations.</li>
<li>Page fault: page not in memory; the OS loads it from storage (very expensive).</li>
</ul>
<div class="example"><b>Example.</b> 32-bit virtual addresses, 4 KiB pages: 12 offset bits, 20-bit VPN, \(2^{20}\) page-table entries. With 4-byte entries the table is 4 MiB.</div>

<h3>Microprocessors and microcontrollers</h3>
<ul>
<li>Microprocessor: CPU on a chip, external memory and I/O. Microcontroller: CPU + memory + peripherals (timers, ADC, UART, GPIO) on one chip.</li>
<li>Registers: program counter, stack pointer, status/flags (zero, carry, overflow, negative), general purpose.</li>
<li>Stack is LIFO; push and pop move the stack pointer. Subroutine calls push the return address.</li>
<li>Addressing modes: immediate, register, direct (absolute), indirect, indexed/displacement, relative (PC-relative for branches).</li>
<li>Endianness: little-endian stores the least significant byte at the lowest address (x86, most ARM); big-endian the most significant byte first (network byte order).</li>
</ul>

<h3>Interfacing and I/O</h3>
<ul>
<li>Polling: CPU repeatedly checks a status flag (simple, wastes cycles). Interrupts: device signals the CPU, which saves context and runs an ISR. DMA: a controller moves blocks of data between memory and I/O without the CPU.</li>
<li>Memory-mapped I/O uses ordinary load/store addresses; port-mapped (isolated) I/O uses special instructions.</li>
<li>Serial buses: UART (asynchronous, start/stop bits; 8N1 sends 10 bits per byte), SPI (synchronous, full-duplex, master/slave with chip selects, 4 wires), I²C (two wires SDA/SCL, addressed, open-drain with pull-ups), USB, CAN.</li>
<li>Handshaking, buffering, and bus arbitration coordinate devices sharing a bus.</li>
<li>Throughput of a UART at 9600 baud with 8N1: 960 bytes/s.</li>
</ul>
`
      }
    ]
  };

  FE.LESSONS.software = {
    handbook: 'Electrical and Computer Engineering chapter: Software Engineering (algorithms, data structures, complexity)',
    parts: [
      {
        title: 'Algorithms, data structures, software design',
        recall: 'Binary search O(log n). Merge sort O(n log n). Quicksort average O(n log n), worst O(n²). Hash lookup O(1) average.',
        html: R`
<h3>Complexity (big-O)</h3>
<p>Big-O describes growth as input size \(n\) grows, dropping constants and lower-order terms. Order: \(O(1)<O(\log n)<O(n)<O(n\log n)<O(n^2)<O(2^n)<O(n!)\).</p>
<ul>
<li>A single loop over n items: \(O(n)\). Two nested loops over n: \(O(n^2)\). A loop that halves the problem each time: \(O(\log n)\).</li>
<li>Recurrences: \(T(n)=2T(n/2)+O(n)\Rightarrow O(n\log n)\); \(T(n)=T(n/2)+O(1)\Rightarrow O(\log n)\); \(T(n)=T(n-1)+O(1)\Rightarrow O(n)\).</li>
</ul>

<h3>Searching and sorting</h3>
<table><tr><th>Algorithm</th><th>Best</th><th>Average</th><th>Worst</th><th>Notes</th></tr>
<tr><td>Linear search</td><td>1</td><td>n</td><td>n</td><td>Unsorted data</td></tr>
<tr><td>Binary search</td><td>1</td><td>log n</td><td>log n</td><td>Sorted data; at most \(\lfloor\log_2n\rfloor+1\) comparisons</td></tr>
<tr><td>Bubble / insertion</td><td>n</td><td>n²</td><td>n²</td><td>Stable; insertion is good on nearly sorted data</td></tr>
<tr><td>Selection</td><td>n²</td><td>n²</td><td>n²</td><td>Fewest swaps</td></tr>
<tr><td>Merge sort</td><td>n log n</td><td>n log n</td><td>n log n</td><td>Stable, needs O(n) extra memory</td></tr>
<tr><td>Quicksort</td><td>n log n</td><td>n log n</td><td>n²</td><td>In place; worst case on sorted input with a bad pivot</td></tr>
<tr><td>Heapsort</td><td>n log n</td><td>n log n</td><td>n log n</td><td>In place, not stable</td></tr></table>

<h3>Data structures</h3>
<table><tr><th>Structure</th><th>Access</th><th>Search</th><th>Insert/delete</th></tr>
<tr><td>Array</td><td>O(1)</td><td>O(n)</td><td>O(n)</td></tr>
<tr><td>Linked list</td><td>O(n)</td><td>O(n)</td><td>O(1) at a known node</td></tr>
<tr><td>Stack (LIFO) / queue (FIFO)</td><td></td><td></td><td>O(1) push/pop, enqueue/dequeue</td></tr>
<tr><td>Hash table</td><td></td><td>O(1) average, O(n) worst</td><td>O(1) average</td></tr>
<tr><td>Balanced BST</td><td></td><td>O(log n)</td><td>O(log n)</td></tr>
<tr><td>Binary heap</td><td>O(1) min/max</td><td></td><td>O(log n)</td></tr></table>
<ul>
<li>Tree traversals: preorder (node, left, right), inorder (left, node, right; gives sorted order for a BST), postorder (left, right, node). Breadth-first uses a queue; depth-first uses a stack or recursion.</li>
<li>A full binary tree of height \(h\) has at most \(2^{h+1}-1\) nodes. A complete binary tree with \(n\) nodes has height \(\lfloor\log_2n\rfloor\).</li>
<li>Graphs: adjacency matrix (\(O(V^2)\) space) or adjacency list (\(O(V+E)\)). Dijkstra finds shortest paths with non-negative weights.</li>
</ul>

<h3>Implementation</h3>
<ul>
<li>Recursion needs a base case and progress toward it; each call uses stack space. Iteration uses loops and constant stack.</li>
<li>Trace pseudocode with a small table of variable values per iteration. Watch off-by-one loop bounds and integer division.</li>
<li>Flowcharts: oval start/end, rectangle process, diamond decision, parallelogram input/output.</li>
</ul>

<h3>Software design and process</h3>
<ul>
<li>Object-oriented principles: encapsulation (hide data behind methods), abstraction, inheritance (is-a), polymorphism (one interface, many implementations). Composition is has-a.</li>
<li>Good modules have high cohesion and low coupling.</li>
<li>Life cycle models: waterfall (sequential phases), V-model (each phase paired with a test level), spiral (risk-driven iterations), agile (short iterations, working software, changing requirements welcome).</li>
<li>Testing: unit, integration, system, acceptance; regression testing after changes. Black-box tests use specifications; white-box tests use code structure (statement, branch coverage).</li>
<li>Version control tracks changes and supports branching and merging. Requirements should be clear, testable, and traceable.</li>
</ul>
<div class="example"><b>Example.</b> Binary search on 1,000,000 sorted items needs at most \(\lfloor\log_2 10^6\rfloor+1=20\) comparisons.</div>
`
      }
    ]
  };
})(typeof window !== 'undefined' ? window : globalThis);
