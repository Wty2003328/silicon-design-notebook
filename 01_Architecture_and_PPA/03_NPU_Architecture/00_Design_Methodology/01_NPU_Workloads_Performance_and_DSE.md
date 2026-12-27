# NPU Workloads, Performance Modeling, and Design-Space Exploration

[Home](../../../README.md) · [All chapters](../../../reference/Contents.md) · [NPU section](00_Index.md) · [Glossary](../../../reference/Glossary.md)

**A model needs 20 billion operations per inference at 100 inferences per second. What sustained capacity is required?**

```mermaid
flowchart TD
    MODEL["models + shape/precision/sparsity distributions"] --> OPS["operator and tensor-traffic census"]
    OPS --> BOUND["array / vector / scratchpad / DMA / memory bounds"]
    BOUND --> KNOB["array shape / banks / buffers / NoC / command features"]
    KNOB --> MAP["compiler tiling + dataflow + scheduling"]
    MAP --> EVAL["cycle / energy / area simulation"]
    EVAL --> PARETO["latency / throughput / energy / area / quality frontier"]
    PARETO -. "mapping sensitivity" .-> OPS
```

A neural processing unit (NPU) accelerates tensor operators by mapping loop nests onto repeated compute and a hierarchy of local/on-chip/off-chip memories. Peak operations per second says how many arithmetic units exist; realized performance depends on shapes, edge utilization, tiling, reuse, vector/normalization work, sparsity, communication, and graph dependencies.

---

## 0. Freeze the NPU model contract

Record:

- framework/exported-graph revision, trained-weight hash, and preprocessing/tokenization;
- input tensor shapes, batch, image resolution, sequence lengths, vocabulary, and dynamic-shape policy;
- inference versus training, forward/backward/optimizer coverage;
- weight/activation/accumulator precision and quantization scales;
- structured/unstructured sparsity and actual nonzero/routing distributions;
- graph transformations, fusions, layouts, partitioning, and CPU/GPU fallbacks;
- accuracy/quality target and numerical tolerance;
- latency, throughput, energy, memory capacity, and tail-SLO boundary.

“Transformer inference” is incomplete without batch, prompt/decode length, KV-cache state, datatype, tensor/pipeline parallelism, and sampling/routing behavior. These parameters change both arithmetic and bytes.

## 1. Operators become loop nests and useful work

For GEMM $C_{M\times N}=A_{M\times K}B_{K\times N}$,

$$
N_{MAC}=MNK.
$$

State whether one MAC counts as one operation or two arithmetic operations. For a convolution, loops span batch, input/output channels, output spatial dimensions, and filter dimensions. Attention decomposes into query/key/value projections, score GEMM, mask/softmax/reductions, value GEMM, output projection, and KV-cache traffic.

High-level operator names are insufficient. The model needs dimensions, layout, precision, stride/padding/dilation, sparsity, and dependencies.

## 2. Systolic/spatial array cycle model

For a $P\times Q$ PE array mapping a GEMM tile $M_t\times N_t\times K_t$, a first compute bound is

$$
C_{ideal}=\left\lceil\frac{M_t}{P}\right\rceil
\left\lceil\frac{N_t}{Q}\right\rceil K_t.
$$

A systolic mapping adds fill/drain and edge underfill. Spatial utilization can be approximated by

$$
U_{spatial}=\frac{M_tN_t}{\lceil M_t/P\rceil P\;\lceil N_t/Q\rceil Q}.
$$

For small or skinny matrices, a large square array can have poor utilization. For example, a skinny tile $M_t{=}48,\,N_t{=}1000$ on a $128\times128$ array takes $\lceil48/128\rceil{=}1$ row-wave (48 of 128 rows live) and $\lceil1000/128\rceil{=}8$ column-waves (the last only $1000-7\times128=104$ wide), so $U_{spatial}=\frac{48\times1000}{128\times(8\times128)}\approx36.6\%$ — nearly two-thirds of the PEs idle on edge underfill. Batch/sequence/hidden dimensions determine whether extra PEs are useful.

