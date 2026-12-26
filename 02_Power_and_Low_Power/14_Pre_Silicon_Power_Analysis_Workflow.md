# Pre-Silicon Power Analysis Workflow — From Workloads to a Reproducible Power Signoff

[Course](../Start_Here_Learning_Path.md) · [Section](00_Index.md) · [How the tools work](../Tool_Theory.md)

**What does an unannotated net mean in a switching-activity report?**

> **Prerequisites** · [Power Fundamentals](01_Power_Fundamentals.md), [Block Activity and Power](02_Block_Activity_and_Power.md), [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md), [RTL Low-Power Design and Coding](09_RTL_Low_Power_Design_and_Coding.md), and [Power-Aware Verification](10_Power_Aware_Verification_and_UPF_Checking.md).
> **Scope:** the digital ASIC power-estimation and power-closure engineer's hands-on work, from benchmark selection and activity generation through report reconciliation and ECO (engineering change order) validation. [Synthesis](../04_Synthesis/00_Index.md), [Physical Design](../05_Backend_Physical_Design/00_Index.md), and the other power chapters own the detailed implementation, power integrity, and cell-library models; this page owns the evidence pipeline that feeds them. Tool names identify representative flows, not an endorsed vendor or a claim that a command works in every release.
> **Evidence boundary:** all numeric examples below are constructed teaching scenarios, not measured product silicon, not results from a proprietary tool run. The open-source exercise uses a publicly documented command sequence; it is an exercise, not a claim of execution in preparing this chapter.

---

## 0. Why a separate workflow chapter?

A power engineer must connect two things that are normally owned by different teams: what the machine **did**, and the electrical energy that operation required. Neither a pass in functional verification nor a plausible power report proves that their connection is correct. A test can pass while executing the wrong region of interest, driving the wrong clock, bypassing most of the memory traffic, or exercising a different power mode. A signoff tool can print six significant digits for a design whose SRAM has no power model, half of whose clock gates were never annotated, and whose trace includes reset for 90% of its duration.

The first job is therefore not to minimize a watt number: it is to build an **auditable chain** from product requirement to design release, then identify the causal difference between an over-budget and a meeting-budget design. This is why architectural models, RTL analysis, gate-level power signoff, and silicon correlation coexist. Their cost and observable boundaries differ. There is no stage-independent promise about percentage error, nor does increasing netlist detail by itself ensure accuracy.

A typical chip has more than one owner of power results. Architecture owns power and performance requirements, operating modes, and budget allocation. Design and verification own correct workload execution, enables, and traces. Library/IP teams own power models and their valid conditions. Physical design and CAD (computer-aided design) own placement, extraction, timing and power-grid databases, tool infrastructure, and implementation fixes. A dedicated power team often owns the cross-layer methodology, estimates, hotspot triage, power budgets and closure tracking; another team may own electrical integrity signoff. Exact organization varies between companies, so a useful handoff names the artifact and accountable role rather than assuming every "power engineer" has the same job.

## 1. The analysis contract and the life of one power number

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    SPEC["Product mode, budget, performance target"] --> W["Workload + executable + ROI"]
    W --> SIM["RTL / emulation / gate simulation"]
    SIM --> A["Counters + timed activity"]
    DB["Netlist, libraries, PVT, clocks, parasitics, power state"] --> M["Link, map, audit annotation"]
    A --> M
    M --> P["Cell + net + macro energy"]
    P --> R["Average, energy, peak, hierarchy, rail reports"]
    R --> D["Power budget / performance / IR review"]
    D --> H["Root cause: architecture, activity, library, implementation"]
    H --> ECO["Change one mechanism"]
    ECO --> SIM
    ECO --> DB
    R --> Q["Release manifest + limitations + signoff handoff"]
```

Define the **region of interest (ROI)** as a pair of boundaries with a precise interpretation, typically from a particular architectural event to a particular completion event, or a time window within a stable mode. The same label "SPEC" does not guarantee the same input, compilation flags, process-affinity constraints, cache warm-up or actual retired work.

Before generating vectors, freeze the following:

| Contract field | Concrete example (illustrative) | Failure if omitted |
|---|---|---|
| Work done | 1,024 committed output tiles of a fixed shape and precision, reference checksum | A faster but incomplete computation appears efficient |
| Mode | Mission, accelerator enabled, host and memory-controller clocks active | OFF-state activity is combined with ON-state leakage |
| Electrical boundary | load rails A/B of the accelerator; HBM and voltage-regulator losses separate | Rail watts compared against board watts |
| Electrical view | 0.8 V nominal, specified temperature and process corner, extracted RC corner; 1 GHz functional clock | Comparison mixes voltage or timing |
| Window | start after warm-up; retire 1,024 tiles; include drain until final visible completion if contract requires it | Reset/warm-up/drain silently reweighted |
| Statistics | mean and energy per tile; peak over defined 1, 10, 100 ns moving windows | "Peak" has no defined time resolution |
| Coverage | clock/enable, SRAM operation and power state coverage; mapped direct and inferred activity by power-relevant group | A high net match percentage masks the missing expensive instances |
| Baseline | same workloads and conditions, revision A, tool/model checksums | A library upgrade is confused with an RTL optimization |

A single run should produce at least:

- a result CSV with explicit units, hierarchy, rail, scenario, component and time window;
- a provenance record: netlist/checksums, waveforms and scope-map identity, libraries and PVT (process-voltage-temperature), SDC (Synopsys Design Constraints), power-intent revision, extraction data, mode, tools/versions and commands;
- a coverage report with unmapped, inferred/default, constant and black-box objects distinguished;
- the workload completion/correctness evidence, cycle count and non-power performance metrics;
- a root-cause list linking report rows to RTL, cells, macro calls, clocks, activity and physical context, plus an uncertainty and exclusions ledger.

A scenario that fails workload correctness, annotation or library requirements is **invalid**, not low power. It cannot be averaged with valid rows or silently replaced by zero. Missing macro power, for example, is an unresolved estimate and not a zero-energy SRAM.

## 2. Build a workload portfolio, not a "power benchmark"

The test portfolio should be built from product operating modes and hypotheses about structures. It needs both usage-weighted typical workloads and electrical stress cases. A functional test suite was designed primarily to find logic bugs; a power suite deliberately controls activity, duration, residency, concurrency, and mapping. Passing thousands of functional tests does not imply that the concurrent hot operating point was ever exercised.

### 2.1 From product use to electrical scenarios

Suppose an accelerator spends 20% of time actively computing, 40% waiting for data, 30% clock-gated, and 10% power-gated in an example deployment. With modeled powers 20, 8, 2 and 0.2 W respectively,

$$
\bar P=0.2(20)+0.4(8)+0.3(2)+0.1(0.2)=7.82\ {\rm W}.
$$

This weighting is meaningful only if the residency fractions refer to the same deployment and rail boundary, modes are mutually exclusive, and transition energy is either included in them or added separately. If waking costs 50 μJ above those mode energies and occurs 2,000 times/s, add 0.1 W. Recompute residency after an optimization that changes runtime; holding the old fractions fixed may misestimate energy. Neither 7.82 W nor the 20 W compute average bounds the highest package current or dynamic voltage drop.

| Scenario family | Representative cases | Record/justify |
|---|---|---|
| Active functional | CPU integer/branch/memory/mixed kernels; GPU shader with register bandwidth and divergence; NPU GEMM, low-utilization layers, vector operations | IPC/throughput, working set, precision, actual operations and byte traffic |
| Data-path stress | high Hamming-distance operands; zero or repeated operands; dense/sparse; varying operand width | Distinguish useful math from internal transitions |
| Memory & interconnect | cache hit/miss, streaming, random accesses, writeback, conflict/retry, DRAM refresh/PHY traffic, multicore contention | accepted transactions, beats/bytes, timing, burst length, read/write ratio |
| Idle & sleep | clock-gate entry, active idle, retention, deep off, wake | idle durations, powered domains, AON (always-on) logic, transition energy and time |
| Concurrent stress | multiple clusters using shared PDN, simultaneous clock release, CPU plus accelerators and I/O | co-incident current demand, causal constraint on concurrency |
| Software/system | application sessions, firmware/OS boot, interrupts, background activity, management modes | region boundaries, software revision and realistic scheduling |
| Manufacturing test | scan shift, scan capture (at-speed), memory BIST (built-in self-test), I/O stress if required | clocks, scan patterns and test-mode domain sequencing |
| Multi-OPP | selected voltage/frequency operating performance points (OPPs), mode transitions, throttling, AVFS | legal states, dwell, policy, voltage/frequency timing |

Representative typical weights may come from product trace data or a versioned workload expectation. They must not be invented and called production measurements. For a new SoC (system on chip) with no silicon data yet, keep the weights labeled as design assumptions and test the conclusion over alternatives.

### 2.2 Microbenchmarks isolate mechanisms; applications challenge the isolation

Build paired kernels that change a particular event while matching other events as much as possible:

- Run a register-only arithmetic loop and a same-throughput loop with data values chosen to produce a different operand Hamming distance. Compare clock cycles and arithmetic accepts, then the data-path internal and net-switching reports.
- Hold the arithmetic program and cache warm-up constant; change the working set or memory backpressure. Compare accepted requests, responses, replays and array enables, and observe which hierarchy now consumes power.
- Keep input data and total operations fixed while altering overlap across engines. This tests queue occupancy, time-to-completion, clocks, and burst current without confusing extra work with a changed schedule.

The C-model (architectural timing model) and RTL (register-transfer level) versions should use the same workload binary or algorithm, static configuration, initial state and committed ROI. Still, a completed load is not the same event as an accepted transaction, retry, merged miss, L1 array enable or data-bus toggle. Match definitions and the dynamic event traces before judging power coefficients. If the memory simulator feeds completions at different times, it changes clock cycles, stall behavior and sharing; the event counts can be wrong even when total instruction count is correct. Use deterministic response experiments before variable-latency memory tests to isolate this source of disagreement.

For a short benchmark, one reset, compulsory miss, pipeline refill or checkpoint-restore transient may dominate the power window. Test repeated warm kernels against an explicitly cold start case. Averages from a repeated test should not include extra synthetic loop-control overhead unless that overhead is part of the modeled system. Reserve workload families, input values and operating points as holdout evidence. Do not fit a power model, select the best tuning, and report its validation accuracy on the same traces.

### 2.3 Coverage is a set of events and states, not percentage of binaries run

Define bins for combinations that matter: domain state × clock mode × workload family × read/write/queue occupancy × concurrent-active units. For example, record that every accelerator tile reaches compute, backpressure, idle, and wake states; every SRAM bank sees read, write, standby, and legal sleep transitions; and combinations of simultaneous engines which share a supply were explored. Document missing bins and whether they are structurally impossible or merely not exercised.

For each stress scenario, specify whether it is **reachable under the product's real firmware/hardware policies**. A directed vector that toggles I/O pins contrary to a mutually exclusive protocol can be useful as a structural experiment but not as evidence for reachable application peak. Conversely, a real software trace can miss a rare legal stress state. Use both, clearly distinguished.

## 3. Generate activity at the cheapest sufficient fidelity

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":32,"padding":8,"wrappingWidth":135,"diagramPadding":12}}}%%
flowchart TD
    C["Executable, testbench, init + ROI markers"] --> A["C-model / transaction model"]
    C --> R["RTL simulation (functional time)"]
    C --> E["Hardware emulation (long software phases)"]
    R --> G["Gate-level zero delay (mapped topology)"]
    E --> G
    G --> T["Gate-level timing simulation or delay-based reconstruction"]
    A --> P["Event-count energy model"]
    R --> S["RTL power, annotated synthesis estimate"]
    E --> S
    G --> S
    T --> Q["Time-resolved cell/net power + current construction"]
    S --> Q
```

