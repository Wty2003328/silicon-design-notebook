# Lint, CDC, and RDC Signoff — Proving Structural Bug Classes Absent Without Simulation

[Home](../README.md) · [All chapters](../reference/Contents.md) · [RTL and verification](00_Index.md) · [Glossary](../reference/Glossary.md)

**A crossing report recognizes two synchronizer flops. What failure could remain?**

> **Prerequisites** · [RTL Design Methodology](01_RTL_Design_Methodology.md) (RTL-as-a-contract, the inferred-latch derivation), [Async Design and CDC](06_Async_Design_and_CDC.md) (the metastability / MTBF / synchronizer *physics* this page proves you applied).

---

## 0. The design problem

Dynamic verification is a **search**: a test finds a bug only if the stimulus happens to drive the input that exposes it, and only if the simulator's semantics even *model* the failure. Two whole categories of hardware bug slip through both filters at once:

- **Failures whose physics simulation does not model.** A missing two-flop synchronizer on one of 400 clock crossings passes *every* RTL test, because RTL simulation treats an asynchronous crossing as a zero-delay clean wire — metastability simply does not exist in the model. The design then fails intermittently in silicon, on a mean-time-between-failures measured in hours-to-years. There is no stimulus that reproduces it in the testbench.
- **Structural defects no test happens to exercise.** An inferred latch that holds only on an un-assigned code path, a bus bit that is silently truncated, a net with two drivers — these are legal, compilable RTL. Simulation catches them only if a test drives the exact combination that reveals them, which coverage almost never guarantees.

**Static signoff** attacks both by abandoning stimulus entirely. It analyzes the *structure* of the RTL — the elaborated graph, the clocks, the reset domains — and **proves a property over all inputs and all paths at once**: lint proves the RTL falls inside the safe synthesizable subset, CDC proves every clock crossing is correctly synchronized, RDC proves every reset crossing is safe. Because these classes are un-searchable, static proof is not a cheaper alternative to simulation — for these bugs it is the *only sound* method, and it is a hard gate to tape-out. This page is the theory of why that is true and the methodology for discharging it; the underlying metastability physics lives in [Async Design and CDC](06_Async_Design_and_CDC.md) and is not re-derived here.

---

## 1. The theory: proof over all inputs vs search with tests

The organizing idea of the whole page is one distinction from verification theory.

**Simulation can only refute, never prove.** Let $P$ = "no defect of class $C$ exists in this RTL." A simulation run drives a stimulus set $S$ and observes outputs; a pass means only "$P$ was not refuted on $S$" — absence of evidence, not evidence of absence. It proves $P$ only if $S$ is exhaustive, which is astronomically infeasible. Coverage is the fraction $|S|/|S_{\text{total}}|$ sampled, and undetected bugs of class $C$ live precisely in the unsampled remainder. This is Dijkstra's dictum made operational: *testing shows the presence of bugs, never their absence.*

**Static analysis proves over the structure without stimulus.** It computes an over-approximation of *all* reachable behaviors directly from the elaborated netlist graph and checks $P$ against all of them simultaneously, returning "proved" or a counterexample structure. No stimulus, no coverage question — the quantifier is $\forall$ inputs by construction.

Judge an analysis against a defined defect class and a specific model of the design.

- A **false negative** is a real defect the tool misses. A **sound** defect analysis reports every defect in scope.
- A **false positive** is a safe structure the tool flags. A **complete** defect analysis reports only genuine defects.

For a finite-state design, exact analysis can be too expensive because the number of states grows rapidly with the number of flops. A conservative check may keep infeasible paths and raise false alarms. Before relying on a clean result, confirm that clocks, resets, constraints and black-box models cover the intended design. Review each proposed waiver against the actual crossing (§6).

**What can a simulation miss?** In silicon, an input transition near a receiving clock edge can leave a flop’s internal nodes near an unstable voltage ([Async Design and CDC](06_Async_Design_and_CDC.md) §2). An ordinary digital RTL model does not reproduce the analog resolution time. A test can expose a dropped pulse or protocol error, but passing tests cannot establish the synchronizer’s reliability. Check the crossing structure, the transfer protocol and the time available for resolution.

### 1.1 Lint vs CDC vs RDC vs STA — four static gates, four different questions

Before the details, the whole page in one table. All four run without stimulus; each proves a *different* property in a *different* dimension. STA — the one people confuse with CDC — is listed for contrast.

