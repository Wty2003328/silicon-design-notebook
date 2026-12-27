# Low Power in CPU, GPU, and NPU — The Same Levers, Three Different Machines

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Power](00_Index.md) · [Glossary](../reference/Glossary.md)

**Why might the same gating threshold fail on a CPU and an NPU?**

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    W["what the machine is for"]:::q
    C["CPU<br/>irregular control,<br/>latency-critical,<br/>speculation"]:::cpu
    G["GPU<br/>massive replication,<br/>throughput-critical,<br/>huge register files"]:::gpu
    N["NPU<br/>deterministic dataflow,<br/>known ahead of time,<br/>MAC arrays + scratchpad"]:::npu
    CL["lever: deep idle states,<br/>per-core gating and retention,<br/>speculation-waste control"]:::out
    GL["lever: per-partition gating,<br/>register-file and lane masking,<br/>the replicated tile as the domain"]:::out
    NL["lever: compile-time scheduled gating,<br/>zero/sparsity skipping,<br/>data reuse to avoid memory"]:::out
    W --> C --> CL
    W --> G --> GL
    W --> N --> NL
    classDef q fill:#e5e7eb,stroke:#4b5563,color:#000
    classDef cpu fill:#bae6fd,stroke:#0369a1,color:#000
    classDef gpu fill:#bbf7d0,stroke:#15803d,color:#000
    classDef npu fill:#fde68a,stroke:#b45309,color:#000
    classDef out fill:#f5f5f4,stroke:#78716c,color:#000
