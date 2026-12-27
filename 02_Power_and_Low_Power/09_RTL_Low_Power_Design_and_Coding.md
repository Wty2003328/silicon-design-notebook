# Low-power RTL design and coding

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Power](00_Index.md) · [Glossary](../reference/Glossary.md)

**A disabled register holds its value while its multiplier inputs toggle. Which power remains?**

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":32,"padding":8,"wrappingWidth":135,"diagramPadding":12}}}%%
flowchart TD
    SPEC["Domains, rails and power budget"] --> EN["Derive the enable<br/>Decode, valid, stall and mode"]
    EN --> C["Clock<br/>Gate inference and enable timing"]
    EN --> D["Data<br/>Operand isolation and memory enables"]
    EN --> S["Structure<br/>Encoding, muxes and precision"]
    C --> M["Measure activity, power and wasted toggles"]
    D --> M
    S --> M
    M -->|"Budget missed"| EN
    M --> V["Check gating, CTS, DFT, CDC and equivalence"]
```

> **Prerequisites** · [Power Reduction Techniques](04_Power_Reduction_Techniques.md) §2 (the ICG cell derived from the glitch requirement, the $CGE$ saving formula, granularity, and the operand-isolation break-even — this page *uses* that mechanism and re-derives none of it), [Power Fundamentals](01_Power_Fundamentals.md) §2 (the $\alpha C V_{DD}^2 f$ split and the clock-tree share), [Block Activity and Power](02_Block_Activity_and_Power.md) §§5, 8–9 (glitch power, occupancy-to-$\alpha$, and SAIF/FSDB annotation — the measurement half of §8 below), [RTL Design Methodology](../03_Frontend_RTL_and_Verification/01_RTL_Design_Methodology.md) (the coding-style baseline this page adds a power axis to), [Low-Power Architecture](03_Low_Power_Architecture_and_Domain_Partitioning.md) (the domain boundaries you are handed, and may not redraw).

---

## 0. The design problem

Suppose a multiplier feeds a result register. When no instruction needs the result, the register holds its previous value. The multiplier may still evaluate new operands on every cycle. The register enable and the operand isolation control solve different problems.

1. **Identify the required updates.** Include stalls, replay, reset, error capture and test operation. Suppressing a required update can leave a stale result that looks valid.
2. **Check what synthesis built.** An enable can map to a feedback multiplexer, an enabled register or a shared clock gate. For example, the [Yosys clockgate pass](https://yosyshq.readthedocs.io/projects/yosys/en/v0.51/cmd/clockgate.html) groups eligible registers by clock and enable. Cell availability and minimum group size affect the result.
3. **Measure the change.** Replay the same workload and compare valid results, switched activity and energy per completed operation. Include the added control logic. Recheck enable timing, clock distribution and scan operation.

[Power reduction techniques](04_Power_Reduction_Techniques.md) explains the mechanisms. [Logic synthesis](../04_Synthesis/01_Synthesis_and_Optimization.md) covers mapping and optimization.

---

## 1. What the RTL engineer actually controls

For a first estimate, sum load switching and leakage across the block.

$$P \approx \sum_i \alpha_i C_i V_{DD}^2 f + V_{DD} I_{leak}$$

Here $\alpha_i$ counts rising transitions on net $i$ per reference clock cycle. The estimate assumes one supply and omits cell internal energy. Use characterized cell and memory models for implementation estimates.

**Activity.** RTL determines which updates are allowed. The workload determines how often they occur. Logic mapping and path delays can add glitches that a zero-delay simulation misses.

**Capacitance.** Bus width, fanout, storage organization and pipeline boundaries affect the load. Placement and routing determine the actual wire capacitance.

**Clock frequency and supply voltage.** A pipeline stage can shorten a path enough to meet a target period at a lower supported voltage. Include the additional register and clock energy, then verify timing at the new operating point. [Power fundamentals](01_Power_Fundamentals.md) §3 explains the delay dependence.

**Leakage.** A smaller table may use fewer cells. Check capacity misses and extra external accesses before counting the savings. Only state that cannot be discarded or reconstructed needs retention during sleep.

### 1.1 Four ways to reduce switching

| Technique | Activity to measure | Added cost or check | Section |
|---|---|---|---|
| Clock gating | Clock pulses delivered to idle registers | Gate and enable power, enable timing, scan access | §§2–4 |
| Operand isolation | Changes at the inputs of unused combinational logic | Input gates, control delay, valid results | §5 |
| Memory enables and banking | Reads and writes per bank per completed task | Select logic, conflicts, macro energy per access | §6 |
| Structure and encoding | Transitions on high-capacitance wires | Encoder and decoder activity, timing, area | §7 |

### 1.2 Choose a target from the power report

Suppose a block uses 100 mW of dynamic power in a particular trace. The clock network uses 35 mW and an intermittently used datapath accounts for 8 mW. Even perfect operand isolation in that datapath could save at most 8 mW. If the block must save 10 mW, it needs another change.

Use the clock report to locate branches that still toggle while their registers hold state. A 35 mW clock network offers little opportunity if almost all its pulses are necessary. [Block activity and power](02_Block_Activity_and_Power.md) §6 covers the breakdown. Section 8 below covers the comparison after implementation.

---

## 2. Enable derivation: where a real clock gate comes from

A shared clock gate controls a group of registers. Derive its enable from the updates the group must capture.

A candidate gate must preserve every required update, suppress enough pulses to repay its cost and receive its enable in time for the gate’s sampling edge.

### 2.1 The five families of enable

Five common sources of enables are worth checking. For each, identify which state updates it permits.

**(a) Transfer enables.** A pipeline stage can use an accepted transfer to enable its payload register. Its valid bit may need a separate update when the output drains without a new transfer.

```systemverilog
// Express when the payload must change. Check the chosen implementation after mapping.
always_ff @(posedge clk or negedge rst_n) begin
  if (!rst_n)                  stage_q <= '0;
  else if (valid_i && ready_o) stage_q <= stage_d;
end
```

The register loads new data only when both `valid_i` and `ready_o` are high. If the receiver is stalled, the register must preserve its word. If the sender has no valid word, there is no new payload to store. The fraction of cycles that can skip the load is the fraction with `valid_i && ready_o` false. Count a cycle with both signals low only once.

**(b) Decode enables.** If an operation selects exactly one functional unit, the decoder already identifies which unit needs new inputs. For example, when `en_alu` is high and `en_mul` is low, the multiplier can hold its operands **provided it has no older operation to advance**. A low request rate alone does not establish that condition. For a multicycle divider, include the busy flag and any pending result in the enable decision.

**(c) Stall / backpressure enables — the dynamic ones.** A pipeline that stalls holds state. The `stall` signal is an enable inverted. The trap here is the one in §2.4: `stall` often arrives late, because it is computed from hazard detection across several stages.

**(d) Configuration enables.** A disabled trace unit may be idle for an entire workload. Gate it only after pending writes have drained. Keep the configuration path that can restart the unit operational.

**(e) Observability don’t care (ODC).** A register can sometimes skip an update if the value will be overwritten before any consumer observes it. For example, a canceled prefetch may never supply data. Check debug, replay and recovery paths too. Internal state can differ, so the equivalence check must establish agreement at the observable interfaces (§9.5).

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart LR
    Q["is there a cycle where this<br/>register's new value is pointless?"]:::q
    A["handshake:<br/>no valid data arriving"]:::src
    B["decode:<br/>this unit is not selected"]:::src
    C["stall:<br/>the pipeline is not advancing"]:::src
    D["mode:<br/>the feature is configured off"]:::src
    E["ODC:<br/>the value is written but never read"]:::src
    Q --> A & B & C & D & E
    A & B & C & D --> F["combinational enable;<br/>LEC-safe; infer an ICG"]:::ok
    E --> G["sequential enable;<br/>needs SLEC, not LEC"]:::warn
    classDef q fill:#fde68a,stroke:#b45309,color:#000
    classDef src fill:#bae6fd,stroke:#0369a1,color:#000
    classDef ok fill:#bbf7d0,stroke:#15803d,color:#000
    classDef warn fill:#fecaca,stroke:#b91c1c,color:#000
```

### 2.2 The three properties of an enable, and how each fails

**Correctness.** Close the gate only when every register it drives can hold its value. For example, an idle pipeline may still need to record an error. If the error bit shares the pipeline gate, include the error event in the enable or move the bit to a separately clocked group.

**Coverage.** Clock-gating efficiency ($CGE$) is the fraction of reference cycles suppressed at a gate. Measure it over a representative trace. A high fraction on a small branch can save less energy than a modest fraction on a large branch.

**Read the library arc first.** The latch in a positive-edge ICG is often transparent while the clock is low and closes on the rising edge. For example, the [SKY130 HD clock gate](https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd/blob/main/cells/dlclkp/sky130_fd_sc_hd__dlclkp_1__tt_025C_1v80.lib.json) lists `setup_rising` and `hold_rising` for `GATE` relative to `CLK`. Check the selected cell and corner. For a rising-edge source register targeting the next rising edge at this gate, the setup budget for logic and routing is

$$t_{\mathrm{budget}}=T_{clk}+t_{\mathrm{clock,gate}}-t_{\mathrm{clock,launch}}-t_{cq}-t_{\mathrm{setup,gate}}-t_{\mathrm{margin}}.$$

Read the two clock arrival times from the expanded timing report. A gate closer to the root can receive the clock earlier and leave less time for the enable. Delay **below** the gate does not add time to the enable path. Check hold separately. If the enable arrives late, try a simpler conservative enable and verify that every required update still receives a clock.

### 2.3 The enable-quality table

For each candidate, identify every required update and the time at which the enable is known. The counts and suppression fractions below are example planning inputs. Check the logic with equivalence tools and replace the estimates with activity from the mapped design.

| Candidate | Flops $N$ | Enable source | Assumed $CGE$ | Enable arrival | Same register values? | Proposed implementation |
|---|---|---|---|---|---|---|
| Texture address stage | 96 | `tex_valid && !stall` | 0.55 | registered, early | yes | infer, leaf |
| Iterative divider | 380 | `start_div` or `busy`, including final update | 0.98 | check both paths | yes if no other updates | inhibit new operands separately from iteration clocks |
| Debug trace buffer | 2200 | `cfg_trace_en` (CSR) | ~1.0 when off | static | yes | one module-level ICG near root |
| Scoreboard update | 24 | `wb_valid && !squash` | 0.4 | `squash` is late | yes with data hold | gate on `wb_valid` and keep the squash condition on the data path |
| Speculative rename copy | 128 | branch will resolve not-taken | 0.3 | not knowable in time | **no (ODC)** | needs SLEC; defer |