| Static gate | Proves, over all inputs, with no stimulus | Dimension it works in |
|---|---|---|
| **Lint** | RTL stays in the safe synthesizable subset: no inferred latch, no silent truncation, single-driver nets, complete sensitivity | source structure |
| **CDC** | every *asynchronous clock* crossing ends in a recognized synchronizer, with a correct multi-bit protocol | clock |
| **RDC** | every *asynchronous reset* crossing is protected (reset the destination, sequence, or isolate) | reset |
| **STA** (contrast, not this page) | every *synchronous* path meets setup/hold margin; asynchronous crossings are *cut* as false paths | timing margin |

The load-bearing contrast: **STA and CDC are opposites that partition the design.** STA proves margin on the synchronous paths it keeps; CDC proves safety on the asynchronous paths STA discards as false paths. Every path is either STA's job or CDC's — a crossing dropped by *both* is the classic bug that appears only in silicon.

---

## 2. Lint — proving a class of RTL defects absent at the source

**Lint is static structural analysis of the RTL source: it needs no stimulus, no clock, and no testbench.** It reads the elaborated code and proves — for all inputs at once — that each module stays inside the safe *synthesizable subset*, the constructs that map to the hardware you meant. Every category below is one such structural property, decidable from the code alone.

The RTL-to-hardware mapping is many-to-one and lossy: the *same* legal SystemVerilog can synthesize to a flop, a latch, or a wire depending on subtle completeness properties of the code ([RTL Design Methodology](01_RTL_Design_Methodology.md)). A whole bug class is therefore "the hardware you inferred is not the hardware you meant," and its defining feature is that each instance is **decidable from the code's structure alone** — you never need to run it. Lint is the static proof that the RTL stays inside the safe synthesizable subset. Read the categories not as a style checklist but as *properties being proved*:

- **Inferred latch** → proves *complete assignment*: every output of a combinational process is assigned on every branch. A latch is inferred exactly when some path leaves a variable unassigned; that is a structural property of the code (the derivation is in [RTL Design Methodology](01_RTL_Design_Methodology.md) §2.1). Simulation misses it because the latch only misbehaves when a test both hits the un-assigned path *and* the stale value differs from the intended one — a conjunction no test is guaranteed to drive.
- **Incomplete sensitivity list / case** → proves *semantic agreement*: the process's read-set equals its sensitivity list, so simulated (event-driven) behavior matches synthesized behavior. A mismatch is a silent sim-vs-silicon divergence, detectable by comparing two sets in the parse tree. (`always_comb`/`always_ff` exist to make this property syntactic.)
- **Width mismatch / truncation** → proves *bit-width consistency* across each assignment. A dropped high bit is a silent functional bug and a purely static property of the expression.
- **Multiple drivers / multiply-driven net** → proves *single-driver* on every net. Two structural drivers build shorted or undefined hardware; it is a fan-in property of the connectivity graph.
- **Unreachable / undriven / floating logic** → proves *reachability and drive*: dead logic wastes area and an undriven net is an $X$ source. Both are reachability queries over the netlist graph.

Every one of these is provable in seconds over the *entire* module, for *all* inputs, at RTL — which is the point. Catching them here is orders of magnitude cheaper than downstream, by the shift-left cost model of §7: an RTL fix is minutes, while the same defect at gate sim, emulation, or bring-up costs $\sim 10^k\times$ more because you must first *hit* it with stimulus and then localize it through layers of transformed netlist.

**Methodology, trimmed to essentials.** Running *all* available rules drowns real defects in noise — that is the false-positive problem of §1 in miniature, so real flows run a **curated ruleset** tuned to the project. The deliverable is **lint-clean with a reviewed waiver list**: every violation either fixed or explicitly waived with justification. "Lint-clean" is part of the RTL hand-off contract ([RTL Design Methodology](01_RTL_Design_Methodology.md)).

### 2.1 Recognizing the four smells — GOOD vs BAD RTL

The categories above are easier to fix than to spot. Each pair below is one intent written two ways. Every BAD module *compiles cleanly* — `iverilog -g2012 -Wall` reports no error and no warning on any of them — so the compiler will never stop you. Only a lint tool flags them, which is the entire reason lint is a separate gate.

**Inferred latch — incomplete `if` in `always_comb`.**

