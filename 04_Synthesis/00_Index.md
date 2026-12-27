# 04 · Synthesis — Folder Index

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Design flow](../reference/Design_Flow.md) · [Glossary](../reference/Glossary.md)

First predict the mapped logic on paper. Then change the input arrivals, read the cell tables and compare the mapped and placed paths.

| # | Page | Coverage |
|---|------|----------|
| 01 | [Synthesis and Optimization](01_Synthesis_and_Optimization.md) | RTL-to-gates, technology mapping, timing closure, area/power optimization |
| 02 | [Constraints (SDC)](02_Constraints_SDC.md) | clocks, generated clocks, I/O delay, the four exceptions, DRV, complete worked SDC, MCMM discipline |
| 03 | [Standard-Cell Libraries and Characterization](03_Standard_Cell_Libraries_and_Characterization.md) | what a cell physically is; `.lib`/LEF/GDS/CDL views and the one-cell invariant; how a delay number is characterized; NLDM interpolation, CCS/ECSM; timing arcs and constraint arcs; PVT corners, temperature inversion, derating; Vt flavors; library QA |
| 04 | [Synthesis Flow and QoR Closure](04_Synthesis_Flow_and_QoR_Closure.md) | the run as a data flow; a real commented TCL script (and its open-source equivalent); elaboration warnings; compile strategies and ungrouping; hierarchical budgeting and ETM/ILM; DFT-aware and power-aware compile; **reading the reports**; the QoR triage playbook; LEC as a gate; release criteria |
| 05 | [Physical Synthesis and Design Planning](05_Physical_Synthesis_and_Design_Planning.md) | the death of the wireload model; topographical synthesis; partitioning and hierarchy choice; die-size and utilization estimation; partition interfaces and feedthroughs; timing budgets across partitions; macro planning; congestion prediction and Rent's rule; the hand-off package |

The interrupt example in chapter 01 shows why a two-gate solution can beat a smaller cell on timing. Chapters 02 and 03 explain where the deadline and pin delays come from. Chapters 04 and 05 show how placement changes the result. [EDA tools and algorithms](../08_Cross_Cutting_Engineering/05_EDA_Tools_and_Algorithms.md) follows the same path through routing and signoff.

---

← [RTL and verification](../03_Frontend_RTL_and_Verification/00_Index.md) · [All chapters](../reference/Contents.md) · [Physical design](../05_Backend_Physical_Design/00_Index.md) →
