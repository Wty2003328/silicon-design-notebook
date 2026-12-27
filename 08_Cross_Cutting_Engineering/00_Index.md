# 08 · Cross-cutting engineering

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Design flow](../reference/Design_Flow.md) · [Glossary](../reference/Glossary.md)

A single design decision can have consequences at several stages. For example, duplicating a safety-critical block changes the RTL. Synthesis must preserve the intended redundancy, and the floorplan must account for faults that can affect both copies.

![Security, safety, methodology and IP integration each affect several stages. Safety requirements influence the architecture, RTL and physical separation.](../figures/illustrations/cross-cutting-decisions.svg)

The figure connects engineering responsibilities to the design flow. Chapter 05 follows the algorithms that turn the resulting requirements into gates and wires.

## Chapters

| Chapter | Decision |
|---|---|
| [01 · Hardware security](01_Hardware_Security_Architecture.md) | Which agents may access a resource, and how does that change between manufacturing and normal operation? |
| [02 · Functional safety and reliability](02_Functional_Safety_and_Reliability_Engineering.md) | Which faults must be detected, how quickly, and what happens before an irreversible output? |
| [03 · Design methodology and EDA infrastructure](03_Design_Methodology_and_EDA_Infrastructure.md) | Which inputs and tool settings produced a report, and which results are invalid after a change? |
| [04 · IP reuse and integration](04_IP_Reuse_Integration_and_Register_Automation.md) | Do the register description, hardware, firmware and verification model agree on side effects and reset values? |
| [05 · EDA tools and algorithms](05_EDA_Tools_and_Algorithms.md) | How do logic rewriting, cell mapping, placement, clock synthesis, routing and timing repair interact? |

## Two views of the same implementation

The infrastructure chapter explains why a changed cell library triggers another timing run. The algorithms chapter explains how that library can change the winning circuit. The [chip design flow](../reference/Design_Flow.md) shows where the resulting reports feed back into the design.

---

← [Manufacturing and bring-up](../07_Manufacturing_and_Bringup/00_Index.md) · [All chapters](../reference/Contents.md) · [Interview questions](../interview_prep/00_Index.md) →
