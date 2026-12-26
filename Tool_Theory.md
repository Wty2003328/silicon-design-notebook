# How the tools work

[Home](README.md) · [Learning path](Start_Here_Learning_Path.md) · [Subject index](Index.md)

A tool report is an answer to a particular question. Start with the smallest case you can solve on paper. If the report disagrees, check the inputs, the model and the measured boundary before changing the design.

**Try it.** [Run ten small models](#ten-experiments-you-can-repeat) from circuit simulation to test and bring-up. Each experiment changes one input and checks a prediction. No EDA installation is needed.

## One design, four different questions

| Question | Model and method | What a pass leaves open |
|---|---|---|
| Can a word be lost? | Unroll the [buffer and reference queue](lab/README.md) and search for a mismatch | Behavior beyond the checked bound |
| Can this circuit use fewer gates? | Cut and rewrite a [Boolean graph](04_Synthesis/01_Synthesis_and_Optimization.md), then map it | Timing and area in a real library |
| Can the layout carry the traffic? | Assign [routing resources](05_Backend_Physical_Design/06_Routing_and_Parasitic_Extraction.md) and penalize congestion | Legal pin access and extracted delays |
| Can both registers sample safely? | Propagate minimum and maximum arrivals through a [timing graph](06_Signoff/01_STA.md) | Missing modes, wrong exceptions and unmodeled variation |

Use the chapter links below to find a worked example. For each one, change a single assumption and predict what the tool will report. The methods describe representative algorithms. Commercial implementations can use different heuristics.

## Fundamentals

- [How a circuit simulator advances time](00_Fundamentals/01_CMOS_Fundamentals.md#how-a-circuit-simulator-advances-time) — Step size and voltage error.
- [Why a synthesizer compresses partial products](00_Fundamentals/03_Adders_and_Multipliers.md#why-a-synthesizer-compresses-partial-products) — Reducing three bits of weight 8.
- [What a discrete-event kernel schedules](00_Fundamentals/05_SystemC_and_TLM.md#what-a-discrete-event-kernel-schedules) — Delta cycles and channel updates.

## CPU

- [How to prune an architecture search](01_Architecture_and_PPA/01_CPU_Architecture/00_Design_Methodology/01_CPU_Workloads_Performance_and_DSE.md#how-to-prune-an-architecture-search) — Three latency–energy candidates.
- [How a predictor learns from a trace](01_Architecture_and_PPA/01_CPU_Architecture/02_Frontend_and_Prediction/01_Branch_Prediction_Deep_Dive.md#how-a-predictor-learns-from-a-trace) — Four branches and a shared predictor entry.
- [How a cache model classifies misses](01_Architecture_and_PPA/01_CPU_Architecture/04_Cache_Hierarchy/01_Cache_Microarchitecture.md#how-a-cache-model-classifies-misses) — Three references and two colliding lines.
- [Where simulated cycles come from](01_Architecture_and_PPA/01_CPU_Architecture/08_Simulation/01_gem5.md#where-simulated-cycles-come-from) — One load and an overlapping add.

## GPU

- [How an occupancy calculator finds a limit](01_Architecture_and_PPA/02_GPU_Architecture/01_Core_Architecture/02_SIMT_Scheduling_and_Occupancy.md#how-an-occupancy-calculator-finds-a-limit) — Register and shared-memory limits.
- [What a GPU trace can predict](01_Architecture_and_PPA/02_GPU_Architecture/04_Simulation/01_GPU_Simulators.md#what-a-gpu-trace-can-predict) — A timing-dependent spin loop.

## NPU

- [How a compiler chooses a tile](01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/01_Tensor_Tiling_and_Data_Movement.md#how-a-compiler-chooses-a-tile) — Two tiles with different transfer costs.
- [How an array simulator exposes bubbles](01_Architecture_and_PPA/03_NPU_Architecture/04_Simulation/01_Accelerator_and_NPU_Simulators.md#how-an-array-simulator-exposes-bubbles) — An output buffer stalls an idle engine.

## SoC and chiplets

- [How a controller chooses the next DRAM command](01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/02_Shared_Memory/01_DDR_Controller.md#how-a-controller-chooses-the-next-dram-command) — A younger hit delays precharge.
- [How a deadlock checker turns routes into a graph](01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/02_Routing_Flow_Control_and_Deadlock.md#how-a-deadlock-checker-turns-routes-into-a-graph) — A cyclic wait across three resources.
- [Why trace replay and a live model disagree](01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/06_Simulation/01_DRAM_Simulators.md#why-trace-replay-and-a-live-model-disagree) — Trace replay versus a dependent client.

## Power

- [How an activity engine propagates probability](02_Power_and_Low_Power/02_Block_Activity_and_Power.md#how-an-activity-engine-propagates-probability) — A signal and its complement.
- [How power intent changes the design graph](02_Power_and_Low_Power/05_UPF_and_CPF_Power_Intent.md#how-power-intent-changes-the-design-graph) — An active-low interrupt during shutdown.
- [How a power estimator fits coefficients](02_Power_and_Low_Power/12_Architectural_and_RTL_Power_Modeling.md#how-a-power-estimator-fits-coefficients) — Two event counts that move together.
- [How an analysis tool turns activity into watts](02_Power_and_Low_Power/14_Pre_Silicon_Power_Analysis_Workflow.md#how-an-analysis-tool-turns-activity-into-watts) — From one million charges to milliwatts.
- [How the static rail solver builds its matrix](02_Power_and_Low_Power/15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md#how-the-static-rail-solver-builds-its-matrix) — Two parallel supply paths.
- [How temperature and resistance couple](02_Power_and_Low_Power/16_EM_Electrothermal_and_Reliability_Signoff.md#how-temperature-and-resistance-couple) — Temperature-dependent heating.
- [How to align measurements with a model](02_Power_and_Low_Power/17_Post_Silicon_Power_Characterization_and_Correlation.md#how-to-align-measurements-with-a-model) — Ambiguous alignment of periodic bursts.

## RTL and verification

- [What a crossing checker can infer](03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md#what-a-crossing-checker-can-infer) — Two toggles inside one sample interval.
- [Why a waiver needs a functional argument](03_Frontend_RTL_and_Verification/07_Lint_CDC_RDC_Signoff.md#why-a-waiver-needs-a-functional-argument) — A scan-mode clock mux.
- [What a constraint solver samples](03_Frontend_RTL_and_Verification/08_OOP_and_Randomization.md#what-a-constraint-solver-samples) — Eight legal tuples and unequal class weights.
- [How a temporal assertion runs](03_Frontend_RTL_and_Verification/09_Assertions_and_Coverage.md#how-a-temporal-assertion-runs) — One response satisfies two requests.
- [What a bounded model checker asks](03_Frontend_RTL_and_Verification/12_Formal_Verification.md#what-a-bounded-model-checker-asks) — Ten steps against a reference queue.

## Synthesis

- [How Boolean rewriting and mapping interact](04_Synthesis/01_Synthesis_and_Optimization.md) — The same function under two deadlines.
- [How constraints choose edge pairs](04_Synthesis/02_Constraints_SDC.md#how-constraints-choose-edge-pairs) — Checking both edges of a multicycle path.
- [How characterization finds a constraint](04_Synthesis/03_Standard_Cell_Libraries_and_Characterization.md#how-characterization-finds-a-constraint) — Bracketing a setup limit.
- [How incremental optimization ranks a repair](04_Synthesis/04_Synthesis_Flow_and_QoR_Closure.md#how-incremental-optimization-ranks-a-repair) — Local gain and upstream delay.
- [How estimated wire delay enters synthesis](04_Synthesis/05_Physical_Synthesis_and_Design_Planning.md#how-estimated-wire-delay-enters-synthesis) — A long wire around a macro.

## Physical design

- [How a noise engine filters aggressors](05_Backend_Physical_Design/02_Signal_Integrity_Reliability.md#how-a-noise-engine-filters-aggressors) — Overlapping switching windows.
- [How an analytical placer moves cells](05_Backend_Physical_Design/04_Placement_Legalization_and_Optimization.md#how-an-analytical-placer-moves-cells) — Twelve excess sites in a crowded bin.
- [How a clock-tree builder selects branches](05_Backend_Physical_Design/05_Clock_Tree_Synthesis.md#how-a-clock-tree-builder-selects-branches) — Unequal branch latencies.
- [How congestion changes a route](05_Backend_Physical_Design/06_Routing_and_Parasitic_Extraction.md#how-congestion-changes-a-route) — Two nets compete for a single track.

## Signoff

- [How a timer propagates arrival and required times](06_Signoff/01_STA.md) — A capture shift changes both margins.
- [How automatic test pattern generation finds a vector](06_Signoff/02_DFT_and_ATPG.md#how-automatic-test-pattern-generation-finds-a-vector) — One stuck-at fault and a masking input.
- [Why two layout checks see different errors](06_Signoff/03_Physical_Verification_DRC_LVS.md#why-two-layout-checks-see-different-errors) — A legal-width bridge creates a short.

## Manufacturing

- [Why mask preparation moves drawn edges](07_Manufacturing_and_Bringup/01_Fabrication_Process.md#why-mask-preparation-moves-drawn-edges) — Modeling a line-end correction.
- [How a package model predicts rail noise](07_Manufacturing_and_Bringup/02_IC_Packaging.md#how-a-package-model-predicts-rail-noise) — Loop inductance under a load step.
- [How a tester searches a voltage boundary](07_Manufacturing_and_Bringup/03_Tapeout_and_Post_Silicon_Bringup.md#how-a-tester-searches-a-voltage-boundary) — Searching a voltage boundary.

## Engineering practice

- [What an access-policy checker proves](08_Cross_Cutting_Engineering/01_Hardware_Security_Architecture.md#what-an-access-policy-checker-proves) — Two writes to the same protected register.
- [How a fault campaign earns a coverage claim](08_Cross_Cutting_Engineering/02_Functional_Safety_and_Reliability_Engineering.md#how-a-fault-campaign-earns-a-coverage-claim) — Eight unresolved outcomes in a sample campaign.
- [How a build system decides what to rerun](08_Cross_Cutting_Engineering/03_Design_Methodology_and_EDA_Infrastructure.md#how-a-build-system-decides-what-to-rerun) — Changing a library while keeping the RTL.
- [How a register generator resolves simultaneous updates](08_Cross_Cutting_Engineering/04_IP_Reuse_Integration_and_Register_Automation.md#how-a-register-generator-resolves-simultaneous-updates) — A simultaneous hardware set and software clear.

## Ten experiments you can repeat

Read the rows on paper or run [models.py](lab/models.py) with Python 3.10 or newer. It uses only the standard library. From the repository root, run `python lab/models.py`. Each line prints the result of a checked example. The program stops if the computed result disagrees with its expected answer.

**Start with the router.** Net 1 already uses the direct edge from S to T. It has capacity one. A second net can take the direct edge at cost 3 or go through X at cost 2 + 3. The routing pass permits temporary overflow. What penalty makes the second net prefer X?

```mermaid
flowchart LR
    S((S)) -->|3 plus penalty| T((T))
    S -->|2| X((X))
    X -->|3| T
```

The two paths tie when the penalty is 2. Above 2, the detour is cheaper. To test the boundary without changing the checked examples, open an interactive session from the repository root with `python -i lab/models.py`. Enter the following expressions after the printed checks.

```python
>>> route(1)
(4, ('S', 'T'))
>>> route(3)
(5, ('S', 'X', 'T'))

```

The code settles nodes in increasing accumulated cost. Once the target is settled, no unfinished route with nonnegative edge costs can beat it. A full router must also choose which nets to rip up, update congestion across passes, connect multiple pins and obey geometry rules. This experiment isolates one shortest-path decision.

| Model | Predict before entering the expression | Check your reasoning |
|---|---|---|
| Circuit integration | `rc_charge(2)` instead of `rc_charge(1)` | Two half steps give 0.556 V. The exact voltage is 0.632 V. Solving each discrete equation exactly still leaves integration error. |
| Architecture search | `frontier({"A": (8, 5), "B": (9, 6), "C": (10, 3)})` | Minimize time and energy. A beats B on both. C uses less energy than A, so it survives until a 9 ms deadline excludes it. |
| Cache misses | `classify([0, 2, 0], 2)` and then `classify([0, 1, 0], 2)` | The last reference changes from a conflict miss to a hit. Only the first pair of distinct blocks competes for the same direct-mapped line. |
| Static rail drop | `rail([(1, 0.1)], 0.2)` | Removing one of the two identical paths doubles the drop from 10 to 20 mV at fixed load current. |
| Response checking | `response_windows([4, 5], [6], consume=True)` | A shared response can satisfy overlapping one-to-two-cycle assertion windows. If each response retires exactly one request in order, the second request is still outstanding. |
| Library mapping | `map_interrupt(80, 10, 20, 120)` and then change 120 to 130 | The minimum-area feasible cover changes from two gates to OA21. The cell delays stay fixed in this experiment. |
| Routing | `route(4)` | The direct cost rises to 7. The two-edge detour still costs 5. |
| Test generation | `list(detecting_vectors(0))` | For an internal AND output stuck low, only 110 excites the fault and avoids masking by the final OR. The script enumerates eight vectors. Production ATPG searches for assignments without listing the entire space. |
| Voltage test | `bracket(700, 740, lambda mv: mv >= 717, 5)` | A synthetic monotone device ends with a failure at 715 mV and a pass at 720 mV. Repeated, inconsistent results would call the search assumption into question. |
| Register generation | `sticky_bit(0, 1, 1)` | Hardware set and software clear coincide. The result is 1 with set priority and 0 with clear priority. The interface specification must choose. |

Use `exit()` to leave the session. Pick one row and record what could invalidate the model. For example, a real power grid redistributes current across many nodes, so a local path removal can change other branch currents.

## What to bring to review

Give the input revision, units, constraints, algorithm or abstraction, one prediction, the actual result and the discrepancy you still cannot explain. Distinguish a hand calculation, a model prediction, a measured result and a formal claim. The [evidence standard](Research_Depth_and_Evidence_Standard.md) gives the full checklist.
