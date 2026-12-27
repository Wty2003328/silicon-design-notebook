# 02 — Power and Low Power: Interview Questions

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Interview questions](00_Index.md) · [Glossary](../reference/Glossary.md)

**A voltage reduction saves switching energy. What assumption matters most for the deadline?**

Consolidated interview Q&A and worked problems from every page in `02_Power_and_Low_Power/`, moved here to keep topic pages focused on concepts. Each section links back to its source page for full context.

## Chip Power Engineer — End-to-End Interview Cases

The specialist track chapters [12–18](../02_Power_and_Low_Power/00_Index.md) extend the original interview bank. For a detailed exercise and review package start with [Chapter 18](../02_Power_and_Low_Power/18_Chip_Power_Engineering_Closure_and_Case_Studies.md). Numerical ranges elsewhere in this bank are illustrative rather than foundry-qualified limits.

1. **Same PTPX power labels, different C-model/RTL fits. Why?** Begin with event semantics (accepted versus attempted, issued versus retired, replays, beat counts), ROI cycles, memory response timing, reset/warm-up and actual clock/modes. Fit against matching exposure and hold out whole workloads. An architectural-model prediction error is not necessarily an electrical-power-model error. [Chapter 12](../02_Power_and_Low_Power/12_Architectural_and_RTL_Power_Modeling.md).
2. **How does a gate-level power number come from SPICE?** Identify compact model/PDK, transistor netlist, parasitics, states, PVT and load/slew. Integrate signed supply current to energy, reconcile leakage and external switched-capacitance accounting, generate Liberty internal/leakage/current models, then combine them with mapped activity and parasitics. Check held-out cell/macro energy and current waveforms. [Chapter 13](../02_Power_and_Low_Power/13_Cell_Macro_and_IP_Power_Characterization.md).
3. **Why do annotation percentages mislead?** Net count does not measure energy/clock/macro coverage. Audit hierarchy mapping, modes, constants, VCD timestamps or SAIF units, zero-delay vs timed traces and default propagation; compare matched work and per-block categories. [Chapter 14](../02_Power_and_Low_Power/14_Pre_Silicon_Power_Analysis_Workflow.md).
4. **A design passes static IR but fails dynamic IR. Explain and repair.** The DC solution captures resistive drop under a current map. Transient loads, decap, package impedance, clock/wake alignment and return paths determine dynamic Vmin. Use matched time-resolved currents; diagnose spatial/time hotspot, then choose local grid change, decap/damping or legal stagger; rerun voltage-aware STA and EM. [Chapter 15](../02_Power_and_Low_Power/15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md).
5. **How do IR drop and power relate without double counting?** The source sees its voltage and feed current; the load sees differential local VDD–VSS and its current. At DC the difference includes network I²R loss; transient storage adds endpoint energy differences. Cell activity/energy is voltage-dependent, so a simple ideal V² scaling is not a full-grid estimate. [Chapter 15](../02_Power_and_Low_Power/15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md).
6. **Zero average signed current; EM safe?** No. The mission, material/geometry and qualified polarity/recovery constraints matter; RMS heating and peak current are independent checks. Short-line/Blech exemptions are conditional and vias need actual sharing/crowding. [Chapter 16](../02_Power_and_Low_Power/16_EM_Electrothermal_and_Reliability_Signoff.md).
7. **Board power exceeds the gate report. How do you correlate?** Match rail reference, voltage, operating point, firmware, temperature, workload/ROI and completed work. Identify other rails, regulator input/output losses, package transport, instrumentation bandwidth/error and process variation. Separate the residual into measurement, workload, model and implementation hypotheses; do not absorb unknown differences into counter weights. [Chapter 17](../02_Power_and_Low_Power/17_Post_Silicon_Power_Characterization_and_Correlation.md).
8. **Your power ECO saves 10% watts but takes 12% longer. Ship it?** For unchanged work the energy ratio is 0.90×1.12=1.008; it spends 0.8% more energy and reduces throughput. Evaluate the explicit performance, peak-current, electrical, thermal and functional contracts before deciding. [Chapter 18](../02_Power_and_Low_Power/18_Chip_Power_Engineering_Closure_and_Case_Studies.md).

---

## Block Activity Power -- Estimation, Monitoring, and Management

*From [Block_Activity_and_Power.md](../02_Power_and_Low_Power/02_Block_Activity_and_Power.md)*

### Q1: "What does 'block activity power' mean to you?"

**A:** The activity-dependent component of a block's power: P = alpha\*C\*V^2\*f summed
over the block, where alpha is set by utilization. Concretely it shows up three ways:
at design time as the per-block/per-mode power matrix built from predicted activity; in
verification as measured activity (SAIF/emulation) annotated onto the netlist; in
silicon as activity-counter-based power proxies that firmware uses for capping, boost,
and attribution. The unifying skill is connecting utilization numbers to watts.

### Q2: "Your block's measured silicon power is 30% above the signoff estimate. Debug path?"

**A:** Bisect model vs reality. (1) Check leakage first: measure at idle with clocks
gated -- if idle power is high, investigate leakage, always-on and residual clock/control activity; verify the power state and measurement boundary. (2) If dynamic: compare assumed vs real activity -- read activity counters
during the failing workload; the most common cause is an activity assumption (e.g.,
40% utilization assumed, 75% real, or clock gating not engaging due to a software/
driver setting). (3) Check voltage: is AVS (adaptive voltage scaling) delivering the assumed voltage or running
the guardbanded default? (4) Check glitch: if signoff used zero-delay RTL (register-transfer level) activity,
datapath glitch power was underestimated -- compare against SDF (standard delay format) gate-level on a window.
(5) Only then suspect extraction/library model errors.

### Q3: "Why can't RTL simulation activity be trusted for peak-power signoff?"

**A:** Three gaps: testbenches don't represent real software phases (overestimate
sustained activity, underestimate true synchronized peaks); zero-delay RTL sim can't
produce glitches (underestimates datapath power 25-40% at advanced nodes); and short
sim windows miss the worst-case alignment of events (the real peak 10 us window comes
from emulation of actual workloads). Signoff practice: emulation-derived windows for
realistic peaks + synthetic power-virus vectors for the electrical worst case.

### Q4: "Design a mechanism for the OS to know each core's power consumption in real time."

**A:** Per-core digital power meter: select 5-10 microarchitectural events that
correlate with power (instructions issued by class, cache accesses, FP (floating-point) width usage,
clock-enabled cycles), compute a weighted sum per window in hardware, weights
characterized against measured power per V/f point, accumulate into an energy counter
(this is the RAPL-style (Running Average Power Limit) model). Expose via MSR/registers. Calibrate periodically
against rail telemetry. Discuss error sources: workload-dependent residual (~3-5%),
temperature effect on leakage (add T-sensor term), and aliasing if the window is too
long relative to workload phases.

### Q5: "What is a power virus and why do designers care?"

**A:** An adversarial workload maximizing simultaneous switching -- the realistic
ceiling of block activity. Designers care because it sizes the power delivery (VRM,
package current, grid IR at the di/dt event when it starts), validates throttle
mechanisms, and bounds the gap between TDP (thermal, sustained) and Pmax (electrical,
instantaneous). Production chips survive it via fast current-limit throttling, not by
provisioning cooling for it.

### Q6: "How would you reduce glitch power in a wide multiplier without touching frequency?"

**A:** Balance arrival times into reconvergent stages (synthesis path-balancing /
delay-equalization options), register-retime to shorten the deepest combinational
cloud, isolate operands so invalid cycles don't propagate garbage, consider
sign-magnitude or zero-byte-aware encodings if the data is biased, and ensure the
multiplier's inputs are clock-gated/held stable when results are unused -- glitches
scale with input arrival spread AND with how often inputs change uselessly. Verify with
SDF-annotated gate-level power on the same activity window before/after.

### Q7: "Average power meets budget but the chip still resets in the field. Where do you look?"

**A:** Peak phenomena that averages hide: di/dt droop on synchronized events (check
droop monitor logs / repeat with adaptive clocking disabled in a lab build), rush
current on a power-domain wake collapsing a shared rail, current-limit (EDC) throttle
misconfiguration, or a workload-correlated thermal hotspot (sensor grid too sparse to
catch it). The instinct "power problem = average power" is exactly what this question
screens out; the reaction-time hierarchy (ns droop / us rail / ms DVFS (dynamic voltage and frequency scaling) / s thermal)
gives the structured answer.

### Q8: "How do activity counters enable better DVFS than utilization alone?"

**A:** Utilization says busy/idle; counters say WHAT KIND of busy. A memory-bound phase
shows high stall counts and low issue counts -- frequency can drop with little
performance loss (performance is bandwidth-limited), saving V^2*f power. A
compute-bound phase shows the opposite, wanting max frequency. Modern governors
(hardware P-state / firmware) classify phases from counters and pick operating points;
the same logic at cluster scale drops accelerator clocks during communication phases of
training, or during memory-bound decode in LLM (large language model) inference serving.

### Q9: "A block is idle. Should it sleep? Walk me through the decision."

**A:** Compute the break-even time `T_be` from its power state machine: for a two-state
model `T_be = T_tr + T_tr*(P_tr - P_on)/(P_on - P_off)`, which reduces to just the wake
latency `T_tr` when wake power isn't inflated. Sleep only if the *expected* idle period
exceeds `T_be` -- below it you burn more wake-up energy than you save. Since you don't
know the idle length, a policy predicts it: a timeout (sleep after idle >= T_be; safe,
2-competitive per Karlin, but wastes the timeout window), a predictive governor (guess
from history, sleep immediately, risk over/under-prediction), or a stochastic MDP (Markov decision process) policy
(optimal for a modeled workload). Deeper states have larger T_be, so they need longer
idle gaps -- exactly what the Linux cpuidle menu/TEO governor does picking C-states.

