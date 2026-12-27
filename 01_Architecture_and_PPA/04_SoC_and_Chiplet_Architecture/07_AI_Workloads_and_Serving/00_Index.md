# System-on-Chip and Chiplet Architecture › Artificial Intelligence Workloads and Serving

[Home](../../../README.md) · [All chapters](../../../reference/Contents.md) · [SoC and chiplets](../00_Index.md) · [First chapter](01_End_to_End_AI_Serving_on_SoCs_and_Chiplets.md)

This section owns the system behavior that appears only after CPU orchestration, accelerator execution, memory, storage, and communication are composed. The device books explain how an operator executes *inside* a CPU, GPU, or NPU; these chapters explain how a complete AI request moves *between* them and how to attribute end-to-end performance.

For example, a decoder on one chiplet may wait for key and value data produced on another. Even if the receiving accelerator is idle, link congestion or a late completion signal can delay the next token. Correlating transfer completion with the first dependent kernel separates this delay from arithmetic time.

## Reading order

1. [End-to-End AI Serving on SoCs and Chiplet Systems](01_End_to_End_AI_Serving_on_SoCs_and_Chiplets.md) — model provisioning, request admission, prefill, decode, KV state, sampling, and disaggregated execution.
2. [AI Workload Mapping to SoC, Memory, NoC, and Chiplets](02_AI_Workload_Mapping_to_SoC_Memory_NoC_and_Chiplets.md) — operator traffic signatures, parallelism, collectives, memory ownership, QoS, and chiplet partition choices.
3. [AI Serving Performance Analysis and Research Methodology](03_AI_Serving_Performance_Analysis_and_Research_Methodology.md) — TTFT/TPOT/goodput, capacity and communication equations, queueing, measurement, simulation, and research questions.
4. [Heterogeneous AI Platform and Control-Plane Blueprint](04_Heterogeneous_AI_Platform_and_Control_Plane_Implementation_Blueprint.md) — artifact registry, topology inventory, placement solver, worker-group specifications, model residency, unified runtime, routing, autoscaling, and security.
5. [Distributed AI Serving Data-Plane and State Blueprint](05_Distributed_AI_Serving_Data_Plane_and_State_Implementation_Blueprint.md) — request/commit state machine, reservations, KV transfer, collectives, memory tiers, backpressure, failure fencing, and recovery.
6. [AI Platform Verification, Operations, and Deployment](06_AI_Platform_Verification_Operations_and_Deployment_Blueprint.md) — composed validation, chaos/fencing, end-to-end telemetry, capacity/resilience, progressive delivery, rollback, disaster recovery, and governance.

## Ownership boundary

- CPU/GPU/NPU chapters own execution resources, instruction/dataflow mechanisms, kernel mapping, and device-local counters.
- This section owns the host-device-storage-network path, cross-device placement, system scheduling, contention, communication, tail latency, and SLO-constrained capacity.
- Production software names are examples of policies and mechanisms, not architecture definitions. Claims must be reproducible from an explicit model, trace, counter set, or experiment.
- The implementation target includes the AI control plane and data plane: schemas, APIs, placement, state authority, scheduler and transfer protocols, failure fencing, validation, observability, deployment, and recovery must be reconstructable.

---

← [SoC and Chiplet Architecture](../00_Index.md) · [Simulation](../06_Simulation/00_Index.md) · [Architecture book](../../00_Index.md)

## Abbreviations

| Term | Meaning |
|---|---|
| AI | artificial intelligence |
| CPU | central processing unit |
| DMA | direct memory access |
| GPU | graphics processing unit |
| HBM | high-bandwidth memory |
| KV cache | key-value cache |
| NIC | network interface controller |
| NoC | network on chip |
| NPU | neural processing unit |
| RDMA | remote direct memory access |
| SLO | service-level objective |
| TPOT | time per output token |
| TTFT | time to first token |
