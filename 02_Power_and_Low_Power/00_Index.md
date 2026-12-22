# 02 · Power and Low-Power — Folder Index

*Cross-cutting track: power is budgeted from workloads, partitioned at architecture, captured as power intent, implemented in synthesis/backend, and verified through signoff.*

This is the first of the two cross-cutting tracks — the other is [08 · Cross-Cutting Engineering](../08_Cross_Cutting_Engineering/00_Index.md). Nothing in this folder is a stage in the flow. Power is decided at architecture, spent in RTL, built in the backend, and proved at signoff, and a decision taken in any one of those places constrains all the others. That is why the eighteen pages are numbered as a track rather than distributed into the stage folders that consume them. Chapters 01–11 establish the mechanisms and overview; Chapters 12–18 reconstruct the work of a chip power engineer across the full lifecycle.

The foundational track answers eight questions; the specialist sequence then makes the model, measurement, electrical signoff, and closure workflows reconstructable:

- **Where does the power actually go, and which term does a proposal move?** — the physics and the budget (01).
- **Where does the switching activity in that budget come from?** — the workload, and how it becomes a number you can defend (02).
- **What may turn off together, share a voltage, or share a clock?** — the partition, which is an architecture decision (03).
- **Which mechanism attacks which term, and what does each cost?** — the lever map and its implementations (04, 05, 07, 08).
- **How is any of it proved rather than asserted?** — signoff (06).
- **What do I actually type?** — the RTL that spends the levers one keystroke at a time (09).
- **How do I prove the power intent, not just describe it?** — power-aware verification (10).
- **Which of these levers pays in *my* machine?** — CPU, GPU, and NPU compared (11).

Chapters 09–11 are the low-power RTL implementation and proof layer of the foundational track. 01–08 answer *what is true about power*; 09–11 answer *what a front-end engineer does about it on Monday morning* — write the gated RTL, verify the intent, and know which lever the architecture in front of them actually rewards. Chapters 12–18 extend from modeling to qualified physical checks and silicon correlation: 12 fits the models, 13 establishes their electrical primitives, 14 produces the activity/power evidence, 15 solves rail integrity, 16 closes reliability/thermal/test cases, 17 reconciles silicon measurements, and 18 integrates the full workflow. The sequence is a dependency guide, not a universal organizational chart.

```mermaid
%%{init: {"flowchart": {"defaultRenderer": "elk", "nodeSpacing": 55, "rankSpacing": 55, "htmlLabels": false}}}%%
flowchart TD
    P1["01 · Power Fundamentals<br/>three currents, the V lever,<br/>the leakage lever, EDP"]:::phys
    P2["02 · Block Activity and Power<br/>where alpha comes from:<br/>glitch, annotation, power virus"]:::phys
    P3["03 · Low-Power Architecture<br/>power / voltage / clock domains,<br/>regulators, always-on"]:::arch
    P4["04 · Power Reduction Techniques<br/>the lever map: gating, DVFS,<br/>multi-Vt, memory, encoding"]:::arch
    P5["05 · UPF and CPF Power Intent<br/>the machine-readable contract<br/>the tools consume"]:::mech
    P7["07 · Power Gating, Retention,<br/>and Wake Sequencing<br/>the switch and the sequence"]:::mech
    P8["08 · Runtime Power Management<br/>and AVFS<br/>the controller that decides"]:::mech
    P6["06 · Power Analysis and Signoff<br/>budget closure, IR/EM,<br/>peak, thermal"]:::sign
    P9["09 · RTL Low-Power Design<br/>and Coding<br/>enables, gating trees,<br/>data gating, drills"]:::impl
    P10["10 · Power-Aware Verification<br/>and UPF Checking<br/>static, PA sim, formal,<br/>PA-GLS, the UPF lab"]:::impl
    P11["11 · Low Power in CPU,<br/>GPU, and NPU<br/>which lever pays<br/>in which machine"]:::impl
    P1 --> P2
    P1 --> P3
    P1 --> P4
    P2 --> P3
    P3 --> P4
    P3 --> P5
    P3 --> P7
    P4 --> P7
    P5 --> P7
    P5 --> P8
    P7 --> P8
    P2 --> P6
    P7 --> P6
    P8 --> P6
    P4 --> P9
    P3 --> P11
    P4 --> P11
    P9 --> P10
    P5 --> P10
    P7 --> P10
    P8 --> P10
    P9 --> P11
    P10 --> P11
    classDef impl fill:#fbcfe8,stroke:#be185d,color:#000
    classDef phys fill:#bae6fd,stroke:#0369a1,color:#000
    classDef arch fill:#bbf7d0,stroke:#15803d,color:#000
    classDef mech fill:#e5e7eb,stroke:#4b5563,color:#000
    classDef sign fill:#fde68a,stroke:#b45309,color:#000
```