### Q10: "Why are peak-power models useless for battery/energy, and what replaces them?"

**A:** Real workloads are idle-dominated -- most wall-clock time is spent between frames,
requests, or training steps, so total energy is dominated by idle residency and
transition costs, not the active peak. A peak (or even average-active) model ignores the
majority of the energy. The replacement is DPM (dynamic power management) modeling: a power state machine per block,
energy = `sum(residency_s * P_state,s) + sum(N_trans * E_trans)`, with a governor that
maximizes deep-state residency for idle gaps above break-even. On a CPU this is C-states +
package C-states driven by the PCU (power control unit); on an NPU (neural processing unit) it's per-tile clock/power gating scheduled
by the dataflow. You size cooling to peak, but you size *battery life* to this integral.

---

## Low Power Design -- The Complete Interview Bible

*From [Power_Reduction_Techniques.md](../02_Power_and_Low_Power/04_Power_Reduction_Techniques.md)*

### Q1: Derive P = alpha * C * V^2 * f from first principles.

**A:** Consider a node with load capacitance C. During a 0->1 transition, charge Q = CV flows from VDD through the PMOS (p-channel MOS transistor) to charge C. Energy from VDD = Q * VDD = CV^2. Of this, (1/2)CV^2 is stored in C, and (1/2)CV^2 is dissipated in the PMOS channel. During 1->0, the stored (1/2)CV^2 is dissipated in the NMOS (n-channel MOS transistor). Total energy per full cycle = CV^2, all dissipated as heat. With switching activity alpha (probability of 0->1 per clock) and clock frequency f, power = alpha * C * V^2 * f. This is exact regardless of transistor sizes (energy loss is intrinsic to charging a capacitor through a resistor).

### Q2: Why does leakage increase exponentially with temperature? Quantify it.

**A:** Sub-threshold leakage is I_sub = I_0 * exp(-Vth / (n * kT/q)). Temperature appears in two places: (1) the thermal voltage Vt = kT/q increases linearly with T, making the exponent less negative; (2) Vth decreases with T at about -1 to -2 mV/K, further reducing the exponent magnitude. Both effects increase leakage exponentially. Rule of thumb: leakage roughly doubles per 10C rise. From 25C to 125C (100C delta), leakage increases by 2^10 ~ 1000x. In practice, the increase is somewhat less (~100-300x) due to mobility reduction at high temperatures partially compensating, but it remains a dominant concern.

### Q3: Explain the difference between clock gating and power gating. When do you use each?

**A:** A clock gate suppresses clock pulses to idle registers. The registers keep their bits while powered, but leakage continues and unrelated inputs can still switch. This is useful for short, frequent gaps.

A power switch disconnects the main supply. Leakage falls, ordinary registers lose state and the block needs a wake sequence. Isolation and any retained state still require power. Choose power gating when leakage energy saved over the expected idle interval exceeds transition energy and the workload can tolerate wake latency.

### Q4: Size a header switch for a 2mm^2 domain with 200mA peak current.

**A:** Target IR drop budget: 5% of VDD = 5% * 0.8V = 40mV. Required switch resistance: R = V/I = 40mV / 200mA = 0.2 ohm. For a PMOS header in 7nm with R_per_um ~ 200 ohm*um: total width = 200/0.2 = 1000 um. With standard header cells of 10um width each: need 100 header cells. Distribute them uniformly along the VDD rail across the 2mm^2 domain. For rush current: C_domain ~ 20nF (10nF/mm^2), with 10us ramp time: I_rush = 20nF * 0.8V / 10us = 1.6mA (easily handled by 100 header cells). Use daisy-chain turn-on with 1us delay between groups of 10 cells.

### Q5: Explain sub-threshold slope and the Boltzmann tyranny. Why does it matter for low-power design?

**A:** Sub-threshold slope (SS) is the gate voltage change needed to reduce drain current by 10x: SS = n\*kT/q\*ln(10) = 60mV/decade minimum at room temperature (when n=1). This means to maintain a 10^6 Ion/Ioff ratio, we need Vth > 6 \* 60mV = 360mV. This sets a floor on VDD (need VDD > Vth + overdrive for adequate speed). Since P ~ V^2, this floor limits how low we can scale power. At 7nm, SS is typically 65-70 mV/decade. Novel devices like tunnel FETs (TFETs) and negative capacitance FETs (NCFETs) aim to break this 60mV/decade limit to enable lower VDD operation.

### Q6: What is GIDL and when does it matter?

**A:** GIDL (Gate-Induced Drain Leakage) occurs when the gate is at 0V and drain is at VDD, creating a strong electric field at the gate-drain overlap region. This field causes band-to-band tunneling -- electrons tunnel from the valence band to the conduction band, generating electron-hole pairs. GIDL matters in: (1) DRAM (dynamic random-access memory), where it discharges the storage capacitor (reduces retention time); (2) FinFET (fin field-effect transistor) devices with thin gate oxide and wrap-around gate (larger overlap area); (3) power-gated domains where header switches have high Vds when the domain is off. GIDL is typically 5-10% of total leakage but can be significant at low temperatures (where sub-threshold leakage drops but GIDL stays roughly constant).

### Q7: Describe the complete power-up sequence for a power-gated domain. Why does ordering matter?

**A:** Start with the outputs clamped. Turn on the power switches in stages to limit inrush current, then wait for the internal rail to reach power-good. Initialize non-retained logic and restore saved bits according to the retention cell’s reset and clock rules. Provide clock edges for any synchronous reset release. Check the output values before removing isolation and resuming requests.

Three checks explain the order. An early restore pulse may fail to transfer a bit. Asserting reset on a restored register can erase it. Releasing isolation before the outputs are valid can send a false request into a powered neighbor.

### Q8: What is UPF and how does it differ from RTL?

**A:** UPF (Unified Power Format, IEEE 1801) is a separate TCL-based specification that defines power intent: power domains, supply networks, power states, isolation, retention, level shifters, and power switches. RTL describes function; UPF describes how power is managed. RTL cannot express concepts like "this block can be powered off" or "these outputs need isolation when the domain is off." UPF is read by synthesis tools (to insert special cells), simulation tools (to model power-down behavior), and P&R (place and route) tools (to physically implement the power architecture). Without UPF, the tools would not know which cells need always-on supply, where to place header switches, or which outputs to isolate.

### Q9: Compare leakage reduction techniques: multi-Vt, power gating, and body biasing.

**A:** Multi-Vt: assigns HVT (high threshold voltage) to non-critical paths (5-10x leakage reduction for one adjacent-flavor step, 10-30x across the full LVT-to-HVT span, no area overhead, works always, standard flow). Power gating: turns off entire domains (nearly 100% leakage elimination when off, but requires isolation/retention/switches, only works for long idle periods). Body biasing: applies reverse body bias to increase Vth in idle mode (5-20x reduction, requires bias generators and distribution network, less effective in FinFET). Best practice: use multi-Vt always (baseline), add power gating for large blocks with long idle periods, use body biasing for fine-grain control in planar CMOS (complementary metal-oxide-semiconductor). In modern FinFET designs, multi-Vt + power gating is the dominant combination.

### Q10: How do you estimate the break-even time for power gating?

**A:** Divide total entry and exit energy by the difference between idle and sleep power, including any always-on overhead. For 10 nJ and 5 mW the block needs 2 µs fully asleep. Measure idle gaps from last completion to next request, subtract entry and wake time, then replay the proposed timeout. Reject settings that miss wake deadlines or consume more energy than staying clock-gated.

### Q11: Explain IR drop and its impact on timing. How is it analyzed?

**A:** IR drop is voltage reduction across the power distribution network (PDN) due to resistive losses. If VDD at a cell drops from 0.80V to 0.76V (50mV drop), the cell's delay increases because drive current is proportional to (VDD-Vth)^alpha. A 50mV drop at 0.8V could increase delay by 5-10%. Static IR drop uses average current; dynamic IR drop captures transient surges (e.g., at clock edges when thousands of FFs switch simultaneously). Dynamic IR drop can be 2-3x worse than static. Analysis tools (Voltus, RedHawk) take switching activity + PDN model and compute per-instance voltage, which is fed back to STA (static timing analysis) for timing derating. Worst-case dynamic IR drop determines if the PDN needs more straps, wider metals, or additional decoupling capacitance.

### Q12: What is the relationship between activity factor and different types of signals?

**A:** Clock signals: alpha = 1.0 (toggle every cycle by definition). Data signals: alpha = 0.05-0.3 (depends on workload, randomness). Address buses: alpha ~ 0.2-0.5 (depends on access pattern). Reset signals: alpha ~ 0 (toggle only at reset). For power estimation, clock network alpha=1.0 makes it the dominant dynamic power consumer (30-50% of total). This is why clock gating is the single most effective dynamic power reduction technique. Accurate alpha values require simulation with representative workloads; using default alpha=0.5 can overestimate power by 2-3x.

### Q13: How do high-k dielectrics reduce gate leakage? Explain with the EOT concept.

**A:** Gate leakage (tunneling) depends exponentially on oxide thickness: thinner oxide = exponentially more tunneling. But thinner oxide gives higher gate capacitance = better transistor control. High-k dielectrics (like HfO2, k\~25 vs SiO2 k\~3.9) provide the same capacitance with a physically thicker layer: C = epsilon\*k/T. EOT (Equivalent Oxide Thickness) = T_physical \* (3.9/k_highk). Example: 5nm HfO2 has EOT = 5\*(3.9/25) = 0.78nm. This gives the capacitance of a 0.78nm SiO2 gate but the tunneling barrier of a 5nm film, reducing gate leakage by 100-1000x. High-k was introduced at the 45nm node (Intel 2007) and enabled continued gate length scaling.