```

> **Prerequisites** · [Power Fundamentals](01_Power_Fundamentals.md) and [Power Reduction Techniques](04_Power_Reduction_Techniques.md) (the lever map this page *applies* — nothing new is derived here), [Low-Power Architecture and Domain Partitioning](03_Low_Power_Architecture_and_Domain_Partitioning.md) (why domains exist and what a partition costs), [RTL Low-Power Design and Coding](09_RTL_Low_Power_Design_and_Coding.md) (the coding patterns each architecture's opportunities turn into). The architecture books themselves: [CPU](../01_Architecture_and_PPA/01_CPU_Architecture/00_Index.md), [GPU](../01_Architecture_and_PPA/02_GPU_Architecture/00_Index.md), [NPU](../01_Architecture_and_PPA/03_NPU_Architecture/00_Index.md).

---

## 0. The design problem

Clock gating suppresses unnecessary transitions and reduces the effective switching activity $\alpha$. Power gating disconnects idle circuitry to reduce leakage. Dynamic voltage and frequency scaling (DVFS) changes the $V^2f$ factor in dynamic power. All three architectures use these techniques. **Which blocks can stop, for how long, and who can tell when they must start again?** The workload determines the answers.

Consider three common workloads.

- **CPU.** Interactive work can leave long gaps between bursts. The idle-state controller estimates how long the next gap will last and selects a sleep state that can meet the wake deadline. During a burst, a branch misprediction wastes energy on instructions that never retire.
- **GPU.** A kernel can keep one group of execution lanes busy while another waits for data. Gating an idle tile or an unused register-file bank can save energy even when the whole GPU cannot enter a low-power state.
- **NPU.** For a fixed tensor shape and schedule, the compiler can identify lanes and buffers that do no work in step $N$. Hardware can gate those units, skip eligible zero products and reuse on-chip operands to reduce memory transfers.

Everything below is those three sentences with numbers, structures, and the RTL consequences.

---

## 1. The comparison frame: five workload properties that decide the strategy

Before any architecture-specific content, the frame that generates all of it. Five properties of a workload determine which levers pay.

| Property | What it decides | CPU | GPU | NPU |
|---|---|---|---|---|
| **Idleness structure** — long gaps, short bubbles, or none | whether power gating (long) or clock gating (short) is the right lever | long, unpredictable gaps between bursts | short bubbles inside kernels; whole-engine gaps between frames/kernels | short, *predictable* bubbles; long gaps between inferences in duty-cycled devices |
| **Control predictability** | whether idleness can be known *early* enough to gate on it | poor — branchy, data-dependent | moderate — warp scheduling is dynamic but structured | excellent — a static schedule |
| **Data reuse / memory intensity** | how much of the energy is memory, and whether reuse can remove it | caches hide reuse automatically; memory is a large share | high bandwidth demand; memory system is a huge share | reuse is *the* design variable; dataflow choice sets it |
| **Latency sensitivity** | how much wake latency and DVFS lag the design can tolerate | very high — µs wake latency is visible to a user | moderate — throughput matters more than any single request | low for batch; high for real-time and always-on |
| **Replication** | whether the same gating structure can be instantiated many times | 2–16 cores | 10s–100s of identical cores/tiles | 100s–1000s of identical lanes |

Two design questions follow from these workload differences.

**When is the idle interval known?** If the compiler assigns no work to an NPU row for the next tile, it can encode that choice in the tile’s enable mask. If the tile starts late because a transfer stalls, the hardware must apply the mask when the tile actually starts.

**How often is the circuit replicated?** Reusing one clock-gating design across 80 identical tiles spreads its engineering cost across the chip. The added gates still consume area and power in each tile. Estimate savings from the idle time of each tile before adding them up.

---

## 2. Where the power actually goes

Planning-grade decompositions. Treat every number as a range and a starting point for a conversation, not a fact — the actual split depends on node, node options, frequency, and workload, and the *shape* is what you should remember.

**CPU core (high-performance out-of-order, running a mixed integer workload)**

| Component | Share of core dynamic | Note |
|---|---|---|
| Clock network | 20–35 % | the usual, and the reason gating comes first |
| L1 caches + TLBs | 15–25 % | accessed nearly every cycle |
| Out-of-order machinery (rename, ROB, scheduler wakeup/select, LSU CAMs) | 20–30 % | associative structures are power-hungry per access |
| Execution units (INT/FP/vector) | 10–20 % | vector units dominate when they are active |
| Register file + bypass network | 5–15 % | smaller relative share than a GPU's |
| Frontend (fetch, branch prediction, decode) | 10–15 % | predictors are large tables read every cycle |

**GPU shader core / SM (running a mixed graphics or compute kernel)**

| Component | Share of core dynamic | Note |
|---|---|---|
| Register file | 15–20 % | the defining structure; hundreds of KB per core, read 2–3× per instruction |
| Clock network | 20–30 % | a huge, highly replicated tree |
| Execution units (ALU/FMA/SFU/tensor) | 20–35 % | tensor/matrix units dominate when active |
| L1 / shared memory + LSU + coalescer | 15–25 % | address coalescing is itself substantial logic |
| Scheduler, scoreboard, operand collector | 5–15 % | the price of hiding latency with many warps |

**NPU (systolic or spatial array running a transformer or CNN layer)**

| Component | Share of dynamic | Note |
|---|---|---|
| MAC array | 30–50 % | the point of the machine; strongly precision- and sparsity-dependent |
| Local scratchpad / SRAM | 25–40 % | the memory-access energy that dataflow choice is trying to minimize |
| DMA + on-chip interconnect | 10–20 % | moving tiles is not free |
| Control, sequencing, compiler-driven state | 5–10 % | strikingly small — no speculation, no dynamic scheduling |
| Clock network | 15–25 % | large but very gateable, because idleness is scheduled |

Read the three tables against each other and the strategies almost write themselves. The CPU's power is spread across many *different* structures, so no single lever dominates and the win comes from deep idle states. The GPU's power concentrates in two *replicated* structures — register file and clock tree — so the win comes from attacking those two at every granularity. The NPU's power is in the array and the memory beneath it, so the win comes from not doing multiplies (sparsity, precision) and not touching memory (reuse).

There is also one number that belongs to all three and is worth stating separately: **off-chip memory**. DRAM access energy is on the order of **hundreds of pJ to a few nJ per access at the device**, one to three orders of magnitude above an on-chip SRAM access and three to four above an arithmetic operation. In an accelerator running a memory-bound layer, the DRAM traffic can exceed everything the chip does internally. That single ratio is why "low power" at architecture level so often reduces to "move less data," and it is the connective tissue between this page and [Tensor Tiling and Data Movement](../01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/01_Tensor_Tiling_and_Data_Movement.md).

---

## 3. CPU: deep idle, fast wake, and the cost of guessing

### 3.1 The defining problem — idleness is long and unpredictable

A CPU spends most wall-clock time doing nothing at all. Even a "busy" interactive system is mostly between keystrokes, between packets, between frames. The gaps are long enough that leakage during them matters more than any dynamic saving, which makes **power gating and retention the headline levers**, and makes their two costs — wake latency and break-even residency — the numbers the whole design revolves around.

The break-even is the same arithmetic as [04 §8](04_Power_Reduction_Techniques.md) and [07 §7](07_Power_Gating_Retention_and_Wake_Sequencing.md): a state is worth entering only if the expected idle period exceeds the energy the transition costs divided by the power it saves. What is *CPU-specific* is that the idle period is unknown, so the design ships a ladder of states with increasing savings and increasing wake latency, and a governor that guesses which rung to climb.

| State family | What is off | Wake latency | Break-even idle |
|---|---|---|---|
| Clock-gated (C1-like) | core clocks | ~ns–tens of ns | tens of ns |
| Retention (C6-like, core off, state retained) | core supply; state in retention flops / retained caches | ~µs | tens of µs |
| Cluster / package off | shared cache, interconnect, PLLs | ~tens of µs to ms | ms |

A governor estimates when the next request will arrive. A state is a candidate only if its wake latency meets the response deadline and the expected residency repays entry and exit energy. [Runtime Power Management §6](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) describes the prediction policies.

### 3.2 The structures a CPU gates, from coarse to fine

- **Per-core power gating** with a header switch and retention on architectural state. This is the big one, and everything about isolation, retention, and wake sequencing in [07](07_Power_Gating_Retention_and_Wake_Sequencing.md) exists because of it.
- **Cluster/uncore gating** — the shared cache, ring or mesh, and the memory controller can drop into low-power states only when *all* cores agree, which makes the last active core the one that determines package power. This is the multi-agent problem of [08 §12](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md), and it is why "one background thread pinned to one core" is such a disproportionate power cost.
- **Per-unit clock gating** — the FPU/vector unit gated when the workload is integer (a §2.1b decode enable, worth a lot because vector units are wide), the second load/store port, the divider, the trace/debug logic.
- **Frontend gating.** When a short program loop fits in a decoded loop buffer or micro-op cache, the core can reuse decoded instructions on each iteration. Unused fetch or decode circuitry can then stop switching until the loop exits or the buffer can no longer supply the next instruction.
- **Cache way and bank enables** — way prediction or serial tag-then-data (see [09 §6.2](09_RTL_Low_Power_Design_and_Coding.md)), plus drowsy or retention modes for cold ways.

### 3.3 Speculation: the CPU's unique waste term

A CPU deliberately does work it may throw away. Mispredicted-path instructions fetch, decode, rename, issue, execute, and access caches, and every one of those is $\alpha C V^2 f$ spent on nothing. At a 5 % branch misprediction rate with a deep window, the wasted-work fraction is commonly quoted in the **10–20 %** range of core dynamic energy — a term that simply does not exist in a GPU or NPU.

Several architectural choices can reduce speculative work.

- **Better prediction** is a power optimization, not only a performance one — every avoided misprediction is avoided energy.
- **Confidence-gated speculation:** on low-confidence branches, throttle fetch or stop speculating past a certain depth. Costs a little performance, saves the wasted work.
- **Resolve branches early.** After detecting a misprediction, invalidate younger instructions fetched along the wrong path. The sooner the core does this, the fewer unnecessary register reads and execution operations it performs.
- **Do not update expensive state speculatively** where it can be deferred — this is an observability-don't-care enable ([09 §2.1e](09_RTL_Low_Power_Design_and_Coding.md)) at architectural scale.

### 3.4 Voltage, frequency, and heterogeneity

A small and a large core can implement the same ISA at different energy and latency points. A narrower pipeline may spend less energy per cycle yet need more cycles for a particular request. The relevant comparison includes the voltage each core needs, the duration of shared cache activity and time left for the package to sleep.

### 3.5 A background timer limits package sleep

A service wakes the CPU every millisecond. Moving it to a smaller core can reduce execution energy while leaving the shared interconnect awake just as often. Batching timer work may create longer package-idle intervals if latency permits. Core runtime and package-state residency distinguish the two effects.

---

## 4. GPU: replication, register files, and idleness inside a busy kernel

This is the architecture the JD-shaped job lives in, so it gets the most detail — and the framing that matters is that a GPU's low-power problem is *not* the CPU's problem at a larger scale. It is a different problem.

### 4.1 The defining problem — never fully idle, never fully busy

A GPU running a kernel is busy at the chip level and full of holes at every level below it. Warps stall on memory; lanes are masked off by divergence; the tensor unit is idle during a memory-bound phase; one shader-core partition finishes its work group before its neighbours; a fixed-function block is unused by this API path. **The idleness is real, large, and short-lived**, which points the strategy at fine-grained clock gating and away from power gating — you cannot power-gate a unit that will be needed again in twelve cycles.

Power gating still appears, but at the boundaries where idleness is long: whole shader-core clusters when the workload does not fill the chip, fixed-function blocks that this frame does not use, and the entire graphics engine between frames on a mobile part.

### 4.2 Replication is the structural fact

A GPU is tens to hundreds of copies of the same core, each with the same sub-blocks. Three consequences dominate the design:

1. **The tile is the natural domain.** Power and clock domains follow the replication boundary — per-core, per-partition, per-cluster — because that is where the design already has clean interfaces. Domain partitioning ([03](03_Low_Power_Architecture_and_Domain_Partitioning.md)) is easier here than anywhere else, and the number of domains can be large without the interface cost exploding, because every instance is identical.
2. **Gating effort amortizes.** A gating scheme designed once inside a shader core is instantiated everywhere. This is why GPU RTL goes to a granularity that would be uneconomic in a one-off block — and it is why a job description says "RTL-level low-power coding for a GPU sub-module" rather than "for the GPU": the sub-module *is* the leverage.
3. **The clock tree is enormous.** Distributing a clock across a large, highly replicated die is a substantial fraction of total power, and it is the strongest argument for gating at the root of each tile rather than only at the leaves ([09 §4](09_RTL_Low_Power_Design_and_Coding.md)).

### 4.3 The register file is the structure to know

If you remember one GPU-specific power fact, make it this one: **the register file is 15–20 % of shader-core dynamic power** — comparable to the entire clock network, and larger than any single execution unit. The reason is structural: to hide memory latency, a GPU keeps many warps resident, and each needs its full architectural register state, so the file is hundreds of KB per core and is read two or three times and written once per instruction, at full issue rate.

Four levers, all of them enable decisions expressible in RTL ([09 §6.4](09_RTL_Low_Power_Design_and_Coding.md)):

| Lever | Mechanism | Why it works |
|---|---|---|
| **Bank and gate per bank** | enable only the banks holding this instruction's operands | the operand collector already knows which banks it needs; the rest of the file need not be accessed |
| **Operand reuse / register caching** | a small cache or reuse buffer in front of the file catches operands read again immediately | instruction streams re-read the same registers constantly; a hit avoids a full RF read |
| **Bypass instead of read** | take the operand from the forwarding network when the producer just wrote it | same saving, no extra storage |
| **Lane masking on read and write** | suppress read and writeback for lanes that divergence or predication has turned off | under divergence, a large fraction of a wide access is wasted; the active mask is a free enable |

The last row generalizes into the GPU's most characteristic power idea: **the execution mask is an enable**. Divergence is usually discussed as a performance problem (idle lanes waste throughput). It is equally a power opportunity, because the mask tells you, cycle by cycle and for free, exactly which lanes' register reads, ALU operations, and writebacks are pointless.

### 4.4 The gating hierarchy of a shader core

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    CHIP["chip / cluster level<br/>power-gate whole cores when the<br/>workload does not fill the GPU;<br/>gate unused fixed-function blocks"]:::l1
    CORE["shader core level<br/>clock-gate the core when it has<br/>no resident warps; gate the tensor<br/>unit in a memory-bound phase"]:::l2
    UNIT["unit level<br/>gate texture / LSU / SFU / tensor<br/>when this instruction mix does not use them<br/>(a decode enable)"]:::l3
    WARP["warp and lane level<br/>execution-mask gating of RF reads,<br/>ALU lanes, and writeback;<br/>skip issue for a stalled warp"]:::l4
    CHIP --> CORE --> UNIT --> WARP
    classDef l1 fill:#bbf7d0,stroke:#15803d,color:#000
    classDef l2 fill:#bae6fd,stroke:#0369a1,color:#000
    classDef l3 fill:#fde68a,stroke:#b45309,color:#000
    classDef l4 fill:#e5e7eb,stroke:#4b5563,color:#000
```