The arrows are dependency, not schedule. The three that people most often reverse are worth naming. **03 precedes 07 and 08** because a switch fabric and a controller can only be built for boundaries that already exist — deciding to gate a block is an architecture decision, and building the gate is not. **07 precedes 08** because the controller's timing budget is made of the sequence's numbers: a policy that does not know the wake latency cannot decide whether sleeping is worth it. And **02 precedes 06** because signoff annotates activity rather than inventing it; a peak-power number with no workload behind it is not evidence.

## Pages

| # | Page | Coverage | Read it when |
|---|------|----------|---|
| 01 | [Power Fundamentals](01_Power_Fundamentals.md) | The three ceilings — thermal, delivery, energy — and why power is the binding constraint; the $P=\alpha C V_{DD}^2 f + V_{DD}I_{leak}$ split with the short-circuit term derived rather than quoted; the four leakage mechanisms including GIDL, the stack effect, subthreshold swing, and the leakage–temperature law; a worked clock-tree budget; $V_{DD}$ as the master lever and the near-cubic DVFS law; energy per op, the minimum-energy point, EDP and $ED^2$; frequency versus parallelism and why computing went wide; the four-lever reduction map | You are about to claim something "saves power" and need to say which term it moves, or you need a defensible watt figure for a block |
| 02 | [Block Activity and Power](02_Block_Activity_and_Power.md) | What the activity factor $\alpha$ actually is; vectored versus vectorless, and probability propagation through logic; why temporal and spatial correlation make the estimate hard; glitch power quantified rather than mentioned; component decomposition from $\alpha$ to block power; the architectural → RTL → gate → SPICE fidelity ladder; the occupancy-to-$\alpha$ conversion the whole flow rests on; VCD, FSDB, and SAIF annotation mechanics and their coverage question; power-virus construction as a method rather than advice; the on-die power proxy that estimates activity after tape-out | Someone asks where your $\alpha$ came from, or a power number in your report has no workload behind it |
| 03 | [Low-Power Architecture and Domain Partitioning](03_Low_Power_Architecture_and_Domain_Partitioning.md) | Why power, voltage, and clock domains are three different questions; the inputs that must exist before a boundary is drawn; power-domain and voltage-domain partition strategy with their cost models evaluated numerically instead of described; the regulator section — LDO, buck, switched-capacitor, and integrated voltage regulator, with what each costs and when it is the wrong choice; clock-gating partition; the domain signature that co-partitions the axes; a repeatable workflow and a worked SoC partition; power-aware DFT as a partition constraint; failure patterns and the architecture handoff checklist | You are drawing block boundaries and "what may turn off together" has not yet been answered |
| 04 | [Power Reduction Techniques](04_Power_Reduction_Techniques.md) | The reduction map: five terms and the levers that move each; clock gating and data gating; DVFS as a lever on $V_{DD}^2 f$; power gating as the map entry whose circuit now lives in 07; multi-$V_t$ and body bias against busy leakage; memory as the densest, idlest, leakiest structure — where a read's energy goes, what banking buys, and what each sleep mode costs to leave; bus and operand encoding against capacitance and activity; the residency spectrum and how the levers interact | You have a power gap to close and need to know which lever attacks which term, at what cost, and which two cancel each other |
| 05 | [UPF/CPF Power-Intent Flow](05_UPF_and_CPF_Power_Intent.md) | Power intent as a specification orthogonal to function; power domains and supply sets; isolation, level shifting, and retention each derived from the corruption it prevents; the power state table as the artifact that collapses the state explosion into a verification contract; UPF versus CPF as a choice of one governed source of truth; the end-to-end flow from architecture to signoff; §10 is the UPF language itself as a working file, read line by line; simulation semantics and where an X comes from; successive refinement and the Liberty side; a CPF walkthrough and a failure catalogue | You must hand a power architecture to tools, or read a UPF file somebody else wrote and trace an X back to a missing strategy |
| 06 | [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) | What signoff must prove and why the accuracy ladder exists; average versus peak, vectored versus vectorless; top-down budget allocation and bottom-up closure; peak power, the simultaneous-switching factor, and regulator sizing; power integrity as one impedance problem; static IR drop as the resistive floor and dynamic IR drop as the transient that actually fails silicon; decap tiers and their time constants; electromigration and the Blech length; voltage-aware STA where integrity meets timing; corners and the margin-versus-pessimism trade; thermal with an RC model, $di/dt$, and backside power; power-aware DFT, capture IR drop, and the test-mode number that costs yield | You have to sign something — or explain why a block that passed timing fails at speed on real silicon |
| 07 | [Power Gating, Retention, and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) | Switch topology — header, footer, MTCMOS — and the virtual rail it creates; sizing the switch fabric from a droop budget; fine-grain versus coarse-grain; switch placement; rush current and the two-stage daisy-chained turn-on; break-even residency in both its energy and latency forms; retention-flop topologies and what the checkpoint policy should actually retain; the always-on domain and always-on routing; isolation cells and how a clamp value is chosen rather than defaulted; level shifters at gated boundaries; the complete power-down and power-up sequences edge by edge; what gating does to characterization, STA, CTS, IR/EM, and DFT; a failure catalogue of what reaches silicon | A block in your design is going to be switched off, and something has to come back correctly and on time |
| 08 | [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) | The power-management unit as hardware, with every interface named; power state machines and the power state table as the FSM must obey it; the quiescence handshake derived from first principles and mapped onto AMBA Q-Channel and P-Channel; what clock and reset do *inside* a transition; the software interface — ACPI C- and P-states, Arm PSCI, Linux `cpuidle`; DVFS as a control loop, with governors; race-to-idle versus crawl-to-deadline and the worked interior optimum that is neither; AVS and AVFS as guardband recovery, in millivolts and watts; droop and adaptive clocking; thermal management; granularity and the multi-agent problem; telemetry; verifying power sequences | The mechanisms all exist and nothing is deciding when to use them — or a part inside its power budget throttles anyway |
| 09 | [RTL Low-Power Design and Coding](09_RTL_Low_Power_Design_and_Coding.md) | What the RTL engineer actually owns ($\alpha$, and weakly $C$) and why no downstream tool can recover it; the five families of enable and the three properties every enable must have — correctness, coverage, arrival; the clock-gating coding canon, the ten patterns that break ICG inference, and the project wrapper with its DFT and reset contracts; designing the three-level gating tree instead of accepting the tool's leaves, with the break-even arithmetic per level and a worked GPU sub-module plan; data gating as mask, latch-hold, or register-hold and how to choose; memory access shaping and the GPU register file; encoding and structural choices; the measurement loop that turns claims into evidence; what gated RTL does to STA, CTS, DFT, CDC, and equivalence checking; a fourteen-entry failure catalogue, a review checklist, eleven coding drills with full SystemVerilog solutions, and five numeric worked problems | You have to *write* the low-power RTL, or explain in an interview exactly how a good enable is found and what it costs downstream |
| 10 | [Power-Aware Verification and UPF Checking](10_Power_Aware_Verification_and_UPF_Checking.md) | The nine claims a power-aware verification plan must prove, each mapped to the method that proves it; the four-method stack — static UPF checks, PA simulation, formal, PA gate-level — and the exact boundary of each; the static rule classes and how to read a violation in four layers; building the PA testbench: power agent, PST predictor, retention scoreboard, X monitor, supply probes, and randomized power sequences; isolation verified through its four independent questions, with the clamp value treated as a protocol decision; level shifting and why RTL simulation structurally cannot see it; retention verified with a scoreboard and its negative test; sequence and PST verification in both directions; the X-debug cookbook with a worked session; the coverage model and its four axes; a bindable checker library; what changes at each implementation stage; a fifteen-entry failure catalogue; and a complete worked UPF lab on a GPU texture slice with three injected bugs | You have to prove the power intent rather than describe it — or debug an X, a hang on wake, or a corrupted register after a power cycle |
| 11 | [Low Power in CPU, GPU, and NPU](11_Low_Power_in_CPU_GPU_and_NPU.md) | The five workload properties that decide which lever pays, and the two laws that follow — predictability converts clock gating into scheduled gating, replication converts a design cost into a bargain; per-engine power decompositions for a CPU core, a GPU shader core, and an NPU; the CPU's deep-idle ladder, its gating structures, and speculation as a waste term the others do not have; the GPU treated in depth — replication as the structural fact, the register file as *the* structure, the four-level gating hierarchy with its owners and timescales, the memory system, and what a GPU sub-module low-power RTL job actually involves day to day; the NPU's determinism, sparsity and precision levers, dataflow reuse, and the always-on duty-cycled case; the three machines compared side by side, their domain and PST structures, and how their verification plans differ | Someone asks how low-power design differs between architectures, or you are moving between a CPU, GPU, and NPU role and need to know which instincts transfer |