### Q14: What is thermal runaway and how do you prevent it in a design?

**A:** Thermal runaway is a positive feedback loop: leakage generates heat, heat increases temperature, higher temperature increases leakage exponentially. If the cooling system cannot remove heat fast enough, temperature rises until the chip fails. Prevention: (1) Design the PDN and package for adequate thermal dissipation (R_thermal * P_max < T_max - T_ambient); (2) Use on-chip temperature sensors (one per major block) feeding a Dynamic Thermal Management (DTM) controller; (3) DTM reduces frequency/voltage when temperature exceeds thresholds; (4) Hardware thermal trip circuit forces emergency shutdown above critical temperature (typically 125C junction); (5) At design time, perform thermal simulations to verify the power budget at worst-case workload doesn't exceed cooling capacity.

### Q15: Explain operand isolation with a concrete example showing power savings.

**A:** A 32-bit multiplier receives changing operands even when `valid` is low. If only a quarter of cycles carry useful data and unused products are ignored, try clamping both operands on invalid cycles.

```verilog
wire [31:0] a_gated = valid ? a : 32'd0;
wire [31:0] b_gated = valid ? b : 32'd0;
wire [63:0] product = a_gated * b_gated;
```

The multiplier stays quiet after its inputs settle to zero. Each transition into or out of an invalid burst still costs energy. Replay two traces with the same 25% valid duty, one with isolated valid cycles and one with long bursts. Compare internal activity, mux cost, path delay and energy per valid product. Check product equality on every accepted input.

### Q16: How does memory partitioning save power?

**A:** Banking a 64 KiB SRAM into eight 8 KiB banks can shorten bit lines and let seven banks stay inactive for a single access. A compiled 64 KiB macro may already use internal banks. Compare the compiler’s read and write energies at equal voltage, width and cycle time, then add external decoding, multiplexing and routing. Replay simultaneous requests to test whether bank conflicts reduce useful bandwidth.

### Q17: What are the challenges of near-threshold computing?

**A:** Operating at VDD near Vth (e.g., 0.4V with Vth = 0.35V): (1) Ion/Ioff ratio is very poor (~10-100x) making logic unreliable; (2) Process variation causes huge delay spread (Vth variation of +/-30mV at 3-sigma means some gates are super-threshold and others are sub-threshold simultaneously); (3) SRAM fails first (6T SRAM read/write margins collapse near Vth, need 8T or 10T cells); (4) Frequency drops to MHz range; (5) Leakage becomes comparable to dynamic power, so the energy advantage plateaus. Used in ultra-low-power applications (IoT — Internet of Things — sensors, biomedical) where throughput is not critical. Design requires wide timing margins, oversized transistors, and error-resilient architectures.

### Q18: Explain the difference between static and dynamic IR drop. Which is worse?

**A:** Static IR drop: caused by average DC current flowing through the resistive power grid. It's the steady-state voltage drop. Calculated as V_drop = I_avg \* R_mesh. Typically 10-30mV for a well-designed grid. Dynamic IR drop: caused by sudden current surges (e.g., when the clock edge triggers thousands of FFs switching simultaneously). The transient current causes both resistive drop (I\*R) and inductive voltage spikes (L\*dI/dt). Dynamic IR drop is typically 2-5x worse than static and can cause 50-100mV droops lasting a few hundred picoseconds. These droops slow down gates exactly when they need to switch, causing timing violations that static analysis misses. This is why dynamic IR drop simulation with realistic switching activity is mandatory for signoff.

### Q19: How does leakage scale across technology nodes?

**A:** Leakage per transistor increased dramatically from 180nm to 65nm due to: thinner gate oxide (more tunneling), shorter channels (worse DIBL (drain-induced barrier lowering)), lower Vth (needed to maintain speed as VDD scaled). At 45nm, high-k/metal gate reduced gate leakage significantly. At 22nm, FinFET reduced sub-threshold leakage (better electrostatic control, n closer to 1.0, steeper SS). However, total chip leakage continued to grow because transistor count increased faster than per-transistor leakage decreased. At 7nm, total leakage is ~45-50% of total power for a high-performance design, making leakage management (multi-Vt, power gating) mandatory, not optional.

### Q20: What power verification checks must pass before tapeout?

**A:** (1) UPF consistency: all domains defined, all crossings have level shifters and/or synchronizers; (2) Isolation completeness: every output of every switchable domain is isolated; (3) Retention coverage: all required state registers have retention; (4) Power-aware simulation: correct behavior during all power-on/off transitions; (5) Power grid EM clean: no metal wire exceeds electromigration current density limit; (6) Static IR drop < 5% VDD; (7) Dynamic IR drop < 10% VDD; (8) Rush current within package current limit; (9) Total power within thermal budget at worst-case workload; (10) Leakage power within budget at worst-case temperature; (11) No missing supply connections; (12) All power switches correctly sized and connected.

### Mid-Level Scenario Drills -- Debug Stories You Should Be Able to Tell

Interviews at the 2-5 year level shift from "derive the formula" to "here's a broken
chip/flow -- what do you do?" Practice narrating these five end-to-end.

#### Drill 1: Silicon power is 30% above the signoff estimate

```verilog
Structure the bisection:
1. Idle, clocks gated, nominal V/T -> measures LEAKAGE
   High? -> wrong corner assumption, hotter die than modeled, Vt-mix or
   body-bias misconfiguration, or a domain that never actually power-gates
   (check PMU state residency counters -- a driver holding a vote/wakelock
   on a power domain is the #1 real-world cause)
2. Fixed workload, compare dynamic component
   -> read activity counters: is real utilization what the model assumed?
   -> check CGE in silicon vs RTL estimate (enable telemetry / scan dumps)
   -> check AVS: is the chip running the fused worst-case voltage instead
      of the adaptive one?
3. Still unexplained -> glitch power (signoff used zero-delay activity?)
   or extraction/library model gap -- escalate with a gate-level rerun
   on the measured activity window.
Key behavior: never say "the estimate was wrong" without naming WHICH input
(leakage corner / activity / voltage / glitch) was wrong.
```

#### Drill 2: Chip resets when a big domain wakes up

```verilog
Hypothesis: rush current collapses the shared/parent rail.
Evidence to collect: correlation of resets with wake events; droop monitor
or PMIC undervoltage flags; does slowing the wake (longer switch staging,
trickle-first) make it disappear?
Fixes by layer: more daisy-chain stages / weaker trickle switches; stagger
wakes of multiple domains in firmware (never wake two big domains in the
same 10 us); add decap near the domain; raise parent rail slew headroom.
Signoff lesson learned: ramp-up dynamic IR sim must include the WORST
concurrent-wake scenario, not a lone domain on a quiet die.
```

#### Drill 3: Random single-bit state corruption after sleep/wake cycles

```verilog
Suspects in order:
1. RESTORE pulsed before VVDD stable at the far corner of the domain
   (worse cold: slower ramp) -> voltage detector placement / wake timer
2. Always-on rail droop during the gated period corrupting balloon latches
3. Retention FF library issue: min pulse width on SAVE/RESTORE violated by
   a derated corner
4. Isolation released one cycle early on a bus, letting X-garbage write
   a register file
Discriminator: does corruption pattern follow physical placement (far from
switch chain -> ramp issue) or logical structure (one bus -> sequencing)?
```

#### Drill 4: Leakage passes at signoff, fails 3x over budget in HTOL/burn-in

```verilog
Not a bug -- physics, if signoff corner was optimistic:
leakage doubles every ~10C and burn-in runs hot and high-V.
Check: which corner was the leakage budget defined at? (typical-25C
budgets with FF-125C silicon = 50-100x gap); IDDQ outliers may also be
defects (bridging faults), so separate population shift (process) from
tail outliers (defects). Fix forward: re-fuse AVS/RBB settings for the
hot condition, tighten the Vt mix in the next ECO, or re-negotiate the
budget at a defined corner.
```

#### Drill 5: DVFS transitions occasionally hang the system

```verilog
Classic causes:
1. Frequency raised before voltage settled (sequencing bug or PMIC
   settling-time mis-set for the new board's load) -> setup violations
2. Clock glitch during PLL relock because the divider switch wasn't
   glitch-free -> use a glitchless clock mux, switch to a safe clock
   during relock
3. Level shifter enable race on a domain whose neighbor changed voltage
4. The DVFS governor thrashing between two OPPs at kHz rate (control
   instability) -> add hysteresis/dwell time
Debug data: PMIC telemetry trace + PLL lock signals + last-OPP registers
captured on watchdog reset.
```

---

## Power Analysis and Signoff for Digital IC / ASIC Design

*From [Power_Analysis_and_Signoff.md](../02_Power_and_Low_Power/06_Power_Analysis_and_Signoff.md)*

### Q1: "Walk me through the complete power signoff flow for a tape-out."

**A:** (1) Run gate-level power analysis with post-route extracted SPEF (standard parasitic exchange format) and representative workload SAIF/VCD. Tool: PrimeTime PX or Voltus. Verify average power meets budget per domain. (2) Run static IR drop analysis (Voltus/RedHawk). Verify < 5% Vdd drop at all points. Fix by widening stripes or adding vias where violations occur. (3) Run dynamic IR drop analysis with VCD-based current waveform. Verify < 10% Vdd peak drop. Fix by adding decap cells in hotspot areas. (4) Run EM analysis. Verify all wires meet Jmax for 10-year lifetime at 105C. Widen any violating wires. (5) Feed IR drop map back into STA for voltage-aware timing closure (iterate with ECO (engineering change order) if timing fails). (6) Verify leakage at worst-case temperature corner (125C, fast process). (7) Verify thermal stability (no runaway). (8) Document all results and sign off.

