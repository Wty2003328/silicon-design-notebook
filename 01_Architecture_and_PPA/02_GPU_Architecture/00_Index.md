# Graphics Processing Unit (GPU) Architecture

[Home](../../README.md) · [All chapters](../../reference/Contents.md) · [Architecture](../00_Index.md) · [First chapter](00_Design_Methodology/01_GPU_Workloads_Performance_and_DSE.md)

A GPU is a throughput-oriented processor: it keeps many threads resident so another ready group can run while one waits. This book keeps the core, high-bandwidth memory, multi-GPU communication, and GPU simulation together because their limits are coupled.

> **First-time reader:** Start with [GPU Workloads, Performance Modeling, and Design-Space Exploration](00_Design_Methodology/01_GPU_Workloads_Performance_and_DSE.md). “Warp,” “occupancy,” and “coalescing” are GPU-specific terms and are introduced from first principles in the core and memory chapters.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    Kernel["software kernel"] --> Core["SIMT core + warp scheduler"]
    Core --> Mem["coalescing / shared memory / caches"]
    Mem --> HBM["high-bandwidth memory"]
    HBM --> Scale["multi-GPU links + collectives"]
    Scale --> AI["AI operators + serving SLOs"]
    AI -. "shapes / schedules" .-> Core
    Sim["GPU simulation"] -. validates .-> Core
    Sim -. validates .-> Mem
    Build["implementation blueprints"] -. specifies .-> Core
    Build -. specifies .-> Mem
```

## Subdomains

| Order | Subdomain | Chapters | What it owns |
|---:|---|---:|---|
| 0 | [GPU Design Methodology](00_Design_Methodology/00_Index.md) | 3 | GPU workload contracts, occupancy/roofline/coalescing DSE, replicated physical costs, and CUDA/PTX/SASS evidence |
| 1 | [Core Architecture](01_Core_Architecture/00_Index.md) | 4 | SIMT execution, scheduling, operand delivery, independent threads, asynchronous pipelines |
| 2 | [Memory System](02_Memory_System/00_Index.md) | 3 | coalescing, shared memory, caches, translation, partitions, HBM, and atomics and synchronization across scopes |
| 3 | [Scale-Up](03_Scale_Up/00_Index.md) | 1 | peer memory, topology, collectives, placement, communication overlap |
| 4 | [GPU Simulation](04_Simulation/00_Index.md) | 1 | execution/trace models for GPU timing and memory behavior |
| 5 | [AI Workloads and Serving](05_AI_Workloads_and_Serving/00_Index.md) | 6 | mapping/serving/research plus reconstructable framework/compiler/kernel/runtime, scheduler/KV, validation, and deployment stacks |
| 6 | [Implementation Blueprints](06_Implementation_Blueprints/00_Index.md) | 3 | SIMT/tensor state and scheduling, memory/scale-up transactions, and the software/simulator/verification build contract |

## Reading order

[GPU Design Methodology](00_Design_Methodology/00_Index.md) → [GPU Architecture](01_Core_Architecture/01_GPU_Architecture.md) → [SIMT Scheduling](01_Core_Architecture/02_SIMT_Scheduling_and_Occupancy.md) → [Operand Delivery](01_Core_Architecture/03_Operand_Collectors_Register_Files_and_Scoreboards.md) → [Independent Threads and Asynchronous Pipelines](01_Core_Architecture/04_Independent_Thread_Scheduling_and_Asynchronous_Pipelines.md) → [GPU Memory](02_Memory_System/01_Coalescing_Caches_and_Shared_Memory.md) → [HBM](02_Memory_System/02_HBM_and_Advanced_Memory_Systems.md) → [GPU Atomics and Synchronization](02_Memory_System/03_GPU_Atomics_and_Synchronization.md) → [Multi-GPU](03_Scale_Up/01_Multi_GPU_Interconnect_and_Execution.md) → [AI Workloads and Serving](05_AI_Workloads_and_Serving/00_Index.md) → [GPU Simulation](04_Simulation/00_Index.md) → [Implementation Blueprints](06_Implementation_Blueprints/00_Index.md).

**Hands off to:** [SoC and Chiplet Architecture](../04_SoC_and_Chiplet_Architecture/00_Index.md) for shared on-chip fabrics and die/package composition.

---

← [CPU Architecture](../01_CPU_Architecture/00_Index.md) · [Architecture book](../00_Index.md) · [NPU Architecture](../03_NPU_Architecture/00_Index.md) →

## Abbreviations

| Term | Meaning |
|---|---|
| CPU | central processing unit |
| HBM | high-bandwidth memory |
| KV | key-value |
| NPU | neural processing unit |
| SIMT | single instruction, multiple threads |
| SoC | system on chip |
| TPOT | time per output token |
| TTFT | time to first token |