Four levels, and the useful observation is that they are gated by *different owners on different timescales*: the chip level by driver and firmware over milliseconds, the core level by the work distributor over microseconds, the unit level by the decoder every few cycles, and the lane level by the execution mask every cycle. That mapping — owner, timescale, enable source — is a strong structure for answering "how would you approach low power in a GPU?"

### 4.5 The memory system, which is where a GPU's power really lives at chip level

Inside a core, the levers are the ones above. At chip level, a large GPU's power is dominated by moving data:

- **Coalescing is a power optimization.** Merging 32 lane addresses into the minimum number of memory transactions reduces both the number of L1/L2 accesses and the number of DRAM bursts. Poorly coalesced access patterns are a power bug as much as a performance bug.
- **Shared memory / scratchpad beats L1 when reuse is explicit.** An access that hits a programmer-managed scratchpad avoids tag lookup and, more importantly, avoids the traffic behind a miss.
- **HBM/GDDR interfaces are a large, and largely fixed, cost.** Their power scales with bandwidth actually used, so bandwidth reduction techniques — compression, cache-hit-rate improvements, better tiling — translate directly into watts. [HBM and Advanced Memory Systems](../01_Architecture_and_PPA/02_GPU_Architecture/02_Memory_System/02_HBM_and_Advanced_Memory_Systems.md) has the interface details.
- **Memory-side DVFS is a separate knob.** During a compute-bound phase the memory clock can drop; during a memory-bound phase the core clock can drop with little performance loss. This is the counter-based phase classification of [08 §7](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md), applied to two clock domains instead of one.

