# Static timing analysis — checking early and late arrivals

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Signoff](00_Index.md) · [Glossary](../reference/Glossary.md)

**A path has 40 ps setup margin and 10 ps hold margin. Can you delay capture by 20 ps?**

```mermaid
flowchart TD
    START["launch clock + startpoint"] --> CQ["clock-to-Q / input delay"]
    CQ --> DATA["modeled cell and net arcs"]
    DATA --> END["endpoint setup or hold check"]
    CAP["capture clock + uncertainty + skew"] --> REQ["required arrival time"]
    END --> ARR["data arrival time"]
    ARR --> SLACK["setup = required − late<br/>hold = early − required"]
    REQ --> SLACK
    CONS["SDC modes / exceptions / corners"] --> START
    CONS --> REQ
```

![A launch at the first rising edge changes D after a delay. The next rising edge captures it. This sketch omits clock skew.](../figures/timing/097-sta.svg)

At the first rising edge, the launch register samples its input. Its output changes after the clock-to-Q delay. The new value propagates through the logic to the capture register’s D input, where it must meet setup time before the next rising edge. The diagram assumes zero clock skew.

> **Prerequisites** · [Constraints SDC](../04_Synthesis/02_Constraints_SDC.md) (the clock, I/O, and exception constraints STA consumes), [PLL DLL and Clock Distribution](../03_Frontend_RTL_and_Verification/05_PLL_DLL_and_Clock_Distribution.md) (where clocks, jitter, and insertion delay come from), CMOS fundamentals (the FO4 delay yardstick).

---

## 0. The design problem

Launch one word on a clock edge. It must reach the next register before that register needs the new word. Yet it must arrive late enough for the same register to finish sampling the previous word. A faster path can therefore fix one check and break the other.

## 1. Read the sign before fixing the path

| Check | Requirement | Slack | Example |
|---|---|---|---|
| Setup | Latest arrival at or before deadline | required − latest | 950 − 910 = **+40 ps** |
| Hold | Earliest arrival at or after boundary | earliest − required | 90 − 80 = **+10 ps** |

![Delaying capture by 20 ps moves the setup deadline later and the hold boundary later. Setup passes and hold fails.](../figures/timing/slack.svg)