```systemverilog
// BAD: y is unassigned when sel==0, so synthesis infers a level-sensitive latch
module latch_bad (input logic sel, input logic [3:0] a, output logic [3:0] y);
  always_comb begin
    if (sel) y = a;
  end
endmodule
```

```systemverilog
// FIXED: a default assignment makes every path assign y -> pure combinational
module latch_good (input logic sel, input logic [3:0] a, output logic [3:0] y);
  always_comb begin
    y = '0;
    if (sel) y = a;
  end
endmodule
```

Smell: a variable left unassigned on some branch. Fix: a default assignment first (or a full `else` / `default:`).

**Width truncation and signedness mismatch.**

```systemverilog
// BAD: a*b is 16 bits wide; assigning to an 8-bit target silently drops the top 8 bits
module width_bad (input logic [7:0] a, input logic [7:0] b, output logic [7:0] p);
  assign p = a * b;
endmodule
```

```systemverilog
// FIXED: size the target to hold the full product
module width_good (input logic [7:0] a, input logic [7:0] b, output logic [15:0] p);
  assign p = a * b;
endmodule
```

```systemverilog
// BAD: b is unsigned, so a+b evaluates unsigned and the sign of a is lost
module sign_bad (input logic signed [7:0] a, input logic [7:0] b, output logic signed [8:0] y);
  assign y = a + b;
endmodule
```

```systemverilog
// FIXED: extend b into a signed 9-bit value so both operands are signed
module sign_good (input logic signed [7:0] a, input logic [7:0] b, output logic signed [8:0] y);
  assign y = a + signed'({1'b0, b});
endmodule
```

Smell: operand widths or signedness that disagree with the target. Fix: size the target and make signedness explicit.

**Multiply-driven net.**

```systemverilog
// BAD: two continuous drivers on y -> contention; the net resolves to x
module mdn_bad (input logic a, input logic b, output wire y);
  assign y = a;
  assign y = b;
endmodule
```

```systemverilog
// FIXED: exactly one driver chooses the value
module mdn_good (input logic a, input logic b, input logic sel, output logic y);
  assign y = sel ? a : b;
endmodule
```

Smell: a net with two structural drivers (two `assign`s, or two `always` blocks writing it). Fix: collapse to a single driver.

**Incomplete sensitivity list — `@(a)` vs `always_comb`.**

```systemverilog
// BAD: b is read but missing from the list -> sim ignores b's changes; synth still ANDs it
module sens_bad (input logic a, input logic b, output logic y);
  always @(a) begin
    y = a & b;
  end
endmodule
```

```systemverilog
// FIXED: always_comb infers sensitivity over the whole read-set (sim matches synth)
module sens_good (input logic a, input logic b, output logic y);
  always_comb y = a & b;
endmodule
```

Smell: a hand-written `@(...)` that omits a signal the block reads, so simulation and synthesis disagree. Fix: `always_comb` (or `@*`).

Compile status: all ten modules build with `iverilog -g2012` (exit 0); the five BAD modules stay error- and warning-free even under `-Wall`, so lint — not the compiler — is what catches every one.

---

## 3. CDC static verification — proving every crossing safe over all inputs

**CDC verification proves that every asynchronous clock crossing is correctly synchronized** — a structural-plus-functional property, established over all inputs with no stimulus. It is not timing analysis. **Contrast with STA:** static timing analysis proves synchronous paths meet setup/hold and deliberately *excludes* asynchronous crossings by cutting them as false paths, so STA is silent on exactly the paths CDC exists to check. STA asks *does this synchronous path meet timing?*; CDC asks *is this asynchronous path synchronized at all?* One proves margin on the paths you keep; the other proves safety on the paths timing discards.

Clock-domain crossings are the paradigm case of §1's un-searchable bug. The proof obligation decomposes into four steps of increasing difficulty; each is something simulation *cannot* deliver.

### 3.1 Find EVERY crossing — the enumeration-completeness problem

You cannot prove crossings safe if you cannot enumerate them, and a *missed* crossing is a false negative that tapes out. A CDC exists wherever a signal launched by clock $A$ is captured by clock $B$ with $A,B$ asynchronous. To enumerate them soundly the tool must (a) know the clock of *every* flop, and (b) trace the structural fan-in/fan-out graph to find every launch→capture pair. Requirement (a) is why CDC needs a **clock-domain specification** — clock definitions, which clock groups are asynchronous vs synchronous, false paths, and quasi-static signals. That specification is the correctness contract (§5): miss a generated-clock definition and the tool either misses real crossings or floods you with phantom ones. Enumeration is where "static is expensive to set up" comes from, and it is unavoidable.