| 12 | [Architectural and RTL Power Modeling](12_Architectural_and_RTL_Power_Modeling.md) | Analytical and counter models, C-model/RTL semantics, coefficient fit/calibration, benchmark and memory-model alignment, held-out error and DVFS scaling | You need a model that predicts pre-silicon power and survives new workloads or RTL revisions |
| 13 | [Cell, Macro and IP Power Characterization](13_Cell_Macro_and_IP_Power_Characterization.md) | PDK/CDL/SPICE, per-rail supply energy, Liberty internal/leakage/switching, current waveforms, SRAM and hard-IP, PVT/voltage characterization and QA | You need trustworthy power libraries or event energies instead of unexplained coefficients |
| 14 | [Pre-Silicon Power Analysis Workflow](14_Pre_Silicon_Power_Analysis_Workflow.md) | RTL, emulation and gate-level power workflow; VCD/FSDB/SAIF, hierarchy and annotation; average/peak/glitch/clock, tools and reports, reproducibility, ECO closure | You must produce and debug a report useful to RTL, architecture and signoff |
| 15 | [PDN, Static and Dynamic IR Drop Analysis](15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md) | VDD/VSS grid extraction, DC and transient RLC, current injection, package/board, impedance and decap, dynamic vector selection, hotspot analysis, voltage-aware STA and a reproducible lab | You must explain why delivered voltage fails and prove a repair under the right current and timing conditions |
| 16 | [EM, Electrothermal and Reliability Signoff](16_EM_Electrothermal_and_Reliability_Signoff.md) | Line/via EM, current metrics and qualified rules, power-temperature feedback, package/chiplet/DFT cases, scenario matrix, fix and signoff evidence | You need lifetime, thermal and test-mode electrical margin rather than just nominal watts |
| 17 | [Post-Silicon Power Characterization and Correlation](17_Post_Silicon_Power_Characterization_and_Correlation.md) | Rail measurement, regulator losses and instruments, uncertainty, leakage and V/f shmoo, synchronized counters, model/implementation/silicon correlation, sensors and production qualification | You need to connect measured silicon to models without confusing measurement scopes |
| 18 | [Chip Power Engineering Closure and Case Studies](18_Chip_Power_Engineering_Closure_and_Case_Studies.md) | Role ownership and handoffs, scenario matrix and power budget, an integrated rail/energy/IR/STA decision case, reproducible regression package and hands-on closure project | You want the whole job workflow and a practical way to reconstruct it |