For an ordinary single-cycle path, delaying capture by 20 ps moves both requirements later. Setup improves to +60 ps and hold falls to −10 ps. Increasing the period can help setup, but leaves the same-edge hold failure in place. Compare the [report sign conventions](https://docs.amd.com/r/2024.2-English/ug906-vivado-design-analysis/Timing-Path-Summary-Header-Information).

## 2. How a timer evaluates a network

The timer builds a graph of pins, cell arcs and nets. Launch clocks and input delays seed arrival times. Capture relationships and output constraints seed required times. Graph propagation shares work across paths. Coverage depends on clocks, modes, timing exceptions, library arcs and parasitics. Audit unconstrained endpoints and disabled arcs before trusting the worst slack.

### 2.1 Block-based propagation is dynamic programming over the DAG

Give each arc $u\!\to\!v$ a delay $d(u,v)$. For setup, **actual arrival time** propagates *forward*, taking the worst incoming edge at each node; **required arrival time** propagates *backward*, taking the tightest outgoing constraint:

$$
\text{AAT}(v) \;=\; \max_{u \,\to\, v}\big(\text{AAT}(u) + d(u,v)\big),
\qquad
\text{RAT}(v) \;=\; \min_{v \,\to\, w}\big(\text{RAT}(w) - d(v,w)\big),
$$

For setup, subtract the forward arrival from the backward requirement. For hold, use minimum arrivals and maximum lower bounds, then reverse the subtraction.

**Try one merge.** At a two-input gate the incoming arrivals are 30 and 60 ps, with respective arc delays of 50 and 10 ps. The latest output is max(80, 70) = 80 ps. The earlier input dominates because its arc is slower. If the output is required at 95 ps, the input requirements are 45 and 85 ps. Input slacks are 15 and 25 ps, matching the output’s worst margin of 15 ps.

For one set of fixed delays on an acyclic graph, each pass visits each arc once. Real tools distinguish rise and fall, clocks, exceptions and analysis scenarios. A cell’s delay also depends on input slew and output load. A negative-unate arc, such as an inverter, pairs an input rise with an output fall. A non-unate arc, such as XOR, may require both polarities. See [library characterization](../04_Synthesis/03_Standard_Cell_Libraries_and_Characterization.md).

### 2.2 Graph-based and path-based analysis

At a merge, the latest arrival and worst slew can come from different predecessors. Propagating both together may create pessimism. Path-based analysis can recompute the actual sequence of slews and delays on a chosen path. It costs more work per path and cannot by itself prove functional sensitization.

Compare the same endpoint, polarity, corner, exception and clock treatment in both reports. If a violation disappears, identify which assumption changed before deciding to waive a repair. [OpenSTA](https://github.com/The-OpenROAD-Project/OpenSTA) provides an implementation to inspect.

---

## 3. Setup and hold from first principles

Everything so far computes arrival times. The *required* time — the constraint arrivals are checked against — comes from the two inequalities a flip-flop imposes. Derive them from what the flop physically needs.

Setup and hold specify when the data must remain stable relative to the active clock edge, under stated library conditions. A violation can cause a wrong capture, extra clock-to-Q delay or metastability. Real characterized constraints can be negative. Use the signed library entries in the equations below.

### 3.1 The setup inequality (max-delay)

Setup is a "too slow" check: the data launched this cycle must reach the capture flop before its next edge. Define, all in absolute time from a common clock-source edge at $t=0$:

- $T$ — clock period; the capture edge is at $t=T$.
- $t_{cq}$ — launch flop clock-to-Q delay.
- $t_{comb}$ — combinational data-path delay, Q→D.
- $t_{ci,L},\,t_{ci,C}$ — clock **insertion delays** (network latency) from source to the launch and capture flop clock pins.
- $t_{su}$ — capture flop setup time; $t_{unc}$ — clock uncertainty (jitter + margin, §4).

Latest data arrival at the capture D pin, and the time it is required by:

$$
a_{\max} = t_{ci,L} + t_{cq}^{\max} + t_{comb}^{\max},
\qquad
r = T + t_{ci,C} - t_{su} - t_{unc}.
$$

Subtract, and define **clock skew** $t_{skew} \equiv t_{ci,C} - t_{ci,L}$ (capture insertion minus launch insertion):

$$
\boxed{\,s_{setup} = T + t_{skew} - t_{cq}^{\max} - t_{comb}^{\max} - t_{su} - t_{unc}\,}
$$

Setting setup slack to zero gives this path’s period bound in the simplified single-cycle model.

$$
T_{\min} = t_{cq}^{\max} + t_{comb}^{\max} + t_{su} + t_{unc} - t_{skew},
\qquad f_{\max} = 1/T_{\min}.
$$

Setup is a **max-delay** check because the failure is lateness: STA uses the *slowest* data path against the *earliest* capture clock. Note the sign of skew — **positive skew helps setup** (a later capture edge grants the data more time).

### 3.2 The hold inequality (min-delay)

Hold is a "too fast" check, and its subtlety is that it is checked against the **same** capture edge that already sampled the *previous* cycle's data (at $t=0$, not $t=T$). The newly launched data must not race around and disturb what the flop is holding from that edge — so it must arrive *after* the hold window closes:

$$
a_{\min} = t_{ci,L} + t_{cq}^{\min} + t_{comb}^{\min},
\qquad
r_{hold} = t_{ci,C} + t_h + t_{unc,h}.
$$

Here the failure is earliness, so slack is arrival-minus-required:

$$
\boxed{\,s_{hold} = t_{cq}^{\min} + t_{comb}^{\min} - t_{skew} - t_h - t_{unc,h}\,}
$$

Two consequences that trip people up. First, **$T$ does not appear** — hold is independent of clock period, so *you cannot fix a hold violation by slowing the clock*; it is a race that must be fixed with delay (buffers on the short path). Second, **skew now subtracts**: positive skew *hurts* hold. Setup and hold pull on skew in opposite directions, which is the entire reason clock skew is a signed, double-edged quantity (§4.1).

Hold is a **min-delay** check: the *fastest* data path against the *latest* capture clock. This is the mirror of setup, and the opposition — max data/early clock for setup, min data/late clock for hold — is exactly what forces the opposite-direction clock derating that CPPR later has to correct (§4.3, §5).

### 3.3 A worked slack, both checks

One 1 GHz path, $T=1.0$ ns. Insertion delays $t_{ci,L}=0.40/0.35$, $t_{ci,C}=0.45/0.38$ (max/min); $t_{cq}=0.08/0.05$; $t_{comb}=0.35/0.15$; $t_{su}=0.05$, $t_h=0.02$; $t_{unc}=0.10$ (setup), $0.03$ (hold).

- **Setup** (late launch, early capture). Arrival is $0.40+0.08+0.35=0.83$ ns. Required time is $1.00+0.38-0.05-0.10=1.23$ ns. Slack is **+0.40 ns**.
- **Hold** (min data, late capture clock): $a=0.35+0.05+0.15=0.55$; $r=0.45+0.02+0.03=0.50$; $s_{hold}=+0.05$ ns. **Pass**, but tight — the classic profile: comfortable setup, marginal hold.

In the timing report, expand both clock branches before proposing a change. The setup view has 0.38 − 0.40 = −0.02 ns of skew. The hold view has 0.45 − 0.35 = +0.10 ns. Delaying capture another 60 ps would consume all 50 ps of hold slack and leave a 10 ps violation. Reject that change unless a minimum-delay repair also closes.

### 3.4 Recovery and removal

Asynchronous reset release has two timing checks. **Recovery** requires release sufficiently before the next active clock edge. **Removal** requires it sufficiently after the previous one. A violation can cause metastability or inconsistent startup. Synchronize release locally, then check the routed reset from the final synchronizer stage to each asynchronous reset pin. A broad false path can hide a slow reset branch.

---

## 4. Clocking realities: skew, jitter, insertion delay, and CPPR

§3 assumed the clock arrives at ideal times. It does not, and the corrections are where most real margin is won or lost.

### 4.1 Skew is signed and double-edged

Skew $t_{skew}=t_{ci,C}-t_{ci,L}$ entered setup with a $+$ and hold with a $-$. So the same physical clock imbalance that *buys* setup slack on a path *spends* hold slack on it. Clock-tree synthesis exploits this deliberately — **useful skew** intentionally delays a capture clock to hand setup margin to a critical stage — but it is a *zero-sum reshuffle*: the borrowed time is taken from the next stage and every affected path's hold must be re-verified. Skew is never "reduced to zero" for free; it is *scheduled*.

### 4.2 Jitter, uncertainty, and the ideal→propagated transition

**Jitter** is cycle-to-cycle movement of the clock edge (PLL phase noise, supply-droop-induced delay modulation from [Power Analysis and Signoff](../02_Power_and_Low_Power/06_Power_Analysis_and_Signoff.md)). STA cannot know the instantaneous edge, so it folds jitter — plus design margin — into **clock uncertainty** $t_{unc}$, subtracted from both setup and hold budgets (that is the $t_{unc}$ term in §3). Before the clock tree exists (**pre-CTS**), the clock is *ideal*: its latency is a single `set_clock_latency` number and uncertainty also absorbs an *estimate* of the not-yet-built skew. After CTS (**post-CTS**), `set_propagated_clock` switches to the real per-flop arrival times, skew becomes explicit per path, and uncertainty shrinks to jitter + a thin margin. **Insertion delay** — the source-to-flop clock latency itself — matters less for its magnitude than for how much of it is *shared*, which is the next point.

### 4.3 CPPR: don't derate the shared clock against itself

Here is where §3's opposite-direction derating creates artificial pessimism. Under on-chip variation (§5) setup derates the launch clock *late* and the capture clock *early*. But the launch and capture clock paths **share a common segment** from the root to their divergence point, built from the *same* physical buffers. That shared chain cannot be simultaneously late (as launch) and early (as capture). Applying opposite derates to it double-counts variation that physically cannot occur.

**Clock-path-pessimism removal** (CPPR, a.k.a. CRPR) credits it back. The credit is the OCV spread on the common segment:

$$
\text{CPPR} = t_{common}^{late} - t_{common}^{early},
$$

added to whichever side the analysis pessimized. Example: a common chain of 240 ps derated ±7% late/early to 256.8 / 223.2 ps yields **≈ 33.6 ps** recovered — enough to flip a marginal path from fail to pass. CPPR grows with common-path length and derate magnitude, which is one more reason to build clock trees that share insertion delay deep before diverging. It is computed automatically per path-pair; it appears as one line in every timing report and is often 20–40 % of the clock uncertainty. Conceptually it is the direct antidote to the setup/hold OCV split — the pessimism §3 and §5 create on the shared clock, handed back.

---

## 5. Variation and margin: OCV, AOCV, POCV, and corners

STA computes a worst case, but "worst case" over *what*? Silicon delay is not a number — it is a distribution over manufacturing variation, supply, temperature, and aging. Margins exist because we sign off *once*, on models, for *billions* of die we will never measure. The design axis is how *tightly* we model that distribution: loose models are simple and portable but waste slack (over-design, or false failures); tight models recover slack but cost characterization and runtime.

### 5.1 Within-die variation: OCV → AOCV → POCV, and the √N argument

**Flat OCV** multiplies every cell delay by a derate $(1\pm\delta)$ — launch/data late, capture early for setup, reversed for hold. Simple, but consider an $N$-stage path. Flat OCV's late bound is

$$
N\mu(1+\delta) = N\mu + \underbrace{N\mu\,\delta}_{\text{pessimism}},
$$

so its added margin grows **linearly in $N$**. Physical variation does not. If each stage delay is independent with mean $\mu$ and standard deviation $\sigma$, the path delay has mean $N\mu$ and — because *variances* add — standard deviation $\sigma\sqrt{N}$. The true $3\sigma$ late bound is

$$
N\mu + 3\sigma\sqrt{N},
$$

whose margin grows only as $\sqrt{N}$. The ratio of flat-OCV pessimism to real statistical margin therefore *diverges* with depth:

$$
\frac{N\mu\,\delta}{3\sigma\sqrt{N}} \;\propto\; \sqrt{N}.
$$

Deep paths are exactly where flat OCV over-margins most — and at 7 nm and below, where $\delta$ is large, that surplus pessimism will fail otherwise-good silicon. Two refinements close the gap:

- **AOCV (advanced OCV)** replaces the flat derate with a table **indexed by path depth** (and optionally physical span): depth 1 gets the full derate, depth 50 a small one — a lookup approximation of the $\sqrt{N}$ averaging.
- **POCV/SOCV (parametric/statistical OCV)** carries an explicit per-cell $\sigma$ and combines paths in root-sum-square, $\sigma_{path}=\sqrt{\sum_i \sigma_i^2}$ — which *is* the statistical model, and also handles reconvergence and slew statistically rather than by table. It recovers the most slack (tens of ps on deep paths) at the cost of per-cell sigma libraries and statistical propagation.

The trade-off is monotone: flat OCV (one number, most pessimistic) → AOCV (depth tables, characterization effort) → POCV (sigma libraries, most runtime, least pessimism). Advanced nodes force the move rightward because flat OCV's *linear* pessimism is no longer affordable.

### 5.2 Die-to-die variation: PVT corners and MCMM

Variation also spans slow/fast **process**, supply **voltage**, and **temperature** — the **PVT corners**, each a full library characterization. Traditionally setup is worst at slow-slow / low-V / high-T and hold at fast-fast / high-V / low-T, but at advanced nodes **temperature inversion** (cells slower when *cold*, because near-threshold the $V_{th}$ rise beats the mobility gain) breaks that monotonicity, so *both* temperature extremes must be checked for each. **MCMM** (multi-corner multi-mode) is the cross product of corners with functional **modes** (functional / scan / sleep), each combination a **scenario** carrying its own `.lib`, SPEF, and SDC.

This is the corners-vs-runtime trade-off in the raw: scenarios multiply into the tens for an SoC, each a multi-hour STA run, so signoff is a compute-farm job and teams prune aggressively to the *dominating* corner per check. **Statistical STA (SSTA)** promised to replace the corner grid with a single distribution-propagating run, but correlation modeling and tool/library support kept it from mainstream signoff; **POCV** is the pragmatic within-die piece that actually shipped, run *across* a reduced corner set rather than instead of it. Advanced nodes only push the count up (aging/NBTI derating, work-function variation, self-heating add dimensions at N3/N2).

---

## 6. Timing exceptions: false paths and multicycle paths

The clocks establish default timing relationships. Exceptions change which paths or edges are checked. Trace each exception to a functional requirement, verify its scope and inspect excluded endpoints. A wrong exception can hide a failure. See [constraints](../04_Synthesis/02_Constraints_SDC.md).

### 6.1 False paths — "never check this"

A **false path** is a structural connection that carries no single-cycle capture relationship you care about:

```tcl
set_false_path -from [get_cells cfg_reg*]        ;# static config, written once at boot
set_false_path -through [get_pins dft_mux/TEST]  ;# test-only path, dead in functional mode
set_clock_groups -asynchronous \
    -group {sys_clk} -group {pixel_clk}          ;# unrelated domains: false-path all crossings at once
```

Marking a path false removes it from analysis entirely. The risk mirrors the benefit exactly: a *genuine* asynchronous crossing wrongly declared false is a silicon metastability bug STA will never flag. That is why clock-domain crossings belong to a synchronizer + `set_clock_groups` discipline, not a hand-written `set_false_path` on a data path.

### 6.2 Multicycle paths — the derivation, done correctly

A **multicycle path** is one where the designer *guarantees* — via an enable, a divided clock, or a known-slow datapath — that the capture flop only samples every $N$ cycles, so the data legitimately has $N$ periods to settle. Relaxing *setup* to $N$ periods is the easy half. The **hold** half is where this is routinely, and was previously on this page, gotten backwards. Derive it from the edges.

Number the capture-clock edges after the launch edge $E_0$ (at $t=0$): $E_1$ at $T$, $E_2$ at $2T$, …, $E_k$ at $kT$.

**Single-cycle baseline.** With no exception STA pairs two checks whose edges are *one cycle apart*:

- **Setup** captures at $E_1$: late data must arrive before $E_1 - t_{su}$.
- **Hold** captures at $E_0$: early data must not corrupt the sample the flop takes at $E_0$, so it must arrive after $E_0 + t_h$.

The hold edge sits **exactly one cycle before the setup edge**. That coupling is the invariant PrimeTime preserves, and the whole key to getting multicycle right.

**Apply a setup multiplier.** `set_multicycle_path N -setup` moves the setup-capture edge to $E_N$ ($N$ periods of budget). By the one-cycle-before invariant, PrimeTime's **default hold edge moves right along with it**, to $E_{N-1}$ — *not* to the launch edge:

$$
E_{setup} = E_N \;(t=NT),
\qquad
E_{hold}^{\text{default}} = E_{N-1} \;(t=(N-1)T).
$$

This default hold check is almost always **wrong for the intent**. It demands that data launched at $E_0$ not arrive until after $(N-1)T + t_h$ — i.e., that the datapath be at *least* $(N\!-\!1)$ periods **slow**. Nothing guarantees that; the cone is usually fast. The tool "fixes" the phantom violation by stuffing $(N\!-\!1)T$ of hold buffering into the path, destroying the very setup budget the exception created.

**The fix: pull the hold edge back to the launch edge.** The physically correct hold check is the *same* one a single-cycle path uses — protect the sample at $E_0$ — because the enable means the previously captured value need only stay valid until the flop next samples at $E_N$, and the only edge the new launch can actually violate is $E_0$. So the hold edge must return to $E_0$. The hold multiplier counts how many cycles to pull the default hold edge **back**:

$$
E_{hold} = E_{\,(N-1)\,-\,M_{hold}},
\qquad
\text{set } M_{hold} = N-1 \;\Longrightarrow\; E_{hold} = E_0.
$$

Hence the standard idiom for a setup multiplier $N$ — the two lines always travel together:

```tcl
set_multicycle_path N       -setup -from [get_pins src/Q] -to [get_pins dst/D]
set_multicycle_path (N-1)   -hold  -from [get_pins src/Q] -to [get_pins dst/D]
```

For a two-cycle path at 2 ns, inspect the capture enable waveform first. If it can accept new data at 2 ns, reject the exception. Otherwise verify both edge relationships in the timing report.

| Check | Edge | Time | Meaning |
|---|---|---|---|
| Setup (`-setup 2`) | $E_2$ | 4 ns | data gets two periods ✓ |
| Hold **default** (no `-hold`) | $E_1$ | 2 ns | phantom: data must arrive after $2\text{ns}+t_h$ ✗ forces huge buffering |
| Hold with `-hold 1` | $E_0$ | 0 ns | correct: ordinary $t_h$ after launch ✓ |

The general edge placement, defaults included:

$$
E_{setup} = M_{setup}\,T,
\qquad
E_{hold} = (M_{setup} - 1 - M_{hold})\,T,
$$

with $M_{setup}=1,\,M_{hold}=0$ reproducing the single-cycle pair $E_1/E_0$.

**Check both timing reports.** For this single clock, a setup multiplier of $N$ puts the default hold check at $E_{N-1}$. A hold multiplier of $N-1$ moves it back to $E_0$. For related clocks with different frequencies, identify which clock supplies the cycles for each multiplier and verify the actual launch and capture edges in both reports. An asynchronous crossing has no fixed phase relationship. Use the constraints in §6.1 and verify the crossing circuit separately.

---

## 7. Signoff and closure

Signoff is the discipline of running the analysis above across the full scenario set and driving every slack non-negative. The load-bearing ideas:

- **What STA inherits from the clock tree.** STA does not build the tree; it consumes it. Post-CTS it expects skew < 50–100 ps, insertion delay of **200–500 ps for a block** (800–1500 ps across a full reticle-size die), clock-net slew < 150–250 ps, and low insertion-delay variation — quantities that feed the OCV margins of §5 and the CPPR credit of §4.3. Tree topology, buffering, and shielding live in [Physical Design](../05_Backend_Physical_Design/01_Physical_Design.md); clock *generation* and jitter in [PLL DLL and Clock Distribution](../03_Frontend_RTL_and_Verification/05_PLL_DLL_and_Clock_Distribution.md).
- **The setup↔hold fixing tension.** Setup is fixed by making the *max* path faster (upsize cells, swap to lower-$V_t$, restructure logic) or by borrowing skew; hold by making the *min* path slower (insert delay buffers). Because they pull oppositely on both delay and skew, an over-aggressive setup fix (e.g. useful skew, clock buffering) can *create* hold violations elsewhere — every ECO must be re-checked for both, at all corners. Timing ECOs are the targeted post-signoff form of these fixes.
- **Crosstalk delta-delay.** A switching aggressor couples charge onto a victim net, adding or subtracting delay depending on relative switching direction; SI-aware STA computes a per-net delta-delay using aggressor *timing windows* to avoid assuming every aggressor aligns. This can be tens of ps on tightly-pitched advanced-node nets and is part of signoff — the mechanism and fixes are in [Signal Integrity Reliability](../05_Backend_Physical_Design/02_Signal_Integrity_Reliability.md).
- **Clock-gating checks.** In a positive-edge clock gate with a low-transparent latch, the latch closes on the **rising edge**. Inspect the enable setup and hold checks against the actual library arcs, including test enable. For a short enable path, check the earliest arrival after clock propagation and recheck setup if you insert delay.
- **The signoff bar.** At *every* scenario: setup, hold, recovery, removal slacks ≥ 0; max-transition, max-capacitance, and min-pulse-width clean; clock-gating checks clean; no SI/noise failures. Investigate every negative slack in a required scenario and document the fix or a technically justified exception.

---

## Estimates and design rules

| Quantity | Value | Why it matters |
|---|---|---|
| FO4 delay | ~9–12 ps (N5); ~11–14 ps (7 nm); ~18–22 ps (28 nm) | gate-delay yardstick; cycle budget in FO4 |
| Setup time (typical DFF, N5) | 30–60 ps | consumes cycle time directly (§3.1) |
| Hold time (typical DFF, N5) | 20–40 ps; can be **negative** | negative hold is a library gift that eases hold closure (§3.2) |
| Clock uncertainty (post-CTS) | ±20–50 ps | jitter + margin; tightens **both** setup and hold (§4.2) |
| Clock skew target | < 50–100 ps | signed: helps setup, hurts hold (§4.1) |
| Insertion delay | 200–500 ps (block); 800–1500 ps (full die) | its *shared* part sets the CPPR credit (§4.3) |
| CPPR credit (typical) | 20–40 % of uncertainty | recovered shared-clock pessimism (§4.3) |
| Flat OCV derate | ±5–15 % (rises with node) | linear-in-depth pessimism → over-margins deep paths (§5.1) |
| POCV per-cell sigma | 2–5 % of mean | adds in quadrature (√N), least pessimistic (§5.1) |
| MCMM scenarios (SoC) | ~10–48 | corners × modes; each a multi-hour run (§5.2) |
| Multicycle rule | `-setup N` ⇒ `-hold (N−1)` | pulls default hold from $E_{N-1}$ back to $E_0$ (§6.2) |
| Crosstalk delta-delay | up to tens of ps | SI-aware signoff at tight pitch (§7) |
| DRAM/clock-tree scale | period 0.3–2 ns (0.5–3 GHz) | sets the slack budget being defended (§3.1) |

**The one equation:** $s_{setup} = T + t_{skew} - t_{cq}^{\max} - t_{comb}^{\max} - t_{su} - t_{unc}$, and its hold mirror $s_{hold} = t_{cq}^{\min} + t_{comb}^{\min} - t_{skew} - t_h - t_{unc,h}$ — setup carries $T$ and $+t_{skew}$; hold carries neither $T$ nor a $+$ on skew.

---

## Design check

With all other terms fixed, setup becomes 60 ps and hold becomes −10 ps. Recheck both corners and adjacent paths before changing the clock tree.

**Read next**

- [Power Analysis and Signoff](../02_Power_and_Low_Power/06_Power_Analysis_and_Signoff.md) (IR-drop → cell-delay coupling)
- [Signal Integrity Reliability](../05_Backend_Physical_Design/02_Signal_Integrity_Reliability.md) (crosstalk delta-delay)
- [Physical Design](../05_Backend_Physical_Design/01_Physical_Design.md) (clock-tree synthesis, timing ECO)

## Cross-references

- **Down the stack (what STA is built from):** [Constraints SDC](../04_Synthesis/02_Constraints_SDC.md) (clocks, I/O delays, and the false-path/multicycle exceptions STA consumes in §6), [Physical Design](../05_Backend_Physical_Design/01_Physical_Design.md) (clock-tree synthesis STA inherits in §4/§7, parasitic RC extraction behind the §2 delay model, timing ECOs), [PLL DLL and Clock Distribution](../03_Frontend_RTL_and_Verification/05_PLL_DLL_and_Clock_Distribution.md) (clock generation, jitter, and insertion delay feeding §4).
- **Up the stack (what STA feeds and depends on):** [Power Analysis and Signoff](../02_Power_and_Low_Power/06_Power_Analysis_and_Signoff.md) (IR-drop → cell-delay coupling that widens the §5 margins), [Signal Integrity Reliability](../05_Backend_Physical_Design/02_Signal_Integrity_Reliability.md) (crosstalk delta-delay folded into §7 signoff).
- **Adjacent:** DFT/scan mode is one of the MCMM *modes* of §5.2; the ROB/pipeline that these flops implement is upstream in the architecture stack.

---

## References

1. J. Bhasker and R. Chadha, *Static Timing Analysis for Nanometer Designs: A Practical Approach*, Springer, 2009. Graph-based propagation, OCV/CRPR, exceptions.
2. Synopsys, *PrimeTime User Guide* — multicycle-path and hold-multiplier semantics (§6.2), CPPR, POCV.
3. S. Sapatnekar, *Timing*, Springer, 2004. The timing graph and block-based vs path-based analysis.
4. C. Visweswariah et al., "First-Order Incremental Block-Based Statistical Timing Analysis," *DAC*, 2004. Statistical/parametric variation modeling behind §5.

---

← [Routing and parasitic extraction](../05_Backend_Physical_Design/06_Routing_and_Parasitic_Extraction.md) · [All chapters](../reference/Contents.md) · [Scan and automatic test pattern generation](02_DFT_and_ATPG.md) →