The last two rows are the interesting ones: a *late* enable gets widened (accept $CGE$ 0.4 → 0.3 to make timing), and an ODC enable gets flagged for the verification cost before it is written, not after.

### 2.4 The hazard: an enable that depends on what it gates

The failure that catches people is circular: the enable is computed from a register that is itself behind the gate. Once the gate closes, the enable's source stops updating, and the gate can never reopen. This is a *deadlock*, not a corruption, so it survives short directed tests and appears in a long random run or, worse, in silicon.

```systemverilog
// WRONG: cnt only advances when gated on, and the enable comes from cnt.
always_ff @(posedge clk) if (cnt != 0) cnt <= cnt - 1;   // gate: (cnt != 0)
// ... elsewhere, someone sets cnt from the SAME gated domain. Once cnt hits 0
// nothing inside the domain can ever make it non-zero again.
```

**Check the wake path.** A stopped group needs a way to restart that does not first require a pulse from the stopped clock. For example, an upstream request can set a pending bit on an ungated clock. Check the complete enable expression from every reachable stopped state. The property below assumes a specified maximum wait, a running reference clock and a request that must be serviced even if the gate is closed.

```systemverilog
// Liveness: the group cannot be gated forever while work is outstanding.
property p_gate_can_reopen;
  @(posedge clk) disable iff (!rst_n)
    (work_outstanding && !en) |-> ##[1:MAX_GATE_CYCLES] en;
endproperty
a_gate_can_reopen : assert property (p_gate_can_reopen);
```

---

## 3. Mapping a register enable to hardware

### 3.1 What clock-gate inference requires

A missing update in a clocked process specifies that the register must hold its value. The implementation may recirculate data through a mux, use a flip-flop with an enable or stop the clock to a compatible group. Here the asynchronous reset has priority over a normal update.

```systemverilog
// Active-low asynchronous reset and synchronous load enable.
always_ff @(posedge clk or negedge rst_n) begin
  if (!rst_n)      q <= RESET_VALUE;
  else if (en)     q <= d;
end
```

**An eight-bit ready/valid skid buffer.** This buffer has an output byte, a spare byte called the spill slot, and one valid bit per byte. All 18 flops share a rising-edge clock and an active-low asynchronous reset that clears both slots. The upstream side is ready exactly when the spill slot is empty. A byte is accepted when `s_valid && s_ready` is true.

| Condition at a rising edge | State update |
|---|---|
| Output empty or draining, spill empty | Copy `s_data` to the output byte. Set output valid to the acceptance condition. |
| Output stalled, new byte accepted | Hold the output stable. Copy the new byte into the spill slot and set spill valid. |
| Output drains with a full spill slot | Move the older spill byte to the output, keep output valid high and clear spill valid. The upstream side can accept again on the next cycle. |
| Output stalled, no new byte accepted | Both slots hold. |

The output byte can reload even when its new valid bit is zero. The eight spill data flops update only on capture. Spill valid also has to clear when the spare byte moves out. That creates groups of nine, eight and one flops with different enables.

Two structural runs in Yosys 0.72 varied only the minimum group size in the `clockgate` pass.

| Minimum eligible group | Gates inserted | Flops on gated clocks | Flops retaining an enable |
|---|---|---|---|
| 8 | 2 | 17 | 1 |
| 9 | 1 | 9 | 9 |

Increasing the threshold from eight to nine drops the spill-data gate. Both runs retain all 18 state bits. The placeholder `DEMO_ICG` establishes grouping only. Actual gate energy, enable timing, clock-tree placement and test access depend on the library and implementation.

There is a second opportunity. If consumers ignore data whenever output valid is low, the output byte could hold during an invalid reload. Its valid bit must still clear. That separates the existing nine-bit group into eight data bits and one control bit, potentially losing the remaining gate at threshold nine. Comparing the two mapped designs on identical traffic would reveal whether the reduction in idle data switching outweighs that change.

### 3.2 Diagnosing an unexpected implementation

| RTL or report | What it means | Next check |
|---|---|---|
| `q <= en ? d : q;` | This describes a hold when disabled. Synthesis may recognize the enable. | Check the optimized register and gating reports before changing syntax. |
| `if (en) q <= d; else q <= q;` | The self-assignment is redundant for a clocked register. | Omit it for clarity. Check the mapped function. |
| `q <= {8{en}} & d;` | For eight-bit inputs, disabling writes zero. Replacing that write with a hold changes behavior. | Decide whether the consumer expects zero or the previous value. |
| Multiple prioritized updates | Reset, flush and ordinary writes may need different data. | Preserve priority and include all required clock pulses. |
| Small group left ungated | The group may fall below the insertion threshold. | Compare saved clock energy with gate cost and enable timing. |
| Clock combined directly with an enable | A change during the active clock phase can shorten a pulse. | Use a characterized gate and verify its timing and scan connections. |

### 3.3 Explicit clock-gate wrappers

Explicit instantiation can be useful when the design requires a gate at a particular hierarchy boundary. A project wrapper can keep library pin names, the test override and the simulation model consistent across instances. Check the mapped clock tree to confirm the intended boundary survives optimization.

```systemverilog
// -----------------------------------------------------------------------------
// prj_clk_gate — the project's single clock-gating wrapper.
//   * Behavioural model for simulation (glitch-free by construction).
//   * Library ICG for synthesis, selected by one define.
//   * Test enable ORed in so DFT can force the clock on during scan shift.
// -----------------------------------------------------------------------------
module prj_clk_gate (
  input  logic clk_i,        // free-running source clock
  input  logic en_i,         // functional enable, timed to the library gating arcs
  input  logic test_en_i,    // scan_enable | test_mode — forces the clock on
  output logic clk_o         // gated clock
);
`ifdef SYNTHESIS
  // Library cell. One place in the project knows this name.
  CKLNQD8 u_icg (.CP(clk_i), .E(en_i), .TE(test_en_i), .Q(clk_o));
`else
  // RTL model: transparent-LOW latch, then AND. Matches the cell's semantics
  // so that a functional-sim waveform and a gate-sim waveform agree.
  logic en_latched;
  always_latch if (!clk_i) en_latched <= en_i | test_en_i;
  assign clk_o = clk_i & en_latched;
`endif

`ifndef SYNTHESIS
  // The enable must be stable across the high phase. This assertion is the
  // single most useful thing in the wrapper: it catches a combinational enable
  // that glitches, which is invisible in a zero-delay functional sim but is a
  // clock glitch in silicon.
  a_en_stable_when_high : assert property (
    @(posedge clk_i) 1'b1 |-> $stable(en_latched)
  ) else $error("prj_clk_gate: latched enable moved during the high phase");
`endif
endmodule
```

Three things in that module are doing real work and are worth being able to justify out loud:

- **The behavioural model is a transparent-low latch, not `assign clk_o = clk_i & en_i;`.** If you model the ICG as a plain AND, your simulation is *more permissive* than silicon: an enable that changes mid-high-phase produces a runt in the netlist but looks fine in RTL sim, so the bug ships to gate-level simulation instead of being caught on day one.
- **`test_en_i` is ORed with the enable, never ANDed and never replaced.** During scan shift, every flop must clock. An ICG whose enable happens to be low during shift silently drops shift cycles and every ATPG pattern fails — the classic "the design works but has 0 % scan coverage" bug. See [DFT and ATPG](../06_Signoff/02_DFT_and_ATPG.md).
- **The `SYNTHESIS` define selects the library cell** rather than letting inference build one, so the gate exists at exactly this hierarchy level with exactly this fan-in.

### 3.4 The four forbidden constructs

| Forbidden | Why | Instead |
|---|---|---|
| `assign gclk = clk & en;` | Runt pulses — the derivation is in [04 §2.2](04_Power_Reduction_Techniques.md). No STA arc, no CTS handling, no DFT hook | `prj_clk_gate` |
| `always_ff @(posedge clk) if (x) gclk <= ~gclk;` (clock built in logic) | A clock generated by a data path; unconstrained generated clock, huge skew, CDC nightmare | A real clock divider with a proper SDC `create_generated_clock` — see [Clock Division and Switching](../03_Frontend_RTL_and_Verification/04_Clock_Division_and_Switching.md) |
| Using a gated clock as a *data* signal (`if (gclk) ...` in logic, or sampling it) | Ties data timing to the clock tree; the value depends on insertion delay | Use the enable, never the clock |
| Gating the reset, or the clock to a reset synchronizer | The domain cannot be reset while gated; reset release then happens on an edge that may never come | Reset synchronizers run on the **ungated** clock; see §3.5 |

### 3.5 Reset, and the two rules

**Rule 1. Give the reset synchronizer a running clock.** A two-stage [reset synchronizer](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md) can assert reset without a clock, but needs two rising edges to release it. If the clock gate waits for reset to clear, each side waits for the other. Drive the synchronizer from an ungated clock or force the gate open during reset release.

**Reset policy.** Whether a gate must open during reset depends on how its registers initialize and how the block resumes operation.

```systemverilog
// School A: force the clock on during reset. Simple, always correct, costs
// a few cycles of full-power clocking at reset. This is the default.
assign icg_en = en_functional | ~rst_n_sync;