### Q2: "Your dynamic IR drop is 15% (above the 10% spec). What do you do?"

**A:** (1) Identify the hotspot region (from IR drop map). (2) Add decoupling capacitor cells in nearby whitespace (filler cells with decap). (3) If insufficient whitespace, resize existing filler cells to decap fillers. (4) Increase power grid density in the hotspot: add more M7/M8/M9 stripes. (5) If the hotspot is at a clock edge (likely), consider clock skew to stagger switching times across the region. (6) Check if the workload is realistic -- if it's a stress test, the actual workload may have lower peak current. (7) As a last resort, add explicit decap macro cells (large MOS caps) but this costs significant area. Re-run dynamic IR drop after each fix to verify improvement.

### Q3: "Explain the difference between SAIF and VCD for power analysis. When do you use each?"

**A:** SAIF (switching activity interchange format) captures aggregate statistics (toggle count, time at 0/1) -- compact file, suitable for average power analysis only. Cannot do time-based or peak power analysis. VCD (value change dump) captures every transition with timestamps -- huge files (10-100 GB), but enables time-based power waveforms and peak power identification. Use SAIF for: average power estimation, power budgeting, comparing design alternatives. Use VCD/FSDB for: IR drop analysis (need current waveforms), peak power analysis, power integrity studies, identifying which clock edge causes worst-case current.

### Q4: "A design has 80% SAIF annotation coverage. Is this good enough for signoff?"

**A:** 80% is borderline. The unannotated 20% uses default toggle rates which can be wildly inaccurate. Investigate: if the unannotated 20% is in low-power blocks (configuration registers, rarely-used peripherals), the error is small and 80% may be acceptable. If the unannotated nets are in high-activity datapaths, the error could be large. Target: >90% annotation coverage for signoff. To improve: (1) run longer simulation to exercise more logic, (2) add directed tests for unannotated blocks, (3) use hierarchical annotation (block-level SAIF from unit-level simulation). At minimum, check that the unannotated nets contribute < 5% of estimated total power.

### Q5: "Derive the relationship between IR drop and timing."

**A:** Gate delay T_d ~ C_L * Vdd / (Vdd - Vth)^alpha. With IR drop delta_V, effective Vdd_eff = Vdd - delta_V. New delay: T_d' ~ C_L * Vdd_eff / (Vdd_eff - Vth)^alpha. The fractional delay increase: dT/T = [Vdd_eff/(Vdd_eff-Vth)^alpha] / [Vdd/(Vdd-Vth)^alpha] - 1. For small delta_V: dT/T ~ delta_V * [alpha/(Vdd-Vth) - 1/Vdd]. For Vdd=0.9V, Vth=0.3V, alpha=1.3: dT/T ~ delta_V * [1.3/0.6 - 1/0.9] = delta_V * [2.167 - 1.111] = delta_V * 1.056 per volt = 0.106%/mV. So 50mV IR drop causes ~5.3% delay increase.

### Q6: "What is electromigration and why is it worse at advanced nodes?"

**A:** EM is metal atom displacement by electron wind. Governed by Black's equation: MTTF (mean time to failure) = A * J^(-n) * exp(Ea/kT). At advanced nodes: (1) wire cross-sections are smaller (thinner metal, narrower width), so current density J increases for the same total current. (2) Copper grain boundaries become a larger fraction of the wire volume (grain boundary EM is worse). (3) Barrier metals consume a larger percentage of the wire cross-section. (4) Some foundries are moving to alternative metals (cobalt, ruthenium) for the thinnest layers, which have different EM characteristics. Mitigation: wider power stripes, more parallel vias, redundant paths, backside power delivery (larger cross-section wires dedicated to power).

### Q7: How long will a mixed-use battery last?

A 4,000 mAh battery supplies a nominal 3.7 V. The SoC draws 1.5 W for four active hours and 200 mW for twenty sleeping hours each day. Estimate the runtime and state the limits of the estimate.

**A:** Nominal battery energy is 4 Ah × 3.7 V = 14.8 Wh. The SoC budget is 1.5 W × 4 h + 0.2 W × 20 h = 10 Wh per day. That gives an optimistic 1.48 days at the average rate with no other loads or losses. Saving 50 mW in sleep would save 1 Wh daily, equal to saving 250 mW during active use. Measure the full device at the battery under that usage profile and include usable capacity at the specified cutoff before quoting runtime.

### Q8: "What is thermal runaway? How do you check for it?"

**A:** Thermal runaway occurs when increasing temperature causes more leakage, which causes more heating, in a positive feedback loop. To check: plot P(T) = P_dynamic + P_leakage(T) where P_leakage ~ 2^((T-25)/10), and Q(T) = (T-Ta)/Rth_ja on the same graph. If the curves intersect with dQ/dT > dP/dT at the intersection, the operating point is stable. If P(T) grows faster than Q(T) at all temperatures, there is no stable point and the chip will thermally run away. Modern checks: run power analysis at the signoff temperature, compute junction temperature, re-run power at the new temperature, iterate until convergence. If it diverges, the design has a thermal problem.

### Q9: "How does backside power delivery improve IR drop?"

**A:** Traditional front-side PDN shares the metal stack between power and signals. Top metals (M8/M9/M10) are thick and low-resistance but also carry signals. Backside PDN puts power rails on the wafer backside, accessible through nano-TSVs (nanoscale through-silicon vias). Benefits: (1) Power rails can be thicker/wider since they don't compete for routing space -> lower resistance -> lower IR drop (30-50% improvement). (2) Front-side metal can be thinner (less parasitic cap on signals) -> lower dynamic power. (3) More signal routing resource -> less congestion -> shorter wires -> lower wire power. Intel PowerVia (demonstrated at Intel 20A/18A) was the first production implementation.

### Q10: "Walk me through how you would debug a timing failure caused by IR drop."

**A:** (1) Run voltage-aware STA: import IR drop map from Voltus/RedHawk into PrimeTime. (2) Identify failing paths. (3) For each failing path, check which cells see the worst IR drop. (4) If IR drop is localized: add power stripes or decap in that region, re-extract, re-run IR drop and STA. (5) If IR drop is distributed: check overall power grid adequacy -- may need to increase stripe density globally. (6) Check if the power analysis workload is representative -- maybe the VCD shows an unrealistic worst case. (7) If the path barely fails: consider upsizing critical cells (more drive current compensates for lower Vdd) or swapping to LVT (low threshold voltage). (8) If all else fails: reduce frequency for that operating point or increase voltage (sacrifice power for timing).

### Q11: "What is the difference between peak power and average power? How do you analyze each?"

**A:** Average power is time-averaged over a workload window (mW or W). It determines thermal steady state and battery life. Analyzed using SAIF annotation (aggregate statistics). Peak power is the maximum instantaneous power within a short time window (typically 1-10ns). It determines worst-case IR drop, supply noise, and maximum current from the package. Analyzed using VCD/FSDB (time-resolved switching). Peak can be 3-5x average. Both must be within spec: average for thermal budget, peak for power grid integrity.

### Q12: "How do you budget power for an SoC you haven't designed yet?"

**A:** (1) Start with the total power envelope from the package thermal capability and battery requirements. (2) Allocate top-down based on architecture: CPU ~40%, GPU ~30%, modem ~10%, etc. (base on similar published products or previous generation scaling). (3) For each block, estimate using: published data (e.g., ARM provides power estimates for Cortex cores), historical data from similar blocks scaled by process/voltage/frequency, or high-level models (P = N_gates * alpha * C * V^2 * f). (4) Add margin: 10-20% for unknowns at early stage. (5) Track throughout design: refine at each milestone (RTL, synthesis, layout). (6) If bottom-up numbers exceed top-down budget: either optimize the block or negotiate a larger budget from the system team.

### Q13: "Explain why minimum-power analysis matters for voltage regulator design."

**A:** The voltage regulator must handle the full range from minimum to maximum load current. If max power = 5W at 0.9V (5.56A) and min power = 10mW (11mA), the regulator must: (1) be stable at both extremes (feedback loop must not oscillate), (2) handle the load transient when switching from min to max (requires output capacitance to prevent Vdd droop), (3) maintain voltage accuracy at very low load (some regulators have poor efficiency at light load). The min-to-max ratio (500:1 in this example) determines the regulator architecture (e.g., need a low-power mode for the regulator itself). Knowing min power accurately prevents over-design of the regulator.

### Q14: Does a small resistive drop clear the supply path?

A block draws 500 mA through 10 mΩ from bump to cell. The rail is 0.9 V with an illustrative 5% drop budget. Is the path acceptable?

**A:** The path loses $0.5\ \mathrm{A}\times10\ \mathrm{m}\Omega=5$ mV at that current, below the 45 mV budget. That checks only the stated resistance. Include shared segments and return-path rise before accepting the static result.

For a transient, suppose the entire 500 mA step passed through 100 pH in 100 ps. The inductive term $L\,di/dt$ alone would be 500 mV. That assumption equates the cell current step with the package current step. Local capacitance and the rest of the supply network change the waveform. Use the extracted network and switching trace to check the minimum voltage across the cell, then test whether local decoupling or staged activation improves it.

### Q15: "How do you determine the right amount of decap to add?"