These are different options, not one mandatory serial chain. Use a fast level to narrow a workload and a more concrete level to answer the remaining question.

| Platform | What is actually represented | What it is good at | What is not proved |
|---|---|---|---|
| Architectural/transaction simulation | operations, queue/ordering/timing model, event counters | architecture design space and long workload distributions | exact gates, value-dependent activity, mapped clock tree |
| RTL simulation | scheduled RTL events and explicit state | enables, reads/writes, protocol timing, many short kernels | mapped gate count, post-route RC, physical glitches and analog currents |
| Emulation | hardware-accelerated model of design with logical target time | long firmware/OS/software runs, peak-window selection, functional activity | measured ASIC watts from emulator board, analog delay behavior |
| Zero-delay gate-level simulation (GLS) | synthesized/placed netlist topology and logical switching | inserted ICG cells, scan logic, mapped combinational structures | physical arrival-time differences and pulse widths |
| Timing-annotated GLS | netlist with timing models/Standard Delay Format (SDF) delays, simulator event rules | mapped logic plus arrival-time-dependent glitches, selected windows | transistor-current waveforms by itself, continuous waveform/noise/droop coupling |
| Transistor/circuit-level simulation | device model, extracted circuit and applied stimulus | cell, macro or local circuit reference | practical exhaustive full-chip long workloads |

Fast RTL often uses a compiled simulator such as Verilator; checking a passing simulated frame does not imply it has modeled every four-state X or physical glitch of an event/timing simulator. The emulation host's wall-clock sample interval is irrelevant to target power; the mapping from target clock cycles and time stamps is essential. A 1 MHz testbench clock used for emulator transport does not change a characterized 1 GHz target into a 1 MHz chip.

### 3.1 Define time zero, warm-up and measurement once

Use explicit markers such as:

    begin_checkpoint_restore
    end_checkpoint_restore
    end_reset
    warmup_done
    roi_begin(transaction_id = 0)
    roi_end(transaction_id = 1023)
    drain_done
    simulation_complete

A duration is an interval, not merely a number of dumped clock edges. Example: 1 GHz target, active ROI 4,000 cycles = 4 μs; 1,024 tiles committed. If collection includes a 6 μs idle checkpoint period (average 1 W) plus the intended 4 μs segment (20 W), measured average becomes (6 μJ + 80 μJ)/10 μs = 8.6 W rather than 20 W. Reporting 8.6 W as the active power would hide an over-budget block. The average of a deployment containing that idle phase might indeed be 8.6 W; the two claims are different.

Freeze time-related conventions: start/end inclusion (e.g., half-open interval [start,end)), all clock period/phase units, the simulator time resolution and database timescale, conversion to physical seconds, whether dump begins with initial values, and how target cycles are accounted across clock domains. Workload start marker in cycles and trace range in picoseconds should reconcile. If later changing the frequency, distinguish equal-cycle from equal-work and equal-wall-time questions. Do not rescale a trace with DVFS unless its event chronology under the new hardware timing is a justified approximation.

### 3.2 Use a checkpoint/replay schedule to make full-chip analysis feasible

Example practical sequence: run an untimed or faster-timed architectural study to select kernel families; RTL/emulation executes end-to-end correct software and exports lightweight counters/time profiles; choose ordinary windows and high-risk windows; capture timed activity only near those windows with enough pre-roll to initialize important logic and electrical history; where possible re-run a mapped timed simulation around the selected region and compare output events against RTL. Preserve memory state and ongoing requests when crossing replay boundaries. A dump can begin after build-up, but a transient rail simulation starting from an arbitrary steady state may miss droop caused by the build-up.

Choosing only the busiest 100 cycles biases estimates of typical energy. Choosing only average contiguous segments misses short peaks. Keep two analysis tracks: representative windows/residency for product energy, event-driven or stress windows for integrity and electrical limits. If sampling typical windows with unequal sampling probability, the weighting scheme must account for this.

### 3.3 SDF gate simulation: what must actually match

Generate the mapped netlist and timing annotations from compatible revisions. Compile the logical simulation cell definitions, including sequential timing-check models and macro behavioral stubs where appropriate. Verify reset/test-enable/scan-mode values, the annotated instance scope, corner/min-typ-max selection, time resolution, annotation counts and warnings. A netlist optimizer may rename an instance; SDF may silently miss that path. Check annotation coverage and timing-check policy rather than assuming it is correct because simulation exits.

