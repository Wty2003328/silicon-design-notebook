# Low-Power Architecture — Partitioning Power, Voltage, and Clock Domains

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Power](00_Index.md) · [Glossary](../reference/Glossary.md)

**Two blocks idle together half the time. Should they share a switch?**

A *domain* groups circuit elements that share a control. A power domain defines what can switch off together. A voltage domain defines which circuits share a supply voltage. A clock domain groups logic timed by a common clock relationship. Two cores can share a voltage rail while their clocks stop independently.

> **Prerequisites** · [Power fundamentals](01_Power_Fundamentals.md) relates supply voltage to delay. [Block activity and power](02_Block_Activity_and_Power.md) shows how to measure the time spent in each mode.

---

## 0. Why domain partitioning is an architecture problem

Start with the workload before drawing the power domains.

> Which parts of the chip are needed together, at what performance, for how long, and which state must survive while the rest sleeps?

The answer determines the domain boundaries. Once those boundaries are frozen, they constrain the RTL hierarchy, interfaces, clock/reset plan, power-management firmware, physical floorplan, special-cell count, verification state space, wake latency, and ultimately whether the promised energy saving is real.

Partition too coarsely and a small active function keeps a large region powered and clocked. Partition too finely and the chip fills with switches, isolation cells, level shifters, synchronizers, always-on control routes, and legal power states that must all be verified. The goal is therefore not the maximum number of domains. It is the **smallest set of independently controlled regions that captures the workload's useful idle and performance differences**.

Four partitions must be considered together:

| Partition | Groups logic that shares… | Independent control | Boundary consequence |
|---|---|---|---|
| **Power domain (PD)** | a common supply state | on, retention, or off | isolation, optional retention, switch network, legal sequencing |
| **Voltage domain (VD)** | one voltage or OPP schedule | voltage selection / DVFS | level shifting, voltage-aware timing, regulator and rail constraints |
| **Clock domain (CD)** | one synchronous clock relationship | frequency, phase, source, gate state | CDC protocol, clock constraints, clock/reset sequencing |
| **Reset domain (RD)** | one reset assertion/deassertion behavior | reset source and release | RDC checks and safe reset release |

Reset is included because an apparently correct power/clock partition can still fail when one side leaves reset while the other side remains off or asynchronous.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    W["Workloads and use cases<br/>active time, idle residency, deadlines"]
    D["Dependency graph<br/>who needs whom and which state survives"]
    P["Power domains<br/>on / retention / off"]
    V["Voltage domains<br/>OPPs and regulators"]
    C["Clock and reset domains<br/>frequency, phase, reset release"]
    B["Boundary contract<br/>isolation, LS, CDC/RDC, retention"]
    I["UPF or CPF + RTL/SDC + PMU sequence"]
    Q["Implementation and verification"]
    W --> D
    D --> P & V & C
    P & V & C --> B --> I --> Q
```

`LS` in the diagram means **level shifter**. `SDC` means **Synopsys Design Constraints**, the timing-constraint format used to describe clocks and timing exceptions.

---

## 1. The three main domains are not the same thing

Each axis groups blocks by *what they share*, and each kind of sharing creates a different boundary problem. A concrete mental model before the definitions:

- **Power domain — a shared breaker.** Same power *fate*: flip the breaker and the group goes dark together. The question is "can I cut this group while that group keeps running?" Because power is removed from live logic, the boundary needs isolation for the now-floating outputs, optional retention for state worth keeping, and a PMU-ordered shutdown.
- **Voltage domain — a shared dimmer.** Same voltage *schedule*: the group sits at one voltage and slides up and down the DVFS dial together. Running one group fast-and-hungry while another runs slow-and-lean *at the same instant* needs two dials, i.e. two rails; a signal crossing between dials needs a level shifter, because a logic high at $0.6\,\text{V}$ is not automatically a clean high to a receiver expecting $0.9\,\text{V}$.
- **Clock domain — a shared metronome.** Same synchronous *beat*: a receiving register knows when the sending register's data is stable relative to its own edge, so it can capture directly. Two groups on unrelated metronomes share no beat; a direct handoff can sample data mid-change and go metastable, so the crossing needs a synchronizer or handshake — a CDC protocol.

The three groupings cut the chip along different lines, so a block's breaker, its dimmer, and its metronome need not be the same set. The subsections make each axis precise; §1.4 shows why they diverge in practice.

### 1.1 Power domain: one shared power fate

A power domain contains logic that is switched on and off together. If two blocks must remain independently available, they cannot be in the same independently switchable power domain. If they always enter and leave every low-power state together, separating them may add cost without creating a useful mode.

The defining question is not “do these blocks use the same nominal voltage?” It is:

> Can one block be electrically unpowered while the other continues to operate correctly?

If yes, the boundary needs a contract for what happens to signals and state. Outputs from the off side need isolation; selected state may need retention; controls that must work during shutdown need AON power; and the PMU must enforce an ordered transition.

### 1.2 Voltage domain: one shared voltage schedule

A voltage domain contains logic that shares a supply voltage or a coordinated sequence of voltage operating points. A domain may support several OPPs, such as a low-voltage/low-frequency state and a high-voltage/high-frequency state. What makes it one voltage domain is that its elements move through those voltage states together.

The defining question is:

> Do these blocks need independently chosen voltages at the same moment?

If yes, they need separate voltage domains and a feasible way to generate and distribute those rails. Signals crossing unequal voltages may need level shifters, and timing must be checked for every legal source-voltage/sink-voltage combination.

### 1.3 Clock domain: one synchronous timing relationship

A clock domain contains sequential elements whose clock edges have a relationship that STA can treat as synchronous. “Same frequency” is insufficient: two clocks at 500 MHz from unrelated sources are asynchronous. Conversely, divided clocks derived from one parent can remain synchronously related if their phase relationship is defined and preserved.

The defining question is:

> Can the receiving register rely on a bounded, declared relationship to the transmitting clock edge?

If no, the interface is a CDC and needs a protocol such as a synchronizer, handshake, pulse/toggle synchronizer, or asynchronous first-in/first-out queue (FIFO). A clock-gating region is smaller and different: it is a branch of a clock tree that can stop while remaining part of the same synchronous domain when running.

### 1.4 One practical example of non-one-to-one mapping

Consider a four-core CPU cluster:

- Each core can be power-gated independently: **four power domains**.
- All four cores share one regulated rail and DVFS point: **one voltage domain**.
- Each core has its own gateable clock branch but all branches derive synchronously from one phase-locked loop (PLL): **one synchronous clock family, four gating regions**.
- The shared last-level cache and interrupt controller remain alive: a separate **AON or retention-capable power domain**.

Forcing all three axes into the same four-way partition would require four voltage regulators or rail controls that the architecture does not need. Forcing all three into one domain would prevent per-core shutdown. Correct partitioning preserves the independence that creates value and shares everything else.

The overlap is easiest to see as a picture. The axes nest differently: one voltage rail can span several clock domains, several power switches can sit inside that one rail, and the always-on island stands apart on all three axes at once. Below, an illustrative logic cluster — two cores plus a video engine on one shared rail, the cores synchronous to each other but asynchronous to video — makes the non-alignment explicit.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TB
    subgraph VD1["VD_LOGIC: one voltage rail, one DVFS schedule"]
      subgraph CDA["CD_CPU: one synchronous clock family"]
        C0["Core0<br/>PD_Core0"]
        C1["Core1<br/>PD_Core1"]
      end
      subgraph CDB["CD_VIDEO: separate clock, async to CPU"]
        VID["Video engine<br/>PD_Video"]
      end
    end
    subgraph AON["Always-on island (never gated)"]
      PMU["PMU, wake, RTC<br/>PD_AON / VD_AON / CD_AON"]
    end
    PMU -. "sequences the 3 power switches" .-> VD1
    classDef aon fill:#eef,stroke:#446,stroke-width:1px,color:#10283d
    class PMU aon;
```

Read the picture three ways. The outer box is one **voltage** domain (VD_LOGIC), yet it holds two **clock** domains (CD_CPU and CD_VIDEO), which in turn hold three independently switchable **power** domains (PD_Core0, PD_Core1, PD_Video). No axis is a refinement of another — that is what "non-one-to-one" means. The always-on island is its own power, voltage, and clock domain, and it carries the PMU that sequences everyone else's switches, so it can never itself be switched off (§3.5).

---

## 2. Inputs that must exist before drawing boundaries

### 2.1 Use cases and residency, not a block diagram alone

For each important use case, create a mode table:

| Use case | Required blocks | Performance target | Expected duration | Wake-latency tolerance | State that must survive |
|---|---|---:|---:|---:|---|
| interactive burst | CPU, cache, display path | response deadline | short bursts | very small | software and cache context |
| video playback | video engine, memory, display | fixed frame rate | long | moderate | stream/configuration state |
| voice wake | sensor, tiny DSP, AON SRAM | real-time audio | always | none for AON path | detector history |
| deep sleep | RTC, wake controller | minimum | long | product-specific | wake reason and minimal context |

`RTC` means **real-time clock**. The table reveals the useful separations. If the video engine is active for hours while the CPU is mostly idle, putting both in one power domain wastes leakage. If two tiny peripherals are always used together and expose hundreds of crossing signals, splitting them probably loses.

Residency matters because a state that exists but is almost never entered cannot repay its implementation and verification cost. Measure or model:

- fraction of time in each state;
- distribution of idle interval lengths, not only average idle time;
- transition rate between states;
- response deadlines and maximum wake latency;
- energy and latency to save, shut down, restart, restore, and rewarm caches or memories.

### 2.2 Functional and availability dependencies

Build a directed dependency graph. An edge `A → B` means A requires B to make progress or to wake safely. Examples include a CPU depending on an interrupt controller, a DMA engine depending on the interconnect and memory controller, or every switchable domain depending on the PMU.

This graph identifies:

- **AON roots:** PMU, wake detectors, reset generation, real-time clock, and enough interconnect to deliver a wake event;
- **parent/child constraints:** a child cannot be on when the rail, clock source, or fabric it depends on is unavailable;
- **feed-through paths:** a live signal cannot depend on ordinary buffers placed inside an off domain;
- **state ownership:** retained state needs an AON supply and a defined save/restore owner;
- **legal power states:** only dependency-respecting combinations belong in the power-state model.

### 2.3 Technology and physical constraints

Architecture proposals must be feasible in the target process and package. Ask early:

- Which voltage rails, regulator outputs, and voltage ranges are actually available?
- Are the required standard-cell and memory libraries characterized at every proposed voltage?
- Which memories support shutdown, light sleep, deep sleep, or retention?
- Can the floorplan make each voltage area reasonably contiguous?
- Where can switch cells, level shifters, isolation cells, and AON buffers be placed?
- Can the power-delivery network support in-rush current when domains wake?
- Can the clock source remain stable through the proposed voltage transition?
- Is the package pin/ball budget compatible with another external rail?

An extra voltage domain that saves core energy but requires an impractical external rail is not an architecture; it is an unimplemented wish.

Each of those questions has a numeric answer, and the rest of this page produces them: the memory-mode question in §3.8, the switch-and-boundary placement question in §6.3, the in-rush question in §3.7, the regulator question in §4.3, the clock-stability question in §3.6, and the package-pin question in §4.6.

### 2.4 The running example, as a datasheet

**Design study.** The mobile SoC below is hypothetical. Its numbers let us compare alternatives before implementation. The last column identifies the evidence to request on a project. Assume a 5 nm-class process, nominal logic supply of 0.9 V and leakage quoted at 85 °C. For sensitivity analysis use the [Power Fundamentals](01_Power_Fundamentals.md) approximation of a factor of two per 10 °C. That gives a factor of 64 from 25 to 85 °C. Replace it with characterized tables before setting a power budget. Section 4.3.6 separately examines a documented board.

**Technology constants.**

| Parameter | Study assumption | How to check it |
|---|---|---|
| Nominal logic supply $V_{DD}$ | 0.9 V, $V_{th}\approx0.30$ V | library characterization |
| Delay model | $T_d \propto V_{DD}/(V_{DD}-V_{th})^{1.3}$ | [Power Fundamentals](01_Power_Fundamentals.md) §3 |
| Logic leakage density (typical multi-$V_t$ mix) | **12 mW/mm² at 85 °C, 0.9 V** | extract leakage from a comparable mapped block at the same process, voltage and temperature |
| SRAM leakage density (high-density cell) | **8 µW/KB at 85 °C, 0.9 V** | memory-vendor datasheet |
| Scan flop area | 3.5 µm²; retention adder +50 % | [Page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md) §8.4 |
| Retention flop leakage | 4.5 nW at 85 °C | [Page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md) §7.2 |
| Virtual-rail capacitance density | 3 nF/mm² | [Page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md) §2.3 |
| Switch-cell width / specific $R_{on}$ | 4 µm per cell; 500 $\Omega\cdot\mu$m | [Page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md) §3.3 |
| Isolation cell / up-shifter / dual-rail shifter area | 0.7 / 1.5 / 2.2 µm² | library |
| Isolation cell / up-shifter delay adder | 30–60 ps / 50–150 ps | [Page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md) §11 |
| LPDDR access energy | 5 pJ/bit including I/O | memory-system budget |
| Subthreshold slope factor $n$, DIBL coefficient $\eta$ | $n=1.3$, $\eta=0.1$ V/V | used in §3.8 to price a lowered array rail |

**Block budget.** Treat the areas as synthesis estimates. Active power is each block’s dynamic power at its nominal operating point, excluding the shared fabric. For the sensor hub and AON island assume lower-leakage SRAM variants at 4 µW/KB. Confirm available memory variants with the compiler team.

| Block | Logic area (mm²) | SRAM (KB) | Flops (k) | Active P (mW) | Leakage @ 85 °C (mW) |
|---|---:|---:|---:|---:|---:|
| CPU cluster (4 cores + L1) | 4.60 | 512 | 460 | 1520 | 55.2 + 4.1 = **59.3** |
| L2 cache 2 MB + controller | 0.50 | 2048 | 35 | 260 | 6.0 + 16.4 = **22.4** |
| NPU array | 3.40 | 1024 | 240 | 1180 | 40.8 + 8.2 = **49.0** |
| NPU controller | 0.32 | 64 | 26 | 58 | 3.8 + 0.5 = **4.35** |
| Video decoder | 1.50 | 512 | 138 | 300 | 18.0 + 4.1 = **22.1** |
| Display pipe | 1.00 | 256 | 88 | 175 | 12.0 + 2.1 = **14.1** |
| Fabric + LPDDR controller | 2.10 | 384 | 175 | 410 | 25.2 + 3.1 = **28.3** |
| Sensor hub (all-HVT, 4.4 mW/mm²) | 0.42 | 128 | 28 | 12 | 1.85 + 0.51 = **2.36** |
| AON island (ultra-low-leakage, 0.4 mW/mm²) | 0.11 | 8 | 6 | 1.5 | 0.044 + 0.03 = **0.074** |
| **Total** | **13.95** | **4936** | **1196** | **3917** | **202.0** |

`NPU` is a neural processing unit; `HVT` is a high-threshold-voltage standard-cell flavor. With every domain powered at 85 °C the digital core leaks **202 mW** — more than a phone's entire standby budget, which is why none of the following is optional.

**Mode table with residency weights.** $\pi_m$ is the fraction of wall-clock time in mode $m$ over the product's assumed usage profile, and $T_{j,m}$ is the junction temperature in that mode. These weights, not the peak numbers, are what the cost models integrate against.

| Mode $m$ | $\pi_m$ | $T_{j,m}$ | Leakage scale $2^{(T_j-85)/10}$ | What is running |
|---|---:|---:|---:|---|
| Interactive (UI, browsing) | 0.06 | 65 °C | 0.250 | CPU bursty, L2 hot, fabric on, display on |
| AI camera | 0.02 | 75 °C | 0.500 | NPU 85 % busy, CPU 30 % busy |
| Video playback | 0.07 | 55 °C | 0.125 | video + display + fabric, CPU 8 % busy |
| Voice wake / standby | 0.55 | 35 °C | 0.031 25 | sensor hub + AON only |
| Deep sleep | 0.30 | 30 °C | 0.022 10 | AON only |

Weight each mode by its measured duration when replacing these assumptions. The two cold modes occupy 85% of this profile. Even small savings there can add up over a day. Recompute the ranking with a sustained camera trace before using the same partition for a device that records continuously.

**Interface widths.** Boundary cost scales with these, not with block size (§3.3, §6.3).

| Crossing | out (→) | in (←) | Character |
|---|---:|---:|---|
| CPU cluster ↔ L2 | 752 | 1072 | latency-critical, synchronous, same rail domain family |
| CPU ↔ fabric (2× 128-bit ports) | 620 | 410 | asynchronous, DVFS-crossing |
| NPU ↔ fabric | 480 | 300 | asynchronous, DVFS-crossing |
| NPU controller ↔ NPU array | 272 | 112 | timing-critical command path |
| Video ↔ fabric | 220 | 180 | asynchronous |
| Display ↔ fabric | 190 | 160 | asynchronous |
| Video → display | 96 | 12 | asynchronous, same rail |
| CPU ↔ AON PMU | 24 | 18 | slow, must survive CPU off |
| Sensor hub → AON PMU | 6 | 4 | must survive everything else off |

---

## 3. Power-domain partition strategy

### 3.1 The benefit side

For a candidate region $R$, a first-order annualized or workload-weighted power benefit is

$$
B_{PD}(R) = \sum_m \pi_m\,P_{leak,R,m}\,\rho_{off,R,m}
$$

where $m$ is a use case or operating mode, $\pi_m$ is its occurrence weight, $P_{leak,R,m}$ is the region's leakage while powered, and $\rho_{off,R,m}$ is the fraction of that mode for which the region can truly be off. This is more useful than “the block is sometimes idle”: a block can be idle but still needed to retain state or meet a microsecond response deadline.

#### Evaluating $B_{PD}$ for the NPU

Take $R = $ `PD_NPU`, defined as the array plus its controller: 53.35 mW of leakage at 85 °C from the §2.4 datasheet. Scale to each mode's temperature and multiply by the off-residency the mode actually permits:

| Mode | $\pi_m$ | $P_{leak,R,m}$ (mW) | $\rho_{off}$ | Contribution (mW) |
|---|---:|---:|---:|---:|
| Interactive | 0.06 | $53.35\times0.250 = 13.34$ | 1.00 | 0.800 |
| AI camera | 0.02 | $53.35\times0.500 = 26.68$ | 0.15 | 0.080 |
| Video playback | 0.07 | $53.35\times0.125 = 6.67$ | 1.00 | 0.467 |
| Voice wake | 0.55 | $53.35\times0.031\,25 = 1.667$ | 1.00 | 0.917 |
| Deep sleep | 0.30 | $53.35\times0.022\,10 = 1.179$ | 1.00 | 0.354 |
| | | | | $B_{PD} = \mathbf{2.618}$ |