**A:** (1) Run dynamic IR drop analysis without extra decap. Identify hotspots and measure the voltage droop depth and duration. (2) For each hotspot, estimate the charge deficit: Q = integral(I_demand - I_supply)dt during the droop event. The decap must supply this charge: C_needed = Q / delta_V_allowed. (3) Check available whitespace near the hotspot. If area allows, insert decap cells totaling C_needed. (4) Re-run dynamic IR drop. If still failing, try: placing decap closer to the demand (proximity matters), or increasing power grid density, or staggering clock edges. (5) Typical total decap: 5-15% of chip area. More is diminishing returns because wire resistance between decap and demand limits effectiveness at high frequency.

### Q16: "What is the impact of process corners on power analysis?"

**A:** Fast process (FF): lower Vth -> higher leakage (worst case for leakage power), higher drive current -> higher dynamic power at same frequency. Slow process (SS): higher Vth -> lower leakage, lower drive current -> need higher Vdd to meet frequency -> might increase dynamic power. Typical (TT): representative for average power reporting. For signoff, you need: FF corner at high temperature (125C) for worst-case leakage, TT corner at nominal conditions for average power budgeting, and SS corner for timing closure (which indirectly affects power through Vdd and frequency choices). Some companies analyze power at 3-5 corners to capture the full range.

---

## Power Fundamentals in Digital IC / ASIC Design

*From [Power_Fundamentals.md](../02_Power_and_Low_Power/01_Power_Fundamentals.md)*

### Q1: Estimate load switching power

A 28 nm design has ten million gates, an activity factor of 0.15, average switched capacitance of 1.2 fF per gate, a 0.9 V supply and a 500 MHz clock. What activity convention does your estimate assume?

**A:** If 0.15 counts charging events per cycle, the switched load estimate is $0.15\times12\,\mathrm{nF}\times0.9^2\times500\,\mathrm{MHz}=729$ mW. If it counts both transitions, the same calculation gives roughly 365 mW. Confirm the activity convention. Reconcile with a mapped power report, separating net switching, cell internal power, clocks and macros. Count each capacitance only once.

### Q2: When is doubling leakage every 10 °C a useful estimate?

**A:** In a simple subthreshold model the exponent contains $-V_{th}/(n kT/q)$. Rising temperature increases thermal voltage and typically lowers threshold voltage. Both raise current. The slope depends on the device and bias. Fit the log of leakage versus temperature from library points at fixed voltage and state. Doubling per 10 °C corresponds to a local slope of $\ln(2)/10$ per °C.

### Q3: "Explain why the energy per switching event is C\*Vdd^2, not 1/2\*C\*Vdd^2."

**A:** During 0->1 transition, Vdd delivers C\*Vdd^2 energy. Capacitor stores (1/2)\*C\*Vdd^2. The other half is dissipated in PMOS. During 1->0, the stored (1/2)\*C\*Vdd^2 is dissipated in NMOS. Per complete cycle: C\*Vdd^2 from supply, all dissipated as heat. The (1/2) factor appears only if you count a single transition. The activity factor definition determines which convention you use.

### Q4: "What is DIBL and how does it affect power?"

**A:** DIBL = Drain-Induced Barrier Lowering. In short-channel devices, Vds reduces the source-channel barrier, lowering effective Vth. Higher Vds -> lower Vth -> exponentially more subthreshold leakage. DIBL coefficient eta is ~50-100 mV/V in planar, ~20-30 mV/V in FinFET. This means at Vds=0.8V, effective Vth can be 40-80mV lower than at Vds=0V in planar devices, causing 3-10x more leakage. FinFET's superior electrostatics reduce DIBL significantly.

### Q5: "A chip has 2W leakage at 85C. Estimate leakage at 25C."

**A:** Assuming a doubling every 10 °C gives 2 W / 64 = 31.25 mW. Before using this in a standby budget, compare the leakage tables at 25 and 85 °C for the same process, voltage and logic states. Check SRAM retention separately. A single slope over 60 °C is a sensitivity estimate.

### Q6: "Why did the industry move to high-k dielectrics?"

**A:** SiO2 gate oxide had to be thinned to \~1.2nm at the 90nm node to maintain gate capacitance (and thus drive current) as channel lengths shrank. At this thickness, direct quantum mechanical tunneling caused gate leakage current of \~100 A/cm^2, making gate leakage comparable to subthreshold leakage. HfO2 (k\~22 vs 3.9 for SiO2) allows a physically thicker oxide (e.g., 4nm HfO2 \~ 0.7nm SiO2 equivalent) with the same capacitance, reducing tunneling current by \~100x. Intel introduced high-k/metal gate at 45nm (2007).

### Q7: "What is the stack effect and how does it help leakage?"

**A:** In series-connected transistors (e.g., NAND pull-down), when one transistor is off, the intermediate node floats to a voltage between 0 and Vdd. This causes the off transistor to have: (1) positive Vsb -> higher Vth via body effect, and (2) reduced Vds -> reduced DIBL. Both effects reduce leakage. A 2-stack reduces leakage by ~10x compared to a single transistor. 3-stack gives ~25-50x reduction. This is why NAND gates are preferred over NOR gates for low-leakage design (NMOS stack in NAND benefits from stack effect more than PMOS stack in NOR because PMOS has higher Vth already).

### Q8: "What fraction of switching power is due to glitches in a typical design?"

**A:** The share depends on operand correlation, delay imbalance and pulse filtering. Compare settled transitions with a timing-annotated waveform for identical inputs. Rank the excess by capacitance and internal energy. If most of the excess comes from the carry network, compare a mapped alternative at the same frequency. A high transition count alone cannot distinguish alternating data from glitches.

### Q9: "Compare leakage mechanisms: subthreshold vs gate vs junction vs GIDL. Which dominates when?"

**A:** Subthreshold current flows through an off channel. Gate tunneling crosses the dielectric, junction leakage crosses a reverse-biased junction, and gate-induced drain leakage rises with the field near the drain. Use device models at the relevant voltage, state and temperature to rank them. A node name alone does not specify the ranking.

### Q10: "Explain forward vs backward SAIF annotation."

**A:** Forward annotation: simulate RTL, dump SAIF at RTL level, then map net names from RTL to gates during power analysis. This requires name mapping (can be lossy). Backward annotation: tools read the gate-level netlist, generate a "SAIF template" with gate-level net names, you simulate the gate-level netlist (or annotated RTL) and fill in the template. Backward is more accurate because net names match exactly. Forward is faster because RTL simulation is much faster than gate-level simulation.

### Q11: "How would you estimate the power of a block you haven't designed yet?"

**A:** (1) Use a similar block from a previous project as a reference and scale by gate count, activity, Vdd, and frequency. (2) Use high-level estimation: P = alpha * N_gates * C_avg * Vdd^2 * f, where N_gates and C_avg come from synthesis estimates or published data. (3) For memory-dominated blocks, estimate memory macro power from datasheets and add logic power. (4) Industry rules of thumb: ARM Cortex-A class cores are ~100-300 mW/GHz at 7nm; DSP (digital signal processor) blocks are ~50-100 mW/GHz; always-on domains target < 1 mW.

### Q12: "What is the difference between average power and peak power? Why do both matter?"

**A:** Average power (mW over a workload period) determines thermal steady state and battery life. Peak power (instantaneous maximum, often over a 1-10ns window) determines: (1) worst-case IR drop on the power grid (V_drop = I_peak * R_grid), (2) Ldi/dt noise on the supply, (3) maximum current the package must deliver. Peak can be 3-5x average. Both must meet specs: average for thermal/battery, peak for supply integrity.

### Q13: "If you reduce Vdd by 10%, what happens to dynamic power, leakage, and frequency?"

**A:** Holding frequency, capacitance and activity fixed gives 0.9² = 0.81 of the original switching power. Check whether the slower library corner at the lower voltage still closes timing and whether the memories can operate there. Use characterized leakage and the new runtime to compute energy per job. If the frequency must fall, a nominal 19% power saving may miss the deadline.

### Q14: "Why is clock power so high?"

**A:** Clock toggles every cycle (activity factor = 1.0, vs 0.05-0.2 for data). Clock networks are heavily buffered (thousands of buffers in clock tree) with large drive strengths. Clock wires run long distances across the chip with significant wire capacitance. In a typical SoC the clock network itself is 20-35% of dynamic power, rising to 35-50% once the clock inverters inside every flip-flop are counted — say which you mean, because the two figures get quoted interchangeably. This is why clock gating is the single most impactful power reduction technique.

### Q15: "What is the minimum energy point (MEP) and why does it exist?"

**A:** The minimum-energy point is the feasible operating point with the least energy per completed job. Sweep qualified voltage and frequency pairs, include leakage during the full execution time and measure memory and platform energy. At low voltage a longer runtime can outweigh lower switching energy. Exclude points that violate timing, memory limits or the service deadline.

### Q16: "Explain the power-performance-area (PPA) trade-off at the cell level."

**A:** A larger cell (wider transistors) has: more drive current -> faster (better P), but more capacitance -> more switching power (worse P), and more area (worse A). Multi-Vt: LVT is faster (better performance) but leaks ~10-30x more than HVT (worse leakage power), at the same area. Sizing: upsizing a cell on the critical path improves timing but increases its capacitance and the capacitance it presents to its driver. The optimization is a constrained problem: minimize power subject to timing constraints, using cell sizing and Vt assignment as the primary levers.

---

## Power Reduction Techniques for Digital IC / ASIC Design

*From [Power_Reduction_Techniques.md](../02_Power_and_Low_Power/04_Power_Reduction_Techniques.md)*