A timing simulation models event delay and pulse filtering according to its library, SDF, and simulator semantics. Disabling timing checks/notifiers can help distinguish an electrical-functional failure from a bad testbench, but the modified run is not certification that the original fails no timing checks. Notifier-generated X avalanches can corrupt power activity. Debug violations under the actual timing signoff assumptions or change the workload/corner to a legal run and document that. Do not hide violations to get a lower power number. Record whether short pulses were suppressed by the model; neither a binary timed waveform nor delay-shifting alone proves the exact analog pulse amplitude and energy.

GLS is expensive. Delay-based reconstruction from RTL or zero-delay mapped data estimates downstream event times using a netlist and propagation delays. It can improve power-window/peak and glitch estimates, avoiding complete SDF simulation on a wide suite, but needs reference validation of representative cones and windows. A real 1 ps pulse may not produce a full swing even when a digital event model assigns two transitions. Conversely, a zero-delay simulation may miss internal combinational glitches entirely. Never subtract two different simulations' total powers and call the entire difference glitch unless clocks, function, loads, time window, library, and modeling methodology are otherwise matched.

## 4. Annotation is a mapping problem before it is a power problem

### 4.1 Choose a representation according to the question

A VCD (Value Change Dump) is a text event trace: variable declarations, hierarchical scopes, initial states and timestamped value changes. FSDB (Fast Signal Database) is a compressed binary waveform representation that can store detailed simulation activity. SHM is another simulator waveform database; TCF is a toggle-count format. In contrast, SAIF (Switching Activity Interchange Format) summarizes activity over a duration: typically state residency and transitions for named objects (precise optional fields and semantics depend on producer and format).

| Need | Suitable input | Lost or approximate information |
|---|---|---|
| Long-window average switching estimate | SAIF; timed vectors reduced to averages | order of transitions, absolute peak chronology, joint pin-state correlations unless separately modeled |
| Per-cycle/time-bin behavior | Event-timestamped VCD/FSDB/SHM | digital values and timing; actual analog voltage/current still modeled |
| Peak current/dynamic droop | Time-resolved modeled current from events, or explicitly defined statistical/target dynamic scenarios | digital simulation is not analog current measurement; statistical correlation/risk assumptions must be disclosed |
| Fast budget before vectors exist | Vectorless input rates, probabilities, clocks, power mode | data/temporal/spatial correlation, legal enable behavior and joint activity not directly known |

Worked toy SAIF fragment (schematic example, not a complete file):

```
(TIMESCALE 1 ns)
(DURATION 100)
(INSTANCE dut
    (NET
        (a (T0 60) (T1 40) (TX 0) (TC 20))
    )
)
```

Here the known-high probability is 0.4, total crossings are 20 over 100 ns, and the signal-transition rate is 200 M transitions/s. If it starts and ends at the same logic value, all transitions are complete 0→1 or 1→0, and there are precisely ten positive transitions; rising rate is 100 M/s. For a fully charged/discharged 10 fF load at 0.8 V, supply energy is about 10 × 10 fF × 0.64 = 64 fJ over 100 ns, or 0.64 μW (capacitive net component only). One rise draws approximately $CV^2$ from an ideal supply; the following fall does not draw another full $CV^2$ from that supply. If a symbol counts *both* edge directions, use half the transition rate for symmetric long-run full swings, not $\alpha C V^2 f$ with an undisclosed convention. Some tools express activity per reference clock cycle or relative to a maximum toggle rate, some in transitions per time. Check the command semantics and units before converting.

For a vector dumped from 0 to 100 ns, example sequence: ten cycles with one pulse (spread activity) vs ten pulses in one short burst (clustered activity) can have identical state-residency totals and transition counts. SAIF cannot tell these histories apart. Even for average energy, a SAIF-driven estimator may approximate simultaneous input states, slew, pulse width, or glitch activity. This is not the same as knowing the exact energy associated with every event.

### 4.2 Hierarchy mapping in a real database

The waveform names come from the simulation elaboration. In RTL the object may be tb.soc.u_gpu.tile[3].u_rf.bank[2].rd_en. The mapped netlist might have top-level scope chip, flattened generate-loop naming tile_3__bank_2_, renamed nets, duplicated flops after physical optimization, merged constants, clock-gating cell instances which did not exist in the RTL, and scan logic not visible as mission-mode RTL. The mapping step must identify a source scope and the correct destination hierarchy, relate RTL and gate pins through the implementation's name map, then distinguish which values are assigned directly and which are propagated through gates. Direct activity dumps and synthesis mapping/propagation are not interchangeable.

A good coverage audit begins with a handful of control checks:

1. List simulation top/testbench scope, design top, and independently enumerate the scope being imported.
2. Choose known toggling clocks and reset levels, one bus, one clock-gate enable and output, one macro clock/enable/address/data port, and a known idle block. Compare mapped waveform rates and the power tool's recognized activity for the selected objects.
3. Separate actual constants from unmatched nets, including inserted isolation and tie cells. Never set unmatched signals to zero globally for convenience.
4. Ensure case/special-mode constraints are consistent with vectors, such as scan_enable=0 for mission analysis, legal reset deassertion for a steady workload, generated-clock ratios, powered-off supplies and legal isolation/retention states. These are not universal defaults for test or wake modes.
5. Treat generated clocks and gated clocks according to tool precedence. A clock object can establish period, waveform and timing, but an unconditional downstream clock activity override can erase clock gating. Ensure gates' input and output event rates make physical sense. Do not prescribe a blanket activity constraint to all clock nets.
6. Check pin-role matching and power rails for black boxes, macros, multirail cells and independently powered IP (intellectual property). A black-box RTL model may faithfully return read data while revealing no internal power activity.

Examples of mapping errors and their signatures:

| Symptom | Plausible reason | Decisive next observation |
|---|---|---|
| All values look vectorless | Wrong top scope, stale map or unread trace | Reject run; count matched objects and inspect single known toggler |
| Root clock power plausible, local gated tree too high | Incorrect generated-clock activity or propagated override | Compare local ICG output edges and assigned activity during idle |
| Power drops drastically after flattening | Optimizer renaming/merging net names or missing new cells | Compare per-group direct/inferred activity; rerun with revision-matched map |
| Infinite/huge apparent reset power | Trace includes initialization, unit mismatch or unknown-state transition policy | Inspect window, X duration, actual reset pin activity |
| One block near zero despite heavy memory traffic | SRAM/PHY black-box power model missing or macro enable unmapped | Cross-check accepts, supply/library linkage and macro contribution |
| A million toggling nets, yet low clock power | CTS (clock tree synthesis) not reflected or generated clocks unresolved | Inventory clock buffers, net loads and clock cell pins |

**Coverage has several denominators.** Direct mapping coverage over all eligible pins could be

$$
C_{\rm pin}=\frac{N_{\rm directly\ annotated}}{N_{\rm eligible}}.
$$

Report also known constants, propagated, constrained, unassigned, and unsupported objects. A net-count or pin-count percentage must define its population (power/ground nets, filler, analog black boxes, tied pins, optimized-away names may have different eligibility). A constant need not have direct timed-vector activity to be valid; an unsupported black box is not valid merely because all of its pins were mapped.

For net capacitive risk, a supplementary screening metric is

$$
C_{\rm cap}=\frac{\sum_{i\in\mathrm{audited}} C_i}{\sum_{i\in\mathrm{relevant}} C_i}.
$$

Use this cautiously: both direct and correctly inferred activity can be legitimate; heavy toggle rates, voltage rails, internal cells, memory macros and clocks also matter. A useful audit stratifies by rail and hierarchy, tracks high-energy candidates, and reruns with justified low/high plausible activity assumptions on unresolved groups. Do not claim it is a universal signoff threshold. Example: 9,900 of 10,000 nets annotated, yet the missing 100 represent 60 pF of 100 pF total effective capacitance. Coverage by net count is 99%; only 40% of capacitance is directly mapped. If those missing nets are a clock subtree or memory bus, even the capacitance-weighted number understates the unknown internal activity. Acceptance is a reviewed per-design risk/coverage policy, with no generic 80% pass mark.

### 4.3 Handle X, Z and dump gaps explicitly