The actual operator cycles are

$$
C_{op}=C_{compute}+C_{unhidden\ memory}+C_{vector}+C_{sync}+C_{reconfig},
$$

with legal overlap handled by an event/critical-path model rather than adding every isolated term.

## 3. Dataflow determines reuse and movement

Output-stationary, weight-stationary, input-stationary, row-stationary, and more general mappings choose which tensor values remain local while loops advance. A mapping specifies:

- temporal/spatial loop order;
- tile size at register, PE, cluster, SRAM, and off-chip levels;
- PE dimensions assigned to loop dimensions;
- multicast/reduction paths;
- double-buffering and DMA schedule;
- layout and bank/address mapping.

Compute count is usually fixed by the dense operator; dataflow primarily changes access count, bandwidth, utilization, and energy. It can also change cycles through bank conflicts, insufficient buffers, reduction serialization, and array underfill.

## 4. Hierarchical roofline and operational intensity

**Two throughput limits.** The arithmetic units can perform at most $P_{compute}$ operations per second. Memory can supply operands for at most $I_l\,BW_l$ operations per second. Here $I_l$ is the **operational intensity**, the number of useful operations per byte transferred at memory level $l$. Reusing a byte raises the second limit without adding bandwidth. The limits are equal at $I^{*}=P_{compute}/BW_l$, the *ridge point*. Below it, even ideal scheduling cannot supply enough data to sustain peak compute. Above it, the model still gives an upper bound. Stalls and unused lanes can keep the measured throughput lower.

At memory level $l$,

$$
I_l=\frac{N_{ops}}{B_l},\qquad
P\le\min(P_{compute},I_lBW_l).
$$

Construct bounds for register/PE-local storage, shared SRAM, NoC, and HBM/DDR. A mapping can be HBM-efficient but limited by SRAM banks or reduction network. The same operator has *different* intensities at different levels: what streams from HBM once may be re-read many times from SRAM, so $I_{HBM}>I_{SRAM}$, and each level has its own roof.

**Worked example — one array, two regimes (HBM level, INT8).** Take an array with $P_{compute}=32$ TOPS fed by $BW=1$ TB/s of HBM, so the ridge point is $I^{*}=32\times10^{12}/10^{12}=32$ ops/byte. (Because $BW=1$ TB/s, one byte/s equals one op/s numerically, so on the slope the attainable TOPS is just $I$ itself.) Count DRAM bytes optimistically — each operand read once, output written once, $B=(MK+KN+MN)\,b_{element}$:

- *Prefill GEMM* $M{=}2048,\,N{=}K{=}4096$: $N_{ops}=2MNK\approx6.9\times10^{10}$ ops against $B\approx3.4\times10^{7}$ bytes, so $I=2048$ ops/byte. Since $2048\gg32$ it sits on the flat roof: attainable $=\min(32,\,2048\times1)=32$ TOPS. Compute time $6.9\times10^{10}/(32\times10^{12})\approx2.1$ ms dwarfs memory time $\approx34$ µs — **compute-bound**.
- *Decode GEMV* $M{=}1,\,N{=}K{=}4096$ (one new token times the weight matrix): $N_{ops}\approx3.4\times10^{7}$ ops, but the weights still cost $B\approx1.7\times10^{7}$ bytes, so $I\approx2$ ops/byte. On the slope, attainable $=2\times1=2$ TOPS — only $2/32=6.25\%$ of peak — and time $\approx17$ µs is set by weight traffic, not MACs — **memory-bound**.

Use the same compiler and weight layout for both cases. Compare issued MACs, active cycles and physical HBM bytes. Test batching for decode only when several requests are ready together. For prefill, check the supply of operands to the array before adding compute units.

![B · 2 TOPS. The memory and compute ceilings meet at 32 operations per byte.](../../../figures/illustrations/npu-roofline.svg)