### 4.6 What a GPU sub-module low-power RTL job actually looks like

Concretely, for the kind of role that says "RTL-level low-power coding for a GPU sub-module, implementing clock gating and data gating, plus power-aware verification support":

1. **Own a sub-module** — a texture unit, an LSU slice, a tensor pipeline stage, a scheduler partition — and its power budget.
2. **Get the decomposition** on a real workload window, not a directed test ([09 §1.2](09_RTL_Low_Power_Design_and_Coding.md)). For a shader-core sub-module the answer is usually clock network first, then the local storage, then the datapath.
3. **Build the enable table** ([09 §2.3](09_RTL_Low_Power_Design_and_Coding.md)): where every candidate enable comes from — warp valid, execution mask, decode, stall, mode — with a $CGE$ estimated from the trace.
4. **Implement the gating hierarchy** — a module-level gate on the enable that says "this sub-module has no work," cluster gates per pipeline, leaves by inference — through the project's ICG wrapper, with `test_en` and a reset policy ([09 §§3–4](09_RTL_Low_Power_Design_and_Coding.md)).
5. **Isolate the wide datapaths** — filters, interpolators, address arithmetic — on their decode/valid enables ([09 §5](09_RTL_Low_Power_Design_and_Coding.md)).
6. **Shape the memory accesses** — no speculative reads whose results are discarded, per-bank and per-lane enables ([09 §6](09_RTL_Low_Power_Design_and_Coding.md)).
7. **Measure, reconcile, and defend** — per-gate $CGE$, gated-flop coverage, predicted vs measured ([09 §8](09_RTL_Low_Power_Design_and_Coding.md)).
8. **Support the power-aware verification** of whatever domain the sub-module sits in: reviewing the UPF's isolation strategies and clamp values against the sub-module's protocol, checking that its outputs clamp to safe values, and making sure its quiescence signal ("I have no outstanding work") is honest — which is exactly claim 6 of [10 §1](10_Power_Aware_Verification_and_UPF_Checking.md), and the single most common place a sub-module owner introduces a chip-level hang.

Step 8 is the one candidates underestimate. A sub-module owner's power-aware verification obligation is small but sharp: **your block's "I am quiet" signal must be true**, and your block's outputs must clamp to values the rest of the chip can survive.

### 4.7 A sparse warp still reads a wide register file

A branch leaves four of 32 lanes active. If the register file has four eight-lane slices and the four active lanes occupy one slice, three reads can be suppressed. With one active lane per slice, all four reads remain necessary. The same mask population therefore implies different energy. Bank-enable traces and data placement show whether regrouping work could help. Any reordering must preserve the kernel’s dependencies and memory behavior.

At a deeper power boundary, an inactive lane mask provides no electrical isolation. The [output clamp](10_Power_Aware_Verification_and_UPF_Checking.md) must keep a live receiver in a legal state when a whole domain loses power.

---

## 5. NPU: the machine that knows what it will do

### 5.1 The defining problem — determinism turns power management into scheduling

A compiler can assign fixed-shape operations to rows and buffers before the NPU runs. It can predict when each tile should start under the assumed memory timing. Actual start times may differ if a DMA stalls, another client uses the memory bus, or the next operation depends on the input data.

Use the schedule for decisions that remain valid under those delays.

