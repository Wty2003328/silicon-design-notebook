# Hardware Interview Questions — Worked Problems and Snap Answers by Domain

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Interview questions](00_Index.md) · [Glossary](../reference/Glossary.md)

**A link carries 128 bits per cycle at 500 MHz. What is its peak byte rate?**

> Companion to [RTL Coding Questions](08_RTL_Coding_Questions.md) (live coding). This page: the *numeric* problems (timing, power, cache, FIFO (First-In First-Out) math) with full solutions, plus the snap-answer bank per domain. Sources for each derivation are linked per section.

---

## 0. The design problem

Hardware interview rounds often pair a short calculation with a request to explain its assumptions. Work out setup slack, average memory access time (AMAT), power savings or mean time between failures (MTBF) on paper. State which quantities you held fixed and which change could invalidate the result. Then use the short questions to rehearse that explanation.

---

## 1. Static timing

### 1.1 Worked problems

**P1 — max frequency.** FF1 → logic → FF2: $t_{cq}$ = 60 ps, logic = 480 ps, setup $t_{su}$ = 50 ps, clock skew (capture − launch) = +30 ps, jitter margin 20 ps. Max clock?

$$
T_{\min} = t_{cq} + t_{logic} + t_{su} - t_{skew} + t_{jit} = 60+480+50-30+20 = 580\ \text{ps} \Rightarrow f_{\max} \approx 1.72\ \text{GHz}
$$

For a proposed 1.8 GHz mode the period is about 556 ps, **24 ps short**. Compare the setup report with this budget. Identify the largest cell and wire contributions before resizing a gate. Check hold before requesting more capture skew.

**P2 — hold check, same path.** Hold $t_h$ = 40 ps, min $t_{cq}$ = 45 ps, min logic = 25 ps, same +30 ps skew.

$$
t_{cq,\min} + t_{logic,\min} \ge t_h + t_{skew} \;\;?\;\; 45+25 = 70 \ge 40+30 = 70 \;\to\; \text{slack } 0\ \text{ps (marginal!)}
$$

Delaying the capture clock by 30 ps adds 30 ps of setup slack and removes 30 ps of hold slack on this path. Here that leaves **zero hold slack**. Slowing the clock does not move the two edges relative to each other in a same-edge hold check. To increase the margin, add minimum delay on the data path and recheck setup.

**P3 — multicycle.** A 64-bit multiplier takes 1.4 ns; clock is 1 GHz. Declare `set_multicycle_path 2 -setup`; what else must you do and why?

First inspect the multiplier’s launch and capture enables. A new launch every cycle can replace the value before capture. If the data stays valid for two cycles and the intermediate capture is disabled, use `set_multicycle_path 1 -hold` for this same-clock example. Confirm setup at 2 ns and hold at 0 in the [STA report](../06_Signoff/01_STA.md). Check setup including the other path terms against the remaining 0.6 ns.

**P4 — Select a variation model.** Compare a shallow control path and a long datapath at the same corner. Flat OCV applies a fixed derate. AOCV can depend on depth and distance. POCV can propagate characterized variation from Liberty Variation Format tables. Inspect path depth, correlated components and the approved signoff configuration before treating a change in slack as a design improvement.

### 1.2 Snap answers

