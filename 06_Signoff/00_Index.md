# 06 · Signoff — Folder Index

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Design flow](../reference/Design_Flow.md) · [Glossary](../reference/Glossary.md)

Use one path, one fault and one layout error to distinguish timing, testability and physical verification. Carry all three results into the release decision.

| # | Page | Coverage |
|---|------|----------|
| 01 | [Static Timing Analysis](01_STA.md) | cell delay, setup/hold, CRPR, OCV/AOCV/POCV, clock-gating checks, SDC walkthrough |
| 02 | [DFT and ATPG](02_DFT_and_ATPG.md) | scan, fault models, ATPG, at-speed, compression, memory BIST + March, AI-accelerator DFT |
| 03 | [Physical Verification (DRC/LVS)](03_Physical_Verification_DRC_LVS.md) | DRC, LVS graph-compare, ERC, antenna, density/fill, DFM |
| 04 | [Signoff Orchestration, ECOs, and Tape-out Readiness](04_Signoff_Orchestration_ECO_and_Tapeout_Readiness.md) | the full check inventory and its dependency graph; MMMC scenario explosion and pruning; signoff vs PnR timing correlation; the ECO taxonomy (timing / functional / metal-only / full-layer); spare-cell mechanics; the ECO flow; waivers, legitimate and not; convergence burn-down; a 40-item readiness checklist; the release package to the fab |

**Reading order.** Read 01–03 to distinguish timing checks, fault tests and layout verification. Chapter 04 shows how the team schedules these checks and repeats affected ones after an engineering change order (ECO). Use it to prepare for a tape-out review.

---

← [Physical design](../05_Backend_Physical_Design/00_Index.md) · [All chapters](../reference/Contents.md) · [Manufacturing and bring-up](../07_Manufacturing_and_Bringup/00_Index.md) →