// School B: leave the gates closed and rely on the async reset to set state.
// Correct ONLY if every flop behind the gate has an async reset, and nothing
// behind the gate needs a synchronous reset-time initialization.
assign icg_en = en_functional;
```

School B is common in large arrays where the reset-time clock burst is a real IR-drop event (thousands of flops toggling at once), and it is where a specific bug lives: one flop in the group has *no* async reset because someone wanted a smaller cell, so it comes out of reset holding X, and the X is not corrected until the gate opens. Power-aware simulation with X-propagation enabled ([Power-Aware Verification](10_Power_Aware_Verification_and_UPF_Checking.md) §9) is what finds it.

### 3.6 The DFT contract, stated once

The scan path imposes four constraints on an integrated clock gate.

1. **Shift transparency.** `test_en` (usually `scan_enable | test_mode`) forces the gate open so shift works. This is §3.3.
2. **Capture controllability.** During capture, the enable must be *controllable* by ATPG — which it is, if the enable is driven by scanned flops. An enable driven by an unscanned analog/PLL status bit creates untestable logic behind the gate.
3. **The gate itself must be testable.** ATPG needs to prove the ICG can block the clock; tools handle this if the cell is a recognized ICG with a Liberty `clock_gating_integrated_cell` attribute — another reason to instantiate a library cell rather than build one.
4. **Shift power.** Forcing every gate open during shift means 100 % clock activity and ~30–50 % toggle on the scan chains — often *higher* than any functional mode. This is the number that sizes the test-mode power budget; see [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) §12, and note the fix is usually low-power ATPG / staggered chain enables, not un-gating.

---

## 4. The gating hierarchy: design the tree, do not accept the tool's

Synthesis inserts leaf gates. Leaf gates capture idleness precisely and reduce almost none of the clock *network* — the buffers above the leaf still toggle. Getting the network requires gating nearer the root, which requires enables that arrive earlier and cover longer. The answer is not one or the other; it is a deliberate three-level tree.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    ROOT["clock root (PLL / clock controller)"]:::src
    L1["L1 · block gate<br/>enable: firmware / mode bit<br/>CGE: 0 or ~1, changes every ms<br/>saves: the whole subtree incl. all buffers"]:::l1
    L2["L2 · cluster gate<br/>enable: pipeline valid / decode<br/>CGE: 0.3-0.7, changes every few cycles<br/>saves: sub-tree buffers + its flops"]:::l2
    L3["L3 · leaf gate (inferred)<br/>enable: per-register condition<br/>CGE: 0.2-0.9, changes every cycle<br/>saves: flop clock pins only"]:::l3
    FF["flops"]:::ff
    ROOT --> L1 --> L2 --> L3 --> FF
    classDef src fill:#fde68a,stroke:#b45309,color:#000
    classDef l1 fill:#bbf7d0,stroke:#15803d,color:#000
    classDef l2 fill:#bae6fd,stroke:#0369a1,color:#000
    classDef l3 fill:#e5e7eb,stroke:#4b5563,color:#000
    classDef ff fill:#f5f5f4,stroke:#78716c,color:#000
```

### 4.1 What each level catches that the others cannot

| Level | Fan-out | Enable changes | Catches | Misses | Cost |
|---|---|---|---|---|---|
| **L1 block** | $10^3$–$10^5$ flops | ms–s (firmware) | whole-block idle: the feature is off, the frame is done, the queue is empty | everything cycle-scale | ~1 ICG; enable is a CDC-synchronized config bit |
| **L2 cluster** | $10^2$–$10^3$ | cycles (pipeline) | stage-level bubbles, stalls, unit-not-selected | per-register variation inside the cluster | a few ICGs; enable must be early |
| **L3 leaf** | 4–64 | every cycle | per-register idleness the cluster enable is too coarse to see | all clock-tree buffers above it | many ICGs (~5–8 % area); enable is local and easy |

The saving is *multiplicative in the complement*: if L1 is open, L2 gates 50 %, and L3 gates a further 40 % of what remains, the flop clock pins see $0.5 \times 0.6 = 30 \%$ activity, while the buffers between L1 and L2 see 100 %. That is the argument for pushing gating up: **the top of the tree carries the most capacitance and is gated by the fewest cells.**

### 4.2 The break-even, level by level

From [04 §2.2](04_Power_Reduction_Techniques.md): an ICG presents ~2 flops of clock load that is never recovered, so a gate breaks even at $N \approx 2/CGE$ flops. Applied per level:

| Level | Typical $CGE$ | Break-even $N$ | Real $N$ | Margin |
|---|---|---|---|---|
| L3 leaf | 0.5 | 4 | 8–32 | comfortable — but a 4-flop group at $CGE = 0.1$ needs $N \ge 20$ and *loses* |
| L2 cluster | 0.4 | 5 | 200–1000 | overwhelming |
| L1 block | ~1.0 when off | 2 | 10 000+ | free |

So the tool's `minimum_bitwidth` threshold (commonly set to 3–8) exists to kill exactly one case: tiny leaf groups with poor enables. Set it deliberately. Setting it to 3 to "gate more" reliably makes some blocks *worse*, and the report that shows it is the per-gate $CGE$ report of §8.2.

### 4.3 Root gating: buying the buffers, paying in enable timing

Moving a gate toward the root can stop additional buffers but leave less time for the enable. Compare the gated capacitance and the new clock arrival in a trial placement. Three techniques can help recover timing.

**(a) Pipeline the enable.** Compute it a cycle early from registered state. Free if such state exists; a functional change if it does not.

```systemverilog
// The enable for cycle N+1 is computed and registered during cycle N.
always_ff @(posedge clk or negedge rst_n)
  if (!rst_n) blk_active_q <= 1'b0;
  else        blk_active_q <= |req_vec_d | outstanding_d | drain_pending_d;

prj_clk_gate u_l2 (.clk_i(clk), .en_i(blk_active_q), .test_en_i(scan_en), .clk_o(clk_blk));
```

**(b) Widen the enable.** Replace a precise late enable with a cheap early superset — `any_request_in_flight` instead of `this_particular_stage_will_advance`. You lose $CGE$ and keep the gate.

**(c) Hold the gate open longer (hysteresis).** Open on the first sign of work, close only after $K$ idle cycles. This costs a little $CGE$, removes the timing pressure of a per-cycle decision, and — importantly — stops the gate from *chattering*, which matters because each open/close is itself a transition on a huge net. A counter of 4–16 cycles is typical.

```systemverilog
// Hysteresis: open immediately, close after IDLE_HOLD quiet cycles.
localparam int IDLE_HOLD = 8;
logic [$clog2(IDLE_HOLD+1)-1:0] idle_cnt_q;
always_ff @(posedge clk or negedge rst_n) begin
  if (!rst_n)          idle_cnt_q <= '0;
  else if (work_seen)  idle_cnt_q <= '0;
  else if (idle_cnt_q != IDLE_HOLD) idle_cnt_q <= idle_cnt_q + 1'b1;
end
assign blk_en = work_seen | (idle_cnt_q != IDLE_HOLD);
```

The three enable shapes, on one timeline. `work` is bursty; the naive enable follows it exactly and chatters, the hysteretic enable holds through the short gaps, and the staggered version splits one large group into sub-groups released on successive edges so the wake is not a single $di/dt$ event (§10, entry 14):

![hysteresis removes the chatter; staggering spreads the wake current](../figures/timing/084-rtl-low-power-design-and-coding.svg)

hysteresis removes the chatter; staggering spreads the wake current

Read the naive row against the hysteretic one: two short idle gaps produce two full close/open cycles on a net that reaches thousands of flops, and each of those transitions costs more than the handful of gated cycles saved. Then read the four staged rows: the same total enable, released one cycle apart per sub-group, turns one large simultaneous current step into four smaller ones — the RTL-level twin of the daisy-chained switch turn-on in [07 §6](07_Power_Gating_Retention_and_Wake_Sequencing.md).

### 4.4 A worked gating plan for a GPU sub-module

Consider a shader-core texture and load/store slice with 14,000 flops at 400 MHz. Suppose clocks account for 32% of dynamic power. Assume $C_{clk/FF} = 10$ fF, $V_{DD} = 0.75$ V, so the un-gated clock power at the flop pins is

$$P_{clk,FF} = N \cdot C_{clk/FF} \cdot V_{DD}^2 \cdot f = 14000 \times 10\,\text{fF} \times 0.75^2 \times 400\,\text{MHz} \approx 31.5\ \text{mW}$$

with roughly the same again in the buffers above them (the network total is the ~32 % share). The plan:

| Group | $N$ | Level | Enable | $CGE$ | Flop-pin clock saved |
|---|---|---|---|---|---|
| Texture filter datapath | 4200 | L2 | `tex_req_active_q` (pipelined) | 0.45 | 4.3 mW |
| LSU coalescer + MSHRs | 2600 | L2 | `mem_req_active_q` | 0.35 | 2.0 mW |
| Per-stage pipeline regs | 3800 | L3 | `valid && !stall` | 0.55 | 4.7 mW |
| Descriptor / config shadow | 900 | L1 | `cfg_written` (rare) | 0.99 | 2.0 mW |
| Debug + perf counters | 1200 | L1 | `dbg_en` (off in production) | 1.0 | 2.7 mW |
| Control FSM + arbiters | 1300 | — | ungated (always live) | 0 | 0 |
| **Total** | 14000 | | | **~0.50 weighted** | **~15.7 mW of 31.5 mW** |

With 31.5 mW at flop pins and another 31.5 mW in buffers, the clock network consumes 63 mW. Suppose the two L1 and two L2 gates also suppress 10 mW in buffers feeding 8,900 flops. The gross saving is about 25.7 mW, or 41% of the clock network and 13% of block dynamic power. The net saving depends on gate, control and routing costs.

The control FSM and arbiters keep running so they can detect work and wake the other branches. A single configuration bit stops the 1,200 debug flops, saving an estimated 2.7 mW at their clock pins when debug is disabled. If the debugger must be able to attach at runtime, its wake request still needs a live path.

---

## 5. Data gating in RTL: stopping the logic between the registers

Clock gating stops registers from capturing. It does nothing about the combinational cloud *between* registers, which keeps recomputing whenever its inputs move — and its inputs move because they are shared buses driven by other consumers. On a wide arithmetic block this is the larger number: a 32×32 multiplier's dynamic power is dominated by partial-product and carry-chain toggling, of which a large share is glitch ([Block Activity](02_Block_Activity_and_Power.md) §5), and every bit of it is wasted on a cycle whose result is discarded.

### 5.1 Three implementations, and how to choose

| Implementation | Code | Area | Delay added | Glitch behaviour | When |
|---|---|---|---|---|---|
| **AND mask** | `a_g = a & {W{en}}` | $W$ AND gates | 1 gate on the data path | forces operands to 0 — but the *transition to* 0 is itself a full toggle | default; cheap and predictable |
| **Latch hold** | transparent-low latch on each operand bit | $W$ latches (~4× an AND) | latch delay + a setup constraint | holds the last value: **zero** transitions while idle | wide, deeply idle units; the best power, the worst timing story |
| **Register hold** | `always_ff if (en) a_q <= a;` | $W$ flops | a pipeline stage | zero transitions, and it is also clock-gated | when you can afford the latency |

The distinction that matters and that people get wrong: **an AND mask still pays one full transition each time the unit goes idle and one when it wakes.** For a unit that toggles between idle and active every few cycles, masking to zero can be *worse* than doing nothing, because you have added a forced all-bits-change event at each boundary on top of the natural data changes. Latch/register hold has no such penalty. The rule:

