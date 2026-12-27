# Architecture, power, performance and area

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Design flow](../reference/Design_Flow.md) · [Glossary](../reference/Glossary.md)

Start with one workload. Choose a CPU, GPU, NPU or SoC implementation, predict the bottleneck and identify the counters that could disprove your prediction.

The four books contain 106 technical chapters in 34 subdomains. Begin with [CPU](01_CPU_Architecture/00_Index.md), [GPU](02_GPU_Architecture/00_Index.md), [NPU](03_NPU_Architecture/00_Index.md) or [SoC and chiplet](04_SoC_and_Chiplet_Architecture/00_Index.md) design.

## Where the bottleneck moves

A CPU can issue independent operations while a load waits for memory. A GPU can switch to another ready warp. An NPU can keep a tile near its arithmetic units to avoid the transfer. When these engines share the same memory controller, an improvement in one can increase queueing for another.

The diagram shows how the separate processor studies feed a full-chip model. The same workload puts different demands on each engine.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    Need["workload + product goal"] --> CM["CPU methods"] --> CPU["CPU architecture"]
    Need --> GM["GPU methods"] --> GPU["GPU architecture"]
    Need --> NM["NPU methods"] --> NPU["NPU architecture"]
    CPU --> SM["SoC/chiplet methods"]
    GPU --> SM
    NPU --> SM
    SM --> SoC["SoC + chiplet composition"]
```

## One problem, four architectural responses

A design that hides latency may generate more requests. A design that reduces requests may need more storage. Both choices affect power and area.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":32,"padding":8,"wrappingWidth":135,"diagramPadding":12}}}%%
flowchart TD
    W["workload exposes latency,<br/>bandwidth, locality,<br/>and parallelism"] -->|"motivates"| CPU["CPU response<br/>predict and dynamically schedule<br/>a small number of<br/>general instruction streams"]
    W -->|"motivates"| GPU["GPU response<br/>replicate thread state and switch<br/>among many SIMT warps<br/>to hide latency"]
    W -->|"motivates"| NPU["NPU response<br/>compile tensor reuse and movement<br/>into spatial and vector dataflows"]
    CPU -->|"is composed into"| SOC["SoC response<br/>compose heterogeneous agents<br/>through memory, protocols,<br/>NoC, I/O, and chiplet links"]
    GPU -->|"is composed into"| SOC
    NPU -->|"is composed into"| SOC
    SOC -->|"produces"| E["measured service<br/>latency, throughput, energy,<br/>area, reliability, and cost"]
    E -->|"observed bottleneck<br/>re-opens the question"| W
```

**One decision across the four architectures.** A larger buffer can hide a burst of memory stalls. On a CPU, extra entries may let independent loads issue while an older miss waits. On a GPU, extra shared storage per thread block can reduce the number of resident blocks. On an NPU, the same area might hold a second tile so a transfer overlaps arithmetic.

The system interconnect determines how much of that concurrency reaches memory. If larger buffers raise queue occupancy without increasing completed requests per second, the limiting resource may be the shared channel. In that case, reducing bytes per request can help more than adding another queue.

## Four architecture books

| Book | Subdomains | Chapters | Main questions |
|---|---:|---:|---|
| [CPU Architecture](01_CPU_Architecture/00_Index.md) | 11 | 35 | How do speculation, caches and translation affect instruction throughput and application latency? |
| [GPU Architecture](02_GPU_Architecture/00_Index.md) | 7 | 21 | How do thread scheduling, memory transactions and communication determine useful GPU throughput? |
| [NPU Architecture](03_NPU_Architecture/00_Index.md) | 7 | 21 | Which dataflow, tiling and compiler decisions keep a tensor array supplied? |
| [SoC and Chiplet Architecture](04_SoC_and_Chiplet_Architecture/00_Index.md) | 9 | 29 | How do memory, device protocols and chiplet links interact under a shared workload? |

## Reading routes