The sloping limit is intensity × bandwidth. The flat limit is 32 TOPS.

B rides the sloped roof (attainable $=I\times BW$); A sits under the flat roof (attainable $=P_{compute}$). Moving an operator right — more reuse per byte — is exactly what better tiling and dataflow (Section 3) buy you.

For a double-buffered tile,

$$
T_{tile}\ge\max(T_{compute},T_{DMA}),
$$

after initial fill and final drain. If DMA takes longer, the array stalls by approximately $T_{DMA}-T_{compute}$ per steady tile. This is the bandwidth-balance condition, from $T_{DMA}=B_{tile}/BW_{delivered}\le T_{compute}$:

$$
\frac{B_{tile}}{T_{compute}}\le BW_{delivered}.
$$

## 5. Scratchpad capacity constrains legal mappings

For double-buffered tiles,

$$
2(B_A+B_B+B_C+metadata)\le S_{usable},
$$

where usable SRAM is below nominal capacity because of banking, reserved regions, fragmentation, and alignment. A larger tile can improve reuse but reduce core concurrency or violate bank/port bandwidth.

Capacity alone is insufficient. For each cycle/phase check input, weight, output, and metadata read/write ports and banks. A mapping that fits but demands four reads from a two-bank structure is not executable at its predicted rate.

## 6. Vector, reduction, and special-function balance

Matrix units do not execute every graph node. Normalization, activation, softmax, sampling, embedding/gather, quantize/dequantize, transpose, and sparse metadata work use vector/scalar/reduction engines.

Define an engine balance:

$$
T_{op}\ge\max(T_{matrix},T_{vector},T_{reduction},T_{memory},T_{communication})
$$

when legal overlap exists. A high-TOPS matrix array can sit idle behind softmax/reduction or data-layout conversion. DSE must include vector lanes, special functions, reduction bandwidth, and queues between engines.

For an operator whose matrix and vector phases can overlap, let one matrix engine deliver $r_m$ operations/s and one vector lane deliver $r_v$. With $n_m$ matrix engines and $n_v$ vector lanes,

$$
T_{op}\ge\max\left(\frac{C_m}{n_mr_m},\frac{C_v}{n_vr_v},T_{memory},T_{communication}\right).
$$

Before memory limits, balanced allocation makes the first two terms approximately equal, $\frac{C_m}{n_mr_m}\approx\frac{C_v}{n_vr_v}$, which rearranges to:

$$
\frac{n_m}{n_v}\approx\frac{C_mr_v}{C_vr_m}.
$$

This is workload-specific: Transformer prefill may justify more matrix throughput, while decode, softmax, normalization, and elementwise-heavy graphs raise vector/reduction demand. Area and power constraints turn the equality into a constrained search, and queues must be large enough for the assumed overlap. A single “tensor-to-vector unit ratio” is not universal.

## 7. Transformer and KV-cache regimes

Prefill processes many tokens and offers large GEMMs; autoregressive decode often processes one/few new tokens with large weight and KV-cache traffic. The same accelerator can be compute-bound in prefill and memory/latency-bound in decode.

For attention head dimension $d$, sequence length $L$, and heads $H$, KV-cache bytes grow roughly with

$$
B_{KV}\propto 2L H d\,b_{element}
$$

per layer and batch item (the factor $2$ counts the stored key and value tensors), before compression/layout. Capacity, read bandwidth, and paging become architecture constraints. Record context-length distribution, not only maximum length.

## 8. Sparsity and MoE require value-dependent characterization

Theoretical sparsity does not equal skipped work. Effective speedup depends on:

- supported pattern/granularity;
- metadata encoding and decode bandwidth;
- load balance across PEs/cores;
- zero-detection/compaction cost;
- ability to skip memory as well as MACs;
- irregular gather/scatter and network traffic.

For MoE, routing creates per-expert token counts. Completion often follows the most loaded expert/partition, not the average. Record load distribution and tail imbalance. Dense shape-only simulation cannot claim dynamic sparsity or routing performance without value-derived metadata.