$$\text{use masking when } \; T_{idle} \gg 1 \text{ cycle}; \quad \text{use hold when the unit chatters, or when } W \text{ is large}$$

There is one case where masking is strictly better regardless: when the isolated block's power depends on the *value* and zero is the cheap value — a multiplier fed zeros produces no partial products at all, whereas a held random operand keeps the internal nodes at whatever they were (no toggling, but also no help). Since holding already gives you zero toggling, this only matters for leakage-sensitive or bias-dependent structures. Masking to zero also has a verification virtue: it makes the idle-cycle output *deterministic*, which is what lets you assert on it (§5.3).

```systemverilog
// (a) AND mask — the default.
assign a_gated = a & {WIDTH{op_is_mul}};
assign b_gated = b & {WIDTH{op_is_mul}};

// (b) Latch hold — better for a wide, chattering unit.
//     Transparent while enabled, opaque (holding) while idle.
always_latch if (op_is_mul) a_held <= a;
always_latch if (op_is_mul) b_held <= b;

// (c) Register hold — a pipeline stage that is itself clock-gated.
always_ff @(posedge clk or negedge rst_n) begin
  if (!rst_n)           {a_q, b_q} <= '0;
  else if (op_is_mul)   {a_q, b_q} <= {a, b};
end
```

Note the latch version is exactly the construct RTL style guides ban ("no inferred latches"), which is why it must be *deliberate*, isolated in a small named module, waived in lint with a comment, and accompanied by the assertion that its enable is stable when opaque. Most projects that use it wrap it the same way §3.3 wraps the ICG.

### 5.2 Where to put the isolation: source or sink

Isolate at the **consumer's inputs**, not at the producer's outputs, unless the producer's output feeds only that consumer. The reason is arithmetic: a bus with $K$ consumers, one of which is idle, should have $1$ gating layer at the idle consumer, not a gating layer at the producer that would starve the other $K-1$. The exception — one producer, one consumer, long wire — flips it, because gating at the source also stops the *wire* from toggling, and on a long route the wire is most of the capacitance.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    SRC["operand bus<br/>(shared, always toggling)"]:::src
    G1["mask"]:::gate
    G2["mask"]:::gate
    MUL["multiplier<br/>idle 85%"]:::unit
    ALU["ALU<br/>busy 60%"]:::unit
    DIV["divider<br/>idle 99%"]:::unit
    SRC --> G1 --> MUL
    SRC --> ALU
    SRC --> G2 --> DIV
    classDef src fill:#fde68a,stroke:#b45309,color:#000
    classDef gate fill:#bbf7d0,stroke:#15803d,color:#000
    classDef unit fill:#bae6fd,stroke:#0369a1,color:#000
```

### 5.3 The valid-qualified datapath discipline

The most valuable habit in this whole section is a discipline rather than a construct:

> **Every datapath signal is either valid, or held at a defined constant. Nothing in the design is allowed to be "don't care, and also toggling."**

"Don't care" in a specification means the *functional* result is unconstrained; it does not mean the wires may thrash. A datapath written to this discipline gets three things at once: lower power (no pointless toggling), X-clean power-aware simulation (an isolated boundary has a defined value — see [Power-Aware Verification](10_Power_Aware_Verification_and_UPF_Checking.md) §5, where exactly this idea reappears as the UPF isolation clamp), and assertable behaviour:

```systemverilog
// The discipline, made checkable. An idle unit's operands must be quiet.
a_idle_operands_quiet : assert property (
  @(posedge clk) disable iff (!rst_n)
  !op_is_mul |=> $stable(a_gated) && $stable(b_gated)
) else $error("multiplier operands toggled while the unit was idle");
```

That single assertion, replicated per gated unit, is how a project keeps its data gating from silently rotting when someone adds a bypass path six months later.

### 5.4 Do not isolate the critical path

The gating layer sits *in* the datapath, so it adds delay, and its enable must arrive before the data. If the isolated unit is on the critical path you have traded power for frequency, and frequency costs voltage, and voltage is cubic — a losing trade almost every time.

The check, before you write the mask:

$$t_{arrival}(\text{enable}) + t_{gate} \;\le\; t_{arrival}(\text{data}) \quad\text{and}\quad \text{slack after isolation} > 0$$

If the enable is a decode output it usually arrives early and this is free. If the enable comes from a comparison against this cycle's data, it does not, and the isolation must move back one pipeline stage — isolate the *registered* operands feeding the unit, not the combinational ones inside it.

### 5.5 Structural glitch control, which is data gating's other half

Glitch power is 20–40 % of combinational power in wide arithmetic at advanced nodes. Isolation removes it on idle cycles; on *active* cycles it is a structural problem, and the RTL-visible levers are:

- **Pipeline deep clouds.** A register in the middle of a 20-level cloud stops glitches from propagating past it and re-converging. This is why heavily pipelined arithmetic is often lower-power per operation than a single-cycle version at the same throughput, not just faster.
- **Balance arrival times into reconvergent nodes.** A wide OR/AND reduction built as a linear chain has maximally unbalanced arrivals; built as a balanced tree it glitches far less. Write `|vec` and let the tool build a tree; hand-writing a chain of `a | b | c | ...` sometimes preserves the chain.
- **Register control before it fans out.** A select signal that arrives late and glitches drives every mux in the block through a full spurious transition. Registering the select costs a cycle and removes an entire class of activity.
- **Keep one-hot selects one-hot.** A decoder output that transiently shows two hot bits opens two paths through a mux tree; a gray-coded or registered select does not.
- **Avoid gratuitous width.** Sign-extending a 12-bit value to 32 bits means 20 wires that all toggle together on every sign change. Carry the narrow value as far as possible and extend at the consumer.

### 5.6 Worked example: one MAC lane of an NPU array

Consider a signed 16 × 16 integer MAC lane with a 40-bit accumulator. Suppose `lane_valid_i` is high for 45% of a sparse workload. Even a valid tile can contain zero weights.

```systemverilog
module mac_lane #(parameter int AW = 40) (
  input  logic                 clk, rst_n,
  input  logic                 lane_valid_i,   // this lane has real work
  input  logic signed [15:0]   a_i, w_i,
  input  logic                 acc_clr_i,
  output logic signed [AW-1:0] acc_o
);
  // 1. Data gating: hold operands when the lane is idle. Holding (not masking)
  //    because lane_valid toggles every few cycles in a sparse workload.
  logic signed [15:0] a_h, w_h;
  always_latch if (lane_valid_i) a_h <= a_i;
  always_latch if (lane_valid_i) w_h <= w_i;

  // A zero weight makes the integer accumulator update redundant.
  logic w_is_zero;
  assign w_is_zero = (w_i == '0);

  logic lane_en;
  assign lane_en = lane_valid_i & ~w_is_zero;

  // 3. Clock gating on the accumulator: the biggest register in the lane.
  logic signed [AW-1:0] acc_q;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n)          acc_q <= '0;
    else if (acc_clr_i)  acc_q <= '0;
    else if (lane_en)    acc_q <= acc_q + (a_h * w_h);   // ICG on (acc_clr | lane_en)
  end
  assign acc_o = acc_q;
endmodule
```

When `lane_valid_i` is low, the input latches hold both operands. The 55% idle fraction measures time, so it cannot by itself predict the fraction of transitions saved. On valid cycles a zero weight suppresses the accumulator update, but the latches are still transparent and the multiplier inputs can switch. Suppressing those changes would require the zero indication early enough to qualify the operand enables too.

The accumulator must clear even on an idle cycle, so a clock gate serving it needs `acc_clr_i || lane_en`. Detecting a zero after the weight arrives also leaves its memory access intact. [Low Power in CPU, GPU, and NPU](11_Low_Power_in_CPU_GPU_and_NPU.md) explains how a compressed representation can avoid that fetch.

---

## 6. Memory and register files: the densest activity in the design

Memories are where a large block's power actually is, and they are the structure where RTL choices translate most directly into joules, because an SRAM's energy is charged **per access**, not per bit of useful data.

### 6.1 Chip enable is the highest-leverage signal in the design

An SRAM read costs $E_{read}$ whether or not the data is used. A read whose result is discarded — because the pipeline stalled, because a tag missed, because the request was speculative — is pure waste, and it is the single most common power bug in memory-facing RTL:

```systemverilog
// WRONG: reads every cycle, uses the result sometimes. Costs full read energy
// on ~40% of cycles for nothing, and the tool cannot fix it.
assign ram_ce = 1'b1;
assign result = ram_dout;

