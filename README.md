# Silicon Design Notebook

*An open textbook on digital integrated circuit design*

[Table of contents](reference/Contents.md) · [Glossary](reference/Glossary.md) · [Editions and downloads](#editions)

Many circuits can perform the same computation. They differ in how quickly they produce a result, how much energy they consume and how much silicon area they occupy. This book examines how engineers choose among those circuits and how their choices affect a complete system.

Each chapter opens with a design question. The discussion develops the underlying principles, then applies them to worked examples drawn from circuit models, workload traces and implementation reports. The **design check** near the end of the chapter revisits the opening question.

## Background and reading order

The book is written for students and engineers familiar with binary arithmetic and Boolean logic. The first chapter, [CMOS fundamentals](00_Fundamentals/01_CMOS_Fundamentals.md), explains how transistors switch and what determines the delay of a gate. The second, [Logic building blocks](00_Fundamentals/02_Logic_Building_Blocks.md), shows how gates store a bit and when a register can safely sample a signal.

The [design flow case study](reference/Design_Flow.md) then follows a small storage circuit from specification through verification and layout. The chapters on register-transfer level (RTL) design use SystemVerilog to express the behavior of such circuits.

## Organization of the book

| Subject | Learning objective |
|---|---|
| [Circuits and logic](00_Fundamentals/00_Index.md) | Relate transistor behavior to the delay, energy and stability of logic and memory circuits. |
| [Architecture](01_Architecture_and_PPA/00_Index.md) | Identify performance limits in processors, accelerators and the memory systems they share. |
| [Power and energy](02_Power_and_Low_Power/00_Index.md) | Estimate energy per operation and compare the prediction with measurements on silicon. |
| [RTL and verification](03_Frontend_RTL_and_Verification/00_Index.md) | Describe how state changes on each clock edge and check the behavior against a specification. |
| [Synthesis](04_Synthesis/00_Index.md) | Explain how timing and area constraints influence the choice of logic gates. |
| [Physical design](05_Backend_Physical_Design/00_Index.md) | Determine how cell placement, clock distribution and routing affect timing. |
| [Signoff](06_Signoff/00_Index.md) | Assess timing, test coverage and layout checks before fabrication. |
| [Manufacturing](07_Manufacturing_and_Bringup/00_Index.md) | Connect fabrication and packaging decisions to failures observed during chip bring-up. |
| [Engineering practice](08_Cross_Cutting_Engineering/00_Index.md) | Explain how [electronic design automation (EDA) tools](08_Cross_Cutting_Engineering/05_EDA_Tools_and_Algorithms.md) optimize a design. Assess safety and security when integrating reusable blocks. |

## Editions

- [Full textbook](https://github.com/Wty2003328/silicon-design-notebook/releases/latest/download/Silicon-Design-Notebook-Full.zip) · 170 chapters with derivations, figures and worked examples.
- [Compact reference](https://github.com/Wty2003328/silicon-design-notebook/releases/latest/download/Silicon-Design-Notebook-Compact.zip) · 19 review sheets covering the same topics. [Browse online](https://github.com/Wty2003328/silicon-design-notebook/tree/compact).

**Offline reading.** Extract either ZIP. In Obsidian, choose **Open folder as vault**, select the folder containing `README.md` and open that file in **Reading view**. Both editions work in Restricted mode without community plugins or EDA tools.

If you add the full book to an existing vault, keep its `figures` folder and copy both CSS files into the vault’s `.obsidian/snippets` folder. Enable `diagram-fit` and `snippet-formatting` under **Settings → Appearance → CSS snippets**.

[Interview questions](interview_prep/00_Index.md) · [Companion book on AI infrastructure](https://github.com/Wty2003328/silicon-to-serving) · [Report an error](https://github.com/Wty2003328/silicon-design-notebook/issues) · [MIT license](LICENSE)
