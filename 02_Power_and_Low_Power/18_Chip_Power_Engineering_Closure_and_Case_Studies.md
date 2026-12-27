# Chip Power Engineering — From Product Budget to a Signed-Off Design

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Power](00_Index.md) · [Glossary](../reference/Glossary.md)

**A proposed fix reduces average watts but increases wake current. What belongs in the approval record?**

> **Prerequisites** · [Power fundamentals](01_Power_Fundamentals.md), [block activity](02_Block_Activity_and_Power.md), [domain architecture](03_Low_Power_Architecture_and_Domain_Partitioning.md), [signoff overview](06_Power_Analysis_and_Signoff.md). This page integrates the specialist workflows in Chapters 12–17; it does not replace a foundry-qualified signoff flow.

## 0. The design problem

A clock gate can reduce average power while making a wake-up current spike worse. A product has to complete the required work on time, stay within the energy budget and meet local voltage, temperature and reliability limits in every required state.

The evidence changes as the design matures. Early event counts predict which changes could help. Mapped activity, extracted supply paths and silicon measurements reveal which assumptions held.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12},"htmlLabels":false}}%%
flowchart TD
    S["Product workloads, throughput/latency, rails, battery/cooling"] --> B["Allocate per-block/per-mode power and current budgets"]
    B --> A["C-model, event counts, analytical/empirical coefficients"]
    C["Cell/IP characterization: PVT, states, energy/current"] --> A
    A --> R["RTL activity + estimated implementation"]
    C --> R
    R --> G["Mapped / placed / routed netlist + timing + parasitics"]
    G --> P["Power analysis: spatial hierarchy + time-resolved loads"]
    C --> P
    P --> I["PDN static and dynamic voltage + EM"]
    I --> T["Voltage-aware timing + electrothermal/reliability"]
    P --> T
    T --> D{"All required scenarios pass?"}
    D -->|No| E["Root cause, architectural/RTL/physical/firmware ECO"]
    E --> A
    D -->|Yes| X["Release evidence; production characterization"]
    X --> M["Rail measurements, PMU/counters, shmoo and correlation"]
    M --> B
    M --> C