// RIGHT: read only when the result will be consumed.
assign ram_ce = req_valid & ~stall_q & ~squash_q;
```

Rough magnitudes worth carrying: an access to a small SRAM (a few KB) costs on the order of **1–5 pJ**, a large one (hundreds of KB) **10–50 pJ**, against roughly **0.1–1 pJ** for a 32-bit arithmetic operation at the same node. That ratio — a memory access is worth tens of ALU operations — is why "compute it again instead of storing it" is sometimes the low-power answer, and it is the same ratio that drives every dataflow decision in [NPU tiling](../01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/01_Tensor_Tiling_and_Data_Movement.md).

### 6.2 Read fewer bits: banking, way selection, and sub-arrays

A 4-way set-associative cache that reads all four ways in parallel and then muxes on the tag comparison burns 4× the data-array energy per access. The alternatives, in ascending order of latency cost:

| Scheme | Data-array energy | Latency | Where used |
|---|---|---|---|
| Parallel tag + all ways | $4 E_{way}$ | 1 access | L1 caches where latency is everything |
| Way prediction | $\approx 1.05 E_{way}$ | 1 access, +1 on mispredict | L1 in power-sensitive cores |
| Serial tag-then-data | $E_{tag} + E_{way}$ | 2 accesses | L2/L3, where +1 cycle is invisible |
| Banked, address-decoded | $E_{bank}$, bank $\ll$ array | 1 access | register files, scratchpads, wide SRAMs |

At RTL you express this as *which enables you drive*, and the mistake is driving all of them because it is simpler. Banking is the one that generalizes: splitting a 4 KB × 32 b array into four 1 KB banks and enabling one cuts the bitline and wordline capacitance charged per access by roughly 4×, at the cost of a decoder and some area. See [Memory Circuits and Technologies](../00_Fundamentals/06_Memory_Circuits_and_Technologies.md) for where the energy goes inside the array, and [04 §6](04_Power_Reduction_Techniques.md) for the sleep-mode ladder on top.

### 6.3 Write shaping

- **Byte enables, not read-modify-write.** Reading a word to merge one byte and writing it back costs read + write. Use the macro's byte-write enables.
- **Do not write what did not change.** For configuration shadows and slowly-changing tables, compare and skip: `we = new_val_valid & (new_val != cur_val)`. This is the memory-level version of XOR self-gating; it costs a comparator and pays whenever writes are redundant, which for register shadows is most of the time.
- **Coalesce.** Two 32-bit writes to adjacent addresses cost two accesses; one 64-bit write costs one.

### 6.4 The GPU register file, which is its own category

A shader instruction can read two or three operands and write a result for many lanes at once. The register file can therefore consume energy even on lanes that ultimately discard their results. Its access count depends on the selected bank, mask and reuse path.

- **Bank the file and gate per bank.** Only the banks holding this instruction's operands are enabled; the operand collector already knows which those are.
- **Operand reuse / result forwarding.** If an operand was just produced or just read, take it from a small reuse cache or the bypass network instead of re-reading the RF — this is a real structure in shipping GPUs precisely because the RF read is so expensive.
- **Suppress reads for inactive lanes.** Under divergence, a warp may have only a few active lanes; reading the full 32-lane-wide entry wastes most of the energy. Gating per lane group is the fix, and the enable is the active mask.
- **Do not write back for predicated-off lanes.** Same idea on the write side, driven by the same mask.

[Operand Collectors, Register Files and Scoreboards](../01_Architecture_and_PPA/02_GPU_Architecture/01_Core_Architecture/03_Operand_Collectors_Register_Files_and_Scoreboards.md) has the microarchitecture; the point here is that all four levers are *enable* decisions expressed in RTL.

### 6.5 FIFOs: pointers, never shifting

A shift-register FIFO moves every entry on every push — $O(\text{depth} \times \text{width})$ toggles per operation. A pointer FIFO writes one entry and moves two pointers — $O(\text{width})$. For any depth above about four, the pointer version is dramatically lower power, and the gray-coded pointers of an async FIFO have the additional property that only one bit changes per increment. See [Flow Control and FIFOs](../03_Frontend_RTL_and_Verification/15_Flow_Control_and_FIFOs.md).

---

## 7. Structure and encoding: the choices that move $C$ and $\alpha$ together

These are smaller wins individually, but they are decisions you can only make at RTL — synthesis cannot re-encode your state machine across a functional boundary or narrow your bus.

### 7.1 FSM encoding

| Encoding | Bits for $S$ states | Toggles per transition | Next-state logic | Choose when |
|---|---|---|---|---|
| Binary | $\lceil \log_2 S \rceil$ | 1–$\log_2 S$ (avg ~$\log_2 S / 2$) | deeper decode | many states, few flops available, state register is wide and shared |
| One-hot | $S$ | exactly 2 | shallow, fast | $S \lesssim 16$, speed matters, and the state bits *are* the enables |
| Gray | $\lceil \log_2 S \rceil$ | exactly 1 — but only along the coded sequence | more complex if transitions are irregular | counters and linear sequences, CDC pointers |

An eight-state one-hot controller clocks eight flops and changes two state bits on a transition between distinct states. Binary encoding uses three flops and changes one to three bits. A one-hot state bit can directly enable a large datapath, avoiding a late decode. The useful comparison includes clock load, decode glitches, enable timing and the activity of the controlled datapath.

### 7.2 Counters

**Count only the transitions you need.** A binary counter increments its upper bits only when the lower bits wrap. Split a 32-bit timer into an 8-bit low part and a 24-bit high part. During continuous counting the high part needs an update once per 256 cycles. A clock gate can suppress the other 255 clock pulses to those registers. Include reset and explicit loads in the enable logic, and measure the gate’s own cost.

Use a registered Gray count when the receiver needs a pointer with only one bit changing per increment. Use a maximal-length linear feedback shift register (LFSR) if any order of $2^n-1$ nonzero patterns will do. Neither choice guarantees lower total power. Check the logic generating the sequence as well as the stored bits.

### 7.3 Muxing and shifting

A barrel shifter built as $\log_2 W$ stages of 2:1 muxes toggles every stage on every shift-amount change; the intermediate stages glitch heavily because their selects arrive at different times. If the shift amount is stable for many cycles (a format converter, a fixed alignment), register the amount. If only a few shift amounts are ever used, a one-hot mux of precomputed shifts is both faster and quieter. And a mux tree fed by a *registered* one-hot select is the low-glitch canonical form, because exactly one path is enabled and the select does not move mid-cycle.

### 7.4 Precision and value-aware tricks

- **Carry the narrow value.** Do arithmetic at the width the data needs, not the width of the bus.
- **Zero/one shortcuts.** `x * 0`, `x * 1`, `x + 0` are extremely common in real workloads (sparse tensors, masked pixels, padded sequences). Detecting them costs a comparator and skips the whole operation — see §5.6 and, at architecture scale, [Sparsity, Quantization and Compression](../01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/02_Sparsity_Quantization_and_Compression.md).
- **Mixed precision as an enable.** When a unit supports FP32 and FP16, the upper datapath should be *isolated*, not merely unused, in FP16 mode. This is a mode enable (§2.1d) and is often worth more than any leaf gating in the same unit.

### 7.5 Interconnect

Long buses are capacitance you chose. The RTL-visible levers: send `valid`-qualified data and hold the bus stable when invalid (never drive don't-care patterns onto a long bus); prefer narrow-and-fast to wide-and-slow when the wire is long; register long routes rather than letting a glitchy signal propagate the full distance; and, for genuinely wide off-block buses, consider bus-invert coding, whose construction and worst-case bound are in [04 §7](04_Power_Reduction_Techniques.md). Address buses are the special case where sequential access means gray-like locality already exists — do not destroy it with an address scramble unless banking requires it.

---

## 8. The RTL power feedback loop: measuring what you just claimed

**Test the predicted saving.** Run the same transaction trace with and without the RTL change. Verify identical results first. Then compare clock pulses, payload transitions and energy per completed transaction over the same interval. A lower power reading could simply mean the revised block did less work.

### 8.1 The chain

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    RTL["RTL"]:::a
    SIM["simulation of a<br/>representative workload<br/>(not a directed test)"]:::a
    ACT["activity file<br/>FSDB / VCD / SAIF"]:::b
    PWR["RTL power tool<br/>(quick synthesis inside)"]:::c
    REP["reports:<br/>per-module power,<br/>CGE, wasted toggles"]:::d
    FIX["change the RTL"]:::e
    RTL --> SIM --> ACT --> PWR --> REP --> FIX --> RTL
    classDef a fill:#bae6fd,stroke:#0369a1,color:#000
    classDef b fill:#e5e7eb,stroke:#4b5563,color:#000
    classDef c fill:#bbf7d0,stroke:#15803d,color:#000
    classDef d fill:#fde68a,stroke:#b45309,color:#000
    classDef e fill:#fecaca,stroke:#b91c1c,color:#000
```

The tools in the middle box are RTL power estimators — Ansys **PowerArtist**, Synopsys **PrimePower** (RTL mode) / **SpyGlass Power**, Cadence **Joules** — all of which do a fast synthesis internally so they can attribute power to gates while still reporting it against RTL line numbers. Accuracy versus gate-level signoff is typically **±15–20 %** on absolute power and much better than that on *relative* comparisons, which is all you need: the loop's job is to rank your options, not to sign anything off. Signoff lives in [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md).

Two controls make the comparison meaningful.

- **The stimulus is the experiment.** Power measured on a directed unit test is meaningless — directed tests have unrepresentative idle patterns in both directions. Use a real workload window: a frame of graphics, a few hundred inference tokens, a benchmark kernel, captured from emulation if the window needs to be long. [Block Activity](02_Block_Activity_and_Power.md) §9 covers the annotation formats and the coverage question ("does this window represent anything?").
- **SAIF averages, FSDB/VCD keeps time.** A SAIF file carries per-signal toggle rates and static probabilities for a window — compact, and enough for average power. If you need *peak* power or want to see a specific phase, you need the time-resolved dump. Use SAIF for the weekly regression, FSDB for debugging a specific hotspot.

### 8.2 Reading the reports: the three numbers that matter

**Clock-gating efficiency, per gate.** Not the block average — the *distribution*. The block average hides the two pathologies: a handful of huge gates with $CGE \approx 0$ (an enable that is always true, i.e. an ICG that costs area and saves nothing) and a long tail of tiny gates below break-even. Sort by $N \times (1 - CGE)$ to find the flops that are still clocking for nothing.

**Gated-flop coverage** counts registers behind a gate. **Gating efficiency** counts clock pulses suppressed on a workload. A bank may be fully covered yet save almost nothing if the gate is open throughout the busy phase.

| Report observation | Likely explanation | Evidence that separates the causes |
|---|---|---|
| High coverage, low $CGE$ | The workload needs continuous updates or the enable is too broad. | Actual writes, stalls and enable trace for the heaviest branch |
| High $CGE$, little power change | The gate drives a light load or most clock buffers sit upstream. | Post-CTS capacitance on both sides of the gate |
| Many identical writes | The register reloads unchanged data. | Comparator switching and timing cost versus avoidable register clock energy |
| Low useful activity, high datapath power | Operands change while results are discarded, or paths glitch. | Timed transitions at inputs and internal nodes, aligned with result consumption |

### 8.3 Power lint, and what it is good for

RTL power lint (SpyGlass Power, and the equivalent rule decks in the other tools) is a *static* checker: no stimulus, no activity, just structural rules — "this register has an enable expressed as a mux," "this memory's CE is tied high," "this bus is driven with don't-cares," "this arithmetic unit's operands are not isolated and its output is muxed away." It finds opportunities and coding-style violations quickly and cheaply, and it finds nothing about how *often* anything happens. Run lint first because it is free; then run the activity-based loop, because only it can tell you which lint finding is worth 3 mW and which is worth 30 µW.

### 8.4 A workflow with a target

1. Get the decomposition (§1.2) from one representative window. Decide which term you are attacking.
2. Run power lint; fix the free structural findings.
3. Build the enable-quality table (§2.3) for the top 10 register groups by flop count.
4. Implement L1 and L2 gating first (§4) — biggest per-cell payoff, and it changes the tree, so do it before tuning leaves.
5. Re-measure. Compare against the *predicted* saving; investigate every discrepancy larger than about 20 %, because a gate that did not deliver is usually a gate whose enable is not what you thought.
6. Then data gating on the units the report says are large and idle (§5), then memory (§6), then structure (§7).
7. Re-run functional regression and lint after every step — a gating change is a design change, and the most common way to lose a week is to discover at the end that step 4 broke a corner case.

