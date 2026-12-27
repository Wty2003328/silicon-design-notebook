# Post-Silicon Power Characterization and Correlation — The Measurement That Closes the Loop

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Power](00_Index.md) · [Glossary](../reference/Glossary.md)

**A meter reads 10% above the model. Which correction comes before refitting coefficients?**

> **Prerequisites** · [Power Fundamentals](01_Power_Fundamentals.md); [Block Activity and Power](02_Block_Activity_and_Power.md); [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md); [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md); [Tape-out and Post-Silicon Bring-up](../07_Manufacturing_and_Bringup/03_Tapeout_and_Post_Silicon_Bringup.md).
> **Adjacent pages:** [Architectural and RTL Power Modeling](12_Architectural_and_RTL_Power_Modeling.md); [Cell, Macro and IP Power Characterization](13_Cell_Macro_and_IP_Power_Characterization.md); [Pre-Silicon Power Analysis Workflow](14_Pre_Silicon_Power_Analysis_Workflow.md); [PDN Static and Dynamic IR Drop Analysis](15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md); [EM, Electrothermal and Reliability Signoff](16_EM_Electrothermal_and_Reliability_Signoff.md).
> **Scope:** Measuring and explaining real silicon, not setting unofficial voltage limits on a retail CPU/GPU. All numerical worked examples below are illustrative calculations unless explicitly attributed to a publication. A product's operating limits, laboratory safety procedure, debug authorization, instrument rating and qualification plan take priority over any illustrative value.

---

## 0. The design problem

At tape-out, computer-aided design (CAD) predicts watts, amperes, temperature, voltage and timing margin. At bring-up, we finally have a physical chip on a board and can measure what it actually does. The gap between a pre-silicon power model and an ammeter is not automatically a model error. The tools may be answering **different questions**, over different boundaries, temperatures and workloads. Silicon also includes effects the abstraction omits, while the measurement apparatus can distort the very thing it measures.

A chip power engineer owns a chain of reasoning, not just a spreadsheet:

```mermaid
flowchart TD
    A["Design release: netlist, libraries, models, mode and OPP contract"] --> B["Reproduce workload and silicon configuration"]
    B --> C["Synchronize counters, results, V/T/f, and rail measurements"]
    C --> D["Normalize boundaries, calibrate sensors, quantify uncertainty"]
    D --> E["Compare like with like: energy, current, timing, waveform"]
    E --> F{"Residual explained?"}
    F -->|No| G["Isolate variables; reconcile activity and hardware"]
    G --> B
    F -->|Yes| H["Validate correction on held-out workloads, dies, corners"]
    H --> I["Publish capability, guardband, calibrated model, evidence"]
    H -->|Failure| G
    I --> J["Architecture, RTL, physical, firmware and next silicon"]
```

Post-silicon power engineering has four distinct obligations:

1. **Characterize** the part: active/idle/sleep power, operating points, power-state transitions, burst/thermal behavior and voltage/frequency capability.
2. **Correlate** measurements with pre-silicon predictions and with on-die power proxies. Quantify where the models work and where they cannot be trusted.
3. **Qualify** proposed voltage/frequency (V/f), thermal, current and power limits with validation and reliability owners; make field operation safe in the presence of process variation, aging, sensor error and workload change.
4. **Return measurements to the design team.** Give architects the estimated energy per event and the remaining model error. Give RTL engineers the measured time spent in each clock or memory state. Give physical designers the location and timing of voltage dips that coincide with failures.

The same person may own several stages at a small company; a large company may separate power methodology, architecture, verification, implementation and silicon bring-up. The interface is the important part. A pre-silicon engineer who never set up a shunt still needs to know what a shunt's data can and cannot validate.

## 1. First define what is being measured

### 1.1 The measurement boundary is part of every number

"Chip power: 250 W" says almost nothing unless we identify who crosses that 250 W boundary. A chip may have multiple dies, static random-access memory (SRAM), high-bandwidth memory (HBM), input/output (I/O) physical-layer interfaces (PHYs), always-on islands, analog oscillators and internal regulators. A server adds fans, host cores, network interface controllers (NICs), external memory and power supply losses. Start with a rail map and a schematic, not an assumed subtraction.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":32,"padding":8,"wrappingWidth":135,"diagramPadding":12}}}%%
flowchart TD
    AC["AC wall inlet"] --> PSU["AC/DC supply"]
    PSU --> B["Board DC inlet"]
    B --> VR1["Core VRM"]
    B --> VR2["Memory / I/O VRM"]
    B --> X["Fans, board controller, other loads"]
    VR1 --> P1["Core package pins"]
    VR2 --> P2["Memory / IO package pins"]
    P1 --> GRID["Package + die VDD/VSS path"]
    GRID --> L["Logic and local memories"]
    P2 --> M["HBM/PHY/analog/macros"]
    P1 -. "rail sense point" .-> S["Instrument or regulator telemetry"]
    L -. "performance counters and local sensors" .-> T["On-die telemetry"]
