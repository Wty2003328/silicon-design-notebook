# Clock Division and Glitch-Free Clock Switching

[Home](../README.md) · [All chapters](../reference/Contents.md) · [RTL and verification](00_Index.md) · [Glossary](../reference/Glossary.md)

**Why can changing a clock mux select while either clock is high generate a short pulse?**

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    SRC["source clock"] --> DIV["counter / toggle / fractional divider"]
    DIV --> DUTY["period and duty-cycle formation"]
    A["clock A"] --> GFA["enable held while A is inactive"]
    B["clock B"] --> GFB["enable held while B is inactive"]
    GFA --> OR["glitch-free merge"]
    GFB --> OR
    SEL["synchronized select + break-before-make"] --> GFA
    SEL --> GFB
    OR --> OUT["selected clock"]
```

![Divider and glitch-free switch: div2 toggles once per clk_in cycle (half the frequency); clk_out changes source only through an inactive interval](../figures/timing/088-clock-division-and-switching.svg)

Divider and glitch-free switch: div2 toggles once per clk_in cycle (half the frequency); clk_out changes source only through an inactive interval

> **Prerequisites** · [Logic Building Blocks](../00_Fundamentals/02_Logic_Building_Blocks.md) (the flip-flop and its setup/hold/clk-to-Q §4.2, metastability §4.4, and *why a combinational clock mux glitches* §2.3), [CMOS Fundamentals](../00_Fundamentals/01_CMOS_Fundamentals.md) (the buffer as a real, band-limited gate).

---

## 0. The design problem

Every flip-flop in a domain obeys exactly one net: its clock. A *data* net can carry a hazard — a momentary wrong value — and the machine survives, because the receiving flop only inspects that net inside a narrow setup/hold window and the hazard has settled by then. The *clock* net has no such immunity. **A clock net is not sampled; it is obeyed.** Every transition on it is taken as a command to capture. So a spurious edge, a runt pulse, or a pulse too narrow to meet a flip-flop's minimum width does not average out — it double-clocks, half-clocks, or drives the domain metastable, and it does so to *every* flop at once.

That single asymmetry is the organizing idea of this whole page. We *generate* clocks (division) and we *switch* between them (muxing); in both cases the only requirement that is actually hard — the thing every structure here exists to guarantee — is **never emit a malformed edge.** Producing the right *average* frequency is trivial; a combinational gate can do it. Producing *only clean, full-width edges while the frequency or the source changes* is the whole problem, and it is what forces dividers to be flop chains, muxes to carry synchronizers and a dead time, and gaters to hide a latch. Derive each structure from that one constraint and the topic stops being a catalogue of circuits.

§1 makes the enemy precise. §2–§5 generate clocks (integer, odd, fractional) without malforming an edge and account for them to the timing tool. §6–§7 switch between clocks under the same rule. §8 gates a clock off and on under the same rule.

---

## 1. The malformed edge: why the clock net is unforgiving

Name the failure precisely first, because all of it is one failure wearing four masks.

**Why pulse width matters.** The internal latches of a flip-flop need time to transfer and regenerate a logic value. The cell library specifies minimum high and low times at the clock pin. A shorter pulse may be ignored, captured inconsistently across the bank or leave a storage node metastable. Check both widths at the receiving pins after clock distribution.

The four masks of the same failure:

| Malformation | What produces it | Why the domain breaks |
|---|---|---|
| **Glitch / spurious edge** | combinational logic in the clock path settling through an intermediate value (a hazard, Logic_Building_Blocks §8) | an extra rising edge is an extra, unplanned clock — the domain advances state once too often |
| **Runt pulse** | switching clock sources partway through a pulse (§6) | a pulse shorter than the cell’s minimum width may trigger some flops and leave others unchanged |
| **Narrow high/low** | odd or fractional division done carelessly (§4–§5) | one phase shorter than min-pulse-width even though the *average* period is correct |
| **Double-clock** | any of the above landing near a real edge | two captures where the RTL assumed one — data races two stages ahead in one "cycle" |

Two properties make this uniquely dangerous — and both are *why the rest of the page is careful rather than clever*:

1. **A clock branch drives many registers.** One malformed pulse near the root can reach thousands of flops.
2. **Different branches can transmit different pulses.** One buffer may suppress a short pulse while another passes it. Some registers then capture new data while others keep their previous values. A single ideal RTL clock cannot represent that partial update. This is why an unlatched enable must not drive a simple clock AND gate (§6, §8).

Everything below is one argument: how to move the frequency or the source **without ever letting one of these four appear on the output net.**

---

## 2. Integer division: borrowing the source's clean edges

**Plainly: an integer clock divider is one or more flip-flops that pass through every $N$-th edge of a faster source, emitting a clock at $f_{in}/N$ whose edges are all *inherited* from the source rather than newly built.** That inheritance — not any clever gating — is what makes it glitch-free; the rest of this section is why.

Impose the §1 constraint and the divider designs itself. We need an output at $f_{in}/N$ whose *every* edge is clean. There are only two ways to make an edge:

- **Manufacture it** with combinational logic (gates, delay lines). Every manufactured edge is a candidate glitch and its timing drifts with PVT. Forbidden by §1.
- **Inherit it.** A flip-flop's output can change only *just after* a clean edge of its own clock, changes exactly once, and moves monotonically (clk-to-Q). So if the divided clock comes straight off a flip-flop clocked by the source, **every output edge is a source edge passed through one clk-to-Q** — clean and glitch-free by construction.

That is the entire reason clock dividers are **flip-flop chains, not gates**: a divider does not *compute* a waveform, it *sub-samples the source's own edges*.

**Divide-by-2 is the atom.** One flop with $D=\overline{Q}$ toggles on each source rising edge:

$$
Q[n] = \overline{Q[n-1]} \;\;\Rightarrow\;\; f_{out}=\frac{f_{in}}{2}, \quad \text{duty}=50\%\ \text{exactly.}
$$

An ideal divider holds each level for one input period. The physical clock pin also sees different rising and falling delays. For a 1 ns source period, suppose rising clock-to-Q is 60 ps and falling clock-to-Q is 80 ps. The divided output stays high for 1.02 ns and low for 0.98 ns. Check the minimum pulse widths at the receiving pins across corners, including tree distortion.

**Divide-by-2N.** Count N rising edges and toggle the output flop on each wrap. High and low phases each span N input periods, giving 50% nominal duty. In a timing review, check that the generated clock declares the intended ratio and edges.

The load-bearing points, not the RTL:

- The output flop's clk-to-Q launders every edge. Keep the output coming *directly off a flop* — never off a combinational decode of the counter bits, because that decode glitches as several bits change together, and the glitch lands straight on the clock net.
- Even division gets 50% duty for free because "high $N$, low $N$" is symmetric. Odd division cannot (§4); that broken symmetry is the whole difficulty of odd and fractional division.

*Essential state: a $\lceil\log_2 N\rceil$-bit counter plus one output flop. Everything else in a production divider macro is reset, enable, and the ratio register.*

### 2.1 The RTL: the toggle atom and the programmable even divider

**`div2` is the atom — one flop fed its own inverse. `div2n` wraps a modulo-$N$ counter around that same toggle**, so it emits an edge only every $N$ source edges; the two differ only in *how often the toggle fires*, never in how the edge is made. Both take the output straight off a flop — never off a combinational decode of the counter bits — so every edge is an inherited source edge. (Both modules compile clean under `iverilog -g2012`.)

```systemverilog
// divide-by-2: one toggle flop, 50% duty by construction (f_out = f_in/2)
module div2 (
    input  logic clk_in,
    input  logic rst_n,
    output logic clk_out
);
    always_ff @(posedge clk_in or negedge rst_n)
        if (!rst_n) clk_out <= 1'b0;
        else        clk_out <= ~clk_out;   // D = ~Q