### Q1: How much clock power can a gate save?

A block has 5,000 flip-flops at 1 GHz, each with an 8 fF clock pin on a 0.8 V supply. Estimate the savings if gating suppresses 75% of the pulses.

**A:** The clock pins draw an estimated 25.6 mW before gating. Suppressing 75% of the pulses at those pins saves 19.2 mW. At 100 gates drawing 10 µW each, 18.2 mW remains before routing and enable logic. Confirm the 75% figure is weighted by gated capacitance. Compare identical traces after CTS and verify that the enable checks still pass.

### Q2: "Why must you reduce frequency before voltage when scaling down?"

**A:** If you reduce voltage first while still running at high frequency, the gate delay increases (Td ~ Vdd/(Vdd-Vth)^alpha). If the new delay exceeds the clock period, setup time violations occur, causing functional failures (wrong data captured by flip-flops). Reducing frequency first ensures that even at the slower voltage, all timing constraints are met. The reverse applies when scaling up: increase voltage first to provide timing headroom for the higher frequency.

### Q3: "Explain the difference between isolation types and when to use each."

**A:** Choose the clamp from the receiving protocol. Clamp active-high `valid` low to suppress transfers. Drive an active-low request high to keep it inactive. An address of zero can still be a legal address, so clamping an address alone does not block a transaction. Use a hold function only when the last value remains safe throughout shutdown. Check the clamp and its supply in every legal power state.

### Q4: "Design a power-up sequence for a CPU core with retention. What happens if you get the order wrong?"

**A:** Keep outgoing signals isolated. Turn on the power switches in stages and wait for power-good. Restore the retained state with the clock and reset conditions specified for the cell. Initialize non-retained logic, supplying clock edges if reset release is synchronized. Verify that the core drives valid outputs, then release the clamps and resume traffic.

If RESTORE arrives too soon, the destination latch can miss its saved bit. If the clamp opens too soon, a neighbor can interpret an uninitialized `valid` as a request. If a functional edge arrives during restore, the register can capture its data input instead of its saved value.

### Q5: Estimate leakage across threshold-voltage options

A design has five million gates at 0.75 V. HVT, SVT, LVT and ULVT cells account for 80%, 15%, 4% and 1% respectively. Assume leakage currents of 1, 5, 25 and 100 nA per gate at 25 °C. What is the total leakage power?

**A:**
```text
HVT:  4.0M * 1nA   = 4.0 mA
SVT:  0.75M * 5nA  = 3.75 mA
LVT:  0.2M * 25nA  = 5.0 mA
ULVT: 0.05M * 100nA = 5.0 mA
Total: 17.75 mA × 0.75 V = 13.3125 mW at 25 °C

Sensitivity only, assuming one doubling per 10 °C
85 °C − 25 °C = 60 °C, or six doublings
13.3125 mW × 64 = 852 mW at 85 °C

ULVT share at 25 °C = 5 / 17.75 = 28.2%
```

Use a hot-corner leakage report to identify low-threshold cells on paths with spare timing margin. Try footprint-compatible replacements, then rerun setup, hold, slew and leakage across modes. The assumed six doublings cannot substitute for that report.

### Q6: "What is the stack effect? Quantify its leakage reduction."

**A:** When NMOS transistors are stacked in series (like a NAND gate), and one transistor is OFF, the intermediate node floats to a voltage Vm (typically 50-200mV). This causes: (1) the OFF transistor has positive Vsb, increasing its Vth by gamma*delta (maybe 30-50mV), (2) the OFF transistor has reduced Vds (only Vm instead of Vdd), reducing DIBL. Combined: 2-stack reduces leakage by ~5-10x vs single transistor. 3-stack: ~15-30x. This is why NAND gates leak less than equivalently-sized inverters, and why 4-input NAND gates are sometimes used in non-critical paths for leakage reduction.

### Q7: "Compare power gating header vs footer switches."

**A:** A header disconnects the positive rail. A footer disconnects the ground return. Compare the available switch cells at equal current and permitted voltage loss. Check body connections, always-on references, sleep leakage and the return path through neighboring domains. Verify that the control voltage fully turns the selected device off.

### Q8: "How does AVS save power compared to fixed DVFS?"

**A:** DVFS uses a fixed voltage for each frequency point, designed for the worst-case silicon (slowest chip). Fast silicon runs at unnecessary high voltage. AVS measures actual silicon speed (via ring oscillator or critical path monitor) and reduces voltage until just meeting timing. Typical savings: 50-100mV on fast silicon. For Vdd=0.9V, saving 75mV reduces dynamic power by 1-(0.825/0.9)^2 = 1-0.840 = 16%. This adds up across billions of chips. Apple, Qualcomm, and all major mobile SoC vendors use AVS.

### Q9: "What determines the minimum power gating block size? When is power gating not worth it?"

**A:** Overhead: switch cells (~3-5% area), isolation cells (per output signal, ~1 gate each), retention FFs if needed (~2x area each), control logic, design/verification effort. Break-even: if the block's leakage savings during sleep exceeds the overhead. For a tiny block (100 gates), the switch/isolation/control overhead exceeds the leakage savings -- not worth it. Rule of thumb: power gating is beneficial for blocks > ~10K gates that are idle > 50% of the time. The minimum idle time for break-even depends on the power-up energy cost (charging internal capacitance).

### Q10: "Explain operand isolation. Give an example where it saves significant power."

**A:** Operand isolation freezes the inputs of a combinational block when its output is not needed, preventing useless toggling. Classic example: a CPU with an ALU (arithmetic logic unit) and a multiplier behind a result MUX. When the instruction is ADD, the multiplier inputs should be frozen (AND-gated with the MUL select signal) to prevent the multiplier from burning dynamic power computing an unused result. For a 64-bit multiplier that consumes 15mW and is used only 20% of cycles: savings = 0.80 * 15 = 12 mW. Synthesis tools can do this automatically with pragmas or automatic operand isolation inference.

### Q11: "What is the energy overhead of power-gating on/off transitions?"

**A:** Each power-on event requires charging the internal decoupling capacitance from 0 to Vdd: E_charge = C_int * Vdd^2 (just like switching energy). For C_int = 10nF, Vdd = 0.8V: E = 10e-9 * 0.64 = 6.4 nJ. If the domain sleeps for T_sleep and saves P_leak during sleep: break-even when P_leak * T_sleep > E_charge. For P_leak = 10 mW: T_sleep_min = 6.4nJ / 10mW = 640 ns. So if the block sleeps for less than ~640ns, it's not worth power-gating (you spend more energy on the transition than you save). This sets the minimum granularity of power gating decisions.

### Q12: "Compare DVFS, clock gating, and power gating in terms of power savings, granularity, and latency."

**A:**

| Aspect        | Clock Gating       | DVFS               | Power Gating         |
|---------------|--------------------|--------------------|----------------------|
| Saves         | Dynamic (clock)    | Dynamic (Vdd^2*f)  | Leakage + dynamic    |
| Granularity   | Per-register group | Per-voltage-domain  | Per-power-domain     |
| Latency       | 0 cycles           | 10-100 us          | 5-50 us + restore    |
| Overhead      | ~5% area (ICGs)    | PMIC, PLL, LDO     | Switches, ISO, ret   |
| When to use   | Always (free win)  | Workload varies     | Block fully idle     |

### Q13: "What is near-threshold computing and why is it energy-efficient?"

**A:** Near-threshold computing operates at Vdd ~ Vth (0.3-0.5V). Dynamic energy drops as Vdd^2 (huge savings: (0.4/0.9)^2 = 0.20 -> 80% less). But speed drops dramatically (circuit is ~10x slower). Energy per operation: E = P * T = C*Vdd^2 (dynamic, same per op) + P_leak * T_op. At very low Vdd, T_op is huge and leakage energy dominates. The minimum energy point (MEP) is typically at Vdd ~ Vth. Below MEP, total energy actually increases. Near-threshold is ideal for energy-constrained, latency-tolerant applications: IoT sensors, biomedical implants, always-on wake-up circuits.

### Q14: "How do you handle clock gating for multi-bit registers that span different enable conditions?"

**A:** If bits [31:16] have enable A and bits [15:0] have enable B, the synthesis tool inserts two separate ICG cells. If bits [31:24] share enable A and bits [23:0] have enable B, you get two ICGs with different fan-out. The tool optimizes by grouping FFs with the same enable into one ICG (up to max_fanout). Sometimes restructuring RTL to align enable boundaries with byte/word boundaries improves CGE. The -minimum_bitwidth constraint prevents insertion of ICG for very small groups (e.g., a single FF) where the ICG power overhead exceeds the savings.

### Q15: "A 7nm chip runs at 2GHz, 0.75V. You need to reduce power by 30% without changing the design. What do you do?"

**A:** First specify throughput, latency and which rail the 30% target covers. If dynamic power is 80% of the baseline, reducing frequency by 30% at unchanged voltage saves only 24% of total power under constant activity. Sweep the existing qualified operating points and replay the same workload. If none meets both the power and throughput targets, report the shortfall with the limiting path or resource. An arbitrary lower voltage is not a qualified operating point.

### Q16: "Explain retention register timing requirements in detail."

**A:** The SAVE signal must be pulsed AFTER the last clock edge (so all FFs have valid data) and BEFORE power is removed. The SAVE pulse width must meet the shadow latch setup and hold time (typically 200-500ps minimum pulse width). The RESTORE signal must be pulsed AFTER power is stable (voltage within 90-95% of nominal) and BEFORE the first functional clock edge. RESTORE also has minimum pulse width requirements. Between SAVE and RESTORE, the shadow latch must retain data on the always-on supply -- any voltage droop on the always-on rail can corrupt retained state. The always-on supply must remain stable within ~10% of nominal throughout the power-gated period.