### Specialist workflow (12–18)

```mermaid
flowchart TD
    MODEL["12: Architecture / RTL power model"]
    CHAR["13: Cell and macro characterization"]
    POW["14: Activity and power reports"]
    IR["15: Static and dynamic IR / voltage-aware STA"]
    EM["16: EM and electrothermal signoff"]
    SI["17: Silicon rail measurement and correlation"]
    CASE["18: Closure, debug and case study"]
    CHAR --> MODEL
    CHAR --> POW
    MODEL --> POW
    POW --> IR
    POW --> EM
    IR --> EM
    POW -. "calibration" .-> MODEL
    IR --> CASE
    EM --> CASE
    CASE --> SI
    SI -. "matched evidence" .-> MODEL
```

## Reading routes

- **"I write RTL and want the power habits":** 01 §§1–2 → 02 §§1–2 and §5 (what a glitch costs) → 04 §2 (clock and data gating) → 03 §5. This is the shortest route to writing RTL whose power cost you can defend, and it is deliberately four partial pages rather than four whole ones.
- **"I am drawing the power architecture":** 01 §§3–4 → 03 in full → 04 §§1, 3, 5–6 → 05 §§1–6. 03 is the spine here; everything else is either the physics it prices with or the contract it hands off.
- **"I am implementing a power-gated block":** 07 in full → 05 §§2–5 and §10 for the language that declares it → 06 §§5–8 for the droop and electromigration proofs the switch fabric has to survive.
- **"I own the controller, or the hardware/firmware boundary":** 08 §§2–6 → 07 §12 for the sequence the controller drives and how long it takes → 05 §6 for the state table the FSM must stay inside. The contract between 07 and 08 is stated explicitly at 07 §12.4.
- **"I have to sign off power":** 02 §9 (annotation, and its coverage question) → 06 in full → 07 §13 for what gating did to your corner list → 06 §12 with 03 §9 for the test-mode number.
- **"I just need one number for a budget":** 01 §2 and §5 → 02 §§6–8 → 06 §3. Stop there; the rest of the track is about earning the number rather than producing it.
- **"I write the RTL and have a power budget to hit":** 09 in full, with 04 §2 open beside it for the mechanism it assumes → 02 §9 for the annotation that measures your claim → 09 §9 before you hand anything to the back end. This is the shortest route from a power gap to a set of edits you can actually make.
- **"I own power-aware verification":** 05 §§2–6 and §11 for the semantics → 10 in full → 07 §§10–12 for what the sequences you are checking are supposed to do → 08 §14 for the PMU's own verification. Start with 10 §3 on the first day of a new block; static checking before simulation is the single highest-leverage ordering decision in the discipline.
- **"I am interviewing for a low-power front-end role":** 01 §§1–2 and §6 → 04 in full → 09 §§1–5 and the drills → 10 §§1–5 and §9 → 11 for the architecture you are interviewing about → 07 §§8, 10, 12 → 08 §§3–4. Then the numbers tables of 09, 10, and 11, which are the recall layer.
- **"I am moving between CPU, GPU, and NPU work":** 11 in full, then follow its cross-references down into whichever of 03, 04, 07, and 08 the new machine leans on. 11 §6 is the table to reread the night before.