endmodule
```

```systemverilog
// divide-by-2N: modulo-N counter feeding the same toggle atom
module div2n #(
    parameter int N = 4                    // f_out = f_in / (2*N)
) (
    input  logic clk_in,
    input  logic rst_n,
    output logic clk_out
);
    localparam int CW = (N < 2) ? 1 : $clog2(N);
    logic [CW-1:0] cnt;
    always_ff @(posedge clk_in or negedge rst_n) begin
        if (!rst_n) begin
            cnt     <= '0;
            clk_out <= 1'b0;
        end else if (cnt == N-1) begin
            cnt     <= '0;
            clk_out <= ~clk_out;           // toggle every N source edges
        end else begin
            cnt     <= cnt + 1'b1;
        end
    end
endmodule
```

---

## 3. A divided clock is a *generated* clock — what that means to the tools

Here is the point the signal-level view misses entirely. The moment a flop's *output* becomes the clock of downstream flops, you have created a **new clock** that the timing tool does not know about. The source was *defined* (a `create_clock` whose period STA propagates); the divided clock is *derived*, and STA must be **told** it exists with `create_generated_clock`, naming its master and division factor (see [Generated clocks](../04_Synthesis/02_Constraints_SDC.md) §2.1 for the SDC). Three consequences follow — all conceptual, not syntactic:

1. **Period and edges are inherited.** A generated clock takes its period from the master ($N\times$) and its launch/capture edges from the master's edges. Omit the declaration and the tool either treats the divider output as a static data net — timing *nothing* downstream, a silent hole in coverage — or propagates the *source* period onto it and over-constrains everything by $N\times$.
2. **The divider straddles two clocks.** The flop that *generates* the clock is timed on the source; the flops that *consume* it are timed on the generated clock. STA has to relate the two, or the very first transfer out of the divider is mistimed. This is exactly why a generated clock is defined *at the divider's Q pin*, the boundary between the two.
3. **It gets its own tree.** A generated clock rides its own branch of the clock tree with its own insertion delay and skew; CTS must balance it separately, rooted at the divider flop.

The concept to carry away: **generating a clock in RTL is cheap; accounting for it in timing is not.** A divider is one flop and a counter; the generated-clock constraint, the extra tree branch, and the master-to-generated timing arcs are the real cost — and they are why teams prefer to generate a handful of clocks centrally (near the PLL) rather than scatter dividers through the logic. Where clocks actually come from and how they are distributed is [PLL DLL and Clock Distribution](05_PLL_DLL_and_Clock_Distribution.md); here we only note that *every divider silently signs the design up for another timed clock.*

---

## 4. Odd division and the duty-cycle tax

Odd $N$ breaks the symmetry that made even division's 50% duty free. Count $N$ source edges and toggle on one of them, and the output is high for $\frac{N-1}{2}$ periods and low for $\frac{N+1}{2}$ (or the reverse) — because an odd number of whole input periods cannot split into two equal integer halves:

$$
\text{single-edge duty} = \frac{\lfloor N/2\rfloor}{N}, \qquad N=5 \Rightarrow \tfrac{2}{5}=40\%.
$$

**The first question a senior engineer asks is whether the duty even matters — and usually it does not.** A flip-flop captures on *one* edge; if the divided clock only ever clocks edge-triggered logic, a 40/60 split is completely fine *as long as both phases clear min-pulse-width* (§1). Non-50% duty is the common, correct case for divided clocks. Duty becomes a hard requirement only when the clock drives something level- or dual-edge-sensitive: DDR I/O, a transparent latch, a half-cycle path, or a *downstream* divider that will toggle on the falling edge. Spending hardware for 50% duty when nothing consumes it is the classic over-design.

**When you genuinely need 50% from an odd ratio**, the mechanism is worth understanding mostly because it exposes its own cost. Build the same $\frac{N-1}{2}$-high divider *twice* — once on the source's rising edge, once on its falling edge — and OR them. The negedge copy is identical but shifted by half an input period ($T/2$), and that shift is exactly the "half cycle" odd division could not represent with rising edges alone. The union fills it in:

$$
\underbrace{\Big[0,\tfrac{N-1}{2}T\Big)}_{\text{posedge high}} \;\cup\; \underbrace{\Big[\tfrac{T}{2},\,\tfrac{N-1}{2}T+\tfrac{T}{2}\Big)}_{\text{negedge high}} \;=\; \Big[0,\tfrac{N}{2}T\Big) \;\Rightarrow\; \text{high}=\tfrac{N}{2}T,\ \ \text{duty}=\tfrac12 .
$$

The high time becomes exactly $N/2$ input periods, so the duty is 50% for any odd $N$. That single identity *is* the trick — not a page of hand-traced waveforms.

**Two odd-divide options, stated plainly, then the difference.** A *single-edge* odd divider is one counter clocked on the rising edge only: small and glitch-free, but its duty is fixed at $\lfloor N/2\rfloor/N$ (never 50%). A *dual-edge* odd divider is that same counter built **twice**, once per clock edge, their one-in-$N$ high windows OR-ed: it reaches exactly 50%, but costs a second counter *and* a negedge timing domain. The difference is purely duty-vs-cost — reach for the dual-edge version only when something downstream is level- or dual-edge-sensitive.

The dual-edge div-by-3 as RTL. The `negedge clk` copy and the OR are **structural** — a second clock-edge personality and one combinational node on the clock net, not ordinary logic — so both must be declared to STA and the two halves skew-matched:

```systemverilog
// odd divide-by-3 with ~50% duty (iverilog-verified: 30 ns period, 15/15 ns high/low)
module div3_50 (
    input  logic clk,
    input  logic rst_n,
    output logic clk_out
);
    logic [1:0] pos_cnt, neg_cnt;

    always_ff @(posedge clk or negedge rst_n)      // posedge divide-by-3
        if (!rst_n)               pos_cnt <= 2'd0;
        else if (pos_cnt == 2'd2) pos_cnt <= 2'd0;
        else                      pos_cnt <= pos_cnt + 2'd1;

    always_ff @(negedge clk or negedge rst_n)      // negedge copy, shifted T/2
        if (!rst_n)               neg_cnt <= 2'd0;
        else if (neg_cnt == 2'd2) neg_cnt <= 2'd0;
        else                      neg_cnt <= neg_cnt + 2'd1;

    // each term is high 1 of 3 periods; the negedge term is shifted T/2, so the
    // union spans N/2 = 1.5 periods -> exactly 50% duty
    assign clk_out = (pos_cnt == 2'd2) | (neg_cnt == 2'd2);
endmodule
```

The union that yields the 50% duty, drawn on the two edges (each column is half a source period):

![The falling-edge pulse lags the rising-edge pulse by half a cycle. Their OR yields equal high and low durations.](../figures/illustrations/odd-divider.svg)

But read the cost, because it is why the trick is used sparingly:

| Cost of the dual-edge 50% divider | Why it hurts |
|---|---|
| **Doubles the sequential logic** (a second counter + output flop on the negedge) | area and power spent for a cosmetic property |
| **Clocks flops on the falling edge** | negedge logic is a second timing personality — STA must constrain both, and the two paths' insertion delays must match |
| **Merges two clocks in a combinational OR** | if the pos- and neg-edge sub-clocks ever transition together (skew between them), the OR emits a sliver — the §1 runt sneaking back in *through the fix*; the halves must be skew-matched to a few ps |
| **Duty rides on rise/fall matching** | any pull-up/pull-down asymmetry in the OR and following buffers pulls the duty off 50% |

So the honest answer to "how do I get an odd divide with 50% duty" is often **don't**: either tolerate the non-50% duty (usually fine), or generate the clean 50% clock in the **PLL/MMCM**, where a real phase relationship is available ([PLL DLL and Clock Distribution](05_PLL_DLL_and_Clock_Distribution.md)), rather than bolting a negedge divider and an OR gate onto the clock net. Many FPGA flows discourage the negedge divider for exactly this reason.

---

## 5. Fractional division: trading exactness for jitter

**Plainly: a fractional divider produces a non-integer *average* ratio by dithering between two adjacent integer divides ($N$ and $N{+}1$), a phase accumulator deciding cycle-by-cycle which to use — so the average period is exact while no individual period ever is.**

Non-integer ratios force a deeper compromise. You cannot count a fractional number of edges, so a fractional divider *cannot* produce a uniform period at all — it can only hit the target period *on average* by **alternating between two integer divisions.** Divide-by-3.5 alternates ÷3 and ÷4; divide-by-10.5 alternates ÷10 and ÷11. An accumulator (a first-order sigma-delta) chooses each cycle: add the fraction every output period, divide by $N{+}1$ on the cycles it overflows and by $N$ otherwise. Over $F$ cycles it selects $N{+}1$ exactly $K$ times, giving mean ratio $N+K/F$.

The accumulator as a datapath: each output period the phase register `acc` adds `frac`; its carry-out picks $N{+}1$ for the *next* period while the low bits carry the remainder forward, so the long-run average lands exactly on $N + \text{frac}/2^{W}$.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    FRAC["frac"] --> ADD["acc + frac"]
    ACC["acc<br/>phase reg"] --> ADD
    ADD -->|"low bits<br/>remainder"| ACC
    ADD -->|"carry"| EXT["extra:<br/>use N+1"]
    EXT --> MOD["modulus<br/>N or N+1"]
    MOD --> CMP["counter == modulus-1"]
    CLK["clk_in"] --> CMP
    CMP --> OUT["clk_out edge"]
```

The RTL, output taken off a flop at each period boundary (iverilog-verified: $N{=}4$, `frac`$= 128/256$ gives an average period of exactly $4.5\times$ the input):

```systemverilog
// fractional divider: phase accumulator dithers divide-by-N and divide-by-(N+1)
module frac_div #(
    parameter int N     = 4,               // average ratio = N + frac/2**ACC_W
    parameter int ACC_W = 8
) (
    input  logic             clk_in,
    input  logic             rst_n,
    input  logic [ACC_W-1:0] frac,         // fractional numerator (over 2**ACC_W)
    output logic             clk_out
);
    localparam int CW = $clog2(N+2);
    logic [CW-1:0]    cnt;
    logic [ACC_W-1:0] acc;
    logic             extra;                // 1 => stretch this period to N+1
    logic [ACC_W:0]   sum;                  // acc + frac, carry-out in bit ACC_W
    logic [CW-1:0]    modulus;

    assign sum     = {1'b0, acc} + {1'b0, frac};
    assign modulus = extra ? (N+1) : N;

    always_ff @(posedge clk_in or negedge rst_n) begin
        if (!rst_n) begin
            cnt     <= '0;
            acc     <= '0;
            extra   <= 1'b0;
            clk_out <= 1'b0;
        end else if (cnt == modulus - 1) begin
            cnt     <= '0;
            acc     <= sum[ACC_W-1:0];      // keep the fractional remainder
            extra   <= sum[ACC_W];          // carry -> next period is N+1
            clk_out <= 1'b1;                // period boundary: launch high
        end else begin
            cnt     <= cnt + 1'b1;
            if (cnt == (modulus >> 1) - 1)
                clk_out <= 1'b0;            // mid-period: launch low
        end
    end
endmodule
```

The RTL above needs $N\ge2$ so that each output period contains a low phase. The timing model also applies to a sequence of enable pulses.

**Measure period jitter against the mean period.** Let $T$ be the input period and $p=K/F$ the fraction of long periods, with $0<p<1$. Relative to the mean $(N+p)T$, a short period has error $-pT$ and a long one has error $(1-p)T$.

$$
\begin{aligned}
J_{pp} &= (N+1)T-NT=T,\\
J_{\mathrm{rms}} &= T\sqrt{(1-p)p^2+p(1-p)^2}=T\sqrt{p(1-p)}.
\end{aligned}
$$

At 100 MHz, alternating divide-by-4 and divide-by-5 gives 40 ns and 50 ns periods. The mean is 45 ns, the peak-to-peak spread is 10 ns and the RMS period jitter is **5 ns**. An integer divider has no such modulation. These numbers describe period error. Phase error and differences between consecutive periods are separate metrics. If a peripheral needs 42 ns between starts, the 40 ns interval violates its specification. Replay the shortest pair in the interface test and choose a slower divider or a clock source that meets the limit on every cycle.

For divide-by-1.5, alternating enable intervals of one and two cycles gives a spread of $T/(1.5T)\approx67\%$ of the mean period. A consumer must tolerate the shortest interval. When possible, keep the clean input clock and generate a synchronous enable.

Compare the clock sources against the receiver’s timing budget.

| | Integer / fractional divider | PLL-generated clock |
|---|---|---|
| Hardware | a counter + a flop (tiny, all-digital) | VCO, loop filter, charge pump (analog hard-IP macro) |
| Ratios | integer clean; fractional only *on average* | any ratio, incl. fine fractional via a ΣΔ feedback divider |
| **Jitter** | Fractional period modulation has RMS $T\sqrt{p(1-p)}$ | Depends on reference noise, loop bandwidth, divider modulation and oscillator noise |
| Time to a new frequency | immediate (next edge) | µs-scale relock |
| Best for | integer sub-clocks, coarse ratios, non-critical timing | data-path clocks, exact / fine frequencies, jitter-sensitive loads |

Use a divider for integer subclocks of a clean source. If a fractional period must meet a tight jitter budget, evaluate a fractional-N PLL. The feedback divider modulates the ratio, and the loop transfer function determines how much of that modulation reaches the output. Check residual spurs and jitter against the receiver specification. See [PLL, DLL and Clock Distribution](05_PLL_DLL_and_Clock_Distribution.md).

---

## 6. Glitch-free clock muxing: changing source without a runt

Selecting between two clocks looks like a one-line mux. It is the single most dangerous line in clock design.

**Plainly: a glitch-free clock mux selects between two *running* clocks without ever emitting a partial pulse.** It replaces the naive combinational select with a per-branch enable that changes only while its own clock is low, so no in-flight pulse is ever cut and the two clocks are never both live on the merge.

### 6.1 Why the combinational mux is forbidden — derive the runt

Consider `clk_out = sel ? clk_b : clk_a`. Suppose `clk_a` is high, `clk_b` is low and an asynchronous `sel` changes from 0 to 1. The mux switches to the low input before `clk_a` falls. Ignoring propagation delay, the output high pulse lasts from the **rising edge of `clk_a` to the change in `sel`**. With a 50% duty cycle, that interval can be as short as zero or as long as half a period.

![With clock A high and clock B low, changing sel truncates the high pulse at the output.](../figures/illustrations/clock-runt.svg)

If the high pulse is too short, only some flops may register it (§1). If `clk_b` rises immediately afterward, the low interval may also violate the minimum pulse width. A receiving flop could then see two rising edges much closer together than the timing analysis assumed. Logic_Building_Blocks §2.3 examines the same transition at the mux.

**Finish the outgoing high pulse before changing sources.** Disable A while A is low. With A disconnected, wait for B’s own low phase before enabling B. The two raw clocks may have unrelated phases. Their low phases never need to overlap.

### 6.2 A glitch-free mux disables each branch on its own clock

The circuit uses three steps.

1. **Gate, don't select.** Replace the mux with two ANDs and an OR: `clk_out = (clk_a & en_a) | (clk_b & en_b)`. Switching now means turning one enable off and the other on — and if an enable only ever *changes while its own clock is low*, that AND's output cannot chop a high phase (it is already low), so no runt originates there.
2. **Time the decision on each branch.** In §6.3 a rising edge samples the request and a falling edge transfers that decision to the gate enable. The first stage has only the high phase, less path and timing margins, to settle. Check the available settling time against the required reliability using the [synchronizer model](06_Async_Design_and_CDC.md).
3. **Wait for the old branch to turn off.** The B branch can sample permission only after `en_a` falls. Hold `sel` steady until the handoff completes. If the request reverses while both branches are off, each first stage could sample permission before the other enable rises.

The emergent behaviour is a **break-before-make** handoff with a deliberate **dead time**:

```text
en_a=1, en_b=0   →  clk_out = clk_a     (running on A)
en_a=0, en_b=0   →  clk_out = 0         (DEAD TIME: A released, B not yet armed)
en_a=0, en_b=1   →  clk_out = clk_b     (running on B)
```

The output stays low during the gap. A register with stable asynchronous controls keeps its value. A counter driven by this clock stops counting, so measure elapsed time with an independent clock when the gap matters. Check minimum pulse width and spacing at the receiving registers.

### 6.3 The glitch-free mux as RTL

The OR gate combines the two gated branches. Trace a switch from A to B. The rising edge of A samples `sel=1` into the branch logic, so `s1a` becomes zero. The falling edge clears `en_a`. A subsequent rising edge of B can set `s1b`, and the next falling edge sets `en_b`. The following B rising edge reaches the output.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    SEL["sel<br/>async"]
    S1A["FF1<br/>clk_a rise"] --> ENA["FF2 negedge<br/>en_a"]
    S1B["FF1<br/>clk_b rise"] --> ENB["FF2 negedge<br/>en_b"]
    SEL -->|"sel = 0"| S1A
    SEL -->|"sel = 1"| S1B
    ENB -->|"~en_b arms A"| S1A
    ENA -->|"~en_a arms B"| S1B
    CLKA["clk_a"] --> AA["and"]
    ENA --> AA
    CLKB["clk_b"] --> AB["and"]
    ENB --> AB
    AA --> OG["or"]
    AB --> OG
    OG --> OUT["clk_out"]
```

Reset selects A, so A must be available at startup. An asynchronous reset during a handoff can change the enables mid-pulse. Keep consumers in reset during that change and check reset release timing in both domains. For implementation, use a characterized clock mux when available and follow its switching protocol.

```systemverilog
// glitch-free 2-input clock mux (Cummings-style enable synchronizers)
module glitchfree_mux2 (
    input  logic clk_a,
    input  logic clk_b,
    input  logic rst_n,
    input  logic sel,          // 0 -> clk_a, 1 -> clk_b  (asynchronous)
    output logic clk_out
);
    logic s1a, en_a;           // branch-A enable: 2-flop synchronizer
    logic s1b, en_b;           // branch-B enable: 2-flop synchronizer

    // Branch A -- default-selected at reset; arms only while B is fully off
    always_ff @(posedge clk_a or negedge rst_n)
        if (!rst_n) s1a <= 1'b1;
        else        s1a <= ~sel & ~en_b;
    always_ff @(negedge clk_a or negedge rst_n)   // retime into clk_a-low phase
        if (!rst_n) en_a <= 1'b1;
        else        en_a <= s1a;

    // Branch B -- off at reset; arms only while A is fully off
    always_ff @(posedge clk_b or negedge rst_n)
        if (!rst_n) s1b <= 1'b0;
        else        s1b <= sel & ~en_a;
    always_ff @(negedge clk_b or negedge rst_n)   // retime into clk_b-low phase
        if (!rst_n) en_b <= 1'b0;
        else        en_b <= s1b;

    // gate-then-OR: each enable moves only while its clock is low -> no runt
    assign clk_out = (clk_a & en_a) | (clk_b & en_b);
endmodule
```

---

## 7. The cost of safety: latency, dead time, and the stopped-clock trap

The glitch-free mux buys safety with three real costs, and a senior engineer is expected to know all three.

**1. Count the actual edges.** Let $w_a$ be the wait from the request to the A rising edge that samples it, $H_a$ the high time of A, and $w_b$ the wait from disabling A to the B rising edge that recognizes permission. In the ideal RTL trace the time to the first output rising edge from B is

$$
t_{switch} = w_a + H_a + w_b + T_b.
$$

The final $T_b$ includes the falling edge that enables B and the next rising edge. This expression already includes the gap. For $w_a=2$ ns, $H_a=5$ ns, $w_b=3$ ns and $T_b=20$ ns the result is **30 ns**. Real propagation delays and an ambiguous first sample can lengthen the handoff. Wait for completion before changing the request again.

**2. Both clocks must actually be running.** This is the sharp edge. The handshake advances only on edges of the clocks it synchronises to. If the outgoing clock has **stopped**, `en_a` can never be clocked low; the cross-gate then holds `en_b` off forever; **the output freezes and the mux deadlocks.** So the mux carries a hard precondition — *switch only away from a clock that is still toggling, and only toward a clock that is already toggling.* Its corollaries:

- To power down a clock source, **switch away first, confirm the switch, then stop it** — never stop the clock you are standing on.
- At reset the default-selected clock (set by the enables' reset values) must be one **guaranteed live at reset** — a crystal or always-on ring oscillator, not a PLL output that needs microseconds to lock.
- A watchdog on an independent clock can report a missing source. Forcing an enable low while its clock is high can shorten the last pulse. Use the clock cell’s specified failover sequence or isolate and reset the consumers before recovery.

**3. The dead time is a functional gap.** For a few cycles the domain receives *no* clock. Anything that must not miss cycles (a free-running counter, a real-time timestamp) has to tolerate the pause or be handled outside the switch.

These three costs shape how real SoCs sequence a frequency change such as DVFS. Because you cannot switch onto a not-yet-locked PLL and cannot sit in dead time indefinitely, the pattern is **park on a safe always-on clock, retune the PLL, then switch back:**

```text
 fast PLL ─┐
 slow PLL ─┼─►  glitch-free MUX  ─►  clk_cpu
 ring osc ─┘          ▲
                 power-mgmt controller (sel)
```

Switching fast→slow: (1) glitch-free-switch the CPU onto the ring oscillator (a safe intermediate, always running); (2) with the fast PLL now idle, reprogram and relock it to the new frequency; (3) glitch-free-switch back. The voltage/frequency ordering is fixed by which combination is *safe to occupy*: raising speed, raise **voltage first** then frequency; lowering speed, drop **frequency first** then voltage — because $V_{low}+f_{high}$ is a setup-violating corner and the transition must never pass through it. (DVFS control policy and the $V$–$f$ operating points live in [Power Reduction Techniques](../02_Power_and_Low_Power/04_Power_Reduction_Techniques.md).)

---

## 8. Clock gating: turning a clock off under the same discipline

Gating a clock off to save power — dynamic power $\propto \alpha C V^2 f$, and gating drives the activity factor $\alpha\to 0$ for the idle flops *and their local clock tree* — is the muxing problem reduced to one input: change what drives the clock net **only while the clock is low.**

The naive version, `gated = clk & en`, has the identical §6.1 disease. If `en` (out of some flop) changes while `clk` is **high**, the AND chops the high phase into a runt. The fix is the synchronizer idea, made cheaper because `en` already lives in this clock's domain: latch `en` in a **level-sensitive latch that is transparent while `clk` is low** (a negative-level latch), then AND the *latched* enable with the clock. Because the latch is opaque during the high phase, `en` cannot move the AND's output mid-pulse; any enable change is absorbed while the clock is low and only takes effect at the next low→high edge. This latch-plus-AND is the **integrated clock-gating (ICG) cell** — one characterised standard cell, not something to assemble from RTL.

**The behavioral model vs the real cell — the distinction to hold.** The RTL below is a *model* of what the ICG does (a negative-level latch feeding an AND), fine for simulation and for *understanding* the enable timing. The *implementation* is an **explicit instantiation of the vendor ICG cell**, never inferred glue — because only the library cell is characterised for the clock-gating check and laid out to balance the clock arc.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    EN["en"] --> LAT["level latch<br/>transparent while clk low"]
    TE["test_en"] --> LAT
    CLK["clk"] --> LAT
    LAT -->|"en_latched"| AG["and"]
    CLK --> AG
    AG --> GCLK["gclk"]
```

```systemverilog
// Behavioral MODEL of an ICG cell. In production you INSTANTIATE the
// characterised library cell instead, e.g.:
//   CKLNQD4 u_icg (.CP(clk), .E(en), .TE(test_en), .Q(gclk));
module icg (
    input  logic clk,
    input  logic en,          // enable, from this clock's own domain
    input  logic test_en,     // scan/test-mode force-on
    output logic gclk
);
    logic en_latched;
    // negative-level latch: transparent while clk == 0, opaque while clk == 1
    always_latch
        if (!clk) en_latched = en | test_en;
    assign gclk = clk & en_latched;   // enable can only move while clk is low
endmodule
```

Instantiating it on a register bank — `gclk` is a **gated clock** (a structural clock node, not ordinary logic), so the ICG, not this `always_ff`, is what CTS balances and STA checks:

```systemverilog
module gated_reg #(parameter int W = 8) (
    input  logic         clk,
    input  logic         rst_n,
    input  logic         en,
    input  logic [W-1:0] d,
    output logic [W-1:0] q
);
    logic gclk;
    icg u_icg (.clk(clk), .en(en), .test_en(1'b0), .gclk(gclk));
    always_ff @(posedge gclk or negedge rst_n)   // gated clock (structural)
        if (!rst_n) q <= '0;
        else        q <= d;               // captured only on enabled cycles
endmodule
```

(Verified with `iverilog -g2012`: an `en` change mid-high-phase yields only clean, full `gclk` pulses — no runt.)

**Why the ICG cell rather than ad-hoc gating** — the trade-off in three parts:

- The ICG supplies **clock-gating timing checks**. For the low-transparent latch shown here, the rising edge closes the latch. Use the actual library setup and hold arcs for the selected cell. See [Clock gating in the tree](../05_Backend_Physical_Design/05_Clock_Tree_Synthesis.md) §5.
- The ICG's latch is laid out to **balance the clock arc** through it and keep insertion delay predictable; ad-hoc gates inject uncharacterised skew into the tree.
- One cell drives a whole bank of flops, so the enable is generated once and the runt-free guarantee is *structural* rather than reproved per instance.

**Gating vs division — match the lever to the need** (they are not interchangeable):

| Need | Lever | Why |
|---|---|---|
| Stop clock switching in an idle block | **Gate** (ICG) | The tree downstream of the gate stops. The upstream clock still runs. |
| Run a block continuously at a lower frequency | **Divide** | The downstream tree receives a regular slower clock. Constrain its period and waveform. |
| DVFS frequency step | **Divide / switch** (§7) | changes $f$, not just activity |
| Skip work on invalid-data cycles | **Gate** | the enable is a per-cycle data-valid condition |

The clean division of labour: **gating removes cycles (activity $\alpha$); division and muxing change the rate ($f$).** Power *policy* — where enables come from, retention, isolating gated or powered-off domains — is developed in [Power Reduction Techniques](../02_Power_and_Low_Power/04_Power_Reduction_Techniques.md); the point here is only that the ICG cell obeys the same "switch while low" law as everything else on this page. (A related hazard: a clock-mux input from a *powered-off* domain floats and can inject exactly the spurious edges of §1, so such inputs are clamped by isolation cells fed from the always-on supply — a power-intent detail deferred to that same page.)

---

## Estimates and design rules

| Quantity | Value | Why / where |
|---|---|---|
| Divide-by-2 duty | 50% nominal | Check rising and falling delay through the flop and clock tree (§2) |
| Even divide-by-2N duty | 50% nominal | high $N$, low $N$ — symmetric (§2) |
| Odd divide-by-N, single-edge duty | $\lfloor N/2\rfloor / N$ (5→40%, 3→33%) | can't halve an odd period count (§4) |
| Odd divide-by-N, 50% duty | pos+neg-edge dividers OR-ed, offset $T/2$ | costs 2× flops + a negedge domain (§4) |
| Fractional divider period jitter | $J_{pp}=T$, $J_{\mathrm{rms}}=T\sqrt{p(1-p)}$ | Long-period fraction $0<p<1$ (§5) |
| Divide-by-1.5 jitter | $J_{pp}=T=67\%$ of period | why low fractional ratios need a PLL (§5) |
| PLL-generated clock jitter | Check the specified metric and integration band | Verify against the receiving circuit’s budget (§5) |
| Glitch-free mux switch latency | $w_a + H_a + w_b + T_b$ | From request to first B rising edge in the ideal §7 trace |
| Glitch-free mux dead time | Both enables are low | Included in the handoff latency (§6–§7) |
| Stopped-clock rule | never switch *off of* a stopped clock | handshake needs edges → deadlock (§7) |
| Minimum pulse width | Library limits on high and low time | Check both at each clock pin (§1) |
| ICG enable timing | Check setup and hold at the latch closing edge | See §8 and [Clock gating in the tree](../05_Backend_Physical_Design/05_Clock_Tree_Synthesis.md) §5 |
| DVFS $V$–$f$ ordering | up: $V$ then $f$; down: $f$ then $V$ | never occupy the $V_{low}+f_{high}$ setup-violating corner (§7) |

---

## Design check

The select can cut off one pulse or start another midway. Draw the last old edge and first new edge, then check the switching protocol when one source stops.

**Read next**

- [PLL DLL and Clock Distribution](05_PLL_DLL_and_Clock_Distribution.md) (how clean clocks are *generated* and *distributed* — the PLL alternative to dividers)
- [Async Design and CDC](06_Async_Design_and_CDC.md) (metastability and the two-FF synchronizer this page reuses)
- [STA](../06_Signoff/01_STA.md) (`create_generated_clock`, min-pulse-width and clock-gating checks that sign off everything here)

## Cross-references

- **Down the stack (what this is built from):** [Logic Building Blocks](../00_Fundamentals/02_Logic_Building_Blocks.md) — the flip-flop and its setup/hold/clk-to-Q (§4.2), metastability (§4.4), *why a combinational clock mux glitches* (§2.3), and the combinational hazards (§8) that §1 turns into the enemy; [CMOS Fundamentals](../00_Fundamentals/01_CMOS_Fundamentals.md) — the buffer as a band-limited element that may filter *or* pass a runt (§1).
- **Up / adjacent (what completes or consumes this):** [PLL DLL and Clock Distribution](05_PLL_DLL_and_Clock_Distribution.md) — where clean clocks are *generated* (the PLL alternative to the dividers of §5) and *distributed*; [Async Design and CDC](06_Async_Design_and_CDC.md) — metastability and the two-FF synchronizer the glitch-free mux reuses (§6); [Power Reduction Techniques](../02_Power_and_Low_Power/04_Power_Reduction_Techniques.md) — clock-gating *policy*, DVFS operating points, and isolation of off domains (§7–§8).
- **Signoff:** [STA](../06_Signoff/01_STA.md) — `create_generated_clock` for every divider (§3 and [Generated clocks](../04_Synthesis/02_Constraints_SDC.md) §2.1), min-pulse-width checks (§1), and clock-gating checks on the ICG enable (§8 and [Clock gating in the tree](../05_Backend_Physical_Design/05_Clock_Tree_Synthesis.md) §5).

---

## References

1. Cummings, C.E., "Clock Domain Crossing (CDC) Design & Verification Techniques Using SystemVerilog," SNUG, 2008. The glitch-free clock multiplexer and the two-flop enable synchronizer of §6.
2. Weste, N. and Harris, D., *CMOS VLSI Design: A Circuits and Systems Perspective*, 4th ed., Addison-Wesley, 2011. Clock generation, dividers, gating, and minimum pulse width.
3. Rabaey, J.M., Chandrakasan, A., and Nikolić, B., *Digital Integrated Circuits*, 2nd ed., Prentice Hall, 2003. The master–slave flip-flop, timing, and clocking discipline behind §1.
4. Synopsys, *PrimeTime / SDC Reference* — `create_generated_clock`, `set_min_pulse_width`, and clock-gating checks used in §3, §1, and §8.

---

← [Simulation scheduling and process communication](03_Procedural_Processes_and_IPC.md) · [All chapters](../reference/Contents.md) · [Clock generation and distribution](05_PLL_DLL_and_Clock_Distribution.md) →