| Goal | Reading path |
|---|---|
| Learn a CPU from software to memory | [CPU methods](01_CPU_Architecture/00_Design_Methodology/00_Index.md) → [core](01_CPU_Architecture/01_Core_Foundations/00_Index.md) → [frontend](01_CPU_Architecture/02_Frontend_and_Prediction/00_Index.md) → [backend](01_CPU_Architecture/03_Out_of_Order_Backend/00_Index.md) → [cache/coherence](01_CPU_Architecture/04_Cache_Hierarchy/00_Index.md) → [CPU blueprints](01_CPU_Architecture/10_Implementation_Blueprints/00_Index.md) |
| Understand a GPU below CUDA | [GPU methods](02_GPU_Architecture/00_Design_Methodology/00_Index.md) → [GPU core](02_GPU_Architecture/01_Core_Architecture/00_Index.md) → [GPU memory](02_GPU_Architecture/02_Memory_System/00_Index.md) → [scale-up](02_GPU_Architecture/03_Scale_Up/00_Index.md) → [GPU blueprints](02_GPU_Architecture/06_Implementation_Blueprints/00_Index.md) |
| Understand an NPU below TOPS | [NPU methods](03_NPU_Architecture/00_Design_Methodology/00_Index.md) → [NPU compute](03_NPU_Architecture/01_Compute_Dataflows/00_Index.md) → [mapping/memory](03_NPU_Architecture/02_Mapping_and_Memory/00_Index.md) → [integration](03_NPU_Architecture/03_System_Integration/00_Index.md) → [NPU blueprints](03_NPU_Architecture/06_Implementation_Blueprints/00_Index.md) |
| Compose a complete chip | one compute architecture → [SoC/chiplet methods](04_SoC_and_Chiplet_Architecture/00_Design_Methodology/00_Index.md) → [system modeling](04_SoC_and_Chiplet_Architecture/01_System_Modeling/00_Index.md) → [memory](04_SoC_and_Chiplet_Architecture/02_Shared_Memory/00_Index.md) → [NoC](04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/00_Index.md) → [SoC/chiplet blueprints](04_SoC_and_Chiplet_Architecture/08_Implementation_Blueprints/00_Index.md) |
| Compare design alternatives | Start with the same workload, compare implementation cost and check the predicted bottleneck against the simulated one. |
| Analyze AI workloads by architecture | [CPU AI](01_CPU_Architecture/09_AI_Workloads_and_Serving/00_Index.md) · [GPU AI](02_GPU_Architecture/05_AI_Workloads_and_Serving/00_Index.md) · [NPU AI](03_NPU_Architecture/05_AI_Workloads_and_Serving/00_Index.md) · [SoC/chiplet AI](04_SoC_and_Chiplet_Architecture/07_AI_Workloads_and_Serving/00_Index.md) |
| Reconstruct an implementation | [CPU blueprints](01_CPU_Architecture/10_Implementation_Blueprints/00_Index.md) · [GPU blueprints](02_GPU_Architecture/06_Implementation_Blueprints/00_Index.md) · [NPU blueprints](03_NPU_Architecture/06_Implementation_Blueprints/00_Index.md) · [SoC/chiplet blueprints](04_SoC_and_Chiplet_Architecture/08_Implementation_Blueprints/00_Index.md) |
| Reconstruct an AI software stack | [CPU AI stack](01_CPU_Architecture/09_AI_Workloads_and_Serving/04_CPU_AI_Software_Stack_Implementation_Blueprint.md) · [GPU AI stack](02_GPU_Architecture/05_AI_Workloads_and_Serving/04_GPU_Framework_Compiler_Kernel_and_Runtime_Implementation_Blueprint.md) · [NPU AI stack](03_NPU_Architecture/05_AI_Workloads_and_Serving/04_NPU_Compiler_Runtime_and_Executable_Implementation_Blueprint.md) · [heterogeneous AI platform](04_SoC_and_Chiplet_Architecture/07_AI_Workloads_and_Serving/04_Heterogeneous_AI_Platform_and_Control_Plane_Implementation_Blueprint.md) |

---

← [Fundamentals](../00_Fundamentals/00_Index.md) · [All chapters](../reference/Contents.md) · [Power](../02_Power_and_Low_Power/00_Index.md) →