- **Clock gating.** If the next 40 scheduled steps leave a multiply-accumulate (MAC) row idle, the compiler can supply a single early enable for the row. Advance the enable with the scheduled work and preserve any outstanding results. [09 §2.2](09_RTL_Low_Power_Design_and_Coding.md) explains why early enables matter.
- **Power gating.** Check that the shortest expected idle interval exceeds the energy break-even time and leaves enough time to wake. If the interval is uncertain, the controller needs a runtime decision.
- **DVFS.** The compiler can request an operating point for a long layer. The runtime checks whether the transition overhead and the actual completion deadline still permit that change.
- **Control energy.** For the example in §2, control accounts for 5–10% of energy. Offline scheduling removes some instruction-by-instruction decisions, but hardware must still track completion events and respond to stalls.

### 5.2 The two levers that come from the data, not the schedule

**Sparsity / zero skipping.** Weights and activations in real networks contain many zeros — structurally (pruning), naturally (post-ReLU activations), or by construction (padding, masking). If a zero product leaves the accumulator unchanged under the specified arithmetic, an early zero detector can suppress that multiply and accumulator update. Detection and control still consume energy. In RTL this is the zero-detect enable of [09 §5.6](09_RTL_Low_Power_Design_and_Coding.md); at architecture level it is a whole design axis, including compressed formats that avoid *fetching* the zeros in the first place — which is the larger saving, because the memory access dominates the multiply. Two honest caveats to state alongside the claim: unstructured sparsity costs indexing logic and irregular memory access that can eat the saving, which is why structured (e.g. N:M) sparsity exists; and the saving is workload-dependent, so it belongs in a range, not a spec.

**Precision.** Halving both widths of a simple integer array multiplier roughly quarters its partial-product count. Floating-point formats also require exponent and rounding logic, so that ratio cannot predict an FP16-to-INT8 energy saving. Narrower weights can reduce memory traffic when the layout packs them efficiently. A shared mixed-precision unit also needs [operand isolation](09_RTL_Low_Power_Design_and_Coding.md) or separate enables to keep unused upper sections from switching.

### 5.3 Dataflow and reuse: not touching memory is the biggest lever of all

Given the energy ratios of §2 — an off-chip access is orders of magnitude more expensive than a MAC — the dominant architectural decision is how much reuse the dataflow extracts before data has to move again. Weight-stationary, output-stationary, and row-stationary dataflows are, from a power point of view, three different answers to "which operand do we refuse to re-fetch?", and the tiling decision that goes with them is a power decision as much as a performance one. This is the subject of [Tensor Tiling and Data Movement](../01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/01_Tensor_Tiling_and_Data_Movement.md) and [Systolic, Spatial and Vector Dataflows](../01_Architecture_and_PPA/03_NPU_Architecture/01_Compute_Dataflows/02_Systolic_Spatial_and_Vector_Dataflows.md); the point to carry here is that an NPU architect's biggest power lever is not a gating cell, it is a loop order.

### 5.4 Scratchpad and DMA

- **Bank the scratchpad and enable one bank.** Same argument as [09 §6.2](09_RTL_Low_Power_Design_and_Coding.md), with more force, because the scratchpad is 25–40 % of the power.
- **Double-buffer, but gate the half that is not being read.** A ping-pong buffer has, by construction, one half idle at all times — an enable that is known at compile time and costs nothing to exploit.
- **Do not fetch what will be multiplied by zero.** Compressed weight formats mean the DMA moves less, which is the sparsity saving that actually dominates.
- **Right-size the transfer.** DMA burst length and alignment set how many DRAM row activations occur, and row activation is a large part of DRAM energy — see [DDR Controller](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/02_Shared_Memory/01_DDR_Controller.md).

### 5.5 The always-on NPU: duty cycling as the whole design

A large class of NPUs — keyword spotting, wake-word detection, sensor fusion, always-on vision — run a small model at a low rate, forever, on a battery. Here the power profile inverts: the chip is *off* most of the time, so **leakage during the off phase and the energy per wake dominate**, and the active-phase efficiency barely matters.

The design consequences are worth knowing because they are the mirror image of everything above: aggressive power gating with retention of only the model's essential state; a very small always-on domain holding the wake logic; a wake path that must be cheap because it fires constantly; and an energy metric of **joules per inference including the wake and sleep transitions**, not watts while running. A design that is 20 % more efficient while computing but takes 2× the energy to wake up loses at a 1 % duty cycle. This is exactly the break-even framing of [04 §8](04_Power_Reduction_Techniques.md) and [07 §7](07_Power_Gating_Retention_and_Wake_Sequencing.md), applied where it bites hardest.

### 5.6 Component-level DVFS during LLM serving (MICRO 2026)

A memory-bound decode operator can leave its systolic array waiting while its memory controller runs at capacity. A single chip-wide voltage/frequency setting couples the two. In eNPU, the compiler selects operating points for individual components and schedules transitions against operator dependencies. Asynchronous FIFOs and voltage level shifters carry commands and data across domains. The runtime can select a plan that fits the batch's latency budget. A later compute-bound batch may need full array speed again. [Xue et al., MICRO 2026, §§3–4](https://platformxlab.github.io/papers/enpu-micro26.pdf)

**Worked decision.** Suppose a tile needs 60 µs of array work overlapped with 100 µs of memory service. At 70% of nominal frequency the array needs about 86 µs, assuming its cycle count stays fixed. A 5 µs transition on the array path still fits under the memory service. If the next tile instead needs 80 µs at nominal frequency, the same choice takes about 119 µs including transition. The compiler needs a separate plan for that tile. Add FIFO stalls and voltage settling when estimating overlap on an implementation.