### 3.2 Prove each crossing is synchronized — structural CDC

Given the crossing set, structural CDC proves each single-bit control crossing terminates in a **recognized synchronizer** — canonically a 2-FF (two destination-clock flops back-to-back) with **no combinational logic between the two flops**. The adjacency requirement is not stylistic: the first flop's output may be metastable, and it needs a *full* destination clock period to resolve before the second flop samples it; logic in between steals that resolution time and can fan a still-settling value into a reconvergent glitch. This is a pure topology match on the graph, quantified over all paths, with no stimulus — exactly the property simulation cannot establish (§1). The **#1 structural CDC bug** is precisely combinational logic sitting between the synchronizer flops.

### 3.3 The harder properties — reconvergence, gray-coding, protocol stability

Synchronizers present is necessary, not sufficient. Correctness needs *functional* properties that structural topology alone does not capture.

**Reconvergence.** Suppose the source changes a two-bit bus from `01` to `10`. If the receiving synchronizer for the high bit updates first, the decoder sees `11` for one cycle. If the low bit updates first, it sees `00`. Neither value was sent. For an $n$-bit bus, model each bit as arriving with a relative delay $\Delta_i \in \{0,1\}$ cycles. When all bits change, allowing every choice of old or new gives an upper bound of $2^n$ combinations.

$$
\text{observed}(k) \;=\; \{\, b_i^{\text{old}} \text{ or } b_i^{\text{new}} : i = 1..n \,\}, \qquad \left|\text{reachable}\right| \le 2^{n}
$$

A decoder may therefore select the wrong output for an entire cycle even if every synchronizer produces a stable logic level. The following implication fails.

$$
\bigwedge_{i} \big(\text{bit } i \text{ correctly synchronized}\big) \;\not\Rightarrow\; \big(\text{bus correctly synchronized}\big)
$$

The missing property is **word coherence**. Synchronizing each bit separately does not ensure that all $n$ bits refer to the same source word. For arbitrary data, a handshake holds the bus stable while a synchronized `req` tells the receiver when to sample it. Constrain the data path to settle before capture, and keep the word stable until acknowledgment. The data wires cross domains too. Only the control signal uses the request synchronizer.

**Gray-coded counters.** For an asynchronous FIFO pointer, prove that consecutive source increments change only one encoded bit. Also constrain skew so transitions from different increments cannot overlap at the destination synchronizers. A sample during one transition can then resolve to either adjacent code. A slower receiver can skip intermediate counts. See [Async Design and CDC](06_Async_Design_and_CDC.md) §5 for the derivation.

**Data stability / handshake correctness.** For MCP and handshake crossings, correctness is a *temporal* property: the source must hold the data word stable from the moment `req` launches until the destination has captured it. "Data stable while the control bit crosses, on all inputs" is exactly the kind of $\forall$-time property that needs assertions plus formal to discharge — simulation can check that *one* trace obeyed the protocol but cannot prove *all* traces do ([Assertions and Coverage](09_Assertions_and_Coverage.md), [Formal Verification](12_Formal_Verification.md) §6).

### 3.4 Structural CDC vs metastability-injection simulation — the real dynamic complement

RTL simulation is zero-delay and models a crossing as a clean wire, so it *always passes* a missing synchronizer — stated once, sharply, because it is the whole reason this page exists. The nearest dynamic technique is **metastability-injection simulation** (CDC-aware sim): the flow instruments synchronizer outputs to randomly inject a one-cycle delay or an $X$, *emulating* a possible metastable resolution, then runs the functional testbench to see whether the design still behaves.

The two are complementary, and the trade is the soundness/coverage axis of §1:

- **Structural/formal CDC** proves, over *all* crossings and inputs, that each is synchronized and each protocol is correct. It is sound; it cannot validate that surrounding functional logic actually *tolerates* the legal $\pm1$-cycle skew.
- **Metastability-injection sim** validates exactly that functional tolerance — does my handshake FSM really survive the delayed `req`? — but it inherits simulation's coverage limit: it only injects on paths the tests drive and only the random corner it picks, so it is a *search* again, sound only for what it covers. It can neither enumerate missing crossings nor prove the general case.