For a signal that is X (unknown logic state) for 80% of a powered active ROI, a 0/1 toggle rate calculated from the remaining 20% is not a trustworthy full-window estimate. Power-aware simulation intentionally corrupts unpowered logic, however, and isolation is expected to protect live receivers. Therefore distinguish X on an intentionally unpowered internal signal (off-state supply modeled) from X on a clock, reset, enable or active boundary. Record X-residency and unsupported domains, and apply model-specific rules consistently. Z (high impedance) also does not specify actual physical node voltage or supply current.

An interrupted dump or missing region can look like "no transition." It must not be treated as powered, constant logic without proof. Validate time coverage separately. When extracting a VCD sub-window, carry initial values at the window start, preserve hierarchy and time units, and verify counters near boundaries. A file cropped without initial state can produce spurious transitions or incorrect static probability.

In multi-voltage mode the same logic activity is compatible with different cell powers. Apply one voltage state per rail or a time-dependent operating-state record according to the method. A vector crossing power OFF and ON should not be fed to one fixed-ON leakage library and called total state energy. Separate stable windows, characterize or model transition signals/current, and integrate on the same time basis. The UPF (Unified Power Format) description constrains legal supplies, isolation and retention; it is not itself a workload or electrical current model.

## 5. Build and run the analysis database

There are two pieces of input data that users of timing tools often confuse: SPEF (Standard Parasitic Exchange Format) describes extracted signal interconnect parasitics for loading and timing; SDF describes instance and interconnect delay annotations used in delay-aware simulation/timing. SDF is **not** a substitute for the RC capacitance needed for net-switching power. The PDN (power delivery network) extraction and package impedance models are also distinct from the signal SPEF; they solve where the current goes and what voltage arrives. Do not assume reading SPEF made the supply network electrical.

### 5.1 File inventory and invariants

| Artifact | Required fields / responsibility | Validation |
|---|---|---|
| RTL or structural Verilog, stage & revision | hierarchy, standard/macro cell references, PG (power/ground) connection representation | link errors, unknown cells, required macro models |
| Liberty .lib / compiled .db | operating conditions, internal power, leakage, timing, load/slew, supply mapping and macro power parameters | voltage, PVT and model completeness (some timing libraries omit power) |
| SDC | real input/generated clocks, timing mode, input slews, external loads, case settings | unconstrained clocks, period/load units, clock gate behavior |
| UPF / power-state setup or equivalent | domains, supply rails, legal active/sleep state | consistency between selected voltage states, waveform and library |
| SPEF or stage-appropriate wire estimates | signal parasitics, RC corner, scope | successful parasitic annotation and unresolved/unmatched nets/scope |
| SDF (timed GLS path) | delay corner, instance/interconnect delays | simulation annotation and event/timing policy |
| workload vectors | file and scope, target time range, design/map provenance, workload markers | activity assignment, X and duration audit |
| hard IP power models | operation/mode/port-specific power or energy, rails and boundary | no missing or doubly counted macro energy |
| coordinates and PG extraction (IR handoff) | placement, grid, PG pin/current mapping, voltage sources, package | electrical connectivity and mapping checks |

In a pre-CTS power run, clock wiring/buffers may only be estimated. In a post-CTS run, mapped clock-tree capacitance and cell power should be included as the modeled die boundary requires. If a separate budget includes those same cells, do not add it again. Likewise, a gate-level-power tool can charge a memory macro’s pin load and separately evaluate the macro's internal characterization, but if the macro owner provides total power including external load switching, reconcile convention before combining reports. Cell-internal and net-switching energy must meet an agreed characterization convention.

### 5.2 PrimeTime PX / PrimePower (commercial, release-aware recipe)