```

The diagram marks measurement boundaries. A **voltage regulator module (VRM)** converts the board supply to the required rail voltage. Its feedback circuit compares the sensed voltage with a target and adjusts the converter drive. During a load step, the rail voltage can dip before the regulator responds. Choose the measurement point according to the losses and loads you want to include.

| Measurand | Typical source | Includes / excludes |
|---|---|---|
| Whole system AC energy | Synchronized calibrated mains power analyzer | power supply unit (PSU) losses, board, DRAM, storage, NIC, cooling powered through that analyzer |
| Board DC input energy | DC power analyzer or per-input shunts | On-board regulator losses and all supplied loads, not upstream PSU |
| Converter output energy | Rail monitor / calibrated shunt / supply telemetry | Consumers on this output and downstream losses; excludes upstream converter losses |
| Package-pin energy | Instrumented supply to package, topology-specific de-embedding | Supply pins within that boundary, not individual blocks |
| Die effective cell supply power | Derived from distributed on-die currents and local rails | Receiver cells/macros; ordinarily not directly available as a lab sum |
| Estimated block or domain energy | Activity-to-energy proxy, model, or isolated differential experiment | A model or incremental estimate, not a direct current measurement unless a genuinely dedicated measured rail exists |

A software metric may cover board, package, subdomain, or estimated watts depending on the device. Do not add a parent counter to its child domains. Do not count a voltage regulator's upstream input and downstream output in the same total. Verify both the meaning of the software interface and the physical route of the power.

The rigorous expression for energy into boundary $B$ over $[t_0,t_1]$ is

$$
E_B = \sum_{r \in \partial B}\int_{t_0}^{t_1} v_r(t)i_r(t)\,dt,\qquad
\overline P_B = \frac{E_B}{t_1-t_0}.
$$

Each rail r has its own **differential** voltage between its supply and return, and current is positive entering the boundary. Keep sign for any returning energy. For a fixed control volume, energy conservation gives

$$
E_{\rm in}=E_{\rm load}+E_{\rm delivery\ losses}+\Delta E_{\rm stored}.
$$

At settled DC, the storage term vanishes and resistive distribution loss is $\sum_k I_k^2R_k$. During transients, capacitors and inductors exchange energy; a short voltage-regulator output observation may not equal instantaneous die power even without loss. A workload ROI (region of interest) ending at a different charge state than it begins can bias an apparently exact energy measurement. For apples-to-apples comparison, define an equivalent state at both endpoints, include recharge/transition energy, or state the chosen boundary and missing storage term. Chapter 15 owns the distributed electrical model; here that model is how we connect measurement points.

### 1.2 Regulator loss: the common 10–20 W residual that is not necessarily a chip bug

Efficiency is a function, not a universal scalar:

$$
\eta(V_{\rm in},V_{\rm out},I,T,\text{mode})=\frac{P_{\rm out}}{P_{\rm in}},
\qquad P_{\rm in}=\frac{P_{\rm out}}{\eta}.
$$

A regulator's switching loss, conduction loss, controller quiescent current, phase shedding and pulse skipping all change with load. Low-load efficiency can differ radically from peak-load efficiency. A ratio of $\overline{P_{\rm out}}/\overline{P_{\rm in}}$ for an entire run is fine as its measured aggregate efficiency; averaging instantaneous efficiencies and using that average to divide energy generally is not.

**Worked budget — synthetic steady-state example.** Suppose a signoff report predicts 180 W core logic, 24 W memory/I/O, and 3 W always-on circuitry, all at the load rails. The respective converter efficiencies at the test load are 90%, 85%, 75%. Unrelated board loads consume 8 W directly from the DC input.

| Output | Rail output (W) | Converter DC input (W) |
|---|---:|---:|
| Core | 180 | 200.00 |
| Memory/I/O | 24 | 28.24 |
| Always-on | 3 | 4.00 |
| Other board loads | not modeled | 8.00 |
| Total | 207 modeled | 240.24 |

If the board meter reads 241 W, the unexplained input difference is about 0.76 W. Compare it with meter and converter-model uncertainty before changing logic energy coefficients. At 85% efficiency the same 180 W core needs 211.76 W from its converter input. Measure input and output simultaneously at the actual load to distinguish conversion loss from a core regression.

**Do not** claim the individual component predictions have been verified just because their translated total agrees. Two errors can cancel. Regress partial rail output, gated-domain deltas and selected microbenchmarks before declaring component agreement.

### 1.3 Chip power, current, heat, and capacity are different metrics

- Power (W): energy per wall-clock second, with averaging window specified.
- Energy (J): integral over the defined workload, state transition or duty cycle.
- Current (A): sizes delivery hardware and identifies stress; $P/V$ is reasonable only for a specified rail and measurement boundary.
- Junction temperature (°C or K): response to power distribution through the cooling stack, not a direct wattmeter.
- Thermal design power (TDP), rated board power, current limits, provisioned capacity: specifications/constraints, not evidence that a particular workload drew that power.
- Peak over a specified aperture: maximum window-averaged signal for that aperture. It changes with aperture, filter, sampling and bandwidth. A DC meter cannot establish a die-local nanosecond current maximum.

Application-level auditing needs the same quality/performance contract as architecture DSE. An inference benchmark at lower power but lower accuracy, different token length or worse latency is not a matched comparison. [MLCommons' inference power measurement rules](https://github.com/mlcommons/inference_policies/blob/master/power_measurement.adoc) provide a real example of specifying a system boundary and synchronized workload and power measurement; product-level rail correlation has a different boundary and must not be described as an official MLPerf result.

## 2. Build a measurement chain that does not change the answer

### 2.1 Choose the topology before the instrument

For steady-state or slowly changing rail current, a calibrated low-resistance shunt is conceptually simple. In its DC range,

$$
v_s=iR_s,\quad i=\frac{v_s}{R_s},\quad P_{\rm shunt}=i^2R_s.
$$

A **Kelvin connection** uses separate low-current sense leads connected directly to the shunt's sense terminals, rather than sensing from the high-current traces. A two-wire reading includes unknown solder/trace resistance in the indicated voltage. The board layout must preserve the calibrated current path; see [TI SBOA170 application brief](https://www.ti.com/document-viewer/lit/html/SBOA170D/GUID-01B2A6A1-CDA7-40C6-9E82-806F76775E36).

![A meter senses the voltage across a series shunt](../figures/circuits/shunt.png)

The lower branch models differential sensing with negligible input current. For transient work the shunt also has inductance and frequency-dependent resistance; a voltage spike across it is not necessarily $iR_s$.

**Sizing example.** A 0.8 V rail supplies 80 A. A 0.25 mΩ shunt produces 20 mV, dissipates 1.6 W and inserts 20 mV (2.5% of the rail voltage, before trace and package losses). A 0.05 mΩ shunt drops 4 mV and dissipates 0.32 W but yields only 50 µV at 1 A of idle current. A 10 µV input-referred residual offset is 0.2 A of apparent current on this shunt. The measurement may be useful at active load and useless for idle. Pick independent, approved measurement ranges, zero and calibrate them, and check full-scale common-mode, amplifier saturation, transient response, instrument thermal limits and delivered voltage before testing. On a low-voltage high-current rail, adding a shunt can destabilize or otherwise alter delivery and timing. Use an existing validated sense path or other calibrated transducer rather than attacking a board with arbitrary resistors.

**High side versus low side.** High-side sensing usually avoids inserting burden in the common ground reference, but requires a suitable differential amplifier/ADC common-mode rating. Low-side sensing can move the ground reference and leave alternative return paths unmeasured. Neither topology is universally safe for a multi-rail production platform; the lab and board owners approve connections. A clamp-style current transformer cannot measure DC. Hall or fluxgate-based transducers can cover DC within their specified range and bandwidth. The signal lead and its return enclose a physical loop. Magnetic flux changes through that area can induce a voltage that contaminates the measurement. An AC power analyzer measures input power at the wall, not a per-rail DC current.

### 2.2 What ADC telemetry is actually doing

The signal chain is: differential sensing → amplifier → antialias filter → analog-to-digital converter (ADC) → scaled code → averaging/accumulation → serial bus or acquisition buffer → timestamped records.

A regulator's PMBus (Power Management Bus) interface is a communication protocol ([PMBus published specifications](https://pmbus.org/current-specifications/)), not an accuracy or bandwidth promise. A reading might be measured, estimated, filtered, updated independently of polling, and quantized according to the device's supported data format. Hitting the bus faster does not speed up conversion. Read the exact controller's manual, including supported command semantics, calibration, readback update rate and fault/status behavior. A rail that updates every 1 ms does not produce independent new measurements when read every 10 µs.

A concrete external monitor example: the [TI INA228 datasheet](https://www.ti.com/lit/ds/symlink/ina228.pdf) specifies separate shunt, bus and temperature conversions with programmable timing and averaging, and derives its power and energy values from its measurement sequence. One cannot assume that voltage and current are simultaneously sampled. This is not an oscilloscope on the die.

An oscilloscope with a properly rated differential voltage probe and calibrated current path can capture faster transients, provided probe/loading/de-embedding are characterized. DC-coupled techniques are needed when both baseline and droop magnitude matter. A ground lead or misplaced return path can turn a supply node into a ground short or create ringing; never use a scope connection outside the board/instrument procedure. For nanoscale die-local droop, even a fast board-side capture has a different observation point from the receiver transistor.

### 2.3 Worked sampling failure: power peak is not an intrinsic scalar

Assume a 200 ns pulse every 10 µs, with instantaneous rail power 100 W versus 10 W otherwise. The pulse duty is 0.02 and mean power is

$$
\overline P=100(0.02)+10(0.98)=11.8\ \mathrm W.
$$

A 10 µs boxcar measurement averages all samples over one complete period. It reports 11.8 W and cannot resolve the 100 W peak. A point sampler also at 100 kHz could repeatedly sample the 10 W interval and report 10 W, or sample the pulse and report 100 W. For a peak-power investigation, trigger a sufficiently fast voltage and current capture from the workload marker and verify the instrument response to a pulse of known width. For average power, integrate complete 10 µs periods and compare with the 11.8 W prediction.

In general the instrument observes

$$
x_m[n]=(h*x)(nT_s)+\epsilon_n,
$$

where $h$ is its analog/digital impulse response, $T_s$ the sample interval, $\epsilon_n$ noise and residual errors. Nyquist's criterion applies to a band-limited signal; a narrow pulse is not band-limited. Band-limit before decimation, and report the effective passband, sample aperture, peak definition and whether the transient estimator is capable of resolving that pulse. Observe high-frequency content with the calibrated fast path and lower-frequency energy with the integrator. Neither is a replacement for the other.

Even slow variations require synchronized multiplication:

$$
\overline{VI}=\overline V\,\overline I+\operatorname{cov}(V,I).
$$

Take two equal-duration points, 0.8 V at 20 A and 0.75 V at 80 A. Actual average is $(16+60)/2=38$ W; multiplying the means produces $0.775\times50=38.75$ W. Voltage sag is anticorrelated with current here. If the current channel lags the voltage channel by a sample, the inferred power waveform can shift or invent spikes. Deskew channels with a common test signal; use per-sample synchronized products or a characterized energy accumulator, not separate aggregated readings for strongly changing loads.

### 2.4 Calibration, noise floor and uncertainty ledger

A simple corrected current model is

$$
I=\frac{(v_{\rm ADC}-v_{\rm offset})/G}{R_s(T_s)},
\qquad R_s(T_s)\simeq R_{s,0}[1+\mathrm{TCR}(T_s-T_0)].
$$

Here $G$ is amplifier gain, $T_s$ the shunt temperature in this equation, TCR the resistor's temperature coefficient in inverse kelvin, and $T_0$ the calibration temperature. Use a more complete transfer function if circuit or frequency response requires it. An offset determined at zero current and measured at one temperature is not a magic correction valid at every operating point.

The calibration plan:

1. Verify each current/voltage source, gain and range against an appropriate reference across the intended load/temperature range. Include offset, nonlinear gain, common-mode effects and channel timing.
2. Check known zero/low/high steady loads before and after acquisition. Establish both absolute and relative measurement capabilities.
3. Compare time-integrated energy against a calibrated independent analyzer for a slowly varying load. For a transient channel, use a supported reference pulse and quantify frequency response and time alignment; verify no clipping, aliasing or reconnection artifacts.
4. Log calibration version, uncertainty, reference traceability, date, shunt value/temperature, instrument serial and configuration, firmware, sample clocks and saturation/lost-sample flags alongside the raw acquisition.
5. Repeat experiments to estimate variance; distinguish repeatability from a common systematic offset, which does not vanish by averaging.

For independent standard uncertainties in DC power $P=VI$ we use first-order propagation

$$
u^2(P) \simeq I^2 u^2(V)+V^2u^2(I).
$$

If they are correlated add $2VI\,\operatorname{cov}(V,I)$ for the **measurement errors**; this is separate from the physical time covariance in §2.3. For a longer vector of inputs $x$, use $u^2(y)\simeq J\Sigma J^T$, with sensitivity row $J=\partial y/\partial x$ and measurement covariance matrix $\Sigma$. [NIST Technical Note 1297](https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-appendix-law-propagation-uncertainty) states the law and its assumptions. For strongly nonlinear quantities, uncertain event timing, or ratios with low denominator, model and propagate the distributions directly rather than relying on linearization.

Example: at 0.8 V, 50 A, with independent standard uncertainties 4 mV and 0.5 A, respectively:

$$
P=40\ \mathrm W,\qquad
u(P)\simeq \sqrt{(50\times0.004)^2+(0.8\times0.5)^2}
=0.447\ \mathrm W.
$$

A 0.2 W unexplained discrepancy is smaller than this combined standard uncertainty even before temperature and workload errors. A 2 W discrepancy is not automatically significant until those other errors are investigated. If reporting expanded uncertainty $U=k u$, state the coverage factor and framework; do not universally interpret $k=2$ as exact 95% coverage. Include covariance when reusing the same instruments in paired comparisons: an offset may cancel, but scale error or duration drift may not.

## 3. Characterize silicon under controlled conditions

### 3.1 A measurement record is an experiment, not a screenshot

Every result should carry enough identity to rerun it. A minimal per-run record:

| Category | Required fields |
|---|---|
| Provenance | die/lot identifier (authorized pseudonym if needed), revision, package, board and firmware/BIOS/driver/microcode hashes, software/test binary and inputs, model/netlist revision |
| Electrical configuration | rail map and supply boundary; requested and observed V/f, regulator modes, power limits, clock/PLL configuration; enabled domains, memory frequency, link mode |
| Workload | workload class, seed, warm-up/reset and cache/TLB state, compiler flags, active units/threads, pinned affinity or placement, actual work and output check |
| Thermal | ambient, control-point target, sensor IDs/offsets, reported junction temperatures and time series, cooling mode, stabilization and thermal excursion criteria |
| Acquisition | instrument/range/calibration IDs, timestamp timebase, trigger marker, channel skew, sample aperture and filter, counters units/width/read method, endpoint status |
| Outcome | ROI start/end, wall time, cycles, useful work, average/peak with windows, energy, correct/error/reset/timeout/throttle indications, uncertainty and repeat variability |

Changing the firmware can change the **hardware workload**: clock gating, cache policies, P-states and residency, background work, interrupt load, DMA prefetch, memory training. Pinning the application alone does not make two tests identical. For controlled characterization use approved fixed operating modes while maintaining safety protections. For field energy analysis deliberately leave production policy enabled and observe which states it chooses. Label these as different tests.

### 3.2 Thermal history and leakage are coupled

At a first approximation a one-node thermal model obeys

$$
C_\theta\frac{dT_j}{dt}=P(t)-\frac{T_j-T_a}{R_\theta}.
$$

$C_\theta$ is effective thermal capacitance in J/K, $R_\theta$ thermal resistance in K/W, $T_a$ ambient boundary, $T_j$ effective junction temperature. For step power with fixed parameters, $T_j(t)=T_a+P R_\theta+[T_j(0)-T_a-PR_\theta]e^{-t/(R_\theta C_\theta)}$. Multiple spatial heat sources and sensors require multiple nodes; leakage itself changes with temperature, so the constant-power solution becomes an approximation.

A 90 W workload and a 60 W workload at equal ambient are **not** at equal junction temperature at steady state if cooling is unchanged. At an illustrative $R_\theta=0.3\ \mathrm{K/W}$, the corresponding rises are 27 K and 18 K. With strong leakage dependence, part of their power difference comes from temperature feedback rather than activity. For a vehicle comparing data patterns at the same V/f point, equilibrate to the target junction temperature with approved lab control and repeat; for production end-to-end energy, allow each natural thermal trajectory and log it instead. Randomize or alternate experiment order to reduce history bias. Do not use a particular temperature-rise formula as a product-specific thermal guarantee.

An interrupt or cooling fan response triggered by a hot phase may show up in the average system wattage but not the chip model. Report die-local power, thermal and external load observations independently. Chapter 16 owns detailed electrothermal simulation; the lab validates conditions and transfer models rather than assuming a single thermal resistance fits all cases.

### 3.3 Leakage, standby, and IDDQ are not synonyms

IDDQ is quiescent supply-current measurement under a defined settled, testable logic state. Defect-screening IDDQ tests use selected states/patterns to reveal abnormal steady current, with process/product-specific reference distributions. That is different from an idle OS workload with clocks, refresh and periodically awakened links still running.

| State tested | What is actually measured | What can be inferred |
|---|---|---|
| Settled quiescent test vector, clocks stopped as allowed | Sum of state-dependent leakage, residual bias and any remaining supply currents | Off-state leakage characterization or a defect screen with qualified baselines |
| Powered off island with AON still on | AON plus leakage through switches and remaining paths; possible regulator quiescent current | Residual island consumption only with separate rail or controlled difference |
| SRAM retention | Memory retention bias and other alive loads | Retention budget if rail/accounting and state are identified |
| Operational idle | Leakage, live clocks, refresh, PLLs, firmware duty and periodic transitions | Real idle-mode total, not pure device leakage |
| Sustained activity | Leakage at operating temperature and states, dynamic cell/interconnect/macro current, bias, losses | Active rail or board consumption, not direct separation of terms |

For a useful leakage model measure a family of states $s$ over the **qualified** V and T range, and across dies. Use $P_{\rm static}(V,T,s,d)=V I_{\rm static}(V,T,s,d)$ for die $d$, with a LUT (lookup table) or physically constrained interpolation. A model that assumes fixed current or doubles it at an invariant temperature step can be badly wrong outside its calibration range. Threshold distributions, gate leakage, memory and analog bias vary differently. Supply current during an approved test state is the measured quantity, and "pure transistor leakage" is an inferred component only when other contributors have been separated.

**Controlled subtraction.** At identical rail V, junction T and memory/IO states, clocks-stopped state A measures 4 W and active-clock-but-no-requests state B measures 7 W. The difference of 3 W is the incremental cost of those changed conditions (clock tree plus any enabled cells and residual state changes), not automatically the physical clock tree alone. It becomes a clock-power estimate only with timing/activity evidence that other contributions remain constant.

A common error is to measure idle at room temperature, subtract it from hot active power, then call the remainder dynamic. The subtraction includes thermal leakage difference and possibly multiple voltage/residency differences. Match or normalize each with a validated model; do not pretend subtraction creates sub-block visibility.

### 3.4 Test suite: cover states and stress, not just workloads

Build a test matrix even if a full factorial sweep is too expensive:

| Category | Example stimuli and controlled comparison | Measurements and check |
|---|---|---|
| Idle/residency | Awake-no-work, light idle, deep idle, power-off/retention, warm and cold | rail currents, residency, transitions, wake latency, external rails |
| Logic | dependent scalar ops vs independent multi-lane arithmetic; different data toggling and widths with same issued work | issued vs retired events, clock active fraction, correct result, energy/work |
| Memory hierarchy | L1-sized working set, controlled LLC accesses, streaming and pointer-chase, reads/writes, matched cache state | requests/bytes at each interface, memory state, queue occupancy; rail energy and wall time |
| Interconnect/PHY | fixed direction/rate/packet size/activation count, idle vs active links, simultaneous traffic | separate link clocks and rail current, errors/retries, delivered bytes |
| Accelerator | compute-intensive tile, DMA-dominated tile, mixed tensor and vector phases, sparsity patterns, filled vs partial lanes | useful math, physical active lane/cycles, SRAM and DRAM traffic, precision/accuracy |
| PMU transitions | idle duration around break-even, gated-domain wake, approved OPP transitions | regulator and PLL settling, sequence and correctness, energy including transition |
| Product | representative end-to-end application and concurrency mix, deadlines/quality held constant | throughput, latency percentiles, full-boundary energy, temperature, throttle reasons |
| Integrity | approved characterized burst/stress combinations, separate DFT operational modes | die/board droop signatures, timing/functional correctness and current-limit flags |

Construct directed microbenchmarks to decouple correlated activity for fitting, and realistic held-out workloads to show transfer. A synthetic high-toggle workload is not proof that every legal transient has smaller droop. No performance experiment should override hardware protections or leave an unqualified operating region; safety/test-mode qualifications are owned with validation.

---

## 4. Match workload and time: the region of interest contract

### 4.1 Synchronizing workload markers, counters and instruments

A useful minimal experimental sequence is:

```mermaid
%%{init: {"sequence": {"actorMargin": 25, "width": 136, "height": 68, "messageMargin": 30}}}%%
sequenceDiagram
    participant H as Harness
    participant D as Device<br/>/ workload
    participant C as Hardware<br/>counters
    participant A as Acquisition
    H->>D: Apply approved<br/>config,<br/>initialize, warm up
    H->>A: Arm buffer and marker capture
    A-->>H: Armed, range and timebase valid
    H->>D: Start marker<br/>at defined state
    D->>C: Snapshot/latch<br/>start counters
    D-->>A: Timestamped start marker
    D->>D: Execute known<br/>useful work
    D->>C: Snapshot/latch<br/>end counters
    D-->>A: End marker after completion/drain contract
    C-->>H: Counter deltas and validity flags
    A-->>H: Samples, times and faults
    D-->>H: Output digest,<br/>completion/error/throttle<br/>status
    H->>H: Align ROI, integrate,<br/>validate, publish