So real flows use structural/formal CDC to *prove the property* and injection sim to *stress the functional fallout* on covered scenarios — not one or the other.

### 3.5 Structural vs formal CDC — over-approximation and false positives

Within static analysis the soundness/completeness trade of §1 reappears. **Structural CDC** is fast and sound-for-topology but over-approximates functional intent: it does not know that two enables are mutually exclusive, or that a config bit is quasi-static, so it flags reconvergence that can never actually occur — false positives that become waiver load (§6). **Formal CDC** model-checks the functional properties (stability, protocol, gray-ness) precisely, discharging many of those false positives at the cost of setup and convergence effort ([Formal Verification](12_Formal_Verification.md) §6). The choice between them *is* a completeness-for-effort trade: pay formal's setup to shrink $F$, or pay the waiver review instead.

The signoff deliverable is a report classifying every crossing as *synchronized / waived / violation*, and the gate is **zero unwaived violations**.

---

## 4. RDC — the same proof obligation, in the reset dimension

**Plain definition: a reset-domain crossing (RDC) is a path where a flop controlled by one asynchronous reset feeds a flop controlled by a different, independently-asserted reset.** It is CDC's twin in another dimension — **CDC's asynchronous edge is a clock edge; RDC's is a reset assertion** — and everything below is that analogy made precise.

Reset-domain crossing (RDC) is CDC's structural twin, and the insight is that **an asynchronous reset assertion is itself an asynchronous edge**. When reset $A$ asserts, every flop it resets drives its output low *mid-cycle*, asynchronously to any running clock. If a flop reset by $A$ feeds a flop that is *not* currently in reset, the destination samples an asynchronous transition and can go metastable — the exact CDC failure mode, but launched by a *reset event* rather than a clock edge.

The reason RDC is a *separate* signoff, invisible to CDC, is sharp: the two flops may share the *same clock*, so CDC sees no clock crossing at all. The crossing lives in the **reset** dimension, not the clock dimension.

**Why it is newly important.** A classic chip had one global reset — no reset domains, no RDC problem. Modern SoCs have many *independently asserted* resets: power-gated blocks that reset on power-up ([UPF/CPF Power Intent](../02_Power_and_Low_Power/05_UPF_and_CPF_Power_Intent.md)), partial/warm resets, per-cluster resets, and functional-safety islands that must reset without disturbing neighbors. Reset-domain crossings proliferate exactly as clock domains did, so RDC has become its own tape-out gate in low-power SoCs.

The proof obligation has the *same shape* as CDC: a **reset-domain specification** declares which resets are independent; the tool enumerates every source-reset → destination-different-reset pair over the graph; and it proves each is protected — reset the destination too, sequence the resets so both are in reset together, or insert an isolation cell / reset-aware synchronizer. Same soundness argument, same constraint contract (§5), same waiver structure (§6). The reset-synchronizer physics is in [Async Design and CDC](06_Async_Design_and_CDC.md) §9.

---

## 5. The constraint specification as the correctness contract

Static CDC/RDC proves "every crossing is synchronized" only **relative to** the clocks, domains, and exceptions you declared. The constraint file — clock definitions, asynchronous groups, false paths, quasi-static/pin constraints, and waivers — *is the specification against which soundness is defined.* Garbage in, and the proof is vacuous. This is not paperwork; it is the theory (§1) meeting reality, and it fails in two dangerous ways:

- **Under-specification** — forget an asynchronous clock, or leave a generated clock undefined, and the tool either misses real crossings (**a false negative injected by the setup itself** — the worst outcome, because signoff then "passes" while blind) or floods you with false crossings that bury the real ones.
- **Over-waiving** — declare a genuinely dynamic crossing "quasi-static" or "false" to silence it, and you have **assumed the bug away**: the proof still reports clean, but it is unsound with respect to the actual silicon. A legitimate quasi-static waiver (e.g., a config bit written once at boot and never toggled during operation) is safe *only if the assumption is truly true* — and the tool trusts you on that.