PrimeTime is a static timing analysis platform. Legacy project flows may refer to a PrimeTime PX (PTPX) license/command family; current Synopsys descriptions use PrimePower for the integrated power analysis product family. Their precise invocation, license options and command forms are release dependent; use the methodology script from the project and the installed help/manual, not a guessed blog recipe. Synopsys publicly documents physically aware RTL estimation, gate-level power reporting, average and peak power, glitch-related methods, multi-voltage reporting, and delay shifting. [PrimePower product description and capabilities](https://www.synopsys.com/implementation-and-signoff/signoff/primepower.html); [PrimePower Foundation training topics](https://training.synopsys.com/learn/course/external/view/elearning/25/PrimePowerFoundation).

The following is **pseudocode, not vendor Tcl syntax**; each operation names a concrete stage gate and report deliverable. These are analysis concepts, not a claim that the following function names are commands in any release.

```
session = new_power_analysis_session(tool_version, licensed_features)
session.load_libraries(cell_libraries, macro_libraries, corner)
session.read_design(netlist, top)
session.link_and_assert_no_unsupported_required_cells()
session.load_constraints(sdc, mode)
session.bind_supply_states(power_intent, explicit_rail_voltages, mode)
session.read_signal_parasitics(spef, matching_rc_corner)
session.report_design_clocks_and_parasitic_coverage()
session.report_timing_and_load_slew_ranges()
session.assert_design_and_view_ready()

session.clear_previous_activity()
session.set_activity_mode(average_or_time_resolved)
session.import_activity(vectors, simulation_scope, roi_time)
session.apply_legal_constants_and_approved_defaults()
session.report_activity_sources_by_group()
session.assert_activity_gate_passed()
session.report_power_hierarchy_rail_component()
session.report_power_windows_and_clock_glitch_breakdown_if_supported()
session.export_required_current_and_power_data_for_rail_solver()
session.freeze_logs_manifest_and_report_units()
```

The distinction between the analyses is not cosmetic:

- Averaged or time-collapsed calculation estimates power from event rates, state probabilities, output loading and timing/arc models over a specified duration. A static/vectorless estimate can be useful before the application exists; it is a modeled scenario, not measured activity, nor always an upper bound.
- Time-resolved power constructs a chronology from vectors and an event/arrival/power model. Report bin width, window selection, handling of glitches, current model, delay-shift or GLS basis. Peak results need not equal the mean from another run with a different model or coverage.
- RTL power is predictive: the engine's mapping/physical estimates provide cell and capacitance information that RTL alone lacks, which makes it very useful for comparing changes early but not a substitute for the final design's extracted database. Evaluate it by consistency across cut points and against a stronger reference on matched workloads.

A real flow should stop if the netlist cannot link, activity import fails, or a corner/rail is unsupported. Coverage and report parsing should not continue with default values and claim success. Save the echoed commands/configuration and warnings; rerunning the power engine under a corrected scope is cheaper than modifying RTL to close a bogus budget.

### 5.3 Voltus/Innovus-class flow: same energy contract, extra spatial handoff

Cadence documents Voltus as a platform for digital-chip power and power integrity, including EM/IR (electromigration/IR drop), and vector profiling using timestamped simulation or emulation activity. It supports both vector-oriented and vectorless methods. [Voltus solution overview](https://www.cadence.com/en_US/home/tools/digital-design-and-signoff/silicon-signoff/voltus-ic-power-integrity-solution.html); [Voltus vector profiling methodology](https://community.cadence.com/cadence_blogs_8/b/di/posts/simplifying-power-signoff-for-hpc-systems-how-to-quickly-find-functional-power-vectors-that-matter); [Voltus region-targeted vectorless dynamic analysis](https://community.cadence.com/cadence_blogs_8/b/di/posts/voltus-voice-how-to-step-up-your-game-with-target-power-vectorless-analysis).

An illustrative flow, again **pseudocode**:

```
load physical design snapshot and libraries, with PG mapping
select mode, electrical corner, supplies, extraction and switch state
check instance coverage, legal clocks, signal and PG connectivity
profile long traces into candidate mission and stress windows
read activity for selected windows, with mapping and coverage checks
estimate cell and macro power / current grouped by rail and position
emit power summaries, time waveforms and spatial maps
connect with the qualified PDN extractor/source/package models
solve static or dynamic electrical scenarios and EM checks as required
report voltage/current violations and pass maps/waveforms to timing
```

For an early estimate the grid can be provisional; for final EM/IR signoff the solver needs the qualified realized grid geometry, pin access, source/bump representation, PVT-aware resistance and current assumptions. If using PrimePower as one stage and a different vendor's rail solver as the next, check their handoff's current-waveform units, instance and pin mapping, nominal rails/temperatures, spatial origin and time alignment. Tool A reporting 10 W does not tell tool B exactly where or when 12.5 A at 0.8 V should be injected. Two 5 W blocks active at different times can have the same total energy as two simultaneously active blocks yet produce different droop.

Documented vector profiling methods rank candidate windows by activity, modeled power and changes in them; this makes a detailed follow-up run much smaller. The screening metric is not the final voltage criterion, because PDN impedance is location and time dependent. Keep separate candidates by local region as well as package, and follow high $dI/dt$ (current slew) and recurring patterns. A 100 ns moving average may miss a high-frequency local transient. A target/constraint-guided vectorless dynamic run can stress under-covered conditions, but its statistical assumptions and legality model differ from observed logic vectors. That is complementary evidence, not a claim of exact event chronology.

## 6. Read reports as energy accounting

### 6.1 Non-overlapping partitions and supply boundaries

At a chosen die-load boundary, in interval $[t_0,t_1)$ and with consistent rail and operating-state assumptions:

$$
E_{\rm load}=\sum_i E_{{\rm internal},i}+
\sum_j E_{{\rm switching},j}+\sum_i E_{{\rm leakage},i}
+E_{\rm separately\ modeled,\ not\ yet\ counted},\qquad
\bar P=E_{\rm load}/(t_1-t_0).
$$

Cell internal power represents characterized internal activity, including internal node charging and short-circuit energy according to the library convention; do not necessarily add another short-circuit term. Net switching includes the externally driven load according to the analysis convention. Leakage depends on state, voltage, temperature and process. Unmodeled analog macro or PHY energy may be a separate term only when absent from the prior partition and within the chosen boundary; a library-modeled macro is already part of those sums.

"Clock vs sequential vs combinational vs memory" is normally a structural classification, while "internal vs switching vs leakage" is component classification. Tools can attribute cells and their wires differently. Use a disjoint grouping when reconciling totals: assign each boundary net once. Clock-tree buffers and nets are not all clock-induced energy; clock transitions induce internal sequential and clocked-macro energy also. For example, an illustrative report for an active 1 μs ROI:

| Assigned structural group | Internal (mW) | Net switching (mW) | Leakage (mW) | Total (mW) |
|---|---:|---:|---:|---:|
| Clock distribution cells/nets | 20 | 40 | 4 | 64 |
| Sequential logic | 50 | 10 | 8 | 68 |
| Combinational logic | 35 | 45 | 12 | 92 |
| Memory macros (including attributable pins) | 58 | 12 | 16 | 86 |
| **Total** | **163** | **107** | **40** | **310** |

Energy is 310 nJ, not 310 μJ: $310\,\mathrm{mW}\times1\,\mathrm{\mu s}=310\,\mathrm{nJ}$. Distribution's share is 64/310=20.6%; a clock-related report that also includes sequential cell internal energy can report a larger share, but it is an overlapping view, not another number to add. Likewise, if glitch-related energy is already counted in internal or switching, adding the glitch column to total double-counts it. Some flows estimate additional glitch energy over a base without it; explicitly identify the convention.

In a rail-by-rail report, sum contributions over the same ROI and mode only. For multi-rail cells such as level shifters, use characterized supply attribution; charging their entire power on both rails double counts. A nominal uniform-voltage gate-level power estimate is not a source-side power measurement. Actual grid and source energies satisfy a balance involving cell energy, resistive loss, changes in stored electrical energy in decaps/inductors, and any other components in scope:

$$
E_{\rm source}=\int V_{\rm source} I_{\rm source}\,dt,\qquad
E_{\rm grid\,loss}=\int \sum_e I_e^2 R_e(T)\,dt.
$$

To compare die against package/board instrumentation, account for regulator losses, other dies/DRAM, I/O, separately modeled macros, AON and grid losses only if within the measured scope and not already counted. An approximate regulator model $P_{\rm in}=P_{\rm out}/\eta$ assumes an efficiency for that operating point; efficiency, quiescent draw and transition overhead may vary. This adjustment is not an extra die leakage contribution.

### 6.2 Hierarchy and difference localization

Start from budget overage or revision delta and drill recursively: block → clock/voltage island → circuit type → top cell/net/event contributions. If the report is an inclusive hierarchy, do not sum parents and children. Normalize units. A memory-heavy workload may increase LSU (load/store unit) combinational power because of retries/arbitration, a greater net load, altered counts, new voltage/slew or mismatched annotation. Inspect the underlying cause rather than assume it from the row name:

- event count and distribution (function, data, schedule, enables);
- physical structure (cell replacement, buffering, output load, area);
- characterized energy per event (PVT, input slew, output loading, logic state);
- elapsed time/residency (leakage-on duration, enabled clocks);
- accounting basis (scope, unknown/default activity, missing models, corner, changed method).

An unchanged full-chip total can hide one large regression canceled by another large improvement. A dashboard must expose hierarchy and component deltas alongside totals. Compare absolute watts, relative change (when denominator is nonzero), energy per useful unit and performance. For near-zero idle power use absolute error rather than claiming huge percentage errors on a tiny denominator.

### 6.3 Time bins and peak definitions

Let $E_k$ be energy assigned to bin $k$ of width $h$ seconds. Binned power is $P_k=E_k/h$, and the maximum of an $M$-bin moving mean is

$$
P_{\rm pk}(Mh)=\max_j\frac{\sum_{k=j}^{j+M-1}E_k}{Mh}.
$$

This is not the unfiltered analog instantaneous current peak. State whether energy is concentrated at event times or distributed by a modeled finite current pulse. Coarse bins can preserve the integral and hide minima or maxima. Align ROI, time origin, bin width, clock phase and aggregation conventions between comparisons. Never sum peaks from different timestamps and present them as a realized concurrent peak.

Constructed example, each row is 5 ns, power in mW:

| Bin | Tile A | Tile B | Total |
|---|---:|---:|---:|
| 0 | 100 | 100 | 200 |
| 1 | 500 | 100 | 600 |
| 2 | 100 | 500 | 600 |
| 3 | 100 | 100 | 200 |

Each tile averages 200 mW. Actual simultaneous 5 ns peak is 600 mW, not sum of tile maxima (1 W). Peak 10 ns moving mean is also 600 mW over bins 1 and 2. Over 20 ns total energy is 8 nJ. Move B's burst from bin 2 to bin 1 without changing either tile's energy. Chip bins become 200, 1,000, 200, 200 mW; the 5 ns peak rises to 1 W but mean stays 400 mW and peak 10 ns mean stays 600 mW. Hence scheduling alignment changes peak without changing energy. The stronger 0→1 bin jump may matter to the PDN. Local supply impedance, shared source/return paths, placement, clock-phase and prior transient state decide actual voltage: a 100 ns mean cannot certify a fast droop. Keep candidate windows for local cluster peaks and current slew even when package power is ordinary.

### 6.4 Glitch identification and current handoff

An RTL reconvergent XOR switching 00→11 sees output 0→0 logically. If mapped inputs arrive at 20 ps and 60 ps, an event-delay model can produce a nominal 40 ps output pulse, subject to inertial/transport rules. The physical gate may filter or attenuate the pulse depending on its capacitance, device characteristics, temperature and voltage.

To investigate glitch power: freeze work and ROI; compare RTL and zero-delay mapped events; inspect mapped cone and input arrivals; compare timed GLS or supported delay-based glitch estimate; validate functional outputs and timing checks; localize additional energy to cell-internal or net switching; validate a representative critical cone at stronger fidelity when feasible. Distinguish short pulses from full-swing events. Do not attribute the whole difference between RTL and a completely different post-route report to glitches: loading, clock tree, leakage, and other mapping and activity changes contribute too.

When handing power to a rail solver, current profile construction depends on local power-supply groups, temporal pulse assumptions, voltage and instance/PG-pin mapping. A single 10 W number at 0.8 V corresponds to 12.5 A averaged under a constant-voltage simplification, but it does not specify where that current is injected or which edges coincide. Check power/current units, sample times, voltage state, placement origin, instance and pin identities, pre-roll and PDN initial conditions. Compute model closure on representative current windows: integrated load current×rail voltage should reconcile with the associated load energy within stated differences in method. No assumption that aggregate power or an activity file alone is an IR result.

## 7. ECO closure: comparison with matched work

Consider two alternative implementations of the same correctly completed 1,000 operations:

| Metric over active job including drain | Baseline | A: operand isolation | B: frequency reduction |
|---|---:|---:|---:|
| Runtime | 1.0 μs | 1.0 μs | 1.5 μs |
| Mean clock distribution | 60 mW | 62 mW | 40 mW |
| Mean data logic dynamic | 140 mW | 108 mW | 94 mW |
| Mean memory dynamic | 60 mW | 60 mW | 40 mW |
| Mean leakage, all groups | 40 mW | 41 mW | 40 mW |
| **Mean load power** | **300 mW** | **271 mW** | **214 mW** |
| **Load energy** | **300 nJ** | **271 nJ** | **321 nJ** |
| **Energy/completed operation** | **300 pJ** | **271 pJ** | **321 pJ** |

A removes unused datapath switching but adds overhead in surrounding gates and leakage; its energy saving is 9.67%. B keeps nominal-voltage leakage fixed and takes 50% longer; mean power falls by 28.7% but job energy increases 7%. Lowering frequency does not inherently reduce energy of a fixed full-swing event. A real dynamic voltage/frequency scaling (DVFS) option can reduce voltage too, changing energy per event, leakage and timing. Include transition and post-completion residency energy for a fixed observation window when those affect the product metric.

With a 280 mW active budget and 1.2 μs deadline, A passes both illustrated limits, B misses the deadline. Neither has yet proven timing, power integrity, thermal or other workload acceptance. To close A:

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    A["Paired run: same correct job"] --> F["Workload + coverage pass"]
    F --> C["Hierarchy / component delta"]
    C --> H["Trace the enable and toggles in changed cone"]
    H --> T["Re-map / place / extract as required"]
    T --> V["Timing, DV, equivalence, DFT, CDC"]
    V --> R["Re-profile peaks and rail/thermal windows"]
    R --> B["Budget + performance + signoff release"]
    V -->|fail| H
    R -->|new hotspot| H
```

DV means design verification, DFT design for test, CDC clock-domain crossing. For an RTL isolation change, count accepted operations and actual gate/enable activity at matching interface and mapped cone. Test active, idle, reset, stall, replay, wake and scan override. An operand that looks unused to one consumer may remain architecturally observable elsewhere. Ensure voltage/power states and isolation remain legal; a power-aware change can require a power-aware or sequential equivalence method according to semantics, not merely combinational equivalence checking. Power numbers for a functionally incorrect optimization are invalid.

For a physical ECO (resizing, threshold selection, buffers, placement/routing), Boolean behavior may remain unchanged but timing and per-event energy move. Re-extract affected nets/PDN when necessary; do not re-use obsolete SPEF because the logic function is equivalent. Recheck slack, slew, hold, noise, IR/EM and power modes. A higher-threshold cell can cut leakage but force an upsized upstream gate to recover slew/timing, increasing dynamic energy.

### 7.1 Validate the evidence

Run multiple input/value seeds where appropriate and report variability; a deterministic estimator's output digits are not universal precision. For matching holdout workload $i$, normalized energy error $e_i=(\widehat E_i-E_i^{ref})/E_i^{ref}$ when reference energy is nonzero; retain signed bias, absolute error, worst cases and separate low-power absolute error. State the reference (e.g. RTL predictive model vs gate-level modeled PVT). A PTPX-family report is not silicon ground truth, and averaging relative errors across unrelated workloads can hide the largest energy discrepancy.

To debug C-model versus RTL counter disagreement, use a 2×2 matrix: both under deterministic fixed memory response; both under controlled backpressure/clustered response. Match workload, committed ROI, initialization, scope and time units. Log request identity/accepted timestamp, beats/responses/acceptance, array enable, merge, retry and arbitration counter. If only the backpressured pair diverges, inspect memory timing, queues and replays; if external handshakes match but internal state differs, trace first internal divergence. Same total transaction counts do not prove the same schedule, and same response rules do not prove matched replay. Isolate counter semantics before adjusting energy coefficients; reserve workload families for holdout rather than fitting every short ROI.

## 8. Manufacturing test: power is an independent scenario

Scan shift toggles registers and combinational cones in ways unlike ordinary application data. Even at slower test frequencies, high shift-chain activity may stress sustained supply/temperature. At-speed capture is an independent transient case; launch/capture can cause local droop and a false timing-test failure. Mission mode clock-gate behavior cannot be assumed in scan override mode.

| Case | Main evidence | Alternatives to evaluate |
|---|---|---|
| Shift | average and per-region power, thermal accumulation, shift clocks/activity | reduce frequency, chain partition/stagger, power-aware ATPG fill; quantify test time and detection |
| Capture | short-time regional power/current/voltage with actual launch/capture protocol | pattern constraints, capture scheduling and legal active islands; preserve defect coverage |
| MBIST and other at-speed testing | bank concurrency/current, legal supplies and macro models | memory test scheduling and mode limits; retain coverage |

ATPG means automatic test pattern generation; MBIST is memory built-in self-test. Use the inserted scan netlist, test-specific clocks/constraints, legal power mode, and actual pattern or accepted statistical test stress methodology. Reducing shift clock cannot fix a capture edge if capture timing and state are unchanged. One sharp capture peak is not the entire session's thermal power. Check pattern count/test time, defect coverage and test cost against the qualified test policy. Do not remove required coverage to claim lower watts. The test team owns changes to patterns/constraints; the power team provides evidence of causal hot regions/time windows and review of impacts.

## 9. Deliverable and reproducibility contract

A power dashboard is not the source of truth. Build one versioned run directory per scenario/implementation, with immutable inputs or checksums. A manifest must make it possible for another engineer to reproduce the same report even if the original author leaves. Example schema (illustrative JSON-style YAML, field names not vendor syntax):

```yaml
schema: power_run_v1
design:
  revision: "<commit>"
  stage: post_route
  netlist_sha256: "<digest>"
  instance_map_sha256: "<digest>"
  signal_spef_sha256: "<digest>"
  power_intent_revision: "<digest>"
view:
  process: "<library process>"
  nominal_volts_by_rail: {VDD_CORE: 0.8}
  temperature_c: 85
  rc_corner: "<qualified extraction view>"
  clock_period_ns_by_domain: {core_clk: 1.0}
  mode: mission
workload:
  id: example_tile_kernel
  binary_input_and_firmware_digests: ["<digest>"]
  init_checkpoint: "<digest>"
  requested_work: 1024
  observed_completed_work: 1024
  correctness: PASS
  roi_start_ps: 10000000
  roi_end_ps: 14000000
  target_clock_cycles_in_roi: 4000
activity:
  format: VCD
  file_sha256: "<digest>"
  hierarchy_source: tb/u_soc
  time_unit: ps
  method: mapped_zero_delay
  unknown_state_policy: "<reviewed>"
  mapping_coverage_report: activity_audit.csv
estimation:
  tool_version: "<record from session>"
  library_digests: ["<digest>"]
  analysis: time_resolved_nominal_voltage
  bin_width_ps: 1000
  command_script_digest: "<digest>"
  included_boundary: core_load_rails
  excluded_components: ["HBM", "VRM"]
output:
  energy_unit: nJ
  power_unit: mW
  hierarchy_report: hierarchy.csv
  rail_report: rail.csv
  waveform: energy_bins.csv
  warnings: run.log
  run_status: VALID_OR_EXPLICIT_FAIL
```

An aggregate row can contain scenario ID, design revision, group ID, parent ID, rail, ROI start/end seconds, mode/corner, component power in watts, energy joules, workload units, elapsed cycles for relevant clocks, activity provenance/coverage and status. Keep raw reports, not just spreadsheet summaries. Validate that CSV groups are disjoint before summing. When the time-bin energy report covers the exact same boundary and method, check whether sum of bins equals the average-energy integral within stated rounding or model differences. Fail if a required file is missing, parser finds no expected rows, or unit conversion is ambiguous; do not use a silent default result.

For continuous integration (CI), separate quick checks and representative nightly analysis from heavyweight extraction/timed simulation and signoff tasks:

| Schedule | Representative task | Gate |
|---|---|---|
| per change | smoke workload, reference checksum, essential clock/macro/activity assertions | invalid or correctness failures stop comparisons |
| nightly | representative RTL/gate-level power suite and component delta | absolute/relative budget and diagnostic coverage; investigate regression |
| implementation checkpoint | revised mapping/clock tree/load/RC and timing/power closure | link and view correctness, representative function and power coverage |
| signoff | reviewed portfolio including rare modes, IR/EM, DFT, voltage-aware timing, thermal, accepted exclusions | named owners approve criteria and unresolved risk list |
| next revision / silicon return | matched operating-mode correlation and calibration | quantify changed assumptions, preserve prior baseline |

Automate report parsing, hashes, source map checks, workload markers and failure status; license scheduling, waveform retention and storage should prioritize reusable long-trace checkpoints and selected-window waveforms. Do not overwrite an archived baseline report when redesigning. Maintain a regression history keyed to both design and methodology revision; a new library/extraction setting can legitimately move all historical estimates. Run a matched old/new methodology cross-check to isolate the cause before attributing a discontinuity to hardware.

A real power engineer's daily work is often mundane and critical: check regression triage (bad trace versus design change), reproduce a high-risk delta under a common case, send the RTL/PD/architecture owner a minimal reproducible benchmark and hotspot with the event/energy/capacitance explanation, negotiate an ECO and verify function/timing, update budget and risk tracker, circulate the reviewed report for signoff. A meaningful action item identifies revision, workload, scope and suspected mechanism, evidence, owner, fix and quantitative acceptance criteria, rather than simply "reduce GPU power."

## 10. Hands-on lab without proprietary license: an annotation-controlled comparison

This lab is based on the documented [OpenSTA power and VCD examples](https://openroad.readthedocs.io/en/latest/main/openroad/sta/doc/Examples.html#power-analysis), which are also accessible via the [OpenSTA repository](https://github.com/The-OpenROAD-Project/OpenSTA). The public example uses a Sky130 GCD arithmetic block. It demonstrates average modeled power in a small mapped design with Liberty, constraints, SPEF and activity input; it does not demonstrate qualified advanced-node ASIC signoff, timing-aware glitch or dynamic IR. Use one pinned OpenSTA revision, its matching example files, and its documented simulator/executable invocation. The following is adaptable to that example; actual library filenames, compression support and available reporting options depend on the pinned build. The chapter does not claim these commands were executed in preparing it.

File inventory: a power-containing .lib view, matching GCD gate netlist, constraints (clock and peripheral conditions), matching signal SPEF, gate simulation models/testbench, activity file. Make sure the VCD includes a meaningful steady-state ROI and confirm its design scope. The official example names the iverilog testbench file gcd_tb.v; use its documented invocation and dependencies from the checked-out source. You can also use a compatible already generated VCD to isolate analysis setup. Note that wrappers and scope names in simulations are not the top of the timing design.

First run **A: vectorless**. The following command forms are documented in OpenSTA; use the paths from your checkout.

```tcl
read_liberty sky130hd_tt.lib
read_verilog gcd_sky130hd.v.gz
link_design gcd
read_sdc gcd_sky130hd.sdc
read_spef gcd_sky130hd.spef.gz
report_units
# Values are chosen for the tutorial, not measured chip activity.
set_power_activity -input -activity 0.1
set_power_activity -input_port reset -activity 0
report_power
```

Here the activity command has the tool's own activity convention, not an arbitrary value in Hz. The zero reset activity is appropriate only for a steady-state window with a correctly established deasserted reset. Inspect how clocks and case analysis are represented. The reset direction and constant level must still be the actual legal state.

Run **B: measured digital activity** in a clean session:

```tcl
read_liberty sky130hd_tt.lib
read_verilog gcd_sky130hd.v.gz
link_design gcd
read_sdc gcd_sky130hd.sdc
read_spef gcd_sky130hd.spef.gz
read_vcd -scope gcd_tb/gcd1 gcd_sky130hd.vcd
report_power
```

If you use the official pre-compressed fixture rather than the freshly generated VCD, specify gcd_sky130hd.vcd.gz instead (verify gzip support in the installed build). Follow the pinned release's activity-reporting commands; consult its help and release notes for the available activity annotation report and options. For example, OpenSTA documents report_activity_annotation in its [release notes](https://openroad.readthedocs.io/en/latest/main/openroad/sta/doc/ChangeLog.html). Log the scope, selected file, duration, clock periods, power units, activity assignment and whether internal activity is propagated. Check a real selected net count by an independent waveform viewer or parser. Do not confuse the default-propagated estimate in run A with actual logic events in run B.

What to observe:

1. Compare aggregate and category power for A and B. There need not be a large difference in this small example; the official documentation notes the example's simulation-driven and probabilistic results are close. It is perfectly valid to see a small delta.
2. Deliberately use an incorrect source scope in a separate negative-test directory. The expected observation is missing or drastically different mapping, error or fallback/default behavior depending on tool version. Your acceptance script must reject it regardless of whether the tool still prints a report.
3. Construct two functional input scenarios, such as different GCD operands and input cadence, holding clock, corners and work boundary fixed. Assert expected arithmetic outputs and handshake. Record cycles and output completions; compare energy per completed GCD rather than just average watts because iteration count changes with operands. This exposes how activity and runtime differ.
4. If developing another small design, make a simple register with a valid-qualified datapath and an always-toggling unused adder; compare it against correct operand isolation at identical accepted inputs and outputs. Map both into the same technology with the same optimization assumptions. Confirm equivalence/functional results and inspect whether synthesis removed the unused logic in the baseline, which would invalidate the intended comparison. Compare representative workloads with high/low valid duty, including gate overhead.

Minimum acceptable lab artifacts: tool version and pin, complete commands/logs, Liberty/SDC/netlist/SPEF IDs, trace scope/ROI and clock evidence, A/B category sums in common units, completion evidence, delta explanation, and limitations (no physical current or commercial signoff validation here). Do not report fixture estimates as silicon measurements. This exercise builds the evidence plumbing that can then be connected to qualified commercial power/rail solvers.

A tiny sanity calculator below reproduces the arithmetic of §6.3; it is deliberately not a netlist/VCD power solver. It verifies aggregation rules independently from tool reports.

```python
# Python 3.10+, no packages; values are constructed from the table.
def metrics(a_mw, b_mw, bin_ns, window_bins):
    p = [x + y for x, y in zip(a_mw, b_mw, strict=True)]
    assert 0 < window_bins <= len(p)
    joules = sum(p) * 1e-3 * bin_ns * 1e-9
    mean_w = joules / (len(p) * bin_ns * 1e-9)
    peak_w = max(
        sum(p[j:j+window_bins]) / window_bins
        for j in range(len(p)-window_bins+1)
    ) * 1e-3
    return joules, mean_w, peak_w

a = [100, 500, 100, 100]
b = [100, 100, 500, 100]
aligned = [100, 500, 100, 100]
print(metrics(a, b, 5, 1))       # expected 8e-9 J, 0.4 W, 0.6 W
print(metrics(a, aligned, 5, 1)) # expected 8e-9 J, 0.4 W, 1.0 W
print(metrics(a, aligned, 5, 2)) # expected 8e-9 J, 0.4 W, 0.6 W
```

## 11. Engineering review checklist and worked problems

**Inputs:** correct design generation, libraries including macros, PVT and legal supply state, stage and parasitics, approved clocks/test state, workload init/checksum and committed boundaries, trace contents/time/mapping and coverage.

**Results:** unit/boundary reconciliation, complete hierarchy, rail and component ledger, clock and memory breakdown, power and useful-work energy, expected activity and causal differences, model/uncertainty ledger, worst-window definition and local/global selection, transient current handoff, missing cases listed.

**Closure:** legal performance deadline and quality, full regression after changes with new artifact identity, equivalence, clock/reset/power-domain/DFT effects, physical timing/IR/EM/thermal review, consistent power budget ownership, documented outstanding cases/waivers and approval record.

**Problem 1 — units and reset window.** The power tool reports average 120 mW for the entire 10 μs trace. The first 6 μs was reset/idle at known constant 20 mW, followed by 4 μs completing the job. Assume partitioned energy is consistent. Find the active power. Total energy 1,200 nJ; first phase 120 nJ; active energy 1,080 nJ. Active power 270 mW. If a 200 mW active budget was assumed good based on 120 mW, the mismatch is ROI, not the design. Re-run directly on active ROI and verify the activity state and timescale, rather than relying on algebra if phase assumptions are weak.

**Problem 2 — macro budget.** RTL power report says 2.0 W at a fixed voltage; the macro team supplies 0.8 W of SRAM internal and leakage, no macro pin load, for the identical workload. The report already includes the same 0.8 W as its macro model plus 0.15 W attributable to macro pin-connected net loads. Can you report 2.8 W? No: the internal+leak is already included. If the analyzer instead lacks the macro entirely, determine whether the pin load remains modeled and add only the truly missing 0.8 W. Missing macro power is not automatically a 0.8 W delta if workloads or state differ.

**Problem 3 — benchmark speed.** A completes 100 jobs in 2 ms at 1 W; B completes the same jobs in 1 ms at 1.6 W. Energy is 2 mJ versus 1.6 mJ (20 versus 16 μJ/job), so B lowers active-job energy 20% but raises average power 60%. If both are watched over 2 ms and B idles at 0.6 W for the second ms, B uses 2.2 mJ instead; this is 10% worse than A over the fixed interval. Different product contracts yield different answers. Peak and thermal viability remain separate.

**Problem 4 — equal counters, different peak.** Two simulations each execute 100 accepted memory reads plus 100 writes, same total elapsed time. One issues them in bursts due to interconnect credit depletion, the other spaces events evenly. A constant per-event energy model predicts equal mean under same other events; their local current/droop can differ. Real means may differ too due to stall clock activity, data values, bank interactions, leakage residency and macro behavior. Compare time-resolved request/acceptance and current traces, then align counters and value state; aggregate counters cannot identify the worst $dI/dt$.

**Problem 5 — 100% annotation and no activity.** After a synthesis revision, mapping coverage claims 100%, but a memory stress workload reports almost no SRAM power. First verify coverage denominator and activity provenance (direct, propagated/default, constant, unsupported), clock and mode, ROI and macro power linkage. Confirm nonzero accepted bank operations and directly inspect per-pin enables and actual power model included in the hierarchy. A per-net count cannot validate a missing model or wrong workload. Do not lower the power budget based on the result until the missing energy is resolved.

**Problem 6 — timing passes but peak drop fails.** A design has positive slack at nominal voltage and power budget headroom. A specific wake interval exhibits high local current. Is the timing report enough for release? No. Reconstruct localized transient currents, grid/package RLC and legal wake sequence; evaluate modeled local voltage and feed qualified voltage-aware timing methodology. Verify isolation/state and wake deadline as well as droop. A positive nominal-voltage slack is not a proof at the delivered voltage.

**Interview readiness question:** You inherit a block 20% over its typical dynamic power budget a week before physical design freezes. A strong answer (i) validates workload, coverage, voltage/mode and report boundary; (ii) identifies the component/group delta and exact workload causing it; (iii) separates activity, capacitance, per-event and time/residency effects with a targeted A/B experiment; (iv) proposes a feasible design or physical ECO; (v) measures equal useful work, correctness and timing; (vi) verifies peaks and physical consequences; (vii) leaves a reproducible artifact and states residual risk. Naming a clock-gating technique without evidence is incomplete.

## 12. Research frontier and model limits

Power analysis is increasingly heterogeneous: fast analytic and event models screen large workloads, physically aware RTL tools estimate design changes earlier, and targeted gate- or circuit-level runs improve reference fidelity. Open questions include predicting realistic long software peak windows from sparse measurements, extrapolating proxy models to new design revisions or voltage modes, tracking spatially correlated switching without full traces, and pricing adaptive voltage-dependent timing/current feedback and clock-induced thermal transients. Any claim of a method improving accuracy needs a held-out comparison with matched workload/ROI, model boundary and references, and an uncertainty analysis. A trained counter model that is accurate on the current microbenchmarks and a nominal-voltage static estimate that agrees on average are both compatible with missing a local transient failure.

A reader should leave this chapter able to reconstruct three artifacts from scratch: a scenario/analysis specification with testbench markers and tool input contracts; a validation/report pipeline with trace coverage and non-overlapping energy accounting; and a closure plan linking named owners to fixes, against functional, performance and electrical criteria. [Research-Depth and Evidence Standard](../Research_Depth_and_Evidence_Standard.md) explains the rationale for those deliverables.

## How an analysis tool turns activity into watts

Map each activity name to a design object. Accumulate net charging energy from counted rising events and capacitance. Add internal energy from characterized transitions and integrate state-dependent leakage over time. Divide total energy by the common observation window.

**Try it.** One million rising events on 2 fF at 1 V consume 2 nJ of load energy. Over 10 µs this is 0.2 mW. Compare that contribution separately from internal energy and flag any fallback activity on high-capacitance nets.

## References and public methodology

These primary implementation/documentation sources support the tool capability and command claims. Release-specific proprietary commands are deliberately not extrapolated from them. The illustrative calculations, workload matrices, manifests and diagnostic methods are this chapter's own instructional designs.

- Synopsys, [PrimePower product capabilities](https://www.synopsys.com/implementation-and-signoff/signoff/primepower.html) — RTL and gate-level power, average/time-resolved scenarios, glitch and delay-shifting features.
- Synopsys, [PrimePower Foundation training](https://training.synopsys.com/learn/course/external/view/elearning/25/PrimePowerFoundation) — standard report and vector-analysis topics; not a public complete command manual.
- Cadence, [How to Find Functional Power Vectors that Matter Quickly](https://community.cadence.com/cadence_blogs_8/b/di/posts/simplifying-power-signoff-for-hpc-systems-how-to-quickly-find-functional-power-vectors-that-matter) (2022) — event-based window profiling and peak/change screening.
- Cadence, [Target Power Vectorless Dynamic EMIR Analysis](https://community.cadence.com/cadence_blogs_8/b/di/posts/voltus-voice-how-to-step-up-your-game-with-target-power-vectorless-analysis) — example of guided vectorless dynamic stress analysis, not trace-identical characterization.
- Cadence, [Voltus IC Power Integrity Solution](https://www.cadence.com/en_US/home/tools/digital-design-and-signoff/silicon-signoff/voltus-ic-power-integrity-solution.html) — scope and integration of power/rail analysis.
- OpenROAD authors, [OpenSTA examples: power analysis](https://openroad.readthedocs.io/en/latest/main/openroad/sta/doc/Examples.html#power-analysis) — documented Liberty/netlist/SDC/SPEF plus vectorless/VCD sequences.
- OpenROAD authors, [OpenSTA release notes](https://openroad.readthedocs.io/en/latest/main/openroad/sta/doc/ChangeLog.html) — release-specific activity-reporting capability.
- AMD, [UG907: Specifying Switching Activity for Power Analysis (2024.1)](https://docs.amd.com/r/2024.1-English/ug907-vivado-power-analysis-optimization/Specifying-Switching-Activity-for-Power-Analysis) — SAIF matching and unmatched-net default estimation example in the vendor's FPGA flow; included to illustrate annotation fallback, not as a substitute for ASIC power models.
- [Gate-Level Simulation and Emulation](../03_Frontend_RTL_and_Verification/13_Gate_Level_Sim_and_Emulation.md), [RTL Low Power](09_RTL_Low_Power_Design_and_Coding.md), [Power Integrity Signoff](06_Power_Analysis_and_Signoff.md), and [Power-Aware Verification](10_Power_Aware_Verification_and_UPF_Checking.md) — adjacent notebook mechanisms and verification responsibilities.

---

## Design check

The measurement lacks a direct trace for that net. Check name mapping and fallback assumptions, prioritizing large capacitances and active clocks.

[Power and Low-Power folder index](00_Index.md) · [Root Index](../Index.md)