---

## 9. What gated RTL does to the rest of the flow

A gating change affects timing, the physical tree, scan access, clock crossings and equivalence. Each discipline observes a different failure mode.

### 9.1 STA: the clock-gating check

Check the timing report for paths ending at the **enable pin** of each integrated gate. For the latch in §2.2 both checks reference the rising edge. Inspect two things.

- Expand the launch and gate clocks and confirm the expected edge pairing. Look for long decode paths, large enable fanout and clock skew. Recheck each copy if CTS clones the gate.
- Trace the source clock through the gate to the receiving flops. A recognized same-frequency gate can propagate its master clock automatically. If the waveform changes or the tool cannot infer it, supply the required clock definition. Review unconstrained endpoints and clock coverage. See [Constraints (SDC)](../04_Synthesis/02_Constraints_SDC.md).

### 9.2 CTS: the gated clock is a tree with a hole in it

Clock tree synthesis must balance skew across a tree that now has ICGs in it, and an ICG is both a delay element and a *load* — its own clock pin toggles even when it is gating. Three effects the RTL author caused:

- **Skew across the gate.** Flops below an ICG and flops beside it are on different paths; CTS must balance them, which usually means buffering the un-gated side to match the ICG's insertion delay — capacitance you added by gating.
- **ICG cloning.** If one ICG drives 2000 flops spread across the block, CTS will clone it into several, each with its own copy of the enable. Your one enable net becomes several; its timing must hold for all of them.
- **Where the ICG is placed** determines how much of the tree it actually stops. This is CTS's decision, informed by your hierarchy. Root gating (§4.3) only pays if the physical tree agrees with the logical one. See [Clock Tree Synthesis](../05_Backend_Physical_Design/05_Clock_Tree_Synthesis.md).

### 9.3 DFT

Covered as a contract in §3.6. The two failure modes to be able to name: **shift** breaks if `test_en` is missing (0 % coverage, caught immediately), and **capture** coverage degrades if enables are driven by unscanned logic (caught late, in the ATPG coverage report, and expensive to fix). The third, quieter one: **shift power** is often the design's true peak, which is why low-power ATPG and staggered scan-chain enables exist.

### 9.4 CDC and RDC

- **A gated clock is still a clock domain.** A signal crossing from a gated domain to an always-on one must be synchronized as usual — and, worse, the source domain may be *stopped*, so a pulse-based crossing can be missed entirely. Use a level/handshake crossing (or an async FIFO) across any boundary where one side can stop.
- **Never clock a synchronizer with a gated clock** whose gate depends on the very signal being synchronized. That is the §2.4 deadlock wearing a CDC hat, and it is one of the most common real bugs in power-managed designs.
- **Enables that cross domains** must be synchronized before they reach the ICG, and must be glitch-free after synchronization (a 2-flop synchronizer output is, which is why the enable should be synchronized *as a level* and used directly, not recombined with other domain signals afterwards).
- **RDC (reset-domain crossing)** matters because a gated block that is reset while its neighbours are not creates exactly the reset-domain crossing that [Lint, CDC, RDC Signoff](../03_Frontend_RTL_and_Verification/07_Lint_CDC_RDC_Signoff.md) exists to find.

### 9.5 Equivalence checking: the line between LEC and SLEC

The appropriate proof depends on whether the optimization changes any register values.

- **Combinational clock gating** — an enable that is a function of the *current* cycle's inputs and state, gating a register that would otherwise reload the same value — is provably equivalent to the ungated design cycle by cycle. Standard combinational **LEC** (Formality, Conformal) handles it, because the tool models the ICG and proves the next-state functions identical. This covers everything in §§2.1a–d.
- **Sequential / ODC gating** — an enable justified by "nobody will read this value" — genuinely produces different register contents on some cycles. LEC will report a mismatch, and it will be right. Proving it needs **SLEC** (sequential logic equivalence checking), which proves the two designs agree on *observable outputs over time* rather than state-by-state, and which costs orders of magnitude more compute and needs a stated observation boundary and latency.

The practical rule: **if your enable makes a register hold a value the ungated design would have changed, you have signed up for SLEC.** Decide that before writing the code, not when LEC fails the night before the handoff. [Formal Verification](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md) has the machinery.

---

## 10. Failure catalogue

Fourteen bugs that reach real designs. For each: what you see, why, and the fix.

| # | Symptom | Root cause | Fix |
|---|---|---|---|
| 1 | Block hangs after going idle; never wakes | Enable derived entirely from registers inside the gated group (§2.4) | Wake path from ungated logic; add the liveness assertion |
| 2 | Random functional failures at speed, fine in simulation | Hand-built `assign gclk = clk & en` — runt pulses | `prj_clk_gate`; ban the construct in lint |
| 3 | 0 % scan coverage; ATPG patterns all fail | `test_en` not ORed into the ICG enable | §3.3 wrapper |
| 4 | Block never leaves reset | Reset synchronizer clocked by a gated clock | Reset synchronizers on the free-running clock |
| 5 | Flops come out of reset with X, cleared much later | Gates closed during reset + a flop without async reset (§3.5 School B) | Force gates open during reset, or give every flop a reset |
| 6 | $CGE$ report shows 0.02 on the biggest gate | Enable is effectively always true — the "idle" condition never happens in the real workload | Re-derive the enable from a real trace; possibly delete the gate |
| 7 | Power went *up* after adding gating | Many sub-break-even gates, or a masked wide bus that now toggles at every idle/active boundary (§5.1) | Raise `minimum_bitwidth`; switch masking to hold |
| 8 | Timing fails on paths ending at a latch enable pin | Clock-gating check; enable arrives too late | Pipeline or widen the enable (§4.3) |
| 9 | LEC mismatch on a register that "should be equivalent" | ODC/sequential gating (§9.5) | SLEC, or revert to a combinational enable |
| 10 | Stale value used after a rare event | Enable forgot an update path (error status, sticky bit, debug write) | Enumerate *all* writers of the register when deriving the enable |
| 11 | Metastability / missed pulses after a block sleeps | Pulse-based CDC out of a domain whose clock stops | Level/handshake crossing; never pulse across a stoppable boundary |
| 12 | Gate-level sim shows X where RTL sim was clean | ICG modelled as a plain AND in RTL, so the enable glitch was invisible | Latch-based behavioural model + the enable-stability assertion (§3.3) |
| 13 | Memory power dominates and does not respond to gating | `ce` tied high; reads discarded on stalls (§6.1) | Qualify `ce` with the consumption condition |
| 14 | Peak power / IR event at wake | Thousands of flops ungate on one edge (and reset School A makes it worse) | Stagger the enable across sub-groups by a few cycles; see [07 §6](07_Power_Gating_Retention_and_Wake_Sequencing.md) for the same idea at rail scale |

Entry 14 is worth dwelling on, because it is where RTL meets power integrity: a block-level ICG that opens for 10 000 flops simultaneously creates a $di/dt$ event on the rail, and the fix is an RTL one — split the enable into 4–8 sub-enables released on successive cycles. The mechanism is identical to the daisy-chained power-switch turn-on of [Power Gating](07_Power_Gating_Retention_and_Wake_Sequencing.md) §6, one abstraction level up.

---

## 11. What a low-power RTL review establishes

| Proposed change | Correctness condition | Evidence of a benefit |
|---|---|---|
| Shared clock gate | Every writer, including reset, debug and error handling, can update the bank. Wake remains reachable and scan can override the gate. | Mapped gate fanout, enable timing and suppressed clock energy after routing |
| Operand isolation | No consumer needs the discarded result, including replay and bypass paths. | Timed changes avoided at the unit inputs after including control activity |
| Memory enable | The intended address, byte mask and chip enable reach the macro on the same access edge. | Physical bank accesses avoided at equal completed work |
| Skipped update to unobserved state | A later use cannot expose the old contents. | Sequential equivalence at the defined outputs and energy saved on representative traces |

A timing, scan or functional regression can veto an otherwise profitable change. A gate that saves energy on a directed idle trace may add energy on a workload that keeps it open.

---

## Estimates and design rules

The numbers below are illustrative inputs for early estimates. Replace them with values from the selected library, mapped design and measured workload. Rank changes by the energy they save at the required throughput.

| Quantity | Estimate or measurement | Why it matters |
|---|---|---|
| Clock network share of block dynamic power | Clock power divided by total dynamic power | Bounds savings from suppressing local clock activity |
| Clock capacitance per flop, $C_{clk/FF}$ | 5–18 fF (use **10 fF** to plan) | turns a flop count into milliwatts |
| ICG area | ~1–1.5× a D flip-flop (16–24 transistors) | why tiny gates lose |
| ICG's own clock load | ~1–2 flops, never recovered | sets the break-even |
| Clock-gating break-even | $N \gtrsim 2 / CGE$ flops | 4 flops at $CGE$ = 0.5; 20 at $CGE$ = 0.1 |
| Net effect of gating | Compare energy per task before and after mapping | Include gates, control logic and changed clock routing |
| Gated-flop coverage | Gated registers divided by eligible registers | Count how many registers a gate can stop |
| Gating efficiency | Suppressed pulses divided by available pulses | Weight by branch load when estimating energy |
| Opportunity at RTL | Compare matched workloads and equivalent outputs | Separate changes in activity from changes in implementation |
| Glitch share of combinational power (advanced node, wide arithmetic) | 20–40 % | why isolation and pipelining pay twice |
| Operand isolation break-even | width $\gtrsim$ 16 b **and** genuine-use duty $\lesssim$ 10–20 % | when the gating layer pays for itself |
| SRAM access energy, small (few KB) / large (100s KB) | ~1–5 pJ / ~10–50 pJ | a memory access $\approx$ tens of ALU ops |
| 32-bit integer op energy (advanced node) | ~0.1–1 pJ | the comparison baseline |
| GPU register file share of shader-core dynamic | 15–20 % | why RF banking and reuse are first-class |
| Enable path budget | Edge separation plus gate clock arrival minus launch clock arrival, cell delays and margin | Read the gating report at the actual cell (§2.2). |
| Scan-shift toggle rate | 30–50 %, clocks 100 % on | test mode is often the true peak |
| RTL power tool accuracy vs gate-level | ±15–20 % absolute, much better relative | good enough to rank, not to sign off |

---

## RTL implementation cases

### Register updates and a shared clock