```

An SoC (system on chip) may divide these steps among different teams. A power engineer is accountable for the model or deliverable assigned to them, and for making its interface to adjacent teams unambiguous. Do not silently equate power modeling, low-power RTL, electrical power integrity (PI), and post-silicon characterization; they are related jobs with different evidence and expertise.

## 1. Role ownership and the artifacts a team exchanges

| Workstream | Input and daily question | Owned output | Next owner |
|---|---|---|---|
| Product/architecture power | Customer scenarios and service-level objectives; is 1 W sufficient at target performance? | workload/rail budget, power-state/operating-point matrix, power/performance/area (PPA) tradeoff study | IP and system architects, power management |
| C-model and architecture power | Cycle/event traces, IP configuration; which block burns the energy and why? | calibrated energy/event and leakage model, versioned counters, uncertainty and holdout report | IP architects, RTL power analyst |
| Cell, SRAM and hard-IP characterization | Process models, SPICE circuits, extracted parasitics, operating states | Liberty tables, macro energy/operation and leakage/current models; correlation decks | Synthesis, STA, power and PI tools |
| RTL power | Real programs, traces, gating/enable coverage; is the new RTL actually more efficient? | per-block breakdown, hotspot/optimization proposals, regression diff at equal work | RTL designers, synthesis, verification |
| Implementation power | Synthesized, scan-inserted, clock-tree and post-route views; what power changed and why? | mapped activity, internal/net/leakage reports, clock/memory breakdown, peak vectors/current models | Power integrity, timing, thermal and physical teams |
| PDN/EM–IR | Physical power grid, bumps, package, load sources; where and when does delivered voltage fail? | per-rail voltage maps and worst waveforms, branch currents, electromigration (EM) results, fix proposals | Physical design, STA, packaging, firmware |
| Thermal and reliability | Power density maps, package/cooling, qualification requirements | junction temperature maps, time-dependent hotspot/aging scenarios, signed margin report | Reliability, physical and system design |
| Power management and low-power verification | Power-state tables, regulator/sensor interfaces, traffic/residency | state/transition policy, safety and performance checks, UPF/functional regressions | RTL, firmware, OS, product validation |
| Post-silicon power | Instrumented board and chip, laboratory measurements, software counters | rail-level measured curves, V/f operating point evidence, model residuals, production limits | next design/model revision and product |

A small team may assign many of these to one person. On a large CPU, GPU or NPU, each is a specialization. For example, the RTL engineer may own ICG (integrated clock-gate) placement choices at RTL, but the physical designer owns the realized clock tree and PI engineer owns the extracted rail model. They must agree on mode, cell library, workload and clock assumptions.

### 1.1 Reading routes by job

- **Pre-silicon architectural power engineer:** Chapters [01](01_Power_Fundamentals.md), [02](02_Block_Activity_and_Power.md), [12](12_Architectural_and_RTL_Power_Modeling.md), [13](13_Cell_Macro_and_IP_Power_Characterization.md), [14](14_Pre_Silicon_Power_Analysis_Workflow.md), [11](11_Low_Power_in_CPU_GPU_and_NPU.md), and [17](17_Post_Silicon_Power_Characterization_and_Correlation.md). The deliverable is a model accurate enough *for the decision*, not just a fit plot.
- **RTL power optimization engineer:** Chapters [04](04_Power_Reduction_Techniques.md), [09](09_RTL_Low_Power_Design_and_Coding.md), [10](10_Power_Aware_Verification_and_UPF_Checking.md), [14](14_Pre_Silicon_Power_Analysis_Workflow.md). Read the clock and memory sections of [13](13_Cell_Macro_and_IP_Power_Characterization.md) before auditing a report.
- **Electrical power integrity/physical power engineer:** [06](06_Power_Analysis_and_Signoff.md), [15](15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md), [16](16_EM_Electrothermal_and_Reliability_Signoff.md), then the physical-design book. You need the current-time-space contract from [14](14_Pre_Silicon_Power_Analysis_Workflow.md) and library current assumptions from [13](13_Cell_Macro_and_IP_Power_Characterization.md).
- **Power management and performance/energy engineer:** [03](03_Low_Power_Architecture_and_Domain_Partitioning.md), [07](07_Power_Gating_Retention_and_Wake_Sequencing.md), [08](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md), [12](12_Architectural_and_RTL_Power_Modeling.md), [17](17_Post_Silicon_Power_Characterization_and_Correlation.md). Waking, throttling and energy per completed task all matter.
- **Silicon characterization/model correlation engineer:** [17](17_Post_Silicon_Power_Characterization_and_Correlation.md) with [12](12_Architectural_and_RTL_Power_Modeling.md), [13](13_Cell_Macro_and_IP_Power_Characterization.md), [15](15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md). Do not call a silicon measurement a cell-power label until the measurement boundary has been reconciled.

## 2. Define the contract before generating power numbers

Specify the rail boundary (on-die device, package pins, regulator output, regulator input, wall), voltage operating point, observed current, temperature boundary, workload initial state, measured region of interest (ROI), and performance target. These are independent axes.

A chip with a target 1 W sustained core rail and 1.2 W during short bursts does *not* automatically have a 1.2 W thermal or PI limit. The package/VRM (voltage regulator module) may tolerate 1.2 W for milliseconds but not the current slew of a sub-nanosecond clock event. The die has its own local minimum-voltage and reliability requirement. For each, specify who approves the threshold, at what timescale, and what conditions are assumed.

$$
E_{\rm rail} = \int_{t_0}^{t_1} V_{\rm rail}(t) I_{\rm rail}(t)\,dt,\qquad
P_{\rm avg}= E_{\rm rail}/(t_1-t_0),\qquad
e_{\rm work}=E_{\rm rail}/N_{\rm completed}.
$$

If a voltage rail is constant at $V$, $P=VI$; for a time-varying rail do not replace the average of the product by the product of averages without proving that the covariance is negligible. The metrics below describe *different physical phenomena*, not interchangeable estimates.

| Metric | Scope and units | Meaning |
|---|---|---|
| Average watts | rail and ROI | thermal/energy budget and steady operation |
| Joules/operation or per request | fixed workload, equal quality/completed work | energy efficiency |
| peak window watts | max average in explicitly specified window | regulator/thermal budget at that timescale |
| Peak and slew of current | specified source/branch, A and A/s | PI and regulator stress |
| Local effective supply | $V_{DD}(x,t)-V_{SS}(x,t)$, V | available voltage at the cell or macro; compare to legal operation |
| static rail drop | DC load/source boundary, V | resistive grid margin under the specified average/current-map scenario |
| EM | foundry deck and technology-specific measures | survival margin for wires/vias across mission profile |
| Temperature | spatially resolved junction temperature, °C | timing, leakage, reliability and cooling margin |

An integer number called "peak power" is not interpretable until the time window and boundary are known. The peak of a 1 ms rolling window and the peak of a 50 ps window might differ by orders of magnitude on the same design.

### 2.1 Workload ownership and the mode matrix

Start with real application phases; introduce synthetic tests to isolate or stress mechanisms, not to replace application coverage.

| Scenario family | What is held constant | Coverage question |
|---|---|---|
| Idle, retention, deep sleep | state table and wake source | AON leakage, unauthorized toggles, wake latency and resume integrity |
| Representative customer workload | data/seed and end-to-end quality/performance target | phase residency, average and energy/task |
| Compute/memory/IO saturated separately | legal frequency/voltage and target throughput | workload shape changes the dominant component and external bandwidth |
| Mixed resource saturation | legal concurrency and dependencies | spatial/temporal load overlap; not a sum of independently infeasible maxima |
| Boot, power-up, DVFS and clock restart | initial/target legal states, regulator slew, ordering | rush current, timing, interruption and recovery |
| Sustained-hot and burst-cold | environmental and initial thermal condition | temperature/leakage feedback; how long the burst can last |
| Manufacturing scan shift and capture | authorized test mode/pattern class, expected test limits | scan heat, capture droop and resulting test yield risk |
| Rare but legal corner sequences | reviewed operational envelope | simultaneous events absent from mainstream benchmarks |

For example, summing independent per-engine maximum powers may intentionally produce a pessimistic upper envelope, but it is *not* proof those activities can co-occur. Conversely a real application trace that never wakes two domains at once does not prove the transition safe; an appropriate legal directed test can cover the missing boundary. Distinguish a representative trace, a stress case, and a conservative bound. Maintain a cross-product of legal mode, workload, process/voltage/temperature (PVT), phase, and physical/firmware configuration; choose views through a reviewed coverage rationale, not by assuming every combination is independently physically plausible.

## 3. Worked case: a 1 W core that passes average power but fails a local rail constraint

All numbers in this section are **synthetic**, deliberately small enough to recompute. They illustrate decisions, not process capabilities or a measured CPU result.

A CPU cluster at 0.75 V and 1 GHz has a 1 W sustained budget at the nominal rail. A workload retires 500,000 committed instructions during a 1 ms window (one million cycles). At the same library voltage and temperature, a post-route gate-power analysis returns the following exclusive categories. SRAM here includes its own array/periphery power; do not add the same macro's clock power again. The clock category is the chosen project's delivered report convention, not a universal EDA taxonomy.

| Exclusive component (W) | Baseline | Gate/operand isolation candidate | Delta (W) |
|---|---:|---:|---:|
| Clock network and clock-related cell power under agreed attribution | 0.250 | 0.170 | -0.080 |
| Non-clock data activity in logic | 0.320 | 0.290 | -0.030 |
| SRAM macro dynamic | 0.200 | 0.200 | 0.000 |
| PLL/control/other exclusive dynamic | 0.080 | 0.080 | 0.000 |
| Leakage (including added cells) | 0.150 | 0.155 | +0.005 |
| **Total** | **1.000** | **0.895** | **-0.105** |

The logic candidate's net $-30$ mW can come from reducing unnecessary input toggles by 40 mW, offset by 10 mW of added control and isolation. This attribution is a hypothesis until hierarchy reports and waveforms confirm it. At identical work and execution time:

$$
E_0=1.000\,\mathrm{mJ};\quad E_1=0.895\,\mathrm{mJ};\quad
e_0=2.000\,\mathrm{nJ/instr};\quad e_1=1.790\,\mathrm{nJ/instr}.
$$

The nominal improvement is 10.5% in both power and energy. Suppose instead a *different* policy introducing wake delays achieves the same average 0.895 W but takes 1.05 ms to retire 500,000 instructions. Energy becomes 0.93975 mJ, a 6.025% reduction; instruction throughput falls from 500 MIPS to about 476 MIPS. That policy is inadmissible if the product required 500 MIPS. An RTL clock-enable optimization preserving functional timing should not silently impose this extra delay; it is a different experiment, not an acceptable regression hidden by equal average power.

### 3.1 Find the cause before changing RTL

Assume the clock report shows 100 mW in a gated subdomain whose leaf flops are not doing useful work for 60% of cycles. Before attributing a 60 mW opportunity to that figure, separate the upstream trunk and downstream branches. Suppose the branches driven by that gate consume 70 mW. The upstream clock trunk still switches when the gate closes, so its remaining 30 mW stays in the budget. The ideal piece of clock power avoided is $0.60\times70=42$ mW, before gate-control and input clock capacitance overhead. The candidate table claims an 80 mW clock saving. Even this ideal gate leaves at least 38 mW to explain. Locate the additional branches in the clock-tree report and reconcile their activity before crediting the full reduction.

Choose enable signals that follow the architectural validity contract, including reset, scan, pending responses and wake. Implement the enable with a supported ICG cell/inference pattern; re-run equivalence and timing, clock-gating checks, scan and power-aware verification. Compare the actual physical clock tree after place and route. If the achieved clock reduction is only 15 mW, the delta can be investigated in this order:

1. Did the enable suppress the intended cycles in the same ROI?
2. Was the gate inferred, and are the flops it owns the intended group? Did synthesis duplicate, remove or relocate it?
3. How much cap is downstream rather than upstream? Did the new gating tree add buffers or change slew?
4. Did the real program change throughput, memory requests or residency?
5. Is the activity on new cells measured or filled by defaults?

Each question is observable: enable duty cycle, gate-to-sink fanout, mapped pin activity, post-CTS capacitance, retired instructions/time, power reports. The answer is not to tune a model coefficient until the promised energy appears.

### 3.2 Now discover the PI failure

At an ideal 0.75 V, reducing average power from 1 W to 0.895 W reduces mean rail current from 1.333 A to 1.193 A. **Neither average tells us how much current one region draws at wake-up.** Suppose a local path has 0.10 Ω resistance and carries 80 mA, giving an 8 mV drop. When several clock gates open together, their downstream clock branches resume switching. If that adds a sustained 200 mA, the new current is 280 mA. The steady drop becomes 28 mV, an increase of 20 mV.

**What happens before the upstream current catches up?** Suppose that during the first 0.3 ns the load draws 100 mA more than the upstream network supplies. The local capacitor supplies the difference, releasing 30 pC. For an ideal 1 nF capacitor the voltage falls by 30 mV over that interval.

$$
\Delta V_C=\frac{\int_0^{0.3 ns}(I_{\rm load}-I_{\rm upstream})\,dt}{C}
=\frac{30\,\mathrm{pC}}{1\,\mathrm{nF}}=30\,\mathrm{mV}.
$$

The 30 mV is the capacitor’s voltage change during the first 0.3 ns. The 20 mV is the additional resistive drop after settling. The inductive voltage $L\,di/dt$ depends on the current slope in a particular branch. Adding these values as simultaneous peaks would mix different times and locations. Solve the power delivery network for the local supply and return waveforms, then subtract the return voltage from the supply voltage at each instant.

Suppose transient analysis of this synthetic case produces a 38 mV worst local effective-supply drop relative to 0.75 V in a critical region, against an illustrative 30 mV project allocation. The rail check fails by 8 mV even though the chip average budget passes. That fact does not itself prove an incorrect path, but it demands the domain's PI/timing policy be applied. Voltage-aware STA (static timing analysis) uses approved delay models at the effective supply of each launch, data and capture cell or a qualified approximation. Path sensitivity to voltage and droop timing matter: slower launch clock and data path may consume setup margin; slower capture clock can move the capture edge later; hold and clock jitter must be checked separately. No single global derate is always conservative.

### 3.3 Choose a repair by mechanism, not by menu

| Candidate | Direct mechanism | What to rerun; why this can lose |
|---|---|---|
| add/widen strap, via/contact, or closer power access | reduce local path resistance/current crowding | PG extraction, VDD and VSS maps, routing/DRC, timing and EM; routing congestion and possible redistributed current |
| strategically place decap | deliver missing transient charge / alter impedance | spatial current waveform, transient/impedance and overshoot, placement and leakage; could shift an antiresonance |
| phase or stagger legal wake activity | reduce coincident current slew | functional/UPF, latency, clock/reset and DFT behavior, new peak vectors; longer activation can hurt performance |
| adjust clock frequency/voltage guardband | change cell timing/demand and available supply | timing at each operating point, power, regulator efficiency, thermal and qualification; may permanently spend watts to cover rare droop |
| reduce unnecessary toggles/gate clock | reduce activity or spread current pulses | architecture/RTL verification, gate-power and physically resolved PI, timing; average savings do not guarantee peak improvement |

For a short local droop caused by aligned wake edges, a useful experiment is to keep the same set of clocked work and final state, but legally stagger start times. Record cell current and source current, minimum differential voltage per region, elapsed cycles, timing and total rail energy. If worst drop improves while energy is unchanged, the mechanism is reduced temporal overlap, not a mysterious power reduction. If all workloads fail static at the same macro edge, investigate grid connectivity and resistive path instead. No firmware throttling should be used to mask an illegal unconditional hardware state; the hardware/firmware contract must make the offending event unreachable or safe.

### 3.4 Close it across electrical and system budgets

At a fixed 90% illustrative regulator efficiency, the 1.000 W rail consumes 1.111 W input. If candidate efficiency at its own operating point is 88%, its 0.895 W rail consumes 1.017 W input, reducing this modeled input power approximately 8.5%, not 10.5%. Other rails and conversion losses are excluded in both cases. If a new power domain adds another regulator with appreciable fixed loss, compare input and delivered rail energy separately over the mission profile, not just the lowered core voltage. The correct product metric may include DRAM, board and cooling; those boundaries are deliberately outside the example.

## 4. Connecting a power claim to the implementation

The 0.895 W estimate in §3 and the 38 mV droop are meaningful together only if they describe the same candidate. A change to the clock tree can alter both switching capacitance and the timing of local current demand. A voltage map from the previous revision would break that connection.

| Evidence | What ties the results together |
|---|---|
| Design | RTL and netlist revision, clock tree, routed geometry, parasitics, library corner and power intent |
| Workload | Program and inputs, completed work, correctness, start and end markers, clocks and operating state |
| Power | Trace scope, activity mapping, fallback assumptions, energy by rail and hierarchy, timing model |
| Local voltage | Current waveforms at supply pins, source and return paths, package model, initial state and time resolution |
| Release limits | Applicable timing views, temperature and reliability rules, workload deadline and disposition of any violation |

### 4.1 Regression gates that do not hide bad data

The exact tolerances are a project decision. Reasonable classes of checks are:

1. **Data identity:** all input hashes belong to the expected release; required macro models exist; formats and units are accepted; no stale ECO.
2. **Functional:** workload ends normally; correct result; counts/latency/quality match the baseline contract; legal state and support assertions.
3. **Activity:** clocks/reset and important enables actually annotated; report unannotated/high-energy structures; quantify uncertainty from fallback, not only net-count coverage.
4. **Accounting:** exclusive per-rail/hierarchy sums reconcile with total within report precision; memory/clock/internal categories do not overlap; energy from time series integrates to the reported average over the same window.
5. **Timing/PI:** qualified views and limits used; confirm PG connectivity before voltage checks; compare local effective supply and timing; rerun impacted EM/thermal, setup/hold, test and wake views after fixes.
6. **Trend gate:** compare matched baseline first, then expected change range and performance; an unexplained improvement deserves the same scrutiny as an unexplained regression.
7. **Release:** every required case has a pass or formally accepted risk disposition by the responsible owners; unresolved limitations remain visible.

A quick approximate power estimate can be helpful even with missing detail. The correct response is to label it as such and keep it out of the signoff gate, not to assert completeness.

## 5. Debug cookbook: isolate the earliest divergence

| Symptom | First discriminator | Causal follow-up |
|---|---|---|
| C-model watts higher than gate reference | compare equal completed work, ROI cycles and clock rates | inspect equivalent events at acceptance, issue, execution, retirement and replay; disambiguate memory latency and clock gated residency |
| RTL vs mapped power suddenly drops | check coverage, hierarchy mapping and inferred clock gates | check synthesis optimization, operand activity, absent macro/library models, reset and time units |
| post-CTS power rises despite identical RTL | separate added/rebuilt clocks, buffers, loads and internal terms | compare extracted capacitance, slew, fanout and tree topology |
| average power passes, local Vmin fails | check which region and time fail; static also fails? | use local current/time map and grid topology, decompose source/return path and investigate wake/scan overlap |
| more decap makes a different peak worse | compare impedance spectra and time-domain waveforms | review placement and parasitic loop, resonances/anti-resonances and series damping |
| EM violation moves after adding a via | inspect segment/branch current distribution, local temperature and deck measure | physically current redistributed, not disappeared; evaluate network and all neighboring cuts |
| STA fails only with droop-aware constraints | identify launch, capture, path/local rail timing and supply difference | compare correlated waveforms or qualified spatial views; do not derate every path blindly |
| board power exceeds signoff | confirm rail boundary, efficiency, clocks, firmware and temperatures | align counters and work; separate implementation/process/leakage/macro/system load; measure uncertainty |
| power virus shows low power while dynamic failures exist | verify legal concurrency, spatial load and temporal resolution | align source/current model, inspect activation timing and peak window, not just scalar watts |
| low-power ECO decreases average but increases energy/task | compare time to completion and auxiliary rails | repeated wakes, lost locality, added traffic or fixed leakage may dominate; test equal quality |

Start with data and reference boundary. Then test the first point in the chain where the two runs disagree. This is the same debug discipline as RTL functional debugging: a mismatch at cycle 100 may be caused by a handshake divergence at cycle 3, not something to be corrected at cycle 100.

### 5.1 The weekly cadence in a typical development team

- **Architecture phase:** refresh workload/feature inputs, characterize uncertain coefficients, make ranked sensitivities and review block/rail budget; provide a model revision, not an editable spreadsheet with hidden assumptions.
- **RTL development:** triage regression reports and candidate power reduction mechanisms; reproduce a matched workload; explain the physical source of active cycles and clock/data toggles; agree changes and tests with RTL/verification.
- **Implementation:** compare post-synthesis, CTS and routed signoffs; ensure activity and library binding; rank hierarchy/physical hotspots by contribution or severity; transfer current maps to PI and coordinate ECO impact.
- **PI/signoff:** keep the scenario matrix, extraction deck and source model versioned; run checks, classify failures, confirm fixes with impacted regressions and document dispositions.
- **Silicon and next generation:** synchronize counters and rail telemetry, measure operating-point behavior over dies/conditions, determine which residual belongs to model or hardware, and feed evidence into the next budget and architecture.

A strong engineering review contains a baseline, a changed mechanism, quantified sensitivity, the matched result, limitations and an explicit decision. Prefer reproducible observations over dashboard percentages.

## 6. The release decision for the 1 W cluster

The candidate in §3 consumes 0.895 mJ for 500,000 instructions in 1 ms. The arithmetic supports a 10.5% saving at equal throughput. Two independent issues still block release.

- **Attribution.** The mapped branch can explain at most 42 mW of the reported 80 mW clock saving. Another 38 mW needs a source in the clock-tree and activity reports. If a hierarchy change silently dropped a clock from annotation, part of the saving disappears when coverage is restored.
- **Delivery.** The local voltage falls to $0.750-0.038=0.712$ V, below the allocated minimum of 0.720 V. An earlier or later wake edge can change the overlap of the current pulses even when total work and energy stay the same.

A staggered wake is a candidate if the failure follows the overlap. It must recover at least 8 mV at the failing location without causing a new minimum elsewhere or violating the 1 ms deadline. A persistent drop under steady load instead points to the supply or return path. A wider feed can lower resistance while transferring current to adjacent vias, so the new extraction also changes the reliability evidence.

The decision remains **hold for repair**. A corrected activity report could confirm the saving while leaving the rail failure intact. Conversely, a cleaner waveform would leave the clock-power discrepancy unresolved.

## 7. How the budget window changes the choice

Two implementations complete the same work. A uses 0.9 W for 2 ms, or 1.8 mJ. B uses 1.2 W for 1.3 ms, or 1.56 mJ. At 1.2 W, B has until 1.5 ms to match A’s active energy.

For a job released every 2 ms, B has 0.7 ms left before the next job. It can spend 0.24 mJ on idle and transitions before losing the energy advantage, equivalent to about 343 mW over the gap. A 1 W limit averaged over the full period permits up to 0.44 mJ in that gap. The thresholds answer different questions. B can meet the sustained power budget while consuming more energy than A.

If the limit applies throughout the active interval, B fails it. Even under the longer averaging window, peak current, local droop and wake timing still constrain the design.

## Design check

Compare energy per task, peak current, droop, wake latency and timing margin under the same workload. Name the failing limit and the experiment that would clear it.

## Cross-references

- [Architecture/RTL power modeling](12_Architectural_and_RTL_Power_Modeling.md), [cell and IP characterization](13_Cell_Macro_and_IP_Power_Characterization.md), [pre-silicon power analysis](14_Pre_Silicon_Power_Analysis_Workflow.md)
- [Static and dynamic IR/PDN](15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md), [EM and electrothermal signoff](16_EM_Electrothermal_and_Reliability_Signoff.md), [silicon characterization/correlation](17_Post_Silicon_Power_Characterization_and_Correlation.md)
- [UPF/CPF](05_UPF_and_CPF_Power_Intent.md), [power-aware verification](10_Power_Aware_Verification_and_UPF_Checking.md), [runtime power management](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md)
- [Design flow](../reference/Design_Flow.md)

## References and evidence boundary

The cases use synthetic inputs. Product signoff requires measurements or qualified analyses for the actual design, technology, workloads and operating conditions.

For tool capabilities and modeling assumptions, consult the original sources.

- [Synopsys PrimePower (RTL-to-signoff power)](https://www.synopsys.com/implementation-and-signoff/signoff/primepower.html)
- [OpenROAD static IR analysis](https://openroad.readthedocs.io/en/latest/main/openroad/psm/README.html)
- [Ansys RedHawk-SC voltage-aware timing training](https://learninghub.ansys.com/c/ansys-redhawk-sc-voltage-timing-flow-with-synopsys-primetime/578)
- [McPAT original paper](https://doi.org/10.1145/1669112.1669172)

---

← [Correlating power models with silicon](17_Post_Silicon_Power_Characterization_and_Correlation.md) · [All chapters](../reference/Contents.md) · [Register-transfer level design](../03_Frontend_RTL_and_Verification/01_RTL_Design_Methodology.md) →