Every constraint and every waiver is therefore an *assumption you are asserting*, and the tool discharges its proof *on top of* those assumptions — structurally identical to the assume/assert duality in formal verification, where an over-constraint silently hides real bugs ([Formal Verification](12_Formal_Verification.md) §5.2). The consequence for practice: **reviewing the constraint and waiver set is as load-bearing as reviewing the violations**, because that set defines what "proved" even means.

---

## 6. The false-positive / waiver economy — the central operational trade-off

Because signoff tools are sound-but-incomplete by design (§1), they *must* over-report. The dominant cost of static signoff is therefore not tool runtime — it is the **human triage of false positives**, and that cost is also where real bugs escape.

Model a run as producing $V = T + F$ violations, $T$ true and $F$ false, with $F \gg T$ typical — an initial CDC run on a real SoC yields $10^2$–$10^4$ raw violations, most of them false. The gate is *zero unwaived* violations, so every one of the $F$ falses must be dispositioned by a human at review cost $t_w$, a direct engineering cost of roughly $F\,t_w$.

The subtler cost is the safety one. Each disposition carries a misclassification probability that *grows with fatigue* as the list lengthens — call it $p_{\text{miswaive}} = g(F)$, monotonically increasing in $F$. The expected number of *real* bugs waived as if false is then

$$
E[\text{escapes}] \;\approx\; T \cdot p_{\text{miswaive}}(F), \qquad g'(F) > 0
$$

where $T$ = true violations present, $F$ = false-positive count, $g(F)$ = per-item miswaive probability under a length-$F$ waiver list. The conclusion is the important, counterintuitive one: **a noisier tool is not merely slower, it is less safe**, because the false positives camouflage the true ones and drive $g(F)$ up. This is the quantitative justification for paying the §5 setup cost and the §3.5 formal-CDC cost: precise constraints, curated rulesets, and formal discharge of false positives all push $F$ *down*, which cuts engineering time ($F\,t_w$) *and* escaped-bug risk ($T\,g(F)$) at once.

**Waiver hygiene, trimmed to the concept:** each waiver must be justified, reviewed, **scoped narrowly** (a broad waiver silences every future real bug in its scope), version-controlled, and re-validated when the RTL changes. No waiver-file syntax is worth memorizing; the discipline is what matters.

---

## 7. Where static signoff sits in the flow — shift-left and its cost model

Static checks run on RTL, before and alongside simulation, and re-run on every change.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    C["RTL change"] --> L["Lint<br/>(synthesizable subset)"] --> CDC["CDC<br/>(clock crossings)"] --> RDC["RDC<br/>(reset crossings)"] --> OK["Clean:<br/>trusted for sim / synth"]
    OK -.->|any unwaived violation blocks hand-off| C
    classDef s fill:#dbeafe,stroke:#1d4ed8,color:#000
    classDef g fill:#dcfce7,stroke:#15803d,color:#000
    class C,L,CDC,RDC s
    class OK g