In a clocked process, `data_q <= wr_en ? wr_data : data_q;` and `if (wr_en) data_q <= wr_data;` both describe a conditional update. A synthesizer may recognize the same enable in either form. The gate report identifies whether the mapped bank shares an ICG. The clock-tree report shows its actual fanout after cloning. Scan access and equivalence with the test override inactive remain separate requirements.

### A two-level clock tree with an idle timeout

A block stays enabled across short gaps so a brief stall does not shut down the whole clock branch. A second gate can still stop the pipeline during the gap. The free-running clock drives both enable registers. The parent gate must stay open while work is in flight, and an arriving request must remain pending until the pipeline can accept it.

```systemverilog
module blk_clk_ctrl #(parameter int IDLE_HOLD = 8) (
  input  logic clk_free_i,      // never gated
  input  logic rst_n_i,         // already synchronized to clk_free_i
  input  logic scan_en_i,
  input  logic cfg_blk_en_i,    // L1: static mode bit, already CDC-synced
  input  logic work_seen_i,     // includes pending wake, pipeline work and outstanding responses
  input  logic pipe_valid_i,    // L2: this pipeline has data in flight
  output logic clk_l1_o,        // block clock
  output logic clk_l2_o         // pipeline clock (below L1)
);
  // --- L1: mode gate with hysteresis, so the biggest gate cannot chatter ---
  logic [$clog2(IDLE_HOLD+1)-1:0] idle_cnt_q;
  always_ff @(posedge clk_free_i or negedge rst_n_i) begin
    if (!rst_n_i)              idle_cnt_q <= '0;
    else if (work_seen_i)      idle_cnt_q <= '0;
    else if (idle_cnt_q != IDLE_HOLD[$bits(idle_cnt_q)-1:0])
                               idle_cnt_q <= idle_cnt_q + 1'b1;
  end

  logic l1_en_q;
  always_ff @(posedge clk_free_i or negedge rst_n_i) begin
    if (!rst_n_i) l1_en_q <= 1'b1;              // open out of reset
    else          l1_en_q <= cfg_blk_en_i &
                             (work_seen_i | (idle_cnt_q != IDLE_HOLD[$bits(idle_cnt_q)-1:0]));
  end

  prj_clk_gate u_l1 (.clk_i(clk_free_i), .en_i(l1_en_q),
                     .test_en_i(scan_en_i), .clk_o(clk_l1_o));

  // --- L2: pipeline gate, below L1. Registered on the FREE clock so that the
  //     enable keeps updating even while L1 is closed (no §2.4 deadlock).
  logic l2_en_q;
  always_ff @(posedge clk_free_i or negedge rst_n_i) begin
    if (!rst_n_i) l2_en_q <= 1'b0;
    else          l2_en_q <= pipe_valid_i | work_seen_i;
  end

  prj_clk_gate u_l2 (.clk_i(clk_l1_o), .en_i(l2_en_q),
                     .test_en_i(scan_en_i), .clk_o(clk_l2_o));
endmodule
```

At reset the block gate opens and the pipeline gate closes. A request visible on the free-running clock can reopen both. The timeout counter saturates after `IDLE_HOLD` quiet ticks. The registered parent enable sees the saturated value on the next tick. The configuration controller may clear `cfg_blk_en_i` only after the block drains, since that bit overrides even a pending request. A stopped block cannot generate its own first wake edge.

### A configuration enable crosses clock domains

The APB configuration register holds a level long enough for a free-running core clock to sample it. Two synchronizer stages reduce the risk of metastability propagating into the feature enable.

```systemverilog
// The enable is a LEVEL. Synchronize it as a level, then use it directly.
// Do not recombine it with other signals between the synchronizer and the ICG
// unless that combination is itself glitch-safe: whatever drives the ICG must
// be stable, and the ICG's own latch only protects the high phase.
logic cfg_en_meta, cfg_en_sync;
always_ff @(posedge clk_core or negedge rst_n_core) begin
  if (!rst_n_core) {cfg_en_sync, cfg_en_meta} <= 2'b11;   // safe default: ON
  else             {cfg_en_sync, cfg_en_meta} <= {cfg_en_meta, cfg_apb_en};
end

prj_clk_gate u_cfg (.clk_i(clk_core), .en_i(cfg_en_sync),
                    .test_en_i(scan_en), .clk_o(clk_feature));
```

Reset initializes both stages high so the feature can initialize. A short pulse from APB could fall between core samples. If software needs confirmation that the feature has actually stopped, a request and acknowledge handshake on live control logic must also account for outstanding work. See [Runtime Power Management §4](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md).

### A monitor repeatedly writes the same status

A 64-bit status register receives a valid update on most cycles, but the monitored value rarely changes. Comparing the new and old words can suppress redundant register clocks.

```systemverilog
// XOR self-gating: clock the register only when the value actually differs.
// Cost: a 64-bit comparator (an XOR bank + OR reduction) on the enable path.
logic value_changed;
assign value_changed = |(status_d ^ status_q);

always_ff @(posedge clk or negedge rst_n) begin
  if (!rst_n)                            status_q <= '0;
  else if (mon_valid & value_changed)    status_q <= status_d;
end
```

An identical write already leaves the register outputs unchanged. The opportunity is in clock distribution and internal register activity. For a bank updated on every cycle with a change fraction $r$, the gross saving is about $(1-r)64C_{\rm clk/FF}V^2$ per cycle if a gate is actually inferred. The comparator, gate and enable wires consume energy too. A late `status_d` can make the comparison miss the gating check.

### A multiplier sees invalid operands

A 32 × 32 multiplier computes valid results on 15% of cycles. Holding its input operands between requests can avoid both idle changes and transitions to zero at burst boundaries. The valid pipeline must continue to indicate which results are meaningful. With level-sensitive isolation, the inputs may change as soon as the next valid interval opens. An assertion requiring stability at the next clock edge even after valid returns would reject that legal transition.

A correct comparison checks each valid result against the accepted operands at the specified latency. A timed trace reveals switching between sample edges, which a clocked stability assertion can miss. Latch timing and transparency also matter if the multiplier limits the clock period.

### A synchronous SRAM reads the wrong address

Assume a one-cycle SRAM accepts its address and active-high enable together on a rising edge. Tying the enable high reads every cycle, including bubbles. Qualifying the enable directly from a request while separately registering its address would instead read the previous address. In this example `req_ready` includes room for the returning result and the upstream interface holds a stalled request stable.

```systemverilog
assign sram_ce   = req_valid && req_ready;
assign sram_addr = req_addr;
always_ff @(posedge clk or negedge rst_n)
  if (!rst_n) read_return_valid <= 1'b0;
  else        read_return_valid <= sram_ce;
```

The valid bit identifies a returning read. A downstream stall requires reserved buffering for that response. Registering the address and enable together is another option if the pipeline can absorb the extra cycle. The idle address wires may still toggle with the direct connection.

### A banked register file under divergence

A four-bank register file serves 32 lanes. A bank select and the warp mask can suppress unnecessary reads if the memory implementation exposes the corresponding enables.

```systemverilog
module rf_bank_ctrl #(parameter int LANES = 32, parameter int BANKS = 4) (
  input  logic                    rd_req_i,
  input  logic [$clog2(BANKS)-1:0] rd_bank_i,
  input  logic [LANES-1:0]        active_mask_i,   // warp execution mask
  output logic [BANKS-1:0]        bank_ce_o,
  output logic [LANES-1:0]        lane_ce_o
);
  // One bank, not all four: the decoder IS the power optimization.
  always_comb begin
    bank_ce_o = '0;
    if (rd_req_i && (|active_mask_i)) bank_ce_o[rd_bank_i] = 1'b1;
  end
  // Physical savings depend on how these lane enables map to array slices.
  assign lane_ce_o = {LANES{rd_req_i}} & active_mask_i;
endmodule
```

An empty mask suppresses the bank read. A four-lane mask requests four results, but a macro with one enable per eight-lane slice may still read four slices if the active lanes are scattered. The physical bank enables and data placement determine the actual saving.

### Quiescing before clock removal

A power controller requests a stop by driving `QREQn` low. Suppose a texture read is outstanding. If the block cannot drain before stopping, it asserts `QDENY` and keeps running. It holds the refusal until the controller withdraws the request, then clears `QDENY`. A one-cycle refusal pulse could be missed by the controller.

On acceptance, the block prevents further arrivals and drains queued work, outstanding responses and pipeline stages before lowering `QACCEPTn`. The controller can then stop the clock. The wake path has to remain live to restore clock service and complete the return handshake. [Runtime Power Management](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) and [AMBA Low-Power Interfaces](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/03_Transaction_Protocols/02_AMBA_Family_Signals_and_Low_Power_Interfaces.md) cover the signal ordering.

### A free-running timer with a slow upper half

A 32-bit timer must keep single-cycle resolution. The upper word changes only when the low word wraps, so a separate enable can stop most upper-register clocks.

```systemverilog
// Lower half toggles every cycle (unavoidable); upper half and its long carry
// chain move only on wrap — so gate them.
logic [15:0] lo_q, hi_q;
logic        lo_wrap;

always_ff @(posedge clk or negedge rst_n)
  if (!rst_n) lo_q <= '0; else lo_q <= lo_q + 1'b1;

assign lo_wrap = &lo_q;                       // registered use below

always_ff @(posedge clk or negedge rst_n)
  if (!rst_n)          hi_q <= '0;
  else if (lo_wrap)    hi_q <= hi_q + 1'b1;   // ICG: 1/65536 duty
assign count = {hi_q, lo_q};
```

The upper half updates once every 65,536 cycles. Its clock saving depends on gate inference. The wrap detector must satisfy the gate’s timing check before the same edge that wraps the low half. Registering `lo_wrap` without changing the comparison would delay the carry by one cycle and return an incorrect count at the boundary.

### A multiplier stops responding after an idle interval

A hand-built `clk & en` gate can emit a short pulse if the enable changes during the high phase. Replacing it with an integrated gate addresses pulse formation but leaves a second failure if the register driving `en` sits behind the gate. Once it clears its own enable, it cannot clock in a wake request. The wake controller and reset release path need a clock source that remains available. Scan also needs a way to deliver the required pulses.

A separate result mux can hide a product from the output while both multiplier inputs continue switching. The mux select is safe as an operand enable only if it is available early enough and no later operation, bypass or replay needs that product.

### A texture unit exceeds its power budget