$$B_{PD}(\text{NPU}) = 0.800+0.080+0.467+0.917+0.354 = 2.62\ \mathrm{mW}$$

Three things are visible only because the sum was written out. First, **voice wake is the largest single contributor (0.92 mW, 35 %)** even though its leakage scale factor is 32× smaller than the hot corner — residency beats temperature. Second, the AI-camera mode, the one the NPU exists for, contributes 3 % of the benefit; the NPU's power domain is justified by the modes in which the NPU is *not used*. Third, 2.62 mW against a standby power budget of order 2–5 mW is not a rounding error — it is the difference between a product that meets its standby claim and one that does not.

#### The same sum for the L2 cache, and why it is not the same question

For a memory-dominated region, $B_{PD}$ as written is the wrong question, because a memory has more than two power states. The L2's 2 MB array can be *on* (22.4 mW at 85 °C including its controller logic), in *retention* at a lowered array supply (§3.8 derives 4.2 mW), or *off* (≈0 mW, contents lost). The benefit of making `PD_L2` a domain separate from `PD_CPU` is the difference between the best policy available with the split and the best policy available without it. Without the split, the L2 shares the cluster's fate: whenever any core may need to run within the next few milliseconds the cluster stays on, and the L2 leaks fully.

Referred to the battery — dividing by the 88 % conversion efficiency derived in §4.3.2, because a milliwatt at the load is not a milliwatt at the cell — the arithmetic is:

| Mode | $\pi_m$ | fraction of mode with all cores idle | L2 inside `PD_CPU` (mW) | L2 as its own domain, retention (mW) | Contribution (mW) |
|---|---:|---:|---:|---:|---:|
| Interactive | 0.06 | 0.62 | $22.4\times0.25/0.88 = 6.36$ | $5.73\times0.25/0.88 = 1.63$ | 0.176 |
| AI camera | 0.02 | 0.70 | $22.4\times0.50/0.88 = 12.73$ | $5.73\times0.50/0.88 = 3.26$ | 0.132 |
| Video playback | 0.07 | 0.92 | $22.4\times0.125/0.88 = 3.18$ | $5.73\times0.125/0.88 = 0.81$ | 0.153 |
| Voice wake, deep sleep | 0.85 | 1.00 | cluster and L2 both off — no difference | | 0 |
| | | | | | $B_{PD} = \mathbf{0.461}$ |

The 5.73 mW is the 4.2 mW of retention leakage *referred to the 0.75 V rail that supplies it*, because the 0.55 V retention rail is produced by an on-die linear regulator whose efficiency is $0.55/0.75 = 73\ \%$ (§4.3.1): $4.2 \times 0.75/0.55 = 5.73$ mW. Skipping that step overstates the benefit by 8 %, and it is exactly the kind of term that an architecture spreadsheet omits.

$B_{PD}(\text{L2}) = 0.461$ mW — **5.7× smaller than the NPU's**, from a block with almost half the leakage, because the L2 is only separable during the fraction of interactive and media modes when every core is idle, and it is jointly off with the cluster in the two modes that carry 85 % of the residency. §3.2 asks whether 0.461 mW pays for a boundary across the chip's most latency-critical interface.

### 3.2 The cost side

The domain cost has both recurring energy and fixed complexity:

$$
C_{PD}(R) = P_{AON,R} + r_{tr,R}E_{tr,R} + \lambda_t\Delta t_{wake,R} + \lambda_A A_{boundary,R} + \lambda_V V_{states,R}
$$

where:

- $P_{AON,R}$ is switch leakage, retention leakage, and AON-control power;
- $r_{tr,R}E_{tr,R}$ is transition rate times transition energy;
- $\Delta t_{wake,R}$ is wake latency, weighted by the product's latency cost $\lambda_t$;
- $A_{boundary,R}$ counts switch, isolation, retention, and routing area;
- $V_{states,R}$ represents verification cost from extra states and transitions.

A candidate split is attractive only if $B_{PD}>C_{PD}$ with margin for modeling uncertainty. The point is to prevent “saved leakage” from being compared against zero overhead — so the rest of this subsection puts a number on every one of the five terms, in milliwatts, for the §2.4 SoC.

#### 3.2.1 Pricing the five terms

**$P_{AON,R}$ — the leakage that survives the shutdown.** Three parts, all computable.

*Switch-fabric off-state leakage.* Size the fabric from the droop budget, following [page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md) §3.3. The NPU draws $1180\ \mathrm{mW}/0.9\ \mathrm{V} = 1.31$ A at its peak operating point. A 5 % droop budget is $0.05 \times 0.9 = 45$ mV, so

$$
\begin{aligned}
I_{\mathrm{peak}} &= 1.18/0.9 \approx 1.3111\ \mathrm{A},\\
R_{\mathrm{on,max}} &= 0.045/I_{\mathrm{peak}} \approx 34.32\ \mathrm{m}\Omega,\\
W_{\min} &= \frac{500\ \Omega\cdot\mu\mathrm{m}}{R_{\mathrm{on,max}}}
\approx 14{,}568\ \mu\mathrm{m}.
\end{aligned}
$$

Keeping full precision until the final rounding gives $\lceil 14567.90/4\rceil=3642$ switch cells of width 4 µm.

At 2 nA of off-state leakage per switch cell at 85 °C, the fabric leaks $3642 \times 2\ \mathrm{nA} \times 0.9\ \mathrm{V} = 6.56\ \mu$W while the domain is dark. Weighted over the modes in which the NPU is off — the same $\pi_m\rho_{off}$ weighting and the same temperature scaling as §3.1 — this becomes **0.32 µW**. That is 0.012 % of the 2.62 mW it enables. *The switch fabric is never the reason not to power-gate.*

*Retention leakage.* The NPU retains 2,600 configuration and descriptor flops (§3.6 shows why) at 4.5 nW each: 11.7 µW at 85 °C, **0.50 µW** workload-weighted, dropping to zero in deep sleep where retention is abandoned.

*AON control.* At 0.2 µm² per gate, the 2,000-gate sequencer occupies 400 µm². The AON island’s power density of 0.4 mW/mm² implies a cost of 0.16 µW. Use 0.2 µW as a conservative allocation.

$$P_{AON,\text{NPU}} \approx 0.32 + 0.50 + 0.2 = \mathbf{1.02\ \mu W}$$

**$r_{tr}E_{tr}$ — the cost of going around the loop.** $E_{tr}$ is dominated by recharging the virtual rail, which is fixed by the domain's capacitance and is *independent of how slowly you ramp it* ([page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md) §7.2). The NPU's switchable area including its SRAM macros is 4.05 mm²:

$$C_{virt} = 4.05\ \mathrm{mm^2}\times 3\ \mathrm{nF/mm^2} = 12.2\ \mathrm{nF},\qquad E_{rail} = C_{virt}V_{DD}^2 = 12.2\ \mathrm{nF}\times0.81\ \mathrm{V^2} = 9.9\ \mathrm{nJ}$$

Add the save/restore shifting and the isolation-cell transitions and call it $E_{tr} = 12$ nJ. The NPU cycles once per camera frame in AI mode (30 s⁻¹) and roughly 0.2 s⁻¹ otherwise, so $r_{tr} = 0.02\times30 + 0.98\times0.2 = 0.80\ \mathrm{s^{-1}}$ and

$$r_{tr}E_{tr} = 0.80\ \mathrm{s^{-1}} \times 12\ \mathrm{nJ} = \mathbf{9.6\ nW}$$

Negligible here — but the same product for a domain cycled at 100 kHz would be 1.2 mW, which is why the transition rate, not the transition energy, is the term to interrogate.

**$\lambda_t\Delta t_{wake}$ — deriving the latency price instead of guessing it.** The temptation is to invent a "cost per microsecond." The honest derivation is mechanical: **wake latency costs power because it removes short idle intervals from the set that can be used.** A governor will not enter a state whose exit latency is a large fraction of the predicted idle time; the usual rule of thumb is to require the predicted idle to exceed $3\times$ the exit latency. So $\Delta t_{wake}$ sets a break-even threshold $T_{BE} \approx 3\,\Delta t_{wake}$, and $\rho_{off}$ is the fraction of *idle time* that sits in intervals longer than $T_{BE}$.

That fraction is measurable. For the CPU cluster in interactive mode:

| Idle interval | Share of idle *events* | Share of idle *time* | Cumulative time above |
|---|---:|---:|---:|
| < 10 µs | 0.52 | 0.02 | 0.98 |
| 10–100 µs | 0.28 | 0.07 | 0.91 |
| 0.1–1 ms | 0.13 | 0.18 | 0.73 |
| 1–10 ms | 0.055 | 0.34 | 0.39 |
| > 10 ms | 0.015 | 0.39 | — |

Half the idle *events* are shorter than 10 µs and they contain 2 % of the idle *time*: the distribution is heavy-tailed, which is the fact that makes power gating viable at all. Interpolating, $\rho_{off}(T_{BE}) = 0.98,\ 0.955,\ 0.91,\ 0.87,\ 0.73$ at $T_{BE} = 10,\ 36,\ 100,\ 180,\ 1000\ \mu$s.

Now price it. The CPU cluster leaks 59.3 mW at 85 °C, i.e. 14.8 mW at the 65 °C of interactive mode, and is idle 62 % of that mode:

$$B(\rho) = \pi\,P_{leak}\,f_{idle}\,\rho = 0.06 \times 14.8\ \mathrm{mW} \times 0.62 \times \rho = 0.551\rho\ \mathrm{mW}$$