## 9. Graph completion is a dependency/resource schedule

For strictly sequential operators,

$$
T_{graph}=\sum_o T_o.
$$

With fusion, asynchronous DMA, multiple engines/cores, pipeline parallelism, or communication overlap, graph time is the longest dependency/resource-constrained path. Build a directed graph with edges for tensor dependencies and serialization on shared matrix engines, vector units, SRAM banks, DMA channels, NoC links, and DRAM.

Summing isolated layer latencies is pessimistic if overlap is legal and optimistic if shared-resource contention is omitted.

### 9.1 Scale-out communication belongs in the NPU workload model

A multi-die or multi-accelerator NPU may exchange tensor, pipeline-stage, expert-routing, or gradient traffic. For a ring all-reduce of $M$ bytes over $N$ devices, reduce-scatter and all-gather each take $N-1$ steps of $M/N$ bytes. Each device therefore transfers

$$
B_{ring}=2\frac{N-1}{N}M,
$$

and a first-order time model is

$$
T_{ring}\approx2(N-1)L_{step}+\frac{2(N-1)M}{N B_{effective}},
$$

where $L_{step}$ includes software/protocol/link latency and $B_{effective}$ is delivered bandwidth after topology sharing and protocol overhead. Small collectives are latency dominated; large ones approach the bandwidth term. An all-to-all exchange for mixture-of-experts routing has a different burst and imbalance profile and cannot be represented by the ring formula.

Overlap is a dependency claim, not an automatic subtraction. If communication time $T_c$ and compute time $T_m$ use independent resources and the next compute tile is ready, stage time can approach $\max(T_c,T_m)$. If DMA engines, NoC links, HBM ports, or buffers are shared, overlap creates contention and can instead lengthen both. Record collective type, message-size distribution, topology placement, link directionality, chunking, synchronization, and how much communication is on the graph's critical path.

## 10. NPU design-space vector

$$
\begin{aligned}
\theta=\big(&N_{core},P,Q,N_{matrix},N_{vector},\\
&S_{local},S_{shared},N_{bank},BW_{NoC},BW_{HBM},\\
&\text{precision},\text{sparsity},\text{dataflow},\text{tiling},f,V\big).
\end{aligned}
$$

Explore coherent configurations:

- array dimensions with representative shape utilization;
- matrix/vector/reduction balance;
- SRAM capacity and bank/port bandwidth;
- DMA concurrency and double buffers;
- NoC multicast/reduction and multi-core partitioning;
- off-chip capacity/bandwidth;
- precision/accuracy and sparsity support;
- compiler mapping search space.

Mechanically this is two *nested* loops, not one sweep: an outer search over architecture points $\theta$, and for each one an inner compiler search over legal mappings whose *best* result — never a default or first-legal mapping — is what scores that $\theta$ on the frontier.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12},"htmlLabels":false}}%%
flowchart TB
    START["workloads plus shape / precision / sparsity mix"] --> SEED["pick architecture point theta"]
    SEED --> MAPSEARCH["compiler searches mappings: tiling / dataflow / loop order"]
    MAPSEARCH --> LEGAL{"mapping legal? capacity / banks / ports / deps"}
    LEGAL -- "no, reject" --> MAPSEARCH
    LEGAL -- "yes" --> EVAL["cycle / byte / energy / area model"]
    EVAL --> BEST["keep best mapping for this theta"]
    BEST --> MOREMAP{"mapping budget left?"}
    MOREMAP -- "yes" --> MAPSEARCH
    MOREMAP -- "no" --> PARETO["update Pareto frontier"]
    PARETO --> MORETHETA{"architecture budget left?"}
    MORETHETA -- "yes, new theta" --> SEED
    MORETHETA -- "no" --> OUT["Pareto set: latency / energy / area / quality"]