### Q17: "Emulation shows 35% CGE where architecture predicted 80%. Walk me through your debug."

**A:** First separate structural ICG coverage (% FFs behind an ICG -- if this is low, synthesis settings or RTL coding style are the problem) from CGE (% cycles gated -- if coverage is high but CGE is low, the ENABLES are weak). Then rank ICGs by wasted clock power (fanout x %enabled) and inspect the top offenders: valids that free-run regardless of downstream readiness, recirculation muxes the tool failed to extract (often due to reset-priority coding), missing module-level gating so the upper clock tree toggles even when leaf ICGs gate, and over-fine ICGs whose own overhead exceeds savings. Also confirm the workload: CGE measured on a busy benchmark says nothing about idle power. Fixes: qualify enables at the source, recode enable patterns, add hierarchical ICGs from FSM-idle signals. Verify the fix shows up as reduced CLOCK TREE power, not just register power.

### Q18: "Explain the clock-gating check in STA. Why does a plain AND gate fail it?"

**A:** A bare AND passes an enable change during the clock’s high phase, which may shorten the pulse. In a positive-edge ICG the internal low-transparent latch closes on the rising edge. The external enable can change after the hold interval while the latch is closed. Inspect the actual library setup and hold arcs, expand both clock paths in STA, then check pulse widths at sinks.

### Q19: "Compare a board PMIC, an integrated buck (FIVR), and a digital LDO (DLVR) for per-core DVFS."

**A:** Board PMIC (power management integrated circuit): efficient (85-92%) but slow (10-100 us) and one rail feeds many cores -- voltage is set by the most demanding core. FIVR: on-die buck with package inductors, ~us transitions, per-domain rails, but inductor cost/area and conversion loss. DLVR (Intel Core Ultra: per P-core, per E-core cluster, per ring): a digital linear regulator -- nanosecond-class response and very fine granularity, but linear efficiency = Vout/Vin, so it only wins when shaving a small delta off the shared rail; a bypass mode shorts it when the core needs full voltage. The architectural point: per-core regulation converts the (V_shared - V_needed) gap on every idle/slow core into real power savings, which a single rail can never capture.

### Q20: "A voltage droop event happens in 5 ns. Your firmware DVFS loop runs every millisecond. Reconcile."

**A:** Power management is a reaction-time hierarchy: ns-scale first droop is handled by circuits -- on-die droop detectors plus adaptive clock stretching (AMD: DLL-based phase insertion; IBM POWER9 adaptive clocking) that lengthen the clock period through the droop, plus local decap; us-scale is the regulator's control loop and load-line; ms-scale is firmware DVFS adjusting the operating point; seconds-scale is thermal management. Each layer exists because the faster phenomenon cannot wait for the slower controller. The payoff of the ns layer is guardband recovery: without it you carry a permanent ~50 mV margin (~11% dynamic power at 0.9V) for an event that occurs rarely and lasts tens of ns.

### Q21: "An 8MB L2 is idle 60% of the time. Which SRAM mode do you use and why not the deeper one?"

**A:** Sixty percent idle could mean many single cycles or a few milliseconds. Build a gap histogram per independently controlled bank or way. For each supported macro mode subtract entry and exit costs and test the first-access penalty. For shutdown include dirty write-back, invalidation and refill. Replay the selected policy and check both energy and tail hit latency.

### Q22: "Describe a leakage-recovery ECO and three ways it can go wrong."

**A:** Post-route, swap positive-slack cells to higher-Vt footprint-compatible variants (PrimeTime fix_eco_power -> ICC2/Innovus ECO; or Innovus optPower -postRoute), iterating with incremental STA; typically 20-50% leakage reduction for free. Failure modes: (1) swapping to exactly-zero slack leaves nothing for OCV (on-chip variation) updates and aging -- BTI (bias temperature instability) raises Vt over life, so end-of-life paths fail; (2) corner blindness -- a swap that closes at the nominal corner violates at the low-voltage corner where HVT delay blows up, or busts the high-temp leakage budget; (3) touching the wrong cells -- clock network cells (skew shift) or clock-gate enable paths (tight checks). Also watch max_transition: HVT variants have weaker drive, and a legal-timing swap can still create a slew violation downstream.

### Q23: How can a nanosheet process offer several threshold voltages?

An undoped gate-all-around channel leaves little space between stacked sheets for extra gate metal. How can the device designer adjust the threshold?

**A:** An interfacial dipole in the gate stack can shift the effective work function and hence the threshold voltage. Changing sheet width also changes drive strength, a separate design choice. For leakage recovery, start with the cell variants actually available in the target library. Try a higher-threshold variant on a path with slack and recheck delay, slew and leakage at the required corners.

### Q24: Why can synchronized training stress a shared supply?

Can independent voltage and frequency control on each accelerator enforce a rack-level power ramp limit?

**A:** A collective operation can bring many accelerators to the same execution boundary. If they resume computation together, the sum of their current steps can exceed the rack’s ramp limit even when each device stays within its own power cap.

Align device telemetry with a rack input trace and mark collective completion. If the peaks coincide, compare staggered work release or coordinated ramp limits against the original schedule. Check both the worst input ramp and training throughput. Local energy storage can supply brief peaks, but its recharge also appears in the input trace.

---

## Low-Power Architecture and Domain Partitioning

*From [Low-Power Architecture and Domain Partitioning](../02_Power_and_Low_Power/03_Low_Power_Architecture_and_Domain_Partitioning.md)*

### Q1: "Distinguish power, voltage, and clock domains. Must their boundaries align?"

**A:** A power domain groups logic with one on/retention/off fate. A voltage domain groups logic that shares a voltage or operating-performance-point schedule. A clock domain groups sequential logic with a defined synchronous clock relationship. They are independent axes and need not align one-to-one. For example, four independently power-gated CPU cores can share one voltage rail and one synchronous clock source while using four clock-gating branches. Align boundaries when it reduces cost, but preserve only the independent control that has workload value.

### Q2: "How do you decide whether a block deserves its own power domain?"

**A:** Start from use-case residency distributions, not RTL hierarchy. The benefit is leakage reclaimed while the block is truly off. Subtract transition energy, retention/AON leakage, switch and isolation overhead, wake-latency cost, interface quiescence cost, physical fragmentation, and verification states. A good boundary combines long independent idle intervals, meaningful leakage, a small interface cut, defined state reconstruction, simple dependencies, and a feasible physical voltage area. If no product mode uses the independence, merge it.

### Q3: "Can several power domains share one voltage domain? Give a real design reason."

**A:** Yes. Per-core power gating may let idle CPU cores turn off independently while all active cores share one regulator and DVFS point. Separate power domains capture independent idle residency; one voltage domain avoids four regulators, extra rails, level shifters, and many voltage-state combinations. Power fate and voltage schedule are different decisions.

### Q4: "What information belongs in a domain-boundary matrix?"

**A:** For every source-to-sink connection record source/sink power, voltage, clock, and reset domains; legal availability/voltage combinations; isolation direction and safe clamp; level-shifter direction/range; CDC/RDC protocol; retained or reconstructed state; AON power requirements; outstanding-transaction quiescence; cell location policy; and transition assertions. This prevents teams from checking power, voltage, and clocks independently while missing the composed protocol.

### Q5: "Why is isolation insufficient when powering down a DMA engine?"

**A:** Isolation makes an electrically invalid output safe after shutdown; it does not complete or cancel transactions already accepted by memory or the interconnect. The PMU must first stop new requests, drain or abort outstanding transactions using a defined protocol, checkpoint any required state, then isolate and remove power. Otherwise the system can hang waiting for a response or later observe a duplicated/partial operation even though every pin was correctly clamped.

### Q6: "What belongs in the always-on domain, and why should it remain small?"

**A:** It needs the PMU, wake detectors, reset/power-good conditioning, required timers/real-time clock, isolation/switch/save/restore controls, AON repeaters, and the complete path that carries a wake event. It remains small because every AON gate leaks in the deepest state and can never benefit from power gating. The design rule is minimal but complete: no optional datapath, but no missing segment of the wake/sequencing path.

### Q7: "How do DVFS and clock domains interact during an operating-point transition?"

**A:** Voltage determines the maximum safe frequency, so the controller coordinates a voltage domain with its clock domain(s). Scale down by reducing frequency before voltage. Scale up by raising voltage, waiting for the regulator/power-good condition, and only then increasing frequency. Interfaces must remain correct if neighboring domains use different OPPs, and STA must cover each legal source/sink voltage-frequency combination.

### Q8: "What artifacts should be frozen before the UPF or CPF file becomes implementation input?"

**A:** Use-case/mode table with residency and wake limits; instance-to-power/voltage/clock/reset-domain map; dependency graph and AON root; supply/regulator/OPP table; retained-state policy; legal state and transition graph; boundary matrix; PMU entry/exit sequence including timeouts; preliminary floorplan/switch feasibility; quantitative benefit/cost per independent domain; and verification coverage plan. UPF/CPF records these decisions—it should not invent them.

---

## UPF/CPF Power-Intent Specification and Flow

*From [UPF/CPF Power-Intent Flow](../02_Power_and_Low_Power/05_UPF_and_CPF_Power_Intent.md)*

### Q1: "What is UPF and why can't you capture power intent in RTL?"