```

The placement is dictated by the cost of finding each bug class later. Model the fix cost by stage:

$$
C_k \;=\; C_0 \cdot r^{\,k}, \qquad r \approx 10
$$

Here $C_0$ is the RTL fix cost. Treat $r=10$ as a sensitivity assumption. Counting RTL as stage 0, gate simulation as 1, emulation as 2 and bring-up as 3 gives $10^3 C_0$ at bring-up. Replace that estimate with the actual debugging, rerun and fabrication costs when prioritizing work. For example, a second consumer on a synchronizer’s first stage is visible in the RTL fanout report. Move both consumers to the resolved stage and repeat the crossing check before [gate-level sim](13_Gate_Level_Sim_and_Emulation.md) and [bring-up](../07_Manufacturing_and_Bringup/03_Tapeout_and_Post_Silicon_Bringup.md).

---

## 8. Numbers / facts to memorize

| Fact | Value / why |
|---|---|
| Synchronizer depth | 2 FF typical, 3 FF for high-freq/high-reliability — each added flop multiplies MTBF (physics in [Async](06_Async_Design_and_CDC.md) §2–3) |
| Multi-bit CDC | gray-code, handshake/MCP, or async FIFO — **never** parallel 2-FF (reconvergence) |
| #1 structural CDC bug | combinational logic *between* the two synchronizer flops (steals resolution time) |
| #1 functional CDC bug | reconvergence of independently-synchronized bits ($2^n$ phantom corner states) |
| RDC trigger | independent **reset assertion**, not a clock edge; can occur on the *same* clock |
| Signoff gate | **zero unwaived** lint / CDC / RDC violations |
| Why sim can't sign it off | RTL models a crossing as a zero-delay clean wire; MTBF is years — structurally unsampleable |
| Crossing inventory | Check clock definitions, black boxes and mode assumptions against the integration manifest before trusting the report |
| First CDC run | Group findings by source and destination clock, then investigate shared causes before issuing waivers |
| Cost escalation | Model the reruns and hardware changes needed at each discovery stage |
| Quasi-static waiver | config/mode bit stable during operation → legitimately waivable *iff* it truly never toggles live |

---

## Why a waiver needs a functional argument

A static checker conservatively follows possible paths through muxes. Case analysis removes paths that the active mode excludes. A mode-specific waiver is justified only if the exclusion is enforced throughout that mode.

**Scan-clock review.** A mux selects a test clock during scan. A functional-mode constraint can remove that crossing from analysis only if the select stays in functional mode throughout active traffic. A separate scan-mode analysis checks the test path. A blanket waiver would hide a select glitch that briefly connects the clocks.

## Design check

Trace the first stage’s fanout, reset release and reconvergence of related signals. Recognition of one chain cannot establish bus coherence or event delivery.

**Read next**

- [Assertions and Coverage](09_Assertions_and_Coverage.md) (SVA for CDC protocol checks)
- [Formal Verification](12_Formal_Verification.md) (formal CDC), and dynamic verification ([UVM Methodology](10_UVM_Methodology.md)
- [Gate Level Sim and Emulation](13_Gate_Level_Sim_and_Emulation.md))

## Cross-references

- **Down the stack (the physics and inputs this proof rests on):** [Async Design and CDC](06_Async_Design_and_CDC.md) (metastability, MTBF, and the synchronizer / gray-code / handshake / async-FIFO / reset-synchronizer designs this page proves you applied), [RTL Design Methodology](01_RTL_Design_Methodology.md) (RTL-as-a-contract, the inferred-latch derivation §2.1, the synthesizable subset lint proves).
- **Up the stack (what discharges or consumes a clean signoff):** [Formal Verification](12_Formal_Verification.md) §6 (formal CDC — proves precisely the functional properties structural CDC over-approximates), [Assertions and Coverage](09_Assertions_and_Coverage.md) (SVA for CDC data-stability/protocol checks and metastability-injection assertions), [Verification Planning and Coverage Closure](11_Verification_Planning_and_Coverage_Closure.md) (where these gates sit in the plan), [UVM Methodology](10_UVM_Methodology.md) & [Gate Level Sim and Emulation](13_Gate_Level_Sim_and_Emulation.md) (the dynamic verification this gate precedes; metastability-injection sim).
- **Adjacent:** [UPF/CPF Power Intent](../02_Power_and_Low_Power/05_UPF_and_CPF_Power_Intent.md) (the power/reset domains that create RDCs), [Tapeout and Post Silicon Bringup](../07_Manufacturing_and_Bringup/03_Tapeout_and_Post_Silicon_Bringup.md) (where an escaped metastability bug surfaces — intermittently, at $\sim 10^4\times$ the RTL cost).

---

## References

1. Dijkstra, E.W., *Notes on Structured Programming*, 1970 — "testing shows the presence, not the absence, of bugs" (§1).
2. Cummings, C.E., "Clock Domain Crossing (CDC) Design & Verification Techniques Using SystemVerilog," SNUG, 2008 — gray-code pointers, async FIFO, and MCP handshake (§3.3).
3. Litterick, M., "Pragmatic Simulation-Based Verification of Clock Domain Crossing Signals and Jitter using SystemVerilog Assertions," DVCon, 2006 — metastability-injection simulation (§3.4).
4. Ginosar, R., "Metastability and Synchronizers: A Tutorial," *IEEE Design & Test*, 28(5), 2011 — the MTBF model cross-referenced from [Async Design and CDC](06_Async_Design_and_CDC.md).
5. Rice, H.G., "Classes of Recursively Enumerable Sets and Their Decision Problems," *Trans. AMS*, 1953 — undecidability of nontrivial semantic properties, the reason static analysis trades soundness against completeness (§1).

---

← [Clock-domain crossings](06_Async_Design_and_CDC.md) · [All chapters](../reference/Contents.md) · [Constrained random verification](08_OOP_and_Randomization.md) →
