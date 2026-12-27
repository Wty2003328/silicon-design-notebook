# System-on-Chip (SoC) and Chiplet Architecture › Shared-Memory Simulation

[Home](../../../README.md) · [All chapters](../../../reference/Contents.md) · [SoC and chiplets](../00_Index.md) · [First chapter](01_DRAM_Simulators.md)

**Plain-language purpose:** Execute DRAM timing and scheduling rules to estimate delivered latency, bandwidth, queueing, and power.

## Terms introduced here

| Term | Meaning |
|---|---|
| timing guard | minimum legal delay between command types |
| row hit | request uses the row already open in a bank |
| scheduler | selects the next legal request/command |
| trace-driven | replays a fixed stream of memory requests |
| trace point | exact hierarchy boundary where requests are recorded, such as LLC misses at the controller |
| warm-up | establishes representative controller and memory state before measuring |

## Reading order

1. Read the SoC/chiplet-specific [source-to-result workflow](../00_Design_Methodology/03_SoC_Chiplet_Simulation_Methodology_and_Evidence.md).
2. [DRAM Simulators](01_DRAM_Simulators.md) — dynamic load/store → translation/caches → physical controller request → DRAM commands → latency/bandwidth/power in Ramulator, DRAMSim3, DRAMPower, and USIMM.

**Prerequisite:** [DDR Controller](../02_Shared_Memory/01_DDR_Controller.md) and [Simulation Methodology](../00_Design_Methodology/03_SoC_Chiplet_Simulation_Methodology_and_Evidence.md).

---

[SoC and Chiplet Architecture](../00_Index.md) · [Architecture book](../../00_Index.md)

## Abbreviations

| Term | Meaning |
|---|---|
| DDR | double data rate |
| DRAM | dynamic random-access memory |
