# Silicon Design Notebook

**How do you know a chip will work?** Start with a circuit small enough to trace by hand. Predict its behavior, write the RTL, challenge it with an independent checker and read the implementation reports. Then ask which assumptions still need evidence from layout or silicon.

## Open the book

**No community plugins are required.** Read the rendered pages on GitHub, or download and extract the complete repository. In Obsidian choose **Open folder as vault**, select the folder containing this README and open [Start Here](Start_Here_Learning_Path.md) in Reading view. Restricted mode can stay on. [Check the diagrams](Diagram_Authoring_Standard.md) if a figure is missing.

## Your first design review

A receiver stalls just as its upstream neighbor offers another word. The link must accept one word per clock when both ends are running. Can one register do that while also breaking the backward timing path?

![The buffer accepts A, catches B during a stall and holds off C until space returns.](figures/timing/buffer.svg)

Read across **edge 3**. A leaves but C still waits. The sender sees readiness based on the buffer’s state before the edge. The [first lab](lab/README.md) explains why, tests the RTL and shows what the synthesizer built. You can work through the trace without installing any tools.

| If you want to… | Start with |
|---|---|
| Learn digital IC design after a first logic course | [Learning path and projects](Start_Here_Learning_Path.md) |
| Follow one design from requirements to silicon | [Chip design flow and handoffs](Chip_Design_Flow_Overview.md) |
| Understand the algorithms behind EDA and simulation | [How the tools work](Tool_Theory.md) |
| Find a chapter or specialize | [Subject index](Index.md) · [Power engineering](02_Power_and_Low_Power/00_Index.md) · [Processor and system architecture](01_Architecture_and_PPA/00_Index.md) |
| Look up a term or a prerequisite | [Glossary](Glossary.md) · [Concept map](Concept_Dependency_Map.md) |
| Rehearse a design review | [Interview questions](interview_prep/00_Index.md) |

The reference contains **169 technical chapters** across nine subject areas and **12 interview banks**. Each opens with a question. Make a prediction before reading, then compare your reasoning with the **Design check** near the end. Numerical examples illustrate the stated assumptions. Use the applicable library, process rules and measured workload for a real design.

## Contributing

Follow the [evidence standard](Research_Depth_and_Evidence_Standard.md) and [figure guide](Diagram_Authoring_Standard.md). Include a failing case with each new mechanism and explain how to reproduce the result.

This notebook grew out of [Silicon to Serving](https://github.com/Wty2003328/silicon-to-serving), the companion project on AI infrastructure. [MIT license](LICENSE).