```

The mapping is part of the design point. Comparing two architectures using a mapping tuned for only one can reverse conclusions.

## 11. Worked mapping comparison

Consider GEMM $M=96,N=4096,K=4096$ on either a $128\times128$ or $64\times128$ array. Along $M$, the 128-row array uses $96/128=75\%$ of rows, while the 64-row array needs two waves and uses $96/(2\times64)=75\%$ overall; both allocate 128 row slots across the waves. Equal utilization can hide different latency. The larger array finishes the row dimension in one wave if the scratchpad can feed 96 active rows at once.

At $M=64$ both arrays finish in one wave and half the larger array is idle. At $M=128$ the large array uses every row and saves one wave. Replay the compiler’s histogram of $M$ values from prefill, decode and expert dispatch. Compare elapsed cycles including bank stalls, then check area and clock before paying for twice as many rows.

## 12. NPU decision checklist

- Is graph/weight/input/precision/accuracy coverage exact?
- Are unsupported/fallback/vector/control operators included?
- Is one-MAC versus two-operation convention explicit?
- Are array edge utilization and fill/drain modeled for real shapes?
- Is the mapping legal for every capacity, bank, port, and dependency?
- Are data-movement bytes counted at each hierarchy level?
- Are sparsity/MoE results driven by representative values/distributions?
- Is graph time a valid critical path with shared-resource contention?
- Are mapping/compiler and architecture explored together?

## Design check

The target is 2 trillion operations per second. Fix the multiply–accumulate counting convention and include the cost of unsupported operators.

### Abbreviations

| Term | Meaning |
|---|---|
| DMA | direct memory access |
| DSE | design-space exploration |
| GEMM | general matrix multiplication |
| HBM | high-bandwidth memory |
| KV cache | key-value cache |
| MAC | multiply-accumulate |
| MoE | mixture of experts |
| NoC | network on chip |
| NPU | neural processing unit |
| OPS | operations per second |
| PE | processing element |
| PPA | power, performance, and area |
| QoS | quality of service |
| SLO | service-level objective |
| SRAM | static random-access memory |
| TOPS | tera operations per second |

## Cross-references

- [NPU Accelerators](../01_Compute_Dataflows/01_NPU_Accelerators.md) and [Systolic, Spatial, and Vector Dataflows](../01_Compute_Dataflows/02_Systolic_Spatial_and_Vector_Dataflows.md).
- [Tensor Tiling and Data Movement](../02_Mapping_and_Memory/01_Tensor_Tiling_and_Data_Movement.md).
- [Dynamic Sparsity and MoE](../01_Compute_Dataflows/04_Dynamic_Sparsity_MoE_and_Irregular_Execution.md).
- [AI Workload and Graph Mapping](../05_AI_Workloads_and_Serving/01_AI_Workload_and_Graph_Mapping_to_NPUs.md) follows real model artifacts through compiler lowering, fusion, tiling, sharding, and fallbacks.
- [Performance, Compiler, Profiling, and Research Methodology](../05_AI_Workloads_and_Serving/03_Performance_Compiler_Profiling_and_Research_Methodology.md) turns these bounds into a traceable counter/simulator/experiment workflow.

## References

1. N. P. Jouppi et al., “In-Datacenter Performance Analysis of a Tensor Processing Unit,” ISCA 2017.
2. Y.-H. Chen et al., “Eyeriss,” ISSCC/ISCA.
3. A. Parashar et al., “Timeloop,” ISPASS 2019.
4. A. Samajdar et al., “SCALE-Sim,” arXiv/ISPASS.

---

← [Methodology index](00_Index.md) · next → [NPU PPA and Physical Implementation](02_NPU_PPA_and_Physical_Implementation.md)

---

← [GPU verification and hardware bring-up](../../02_GPU_Architecture/06_Implementation_Blueprints/03_GPU_Software_Simulator_Verification_and_Bringup_Blueprint.md) · [All chapters](../../../reference/Contents.md) · [NPU power, area and timing](02_NPU_PPA_and_Physical_Implementation.md) →