```

This is conceptual order with explicit start/end edges; actual interfaces may differ. The marker and counter latching must be designed to limit or quantify their skew relative to work. If hardware initialization/launch and post-processing count in one metric, they must count in the reference too. For GPU asynchronous work, host API return may precede execution; use device completion/stream events or a workload-specific hardware-actual marker. Include required drains and final writebacks or state explicitly excluded. Never compare device-only energy with a host-timed ROI that includes idle launch overhead.

For short microbenchmarks choose the right tool:
- A trace of ten cycles can diagnose RTL counters precisely, but precision rail averages on a lab board may require repeated iterations.
- Repeating a kernel 10,000 times changes cache warmness, residency, memory traffic, synchronization and instruction mix. Avoid assuming a repeated hot loop has the energy of a cold isolated invocation.
- If a repeated microbenchmark is necessary for signal-to-noise, compare the repeated sequence in the stronger model too, preserve identical setup/memory states, and record which iterations enter the ROI. Measure separate cold/start/transition cases if they matter.
- For sampled windows, reject partial captures, lost markers and aborted work rather than treating failed runs as zero energy.

### 4.2 Clocks, cycles and counter semantics

A C-model or RTL model can count arbitrary internal events. Silicon hardware sees only what was instrumented: several counters may measure retired operations, issue slots, requests after merge, successful handshakes, memory fills or occupancy cycles. Each counter has identity, scope, inclusion/exclusion rules and units, and a particular clock or time domain.

For counter $c_i$, use a non-wrapping difference $\Delta c_i$ between aligned observations and event rate $r_i=\Delta c_i/\Delta t$ in events/s. For an $N$-bit wrapping counter read at a known initial and final value, the modular delta is

$$
\Delta c=(c_1-c_0)\bmod 2^N
$$

only when the actual change is known smaller than one full modulus and the counter did not reset/saturate. Record rollover and reset status, and choose sampling cadence accordingly. Large counters may still wrap with very large rates.

PMU can mean performance-monitoring unit or power-management unit; here label the counter block explicitly. Hardware performance counters may multiplex when events exceed available slots. Linux [perf_event_open](https://cdn.kernel.org/pub/linux/docs/man-pages/book/man-pages-6.8.pdf#page=629) exposes running and enabled time. Scaling the observed count by $t_{\rm enabled}/t_{\rm running}$ estimates the missing count only under a representative-sampling assumption. If the observed 1 ms covers a high-activity phase and the unobserved 9 ms are idle, scaling by ten overestimates. Group events that need a joint observation, split runs only when deterministic conditions allow, and prefer actual counter latches rather than phase-scaled estimates for short ROI fitting.

"Frequency" may mean requested clock, PLL/decode configuration, delivered active average, or wall-clock average including gated cycles. Linux [CPUFreq](https://docs.kernel.org/6.14/admin-guide/pm/cpufreq.html) explicitly distinguishes requested and actual/observed frequency where available. Record both. For a region of elapsed wall time $\Delta t$, $f\Delta t$ equals cycle count only if that clock was continuous and ran at constant f. An effective active clock estimate uses documented actual cycles divided by the correct active-time denominator. Never mix cycles from two different asynchronous clock domains without converting to time.

Performance counter mapping example:

| Feature | C-model counter | RTL equivalent | Silicon equivalent or limitation |
|---|---|---|---|
| Execution energy | retired ALU ops | accepted issue/pipeline enable | issue counter per port if available; retirement is only a weaker proxy |
| Cache lookup | architectural load | tag/data-array enable, bank selects | cache request counter may omit speculative reads or split accesses |
| DRAM traffic | miss count × line size | controller accepted beats, retries | memory-controller/channel event; includes prefetch/writeback by platform |
| Clock power | assumed busy cycles | per-gate admitted clock edges | residency and active counters may not capture every gate |
| Replays | assumed absent | replay causes and repeated requests | event-specific replay count; not all replay classes instrumented |

A count of completed work matches correctness/progress; a count of physical work explains dynamic energy. The difference is key for optimizing speculative or sparse hardware.

### 4.3 A power proxy is not a probe; reading it faster does not fix that

Some devices have direct current sensing, some report model-based energy estimates, and some combine proxies and sensors. Interface names alone are not evidence about how any particular product generates its readings. Linux [powercap documentation](https://docs.kernel.org/power/powercap/powercap.html) specifies energy accumulators and range attributes with power constraints and notes that not all interfaces (including Intel RAPL's documented example) have an instantaneous power attribute. Treat a read energy difference divided by elapsed time as an interval average over the documented domain, not instantaneous power. Follow the exact platform energy-source semantics rather than assuming the formula or calibration method of every RAPL implementation.

NVIDIA's public [NVML API reference](https://docs.nvidia.com/deploy/archive/R550/nvml-api/group__nvmlDeviceQueries.html) is a concrete example: the API specifies a 1-second average on Ampere excluding GA100 and newer devices, with different behavior on other devices and distinct average/instantaneous fields where available. Polling a 1-second moving average every millisecond does not expose nanosecond peaks, nor even independent samples. The API documentation for the installed driver and device is the authority.

Software reads consume time and power and may wake idle parts. For idle characterization use approved always-on instrumentation or coarse post-run snapshots; estimate logger overhead with a separate test. Preserve access control for fine-grained measurements, since power-related telemetry can expose information across processes or tenants. Do not assume high-resolution telemetry must be exposed to unprivileged users for debugging.

## 5. Correlate model outputs to silicon in a causal waterfall

### 5.1 Use equations and residuals at a common boundary

Prediction $P_{\rm pre}$ is not a single number from a single source. It may be architectural event-based power, an RTL estimate, or post-layout activity-based signoff power. Each predicts its own explicit boundary and conditions. When comparing to silicon define

$$
r=P_{\rm meas}-P_{\rm pred},\quad e_{\rm rel}=\frac{P_{\rm pred}-P_{\rm meas}}{P_{\rm meas}}
$$

after matching boundary, conditions, work and time, only for sufficiently nonzero measured values. A positive residual means actual exceeds model. Keep an absolute W or J error near zero rather than reporting a volatile percentage.

**Derive the energy residual first.** For matching-work repetitions, suppose a first-order additive model:

$$
E_{\rm pred} = P_{0,\rm m}(V,T,s)\,t_{\rm m}
 + \sum_i w_{i,\rm m}(V,T) C_{i,\rm m}
 + E_{\rm transition,m}.
$$

Let the true quantities be indexed s for silicon after conditioning on the same definition of features and rail boundary. Then

$$
\begin{aligned}
E_{\rm silicon}-E_{\rm pred}={}&
 P_{0,\rm m}(t_{\rm s}-t_{\rm m})
 +(P_{0,\rm s}-P_{0,\rm m})t_{\rm s}\\
 &+\sum_i w_{i,\rm m}(C_{i,\rm s}-C_{i,\rm m})\\
 &+\sum_i (w_{i,\rm s}-w_{i,\rm m})C_{i,\rm s}\\
 &+(E_{\rm transition,s}-E_{\rm transition,m})+E_{\rm omitted}.
\end{aligned}
$$

The first term is runtime difference, second baseline difference, third activity/count difference, fourth coefficient difference, fifth transition difference and last omitted effects/nonadditivity/rest-of-boundary error. Each count is events and $w_i$ is joules/event; units of every term are joules. For changing V/T/state divide into aligned intervals and sum instead of forcing a single $P_0, w_i$. This algebra is exact for the terms written, but decomposition into individually identifiable physical causes requires evidence. One rail and one total measurement cannot produce all unknowns.

**Synthetic example.** Pre-silicon run consumes 1.0 s, assigns 10 W baseline and 30 J active events, so predicts 40 J and 40 W. Silicon runs the same completed work in 1.2 s, with 10% more physical events at same weights (33 J), 12 W baseline, and 2 J transition/unmodeled contribution. It measures $12\times1.2+33+2=49.4$ J, or 41.17 W. Average power looks only 2.9% higher, yet work costs 23.5% more energy. Account for the extra 9.4 J in four steps. The additional 0.2 s at 10 W costs 2 J. Raising the baseline by 2 W over the full 1.2 s adds 2.4 J. Extra activity contributes 3 J, leaving 2 J for transitions or other unmodeled effects. Fixing the wrong coefficient to hit 41.17 W will hide the runtime and event changes.

### 5.2 Work the causes in order

| Step | Evidence/test | Next owner if mismatch remains |
|---|---|---|
| 1. Boundary/provenance | Same SKU, package/board and real design release; rail map, units, upstream losses, sample timing | Silicon lab / integration |
| 2. Reproduce work | Binary/input/seed, actual result, work completed, elapsed time, power states and delivered clocks | Validation, compiler/runtime, firmware |
| 3. State and environment | V/T/f trajectories, residency, memory clock and background traffic, throttle flags | Platform / power management |
| 4. Activity equivalence | Retired vs issued, actual array enables/ports, memory request/beat semantics, CTA/occupancy, arbitration or replay | Architecture and RTL |
| 5. Physical power | Clock-tree, glitch and load effects, macro/IP current, library corners vs actual process | Power modeling, library, implementation |
| 6. Delivery/thermal | Local voltage vs requested voltage, supply maps/waveforms, hot spots and temperatures, regulator losses | PDN, package, thermal |
| 7. Model correction | Fit only remaining supported weights; validate new conditions not used in the fit | Power methodology |
| 8. Release | Qualified limits, model error intervals and known failures, dependent tests | Product, reliability, firmware |

Example: A vector run is 20% above estimate. If V/f and temperature agree but actual active cycles are more than estimated, inspect delivered throughput and lane masks before adjusting joules/op. If energy per accepted vector operation still differs at fixed state, compare data switching, unit mapping, register-file ports, loads and clocks; a single "vector operation" is often too coarse. If package input differs while each rail output agrees, investigate delivery and unmodeled board loads. Drive the experiment to distinguish hypotheses rather than reshaping a coefficient to absorb every residual.

### 5.3 Separate model error, process spread, and unknown hardware behavior

- **C-model vs RTL:** compare the same design configuration, initial memory/TLB/cache state, workload, request/response schedule and event definition at an agreed observation boundary. A cycle-accurate model with ideal memory latency may agree on retired instructions but not queue stalls, clock activity or replays. Do not call a C-model wrong just because it deliberately abstracts those effects; report abstraction error for this target.
- **RTL vs gate:** data mapping, clock tree, parasitics, inserted test and low-power cells, hazard/glitch handling and legal power state.
- **Gate model vs as-built part:** library/process corners approximate devices, actual slew/load and power routes matter, process and aging vary across samples, macro/analog model scope may differ, local V and T are distributed. A signoff corner is a specified condition, not a prediction of the population mean.
- **As-built die vs instrument:** rail aggregation and PDN loss, shunt burden and calibration, telemetry filtering, state differences and sensor uncertainty.

A valuable experiment is a two-by-two matrix of identical software on model and silicon with two controlled stimuli (stable ALU traffic versus memory-variable traffic) at matched conditions. If the ALU case agrees but the memory case differs, instrument accepted transactions, cycles and queue events at memory boundary before blaming the transistor library. If all cases have approximately identical offsets after normalization, investigate background/static terms. If discrepancy follows current peaks and local voltage while long-term counts agree, investigate delivery/coupled timing rather than mean-energy regression.

A perfect fit to one wafer lot and one workload says nothing universal about production. Inspect per-die scatter, process corner indicators (where authorized), residual vs V, T, workload, actual throughput, and error tails. Preserve reference silicon data separate from the new calibration result.

---

## 6. Correlate the model to rails and on-die proxies without overfitting

Chapter 12 develops event models and pre-silicon calibration in depth. The additional silicon problem is that true per-block energy is usually latent. A rail measures a combination of blocks and contains other consumption; a power proxy may itself depend on the same counters being modeled. Regressing against the proxy alone can merely reproduce its old bias.

### 6.1 Fit model parameters that the experiment makes identifiable

Over many synchronized fixed-condition ROIs, a physically motivated rail-energy estimator is

$$
\widehat E_k=\sum_s p_{0,s}(V_k,T_k,d)t_{s,k}+
\sum_i {\cal E}_i(V_k,T_k) C_{i,k}+\sum_j E_{{\rm trans},j}n_{j,k}.
$$

The index $k$ is a run/window, $s$ a legal state, $t_{s,k}$ state time, $d$ die/process indicator, $C_{i,k}$ measured event counts, $n_{j,k}$ transition counts. Target is calibrated energy at the named rail boundary, not a nominal power rating. If time partitions overlap (e.g., simultaneous islands) use separate domain baselines rather than treating their states as mutually exclusive. If the target includes board losses, either translate to rail boundary using measured/converter loss models or explicitly fit an aggregate model whose limits are stated. Base power may be a regressed intercept, not automatically pure leakage.

For a stable V/f and temperature range, fit with physical priors, e.g. nonnegative least squares for nonnegative physical component energies with deliberately chosen non-overlapping positive event counts. For correlated/inclusive features, signed regression coefficients can represent a residual relative to a baseline, not a negative physical energy. Regularization improves stability but does not identify an unobserved component. Do not confuse regressability with observability.

Example: rail target in a synthetic million-operation test after removing a justified baseline.
- 10 million ALU events, 10 million L1 accesses → 0.30 J.
- 20 million ALU events, 20 million L1 accesses → 0.60 J.

This gives $w_{\rm ALU}+w_{\rm L1}=30$ nJ, not their individual values. Even perfectly accurate measurements cannot recover two distinct coefficients from proportional columns. A third controlled experiment with 20 million ALU events and 5 million L1 accesses costing 0.30 J now yields

$$
20w_{\rm ALU}+5(30-w_{\rm ALU})=300,\qquad
w_{\rm ALU}=10,\quad w_{\rm L1}=20\ \mathrm{nJ}.
$$

Here counts are in millions and energy expressed in mJ; one million events × 1 nJ = 1 mJ. But this still requires fixed clock/temperature/state and no hidden change in other activity. A workload that achieves different L1 counts by lowering clock frequency also changes the baseline and possibly DRAM timing. The new row must actually break the correlation under the same experiment contract.

Test event coverage independently of fit quality. When no hardware counter measures a macro's activity, add an instrumented design revision or a controlled external feature, use a constrained estimate from the pre-silicon model, or label the component as unidentifiable. Do not advertise inferred per-block watts as measured truth.

### 6.2 Validate across workload, part, voltage, and age

- Separate training and hold-out at full application/benchmark-family level, not just adjacent time windows from the same run.
- Keep validation dies and thermal/OPP combinations, including allowed transitions, separate from calibration data. Fit generic parameters on multiple dies; if the deployed scheme has licensed per-die calibration, evaluate with only those test-time measurements it actually receives.
- Use absolute and relative residuals, bias, RMSE, percentile and worst validated residuals, errors in energy and power, and class-specific failures. A near-zero denominator needs an absolute criterion. Hold-out across independent boards/lot/platforms tests whether the calibration absorbed a board-specific loss.
- A **power-cap controller** compares estimated power with a limit and throttles the device when the estimate exceeds it. A delayed estimate can miss a burst or trigger throttling after the burst ends. Measure response delay, quantization error, overshoot, missed threshold crossings and unnecessary throttling under both steady and changing loads.
- Restrict estimation to supported modes. Missing counters, overflow, saturation, inconsistent snapshots, configuration mismatches and out-of-domain features need a validity flag. A conservative fallback, qualified by the safety/power-control owner, is better than an attractive unsupported number.

The real calibration deliverable includes a feature dictionary (precise events and scopes), unit conversion, fit parameters and version, active state/V/T domain, training/validation splits and results, observed-condition coverage, instrument traceability, software model revision and expected quantization. A firmware power policy consumes this contract; it does not simply hardcode a spreadsheet of weights.

### 6.3 On-device estimator design handoff

If the chip contains an estimator for real-time policy, specify the following interfaces before its RTL freezes.

| Owner | State/payload | Failure behavior |
|---|---|---|
| Performance-counter producer | ID, width, scope, event semantics, snapshot sequence, per-clock counter delta | stale/overflow/reset flags; atomic or bounded-skew snapshot |
| Thermal/margin sensors | sensor ID, calibrated value, timestamp/timebase, validity, resolution | out-of-range or invalid measurement cannot silently look safe |
| Estimator datapath | state time, count deltas, coefficient-set ID, scale/rounding, saturating accumulator | invalid domain, coefficient integrity, overflow → defined fault/fallback |
| Mailbox / policy interface | energy/power and averaging aperture, status, time interval, domain, capability mask | sequence number and stale/extreme-value handling |
| Firmware/power controller | legal state/OPP, caps, fallback/debounce, arbitration and history | enforce approved limits even when model/sensor missing |
| Validation / lab | rail and reference correlation, firmware revision, known workload and independent error checking | block release for invalid safety claim |

Size the arithmetic rather than trusting a software simulation. A toy 16-bit unsigned delta multiplied by a 16-bit unsigned fixed-point coefficient can need 32 bits before rounding; summing 32 such maximum products may require another 5 bits. Baseline/state terms, signed residuals, exponents and time integration may require more. A wraparound power estimate under high load is catastrophic. Define legal maximum counts from counter rates and sampling time; test overflow, saturation, stale sample, clock stop, power cycle, unsynchronized counter reads, invalid coefficient hash and firmware update/rollback. For privacy/security, reject unauthorized coefficient and control writes. Page 08 owns policy and controller behavior; this page specifies evidence and numeric interfaces that policy depends on.

## 7. Correlating IR drop and silicon timing: a different experiment from average power

### 7.1 What a sensor can observe

A pre-silicon PDN simulation can predict a time waveform $V_{\rm eff}(x,y,t)=V_{\rm DD,local}-V_{\rm SS,local}$ at a particular receiver. A board solder pad, package sense point and on-die sensor observe different voltages. Even on-die sensor A is not the worst voltage of every path. Sensor response, location, reference supply, aperture, offset, PVT (process, voltage, temperature), and trigger are the link between predicted and observed quantities.

| Observable | What it constrains | What is not proved |
|---|---|---|
| Package/board differential supply waveform | Supply fluctuation at that port, package/VRM response and excitation | Worst local effective VDD–VSS anywhere on die |
| Local droop amplitude or min-hold capture | Minimum within sensor response/aperture and capture window | Exact waveform duration/phase without trace; other locations |
| Droop event counters at several thresholds | Counts or residency of threshold crossings as defined | Global peak map; exact chronological order |
| Delay monitor / ring oscillator / canary path | Local speed proxy with sensor calibration | Critical endpoint slack without path coverage or actual timing checks |
| Adaptive-clock stretch / event-recovery counters | Policy behavior and how many monitored events occurred | Actual droop cause or safe voltage for unmonitored paths |
| Functional error (checksum/ECC/MCE/replay) | Failure signature at workload/state | One unique electrical root cause without further isolation |

The die-local voltage can be expressed using the extracted delivery network as the time-domain response to spatial current demand; chapter 15 derives the solver. To validate a simulated waveform, sample it **at the modeled sensor's location and reference** and apply the sensor transfer function before comparing. Comparing measured min-hold output after filtering to the worst instantaneous voltage node across an entire chip is not a fair error measurement.

### 7.2 Static versus dynamic correlation

Perform two classes of tests at an approved operating point:

1. Settled plateaus with separately active regions and stable current. Compare measured supply differences where sensors exist to predicted DC drop; derive local incremental $\Delta V/\Delta I$ where current placement/state is repeatable. It is a transfer resistance for that excitation and observation port, not necessarily a unique line resistance.
2. Controlled short activity changes with synchronized triggers and approved combinations. Capture rail transient, local sensor responses, delivered cycles, event markers and errors. Compare amplitude, duration, relative phase, damping/ringing frequency and spatial change under the original versus modified excitation, after accounting for sensor filtering.

At a fixed clock and supply target, compare two **equal-work, equal-average-current** sequences: one has all allowed regions wake simultaneously, another staggers activity. If the first causes more severe transients while average power remains similar, aggregate energy alone did not constrain the PDN excitation. Count actual per-region activity and check workloads finish correctly; differences in execution duration may otherwise explain the result.

A simple frequency-domain diagnostic uses small perturbations under linearization near a bias point:

$$
\Delta V(\omega)=-Z_{\rm tr}(\omega)\Delta I(\omega).
$$

Here $Z_{\rm tr}$ is the transfer impedance from excitation current to the observed voltage, not necessarily the self-impedance of the package port. The minus sign corresponds to positive load current drawing down a supply. To compare a modeled peak or frequency response, use a calibrated, approved excitation and return path. Check that sensors capture the relevant band. Nonlinearity of VRM control, voltage-dependent load, current limit or power-state breaks simple linearization; retain the full time-domain model if necessary.

**Synthetic localized example.** Static extraction predicts two sensors at 0.790 and 0.770 V under an approved plateau. Measurements at the same locations report 0.789 and 0.773 V with ±2 mV device-specific stated uncertainty. The two sites agree within or near the order of measurement/model uncertainty; this says nothing about dynamic minima. A transient now predicts 0.725 V for 200 ns at sensor B. The board probe shows 0.765 V and a hypothetical bandwidth-limited local sensor reports 0.750 V. Do not "correct" the grid to match 0.765 V. First compare sensor-referenced predicted waveform through its calibrated transfer function and board prediction at the board port. If the filtered prediction is 0.748 V, that resolves most of the apparent discrepancy while still leaving short excursions unobservable. Only a sufficiently validated fast local observation or timing monitors constrain those excursions.

### 7.3 Impact on timing and power correlation

A path meets setup if

$$
t_{\rm launch}+t_{\rm cq}+t_{\rm comb}+t_{\rm setup}\le t_{\rm capture},
$$

where launch/capture refer to actual adjacent event times at their clock pins. Voltage-induced changes are not merely one uniform delay derate: launch and capture clock paths, clock-to-Q, combinational path and endpoint requirements can experience different local voltages. Delay changes can worsen or improve apparent setup slack depending on differential clock skew; hold constraints also need evaluation. Timing simulation with voltage-aware STA and actual netlist/corner is the reference for predicted path sensitivities; a lab sensor is evidence about some operating conditions, not replacement for signoff.

Supply drop can reduce local capacitive energy approximately with local $V^2$ for a fixed transition count and effective capacitance, but actual leakage, dynamic current and timing-sensitive activity also change, and distributions matter. Slower completion or replay may increase total energy. Rail input must include resistive loss and stored energy, so comparing one measured rail wattage with a nominal-voltage $CV^2f$ estimate is not an isolation experiment.

A powerful demonstration from real silicon: the authors' [fine-grained GALS (globally asynchronous, locally synchronous) 16 nm SoC paper](https://research.nvidia.com/publication/2019-05_fine-grained-gals-soc-pausible-adaptive-clocking-16-nm-finfet) describes experiments comparing global and local adaptive clocking under supply disturbance, including spatial sensor measurements and a resonance stress case. The result is specific to that chip, stress, comparator and mode. The useful methodological lesson is to hold hardware and supply conditions comparable and observe both supply behavior and correct delivered throughput, not to assume local clocks universally improve performance or save energy.

## 8. Characterize a voltage/frequency envelope and qualify the product

### 8.1 A shmoo plot is a map of tested outcomes, not a diagnosis or a guarantee

A shmoo sweeps parameters in a qualified lab setup and records pass/fail/invalid over a named test. For V/f shmoo, first verify a known-good point and workload result using approved test controls and guardrails. V and f are both measured/confirmed; record requested and delivered frequency, supply setpoint and actual rail. Maintain safe sequencing and qualified equipment limits. Protect overcurrent/thermal controls, recover failed tests using approved procedure and separate timeouts or instrumentation invalid conditions from genuine functional failures. A product development team may explore characterization-only points on dedicated samples; those points are not released operating conditions.

At each approved grid point, run the same scenario(s) with stable defined temperature or recorded thermal trajectory, check results, ECC (error-correcting code) and machine-error status, clocks and throttle state, droop/voltage where relevant, and repeat test cases as prescribed. An OPP (operating performance point) is a supported per-domain V/f tuple and potentially other platform dependencies; the [Linux OPP library](https://docs.kernel.org/power/opp.html) is an example implementation. A shmoo result on one part supports a characterization observation, not a safe new OPP. Qualification needs coverage over operating conditions, workloads, parts, process/lot, aging assumptions, memory/link constraints, power-state transitions and reliability/thermal limits.

An illustrative synthetic table (single test, room-temperature, one die; values are not product recommendations):

| Measured frequency (GHz) ↓ / setpoint (V) → | 0.72 | 0.74 | 0.76 | 0.78 | 0.80 |
|---|---:|---:|---:|---:|---:|
| 1.6 | F | P | P | P | P |
| 1.8 | F | F | P | P | P |
| 2.0 | F | F | F | P | P |
| 2.2 | F | F | F | F | P |

P = all repetitions of this test checked correctly; F = observed failure. Additional categories are useful (timing error, SRAM error, reset, throttle invalid, inconclusive, not tested). A diagonal boundary is consistent with a speed/path constraint; a low-voltage wall may be memory or other functional constraint. These shapes are **hypotheses**. Rail droop, test coverage, PLL/link behavior, resets, power-state transitions, temperature, SRAM margin and instrumentation can produce similar shapes. Distinguish using directed subtests, different f at fixed V/T, memory BIST (built-in self-test) and functional diagnostics, observed clock/fault codes, and voltage/timing sensor evidence. Hold/min-delay failures may depend on local data and clock paths; changing frequency is not a simple proof of a hold issue.

Do not interpolate the edge as an absolute chip speed law without knowing which mechanism dominates. A first-order alpha-power-law approximation yields

$$
t_{\rm pd}\propto \frac{V}{(V-V_{\rm th})^\alpha},\qquad
f_{\max}\propto \frac{(V-V_{\rm th})^\alpha}{V}.
$$

It is a simplified device/circuit trend at fixed technology assumptions, not a complete V/f curve. At low supply, functional memory margin or different cell behavior may dominate, at high supply reliability and thermal limits can bind, and critical path identity can change. An actual V/f capability table also contains discrete voltage/PLL steps and project limits. Report measured boundary intervals ($V_{\rm last\ fail}<V_{\min}\le V_{\rm first\ pass}$ if monotonic for that test); in nonmonotonic regions report the actual holes and investigate rather than enforcing a fitted monotone line.

### 8.2 From laboratory boundary to production guardband

There are two separate questions:

- **What worked in this laboratory?** A sampled die/workload at a measured rail/temperature and a finite number of trials.
- **What can ship?** A qualified envelope that covers allowed workloads, temperature/voltage transients, process and population variation, sensor/regulator error, lifetime/reliability, plus design and system integration constraints.

Illustrative decomposition if characterization yields a conservative voltage requirement at the relevant local reference:

$$
V_{\rm cmd}^{\rm min}(f)\ge V_{\rm req,local}(f,T,\text{population},\text{life},\text{mode})
+ M_{\rm delivery/cmd}
+ M_{\rm residual}.
$$

Margins must be measured/modelled and assigned to non-overlapping effects. $V_{\rm req,local}$ may already account for PVT/aging; a lab-measured minimum at a regulator sense point may already include tested droop. Never blindly add a separate full droop or process guardband twice. Conversely, a characterized local sensor at one address cannot establish all path minimums. Use the approved signoff/qualification policy and record every accounted-for effect, including covariance and worst-case combination rules, rather than independently summing arbitrary numbers.

For an illustrative engineer's calculation, suppose a qualified population/local requirement at the target f is 0.740 V. If validated delivery/setpoint-to-min-local margin is 25 mV and an independent conservative residual budget is 10 mV, the example setpoint requirement is at least 0.775 V; with 10 mV allowed regulator steps, the next supported value at or above is 0.780 V, assuming valid regulator rounding and approved tuples. It is **not** computed from a single die shmoo and must not be used as a retail voltage setting. A 20 mV guardband change on a 0.80 V nominal rail would, under fixed switching activity and time and idealized capacitive energy, alter that term by $(0.78/0.8)^2\approx0.951$, about 4.9% less; it does not imply equal total energy savings.

Qualification is statistical as well as deterministic. If each of $N$ trials were independent and identically distributed Bernoulli trials and zero failures are observed, the one-sided 95% upper bound on failure probability is $1-0.05^{1/N}\approx 3/N$ for large N. Even 1000 independent pass-only trials cannot establish a part-per-million failure rate. Worse, repeated identical tests on one die are correlated and rarely representative of production; do not invoke the bound as coverage for untested workloads/conditions/lifetime. Reliability and yield owners define test population, screening criteria, acceptable statistical risk, aging/qualification evidence, and what production ATE (automated test equipment) can economically observe; lab characterization and production test are different tasks.

### 8.3 Binning and AVS/AVFS calibration are constrained policies

Binning partitions measured speed, leakage/current and functional capability distributions into allowable SKUs (stock-keeping units) under the production rules. Candidate V/f tables can be per-die class or per-domain, but the supporting data need temperature, mode, memory/analog constraints, current and thermal limits, screening method and validation. More bins can recover yield or energy but increase characterization/firmware validation cost and complexity. Freeze calibrated fuses/tables with version and provenance; verify how firmware handles an unsupported bin, corrupted table or revised coefficients.

AVS (adaptive voltage scaling) and AVFS (adaptive voltage and frequency scaling) recover part of conservative guardband by measuring or estimating actual margin and adjusting approved controls. A margin sensor is never universally equivalent to monitoring all functional paths. A safe policy needs response/settling latency, sensor coverage, bounded adjustment rate, decision hysteresis, fail-safe bounds and default mode on invalid measurement. For ordinary non-error-tolerant logic, no functional timing error is an acceptable policy target. Error-recovery systems require explicit architecture and correctness proof. As a concrete research example, [Das et al., "A Self-Tuning DVS Processor Using Delay-Error Detection and Correction," JSSC 2006](https://tnm.engin.umich.edu/wp-content/uploads/sites/353/2017/12/2006.04.Self-Tuning-DVS-Processor-Using-Delay-Error-Detection-and-Correction_JSSC.pdf) demonstrates an implementation of Razor that senses and recovers timing errors. That mechanism is additional hardware and recovery overhead, not permission to run an unmodified CPU at its error point.

Lab engineers validate the full policy and its state transitions, not simply a static V/f table. Test hot/cold transitions, activity bursts, load-line settling, clock changes, current limit, loss of sensor feedback, invalid bin and fallback. Keep upshift/downshift voltage/clock ordering and dependencies as specified by the platform owner. Preserve previous safe firmware/table version and a qualified recovery path. No unqualified experimental V/f settings belong in deployed systems.

## 9. Compare energy and delivered performance, and decide what to change

Average power is often the wrong target for chip energy optimization. With useful work $N$, execution time $t$,

$$
E=P_{\rm avg}t,\qquad e=E/N,\qquad
\mathrm{performance}=N/t.
$$

For two configurations A/B performing equal correct work and matched quality, B saves energy only when $P_Bt_B<P_At_A$. If performance is constrained by tail latency, throughput or deadline, enforce it separately; saving J/request by reducing delivered requests or changing quality is not comparable.

**Toy comparison.** A runs at 50 W for 10 ms: 0.50 J. B runs at 40 W for 14 ms: 0.56 J, 20% lower power but 12% higher energy and worse latency. C runs at 45 W for 10.5 ms: 0.4725 J, 5.5% lower energy with 5% latency penalty. If deadline ≤10.2 ms, C fails requirements despite superior energy. Include transition and idle time if comparing repeated requests on a fixed schedule: B may leave less idle opportunity, and A may have a higher instantaneous current load. No configuration dominates all boundaries.

An accelerator/inference example with mixed phases: hold token/input/output distribution, numerical quality and actual completed work. Break down prefill, decode and inter-request idle using device timestamps and rail integration, then compare end-to-end elapsed time and energy. Do not attribute savings in a memory-bound decode phase to compute clocks without observed frequency, memory state, bandwidth, queue and workload equality. A total board measurement may include host-side and HBM effects, which must be identified as such. A lower instantaneous compute-domain power does not establish lower fleet energy.

## 10. Daily practice: reports that lead to a design decision

### 10.1 Failure catalogue

| Symptom | Strong discriminating test | Typical repair/owner |
|---|---|---|
| Model is always too low on board | Translate identical rail and upstream boundaries, measure both converter sides | accounting, board/regulator |
| Only hot runs exceed prediction | Repeat at matched T and state; compare leakage/state curves and throttles | model/electrothermal |
| Idle appears negative after subtraction | Check zero/load range, instrument bias, ROI and state/voltage changes | metrology; do not clamp error silently |
| Short loops show wildly different per-op energy | Match cold/hot state, work, loop overhead, sampling aperture and trigger | validation / workload generator |
| Proxy agrees on mean but fails burst caps | Hold-out waveform/transition test, lag and saturation, event timing | estimator policy/hardware |
| Energy counters roll over or report impossible deltas | Check counter range, reset/domain state and timebase | telemetry driver and estimator |
| No change in reported power under activity pulses | Check update aperture, stale values, domain, filtering and bandwidth | instrument/telemetry—not evidence of free work |
| Total rail watts match, one model block seems unrealistic | Isolated workload/domain perturbation and independent event evidence | power methodology; correct compensating errors |
| Lower reported voltage, reduced delivered throughput | Separate request vs delivered clocks; check errors, droop/throttle/current limits | PMU policy, thermal, verification |
| Board droop small but timing fails | Correlate local effective V, sensor position, data/clock path sensitivity and workload | PI/timing; board trace alone insufficient |
| Higher voltage unexpectedly fails | Record real f/T, rail/PLL behavior, error type; search multiple path/device effects | validation/timing; shmoo shape alone insufficient |
| Reading counters prevents deep sleep | Alternate low-impact capture/instrument readings and plain run | AON telemetry/firmware |
| New model fits all training but poor app transfer | Hold out families/dies/OPPs; inspect feature coverage and rank | model validation; add discriminating events/experiments |

### 10.2 Deliverables and ownership

**Before silicon arrives**, silicon and pre-silicon engineers agree on:
- product mode and rail map, PVT signoff versus measured operating-regime definitions, workload/quality contract and common event schema;
- design's power proxy, sensor location/reference/calibration use and snapshot/trigger capability, approved lab board/current-sense routes, instrumentation and data pipeline;
- directed microbenchmarks and representative workload families with reference C-model/RTL/gate evidence; expected clock/residency/traffic; signoff stress windows; reproducible hashes and configurations;
- safe bring-up sequence and qualified test plan with acceptance criteria, instrument calibration, fault/stop criteria and ownership.

**During bring-up**:
1. Establish stable known-good approved modes, firmware/microcode identity and result checks.
2. Commission each measurement channel on known references/loads.
3. Characterize idle/active/sleep/transition and V/f/T/mode points, record raw traces and validity; debug differences before sweeping everything.
4. Correlate event counts/time first and watts/rail boundary next, evaluate PI and thermal via separately relevant measurements.
5. Fit supported model parameters with held-out validation, publish data coverage/uncertainty and limitations. Escalate unexplained high-risk residuals.
6. With validation, PMIC/PDN, timing and reliability owners, release qualified bins/OPP/guardband and policy tables, confirm control loops and failure/fallback behavior.
7. Collect evidence for next-revision design changes: power budget shift only if explained, proposed model/RTL/physical/firmware fixes, performance and correctness effects, separate owned unresolved items.

A meaningful weekly report has three layers:
- executive table: actual versus target per mode/rail with comparable basis, measured performance/energy, limit/uncertainty and status;
- diagnostic evidence: raw ROI identifiers, residual waterfall, observed state/counters and waveforms; reproducible case and hypotheses accepted/rejected;
- engineering action: owner, proposed change, expected magnitude with assumptions, validation test and deadline/exit criterion. Mark unresolved and unsupported cases rather than treating undocumented states as passes.

The production release artifact is a signed-off engineering contract, not a chart of the best die: approved configuration/table versions; valid domains and environmental limits; guardband budget and untested regions; mode-transition legality; model error and sensor uncertainties; repeatable tests at representative/worst qualified conditions; responsible approvals. A pre-silicon power engineer consumes the distribution and activity evidence to improve the next design, not to retroactively claim the old simulator measured silicon.

## 11. Why two instruments can report 10 W and 100 W

Suppose a block draws 100 W for the first 200 ns of every 10 µs period and 10 W for the remainder. This synthetic waveform spends 2% of its time at high power. Its mean is $0.02(100)+0.98(10)=11.8$ W, or 2.36 mJ over 200 µs.

| Measurement | Result | What it establishes |
|---|---:|---|
| One instantaneous sample every 10 µs, synchronized to the burst | 100 W | The peak is visible, but every sample catches the same phase. |
| Same cadence, delayed by 1 µs | 10 W | Every burst is missed. A longer record preserves the bias. |
| Integral over each complete 10 µs period divided by its duration | 11.8 W | The mean is correct. The largest reported average is still only 11.8 W. |

A precision energy measurement needs calibrated coverage of the full interval. An explanation for a failure during the burst needs enough local bandwidth to resolve the 200 ns event. Polling a filtered telemetry value more often cannot restore the missing peak.

**Voltage and current must refer to the same time.** Suppose a rail spends equal time at 0.80 V with 20 A and 0.75 V with 80 A. The mean of the instantaneous products is $(16+60)/2=38$ W. Multiplying the two means gives 38.75 W. The error comes from the lower voltage coinciding with the higher current.

**Counter and workload boundaries matter too.** A 16-bit reading that goes from 65,530 to 8 represents 14 increments only if no reset occurred and fewer than 65,536 increments elapsed. For equal completed work, a 50 W run lasting 10 ms uses 0.50 J. A 40 W run lasting 14 ms uses 0.56 J. The second run lowers watts but costs 12% more energy.

## Numbers to have ready (not universal product limits)

| Relationship | Practical consequence |
|---|---|
| $\bar P=E/t$, $E=\int VI\,dt$ | Power needs a boundary and an aperture; energy needs equal work/state contract |
| $I=V_s/R_s$, $P_{\rm burden}=I^2R_s$ | Shunt alters delivery; calibrate and size carefully |
| $\overline{VI}=\bar V\bar I+\operatorname{cov}(V,I)$ | Need synchronized product for dynamic rails |
| $P_{\rm in}=P_{\rm out}/\eta$ | Converter losses are not cell power |
| $u^2(y)\simeq J\Sigma J^T$ | Quote measurement and uncertainty, not universal accuracy |
| $\Delta E$ counter modulo range | Valid only without reset and with bounded change |
| $1-0.05^{1/N}$ | Zero failures in N independent trials gives limited confidence, not certainty |

## Diagnosing a mismatch between measurements and estimates

**The meter reads 60 W and the model predicts 50 W.** If the model ends at the regulator output and the meter sits at its input, a verified 85% conversion efficiency accounts for 58.82 W at the input. Only 1.18 W remains before accounting for other loads and measurement uncertainty. Changing a cell energy coefficient to absorb the full 10 W would corrupt the model.

**A burst fails with no sensor alarm.** The sensor may be too far from the failing logic, integrate over too long an interval or use a threshold below the local timing limit. The fault signature, clock edges and sensor response under coincident and staggered bursts distinguish these possibilities. The failure may also have a different cause.

**Telemetry and the model agree.** Shared assumptions can make an estimate agree with the proxy that generated it. A calibrated independent measurement at the same boundary tests bias and lag. The RAPL and NVML examples above illustrate why the domain and averaging interval matter.

**A part passes a voltage sweep.** That result applies to the workload, sample and temperatures tested. A shipping voltage must cover the required parts, timing paths, memories, supply variation, aging and uncertainty. Counting margin already present in the measurement twice can waste power.

## How to align measurements with a model

A correlation script can search time offsets that maximize similarity between measured and predicted traces. Use a shared trigger or distinctive event to constrain the search. Resample to a common bandwidth before comparing peak amplitude.

A periodic burst every 1 ms can produce equally strong correlations a millisecond apart. A unique marker breaks the ambiguity. Agreement on a second window helps distinguish a fixed offset from clock drift before any power coefficients change.

## Design check

Match the rail boundary, regulator losses, temperature and integration window. Measure an idle baseline and compare incremental energy for one reproducible workload.

## Cross-references

- [Power Fundamentals](01_Power_Fundamentals.md) — component power, ideal switching and leakage scaling.
- [Block Activity and Power](02_Block_Activity_and_Power.md) — activity semantics, architectural and RTL models, telemetry proxy.
- [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) — budget and signoff evidence.
- [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) — controllers, operating points, transition contracts, telemetry.
- [Tape-out and Post-Silicon Bring-up](../07_Manufacturing_and_Bringup/03_Tapeout_and_Post_Silicon_Bringup.md) — overall bring-up, yield and production test.

## References

These primary sources were checked for the particular claims made above; instrument and software applicability is version- and device-specific.

1. Texas Instruments, [SBOA170 current-sensing application brief](https://www.ti.com/document-viewer/lit/html/SBOA170D/GUID-01B2A6A1-CDA7-40C6-9E82-806F76775E36) (shunt layout and Kelvin connection).
2. Texas Instruments, [INA228 datasheet](https://www.ti.com/lit/ds/symlink/ina228.pdf) (shunt/bus/temperature conversion, averaging, energy reporting).
3. NIST, [TN 1297, Appendix A, Law of Propagation of Uncertainty](https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-appendix-law-propagation-uncertainty).
4. PMBus, [Published specifications](https://pmbus.org/current-specifications/).
5. Linux kernel, [Power Capping Framework](https://docs.kernel.org/power/powercap/powercap.html), [CPU Performance Scaling (v6.14)](https://docs.kernel.org/6.14/admin-guide/pm/cpufreq.html), [Operating Performance Points Library](https://docs.kernel.org/power/opp.html).
6. Linux man-pages, [perf_event_open (man-pages v6.8 PDF p.629)](https://cdn.kernel.org/pub/linux/docs/man-pages/book/man-pages-6.8.pdf#page=629) (counter multiplex time fields).
7. NVIDIA, [NVML R550 device queries](https://docs.nvidia.com/deploy/archive/R550/nvml-api/group__nvmlDeviceQueries.html) (power usage semantics).
8. MLCommons, [MLPerf Inference power measurement rules](https://github.com/mlcommons/inference_policies/blob/master/power_measurement.adoc) (system scope and methodology; verify governing release when submitting actual results).
9. Das et al., [A Self-Tuning DVS Processor Using Delay-Error Detection and Correction](https://tnm.engin.umich.edu/wp-content/uploads/sites/353/2017/12/2006.04.Self-Tuning-DVS-Processor-Using-Delay-Error-Detection-and-Correction_JSSC.pdf), IEEE Journal of Solid-State Circuits, 2006. DOI: 10.1109/JSSC.2006.870912.
10. [A Fine-Grained GALS SoC with Pausible Adaptive Clocking in 16 nm FinFET](https://research.nvidia.com/publication/2019-05_fine-grained-gals-soc-pausible-adaptive-clocking-16-nm-finfet), 2019 (measured stress-test methodology and local clock/supply behavior).

← [Electromigration and self-heating](16_EM_Electrothermal_and_Reliability_Signoff.md) · [All chapters](../reference/Contents.md) · [Closing a product power budget](18_Chip_Power_Engineering_Closure_and_Case_Studies.md) →
