# 02 · Power and Low-Power — Folder Index

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Design flow](../reference/Design_Flow.md) · [Glossary](../reference/Glossary.md)

Estimate energy per operation first. Decide which blocks may sleep, verify the transitions and reconcile the rail measurement with the model.

Chapters 01–11 cover low-power design. Chapters 12–18 focus on model building, electrical signoff and correlation with silicon.

A unit that draws less power can still use more energy if the work takes longer. A unit that saves energy by sleeping can violate a wake deadline. The chapters below connect each proposed change to the measurement that determines whether it helps.

![Dots mark direct prerequisites for chapters 01–11. Power-aware verification in 10 builds on power intent, gating, runtime management and RTL implementation.](../figures/illustrations/power-prerequisites.svg)

**Read one row at a time.** Start with the chapter you need, then look across for its prerequisite chapters. The order of the rows is one way to study the material. Domain boundaries in 03 come before the switch fabric in 07. The controller in 08 needs the wake latency from 07 to decide whether an idle interval is long enough to save energy. Chapter 06 uses the workload activity from 02 to make its signoff estimate meaningful.

## Pages

| # | Chapter | Mechanism | Design question |
|---|------|----------|---|
| 01 | [Power Fundamentals](01_Power_Fundamentals.md) | Charging, leakage and power limits | Estimate energy per operation. |
| 02 | [Block Activity and Power](02_Block_Activity_and_Power.md) | Signal transitions, glitches and time in each operating mode | Explain why two traces draw different power. |
| 03 | [Low-Power Architecture and Domain Partitioning](03_Low_Power_Architecture_and_Domain_Partitioning.md) | Shared supplies, independent clocks and sleep boundaries | Determine which blocks can change voltage together. |
| 04 | [Power Reduction Techniques](04_Power_Reduction_Techniques.md) | Clock gating, operand isolation and voltage scaling | Choose a way to reduce the dominant loss. |
| 05 | [UPF/CPF Power-Intent Flow](05_UPF_and_CPF_Power_Intent.md) | Supply sets, isolation, retention and legal states | Specify a boundary that stays safe during shutdown. |
| 06 | [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) | Power reports, supply quality and timing margins | Compare signoff results on the same basis. |
| 07 | [Power Gating, Retention, and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) | Switch sizing, inrush and state recovery | Estimate the minimum useful sleep interval. |
| 08 | [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) | Power policy, wake requests and operating points | Explain a delayed or unsafe transition. |
| 09 | [RTL Low-Power Design and Coding](09_RTL_Low_Power_Design_and_Coding.md) | Enable timing, cell inference, operand isolation and access patterns | Check which registers and logic actually stop switching. |
| 10 | [Power-Aware Verification and UPF Checking](10_Power_Aware_Verification_and_UPF_Checking.md) | Static checks, simulation, formal properties and a GPU texture slice | Locate the first invalid value during a transition. |
| 11 | [Low Power in CPU, GPU, and NPU](11_Low_Power_in_CPU_GPU_and_NPU.md) | CPU speculation, GPU lanes and accelerator data reuse | Relate energy to useful work on each architecture. |
| 12 | [Architectural and RTL Power Modeling](12_Architectural_and_RTL_Power_Modeling.md) | Activity counters, model fitting and validation on new workloads | Explain an estimate that fails on a new workload. |
| 13 | [Cell, Macro and IP Power Characterization](13_Cell_Macro_and_IP_Power_Characterization.md) | Cell arcs, macro events and leakage states | Account for energy at the library boundary. |
| 14 | [Pre-Silicon Power Analysis Workflow](14_Pre_Silicon_Power_Analysis_Workflow.md) | Workload windows, activity annotation and fallback assumptions | Find the source of a disagreement between reports. |
| 15 | [PDN, Static and Dynamic IR Drop Analysis](15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md) | Static and transient voltage loss, local supply paths and timing | Distinguish a weak supply path from a coincident current burst. |
| 16 | [EM, Electrothermal and Reliability Signoff](16_EM_Electrothermal_and_Reliability_Signoff.md) | Current density, via limits and temperature feedback | Assess a reliability limit under operating conditions. |
| 17 | [Post-Silicon Power Characterization and Correlation](17_Post_Silicon_Power_Characterization_and_Correlation.md) | Measurement boundaries, background current and model correlation | Compare a board measurement with a block estimate. |
| 18 | [Chip Power Engineering Closure and Case Studies](18_Chip_Power_Engineering_Closure_and_Case_Studies.md) | Energy, wake latency, rail limits and implementation decisions | Evaluate a power change against the full product budget. |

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

- **Architecture.** Chapters 01–03 establish the workload and domain boundaries. Chapters 08 and 11 show how policy and processor structure affect the result.
- **RTL and verification.** Chapters 04–05 explain the mechanisms and power intent. Chapters 07, 09 and 10 follow the enable, isolation and recovery signals through implementation.
- **Modeling.** Chapters 02 and 12–14 connect a workload to event counts and library data. Chapter 17 compares those estimates with measured energy.
- **Physical signoff.** Chapters 06 and 15–16 cover supply, timing and reliability. Chapter 18 combines them in one decision.

← [Architecture](../01_Architecture_and_PPA/00_Index.md) · [All chapters](../reference/Contents.md) · [RTL and verification](../03_Frontend_RTL_and_Verification/00_Index.md) →