Suppose a texture unit consumes 1.2 times its allocation. Closing the gap requires saving one sixth of present power. If clocks contribute 33%, a clock-only change would need to remove just over half of all clock energy before overhead. With only one third of clock energy downstream of stoppable branches, the best possible saving is 11% of present power.

The remaining candidates depend on the frame trace. A high fraction of discarded cache accesses favors bank and way qualification. Frequent invalid arithmetic favors isolation at the filter inputs. A fair comparison holds completed requests, frame time and image quality fixed and includes the routed control cost. If the gap remains, [domain partitioning](03_Low_Power_Architecture_and_Domain_Partitioning.md) or a different memory organization may be necessary.

---

## Design trade-offs

**1. Is this gate worth inserting?**

A 6-flop register group has an enable that is false 20 % of the time. $C_{clk/FF} = 10$ fF; the ICG presents 2 flops of clock load.

The estimated saving is $0.2\times6\times10=12$ fF per cycle against 20 fF of overhead. At ten flops the model breaks even. Try combining registers only when their update conditions match. After mapping, check whether the tool split the bank and whether the estimated saving survives the enable routing.

**2. Block-level saving from a gating plan.**

A block has 20,000 flops at 1 GHz and 0.8 V. The early model assumed 10 fF per clock pin. A power report assigns 30% of 400 mW to the clock network. A proposal gates 80% of registers for 45% of cycles. Can the team claim 40 mW?

The early model predicts $20000\times10\,\mathrm{fF}\times0.8^2\times1\,\mathrm{GHz}=128$ mW at the pins alone. The report gives 120 mW for its clock category. Reconcile the two before claiming savings. Check whether the report assigns sequential internal power elsewhere, which clocks already stop, and what capacitance the extracted netlist uses.

Suppose the reconciled clock report identifies 80 mW downstream of the proposed gates, with uniform idle duty. The gross saving is $80\times0.45=36$ mW. Subtract new gate and enable power. Re-run after CTS with identical transactions to see whether the same groups remain idle and whether 40 mW is attainable.

**3. Serial versus parallel cache way access.**

A 4-way L2 with $E_{tag} = 2$ pJ per way and $E_{data} = 20$ pJ per way, 1 GHz, 30 % access rate.

For hits, parallel access costs $4(2)+4(20)=88$ pJ. Reading tags first costs $4(2)+20=28$ pJ. At 300 million hits/s the difference is 18 mW. Replay dependent loads as well as independent streams. If the extra hit cycle reduces throughput, compare joules per completed workload and tail latency. Measure miss and replay traffic separately.

**4. Enable timing budget.**

At 1 GHz a rising-edge source launches an enable for the next rising edge at a low-transparent ICG. The clock reaches the source at 350 ps and the gate at 100 ps. Allow 80 ps for clock-to-Q, 60 ps for gate setup and 100 ps for uncertainty. The routed enable path takes 570 ps.

The budget is $1000+100-350-80-60-100=510$ ps, so setup fails by 60 ps. A trial placement that delays the gate clock to 200 ps would leave 610 ps if the enable path stayed unchanged. Re-extract both paths, check hold, and compare against simplifying the decode. No clock pulse may be lost on a required write.

**5. Mask or hold?**

A 32-bit operand bus feeds a unit idle 70 % of the time, in bursts averaging 3 idle cycles. Bus data toggles ~50 % of bits per cycle when live.

Assume independent uniformly distributed valid operands. Holding the last word costs an expected 16 changes from that word to the next. Masking to zero costs 16 on entry and another 16 on exit. That is **16 additional changes per idle burst**. At $0.7/3$ bursts per cycle, masking adds about 3.7 data-bit transitions per cycle relative to holding. With 30-cycle bursts the difference shrinks to 0.37.

Compare the hold and mask cells after mapping. Replay short and long gaps with the same valid words. Include enable fanout, internal power and output timing. Long bursts reduce the relative boundary cost, but the data counts alone cannot choose a circuit.

---

## Design check

The multiplier can still switch internally. Compare operand isolation against the added gating cost and verify that every consumed result is unchanged.

**Read next**

- [Power-Aware Verification and UPF Checking](10_Power_Aware_Verification_and_UPF_Checking.md) (how everything written here is *proved*, including the gating equivalence and the X-free boundary this page only promises)
- [Low Power in CPU, GPU, and NPU](11_Low_Power_in_CPU_GPU_and_NPU.md) (which of these patterns actually pays in each architecture, with the per-engine numbers)
- [UPF/CPF Power Intent](05_UPF_and_CPF_Power_Intent.md) (the intent file that declares the domains your RTL must not fight)
- [Synthesis and Optimization](../04_Synthesis/01_Synthesis_and_Optimization.md) and [Synthesis Flow and QoR Closure](../04_Synthesis/04_Synthesis_Flow_and_QoR_Closure.md) (the tool that turns `if (en)` into a cell)
- [STA](../06_Signoff/01_STA.md) (the clock-gating check the enable path must pass)
- [DFT and ATPG](../06_Signoff/02_DFT_and_ATPG.md) (why every ICG has a test port)

## Cross-references

- **Down the stack (what this page spends):** [Power Reduction Techniques](04_Power_Reduction_Techniques.md) — the ICG derived from the glitch requirement, the $CGE$ saving law, the granularity trade, and the operand-isolation break-even that §§3–5 apply. [Power Fundamentals](01_Power_Fundamentals.md) — the $\alpha C V^2 f$ split and the clock-tree share that make the clock the first target. [Block Activity and Power](02_Block_Activity_and_Power.md) — glitch power, the occupancy-to-$\alpha$ conversion, and the SAIF/FSDB annotation mechanics behind §8. [CMOS Fundamentals](../00_Fundamentals/01_CMOS_Fundamentals.md) and [Memory Circuits](../00_Fundamentals/06_Memory_Circuits_and_Technologies.md) — the latch, the ICG's internals, and where an SRAM access spends its energy.
- **Up the stack (what proves and consumes this page):** [Power-Aware Verification and UPF Checking](10_Power_Aware_Verification_and_UPF_Checking.md) — how gating equivalence, isolation, and the X-free boundary are actually proved; the verification cost of every ODC enable promised here. [Low Power in CPU, GPU, and NPU](11_Low_Power_in_CPU_GPU_and_NPU.md) — which of these patterns pays in which engine, with per-architecture numbers. [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) — controller behavior and Q-Channel and P-Channel handshakes. [Power Gating, Retention and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) — the rail-level version of §10's staggered-wake problem, and the isolation cells that §5's data gating anticipates in RTL. [UPF/CPF Power Intent](05_UPF_and_CPF_Power_Intent.md) — the intent file whose domains this RTL must respect.
- **Sideways (the flow you hand this to):** [Synthesis and Optimization](../04_Synthesis/01_Synthesis_and_Optimization.md) and [Synthesis Flow and QoR Closure](../04_Synthesis/04_Synthesis_Flow_and_QoR_Closure.md) — ICG inference, gate merging, and the `set_clock_gating_style` knobs. [Constraints (SDC)](../04_Synthesis/02_Constraints_SDC.md) and [STA](../06_Signoff/01_STA.md) — generated clocks and the clock-gating check. [Clock Tree Synthesis](../05_Backend_Physical_Design/05_Clock_Tree_Synthesis.md) — ICG placement, cloning, and gated-branch skew. [DFT and ATPG](../06_Signoff/02_DFT_and_ATPG.md) — the test-enable contract and shift power. [Async Design and CDC](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md) and [Lint, CDC, RDC Signoff](../03_Frontend_RTL_and_Verification/07_Lint_CDC_RDC_Signoff.md) — stoppable-clock crossings and reset-domain crossings. [Formal Verification](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md) — LEC versus SLEC for sequential gating. [RTL Design Patterns](../03_Frontend_RTL_and_Verification/14_RTL_Design_Patterns.md) and [Flow Control and FIFOs](../03_Frontend_RTL_and_Verification/15_Flow_Control_and_FIFOs.md) — the non-power baseline for the structures gated here.
- **Related questions** — [Power and Low-Power Questions](../interview_prep/02_Power_and_Low_Power_Questions.md), [RTL Coding Questions](../interview_prep/08_RTL_Coding_Questions.md), [Digital-IC Frontend Interview Bank](../interview_prep/10_Digital_IC_Frontend_Interview_Bank.md).

---

## References

1. M. Keating, D. Flynn, R. Aitken, A. Gibbons, K. Shi, *Low Power Methodology Manual: For System-on-Chip Design*, Springer, 2007. The industry reference for RTL clock-gating style, gating hierarchy, and the ICG/DFT contract of §3.6.
2. J. Rabaey, *Low Power Design Essentials*, Springer, 2009. Chapters on activity reduction, operand isolation, and encoding behind §§5 and 7.
3. L. Benini and G. De Micheli, "Automatic Synthesis of Low-Power Gated-Clock Finite-State Machines," *IEEE TCAD*, 1996. The origin of automatic enable extraction and the ODC-based gating of §2.1(e).
4. Q. Wu, M. Pedram, and X. Wu, "Clock-Gating and Its Application to Low Power Design of Sequential Circuits," *IEEE TCAS-I*, 2000. The formal treatment of gating-condition derivation and correctness.
5. A. Chandrakasan, S. Sheng, and R. Brodersen, "Low-Power CMOS Digital Design," *IEEE JSSC*, 1992. The activity/capacitance framing that §1 restates as the RTL knob list.
6. C. Piguet (ed.), *Low-Power Electronics Design*, CRC Press, 2004. Encoding, counters, and bus-level techniques of §7.
7. S. Devadas and S. Malik, "A Survey of Optimization Techniques Targeting Low Power VLSI Circuits," *DAC*, 1995. The classification this page's knob list follows.
8. IEEE Std 1801, *Standard for Design and Verification of Low-Power, Energy-Aware Electronic Systems* (UPF). The intent side of the boundary this page stops at; see [05](05_UPF_and_CPF_Power_Intent.md).
9. V. Sze, Y.-H. Chen, T.-J. Yang, and J. Emer, "Efficient Processing of Deep Neural Networks: A Tutorial and Survey," *Proceedings of the IEEE*, 2017. The memory-versus-compute energy ratios quoted in §6.1 and the zero-skipping of §5.6.
10. M. Horowitz, "Computing's Energy Problem (and what we can do about it)," *ISSCC*, 2014. The per-operation and per-access energy figures used throughout §6.

---

← [Runtime voltage and frequency control](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) · [All chapters](../reference/Contents.md) · [Power-aware verification](10_Power_Aware_Verification_and_UPF_Checking.md) →