- **Setup vs hold in one breath:** setup = data must arrive before capture edge (limits $f_{max}$, checked at max delay); hold = data must stay stable after the edge (frequency-independent, checked at min delay; violations are silicon-fatal — can't slow-clock around them).
- **Time borrowing:** latches are level-sensitive → data arriving late simply eats into the transparent window of the next stage; flops can't borrow. Useful-skew is the flop-world equivalent (intentional CTS (Clock Tree Synthesis) skew).
- **CRPR (Clock Reconvergence Pessimism Removal):** launch and capture share clock-tree cells; worst-casing one slow and one fast double-counts variation on the *common* segment — CRPR adds back the common-path pessimism.
- **False path or multicycle?** If a legal sequence can transfer data between related clocks after N cycles, prove the capture protocol before extending setup. Exclude a path only with evidence that the timed relationship does not apply. Check asynchronous transfers separately for CDC correctness.

---

## 2. CDC and metastability

### 2.1 Worked problem — MTBF

A 2 GHz receiver sees 200 million asynchronous transitions per second. Assume $T_0=100$ fs and $\tau=15$ ps. Compare a 350 ps resolution budget with 850 ps after adding a settling stage. Use the [CDC model](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md) §2.

First compute the common factor $T_0 f_{clk} f_{data}=10^{-13}(2\times10^9)(2\times10^8)=4\times10^4\ \mathrm{s}^{-1}$. Then substitute each resolution time.

$$
\begin{aligned}
\text{MTBF} &= \frac{e^{t_r/\tau}}{T_0 f_{clk} f_{data}},\\
\text{350 ps budget} &\colon \frac{e^{350/15}}{4\times10^4}\ \mathrm{s}\approx 3.4\times10^5\ \mathrm{s}\approx 4\ \text{days},\\
\text{850 ps budget} &\colon \frac{e^{850/15}}{4\times10^4}\ \mathrm{s}\approx 1.0\times10^{20}\ \mathrm{s}\approx 3.2\times10^{12}\ \text{years}.
\end{aligned}
$$

The second case assumes a full extra 500 ps of usable settling time. If routing consumes 75 ps of that gain, MTBF falls by $e^{75/15}\approx148$ relative to the ideal estimate. Inspect the placed path, shorten the interstage route or add a stage, and compare the aggregate failure rate across all crossings with the product budget.

### 2.2 Snap answers

- **Why can two synchronizer flops per bit fail on a bus?** During `01` → `10` the destination might see `11` if the high bit arrives first. Hold a data word stable through a request/acknowledge handshake, use an asynchronous FIFO for a stream, or use a skew-constrained Gray code for a unit-step pointer.
- **Convergence/fan-in rule:** two separately-synchronized signals re-converging in logic can be skewed by a cycle → never combine synchronizer outputs combinationally without a qualifier.
- **What does a CDC tool check?** Inspect unsynchronized paths, first-stage fanout, combinational glitches and reconverging controls. Pair the report with a protocol assertion. A recognized synchronizer cannot prove that an event lasts long enough to be sampled.
- Full schemes: [Async Design and CDC](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md); pulse/toggle code in [RTL Coding Questions](08_RTL_Coding_Questions.md) §9.

---

## 3. Power

### 3.1 Worked problems

**P1 — dynamic power.** Block: 2 GHz, $C_{sw}$ = 1.8 nF effective switched cap per cycle at α=1; activity α = 0.12, $V$ = 0.75 V. Dynamic power? Use this result as the first check on a power report from a representative active window.

$$
P = \alpha C V^2 f = 0.12 \times 1.8\,\text{nF} \times 0.5625 \times 2\,\text{GHz} \approx 243\ \text{mW}
$$

**P2 — DVFS (Dynamic Voltage and Frequency Scaling).** Same block can finish the workload at 1.2 GHz. Voltage scales ~linearly with f in this range: V = 0.55 V at 1.2 GHz. Energy ratio per task?

At fixed work and activity, switching energy scales by (0.55/0.75)² ≈ 0.54, a **46% reduction**. Runtime for the same cycle count increases by 2/1.2 ≈ 1.67. Replay the workload at both qualified operating points. Reject the slower point if it misses the deadline. Otherwise integrate total rail power through completion and the remaining idle interval, including transitions and leakage.

**P3 — clock gating.** Clock tree = 30% of block dynamic power; gating achieves 85% idle coverage on a block idle 60% of the time. Saving?

The clock-tree saving is 0.30 × 0.60 × 0.85 = **15.3% of block dynamic power**, assuming the gate controls that entire tree and the percentages refer to the ungated baseline. Count any additional change in flop or data-path activity separately and subtract gating overhead. See [Power Reduction Techniques](../02_Power_and_Low_Power/04_Power_Reduction_Techniques.md). On the 243 mW baseline that is about 37 mW gross. Check that the activity annotation covers the gated branches before claiming the saving.

### 3.2 Snap answers

- **Power gating vs clock gating.** Clock gating suppresses clock edges downstream of the gate. Registers keep their values, leakage continues and changing inputs can still toggle combinational logic. Power gating disconnects the local supply to reduce leakage. Use retention for state that must survive, and isolate outputs while the domain is off.
- **Why isolation cells?** Floating outputs from an off domain drive X/crowbar current into on domains — clamp at the boundary ([UPF/CPF Power Intent](../02_Power_and_Low_Power/05_UPF_and_CPF_Power_Intent.md)).
- **Level shifters:** any signal crossing voltage domains; missing LS = silent timing/functional hazard, caught only by UPF (Unified Power Format)-aware checks.
- **Where does leakage go at low Vt (threshold voltage) / high temp?** Subthreshold leakage ∝ $e^{-V_t/nkT}$ — exponential in both; hence multi-Vt mixing (LVT only on critical paths) as a standard closure move.

---

## 4. CPU architecture and memory hierarchy

### 4.1 Worked problems

**P1 — AMAT.** L1: 4-cycle hit, 95% hit; L2: 14-cycle, 80% (local); memory 120 cycles.

$$
\text{AMAT} = 4 + 0.05 \times (14 + 0.20 \times 120) = 4 + 0.05 \times 38 = 5.9\ \text{cycles}
$$

Replay a memory trace with half the L1 misses and then with half the memory latency. With the other terms fixed, the estimates are 4.95 and 5.3 cycles. The first option leads by 0.35 cycles. If enlarging L1 adds a cycle to every hit, the advantage disappears. Compare total stall cycles and hit timing before selecting the cache.

**P2 — Validate cache indexing.** A 64 KiB, four-way cache with 64 B lines has 256 sets, six offset bits and eight index bits. A 48-bit physical address leaves 34 tag bits. With three state bits per line, the array needs 4.625 KiB before ECC. For 4 KiB pages, two virtual index bits extend past the page offset. Test two aliases of the same physical line. Compare a 16-way organization that fits the page offset with explicit synonym handling. Check hit time and power for each [VIPT design](../01_Architecture_and_PPA/01_CPU_Architecture/05_Virtual_Memory/01_TLB_and_Virtual_Memory.md).

**P3 — Evaluate a predictor change.** Start with CPI = 1, add 0.25 load-use stalls per instruction, and charge three cycles per misprediction on an 18% branch mix. Raising accuracy from 70% to 85% halves the miss rate. CPI falls from 1.412 to 1.331, about **6.1% speedup** at the same frequency. Replay identical branch traces and measure recovery stalls. A larger predictor that lengthens fetch or lowers frequency can erase this gain. See [Branch Prediction Deep Dive](../01_Architecture_and_PPA/01_CPU_Architecture/02_Frontend_and_Prediction/01_Branch_Prediction_Deep_Dive.md).

### 4.2 Snap answers

- **ROB (Reorder Buffer) vs issue queue:** ROB = in-order retirement window (precise exceptions, rename reclaim); IQ = out-of-order wakeup/select window. Sizes decouple: ROB ~300+, IQ ~100− because IQ is CAM (content-addressable-memory)-expensive per entry ([OoO Execution](../01_Architecture_and_PPA/01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md)).
- **Why physical register file rename over ROB-value rename?** Values written once, read from one place; no retirement copy; supports wide machines — cost: free-list management and a level of indirection.
- **MESI (Modified/Exclusive/Shared/Invalid): why is E worth it?** Silent E→M on private write (no bus transaction) — the common single-threaded case writes without coherence traffic ([Cache Microarchitecture](../01_Architecture_and_PPA/01_CPU_Architecture/04_Cache_Hierarchy/01_Cache_Microarchitecture.md), [ACE and CHI](../01_Architecture_and_PPA/01_CPU_Architecture/06_Coherence_and_Consistency/03_ACE_and_CHI.md)).
- **Store-to-load forwarding hazard:** load must check older stores in LSQ (load-store queue; address overlap, partial overlap → stall or replay); memory disambiguation prediction (e.g., store-set) lets loads bypass *predicted-independent* stores with replay on violation.
- **Inclusive vs exclusive LLC (Last-Level Cache):** inclusive = snoop filter for free, wastes capacity (duplicates), back-invalidation pathology; exclusive = max capacity, needs separate snoop filter — the AMD/Intel historical split.

---

## 5. Implementation (synthesis → signoff)

### 5.1 Worked problem — the closure narrative

"Your block misses setup by 80 ps at signoff. Walk the fix ladder, cheapest first."

1. **Validate the check.** Match the mode, endpoint, library and extracted parasitics. Confirm the launch and capture edges with the protocol owner.
2. **Inspect the path.** If a heavily loaded driver dominates, trial a larger cell or buffer and include its effect on the preceding stage.
3. **Check the route.** If a macro forces a detour, compare legal placement or routing alternatives. Re-extract before counting any gain.
4. **Inspect adjacent stages.** Move logic across the register only if the neighboring stage can absorb it. Verify equivalence and reset behavior.
5. **Escalate a latency change.** If another stage is needed, obtain agreement on latency and update alignment, flow control and the verification model.

Naming the *verification cost* of each rung is what separates senior answers ([Synthesis and Optimization](../04_Synthesis/01_Synthesis_and_Optimization.md), [Physical Design](../05_Backend_Physical_Design/01_Physical_Design.md)).

### 5.2 Snap answers

- **Why does the tool report 0 violations at synthesis and hundreds at PnR (Place-and-Route)?** Synthesis timed with wireload/virtual route; PnR has real RC (resistance-capacitance) + congestion detours + CTS skew + SI (signal integrity). Synthesis numbers are a *promissory note*.
- **Scan insertion's timing cost:** mux in front of every D pin (one mux delay on all reg-reg paths) + hold fixing on scan chains; ~2–5% area ([DFT and ATPG](../06_Signoff/02_DFT_and_ATPG.md)).
- **LEC (Logic Equivalence Checking) vs simulation:** equivalence checking proves netlist ≡ RTL for all inputs (combinational induction over mapped state points) — no vectors; required after every netlist surgery (scan, CTS buffers, ECO (Engineering Change Order)) ([Formal Verification](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md)).
- **Antenna violation in one line:** charge collected on long metal during etch discharges through thin gate oxide — fixed by layer-hopping or antenna diodes; purely a manufacturing-flow effect, invisible in RTL.

---

## 6. Verification

### 6.1 Snap answers

- **Directed vs constrained-random economics:** directed = linear effort per scenario, CR = front-loaded env cost then coverage-per-cycle compounding; the crossover argument is *the* verification-strategy interview ([Verification Planning and Coverage Closure](../03_Frontend_RTL_and_Verification/11_Verification_Planning_and_Coverage_Closure.md), [UVM Methodology](../03_Frontend_RTL_and_Verification/10_UVM_Methodology.md)).
- **When formal over simulation:** control-dominated, bounded-state, completeness-critical: arbiters (starvation), FIFOs (no overflow), CDC structure, register access policies, security/lockstep — exhaustive where sim samples ([Formal Verification](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md)).
- **Coverage closure ≠ done:** code+functional coverage at 100% with a wrong/missing covergroup still ships bugs; review coverage *model* against spec, not just the percentage.
- **"Your test passes but the bug exists" — name mechanisms:** checker disabled/X-optimism masking, scoreboard compares only fields that match, assertion off during reset window where bug fires, seed luck — the question tests epistemic humility about green dashboards.

### 6.2 Worked problem — assertion writing under pressure

"Write: after `req` rises, `gnt` must rise within 1–8 cycles, and `req` must hold until `gnt`."

```verilog
property p_handshake;
  @(posedge clk) disable iff (!rst_n)
  $rose(req) |-> req throughout (##[1:8] $rose(gnt));
endproperty
assert property (p_handshake);
cover property (@(posedge clk) $rose(req) ##8 $rose(gnt)); // boundary hit
```

Test grants on edges 1 and 8, then inject a grant at 9 and an early request withdrawal. Both negative traces should fail. The cover shown checks for a rise at 8 but allows an earlier rise too. For a true worst-latency bin, require no earlier grant and exclude reset. See [Assertions and Coverage](../03_Frontend_RTL_and_Verification/09_Assertions_and_Coverage.md).

---

## 7. Cross-domain "design a block" prompts (the 30-minute kind)

For each, the expected skeleton — practice narrating these:

1. **Design a 4-master memory arbiter with QoS (Quality of Service).** Clarify: latency vs bandwidth guarantees? → per-master req FIFOs, weighted-RR (weighted round-robin) credit arbiter + aging promotion (no starvation), grant pipelining (hide arbitration behind data), backpressure story, then: how weights map to bandwidth fractions, worst-case latency bound proof ([Network on Chip](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/01_Network_on_Chip.md) §6 QoS logic).
2. **Design the fetch stage of a 2-wide CPU.** `I$` + ITLB (instruction translation-lookaside buffer) lookup, BTB/RAS/predictor in parallel, fetch-buffer decoupling, misalignment across cache lines, redirect plumbing and bubble math ([Branch Prediction Deep Dive](../01_Architecture_and_PPA/01_CPU_Architecture/02_Frontend_and_Prediction/01_Branch_Prediction_Deep_Dive.md) §fetch).
3. **Design a DMA (Direct Memory Access) engine.** Descriptor format (linked list), prefetch of next descriptor during current transfer, outstanding-read tracking (tags), reorder buffer or strict-order choice, completion interrupts + write-coalescing, error/abort semantics, AXI (Advanced eXtensible Interface) burst legality (4 KB) ([AHB AXI APB](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/03_Transaction_Protocols/01_AHB_AXI_APB.md)).
4. **Size and design an L2 prefetcher.** Stream detection (delta-correlation), training table geometry, throttling by accuracy/bandwidth headroom, page-boundary stop, interaction with MSHR (Miss Status Holding Register) occupancy ([Cache Microarchitecture](../01_Architecture_and_PPA/01_CPU_Architecture/04_Cache_Hierarchy/01_Cache_Microarchitecture.md)).

The grading axis is identical in all four: **clarify constraints → block diagram → the one hard sub-problem in depth → verification plan unprompted.**

---

## 8. Numbers bank (cross-domain)

| Quantity | Calculation or example | Evidence to inspect |
|---|---|---|
| FO4 delay | Divide logic delay by the reference inverter delay | Match library, voltage and temperature before comparing designs |
| Flop timing | Include clock-to-Q and setup in the stage budget | Check pin transition, load and clock polarity |
| Synchronizer MTBF | Extra resolving time multiplies MTBF by $e^{\Delta t/\tau}$ | Use the placed path and characterized constants |
| SRAM access | Add decode, macro and return path delays | Check the selected macro view at the operating corner |
| Dynamic power | $\alpha C V^2 f$ | Check activity and hierarchy mapping over the workload |
| Leakage | Compare cell leakage before and after threshold swaps | Inspect standby power and worst setup slack |
| Clock power | Separate trunk, branches and internal pin power | Compare identical activity windows with and without gating |
| Scan overhead | Compare mapped area before and after insertion | Recheck functional timing and scan shift hold |
| AMAT | Hit time + miss rate × incremental penalty | Use local rates and avoid counting the same latency twice |
| Branch cost | Misses per instruction × recovery cycles | Check overlapping stalls in a pipeline trace |
| VIPT | Way size ≤ page size for direct page-offset indexing | Check the smallest supported page and alias tests |
| Hold | Minimum arrival minus required time | After data delay or skew repair, recheck setup and neighboring paths |

---

## Design check

A 128-bit link at 500 MHz peaks at **8 GB/s**. Count accepted payload bytes over the full trace. If 750 of 1,000 cycles transfer 16 useful bytes, throughput is 12,000 bytes / 2 µs = **6 GB/s**. For a 7 GB/s requirement, separate idle cycles from receiver stalls before widening the link.

## Cross-references

- Live-coding companion: [RTL Coding Questions](08_RTL_Coding_Questions.md).
- Per-domain depth: [STA](../06_Signoff/01_STA.md), [Power Reduction Techniques](../02_Power_and_Low_Power/04_Power_Reduction_Techniques.md), [OoO Execution](../01_Architecture_and_PPA/01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md), [Cache Microarchitecture](../01_Architecture_and_PPA/01_CPU_Architecture/04_Cache_Hierarchy/01_Cache_Microarchitecture.md), [Async Design and CDC](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md), [UVM Methodology](../03_Frontend_RTL_and_Verification/10_UVM_Methodology.md), [Formal Verification](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md).
- AI-systems counterpart (*Common Interview Questions*, *System Design Interview*): companion AI-infra notebook.

---

← [RTL coding](08_RTL_Coding_Questions.md) · [All chapters](../reference/Contents.md) · [Digital IC frontend](10_Digital_IC_Frontend_Interview_Bank.md) →