(The 59.3 mW already includes the cluster's L1 SRAM, so no separate memory term is needed.) With $\Delta t_{wake} = 60\ \mu$s — the value a phase-locked loop (PLL) relock forces, derived in §3.6 — the threshold is 180 µs and $\rho = 0.87$; with a 3 µs wake the threshold is ~10 µs and $\rho = 0.98$. The difference is the latency price:

$$\lambda_t \Delta t_{wake} = 0.551\,(0.98-0.87)\ \mathrm{mW} = 60.6\ \mu\mathrm{W} \quad\Longrightarrow\quad \lambda_t = \frac{60.6\ \mu\mathrm{W}}{57\ \mu\mathrm{s}} = \mathbf{1.06\ \mu W/\mu s}$$

$\lambda_t$ is not a constant of nature; it is the local slope of the idle-interval distribution times the leakage, and it is 30× larger for a domain whose idle intervals cluster near the threshold. Evaluated for the NPU, whose idle gaps in AI-camera mode are one frame time (33 ms) and effectively infinite elsewhere, $\rho_{off}$ is untouched by a 14 µs wake and the whole term reduces to the energy burned holding the rail up while the block is not yet useful: $30\ \mathrm{s^{-1}}\times 13.6\ \mu\mathrm{s}\times 120\ \mathrm{mW}\times\pi_{AI} = \mathbf{0.98\ \mu W}$.

**$\lambda_A A_{boundary}$ — pricing area in the same units.** Area does not spend power directly; it displaces logic that would otherwise occupy the die, and it is charged at what that logic *would have leaked*. The workload-average leakage density is the hot-corner density times the mode-weighted temperature factor:

$$\bar{\sigma}_{leak} = 12\ \mathrm{mW/mm^2}\times\sum_m \pi_m 2^{(T_{j,m}-85)/10} = 12 \times 0.0576 = 0.69\ \mathrm{mW/mm^2}$$

so $\lambda_A = 0.69$ mW/mm² on the workload average, or 12 mW/mm² if the project prefers to price at the hot corner. The NPU's boundary — 3642 switch cells, 480 isolation cells, 780 dual-rail shifters, two asynchronous first-in/first-out queues (FIFOs), plus a 30 % routing-channel allowance (§6.3 does the count) — is 10,520 µm² = 0.0105 mm²:

$$\lambda_A A_{boundary} = 0.69\ \mathrm{mW/mm^2}\times 0.01052\ \mathrm{mm^2} \approx \mathbf{7.26\ \mu W}$$

This is the *largest* of the four physical terms, which is not what most engineers guess. Note one modeling hazard: the retention flops' area sits inside $A_{boundary}$ while their leakage is counted in $P_{AON}$. The overlap is real; the model is used for **ranking candidates, not for accounting**, and the ranking is unchanged by a 5 % double count.

**$\lambda_V V_{states}$ — the verification term, as a hurdle rather than a wattage.** Converting engineer-days into milliwatts is arithmetic theater. Express the term instead as a **required margin multiplier**: a split that adds $k$ transitions to the set the PMU firmware must exercise must clear its physical cost by $M = 1 + \kappa k$, with the project setting $\kappa$ (0.15 per transition here, from a rule that a domain should repay roughly two engineer-days of verification per transition within the program).

The seven-domain baseline with a three-state L2 gives $2^{6}\times3 = 192$ combinations. The dependencies `CPU on ⟹ L2 on ∧ fabric on` and `NPU/video/display on ⟹ fabric on` leave **68 reachable states**. Four have the fabric off, 16 have the fabric and CPU on, and 48 have the fabric on and CPU off. The product enters about ten of these states. Allowing the NPU controller to switch off while its array runs would raise the reachable count to 100 (§8.3).

#### 3.2.2 The three verdicts

| Term | `PD_NPU` | `PD_L2` | `PD_NPU_CTRL` (§8.3) |
|---|---:|---:|---:|
| $B_{PD}$ | **2618 µW** | **461 µW** | **14.79 µW** |
| $P_{AON}$ | 1.02 µW | 0.6 µW + **37.5 µW** LDO quiescent | 0.05 µW |
| $r_{tr}E_{tr}$ | 0.01 µW | 0.03 µW | 0.17 µW |
| $\lambda_t\Delta t_{wake}$ | 0.98 µW | 2.1 µW | 9.2 µW |
| Boundary area and timing (§8.3) | 7.26 µW | 4.4 µW | **2568 µW** (timing dominates) |
| $C_{PD}$ total | **9.3 µW** | **44.6 µW** | **2577 µW** |
| $B/C$ | **282×** | **10.3×** | **0.0057×** |
| Added reachable states / required margin $M$ | +8 / 1.9 | +12 / 2.2 | +32 / 2.8 |
| Verdict | accept | accept, after a fix | **reject** |

The `PD_L2` column is worth unpacking, since its terms are not the NPU's. $P_{AON}$ is 1,500 retention flops in the cache controller (6.75 µW at 85 °C, 0.39 µW weighted) plus 801 switch cells (0.15 µW weighted). $\lambda_t\Delta t_{wake}$ is the ~0.5 µs of retention-exit settle added to every core wake: at ~2000 core wakes per second in interactive mode that is 1 ms/s of extra cluster-up time at ~35 mW, i.e. 35 µW within the mode and 2.1 µW weighted. $\lambda_A A_{boundary}$ covers 1,890 µm² of boundary (§6.3), 2,625 µm² of retention flops, and ~1,900 µm² of the dual-rail macro's extra straps and periphery — 6,415 µm² at 0.69 mW/mm².

Read the table for what the arithmetic *found*, not for the verdicts:

- **`PD_NPU` passes by 282×.** Good splits are not close calls. The model's job was never to justify this one; it was to reveal that the dominant cost is boundary *area displacement* (7.25 of 9.3 µW), not switches, not retention, and not transitions. If someone proposes doubling the interface width, that term is where it lands.
- **`PD_L2` passes by 10.3×, and the largest term in its cost is the quiescent current of the linear regulator that produces its 0.55 V retention rail** — 37.5 µW for a 100 mA-class on-die LDO, against 461 µW of benefit. Nobody in an architecture review guesses that. The fix falls out of the number: the retention rail carries only leakage current (4.2 mW / 0.55 V = 7.6 mA at 85 °C, 0.24 mA at 35 °C), so size the LDO for 10 mA rather than 100 mA and power-collapse it entirely in deep sleep where the L2 is flushed. Quiescent drops to ~12 µA × 0.75 V = 9 µW, $C_{PD}$ falls from 44.6 µW to 16.1 µW, and $B/C$ becomes **29×**. A cost model that is evaluated changes the design; one that is only written down does not.
- **`PD_NPU_CTRL` costs about 174× what it saves** if the array voltage rises to recover the delay added to a command path with no slack. §8.3 also tests a pipeline stage.

The general shape, which holds well beyond this example: $C_{PD}$ is dominated by **timing and verification, not by silicon**. The switch fabric, the isolation cells, and the retention adder together are a fraction of a percent of the domain; the extra cycle of interface latency and the 32 extra reachable states are what actually cost money.

### 3.3 What makes a good power-domain boundary

A strong candidate has:

1. **Different availability:** it is often unnecessary while neighbors stay active.
2. **Long enough idle intervals:** off residency exceeds the energy and latency break-even.
3. **Useful leakage mass:** enough cells or memory leakage to repay the boundary.
4. **Small and stable interface:** relatively few signals cross the cut.
5. **Recoverable or retainable state:** wake behavior is defined.
6. **A physical region:** switchable cells can be placed and powered coherently.
7. **Simple dependencies:** legal on/off combinations are understandable and testable.

The interface criterion is a hardware version of surface-to-volume ratio: saving tends to scale with cells inside the region, while isolation and routing cost scale with signals crossing its surface.

### 3.4 Retain, reinitialize, or checkpoint elsewhere

For every state element, classify the wake policy:

| State class | Typical policy | Reason |
|---|---|---|
| pipeline/transient state | discard and reset | cheap to recreate |
| configuration and architectural state | retain or checkpoint | required to resume correctly |
| cache/data memory | memory-specific retention, flush, or invalidate | bit count makes blanket flop retention impractical |
| security keys | dedicated secure retention or erase | policy and threat model decide |
| externally reconstructible state | reload from AON memory or software | trades wake latency for lower retention leakage |

Do not select retention by RTL hierarchy alone. “Retain every flop in this module” is easy to write and often wasteful. Retention is a state-architecture decision.

### 3.5 The AON domain is a minimal trusted island

Intuitively the AON domain is the chip's night watchman: when the rest of the die is dark it stays lit to notice a wake event, judge whether it is genuine, and bring the sleeping regions back in the right order. It has to exist because of a bootstrap fact — *you cannot power-gate the logic that turns the power back on.* Whatever restores a sleeping region must itself already be powered, so a minimal core of control is exempt from every sleep state. That is also what makes it *trusted*: the wake-and-sequence path is the one circuit that must work in the deepest state, so it is verified hardest. It is an *island* because that circuitry is often physically embedded inside a region that switches off around it.

The always-on domain must contain enough circuitry to detect a wake, validate it, sequence supplies/clocks/resets, and observe completion. It should not become a dumping ground. Every unnecessary AON gate leaks in the deepest state and can never benefit from power gating.

At minimum, audit:

- PMU state and timers;
- wake sources and synchronizers;
- reset and power-good conditioning;
- isolation, switch, save, and restore controls;
- necessary retention supplies and AON repeaters;
- the path that carries a wake request around or through sleeping regions;
- debug/test behavior in every power mode.

### 3.6 Wake latency, decomposed

$\Delta t_{wake}$ appeared in §3.2 as a symbol and in §2.1 as a use-case column. It is a sum of five physically distinct delays with wildly different magnitudes, and an architect who does not decompose it will optimize the wrong one. The circuit derivation of each hardware stage belongs to [Power Gating, Retention, and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) §6 and §12; this page consumes its results and adds the two stages that page does not own — the clock source and the software.

$$\Delta t_{wake} = t_{decide} + t_{ramp} + t_{pg} + t_{clk} + t_{reset} + t_{restore} + t_{reinit}$$

For `PD_NPU`, assume 12.2 nF of virtual-rail capacitance, 3642 switches and a dedicated PLL. Compare two wake paths. On a cold start the driver rebuilds a configuration with 2600 live bits distributed across 128 registers. On a retained wake the PMU can skip that work if the saved configuration still matches the requested model.

| Stage | Mechanism | Time | Set by |
|---|---|---:|---|
| $t_{decide}$ | PMU request → domain accept round trip on a 200 MHz AON fabric, ~20 cycles | 0.10 µs | [Page 08](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) §4 |
| $t_{ramp}$ | staged switch-chain turn-on of 12.2 nF; [page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md) §6.5 gives ~250 ns for 3 nF / 800 cells, and the chain is split four ways | 0.90 µs | switch fabric |
| $t_{pg}$ | power-good comparator plus debounce | 0.50 µs | PDN |
| $t_{clk}$ | NPU PLL was powered down: VCO restart, frequency acquisition, lock-detect qualification | **25 µs** | PLL design |
| $t_{reset}$ | 32 cycles plus three synchronization edges on an available 800 MHz control clock, rounded up | 0.05 µs | reset architecture |
| $t_{restore}$ | 20 control cycles to restore saved state or initialize defaults on cold start, rounded up | 0.03 µs | cell protocol |
| $t_{reinit}$ | Cold path. Budget 32 cycles per register at 100 MHz for software, writes and status checks. Measure this interval with driver timestamps and a bus trace. | **40.96 µs** | firmware |
| **Cold serial total** | Sum of the seven stage budgets | **67.54 µs** | |

The PLL and driver account for 65.96 µs of the 67.54 µs serial path. Halving switch ramp time would save only 0.45 µs. Test the larger contributors first.

1. **Retain the 2600 live bits.** At 1.75 µm² extra per bit this costs 4550 µm². Section 3.2 estimates 0.50 µW of workload-weighted retention leakage. If each of 30 wakes/s in camera mode avoids 40.96 µs at 120 mW, average gross savings are $0.02\times30\times40.96\,\mu\mathrm{s}\times120\,\mathrm{mW}\approx2.95\,\mu\mathrm{W}$. Include the save cost. Invalidate the saved image on a model change or loss of the retention supply. Verify the first command after each kind of wake.
2. **Keep the PLL locked during a burst of frames.** Assume 300 µW extra while held. Keeping it locked across a 1 ms gap costs 0.30 µJ and removes a 25 µs wait. Compare that cost with measured relock energy and the frame deadline. Turn it off for long gaps when the latency budget permits.
3. **Overlap PLL acquisition with slower work.** If a fallback clock can run initialization, measure how much work it completes before lock. The first instruction can move earlier, but full-rate execution must wait for lock and a safe [clock handoff](../03_Frontend_RTL_and_Verification/04_Clock_Division_and_Switching.md). Recompute reset and restore times at the actual control frequency.

For the warm camera path below, use options 1 and 2. The saved configuration is valid, the PLL is already locked and the 800 MHz control clock is available. The compute array starts on a divided branch.

$$\Delta t_{wake} = 0.10 + 0.90 + 0.50 + 0.05 + 0.03 = \mathbf{1.58\ \mu s}$$

First execution can start at 1.58 µs. Section 3.7 budgets another 12 µs to reach full load. A cold-start trace must also include the PLL wait and software initialization. Record separate latency distributions for these paths.

### 3.7 In-rush: what the PDN must absorb, and the wake-latency floor it creates

§2.3 asks whether the power-delivery network (PDN) can support in-rush current when domains wake. The question has two distinct answers on two distinct timescales, and confusing them is common.

**The nanosecond problem: charging the virtual rail.** Closing every switch simultaneously connects a discharged capacitor to the supply. The canonical figure is a 10 nF virtual rail at 0.9 V taken to full voltage in 1 ns:

$$I = C\frac{dV}{dt} = 10\ \mathrm{nF}\times\frac{0.9\ \mathrm{V}}{1\ \mathrm{ns}} = \mathbf{9.0\ A}$$

Charging the NPU’s 12.2 nF from zero to 0.9 V in 1 ns would require an average current of $12.2\ \mathrm{nF}\times0.9\ \mathrm{V}/1\ \mathrm{ns}\approx11.0$ A. The power and return conductors together form a current loop. If its inductance is 200 pH and the current itself rises by 11 A in 1 ns, the required inductive voltage is

$$V_L = L\frac{di}{dt} = 200\ \mathrm{pH}\times\frac{11.0\ \mathrm{A}}{1\ \mathrm{ns}} = 2.2\ \mathrm{V}$$

That exceeds the 0.9 V supply. The assumed current ramp cannot be sustained by this supply path alone. If local decoupling capacitors supply some of the charge, their voltage falls and neighboring blocks on the same rail can see a dip. [Power Gating, Retention, and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) §6 shows how the controller first enables a weak switch, then connects the remaining groups. Spreading the charge over 0.9 µs reduces the average current to $12.2\ \mathrm{nF}\times0.9\ \mathrm{V}/0.9\ \mu\mathrm{s}=12.2$ mA. Budget this time in the wake sequence and check the peak current separately.

**Why the supply dips when the clock starts.** Switching logic suddenly draws more current. The regulator senses the voltage drop and adjusts the converter’s duty cycle, but the inductor current takes time to rise. Suppose the control bandwidth is $f_{sw}/10$ to $f_{sw}/5$. At a switching frequency of 2 MHz, the reciprocal bandwidth gives a rough 2.5–5 µs response scale ([page 08](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) §10.2). For a conservative first estimate, assume the output capacitor supplies the entire increase in current during this interval.

$$\Delta V = \frac{I\,\Delta t}{C_{out}} = \frac{1.31\ \mathrm{A}\times 4\ \mu\mathrm{s}}{22\ \mu\mathrm{F}} = 238\ \mathrm{mV}$$

This estimate uses the capacitor alone and predicts a dip of about 26% of the 0.9 V supply. That exceeds the 5% budget below. The regulator response and the actual load waveform determine the real dip. Check timing and functionality at the resulting local voltage.

Inverting the same equation gives the architectural constraint. For a droop budget of 5 % (45 mV) with 47 µF of output capacitance and a 4 µs loop response, the largest load step the rail will accept is

$$\Delta I_{max} = \frac{C_{out}\,\Delta V}{\Delta t} = \frac{47\ \mu\mathrm{F}\times45\ \mathrm{mV}}{4\ \mu\mathrm{s}} = 0.53\ \mathrm{A}$$

At full throughput the array needs 1.31 A. Suppose the first instruction on the divided clock draws 0.40 A. Stage the remaining load in increments of about 0.30 A at 4, 8 and 12 µs after that first instruction, targeting 0.70, 1.00 and 1.31 A. All four changes fit the 0.53 A estimate. Check the voltage after the last change too. The schedule specifies when full load starts, not when the rail has finished settling.

**How to limit the dip.** A larger output capacitor supplies more charge (100 µF gives $\Delta I_{max}=1.13$ A in this example). Local on-die capacitors supply current during the first few nanoseconds. Both cost area. The sequencer can also start the block at one quarter of its target clock frequency and step up as the regulator responds. If the rail specification permits it, a higher initial set point gives extra voltage headroom. Check the upper voltage limit as well as the minimum operating voltage. See [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) for the transient model.

The partitioning consequence is a rule worth carrying: **a power domain whose peak current is a large fraction of its regulator's rating cannot be woken instantaneously.** If a domain must respond in under a microsecond, it must either stay powered, or be small enough that its load step is inside the regulator's step budget. That is a hard architectural constraint on how large a fast-wake domain may be — and it is the reason a "wake in 500 ns" requirement usually terminates in an always-on island rather than in a cleverer switch.

### 3.8 Memory decides where the boundary goes

§2.3 asks which memories support shutdown, light sleep, deep sleep, or retention. Here is the answer, with the mechanism of each mode, the voltage floor that limits the deepest one, and the reason memory rather than logic usually determines the domain boundary.

**What stays powered in each mode?** The bitcells store the bits. The peripheral circuits decode addresses, drive word lines, sense read data and latch the outputs. Starting from active operation, the four low-power modes below disable different parts of the macro.

| Mode | What is disabled | Data | Leakage (µW/KB @ 85 °C) | Wake |
|---|---|---|---:|---|
| Active | nothing | valid | 8.0 | — |
| Light sleep | periphery clock stopped, sense amplifiers biased off | valid | 5.6 | 1–2 cycles |
| Deep sleep (periphery collapse) | periphery supply removed, array rail held | valid | 4.8 | 10–20 cycles |
| Retention | array rail lowered to $V_{ret}$ | valid | **2.05** | rail ramp + settle, 0.1–1 µs |
| Shutdown | array rail removed | **lost** | ~0.05 | rail ramp + full refill |

**Where the retention number comes from.** Leakage current through an off bitcell transistor falls with drain-to-source voltage through drain-induced barrier lowering (DIBL): $I_{leak}\propto e^{\eta V_{DS}/nV_T}$. At 85 °C the thermal voltage is $V_T = kT/q = 30.9$ mV and $nV_T = 1.3\times30.9 = 40.2$ mV. Dropping the array rail from 0.9 V to 0.55 V therefore multiplies the current by

$$\exp\!\left(-\frac{0.1\times0.35\ \mathrm{V}}{0.0402\ \mathrm{V}}\right) = e^{-0.871} = 0.419$$

and the *power* by a further factor $0.55/0.9 = 0.611$, for a total of $0.419\times0.611 = 0.256$. So $8.0\ \mu\mathrm{W/KB}\times0.256 = \mathbf{2.05\ \mu W/KB}$, a **74 % leakage saving** — which lands inside the 70–90 % band [Power Reduction Techniques](04_Power_Reduction_Techniques.md) §6 quotes for deep-sleep memory, and now it is derived rather than quoted.

**How low can the array supply go?** In a [six-transistor SRAM cell](../00_Fundamentals/06_Memory_Circuits_and_Technologies.md), two inverters form a positive feedback loop. Each inverter drives the other’s input. If the storage node $Q$ is high, the first inverter drives $\overline{Q}$ low. The second inverter takes that low input and drives $Q$ high. The opposite pair of voltages stores the other bit value.

A small disturbance that lowers $Q$ leaves the cell in the same state. If $Q$ falls far enough, $\overline{Q}$ rises and the second inverter pulls $Q$ lower still. The two nodes exchange logic levels. **The stored bit has flipped.**

With the word line low, the **hold static noise margin (SNM)** is the largest sustained DC noise voltage the cell can tolerate in the standard stability test without changing the stored bit. Lowering $V_{DD}$ reduces this margin. At the **data-retention voltage (DRV)** the hold margin reaches zero. SNM measures tolerable noise at a given supply. DRV measures the supply limit itself.

**Why array size matters.** Transistor threshold variations give different cells different retention limits. For this example, model cell DRV as normally distributed with mean 0.30 V and standard deviation $\sigma=25$ mV.

Suppose a single lost bit counts as an array failure. To limit the probability of any loss to $10^{-3}$, divide that budget equally among the cells. For a 2 MiB L2 cache with $2^{24}$ bits, the allowed upper-tail probability per bit and the corresponding number of standard deviations above the mean are

$$P_{bit} = \frac{10^{-3}}{1.678\times10^{7}} = 5.96\times10^{-11} \;\Longrightarrow\; z \approx 6.44$$

$$V_{DRV,array} = 0.30 + 6.44\times0.025 = 0.461\ \mathrm{V}$$

The model places the array limit at 0.461 V. Allow another 60 mV for temperature, aging and voltage drop along the retention rail. The regulator must therefore supply at least 0.521 V at its output. If the available settings are spaced 50 mV apart, the first one that meets the budget is **0.55 V**. This explains the setting used above and in §3.1.

Apply the same failure budget and cell distribution to the always-on island’s 8 KiB SRAM. With only 65,536 bits, each bit can take a larger share of the failure budget.

$$
\begin{aligned}
P_{bit} &= 10^{-3}/65536 \approx 1.53\times10^{-8},\qquad z \approx 5.54,\\
V_{DRV,array} &\approx 0.30+5.54\times0.025 = 0.4385\ \mathrm{V}.
\end{aligned}
$$

Adding 60 mV gives 0.4985 V, so **0.50 V** suffices in this example. With fewer cells, the smaller array is less likely to contain one that needs an unusually high voltage. If only 8 KiB of context must survive, compare the cost of copying that state (§3.4) with the leakage saved by turning off the L2. For an actual macro, use the vendor’s retention limit for the specified conditions and repair configuration.

**The retention-versus-flush break-even, and why it makes the L2 its own domain.** Retention costs power continuously; shutdown costs energy and time once per wake. For the 2 MB L2, at 5 pJ/bit of LPDDR traffic:

$$E_{refill} = 16.78\ \mathrm{Mbit}\times5\ \mathrm{pJ/bit} = 83.9\ \mu\mathrm{J},\qquad E_{writeback} = 0.30\times16.78\ \mathrm{Mbit}\times 5\ \mathrm{pJ} = 25.2\ \mu\mathrm{J}$$

for a total of **109 µJ** per off-and-on cycle, plus roughly 175 µs of degraded performance while the cache refills. Retention power referred to its 0.75 V source is 5.73 mW at 85 °C. The break-even idle time is the ratio:

| Mode | Retention power at $T_j$ | Break-even idle $= 109\ \mu\mathrm{J}/P_{ret}$ | Actual gap between CPU wakes | Winner |
|---|---:|---:|---:|---|
| Interactive, 65 °C | 1.43 mW | 76 ms | 1–20 ms | **retention** |
| Video playback, 55 °C | 0.72 mW | 152 ms | 5–50 ms | **retention** |
| Standby, 35 °C | 0.179 mW | 609 ms | 1–2 s | **flush and shut down** |

The two answers are different in the two residency regimes, so the architecture must be able to do both. That requires the L2 to have an *independent* three-state control — on, retention, off — which is precisely a separate power domain with a separate array supply. **The memory, not the logic, forced the boundary**, and it forced a three-state boundary rather than the usual two-state one. This is the general case: memory is the densest and idlest structure on the die, it dominates both the leakage a domain saves and the retention cost of saving it, and a partition drawn from the logic hierarchy without looking at where the macros sit will be wrong.

Three consequences for the floorplan and the state model, each of which has bitten a real project:

- **A dual-rail macro needs two power grids over the same region.** The periphery follows the logic supply and scales with DVFS; the array supply is separate and is held at $V_{ret}$ during retention. That costs roughly 5–8 % of macro area and constrains where the macro can be placed relative to the domain edge.
- **The array supply and the logic supply must be sequenced.** Bringing the periphery up before the array, or lowering the array while a write is in flight, corrupts data. The macro's datasheet states the ordering; the PMU must enforce it, and it is a state in the power state machine, not a note in a spec.
- **A memory in retention is not a memory that can be read.** Anything that might access the L2 while it is in retention must be blocked or must trigger an exit first. That is a protocol obligation on the fabric, not something isolation cells can fix (§6.1).

---

## 4. Voltage-domain partition strategy

### 4.1 Split only when voltage demand differs in the same time window

Separate voltage domains pay when blocks have different critical-path or throughput demand concurrently. If every block always speeds up and slows down together, one rail avoids regulators, level shifters, state combinations, and rail-routing cost.

Good candidates include:

- latency-critical CPU cores versus a tolerant peripheral fabric;
- an NPU array whose energy-optimal point differs from its control processor;
- memory interfaces constrained to a fixed I/O voltage;
- AON logic optimized for very low leakage rather than peak frequency;
- analog or mixed-signal IP with a required supply independent of digital DVFS.

Start with the [shared-rail estimate](04_Power_Reduction_Techniques.md) from §3.5. At the required frequencies, take the highest minimum voltage among active consumers. Verify that every other consumer tolerates it. If the allowable ranges do not overlap, discard that combination. For the following estimate, assume compatible ranges and constant activity. At fixed frequency, dynamic power rises by $(V_{shared}/V_{needed})^2$. The voltages below are study assumptions. In a project, obtain them from qualified operating points and timing reports.

| Mode | Block | $V_{needed}$ | $V_{shared}$ if one rail | Waste factor $(V_s/V_n)^2$ | Block dynamic at $V_n$ | Excess (mW) |
|---|---|---:|---:|---:|---:|---:|
| AI camera | CPU (30 % duty, 1.2 GHz) | 0.70 V | 0.85 V | 1.475 | 300 | 143 |
| AI camera | fabric | 0.75 V | 0.85 V | 1.284 | 410 | 116 |
| Video playback | CPU (8 % duty, 800 MHz) | 0.62 V | 0.75 V | 1.463 | 90 | 42 |
| Video playback | video + display | 0.70 V | 0.75 V | 1.148 | 475 | 70 |
| Interactive | fabric | 0.75 V | 0.95 V (CPU turbo) | 1.604 | 410 | 248 |

Using the rounded rows, the excess dynamic power at the loads averages $0.02\times259 + 0.07\times112 + 0.06\times248 = 27.9$ mW. The fabric during interactive use accounts for 14.9 mW of that total. First replay the interactive workload and check how often fabric activity overlaps CPU turbo. If the fabric is mostly gated then, the estimate overstates the opportunity.

This is a screening estimate. Recalculate both alternatives at the same supply input, including regulators, crossings, transitions and leakage. Compare the design choices only after checking that both meet the latency target.

### 4.2 An OPP couples voltage and clock decisions

An operating performance point is normally a legal pair or tuple such as `(voltage, frequency, body-bias, temperature limit)`. Voltage cannot be lowered independently of frequency unless timing is still guaranteed. Therefore a DVFS controller coordinates a **voltage domain** and one or more **clock domains**:

- scaling down: reduce clock frequency first, then lower voltage;
- scaling up: raise voltage, wait for regulation and power-good, then raise frequency.

This ordering prevents logic from temporarily running too fast for the available voltage.

### 4.3 Every rail needs a source, and the source decides the boundary

A voltage domain is an abstraction until something produces its voltage. A theoretically independent domain is useless if its regulator cannot transition at the workload timescale, or if conversion loss exceeds the saved core energy. This subsection derives the four regulator families from their circuits, prices each one, and then §4.4 assigns a source to every rail in the running example and defends the choice.

The figure of merit is the system energy, and it has a conversion term the load never sees:

$$
E_{system} = \int \left(\underbrace{P_{load,R}(u,t)}_{\text{what the logic burns}} + \underbrace{P_{conv,R}(u,t)}_{\text{what the regulator burns making it}}\right)dt + \sum_{transitions}E_{OPP\ transition}
$$

Everything below is a way of computing $P_{conv}$.

#### 4.3.1 The linear regulator (LDO): efficiency is conservation of charge

A **low-dropout regulator (LDO)** is a pass transistor in series with the load, its gate driven by an amplifier that compares the output against a reference. It is a controlled resistor. That single structural fact determines everything:

- Every electron delivered to the load came through the pass device from the input, so $I_{in} = I_{out} + I_q$, where $I_q$ is the amplifier's own quiescent current.
- The pass device drops $V_{in}-V_{out}$ at that same current, dissipating $(V_{in}-V_{out})I_{out}$ as heat.

$$\eta_{LDO} = \frac{V_{out}I_{out}}{V_{in}(I_{out}+I_q)} \;\xrightarrow{\;I_q \ll I_{out}\;}\; \boxed{\frac{V_{out}}{V_{in}}}$$

The voltage ratio is an **upper bound**. From 1.8 V to 0.9 V the best case is 50%. From 1.0 V to 0.9 V it is 90%. If quiescent current equals load current, either result halves. Check the regulator’s light-load data and verify dropout at peak load before choosing it.

Two constraints refine it.

**Dropout.** You cannot set $V_{in}=V_{out}$: the pass device needs some drain-to-source voltage to stay in its regulating region. The *dropout voltage* is that minimum, typically 50–200 mV for a discrete LDO and 30–80 mV for an on-die one with a large PMOS pass device. So the best achievable efficiency at $V_{out}=0.9$ V is around $0.9/0.95 = 95\ \%$, and pushing $V_{in}$ closer trades regulation for efficiency.

**Quiescent current.** For a rail whose load is microamps, $I_q$ is the whole story. An always-on rail delivering 357 µA at 0.70 V draws 250 µW; an LDO with $I_q = 2\ \mu$A adds 7.6 µW at a 3.8 V input — 3 % — while its *ratio* efficiency of $0.70/3.8 = 18\ \%$ wastes 1.11 mW. **For a small rail, ask for the ground current; for a large rail, ask for the ratio.** They are different questions and the datasheet answers them in different tables.

The LDO's real advantages are not efficiency at all:

- **Local regulation.** An on-die LDO eliminates the output inductor. Size its pass devices, supply grid and output capacitance for the worst load transient and available headroom. Check die area and heating after placement.
- **It is a filter that happens to regulate.** Its **power-supply rejection ratio (PSRR)** is 40–60 dB in the megahertz range, so a switching converter's 15 mV of ripple at 3 MHz arrives at the load as 15–150 µV. For a PLL, an analog-to-digital converter, or a serializer, that is the difference between meeting a jitter budget and not. A quiet rail fed by an LDO cascaded behind a buck is a standard and correct topology even though it stacks two conversion losses.
- **Response time.** A local control path can shorten a voltage transition. Measure command delay, slew under load and settling separately. See [Runtime Power Management](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) §7.3.

#### 4.3.2 The buck converter: paying an inductor to keep the second power of the ratio

A **buck converter** avoids the pass device's loss by never holding a voltage across a resistive element in steady state. It alternates a high-side switch (input to inductor) and a low-side switch (ground to inductor) at frequency $f_{sw}$ with duty ratio $D$, and the inductor integrates the square wave. In continuous conduction, $V_{out} = D\,V_{in}$ ideally, and — this is the point — the *input current* is $D\,I_{out}$, not $I_{out}$. Charge is not thrown away; it is traded for time in a magnetic field. **That is why the buck needs an inductor: it is the energy-storage element that lets input current and output current differ.** There is no inductorless topology with this property except the switched-capacitor converter of §4.3.3, which substitutes charge storage and pays a different tax.

The losses are what remain. Take the running example's VD_CPU rail: $V_{in}=3.8$ V (battery), $V_{out}=0.9$ V, $I_{out}=1.5$ A, $f_{sw}=3$ MHz, $L=470$ nH with 25 mΩ of DC resistance (DCR), high-side $R_{ds,on}=30$ mΩ, low-side 15 mΩ, gate charge 3 nC driven at 1.8 V, switching transition 3 ns per edge.

$$D = \frac{0.9}{3.8} = 0.237$$

**Conduction loss** — $I^2R$ through whichever devices carry the current:

$$
\begin{aligned}
R_{\mathrm{eq}} &= D R_{\mathrm{HS}}+(1-D)R_{\mathrm{LS}}+\mathrm{DCR}\\
&= [15+15D+25]\,\mathrm{m\Omega}\\
&\approx 43.55\,\mathrm{m\Omega},\\
P_{\mathrm{cond}} &= I_{\mathrm{out}}^2 R_{\mathrm{eq}}\\
&\approx (1.5\,\mathrm{A})^2(43.55\,\mathrm{m\Omega})\\
&\approx 98.0\,\mathrm{mW}.
\end{aligned}
$$

**Ripple penalty** — the inductor current is a triangle, not a line, and RMS current exceeds average:

$$\Delta I_L = \frac{V_{out}(1-D)}{Lf_{sw}} = \frac{0.9\times0.763}{470\ \mathrm{nH}\times3\ \mathrm{MHz}} = 0.487\ \mathrm{A_{pp}},\qquad I_{rms}^2 = I^2 + \frac{\Delta I_L^2}{12} = 2.25+0.020$$

which adds 0.9 % to conduction loss, 0.9 mW. Small here, dominant in a converter with too little inductance.

**Switching loss** — during each transition both voltage and current are nonzero across the switching device:

$$P_{sw} = \tfrac{1}{2}V_{in}I_{out}(t_r+t_f)f_{sw} = 0.5\times3.8\times1.5\times6\ \mathrm{ns}\times3\ \mathrm{MHz} = 51.3\ \mathrm{mW}$$

**Gate-drive loss** — charging and discharging the power FETs' gates every cycle, independent of load:

$$P_{gate} = Q_gV_{drv}f_{sw} = 3\ \mathrm{nC}\times1.8\ \mathrm{V}\times3\ \mathrm{MHz} = 16.2\ \mathrm{mW}$$

**Core loss and controller quiescent** — magnetic hysteresis in the inductor plus the error amplifier, comparators, and reference: ~20 mW.

$$P_{conv} = 98.0+0.9+51.3+16.2+20 = 186.4\ \mathrm{mW},\qquad \eta = \frac{1350}{1350+186.4} = \mathbf{87.9\ \%}$$

Use 88% as a first estimate near this operating point. Before comparing batteries or selecting a part, replace it with efficiency versus input voltage, output voltage and load current, including the light-load mode.

**Now change one number and watch the argument invert.** Drop the load to 50 mA:

| Term | at 1.5 A | at 0.05 A | Scaling |
|---|---:|---:|---|
| Conduction | 98.0 mW | 0.11 mW | $\propto I^2$ |
| Switching | 51.3 mW | 1.71 mW | $\propto I$ |
| Gate drive | 16.2 mW | 16.2 mW | **fixed** |
| Core + controller | 20 mW | 20 mW | **fixed** |
| $P_{conv}$ | 186 mW | 38.0 mW | |
| $P_{out}$ | 1350 mW | 45 mW | |
| $\eta$ | 87.9 % | **54.2 %** | |

At 3 % of full load the converter is 54 % efficient, because 36 mW of its loss does not care that the load left. The repair is **pulse-frequency modulation (PFM)**: below a threshold the controller stops switching continuously and instead delivers energy in bursts, dropping $f_{sw}$ by one to two orders of magnitude and taking the two fixed terms down with it, at the price of larger output ripple and a variable, load-dependent switching spectrum that is harder for analog neighbors to tolerate. With PFM, the same converter reaches 80–85 % at 50 mA.

The partitioning consequence is direct: **do not give a rail its own switching converter if that rail spends most of its residency at a few percent of the converter's rating**, unless the converter has a light-load mode and you have checked that its ripple in that mode is acceptable to everything on the rail. This is the arithmetic behind the §4.4 decision on the always-on rail, and it is the opposite of the naive rule.

The buck's other costs are physical and they land on the package, not the die: one inductor (a 1.0 × 0.5 mm to 2.0 × 1.6 mm part), one to two output capacitors of 10–47 µF, ~6–9 mm² of board area, two to eight package balls sized by current, and one channel of the PMIC. §4.6 counts them.

#### 4.3.3 Switched-capacitor conversion: no inductor, but a ladder of fixed ratios

A **switched-capacitor (SC) converter** transfers charge between flying capacitors in two or more phases. A 2:1 topology charges two capacitors in series across $V_{in}$ and discharges them in parallel into $V_{out}$, so its ideal open-circuit output is $V_{oc}=V_{in}/2$. In general $V_{oc}=V_{in}\times(\text{a rational ratio set by the topology})$.

Under load the output sags by an effective output impedance, and efficiency follows immediately:

$$V_{out} = V_{oc} - I_{out}R_{out},\qquad \eta_{SC} = \frac{V_{out}}{V_{oc}}$$

$R_{out}$ has two asymptotes. In the *slow-switching limit* the capacitors fully equilibrate each phase and the loss is pure charge redistribution, $\tfrac12C\Delta V^2$ per transfer, giving $R_{SSL} = k/(C_{fly}f_{sw})$ with $k$ of order 1 set by the topology. In the *fast-switching limit* the switches' resistance dominates and $R_{FSL}\approx k'R_{sw}$. The design sits between them.

Work an on-die 2:1 IVR from a 1.8 V input: $V_{oc}=0.9$ V, total flying capacitance 20 nF, $f_{sw}=100$ MHz, $k=1$:

$$R_{SSL} = \frac{1}{20\ \mathrm{nF}\times100\ \mathrm{MHz}} = 0.5\ \Omega,\qquad \text{at }I_{out}=0.2\ \mathrm{A}:\ V_{out}=0.9-0.1 = 0.8\ \mathrm{V},\ \eta = \frac{0.8}{0.9} = 88.9\ \%$$

The structural weakness is now visible: **efficiency is capped by the ratio ladder.** To deliver 0.6 V from a 2:1 converter with $V_{oc}=0.9$ V, the best possible efficiency is $0.6/0.9 = 66.7\ \%$ even with infinite capacitance — the converter degenerates into an LDO once it is far from its ratio point. Multi-ratio topologies (2:1, 3:2, 4:3, …) are the repair: each additional ratio adds switches, control, and a reconfiguration transient, and buys a new point of high efficiency.

The other cost is area, and it is the reason SC converters were impractical on-die for two decades:

| Capacitor technology | Density | 20 nF costs |
|---|---:|---:|
| MOS capacitor (thin-oxide) | ~10 fF/µm² | **2.0 mm²** |
| Metal-insulator-metal (MIM), 2 plates | ~2–4 fF/µm² | 5–10 mm² |
| Deep-trench capacitor | 200–300 fF/µm² | **0.08 mm²** |

Two square millimeters to regulate one rail is not an engineering trade, it is a refusal. Deep-trench capacitance — a process option, not a free one — changes the answer by 25×, which is why the production SC-based IVRs have appeared on processes that offer it. The alternative industrial answer is to keep the inductor but move it into the package (air-core or magnetic-thin-film inductors on the substrate), trading capacitor density for package complexity.

#### 4.3.4 The integrated voltage regulator, and why it is what makes per-core DVFS possible

An **integrated voltage regulator (IVR)** is any of the above built on the die or in the package rather than on the board. The efficiency arithmetic is unchanged. What changes is *latency and count*, and those change the architecture.

**Timing a voltage change.** The following design estimates combine command latency and $250\ \mathrm{mV}/\text{slew rate}$ at the endpoints of each range. Settling, clock changes and firmware scheduling add time. See [Runtime Power Management](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) §7.3.

| Source | Command latency | Slew rate | Time for a 250 mV step |
|---|---:|---:|---:|
| Board PMIC over a serial bus | 2–20 µs | 5–20 mV/µs | 14.5–70 µs |
| On-package or on-die buck | 0.2–2 µs | 20–50 mV/µs | 5.2–14.5 µs |
| On-die digital LDO with a direct command | 0.2 µs | 50–500 mV/µs | 0.7–5.2 µs |

**Will the new operating point last long enough?** Integrate input power during entry and exit. If a single 50 µs downward ramp saves power linearly from zero to 0.5 W, it forgoes 12.5 µJ compared with an instantaneous change. That is equivalent to 25 µs of steady savings. The actual break-even dwell time depends on both transitions and the work delayed.

$$t_{\mathrm{dwell}} > \frac{E_{\mathrm{overhead,round\ trip}}}{P_{\mathrm{high}}-P_{\mathrm{low}}}$$

Use positive net overhead relative to staying at the original operating point during the two transitions. For example, if that overhead is 20 µJ and steady savings are 0.5 W, require more than 40 µs **at the low point**. Exclude entry and exit from that dwell. Reject any transition that would miss the service deadline. For a task whose runtime changes, compare total energy for equal completed work.

**Count independently controlled outputs.** A frequency change on one core can leave the shared rail unchanged. Separate simultaneous supply voltages require separate regulated outputs or selectable supplies. Ask the board team for available PMIC channels and the package team for current paths. Ask the physical design team where local pass devices, decoupling and level shifters would fit.

**How a digital LDO regulates.** A comparator can detect low voltage and command more parallel PMOS switches to conduct. When the voltage rises, the controller can remove a switch. Finite step size and feedback delay may cause repetitive voltage ripple. Apply load steps at the lowest input headroom, inspect the minimum voltage and settling time, and check ripple against the consumer’s supply-noise limit.

#### 4.3.5 The result that decides multi-rail architecture: LDOs give you one power of the ratio

Section 4.1 said a block forced to $V_{shared}$ instead of $V_{needed}$ wastes $(V_{shared}/V_{needed})^2$. That is what a *perfect* rail split would recover. What an actual split recovers depends on the regulator, and the derivation is three lines.

Let a block need voltage $V_n$ at a fixed frequency; its dynamic power at that voltage is $P_n = kV_n^2$, so the current it draws is $I = P_n/V_n = kV_n$.

- **Option A — run it on the shared rail at $V_s$.** It draws $kV_s^2$ from the rail.
- **Option B — insert an LDO from $V_s$ down to $V_n$.** The block draws $kV_n$ of current at $V_n$; the LDO passes *that same current* from the $V_s$ rail, so the rail supplies $kV_n\cdot V_s$.
- **Option C — insert a switching converter of efficiency $\eta$.** The rail supplies $kV_n^2/\eta$.

$$\frac{P_B}{P_A} = \frac{kV_nV_s}{kV_s^2} = \boxed{\frac{V_n}{V_s}},\qquad \frac{P_C}{P_A} = \frac{1}{\eta}\left(\frac{V_n}{V_s}\right)^{2}$$

**With these assumptions, input power through an LDO scales linearly with the voltage ratio.** The pass device dissipates $(V_s-V_n)I$. For this sensitivity calculation assume that timing at the required frequency is already qualified at both 0.9 V and 0.65 V.

| Option | Power drawn at the common input, relative to direct connection | Saving |
|---|---:|---:|
| Shared rail at 0.9 V | 1.000 | 0 % |
| LDO to 0.65 V | $0.65/0.9 = 0.722$ | **27.8 %** |
| Buck to 0.65 V at $\eta=0.88$ | $(0.722)^2/0.88 = 0.593$ | **40.7 %** |

Using the leakage approximation in §3.8, a 0.25 V reduction multiplies leakage current by $e^{-0.1\times0.25/0.0402}\approx0.537$. For the same upstream voltage this would reduce the leakage contribution at the input by 46%. At low currents the regulator’s own consumption can dominate. Verify both terms using the expected temperature and sleep-state load.

**Which candidate deserves a closer look?** If $r=V_n/V_s$, the ideal LDO draws a fraction $r$ and the buck draws $r^2/\eta$. The buck uses less input power when $\eta>r$. Use efficiency at the actual load.

- **LDO.** Check dropout at minimum input voltage and peak load. Estimate the on-die temperature rise from pass-device loss.
- **Buck.** Check efficiency across the load histogram. Verify that the inductor, ripple and transient response fit the design.
- **Cascaded regulators.** Measure the intermediate rail when other consumers request higher voltage. Their requests can increase LDO losses for the entire interval.

#### 4.3.6 Can one busy core raise the voltage for its neighbors?

A product team wants longer battery life while a latency-sensitive task runs alongside background work. Can it lower the voltage of the other cores? **Start with the wiring.** The scheduler chooses where work runs. The rail and the qualified operating points determine which voltages are available.

##### ROCKPro64

In Linux v6.12 the [ROCKPro64 supply connections](https://github.com/torvalds/linux/blob/v6.12/arch/arm64/boot/dts/rockchip/rk3399-rockpro64.dtsi#L228-L249) and [RK3399 operating points](https://github.com/torvalds/linux/blob/v6.12/arch/arm64/boot/dts/rockchip/rk3399.dtsi) describe two CPU groups. The first number in each `opp-microvolt` tuple is the target. These are configuration values. Actual voltage at the silicon requires measurement.

| CPUs | Supply | Shared operating-point table | Target at 816 MHz | Target at 1008 MHz |
|---|---|---|---:|---:|
| `cpu_l0` through `cpu_l3` | `vdd_cpu_l` | `cluster0_opp` | 850 mV | 925 mV |
| `cpu_b0` and `cpu_b1` | `vdd_cpu_b` | `cluster1_opp` | 825 mV | 875 mV |

If `cpu_l0` needs the 1008 MHz point, the other three members of its group share the same supply. Assigning a background task to `cpu_l1` cannot give that core a private 850 mV supply. Idle neighbors can still stop switching. The second group has its own table, so comparing the two groups by voltage alone ignores their different execution resources and time to finish.

**Test a scheduling change on the existing board.** Use a repeatable foreground workload with a deadline and a fixed amount of background work. Compare the current placement against moving the latency-sensitive task to the second group while keeping background work on the first. This is a proposed experiment.

1. Inspect `/sys/devices/system/cpu/cpufreq/policy*/related_cpus`, the driver and the available operating points. Reconcile the running firmware and board revision with the source files. [Linux CPUFreq](https://docs.kernel.org/admin-guide/pm/cpufreq.html) explains what each policy controls.
2. Record task migrations, [frequency and idle events](https://docs.kernel.org/trace/events-power.html), temperature and completion timestamps. Check whether the first group actually spends less time at its high point. A frequency request alone cannot establish the voltage or the energy.
3. Align input voltage and current samples to the workload markers. Integrate `V × I` over the same workload including migrations and return to idle. Repeat from comparable temperatures. Report joules per completed batch, missed deadlines and foreground p99 latency.

**Read the result.** If the first group slows down but the second stays awake longer, input energy may increase. If both placements meet the deadline, keep the change only when the energy difference exceeds run-to-run variation and background throughput is preserved. If the first group never slows down, inspect the tasks and frequency limits keeping it busy before changing the hardware.

**Decide whether to split the next design.** Replay the trace with independently qualified operating points for each proposed rail. Count intervals where two active consumers need different voltages. Apply §4.3.5 only to those intervals, then include conversion losses, transitions, extra crossings and any change in runtime. Ask for a package current map, regulator load-step results and timing reports for the new voltage pairs. A split that fails one of these checks does not advance to implementation. Record the failing constraint so the team knows what would change the decision.

### 4.4 Selecting candidate supplies for the mobile SoC study

Return to the hypothetical SoC in §2.4. The table lists candidate sources for evaluation. The board in §4.3.6 is a separate example. Use mode-specific currents to size the converters and dwell times to estimate energy.

| Rail | Voltage | Provisional rating | Candidate source | Check before committing |
|---|---|---:|---|---|
| `VD_CPU` | 0.60–0.95 V DVFS | 2.2 A | Programmable cluster buck | Replay the per-core workload trace. Consider separate outputs only if simultaneous voltage demand differs often enough to pay for them. |
| `VD_NPU` | 0.55–0.90 V DVFS | 1.6 A | Dedicated buck | Check the wake transient at 0.90 V (§3.7) and the camera point at 0.85 V (§4.1). Include the regulator delay on the first inference. |
| `VD_MEDIA` | 0.70 V fixed | 0.8 A | Dedicated buck | Playback alone needs about 0.69 A. Check peak demand with simultaneous decode and scan-out. |
| `VD_SYS` | 0.75 V fixed | 0.7 A | Dedicated buck | Include the fabric and any local regulators it supplies when testing concurrent loads. |
| `VD_L2RET` | 0.55 V | 10 mA | Local LDO from `VD_SYS` | At 4.2 mW the array needs about 7.6 mA. Check the hottest retention corner and quiescent current. Turn the LDO off only after discarding the data safely. |
| `VD_AON` | 0.70 V fixed | 3 mA | Low-quiescent-current buck | Peak active demand exceeds 2 mA. Compare the sleep-current paths below. |
| `VD_AON_LP` | 0.60 V fixed | 25 mA | LDO from a 1.2 V PMIC rail | A 12 mW active load already needs 20 mA before leakage. Check the merged alternative in §4.6. |
| `VDDQ` (memory I/O) | Per memory part | From memory specification | Reserve a PMIC output | Confirm the memory generation, speed grade, rail tolerances and available shared supplies with the interface team. |

**The media rail, in full.** `VD_MEDIA` averages 480 mW during video playback ($\pi = 0.07$). Two candidate sources:

- *LDO from an available 1.00 V intermediate rail.* Assume the rail stays on during playback. The LDO draws $480/0.70=686$ mW at its input. At an assumed upstream efficiency of 87.9%, the battery supplies about **780 mW**. If playback forces a previously idle rail on, include its overhead.
- *Dedicated battery buck at $\eta = 0.86$ (lower ratio, lower current than the CPU converter):* **558 mW at the battery.**

The estimated difference is 222 mW during playback, or 0.222 Wh in one hour. Compare it with the nominal 13.5 Wh battery and the expected playback duration. Test the two converters on the same video, brightness and frame rate. Before reserving a channel, check board placement, thermal limits and the effect on other rails when the decoder starts.

**Can a small rail exhaust the standby budget?** The AON logic draws 250 µW at 0.70 V in deep sleep, or about 357 µA. Compare three paths at the battery. Assume the listed efficiencies exclude the separately added quiescent power. Neglect the intermediate LDO’s quiescent current for this estimate.

| Source | Input | Conversion arithmetic | Battery draw | Waste |
|---|---|---|---:|---:|
| LDO direct from the battery | 3.8 V | $3.8\times357\ \mu\mathrm{A} + 3.8\times2\ \mu\mathrm{A}$ | 1364 µW | **1114 µW** |
| LDO from a 1.0 V rail that is already on | 1.0 V | $357\ \mu\mathrm{W}$, then $/0.78$ for the buck at light load | 458 µW | 208 µW |
| Dedicated PFM buck, low $I_q$ | 3.8 V | $250/0.80 + 3.8\times15\ \mu\mathrm{A}$ | 370 µW | **120 µW** |

The direct LDO loses 1.11 mW, about 56% of a 2 mW standby budget. In this study the dedicated buck draws 88 µW less than the intermediate-rail option. That small difference is sensitive to the regulator’s light-load behavior.

Measure battery current with the same wake sources armed. Capture several complete pulse-frequency modulation (PFM) bursts. If the intermediate rail would otherwise switch off, include the cost of keeping it alive. Verify that its shutdown sequence never removes power from the wake detector.

### 4.5 Boundary and implementation costs

Every legal unequal-voltage crossing must be checked for:

- level-shifter direction and supported voltage range;
- delay at source and sink OPP corners;
- level shifter placement, usually near the receiving or specified domain boundary;
- availability of both rails to the special cell;
- behavior when one side is also power-gated;
- combined isolation/level-shifter cells where the library supports them;
- analog tolerance for signals that are not ordinary digital logic.

Multiple voltage domains also create multiple power grids, voltage areas, rail-aware placement restrictions, and more multi-mode/multi-corner STA views. The boundary is justified by sustained energy value, not merely by the existence of a lower-voltage library.

The STA cost is countable and it is usually the surprise. A boundary between a domain with $k$ operating points and a fixed rail must be timed at $k$ voltage combinations; a boundary between two DVFS domains with $k_1$ and $k_2$ points must be timed at every legal pair, up to $k_1k_2$. The CPU↔fabric boundary in the running example has four CPU operating points against one fixed fabric voltage, so **four voltage combinations, multiplied by the existing process and temperature corners** — a 4× growth in the view count for that interface, and views are the unit in which signoff runtime and engineer attention are spent. Constraining the CPU's four operating points to three, or registering the interface so the crossing is not on a critical path, is often cheaper than paying for the fourth view.

### 4.6 Rail count is a package and PMIC budget, not a die budget

Use this provisional resource budget to ask the package and board teams for a placement check. Replace the assumptions with the proposed PMIC pinout, inductor footprints, routing keep-outs and current limits. A local regulator still needs an input grid and return path.

| Resource | Per external switching rail | Per external linear rail | Per on-die rail |
|---|---|---|---|
| Inductor | 1 (1.0 × 0.5 mm to 2.0 × 1.6 mm) | 0 | 0 |
| Output capacitor | 1–2 × 10–47 µF | 1 × 1–10 µF | on-die decap |
| Board area | 6–9 mm² | 2–3 mm² | 0 |
| Package balls (power + return) | 2–16, sized at ~300 mA/ball | 2–4 | 0 |
| PMIC channel | 1 buck of 6–8 | 1 LDO of 12–20 | 0 |
| Sense/feedback | 1 ball (remote sense) | optional | internal |

At an assumed 300 mA per power ball, round each rail up separately. CPU needs 8, NPU 6, system 3, media 3, and the two always-on rails 1 each. With an equal allowance for returns this gives **44 balls** for these six outputs. The L2 retention supply is local. Count memory I/O, other supplies and sense pins separately. The five proposed digital buck outputs plus the memory reservation would fill a six-buck PMIC before considering peripherals.

A usable package needs room near the actual loads. Overlay the ball map on the escape routing and check worst-case current sharing and voltage drop. If no PMIC channel remains, compare merging compatible rails with adding a local regulator. Recheck which rails must remain live during sleep.

**Challenging `VD_AON_LP`.** Merging the sensor hub's 0.60 V rail into `VD_AON` at 0.70 V frees one PMIC LDO channel and two balls, and saves about 50 µW of quiescent power. First estimate the change at the load. In voice wake the hub uses 3.5 mW, of which 60 % is dynamic. At fixed activity and frequency, dynamic power scales with $V^2$.

$$
\begin{aligned}
P_{\mathrm{dyn},0} &= 0.60(3.5\,\mathrm{mW})=2.1\,\mathrm{mW},\\
\Delta P_{\mathrm{wake}} &= P_{\mathrm{dyn},0}
\left[\left(\frac{0.70}{0.60}\right)^2-1\right]\\
&\approx 0.758\,\mathrm{mW},\\
\Delta\bar P_{\mathrm{dyn}} &= 0.55\,\Delta P_{\mathrm{wake}}\\
&\approx 0.42\,\mathrm{mW}.
\end{aligned}
$$

**Keep the separate rail with the regulators in §4.4.** The hub’s dynamic current alone would be $2.86\,\mathrm{mW}/0.70\,\mathrm{V}\approx 4.1\,\mathrm{mA}$, above the 3 mA rating of `VD_AON`. A larger buck could change the decision. The present 1.2 V to 0.60 V LDO draws about 7 mW at its input to deliver 3.5 mW. Compare both paths at the battery, including conversion losses, quiescent power and residency, then check audio noise. The 0.42 mW load increase alone cannot settle that comparison.

---

## 5. Clock-domain and clock-gating partition strategy

### 5.1 Separate clock domain from clock-gating region

A **clock domain** is a timing relationship. A **clock-gating region** is a set of loads whose clock activity can be disabled together. Many gating regions can live inside one clock domain. Confusing the two creates needless CDC logic or, worse, hides a real asynchronous crossing.

Choose a new clock domain when a block needs an independent:

- frequency or DVFS response;
- phase or clock source;
- stop/start policy that cannot preserve a defined synchronous relation;
- jitter or latency requirement;
- test-clock behavior.

Choose a new gating region when the clock relationship stays synchronous but the block has a distinct enable/residency pattern.

### 5.2 Clock gating follows activity correlation

The useful granularity is set by whether registers become idle together. A root-level gate saves clock-tree power across a large region but can only close when the entire region is idle. A leaf gate captures fine idle opportunities but leaves upstream clock buffers toggling and adds many enable checks.

For gating region $G$:

$$
\Delta P_{clk}(G) \approx \rho_{gated}(G)\,C_{downstream}(G)V^2f - P_{ICG\ overhead}(G)
$$

where $C_{downstream}$ is the clock capacitance below the integrated clock-gating (ICG) cell. Activity correlation, enable stability, clock-tree topology, and test bypass must all be considered.

Put numbers on it for one CPU core. The cluster's 1520 mW of dynamic power divides across four cores, so a core contributes ~380 mW. The canonical split is **20–35 % of dynamic power in the clock tree proper** (buffers and wire) and **35–50 % including each flop's internal clock inverters**; take 27 % and 42 % respectively. Gating at the core's clock root:

$$\Delta P_{clk} = \rho_{gated}\times 0.42\times380\ \mathrm{mW} - P_{ICG} = \rho_{gated}\times 160\ \mathrm{mW} - P_{ICG}$$

At $\rho_{gated}=0.62$ (the interactive-mode idle fraction from §3.2.1) the root gate saves 99 mW of a core's 380 mW while the core is idle — for the cost of one ICG cell, roughly 16–24 transistors, about 1–1.5× the area of a D flip-flop. **The root gate is 1000× cheaper than the power domain and captures the dynamic term the power domain cannot reach without paying a wake latency.** That is the reason the decision order is always clock gating first, power gating second: the clock gate has a break-even measured in cycles, while §3.6 showed the power domain's is measured in microseconds. The derivation of the ICG's glitch-free structure and the leaf-versus-root granularity argument belong to [Power Reduction Techniques](04_Power_Reduction_Techniques.md) §2.

Note what the gate does *not* buy: with the clock stopped, the core still leaks its full 59.3/4 ≈ 14.8 mW at 85 °C. Gating attacks $\alpha C V^2 f$ only. Reaching the leakage term is what §3's entire cost model is about, and it is why the two mechanisms coexist rather than compete.

### 5.3 CDC, reset, and stopped-clock behavior are architectural

At each clock boundary specify:

- data-transfer protocol and maximum rate;
- whether loss, duplication, or reordering is allowed;
- synchronizer depth or asynchronous FIFO capacity;
- reset assertion and deassertion rules on both sides;
- behavior if the destination clock is stopped;
- backpressure behavior if a neighboring power domain is off;
- DVFS transition behavior while transfers are outstanding.

A two-flop synchronizer is appropriate for a stable single-bit level, not a multi-bit bus, event stream, or reconvergent control bundle. The interface protocol belongs in the architecture document before RTL coding begins.

---

## 6. Co-partition the axes with a domain signature

Assign every block a domain signature:

$$
S(b) = \langle PD(b), VD(b), CD(b), RD(b)\rangle
$$

For each connection `a → b`, compare the two signatures. The differences determine the boundary treatment:

| Signature difference | Required question or protection |
|---|---|
| `PD(a) ≠ PD(b)` | Can either side be off alone? Isolation direction, AON feed-through, state/protocol quiescence |
| `VD(a) ≠ VD(b)` | What voltage pairs are legal? Level shifter and voltage-aware timing |
| `CD(a) ≠ CD(b)` | Are clocks synchronous? CDC protocol and timing constraints |
| `RD(a) ≠ RD(b)` | Can reset release create a false event or illegal state? RDC protection |
| several differences | Compose protections and define a single ordered transition protocol |

### 6.1 Boundary composition example

A request travels from a switchable 0.6–0.9 V CPU domain to a 0.8 V AON PMU on an unrelated clock:

1. the request must be held until acknowledged so it cannot disappear during clock synchronization;
2. a CDC handshake transfers it safely;
3. a level shifter handles the legal source/sink voltage pair;
4. isolation forces the inactive request value before the CPU powers off;
5. the cells performing CDC/isolation must be powered from a rail available in the required state;
6. shutdown cannot proceed until the handshake is quiescent or explicitly aborted.

Checking PD, VD, and CD independently would find three cells but might miss the protocol ordering. Co-partitioning treats the crossing as one contract.

### 6.2 Prefer aligned boundaries, but do not force them

Aligning power, voltage, clock, reset, RTL hierarchy, and physical-region boundaries simplifies implementation. However, forcing alignment can destroy useful sharing. Use alignment as a cost-reduction preference, not a law.

Common valid patterns are:

- several power domains sharing one voltage rail;
- one power domain containing several synchronous or asynchronous clock domains;
- one clock source feeding several independently gated power domains;
- an AON control island physically embedded inside a switchable region;
- one RTL IP hierarchy refined into multiple implementation domains;
- several logical blocks grouped into one physical voltage area.

### 6.3 The boundary cost function, and how to evaluate it

Sections 3 and 4 both terminate in "and then you pay for the boundary." This subsection makes that a formula and evaluates it for the running example's interfaces. The *circuits* of the cells counted here — the switch, the isolation cell, the retention flop, the level shifter, the always-on buffer — belong to [Power Gating, Retention, and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) §§2, 8, 10, 11. What belongs here is how many of each a boundary needs, and what that costs in area, delay, corners, and states.

**Counting.** For a boundary between domains A and B carrying $n_{A\to B}$ and $n_{B\to A}$ signals, define indicator $o_A = 1$ if the power state table admits *A off while B is on*, and $o_B$ symmetrically. Then:

$$N_{iso} = o_A\,n_{A\to B} + o_B\,n_{B\to A}$$

The first non-obvious result is in that formula: **isolation count is set by the legal power-state table, not by the wire count.** If B is never on while A is off, the $n_{B\to A}$ term vanishes entirely. For the CPU↔L2 boundary that removes 1072 of 1824 cells — the wide, latency-critical read-return direction — because "L2 off while a core is running" is not a legal state.

Level shifters are counted by voltage relationship and by direction, and the two directions are not the same cell:

$$N_{LS}^{\uparrow} = \sum_{\text{signals}}\mathbb{1}[V_{src} < V_{dst}],\qquad N_{LS}^{\downarrow} = \sum_{\text{signals}}\mathbb{1}[V_{src} > V_{dst}]$$

A signal whose source domain does DVFS across a range that straddles the destination voltage is in *both* sets at different operating points, and needs a dual-rail cell that works either way.

Clock crossings are not counted per wire at all. A single-bit stable level needs a two-flop synchronizer; a bus needs a handshake or an asynchronous FIFO, whose cost is $\approx d\cdot w$ bits of storage plus two Gray-coded pointer sets of $\lceil\log_2 d\rceil+1$ bits each with their own synchronizers. Counting a 128-bit bus as 128 synchronizers is the classic error and it produces a design that is both expensive and wrong ([Async Design and CDC](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md)).

$$A_{boundary} = N_{iso}a_{iso} + N_{LS}^{\uparrow}a_{\uparrow} + N_{LS}^{\downarrow}a_{\downarrow} + A_{FIFO} + N_{sw}a_{sw} + N_{AON}a_{buf} + A_{route}$$

**The direction asymmetry, and why it is an architectural knob.** A low-to-high shifter must actively regenerate the level, because a 0.6 V logic-1 arriving at a 0.9 V gate leaves that gate's PMOS partly conducting alongside its NMOS — a permanent DC crowbar path. The standard cell is a cross-coupled differential structure requiring both supplies routed to it. A high-to-low crossing has no such problem: the input over-drives the receiver, and a characterized buffer suffices. The consequence:

| Direction | Area | Delay adder | Rails routed to the cell | Extra obligations |
|---|---:|---:|---|---|
| High → low | 0.6 µm² | 20–40 ps | one | gate-oxide reliability at over-drive |
| Low → high | 1.5 µm² | 50–150 ps | **two** | both rails valid, or a defined behavior when one is not |
| Dual-rail (straddling DVFS range) | 2.2 µm² | 80–200 ps | two | timed at every legal voltage pair |

**2.5× the area and up to 4× the delay for one direction.** So *orient the boundary so the wide bus travels down-voltage.* Concretely, a 0.6 V NPU writing 512-bit accumulator results into a 0.9 V fabric needs 512 up-shifters: 768 µm² and +100 ps on 512 paths. Performing the final accumulation at the fabric's voltage instead, so the wide path travels high-to-low, costs 307 µm² and +30 ps. The functional result is identical; the difference came from which side of the boundary a pipeline stage sits on, which is a decision made in an architecture document long before anyone opens a library.

**Evaluated: CPU cluster ↔ fabric.** 620 out, 410 in; CPU can be off while the fabric runs, the fabric cannot be off while the CPU runs; CPU at 0.60–0.95 V DVFS against a fixed 0.75 V fabric, so every wire straddles; asynchronous.

| Item | Count | Unit | Area (µm²) |
|---|---:|---:|---:|
| Isolation, CPU outputs only | 620 | 0.7 | 434 |
| Dual-rail shifters, both directions | 1030 | 2.2 | 2266 |
| Asynchronous FIFO pair, 16 × 144 bits, as dual-port macros | 2 | ~1400 | 2800 |
| AON enable buffer tree | ~30 | 0.5 | 15 |
| Routing-channel allowance, 30 % | | | 1655 |
| **Total** | | | **7170 µm² = 0.0072 mm²** |

That is **0.14 % of the CPU cluster's 5.1 mm²**. The area is not the cost. The costs are elsewhere and they are larger:

1. **Latency.** The asynchronous FIFO adds three destination-clock cycles each way. On a memory-bound workload that round trip is worth 2–4 % of instructions per cycle — which, at 1520 mW of cluster power, is 30–60 mW of equivalent energy per unit work. That single number exceeds the entire $B_{PD}$ of `PD_L2`.
2. **Corners.** Four CPU operating points × one fabric voltage = four voltage views for this interface, on top of process and temperature (§4.5).
3. **Always-on routing.** The isolation enable must reach 620 cells from a rail that survives CPU shutdown. That is a small net with an unusual constraint, and routing it *through* the switchable region without accidentally buffering it with an ordinary cell is [page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md) §9.3's classic silicon failure.
4. **Protocol.** Isolation clamps a *value*; it cannot retire an outstanding transaction. The fabric must be quiesced first (§6.1).

**Evaluated: the whole SoC.** Applying the same count to every crossing in the §2.4 table:

| Boundary | Iso cells | Shifters | FIFO pairs | Switch cells | Boundary area (µm²) | Dominant real cost |
|---|---:|---:|---:|---:|---:|---|
| CPU ↔ fabric | 620 | 1030 | 1 | 5900 | 13,070 | +3 cycles each way |
| CPU ↔ L2 | 752 | 0 (same rail family) | 0 | 801 | 1,890 | isolation on the request path only |
| NPU ↔ fabric | 480 | 780 | 1 | 3642 | 10,520 | 4 voltage views |
| Video ↔ fabric | 220 | 400 | 1 | 1000 | 4,110 | none material |
| Display ↔ fabric | 190 | 350 | 1 | 590 | 3,530 | must survive CPU off |
| Video → display | 96 | 0 | 1 | — | 1,890 | frame-boundary quiescence |
| CPU/NPU/etc ↔ AON PMU | 88 | 88 | 4 sync sets | — | 620 | every path must be AON |
| **Total** | **2446** | **2648** | | **11,933** | **35,630 µm² = 0.036 mm²** | |

The estimated boundary area is **0.036 mm²**, about 0.25% of the 14 mm² logic area. For this design the more important constraints are latency, timing corners, always-on routing and verification of reachable states.

---

## 7. A repeatable partitioning workflow

### Step 1 — enumerate use cases and modes

Start with real product behavior, including boot, active workloads, idle, thermal throttle, test, debug, and failure recovery. Assign residency and transition-rate estimates with confidence ranges.

### Step 2 — build the dependency and communication graph

Nodes are blocks; edges carry signal count, bandwidth, timing criticality, clock relation, state ownership, and availability dependency. Mark mandatory AON roots.

### Step 3 — create coarse candidates first

Use architecturally meaningful regions such as CPU cluster, GPU, NPU, modem, media, peripheral group, memory controller, and AON subsystem. Avoid starting from individual RTL modules; RTL hierarchy is often finer than a useful power boundary.

### Step 4 — split only for measured independence

Split a candidate when workload modes show distinct off residency, voltage demand, or clock activity. Quantify saving and transition cost. Record why the split exists and which use case pays for it.

### Step 5 — merge expensive cuts

Merge candidates with many high-bandwidth/critical crossings, identical state schedules, inseparable physical placement, or negligible independent residency. Recalculate benefit after the merge.

### Step 6 — define state and transition contracts

For each domain define on/off/retention states, OPPs, required clocks, reset behavior, entry/exit conditions, quiescence, save/restore policy, timeout/failure response, and legal transitions.

### Step 7 — create the boundary matrix

Enumerate every inter-domain path and its PD/VD/CD/RD differences. Decide isolation clamp, level shifting, CDC/RDC protocol, retention ownership, AON supply, and cell placement policy.

### Step 8 — run physical and verification feasibility reviews

Estimate special-cell count, switch area, rail count, crossing timing, floorplan fragmentation, rush current, number of STA views, number of legal power states, and transition-test count. A domain architecture is not frozen until implementation and verification owners accept it.

### Step 9 — freeze traceable artifacts

Every domain and power mode should trace back to a product use case and forward to:

- the power-architecture specification;
- UPF or CPF;
- RTL hierarchy and clock/reset specification;
- PMU registers, firmware states, and sequencing diagrams;
- timing/power analysis views;
- verification plan, assertions, and coverage;
- floorplan voltage areas and power-grid plan.

---

## 8. Worked SoC partition example

The SoC is the one whose datasheet is in §2.4: CPU cluster, L2, NPU array and controller, video decoder, display pipe, memory fabric, sensor hub, and PMU, with the five modes and residency weights fixed there. This section runs the whole workflow of §7 against those numbers and shows the partition the arithmetic produces — including the two splits it accepts, the one it rejects, and what the accepted partition is worth in each mode.

### 8.1 First proposal

| Block | Power need | Voltage need | Clock need | Architectural decision |
|---|---|---|---|---|
| PMU + wake + RTC | always required | lowest fixed AON rail | slow AON clocks | `PD_AON / VD_AON / CD_AON` |
| CPU cluster | idle gaps in video, off in deep sleep | wide DVFS range | high-performance PLL | `PD_CPU / VD_CPU / CD_CPU` |
| NPU | off except AI modes | energy-optimal OPPs differ from CPU | independent throughput clock | `PD_NPU / VD_NPU / CD_NPU` |
| video decoder | long independent active periods | fixed or narrow range | frame-rate clock family | `PD_VIDEO / VD_MEDIA / CD_VIDEO` |
| display | survives while CPU sleeps | shares media rail | independent pixel clock | `PD_DISPLAY / VD_MEDIA / CD_PIXEL` |
| memory fabric | needed by several engines | fixed system rail | fabric clock | `PD_FABRIC / VD_SYS / CD_FABRIC` |
| sensor hub | active in voice wake | low-voltage rail | low-frequency independent clock | `PD_SENSOR / VD_AON_LP / CD_SENSOR` |

The decoder can stop while the display continues scanning out frames. Keep separate power switches and clock controls. Both blocks can use 0.70 V in the study, so a second media buck has no voltage advantage at this point. Compare light-load efficiency in display-only mode and check that decoder wake does not disturb scan-out before committing to the shared rail.

### 8.2 Boundary decisions, with counts

Each decision below carries the boundary count from §6.3 and the term of §3.2's cost model it lands on.

- **`CPU ↔ fabric`** — power, voltage, and clock boundary at once. 620 isolation cells on CPU outputs only (the fabric is never off with the CPU on), 1030 dual-rail shifters because the CPU's 0.60–0.95 V range straddles the fabric's 0.75 V, and an asynchronous FIFO pair. Boundary area 13,070 µm² including the switch fabric; **real cost 3 cycles each way and 4 voltage views**. The protocol obligation dominates: outstanding transactions must be drained and the interface quiesced before isolation, because a clamp preserves a value and cannot retire a read that the fabric has already accepted.
- **`CPU ↔ L2`** — the widest interface on the chip at 1824 signals, and the cheapest boundary on the chip at 1,890 µm², because the legal power-state table eliminates 1072 of the isolation cells and because both sides sit in the same voltage-domain family, so no shifters are needed. The 752 surviving cells sit on the *request* path, which is registered and has a full cycle of budget; the latency-critical read-return path gains nothing. **This is the §6.3 orientation argument paying for itself**, and it is what makes §3.1's marginal 0.461 mW benefit survivable.
- **`video → display`** — separate power and clock domains, one shared rail. 96 isolation cells on the video outputs, a 96-bit asynchronous FIFO, no shifters. The architectural content is not the cells: the final decoded frame must live in display-owned memory so that video can power down while the panel continues to scan out. Without that, the "video off, display on" state does not exist and the domain split is worthless.
- **`sensor hub → AON PMU`** — 6 signals, and every one of them must be electrically alive when the fabric, the CPU, and the NPU are all dark. Routing this path through the fabric would be a functional dead end, not a slow path. Direct AON routing plus a two-flop synchronizer, 10 cells total, and it is the single most safety-critical boundary in the design because it is the only way the chip ever wakes.
- **`NPU ↔ fabric`** — the DMA quiescence case. Isolation cannot repair a half-issued memory transaction; the PMU must issue a quiesce request, the NPU must complete or abort outstanding descriptors, and only then may the handshake accept. [Runtime Power Management](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) §4 derives that handshake.

### 8.3 The rejection: a separate power domain for the NPU controller, priced on both sides

The NPU controller is 0.32 mm², 26 k flops, 4.35 mW of leakage at 85 °C, and it is used whenever the array is used. Splitting it into its own switchable domain is the kind of proposal that sounds like diligence. Price both sides.

**Incremental benefit.** The 2.62 mW in §3.1 already includes the controller’s leakage whenever the whole NPU is off. The array runs for 85 % of AI-camera mode, which occupies 2 % of wall time. Assume the controller can sleep between command batches for 40 % of that busy time. At 75 °C the controller leaks half its 85 °C value.

$$
\begin{aligned}
p_{\mathrm{busy}} &= 0.02(0.85)=0.017,\\
\Delta B &= p_{\mathrm{busy}}(0.40)(0.5)(4.35\,\mathrm{mW})\\
&= 14.79\,\mu\mathrm{W}.
\end{aligned}
$$

**Cost of isolation.** Allow the controller to sleep while the array runs, and require the array to be on whenever the controller is on. The 272 command signals then need clamps. The 112 return signals have no state with a powered controller and an unpowered array. The clamps occupy only $272(0.7)=190.4\,\mu\mathrm{m}^2$, but each adds 30–60 ps to a path with no slack.

**Recover the delay with voltage.** Use the §2.4 library point of 0.90 V at 1.2 GHz for this sensitivity estimate. A fixed 45 ps isolation delay consumes 5.4 % of the 833 ps cycle. To hold frequency, the original logic must run in 94.6 % of its previous delay. With voltages in volts, solve the alpha-power delay model for the new supply $V_1$.

$$
\begin{aligned}
g(V) &= \frac{V}{(V-0.30)^{1.3}},\\
\frac{g(V_1)}{g(0.90)} &= 1-\frac{45}{833.33}\approx 0.946,\\
V_1 &\approx 0.95587\,\mathrm{V}.
\end{aligned}
$$

Frequency stays at 1.2 GHz, so only the voltage factor changes in the array’s dynamic power.

$$
\begin{aligned}
\Delta P_{\mathrm{busy}} &= 1180\,\mathrm{mW}
\left[\left(\frac{V_1}{0.90\,\mathrm{V}}\right)^2-1\right]\\
&\approx 151\,\mathrm{mW},\\
\Delta\bar P &= 0.017\,\Delta P_{\mathrm{busy}}\\
&\approx 2.568\,\mathrm{mW}.
\end{aligned}
$$

**The extra array power is about 174× the leakage saved.** This calculation estimates the size of the penalty. The `VD_NPU` rail in §4.4 tops out at 0.85 V, so the nominal library point and the proposed voltage increase both lie outside that rail's operating range.

**Add a pipeline stage.** If batches cannot overlap, a 40-cycle batch now takes 41 cycles. Restoring throughput requires $41/40$ times the clock frequency. Solving the same delay model for a period ratio of $40/41$ gives 0.924 V at the same library reference point. With unchanged activity per cycle, dynamic power scales by $(0.924/0.90)^2(41/40)\approx1.080$. The extra 95 mW while busy averages **1.61 mW**, about 109× the benefit. If batches can overlap fully, the stage adds latency without reducing steady-state throughput. In that case, price the added registers and verify the command latency before deciding.

**Verification.** The rule `controller on ⟹ array on` permits three NPU states. Both blocks can be off, the array can run alone, or both can run. The 64 fabric-on states of §3.2.1 grow to $64(3/2)=96$, and the four fabric-off states stay unchanged. That gives **100 reachable states**, up from 68. Assuming twelve additional transitions to verify, the required margin is $M=1+0.15(12)=2.8$. Both voltage-recovery estimates already fail at a margin of 1.

The correct action is the one §3.5 already implies. If the controller is needed for wake, debug, or retention, move *only that subset* into AON logic — a few hundred gates and the retention flops of §3.6 — and leave the rest inside `PD_NPU`. The domain count does not change; the always-on load grows by a few microwatts; and the 272-signal command path is never crossed by a boundary at all.

### 8.4 The acceptance: a separate power domain for the L2, and the fix the arithmetic demanded

§3.1 computed $B_{PD}(\text{L2}) = 0.461$ mW and §3.2.2 computed $C_{PD} = 44.6\ \mu$W, of which **37.5 µW was the quiescent current of the on-die LDO producing the 0.55 V retention rail** — 84 % of the cost of the entire domain, in a component nobody lists on a power-domain proposal. Two changes follow directly from having computed it:

1. **Size the retention LDO for its actual load.** The retention rail carries leakage only: $4.2\ \mathrm{mW}/0.55\ \mathrm{V} = 7.6$ mA at 85 °C and 0.24 mA at 35 °C. A 10 mA LDO has roughly an eighth the quiescent current of a 100 mA one — 12 µA at 0.75 V, or 9 µW.
2. **Collapse the retention LDO in deep sleep.** In standby the L2 is flushed and shut down (§3.8's break-even table), so the retention rail has no load at all for 85 % of the residency. Gating it removes even the 9 µW in those modes.

$C_{PD}$ falls from 44.6 µW to 16.1 µW and $B/C$ rises from 10.3× to **29×**. The split is accepted, and the domain ships with a three-state model — `ON`, `RET`, `OFF` — rather than the two-state model every other domain uses.

The state model is worth drawing, because the L2 is the only domain in the design whose transitions are not symmetric.

```mermaid
stateDiagram-v2
    [*] --> OFF
    OFF --> ON: power up rail<br/>then invalidate all ways
    ON --> RET: quiesce, save metadata<br/>array rail to 0.55 V<br/>gate tags and controller
    RET --> ON: raise rail and settle<br/>restore metadata<br/>release isolation
    ON --> OFF: write back dirty lines<br/>then remove rail
    RET --> OFF: clean before RET only<br/>no writeback here
    note right of RET
        entered when every core is idle
        and the predicted gap is under
        the 76 ms break-even of section 3.8
    end note
    note right of OFF
        entered on the standby path
        wake costs 109 microjoules
        and 175 microseconds of refill
    end note
```

Read the asymmetry. `ON → OFF` must pass through a dirty-line writeback because the cache holds the only copy of modified data; `RET → OFF` cannot write back, because the controller is already power-gated and the tags are unreadable — so entering `OFF` from `RET` requires first returning to `ON`, or requires that the cache was clean when it entered `RET`. That is a **protocol obligation on the PMU sequence**, invisible in a two-state model, and it is precisely the class of defect that a "one power domain per module" partition never has to think about and a real partition always does.

### 8.5 What the partition is worth, mode by mode

The study uses eight power domains (`AON`, `SENSOR`, `FABRIC`, `CPU`, `L2`, `NPU`, `VIDEO`, `DISPLAY`), six external digital rails and a local retention supply. Calculate leakage at the loads. Use §2.4’s temperature factors and the powered fractions below. Powered time includes short idle gaps, so it can exceed busy time.

| Mode | Domains powered (duty within the mode) | Leakage, no partition (mW) | Leakage, with partition (mW) | Saved (mW) | $\pi_m$ | Weighted saving (mW) |
|---|---|---:|---:|---:|---:|---:|
| Interactive | AON, sensor, fabric; CPU 46.1 %; L2 on 38 % / retention 62 %; display | 50.50 | 20.82 | 29.68 | 0.06 | 1.781 |
| AI camera | AON, sensor, fabric; NPU 85 %; CPU 39 %; L2 on 30 % / retention 70 %; display | 101.00 | 61.48 | 39.52 | 0.02 | 0.790 |
| Video playback | AON, sensor, fabric, video, display; CPU 12 %; L2 on 8 % / retention 92 % | 25.25 | 9.96 | 15.29 | 0.07 | 1.070 |
| Voice wake | AON, sensor | 6.313 | 0.076 | 6.236 | 0.55 | 3.430 |
| Deep sleep | AON | 4.464 | 0.002 | 4.462 | 0.30 | 1.339 |
| **Workload average** | | **11.63** | **3.22** | **8.41** | | **8.41** |

One row worked in full, so the rest can be checked. Interactive mode sits at 65 °C, scale factor 0.250. Unpartitioned, every block is powered: $202.0\times0.250 = 50.50$ mW. Partitioned, the always-on set is AON + sensor + fabric = $0.074+2.36+28.3 = 30.73$ mW at 85 °C; the CPU is idle 62 % of the mode and $\rho_{off}=0.87$ of that idle is long enough to gate, so it is dark $0.62\times0.87 = 53.9$ % of the time and contributes $59.3\times0.461 = 27.34$ mW; the L2 is on for the complementary 38 % and in retention otherwise, $0.38\times22.4+0.62\times4.2 = 11.12$ mW; the display contributes 14.1 mW; NPU and video contribute nothing. The sum is 83.29 mW at 85 °C, or $83.29\times0.250 = 20.82$ mW at 65 °C.

Three readings, none of which is available from the block diagram alone:

- **Standby is where the partition earns its keep.** Voice wake and deep sleep contribute 4.77 mW of the 8.41 mW total — 57 % — despite being the *coldest* modes, where leakage per powered gate is 2–3 % of the hot value. Residency wins, exactly as §3.1 predicted.
- **Watch the measurement boundary.** The 0.076 mW in voice wake covers leakage in the sensor hub and AON logic. Section 4.4’s 0.25 mW is the total AON load in deep sleep. Measure each mode separately before adding conversion losses.
- **Test both opportunities on the same trace.** The 8.41 mW estimate covers leakage saved by switching domains off. The 27.9 mW in §4.1 covers excess dynamic power on a hypothetical shared rail. Recompute battery energy for the baseline, each change alone and both together. Gating a block also removes intervals where a separate voltage would have saved energy.

### 8.6 The wake sequence the partition implies

This is the **warm camera path** in §3.6, with the PLL already locked. The figure marks the endpoints of the load ramp. Here `pg` indicates a qualified supply, `iso_n=0` keeps the boundary clamped and `ret_n` controls the retained state.

![NPU wake: 1.6 us to first instruction, 13.6 us to full throughput](../figures/timing/074-low-power-architecture-and-domain-p.svg)

**Follow the event key.** The rail finishes ramping at 1.00 µs (c). The controller waits for qualified power-good at 1.50 µs (d) before enabling the clock. The spacing is schematic. First execution at 1.58 µs rounds to 1.6 µs, and full throughput follows at 13.6 µs.

Overlay PMU events, the clock divider, rail current and local voltage. The 0.40 A first step occurs at 1.58 µs. With 4 µs spacing, target 0.70 A at 5.58 µs, 1.00 A at 9.58 µs and 1.31 A at 13.58 µs. Control active lanes as well as frequency to shape the load. If the last step violates the voltage limit, split it or redesign the supply. Test a cold start separately.

---

## 9. Power-aware design for test constrains the partition

A partition that cannot be tested is not a partition; it is a set of untestable defects. **Design for test (DFT)** interacts with the power architecture in four ways, each of which places a constraint back on §3 and §4, and all four are routinely discovered after the floorplan is frozen.

### 9.1 Shift power, capture power, and why test is a different power problem

In functional operation, the average net toggles well below once per cycle: the canonical figures are **0.05–0.15 transitions per node per cycle for random control logic** and **0.15–0.35 for datapath nets under uncorrelated data**. In scan shift the picture changes structurally. Adjacent bits of a compressed or pseudo-random test pattern are uncorrelated, so each scan flop's output flips with probability ~0.5 per shift cycle, and every combinational cone downstream of those flops sees near-random inputs. Flop-output activity rises by roughly $0.5/0.12 \approx 4\times$.

That does *not* automatically make shift power four times functional power, because shift runs slowly. Work it for the CPU cluster, whose functional dynamic power is 1520 mW at 0.9 V and 2.0 GHz:

$$P_{shift} = P_{func}\times\frac{\alpha_{shift}}{\alpha_{func}}\times\frac{f_{shift}}{f_{func}} = 1520\ \mathrm{mW}\times\frac{0.5}{0.12}\times\frac{100\ \mathrm{MHz}}{2000\ \mathrm{MHz}} = 317\ \mathrm{mW}$$

Comfortable — and the reason it is comfortable is that 100 MHz was chosen *because* of this calculation, not in spite of it. Push shift to 400 MHz to cut test time by 4× and the number becomes 1267 mW, at which point three facts that hold only in test mode start to matter:

1. **Clock gating is disabled.** `test_mode` forces every ICG transparent so that scan can reach the flops behind it. The clock tree that functional operation gates 62 % of the time now toggles 100 % of the time.
2. **All power domains are typically on simultaneously.** Scan reaches a domain only if it is powered, so the default test configuration powers everything — a state the functional power state table may not even contain, and one the PDN was never sized for. Summing the §2.4 datasheet's active column gives 3917 mW of functional dynamic power that no functional mode ever demands at once.
3. **There is no idle.** Functional peak power is bounded by workload structure — stalls, cache misses, dependency chains. Shift has none of these.

**Capture power is the sharper problem.** A single at-speed launch-to-capture cycle following a randomly filled pattern can toggle 30–40 % of nets at the functional frequency, several times the worst functional cycle. The resulting IR droop slows the logic during exactly the cycle whose timing is being measured, so a good die fails — **yield loss caused by the test method, not by the silicon.** The repairs are ATPG-side and PDN-side: fill the don't-care bits of each pattern to minimize transitions rather than randomly (minimum-transition fill typically halves capture toggle), constrain the tool with a per-pattern switching-activity limit, stagger chain enables so that not every chain shifts on the same edge, and schedule domains so that the ones with the most flops are not captured in the same pattern set.

### 9.2 Scan chains must respect power-domain boundaries

A scan chain is a shift register threaded through the design. If it crosses from `PD_CPU` into `PD_NPU`, then whenever either domain is off the chain is broken and every flop beyond the break is unobservable. The rule is therefore that **chains are built within a power domain**, and only the chain's head and tail cross the boundary — through isolation cells that must be forced transparent in test mode, which is itself a mode the isolation control logic has to support.

The cost is chain balancing. Test time is set by the *longest* chain, so ideal balancing divides 1196 k flops evenly. With per-domain chains and integer counts:

| Domain | Flops (k) | Chains at ~18.5 k target | Actual longest chain (k) |
|---|---:|---:|---:|
| CPU cluster | 460 | 25 | 18.4 |
| L2 | 35 | 2 | 17.5 |
| NPU array | 240 | 13 | 18.5 |
| NPU controller | 26 | 2 | 13.0 |
| Video | 138 | 8 | 17.3 |
| Display | 88 | 5 | 17.6 |
| Fabric | 175 | 10 | 17.5 |
| Sensor hub | 28 | 2 | 14.0 |
| AON | 6 | 1 | 6.0 |
| **Total** | **1196** | **68** | **18.5** |

Sixty-eight chains against the 65 a globally balanced design would need — a 4.6 % increase in chain count for the same shift depth, plus 136 boundary crossings that must be functional in every test power state. Small, but it is a real number and it belongs in the DFT budget at partition time rather than in a surprise at chain insertion.

Two second-order effects push the same way. Ordering the chain to follow *physical* adjacency rather than logical hierarchy reduces the wire capacitance toggled per shift, which attacks the §9.1 power problem directly. And grouping flops by clock-gating region inside the chain lets a whole segment be held, which is how low-power ATPG reduces shift activity without reducing coverage.

### 9.3 Testing the special cells themselves

The isolation, retention, and level-shifter cells are the parts of the design most likely to fail silently, because each is invisible in the mode ordinary test runs in.

- **Isolation cells.** A cell stuck transparent passes its data value through, so it looks correct in every functional test and in every scan pattern generated with all domains on. It fails only when the source domain is off — and scan cannot reach an off domain. The test must therefore be a *sequence* driven from the always-on domain: force the isolation enable, power the source domain down, and observe at the receiving side that the clamped value appears. This requires the test controller and the domain-control path to be always-on, and it requires the ATE (automatic test equipment) to be able to sequence the device's supplies. A quiescent-current (IDDQ) measurement in the off state catches the complementary defect, a switch that never fully turns off — the failure mode that produces a 40× sleep-current miss on first silicon.
- **Retention cells.** Testing retention is inherently sequential: scan in a known pattern, assert `SAVE`, remove the domain supply, restore it, assert `RESTORE`, and scan out. Nothing about that is a combinational pattern, so it needs a dedicated retention test mode and tester-controlled rail sequencing. The tester time is small — eight domains at ~60 µs of wake each plus settling is on the order of a millisecond per part — but the *capability* is not: a test program that cannot independently sequence the DUT's rails cannot test retention at all, and that is a decision made when the load board is designed.
- **Level shifters.** A marginal up-shifter works at nominal voltages and fails at the corner where the level difference is largest. Testing it requires applying the *minimum* source voltage against the *maximum* destination voltage — a multi-voltage test point, i.e. an extra test insertion or an extra voltage step within one. Each additional voltage point is directly test cost.

### 9.4 ATPG under power intent, and what it constrains

Modern **automatic test-pattern generation (ATPG)** reads the power intent file alongside the netlist. Given the UPF description of which domains are on in each test mode, the tool avoids generating patterns that require an off domain to respond, models isolation clamps as the constants they are, and reports coverage per power state rather than pretending the fully-on state is the only one. Without power-aware ATPG, coverage credit for boundary logic is fictitious: the tool believes it is testing paths through a domain that the test configuration has powered down.

Four constraints this places back on the partition, which is why the section sits here and not in the signoff chapter:

1. **Every power domain must be controllable from the test interface.** That means a JTAG or IEEE 1687 path to the domain control, and that path must be always-on. A domain that can only be switched by functional software running on the CPU cannot be tested with the CPU off.
2. **The ATE's independent-supply count bounds the number of externally distinguishable rails.** A test program that must exercise six rails on a tester with four programmable supplies will merge two of them, and the merged pair is then untested in the combinations that matter.
3. **Test power states are additional states.** They enter $\lambda_V V_{states}$ alongside the functional ones, and they include combinations — all domains on, all clock gates transparent — that no functional mode contains.
4. **Wide boundaries cost twice.** Once functionally, in isolation-cell delay (§6.3), and once in test, because each crossing needs a controllable and observable point or is untestable in the off state.

The mechanics of scan insertion, compression, fault models, and coverage closure belong to [DFT and ATPG](../06_Signoff/02_DFT_and_ATPG.md); the gated-domain scan flow specifically is [page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md) §13.5. What belongs to the architect is the recognition that **the DFT engineer is a stakeholder in the domain boundary**, with a veto, and that the veto is cheapest to hear before the boundary is frozen.

---

## 10. Failure patterns and review questions

| Failure pattern | Why it fails | Corrective question |
|---|---|---|
| one domain per RTL module | hierarchy does not imply independent residency | which product mode powers one off while its neighbor stays useful? |
| power domain = voltage domain = clock domain | throws away useful sharing or hides required crossings | which axes actually require independent control? |
| maximize domain count | boundary and verification cost grow faster than useful saving | what measured residency pays for each split? |
| isolate signals but ignore protocol | outstanding transfers can hang or duplicate | how is the interface quiesced before isolation? |
| retain every register | AON leakage/area erodes sleep saving | which state cannot be reconstructed? |
| add a voltage island without regulator analysis | rail/transition loss may exceed load saving | how is the voltage generated and at what efficiency/timescale? |
| stop a clock without CDC reasoning | receiver may wait forever or capture a partial event | what happens when either clock stops? |
| route wake through a sleeping domain | no electrical path remains | is the complete wake path AON? |
| omit reset/test/debug modes | silicon fails outside normal functional mode | are scan, debug, boot, brownout, and recovery legal states? |
| write UPF before agreeing on architecture | syntax hardens accidental hierarchy into a bad partition | what use-case and boundary documents authorize every domain? |
| justify a domain from hot-corner leakage | the long-residency modes are the cold ones, where leakage is 2–3 % of its 85 °C value (§2.4) | what does the split save *weighted by $\pi_m$*, not at the corner? |
| budget wake latency from the switch fabric | the rail ramp is 1 % of it; the PLL and the firmware are 98 % (§3.6) | which of the five wake stages is longest, and is it hardware at all? |
| ignore the regulator when sizing a domain | a capacitor-only estimate predicts 238 mV of droop for 1.31 A over 4 µs with 22 µF (§3.7) | what is the largest current step this rail accepts, and how many steps does wake need? |
| pick an LDO because the rail is small | efficiency is $V_{out}/V_{in}$ regardless of load; a 5.4:1 ratio wastes 82 % of a 250 µW rail (§4.4) | what is the *ratio*, and separately what is the quiescent current? |
| assume a rail split recovers $(V_s/V_n)^2$ | an LDO returns only $V_n/V_s$; the second power is dissipated in the pass device (§4.3.5) | what produces the new voltage, and at what efficiency? |
| count isolation cells from the wire count | the legal power-state table eliminates whole directions (§6.3) | which side can be off while the other is on? |
| orient a wide bus low-to-high | up-shifters are 2.5× area, 4× delay, and need both rails (§6.3) | can a pipeline stage move so the wide path travels down-voltage? |
| freeze the partition before DFT reviews it | chains cannot cross an off domain; isolation and retention need sequenced test modes (§9) | can every domain be powered independently *from the tester*? |
| retain a big memory instead of checkpointing a small one | a 2 MB array's DRV needs 6.44σ; an 8 KB array needs 5.54σ (§3.8) | how many bits actually have to survive? |

---

## 11. Architecture handoff checklist

Before the design enters detailed RTL/UPF implementation, require these artifacts:

- [ ] workload/use-case table with residency, transition rate, latency, and performance targets;
- [ ] block dependency graph and explicit AON root;
- [ ] table assigning every instance/IP to PD, VD, CD, and RD;
- [ ] voltage/OPP table with regulator source and legal transition order;
- [ ] clock tree/source/gating plan and CDC protocol per crossing;
- [ ] state ownership table: retain, reset, flush, checkpoint, or reconstruct;
- [ ] legal power-state and transition graph, including boot/test/debug/failure modes;
- [ ] boundary matrix with isolation, clamp, level shift, CDC/RDC, and AON placement;
- [ ] PMU entry/exit sequence with acknowledgements, timeouts, and power-good conditions;
- [ ] preliminary floorplan/voltage-area and power-switch feasibility review;
- [ ] quantitative benefit/cost estimate for every independently controlled domain — $B_{PD}$ and all five terms of $C_{PD}$, evaluated in milliwatts, with the residency weights stated (§3.1, §3.2);
- [ ] regulator source assigned to every rail with its topology, efficiency at the residency-weighted load, quiescent current, slew rate, and maximum accepted load step (§4.3, §4.4);
- [ ] package and PMIC budget: balls, inductors, board area, and channels, per rail (§4.6);
- [ ] wake-latency budget per domain, decomposed into decide / ramp / clock / reset+restore / re-init, with the binding term identified (§3.6);
- [ ] memory mode table per macro: which modes the vendor supports, the retention voltage with its DRV statistics, and the retention-versus-flush break-even at each mode's temperature (§3.8);
- [ ] boundary count per crossing: isolation, shifters by direction, synchronizers or FIFOs, switch cells, and the added latency in cycles (§6.3);
- [ ] DFT sign-off on the partition: chain allocation per domain, test power states, special-cell test strategy, and ATE rail-sequencing requirements (§9);
- [ ] verification plan mapping each legal state and transition to checks and coverage.

The output is not yet a final UPF/CPF file. It is the **architecture contract from which a correct power-intent file can be derived and reviewed**.

---

## Rules to remember

| Rule | Meaning |
|---|---|
| PD, VD, and CD are independent axes | do not force a one-to-one mapping |
| partition from workload modes | block diagrams alone do not reveal useful idle residency |
| coarser first, split with evidence | every domain boundary must repay its overhead |
| isolation protects values, not transactions | quiesce protocols before shutdown |
| DVFS couples voltage and clocks | frequency-down before voltage-down; voltage-up before frequency-up |
| clock domain is not gating region | one synchronous domain can contain many independently gated branches |
| state policy precedes retention syntax | retain only what cannot be acceptably reconstructed |
| AON is minimal but complete | the entire wake and sequencing path must remain powered |
| every legal state needs a legal transition | static configurations alone do not prove safe entry/exit |
| architecture precedes UPF/CPF | the format records decisions; it does not make them |

---

## Estimates and design rules

| Quantity | Value | Why it matters |
|---|---|---|
| Leakage vs temperature | **2× per 10 °C**, so 25 → 85 °C is $2^6 = 64\times$ | the long-residency modes are cold; a hot-corner justification is not a justification (§2.4, §3.1) |
| Logic leakage density, 5 nm-class | 12 mW/mm² at 85 °C, 0.9 V; 0.69 mW/mm² residency-weighted | converts boundary area into $\lambda_A$, the largest physical cost term (§3.2.1) |
| SRAM leakage density | 8 µW/KB active, **2.05 µW/KB in retention at 0.55 V** | 74 % saving, derived from DIBL, not quoted (§3.8) |
| SRAM retention voltage | 0.55 V for 2 MB, 0.50 V for 8 KB | the tail decides: 6.44σ vs 5.54σ for the same DRV distribution (§3.8) |
| L2 flush-vs-retain break-even | 76 ms at 65 °C, 609 ms at 35 °C | different answers in different modes force a three-state domain (§3.8) |
| Cache refill cost | 109 µJ and 175 µs for 2 MB at 5 pJ/bit | the energy a shutdown decision is charged (§3.8) |
| LDO efficiency | $\eta \le V_{out}/V_{in}$ | Approaches the ratio when quiescent current is small relative to load current (§4.3.1). |
| **LDO recovers $V_n/V_s$, not $(V_n/V_s)^2$** | 0.9 → 0.65 V: 27.8 % saved, vs 40.7 % for a buck at 88 % | the second power of the ratio is dissipated in the pass device (§4.3.5) |
| Mobile buck efficiency | 87.9 % at 1.5 A; **54 % at 50 mA** without PFM | gate-drive and controller losses are load-independent (§4.3.2) |
| Regulator slew | PMIC 5–20 mV/µs; on-die LDO 50–500 mV/µs | For a 250 mV step including command time, budget 14.5–70 µs vs 0.7–5.2 µs before settling (§4.3.4) |
| DVFS break-even | Round-trip overhead divided by steady power saved | Check dwell time, equal work and the service deadline (§4.3.4). |
| Virtual-rail inrush | Charging 12.2 nF to 0.9 V in 1 ns takes 11 A on average. A change of 11 A/ns through 200 pH would require 2.2 V. | Stage the switch turn-on to limit the rate of current rise (§3.7). |
| Regulator load-step limit | $\Delta I_{max} = C_{out}\Delta V/\Delta t$ = 0.53 A for 47 µF, 45 mV, 4 µs | Three 4 µs gaps from first execution to full load (§3.7) |
| Cold serial wake | Rail ramp 0.90 µs, PLL 25 µs and driver 40.96 µs of 67.54 µs total | Measure these intervals separately. Warm wake can skip the last two under §3.6’s conditions. |
| Level-shifter asymmetry | up: 1.5 µm², 50–150 ps, two rails. down: 0.6 µm², 20–40 ps | orient the wide bus down-voltage (§6.3) |
| Whole-SoC boundary area | 0.036 mm² for 8 domains and 6 external digital rails — 0.25 % of logic | check latency, timing and control complexity too (§6.3) |
| Reachable power states | 68 of 192 combinations; ~10 entered; +32 for one more domain | the verification term, counted rather than asserted (§3.2.1, §8.3) |
| Scan-shift activity | ~0.5 transitions/flop/cycle vs 0.05–0.15 functional (control logic) | shift is survivable only because $f_{shift}$ is 20× lower (§9.1) |
| Clock-tree share of dynamic | 20–35 % (tree proper), 35–50 % (including in-flop clock) | a root clock gate saves 99 mW of a 380 mW core for one ICG cell (§5.2) |
| Rail-merge test | Check peak current, then compare battery power by mode | the sensor hub needs 4.1 mA for dynamic power alone on a 3 mA rail (§4.6) |

---

## Design trade-offs

**1 — Should this peripheral cluster be its own power domain?**
A peripheral cluster occupies 0.9 mm² of logic with 96 KB of SRAM and 70 k flops, in the §2.4 technology. It presents 340 signals out and 210 signals in to the fabric, on the same 0.75 V rail and the same clock family. It is idle in every mode except interactive, where it is busy 20 % of the time in gaps averaging 400 µs. Its wake latency would be 4 µs and it retains no state. The workload uses the §2.4 residency weights.

Use the §2.4 leakage densities as first estimates for this rail. At 85 °C the cluster leaks $0.9(12)+96(0.008)=11.568$ mW. For a design decision, replace those nominal densities with values characterized at 0.75 V.

**Time available for gating.** The governor waits $3(4\,\mu\mathrm{s})=12\,\mu\mathrm{s}$ before gating. Assume exponentially distributed idle gaps with a 400 µs mean. The fraction of idle time left after the wait is $e^{-12/400}\approx0.970$. During interactive use the cluster can therefore be off for $0.80(0.970)=0.776$ of the mode. It stays off in the other four modes.

Multiply the 85 °C leakage by each row’s residency, temperature scale and off fraction.

| Mode | Residency | Scale | Off fraction | Saved (mW) |
|---|---:|---:|---:|---:|
| Interactive | 0.06 | 0.250 | 0.776 | 0.1347 |
| AI camera | 0.02 | 0.500 | 1 | 0.1157 |
| Video playback | 0.07 | 0.125 | 1 | 0.1012 |
| Voice wake | 0.55 | 0.03125 | 1 | 0.1988 |
| Deep sleep | 0.30 | 0.02210 | 1 | 0.0767 |
| **Total** | **1.00** | | | **0.6271** |

**Cost at 0.75 V.** Assume 250 mA peak current. The 5 % droop allowance is 37.5 mV, so the switches must provide at most $37.5\,\mathrm{mV}/0.25\,\mathrm{A}=150\,\mathrm{m\Omega}$. The required width is $500/0.15\approx3333\,\mu\mathrm{m}$. Round up to 834 cells of 4 µm each.

- **Switch leakage.** At 85 °C the switches leak $834(2\,\mathrm{nA})(0.75\,\mathrm{V})=1.251\,\mu\mathrm{W}$ while off. Applying the table’s combined weight of $0.6271/11.568$ gives 0.068 µW.
- **Boundary area.** Only the 340 outgoing signals need clamps because the fabric stays on whenever the cluster runs. Including 30 % for routing gives $1.3\times(834+340\times0.7)\approx1394\,\mu\mathrm{m}^2$. At 0.69 mW/mm² this costs 0.962 µW.
- **Transitions.** For an estimated 0.93 mm² including SRAM, the virtual rail has 2.79 nF of capacitance. Each cycle costs $CV^2\approx1.57$ nJ. About $0.80/(400\,\mu\mathrm{s})=2000$ gaps start per second of interactive use. Weighting by residency and the fraction that exceed the wait gives $0.06(2000)(0.970)\approx116$ gating cycles per second, or 0.183 µW.

Assume the workload can tolerate the 4 µs wake without a performance penalty.

$$
\begin{aligned}
C_{\mathrm{PD}} &\approx (0.068+0.962+0.183)\,\mu\mathrm{W}\\
&\approx 1.21\,\mu\mathrm{W},\\
B/C &\approx 517.
\end{aligned}
$$

**Give the cluster its own domain.** The four modes in which it never runs contribute about 79 % of the saving, including 32 % from voice wake alone. The low cost depends on the shared rail and clock family, the lack of retention, and the fabric staying on whenever the cluster runs. Revisit the cost if any of those assumptions change.

**2 — Choose a source for a 0.65 V, 400 mA accelerator rail.**
A new accelerator needs 0.65 V and draws 400 mA when active, 5 mA when idle-but-powered. It is active 4 % of the time. Available: a 1.00 V rail already produced by a battery buck at 88 %, a spare PMIC buck channel, and 0.15 mm² of die area. The alternatives are direct operation at 1.00 V, an on-die LDO and a dedicated buck from the 3.8 V battery with 86% active and 60% idle efficiency.

Compare power at the battery. Treat the active load as dynamic at fixed frequency and the idle current as leakage. At 0.65 V the accelerator consumes $0.65(400)=260$ mW active and $0.65(5)=3.25$ mW idle.

**(a) Existing 1.00 V rail.** Active load power rises to $260(1.00/0.65)^2\approx615$ mW. Using the §2.4 DIBL coefficient and a subthreshold slope term of 0.0402 V, the idle current rises by a factor of $e^{0.1(0.35)/0.0402}\approx2.39$ to about 12 mA. Divide both load powers by 0.88 for the battery draw.

**(b) On-die LDO.** Neglect its quiescent current. The 1.00 V rail supplies the same 400 mA active and 5 mA idle as the 0.65 V load. The battery therefore supplies $400/0.88$ mW active and $5/0.88$ mW idle.

**(c) Dedicated buck.** Assume the quoted conversion efficiencies exclude 50 µW of quiescent power. The battery supplies $260/0.86+0.05$ mW active and $3.25/0.60+0.05$ mW idle.

Weight the unrounded estimates by time, $\bar P=0.04P_{\mathrm{active}}+0.96P_{\mathrm{idle}}$.

| Battery power (mW) | Active | Idle | Average |
|---|---:|---:|---:|
| (a) Existing rail | 699.30 | 13.57 | 41.00 |
| (b) On-die LDO | 454.55 | 5.68 | 23.64 |
| (c) Dedicated buck | 302.38 | 5.47 | 17.34 |

**Choose the buck for minimum battery draw.** It saves about 6.3 mW over the LDO, or 0.151 Wh per day. A 3.85 V, 3500 mAh battery stores about 13.5 Wh nominally. The daily saving is about 1.1 % of that energy. Estimating the runtime gain also requires the rest of the system’s average draw.

**When might the LDO still win?** Verify its pass devices fit in 0.15 mm² and dissipate 140 mW when active. The buck needs a channel, board space for an inductor and at least two supply balls plus returns at the assumed 300 mA per ball. At 40% activity the LDO averages about 185 mW and the buck 124 mW. Compare that 61 mW gap with the measured duty cycle and placement cost.

**3 — Budget the wake latency of a display pipe, and decide on retention.**
The display pipe is 1.0 mm² of logic and 256 KB of SRAM, has 12 k configuration flops, its own PLL, and 6 KB of register state that firmware writes over a 100 MHz, 32-bit register bus at 2 cycles per write. Its rail is 0.70 V and it draws 250 mA when scanning out. $C_{out}$ on the media rail is 22 µF, and the regulator responds in 4 µs. It must resume scan-out within 2 ms of a wake request to avoid a visible artifact.

Switchable area is $1.0 + 0.08$ (SRAM macro) $= 1.08\ \mathrm{mm^2}$, so $C_{virt} = 3.24$ nF and the staged ramp, scaling [page 07](07_Power_Gating_Retention_and_Wake_Sequencing.md)'s 250 ns per 3 nF, is ~0.27 µs.

| Stage | Value |
|---|---:|
| PMU decide + handshake | 0.10 µs |
| Rail ramp, 3.24 nF | 0.27 µs |
| Power-good | 0.50 µs |
| PLL relock (pixel PLL powered down) | 25 µs |
| Reset + restore | 0.06 µs |
| Firmware re-init: $6\ \mathrm{KB}/4\ \mathrm{B} = 1536$ writes × 2 cycles at 100 MHz | 30.7 µs |
| **Serial total** | **56.6 µs** |

Then the load ramp: $\Delta I_{max} = 22\ \mu\mathrm{F}\times(0.05\times0.70\ \mathrm{V})/4\ \mu\mathrm{s} = 0.193$ A, so 250 mA needs two steps and one 4 µs gap. Total to full scan-out: 60.6 µs.

Against a 2 ms deadline, **60.6 µs passes with 33× of margin, so retention is not required for latency.** Check it on energy instead: 12 k retention flops would cost $12{,}000\times1.75\ \mu\mathrm{m^2} = 21{,}000\ \mu\mathrm{m^2}$ (1.9 % of the block) and $12{,}000\times4.5\ \mathrm{nW} = 54\ \mu$W at 85 °C. The energy saved is 30.7 µs of rail-up-but-idle time per wake at ~60 mW, i.e. 1.84 µJ; the display wakes perhaps 5 times per second in interactive mode ($\pi = 0.06$), so $0.06\times5\times1.84\ \mu\mathrm{J} = 0.55\ \mu$W.

**Firmware reinitialization meets the deadline.** Retaining the configuration adds 54 µW of leakage to avoid an estimated 0.55 µW of wake energy averaged over time. The 31 µs saved on each wake is unnecessary for this 2 ms deadline. A higher wake rate or a tighter display deadline could change the choice.

**4 — The direction of a wide voltage crossing.**

Suppose a 0.60 V switchable vector engine sends 384 bits to a live 0.85 V fabric and receives 128 bits. The library’s combined up-shifter and isolation cell costs 2.2 µm² and adds 100 ps. A down-shifter costs 0.6 µm² and adds 30 ps. Assume the receiving engine tolerates the live inputs while off.

| Interface option | Up-shifted and isolated bits | Down-shifted bits | Cell area | Added delay on the wide path |
|---|---:|---:|---:|---:|
| Wide results leave the engine | 384 | 128 | 921.6 µm² | 100 ps |
| An alternative partition sends wide operands into the engine and returns narrow results | 128 | 384 | 512.0 µm² | 30 ps |

The second partition saves 44% of the crossing-cell area and 70 ps on the wide path, about 10.5% of a 1.5 GHz cycle. The narrow path still pays 100 ps. Changing the partition is worthwhile only if the dataflow supports the narrower return, the narrow path still meets timing and any extra processing or movement preserves throughput. Moving 384 flops into the live fabric at 4.5 nW per flop would add about 1.7 µW during engine sleep.

**5 — Is the retention rail worth its regulator?**
A 512 KB memory can be held in retention at 0.55 V, produced by an on-die LDO from a 0.90 V rail. The LDO's quiescent current is 30 µA. The memory's alternative is shutdown, costing 21 µJ of refill. The block enters this state 40 times per second at 45 °C.

Retention leakage: $512\ \mathrm{KB}\times2.05\ \mu\mathrm{W/KB} = 1.05$ mW at 85 °C, and at 45 °C the scale factor is $2^{-4} = 0.0625$, so 65.6 µW. Referred to the 0.90 V source through the LDO, $\eta = 0.55/0.90 = 0.611$: $65.6/0.611 = 107\ \mu$W. Add the LDO's quiescent, $30\ \mu\mathrm{A}\times0.90\ \mathrm{V} = 27\ \mu$W: **134 µW total.**

Shutdown: $40\ \mathrm{s^{-1}}\times21\ \mu\mathrm{J} = \mathbf{840\ \mu W}$.

**Retention wins at 40 wakes per second.** From 0.90 V the model gives about 134 µW, matching the cost of roughly 6.4 refills per second. Feeding the LDO from 0.75 V reduces its input power to about 112 µW and moves the crossover to about 5.3 refills per second, provided it still meets dropout requirements. Infrequent wakes can favor shutdown even when retention wins on a busier workload.

---

## Design check

Measure time when only one is active. Price lost independent sleep against extra switches, isolation, retention and wake coordination for a split domain.

**Read next**

- [Power Reduction Techniques](04_Power_Reduction_Techniques.md) implements the chosen mechanisms
- [Power Gating, Retention, and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) builds the switch fabric, retention cells, and turn-on sequence for every boundary this page draws
- [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) turns the resulting state graph into a controller
- [UPF/CPF Power Intent](05_UPF_and_CPF_Power_Intent.md) makes the architecture machine-readable

### Abbreviations

| Term | Meaning |
|---|---|
| AON | always-on |
| ATE | automatic test equipment |
| ATPG | automatic test-pattern generation |
| CDC | clock-domain crossing |
| CPF | Common Power Format |
| DFT | design for test |
| DIBL | drain-induced barrier lowering |
| DRV | data-retention voltage |
| DVFS | dynamic voltage and frequency scaling |
| EDA | electronic design automation |
| ELS | enable-plus-level-shift cell |
| ESR | equivalent series resistance |
| FSM | finite-state machine |
| IP | intellectual property |
| IVR | integrated voltage regulator |
| LDO | low-dropout regulator |
| OPP | operating performance point |
| PDN | power-delivery network |
| PFM | pulse-frequency modulation |
| PMIC | power-management integrated circuit |
| PMU | power-management unit |
| PPA | power, performance, and area |
| PSRR | power-supply rejection ratio |
| RDC | reset-domain crossing |
| RTL | register-transfer level |
| SC converter | switched-capacitor converter |
| SNM | static noise margin |
| STA | static timing analysis |
| UPF | Unified Power Format |

## Cross-references

- **Down the stack (what this page consumes):** [Power Fundamentals](01_Power_Fundamentals.md) for the master power equation, the alpha-power delay model used to price every lost megahertz in §8.3, and the 2×/10 °C leakage rule that drives every residency-weighted sum here; [Block Activity and Power](02_Block_Activity_and_Power.md) for the per-mode activity and residency weights that §2.4's mode table assumes as input.
- **Mechanisms this page selects but does not build:** [Power Reduction Techniques](04_Power_Reduction_Techniques.md) derives clock gating, DVFS, multi-$V_t$, body bias, and encoding, and §3.5 there owns the $(V_{shared}/V_{needed})^2$ shared-rail argument that §4.1 evaluates; [Power Gating, Retention, and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) owns the switch circuit and its sizing, the rush-current staging that §3.7 budgets time for, the retention and isolation cells that §6.3 counts, and the physical power-up sequence that §8.6 schedules.
- **Up the stack (what consumes this page's output):** [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) turns the state graph counted in §3.2.1 into a PMU and a set of governors, and owns the quiescence handshake §8.2 requires; [UPF/CPF Power Intent](05_UPF_and_CPF_Power_Intent.md) translates the PD/VD state model and boundary matrix into a tool-consumable flow.
- **CDC/RDC:** [Asynchronous Design and CDC](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md) develops the synchronizers and asynchronous FIFOs whose cost §6.3 counts; [Lint, CDC, and RDC Signoff](../03_Frontend_RTL_and_Verification/07_Lint_CDC_RDC_Signoff.md) explains structural verification.
- **Clock generation:** [PLL, DLL, and Clock Distribution](../03_Frontend_RTL_and_Verification/05_PLL_DLL_and_Clock_Distribution.md) explains the relock time that dominates §3.6; [Clock Division and Switching](../03_Frontend_RTL_and_Verification/04_Clock_Division_and_Switching.md) explains the glitch-free switch that makes the fallback-clock repair possible.
- **Memory:** [Memory Circuits and Technologies](../00_Fundamentals/06_Memory_Circuits_and_Technologies.md) for the bitcell and its noise margins behind §3.8's DRV statistics.
- **Test:** [DFT and ATPG](../06_Signoff/02_DFT_and_ATPG.md) for scan insertion, compression, and coverage closure, of which §9 uses only the power-relevant subset.
- **Physical feasibility and signoff:** [Floorplanning and Power Planning](../05_Backend_Physical_Design/03_Floorplanning_and_Power_Planning.md) for voltage areas and grid construction, [Physical Design](../05_Backend_Physical_Design/01_Physical_Design.md), [Static Timing Analysis](../06_Signoff/01_STA.md) for the view multiplication of §4.5, and [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) for the PDN and decap analysis §3.7 depends on.
- **Section index:** [00 Index](00_Index.md).

---

## References

1. IEEE, *IEEE 1801-2024: Standard for Design and Verification of Low-Power, Energy-Aware Electronic Systems*, 2024, published 2025. The current active UPF standard and its incremental-refinement model: https://standards.ieee.org/ieee/1801/7466/
2. Silicon Integration Initiative (Si2), *Low Power Coalition archive*. Hosts CPF 2.1, the CPF/UPF interoperability guide, and the flow-oriented low-power design guides: https://si2.org/si2-openstandards/
3. Keating, M., Flynn, D., Aitken, R., Gibbons, A., and Shi, K., *Low Power Methodology Manual for System-on-Chip Design*, Springer, 2007. Architecture-to-implementation treatment of multi-voltage design, power gating, isolation, retention, and verification; the source of the domain-signature and boundary-matrix discipline of §6.
4. Cummings, C., *Clock Domain Crossing Design and Verification Techniques Using SystemVerilog*, SNUG papers. CDC protocol principles used in §5–§6.
5. Erickson, R. W. and Maksimović, D., *Fundamentals of Power Electronics*, 3rd ed., Springer, 2020. The conduction/switching/gate-drive loss decomposition and the light-load efficiency behavior worked in §4.3.2, and the control-bandwidth limit behind §3.7.
6. Seeman, M. D. and Sanders, S. R., "Analysis and Optimization of Switched-Capacitor DC–DC Converters," *IEEE Transactions on Power Electronics*, 23(2), 2008. The slow-switching-limit and fast-switching-limit output-impedance model used in §4.3.3.
7. Kim, W., Gupta, M. S., Wei, G.-Y., and Brooks, D., "System Level Analysis of Fast, Per-Core DVFS Using On-Chip Switching Regulators," *IEEE HPCA*, 2008. The argument that regulator transition time, not efficiency, is what sets the granularity of DVFS — §4.3.4's central claim.
8. Burton, E. A. et al., "FIVR — Fully Integrated Voltage Regulators on 4th Generation Intel Core SoCs," *IEEE Applied Power Electronics Conference (APEC)*, 2014. A production integrated-regulator case study covering the package-inductor and per-domain-count trade-offs of §4.3.4 and §4.6.
9. Qin, H., Cao, Y., Markovic, D., Vladimirescu, A., and Rabaey, J., "SRAM Leakage Suppression by Minimizing Standby Supply Voltage," *IEEE ISQED*, 2004. The data-retention-voltage distribution and its dependence on array size, which §3.8 uses to derive the 0.55 V and 0.50 V retention rails.
10. Girard, P., Nicolici, N., and Wen, X. (eds.), *Power-Aware Testing and Test Strategies for Low Power Devices*, Springer, 2010. Shift and capture power, low-power ATPG fill, and domain-aware scan architecture, used throughout §9.

---

← [Activity and workload phases](02_Block_Activity_and_Power.md) · [All chapters](../reference/Contents.md) · [Choosing a power reduction technique](04_Power_Reduction_Techniques.md) →