**Implementation and evidence.** Permit an upward clock change only after the voltage controller acknowledges the new rail level. During a transition, account for accepted commands until they retire, and verify ordering and backpressure with independently varying clocks. Measure joules per token and the fraction of requests meeting the latency target on the same arrival trace. The paper reports 6.16% area overhead on its synthesized Coral NPU implementation. Its TPU-calibrated simulation reports 16.9% prefill and 18.6% decode energy savings with zero extra service-level slack. The area and energy figures come from different experiments. [eNPU, §§3.5 and 5](https://platformxlab.github.io/papers/enpu-micro26.pdf)

#### When does a lower-power operating point save energy?

Meeting the deadline establishes timing feasibility. Evaluate the energy of the entire batch as a second condition. In an illustrative 100 µs memory-bound batch, suppose the array domain averages 12 W at the original setting and 8 W at the lower setting across the same batch window. Let the rail transitions together cost 80 µJ of extra energy beyond those averages. Other domains draw 20 W throughout. With equal runtimes the saving is $(12-8)\,\mathrm{W}\times100\,\mu\mathrm{s}-80\,\mu\mathrm{J}=320\,\mu\mathrm{J}$. At the same power difference a window shorter than 20 µs loses energy to transitions.

Now let FIFO stalls stretch the low-frequency batch to 115 µs, with the same average powers. Baseline energy is $32\times100=3{,}200$ µJ. The proposed setting uses $28\times115+80=3{,}300$ µJ and misses a 100 µs deadline. To test this on a prototype, replay the same arrivals and batch shapes, integrate domain power between identical start and completion events, and count deadline misses and FIFO-full cycles. Include both rail transitions once. If the board meter already captured them, use that integral directly.

### 5.7 A scheduled gap between layers

At 1 GHz a 200-cycle gap lasts 200 ns. If a compute tile takes several microseconds to wake, cutting power would delay the next layer. Its clock can still stop during the gap while the DMA engine fills the next buffer. The controller must keep that buffer and its completion path live. A compiler schedule predicts the earliest restart, while the actual transfer acknowledgement accounts for contention.

---

## 6. The three machines side by side

| Dimension | CPU | GPU | NPU |
|---|---|---|---|
| **Dominant idleness** | long gaps between bursts | short bubbles inside kernels | scheduled bubbles; long gaps in duty-cycled parts |
| **Is idleness predictable?** | no | partly | yes, at compile time |
| **Headline lever** | power gating + retention + C-states | fine-grained clock gating, at every level of the replication | scheduled clock gating + sparsity + precision + reuse |
| **Biggest single structure** | caches and OoO machinery | register file | MAC array and scratchpad |
| **Unique waste term** | speculation (10–20 % of core dynamic) | masked-off lanes under divergence | zeros multiplied for nothing |
| **DVFS granularity** | per core, µs response | per partition / core vs memory clock | per layer, or none |
| **Power gating granularity** | per core, per cluster | per cluster / fixed-function block; rarely per core mid-kernel | per tile; whole-engine in always-on parts |
| **Who decides** | hardware governor + OS | driver/firmware + work distributor + hardware | compiler, mostly |
| **Verification emphasis** | retention correctness, C-state sequences, multi-core ordering | many identical domains; clamp values on a wide functional interface; quiescence honesty | fewer, larger domains; the wake path in duty-cycled parts |
| **The metric** | performance per watt at a latency target; idle power | performance per watt at a thermal cap | energy per inference (or TOPS/W, with the caveats) |

The row worth memorizing is **"unique waste term."** Each machine wastes energy in a way the others structurally cannot, and naming that term is the fastest way to show you understand the architecture rather than the checklist.

---

## 7. Domain structures, compared

A sketch of how the three tend to be partitioned, because the shape of the power state table follows directly from it.

| | CPU | GPU | NPU |
|---|---|---|---|
| **Always-on island** | PMU, interrupt controller, wake logic, a few timers, debug entry | PMU, host/PCIe interface enough to receive a wake, display/scan-out on a mobile part | PMU, the wake detector (always-on parts), host mailbox |
| **Switchable domains** | one per core (+ retention), one per cluster/L3, uncore blocks | per shader-core cluster, per fixed-function block (video, display, raytracing), memory-controller partitions | per compute tile, per scratchpad bank group, DMA engines |
| **Voltage domains** | per core or per cluster; separate SRAM rail | per cluster; separate memory-system rail; separate SRAM rail | logic rail + a higher SRAM rail; sometimes a retention rail |
| **Retention scope** | architectural register state, control state; caches sometimes retained at low voltage | usually little inside a core — GPUs prefer to rebuild rather than retain; configuration and context state at cluster level | model configuration, sequencer state; weights sometimes retained in SRAM to avoid re-fetching them |
| **PST size** | large — many cores × several states each; hierarchically decomposed | moderate per instance, multiplied by identical instances | small and very regular |

A shader core that has completed its work group can accept a new one without restoring the old registers. A preempted group with live state needs a preservation or replay mechanism. A CPU switching off between interrupts must preserve the software context. An NPU may keep weights in a retention SRAM when the leakage over the idle gap costs less than fetching them from DRAM again.

---

## 8. How the verification plan differs

The nine claims of [10 §1](10_Power_Aware_Verification_and_UPF_Checking.md) apply to all three machines. Where the *effort* goes differs:

| | CPU | GPU | NPU |
|---|---|---|---|
| **Hardest claim** | 5 and 6 — retention correctness and multi-core sequence ordering; a lost architectural register is a software-visible corruption | 2 and 6 — clamp values on wide functional interfaces, and honest quiescence from many identical sub-modules | 6 and 7 — long scheduled sequences and a PST that must match a compiler's assumptions |
| **Sequence space** | huge: cores × states × orderings; needs formal on the PMU | large but *repetitive*: verify one instance thoroughly, then verify the composition | smaller and more regular; more amenable to directed sequences derived from real schedules |
| **The characteristic bug** | a core wakes with a corrupted context | a sub-module acknowledges quiescence while a memory response is in flight | the wake path in an always-on part fails after thousands of duty cycles |
| **Where emulation earns its place** | OS-driven idle/wake over billions of cycles | driver-driven frame loops with per-frame power transitions | full-model inference sequences with real weights |

---

## Estimates and design rules

The following values are illustrative planning assumptions. The actual breakdown depends on the implementation, workload and measurement boundary.

| Quantity | Value | Machine |
|---|---|---|
| Clock network share of core dynamic | 20–35 % | all three |
| GPU register file share of shader-core dynamic | **15–20 %** | GPU — the signature number |
| CPU speculation waste | ~10–20 % of core dynamic at typical misprediction rates | CPU — the unique waste term |
| NPU MAC array share | 30–50 % | NPU |
| NPU local SRAM / scratchpad share | 25–40 % | NPU |
| On-chip SRAM access energy | ~1–5 pJ (small) to 10–50 pJ (large) | all three |
| Off-chip DRAM access energy | hundreds of pJ to a few nJ | all three — the ratio that drives every dataflow decision |
| 32-bit arithmetic op energy | ~0.1–1 pJ | all three |
| Multiplier energy vs operand width | roughly quadratic | NPU/GPU precision argument |
| Clock-gated wake latency | ~ns–tens of ns | all three |
| Retention (core-off) wake latency | ~µs | CPU, mobile GPU/NPU |
| Cluster/package-off wake latency | tens of µs to ms | CPU, GPU |
| DVFS response time | µs (hardware) to ms (OS-driven) | CPU, GPU |
| Droop/adaptive-clocking response | ns | all three |

A regulator or governor that responds in microseconds cannot prevent the initial nanosecond-scale voltage dip. Local charge storage, delivery impedance and fast clock protection govern the first response. Slower control can change sustained demand and the conditions for the next burst.

---

## Design trade-offs

**1. Should a shader core power-gate between two dependent instructions?**

A warp stalls for 300 cycles at 1 GHz waiting on a memory access. Core-level power gating has a wake latency of ~5 µs.

The warp waits 300 ns. The proposed wake alone takes about 5 µs. First inspect the scheduler trace. If another resident warp issues during the miss, the core remains busy. If no warp is ready, determine which pipeline stages can stop their clocks while the memory response path stays live. Reserve power gating for a longer interval in which the whole domain can quiesce and still meet the next deadline.

**2. Precision change on an NPU.**

A 128 × 128 array issues MACs at 1 GHz. In an initial model, arithmetic consumes 40% of a 20 W system and DRAM consumes 25%. The proposed INT8 implementation uses one quarter of the FP16 arithmetic energy per MAC and halves the weight bytes.

With equal MAC count and runtime the arithmetic estimate falls from 8 W to 2 W. If weights account for 40% of DRAM energy and their contribution scales with bytes, the estimated memory saving is 5 × 0.40 × 0.5 = 1 W. The other traffic still costs energy. Quantize a representative model, verify accuracy, run the compiled graphs and check actual DRAM transactions, fallback operations and runtime. Compare joules per inference under the same accuracy and latency limits.

**3. Is one background thread worth a core?**

A package draws 2 W with all cores in a deep state and 6 W with one core active in a shallow state, because the shared cache and interconnect cannot enter their low-power state while any core is awake. A background thread wakes every 1 ms for 20 µs.

If the package could change states instantly, average power would be 0.02 × 6 + 0.98 × 2 = 2.08 W. The 980 µs gap is only an opportunity. Record package residency and wake events. Try batching five periodic jobs into one wake every 5 ms if their deadlines permit. Keep the amount of work unchanged. Check the package energy, time in deep sleep and oldest job’s latency. If another device prevents deep sleep, batching the thread may save very little. See [08 §12](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md).

**4. Lane masking under divergence.**

A 32-lane warp executes a branchy kernel where the average active-lane count is 12. Register-file reads and ALU operations are gated per lane; the clock network, scheduler, and instruction fetch are not.

Twelve active lanes out of 32 leave 62.5% of the lane work eligible for gating. If the affected register and ALU accesses account for 35% of core dynamic power, the ideal reduction is about 22% at unchanged runtime. Check the actual enable trace and instruction count. Compare a kernel that groups similar branches, including the cost of reordering and any extra memory transactions. Use energy per output at the same accuracy.

---

## Comparing completed work

For interactive CPU requests, tail latency constrains the choice of idle state. Energy includes the request and the subsequent idle interval. For sustained GPU workloads, the comparison is completed frames or batches under the same power cap after temperatures settle. For an intermittent NPU, energy per inference includes preprocessing, transfers, wake and the return to sleep. All three comparisons require the same output quality.

---

## Design check

Compare idle interval distributions and the delay each workload can tolerate. A bursty engine may amortize a wake cost that frequent short pauses cannot.

**Read next**

- [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) (the controller that runs the policies named here)
- [Power-Aware Verification](10_Power_Aware_Verification_and_UPF_Checking.md) (how each architecture's domain structure is proved)
- [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) (the peak and thermal numbers each engine generates)

## Cross-references

- **Down the stack (the levers this page applies):** [Power Fundamentals](01_Power_Fundamentals.md) — the equation, the energy-per-op numbers, and the reaction-time hierarchy. [Power Reduction Techniques](04_Power_Reduction_Techniques.md) — the lever map and every break-even used here. [Low-Power Architecture and Domain Partitioning](03_Low_Power_Architecture_and_Domain_Partitioning.md) — how the domain structures of §7 are drawn and what each boundary costs. [Block Activity and Power](02_Block_Activity_and_Power.md) — where the per-engine activity numbers of §2 come from and how to defend one.
- **Sideways (the implementation of everything named here):** [RTL Low-Power Design and Coding](09_RTL_Low_Power_Design_and_Coding.md) — the enable derivation, gating hierarchy, data gating, and memory shaping that each architecture's opportunities turn into. [Power-Aware Verification and UPF Checking](10_Power_Aware_Verification_and_UPF_Checking.md) — the verification plan whose emphasis §8 compares. [Power Gating, Retention and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) — the switch, retention, and sequence behind every "power gate" in this page. [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) — the governors, C-/P-states, and multi-agent problem behind the policy decisions.
- **The architecture books:** [CPU Architecture](../01_Architecture_and_PPA/01_CPU_Architecture/00_Index.md) — especially [CPU PPA and Physical Implementation](../01_Architecture_and_PPA/01_CPU_Architecture/00_Design_Methodology/02_CPU_PPA_and_Physical_Implementation.md) and [Speculative Execution](../01_Architecture_and_PPA/01_CPU_Architecture/02_Frontend_and_Prediction/03_Speculative_Execution.md). [GPU Architecture](../01_Architecture_and_PPA/02_GPU_Architecture/00_Index.md) — [GPU PPA and Physical Implementation](../01_Architecture_and_PPA/02_GPU_Architecture/00_Design_Methodology/02_GPU_PPA_and_Physical_Implementation.md), [SIMT Scheduling and Occupancy](../01_Architecture_and_PPA/02_GPU_Architecture/01_Core_Architecture/02_SIMT_Scheduling_and_Occupancy.md), and [Operand Collectors, Register Files and Scoreboards](../01_Architecture_and_PPA/02_GPU_Architecture/01_Core_Architecture/03_Operand_Collectors_Register_Files_and_Scoreboards.md). [NPU Architecture](../01_Architecture_and_PPA/03_NPU_Architecture/00_Index.md) — [NPU PPA and Physical Implementation](../01_Architecture_and_PPA/03_NPU_Architecture/00_Design_Methodology/02_NPU_PPA_and_Physical_Implementation.md), [Systolic, Spatial and Vector Dataflows](../01_Architecture_and_PPA/03_NPU_Architecture/01_Compute_Dataflows/02_Systolic_Spatial_and_Vector_Dataflows.md), [Tensor Tiling and Data Movement](../01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/01_Tensor_Tiling_and_Data_Movement.md), and [Sparsity, Quantization and Compression](../01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/02_Sparsity_Quantization_and_Compression.md).
- **Related questions** — [Power and Low-Power Questions](../interview_prep/02_Power_and_Low_Power_Questions.md), [Architecture and PPA Questions](../interview_prep/01_Architecture_and_PPA_Questions.md), [Condensed Cram Sheet](../interview_prep/11_Condensed_Cram_Sheet.md).

---

## References

1. M. Horowitz, "Computing's Energy Problem (and what we can do about it)," *ISSCC*, 2014. The per-operation and per-access energy ratios that underpin §2 and every dataflow argument in §5.
2. V. Sze, Y.-H. Chen, T.-J. Yang, and J. Emer, "Efficient Processing of Deep Neural Networks: A Tutorial and Survey," *Proceedings of the IEEE*, 2017. Dataflow taxonomy, reuse, and the memory-versus-compute energy argument of §5.3.
3. Y.-H. Chen, J. Emer, and V. Sze, "Eyeriss: A Spatial Architecture for Energy-Efficient Dataflow for Convolutional Neural Networks," *ISCA*, 2016. Row-stationary dataflow and measured energy breakdowns.
4. N. Jouppi et al., "In-Datacenter Performance Analysis of a Tensor Processing Unit," *ISCA*, 2017. Systolic-array power and utilization data behind §2's NPU table.
5. M. Gebhart, D. R. Johnson, D. Tarjan, S. W. Keckler, W. J. Dally, E. Lindholm, and K. Skadron, "Energy-Efficient Mechanisms for Managing Thread Context in Throughput Processors," *ISCA*, 2011. The register-file energy result and the register-caching/reuse mechanisms of §4.3.
6. S. Hong and H. Kim, "An Integrated GPU Power and Performance Model," *ISCA*, 2010. GPU component power modelling behind §2's shader-core table.
7. W. Huang et al. and the broader dynamic-thermal-management literature; plus Intel and Arm platform documentation on C-states, P-states, and PSCI. The state ladders and wake latencies of §3.1.
8. R. Kumar, K. Farkas, N. Jouppi, P. Ranganathan, and D. Tullsen, "Single-ISA Heterogeneous Multi-Core Architectures for Multithreaded Workload Performance," *ISCA*, 2004. The big.LITTLE argument of §3.4.
9. A. Buyuktosunoglu et al., work on resizable issue queues and adaptive structures; and S. Manne, A. Klauser, and D. Grunwald, "Pipeline Gating: Speculation Control for Energy Reduction," *ISCA*, 1998. The confidence-gated speculation of §3.3.
10. A. Parashar et al., "SCNN: An Accelerator for Compressed-sparse Convolutional Neural Networks," *ISCA*, 2017. Sparsity exploitation and its overheads, the honest caveats in §5.2.

---

← [Power-aware verification](10_Power_Aware_Verification_and_UPF_Checking.md) · [All chapters](../reference/Contents.md) · [Event-based power models](12_Architectural_and_RTL_Power_Modeling.md) →