**A:** UPF (IEEE 1801) is a TCL-based format that specifies power domains, supply networks, power states, and low-power cell insertion strategies. RTL describes WHAT the circuit does functionally, not HOW it is powered. You cannot express "this block can be powered off" or "these registers retain state" in Verilog/VHDL. UPF separates power intent from function, allowing the same RTL to be implemented with different power strategies and enabling all EDA (electronic design automation) tools to consume a single, consistent power specification.

### Q2: "Walk me through writing UPF for a design with two power-gatable blocks."

**A:** (1) create_power_domain for each block and the top-level always-on domain. (2) create_supply_net for VDD (always-on) and switched supply nets. (3) create_power_switch for each gated domain mapping VDD to VDD_switched. (4) set_isolation on outputs of each gated domain with appropriate clamp values. (5) set_isolation_control with the control signal and sense. (6) If retention needed: set_retention and set_retention_control. (7) set_level_shifter if voltage domains differ. (8) add_power_state for each supply set. (9) create_pst and add_pst_state for legal state combinations. See the complete example in Section 3.

### Q3: "What is the difference between isolation and level shifting?"

**A:** Isolation handles the ON/OFF power state transition -- it clamps outputs to a known value when the source domain is powered off. Level shifting handles VOLTAGE DIFFERENCES between domains that are both on but at different voltages. You might need BOTH: a combined isolation-level-shifter cell that can clamp when the source is off AND level-shift when it is on at a different voltage. Some cell libraries have combo cells (ISO+LS) to save area.

### Q4: "How does power-aware simulation differ from regular RTL simulation?"

**A:** Ordinary four-state RTL simulation can already produce `X` for an uninitialized register. It does not automatically model a supply turning off. In a power-aware simulation, UPF describes how a supply state affects the associated logic, retention and isolation. For example, a switched source may become `X` while the isolation cell must still drive `valid=0`. Check the signal at the receiver during shutdown and verify that the saved state returns before the interface resumes.

### Q5: "Explain supply set handles and successive refinement."

**A:** Supply set handles are abstract placeholders for {power, ground} connections. An IP (intellectual property) block's UPF uses handles (PD.primary.power, PD.primary.ground) without naming actual physical nets. At SoC integration, the integrator connects these handles to real supply nets. This allows the IP to be reused in different SoCs with different supply topologies. Successive refinement: write high-level UPF at RTL (domains, strategies), refine at synthesis (cell types, constraints), refine again at physical design (switch placement, grid design). Each stage adds detail without rewriting previous stages.

### Q6: "What are the most common UPF bugs you've seen?"

**A:** (1) Missing isolation on qualified outputs (signal that goes through AND gate before leaving domain -- still needs isolation). (2) Wrong clamp value: active-low control clamped to 0 (asserted) instead of 1 (deasserted). (3) Missing level shifter on cross-voltage paths. (4) Incorrect power sequence: isolation after power-off instead of before. (5) No always-on buffers for clock/control signals inside gated domain. (6) Retention restore before voltage is stable. (7) Forgetting that combinational paths through a gated domain also need isolation (not just registered outputs).

### Q7: "What is a power state table (PST) and why is it important?"

**A:** The PST defines all LEGAL combinations of power states across domains. Example: it is legal for CPU to be ON and PERI to be OFF, but it is ILLEGAL for TOP to be OFF while CPU is ON (because CPU depends on TOP for bus fabric and interrupts). Tools use the PST to: (1) verify that the power management FSM (finite state machine) only generates legal state transitions, (2) analyze power at each state, (3) verify that isolation/retention is properly handled for each transition. Missing a legal state in the PST means tools won't check it; including an illegal state means tools might allow an invalid configuration.

### Q8: "How do you handle a signal that goes from domain A through domain B to domain C, where B can be powered off?"

**A:** This is a "feed-through" signal. When domain B is off, the signal path through B is broken (buffers in B are dead). Options: (1) Route the signal AROUND domain B (bypass at the top level). (2) Use always-on buffers in domain B for the feed-through path (mark in UPF as always-on elements). (3) If the signal is not needed when B is off, isolate at both the A->B and B->C boundaries. Option 2 is most common: the feed-through signal uses always-on buffers so it works regardless of B's power state.

### Q9: "Explain the difference between UPF 1.0 and UPF 2.0."

**A:** UPF 1.0 uses direct supply net connections (connect_supply_net to domain). UPF 2.0 introduces supply SETS (abstract bundles of power+ground) with HANDLES. This enables: (1) successive refinement (abstract at IP, concrete at SoC), (2) cleaner expression of multi-rail designs, (3) supply expressions for power states (voltage-based state definitions), (4) better IP delivery model. UPF 2.0 also improved the power state table mechanism and added explicit support for retention supply specification.

### Q10: "What Liberty attributes must a retention register have?"

**A:** `retention_cell` attribute identifying the save/restore mechanism. `pg_pin` with `pg_type : backup_power` for the always-on supply pin (VDDAO). `retention_pin` attributes on the SAVE and RESTORE pins indicating their function and active level. The cell must have timing arcs for save and restore operations (setup/hold of data to save edge, minimum pulse width of save/restore). The `power_down_function` attribute must correctly describe behavior when the primary supply is off.

### Q11: "How do you verify that ALL cross-domain signals have proper isolation or level shifting?"

**A:** (1) Static UPF checking tools (VC LP, Conformal LP) automatically trace all signals crossing domain boundaries and flag any that lack isolation or level shifting. (2) Power-aware simulation: signals without isolation show X propagation. (3) Manual review: generate a cross-domain signal list from synthesis and review each one. (4) Formal verification: some tools can formally prove that no X can reach an always-on domain under any power state sequence. Best practice: run static checks early (at UPF creation time) and continuously during design.

### Q12: "What is the role of the power management unit (PMU) and how does it relate to UPF?"

**A:** The PMU is the hardware block that generates the control signals referenced in UPF: sleep_n (power switch control), iso_en (isolation control), save/restore (retention control). The PMU implements the power state machine (transitions defined by the PST). UPF specifies WHAT should happen (which domain, which cells); the PMU implements WHEN and HOW the transitions occur. The PMU itself must be in the always-on domain. Its design must match the sequencing requirements implied by the UPF (e.g., isolation before power-off, restore after power-up).

### Q13: "Can two domains with different power states share combinational logic?"

**A:** No. Every gate belongs to exactly one power domain and is powered by that domain's supply. If a combinational cone spans two domains, it must be split: each portion is in its own domain, with isolation at the boundary. In practice, synthesis handles this by replicating logic or inserting isolation at the appropriate point. If you WANT shared logic between domains that can independently power down, put the shared logic in the always-on domain with its own power supply.

### Q14: "How do you handle UPF for an IP block that you receive as a hard macro?"

**A:** The IP vendor should deliver: (1) an abstract UPF model describing the IP's power domains and supply requirements, (2) Liberty (.lib) with power pin definitions (pg_pin attributes), (3) LEF (library exchange format) with power rail locations. The SoC integrator writes top-level UPF that: creates supply nets and connects them to the IP's supply ports, defines isolation for signals crossing between the IP and the rest of the SoC, and includes the IP's power states in the system PST. If the vendor doesn't provide UPF, you must reverse-engineer the power structure from the .lib and documentation.

### Q15: "Explain how UPF handles retention for a design where only 10% of flip-flops need retention."

**A:** Use selective retention with the -elements flag:

```tcl
set_retention CPU_RET \
    -domain PD_CPU \
    -elements {cpu_core/reg_file cpu_core/pc_reg cpu_core/status_reg} \
    -retention_power_net VDD \
    -retention_ground_net VSS
```

Only the specified registers are replaced with retention variants. The other 90% remain standard flip-flops and lose state when powered off. After power-up, the retained registers have their saved values; the non-retained registers must be re-initialized (via reset or software). This saves ~90% of the retention area and always-on leakage overhead compared to retaining all FFs. The trade-off is longer wake-up time (need to re-initialize the non-retained state).

### Q16: "Compare UPF and CPF. Would you maintain both as golden files?"

**A:** UPF is the Unified Power Format standardized as active IEEE 1801; CPF is the Common Power Format published through the Si2 Low Power Coalition and remains in established flows. Both describe domains, supplies/modes, isolation, level shifting, retention, and switching, but their abstraction and command models are not line-by-line interchangeable. Choose the format/version qualified across the project's tools, IP, and foundry flow. Never hand-maintain two golden files: govern one, derive the other if required, then compare domain membership, supplies/states, special-cell scopes/counts, transition behavior, power-aware simulation, and equivalence.

### Q17: "Walk through the end-to-end power-intent flow and name the exit criterion at each stage."

**A:** (1) Architecture freezes domains, supplies, modes, boundary matrix, retained state, and sequences. (2) Intent authoring declares them; exit on clean syntax/semantics and complete scope/connectivity reports. (3) Power-aware RTL simulation corrupts off logic and exercises every legal transition; exit on assertions and state/transition coverage. (4) Synthesis inserts/maps isolation, level shifters, retention, AON, and switch structures; exit with zero unexplained unmapped strategies. (5) Low-power equivalence proves source+intent against netlist+intent. (6) P&R realizes voltage areas, power grids, switches, special-cell placement, and AON routing; exit on rail/placement/connectivity checks. (7) Post-route MMMC STA and structural/power-aware checks cover all legal modes. (8) Signoff closes power, IR drop, electromigration, and thermal results with full artifact/version provenance.

---

## Design check

Re-evaluate delay and the achievable operating frequency. A missed deadline can invalidate an energy comparison even when energy per transition falls.

← [Architecture](01_Architecture_and_PPA_Questions.md) · [All chapters](../reference/Contents.md) · [RTL and verification](03_Frontend_RTL_and_Verification_Questions.md) →