- **"I want to become a chip power engineer (not just a low-power RTL engineer)":** 01–02 → 12–14 (pre-silicon power methodology and characterization) → 06 and 15–16 (electrical, timing, thermal and reliability signoff) → 17 (silicon measurement and calibration) → 18 (integrated case and reconstruction lab); follow 03–05 and 07–11 for the actual power-reduction mechanisms. Read Chapter 18 §1 for role-dependent shortcuts.
- **"I own power integrity":** 06 overview → 13 supply/PG-current model → 14 current/activity mapping → 15 in full, including the static and dynamic experiments → 16.
- **"I have a C-model / RTL power-model mismatch":** 02 → 12 for event semantics, fitting, ROI and memory-environment alignment → 14 for the stronger reference and reproducibility → 17 for silicon boundaries.

## Role-readiness map

For the broader chip power engineering role, Chapter [18](18_Chip_Power_Engineering_Closure_and_Case_Studies.md) §1 maps actual responsibilities to the inputs, deliverables and consumer teams. For the common low-power front-end job description — *RTL-level low-power coding (clock gating, data gating) on a sub-module, plus support for power-aware simulation, UPF connectivity checks, isolation/level-shifter verification, and power-state-table functional verification* — the two duties map onto this track as follows.

| Duty in the job description | Owning pages | The specific sections |
|---|---|---|
| Implement clock gating and data gating at RTL; keep function correct while cutting dynamic power | **09**, with 04 for the mechanism | 04 §2 (why an ICG looks like that) → 09 §2 (finding the enable) → 09 §3 (the coding canon, wrapper, DFT and reset contracts) → 09 §4 (the gating tree) → 09 §5 (data gating) → 09 §§8–9 (measuring it, and what it costs downstream) |
| Support power-aware simulation; UPF connectivity checks; isolation and level-shifter verification; power-state-machine functional verification | **10**, with 05 and 07 underneath | 05 §§2–6 (what the strategies mean) and §11 (simulation semantics) → 10 §3 (static checks first) → 10 §4 (the environment) → 10 §§5–7 (isolation, level shifting, retention) → 10 §§8–9 (sequences and the PST) → 10 §10 (X-debug) → 10 §16 (the worked UPF lab) |
| The architecture context the interview will be set in | **11** | 11 §4 for a GPU role, §3 for a CPU role, §5 for an NPU role; §§1–2 and §6 whatever the role |

---

⬅ prev [01 · Architecture and PPA](../01_Architecture_and_PPA/00_Index.md) · [Root Index](../Index.md) · [Flow Overview](../Chip_Design_Flow_Overview.md) · next ➡ [03 · Frontend RTL and Verification](../03_Frontend_RTL_and_Verification/00_Index.md)
