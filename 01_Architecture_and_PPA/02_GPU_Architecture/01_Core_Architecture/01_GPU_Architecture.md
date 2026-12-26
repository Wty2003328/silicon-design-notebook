# Graphics Processing Unit (GPU) Architecture — The Throughput Machine

[Course](../../../Start_Here_Learning_Path.md) · [Section](00_Index.md) · [How the tools work](../../../Tool_Theory.md)

**A branch splits 32 lanes evenly between two equal-length paths. What happens to useful work per issued instruction?**

A GPU is designed to complete large amounts of parallel work rather than minimize the latency of one control-heavy thread. A streaming multiprocessor (SM) holds many thread groups, register state, schedulers, and arithmetic lanes. When one group waits, another ready group can use the execution pipelines.

> **Prerequisites** · [OoO Execution](../../01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md) (the latency-hiding machine this page is defined *against* — the "which structure saturates first" framing and the ROB "derive what it must hold" method), [Cache Microarchitecture](../../01_CPU_Architecture/04_Cache_Hierarchy/01_Cache_Microarchitecture.md) (MSHRs, sectored lines, banking), [Memory](../00_Design_Methodology/02_GPU_PPA_and_Physical_Implementation.md) (banked / multi-ported SRAM and register-file arrays), [GPU workload and performance methods](../00_Design_Methodology/01_GPU_Workloads_Performance_and_DSE.md) (the roofline / occupancy model).

---

## 0. The design problem

The CPU book describes a **latency machine**: a CPU core spends substantial hardware on rename, a reorder buffer (ROB), issue queues, branch prediction, and large caches ([OoO Execution](../../01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md)) to reduce the time to finish *one* instruction stream. A GPU inverts the objective. It does not optimize one control-heavy thread for minimum latency; it makes the *aggregate* fast by keeping thousands of independent threads in flight so that whenever one stalls on memory, another is ready to issue. That change of goal — **throughput per watt and per mm², not single-thread latency** — drives the warp, the SIMT stack, the enormous banked register file, the coalescer, and occupancy limits.

This page takes the notebook's hardware-design lens ("*what must this block do or hold, and why — then what does that cost*", the method used for the ROB in [OoO Execution §3](../../01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md)) and applies it to the GPU. It derives the generic SM, matrix-instruction path, memory hierarchy, and occupancy rules. Generation-specific instruction encodings and capacities vary, but the architectural roles remain: hide latency with resident parallelism, amortize control through SIMT, and keep reusable tensor data near the execution pipelines.

Read the chapter as an **evolution driven by one bottleneck at a time**, not as a bag of blocks. Each added feature solves the limit exposed by the previous design and creates the next constraint:

```mermaid
flowchart TD
    A["Many independent scalar threads<br/>too much front-end cost"] -->|"share fetch, decode, issue"| B["SIMT warp<br/>one instruction, many lanes"]
    B -->|"lanes choose different paths"| C["active masks + reconvergence state"]
    C -->|"one warp waits hundreds of cycles"| D["many resident warps + warp scheduler"]
    D -->|"all contexts must switch instantly"| E["large on-chip register file"]
    E -->|"wide multiport SRAM is too costly"| F["banked RF + operand collectors"]
    B -->|"lanes generate 32 addresses"| G["memory coalescer"]
    F -->|"scalar lanes cannot feed AI peak"| H["matrix pipelines + tiled reuse"]
    G --> H
    H -->|"copy and compute serialize"| I["asynchronous copy + staged barriers"]
```

The arrows are dependencies. For example, a large register file is not an arbitrary GPU feature: it is what makes switching among resident warps a pointer/state-selection operation rather than a memory save/restore. Banking is then needed because that large file cannot economically have every logical read port demanded by a warp instruction. Later sections preserve this “problem → mechanism → new bottleneck” order.

---

## 1. Throughput, not latency — why the machine is shaped differently

Start from the constraint that decides everything. A DRAM access on a modern part costs several hundred core cycles (§7). A latency machine hides that gap with an out-of-order window: fetch far ahead, rename away false dependencies, and let ~100–300 in-flight instructions overlap the miss. But the window is bounded by the ROB/PRF (physical register file)/LSQ (load-store queue), and each extra slot costs quadratic port area and a longer wakeup path — the ILP (instruction-level parallelism) you can buy this way saturates around a few instructions per cycle ([OoO_Execution §2.3, §3.2](../../01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md)).

**The throughput machine hides the same latency with a completely different resource: independent threads.** The amount of concurrency you must keep in flight to hide a latency at a target rate is a form of Little's law:

$$N_{\text{in-flight}} \;=\; \lambda \cdot L$$

where $\lambda$ = the rate at which the machine wants to *issue* the latency-bound operation (e.g. memory instructions/cycle) and $L$ = the latency being hidden (cycles).

Little's law is the load-bearing identity, so derive it rather than quote it. Over a long window $[0,T]$ the SM issues latency-bound operations at rate $\lambda$ and each spends $L$ cycles outstanding before it clears. Count the accumulated *op·cycles* two ways: $\int_0^T N(t)\,dt = \sum_i L_i$ — the area under the in-flight-count curve $N(t)$ equals the sum of every op's residence time. Divide by $T$: the time-average in-flight count is $\overline N = \tfrac1T\sum_i L_i = \big(\tfrac{\#\text{ops}}{T}\big)\big(\tfrac{\sum_i L_i}{\#\text{ops}}\big) = \lambda\,\overline L$. The identity is *distribution-free* — it assumes only steady state (arrivals balance departures), exactly the regime a warp scheduler runs in.

Specialize to warps. Let $t_{\text{issue}} = 1/\lambda$ be the issue interval the scheduler wants to sustain ($t_{\text{issue}}=1$ cyc for a one-instruction-per-cycle slot). If each resident warp keeps at most one latency-bound op outstanding at a time, the number of *warps* that must be resident to keep that slot full while the oldest op's latency $L_{\text{mem}}$ drains is

$$W_{\text{needed}} \;=\; \big\lceil \lambda\,L_{\text{mem}} \big\rceil \;=\; \Big\lceil \frac{L_{\text{mem}}}{t_{\text{issue}}} \Big\rceil$$

where $L_{\text{mem}}$ = memory latency (cycles) and $t_{\text{issue}}$ = cycles per issue. *Worked number:* hiding $L_{\text{mem}}=400$ cycles at $t_{\text{issue}}=1$ cyc needs $W_{\text{needed}}=400$ warps. **Below that count the slot runs dry:** with $W < W_{\text{needed}}$ warps each stalling for the full latency, the issue slot is busy only a fraction $W/W_{\text{needed}}$ of cycles, so sustained issue is $\min(1, W/W_{\text{needed}})$ of peak — the 64-warp hardware cap (§7) reaches just $64/400 = 16\%$ from stalled warps alone. Real GPUs recover the missing $\sim6\times$ with *per-warp* parallelism (each warp keeping $k$ independent ops in flight, so it re-issues before stalling), which lowers the requirement to $W_{\text{needed}} = \lceil L_{\text{mem}}/(t_{\text{issue}}\,k)\rceil$ — the calculation completed in §11-problem 2.

To hide a 400-cycle miss while issuing a memory op every few cycles, you need on the order of *hundreds* of independent operations queued — far more than one thread's ROB holds, but trivially available if you have thousands of resident threads. So the design answer is **massive multithreading**: hold so many threads' state on-chip that the scheduler always finds a ready one.

Two hardware arguments say this is the *cheaper* way to buy performance when the work is abundant and parallel:

- **Amortized control (why SIMT, §2).** A scalar OoO core pays its whole front end — fetch, decode, predict, rename, schedule — *per instruction stream*. If 32 threads are executing the same instruction, running them as one **warp** amortizes one fetch/decode/schedule over 32 lanes, spending the transistors on datapath and register state instead of 32 copies of control.
- **Diminishing returns on a single core (why many small cores).** Single-thread performance scales roughly as **Pollack's rule** — $\text{perf} \propto \sqrt{\text{area}}$ — because extra area goes into ever-deeper speculation. So doubling a core's area buys ~1.4× on one thread but ~2× if spent as *two* throughput cores running independent work. When the workload is thousands of independent lanes (graphics fragments, GEMM (general matrix-multiply) tiles, batched tokens), the many-small-cores design wins decisively on throughput per mm² and per watt.

The result is a machine of **many simple SIMT cores** (Streaming Multiprocessors, §4), each holding many warps, each warp lock-stepping 32 lanes — no rename, no ROB, no speculation past a branch, and a scoreboard instead of an issue window. It is optimal exactly when the work is abundant and data-parallel, and it is *terrible* at a single latency-bound serial thread — which is why real systems pair a CPU (latency) with a GPU (throughput). The rest of this page is the consequences of that one trade.

### 1.1 How the parallel work reaches the machine — grid, block, warp

§1 says the SM must keep thousands of independent threads resident; this is *how they get there* — the system-level path a CPU has no equivalent of, because a GPU is not autonomous but a **coprocessor a host CPU drives.** Trace the work from host to lane:

1. **Host → driver → command queue.** An application on the CPU issues a **kernel launch** through a runtime (CUDA / HIP); the **driver** validates it and pushes a command onto a **stream** — an in-order queue of GPU work in host-visible memory. The GPU's front-end command processor pulls from these streams, so the CPU runs ahead asynchronously and the GPU never blocks on it; independent streams overlap copy and compute.
2. **Kernel and grid.** A **kernel** is the single function every thread runs; the launch fixes a **grid** — a 1–3-D array of **thread-blocks** (CUDA name: a *CTA*, cooperative thread array) — and the threads-per-block. The programmer chooses this shape.
3. **Work distributor → SM.** A global **work distributor** (NVIDIA's GigaThread engine) hands *whole blocks* to SMs that have room. **The block is the unit of dispatch and of resource allocation:** an SM admits a block only if it can *simultaneously* fit that block's registers, shared memory, warp slots, and a block slot — which is exactly the `min` in §7's occupancy formula. Once placed, a block runs to completion on that one SM (its threads share that SM's shared memory and can barrier-synchronize) and never migrates.
4. **Block → warps → lanes.** The SM splits each resident block into **warps** of 32 threads (§2), and the schedulers (§4) interleave *all* resident warps from *all* resident blocks to hide latency (§1).

Concretely, this hierarchy is exactly what the programmer writes: one kernel body (step 2) in which every thread derives its **own global index** from its block and lane coordinates, then touches its own data — the scalar-per-thread view SIMT exposes (§2).

```cuda
__global__ void saxpy(int n, float a, const float* x, float* y) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;  // this thread's global index
    if (i < n)                                       // guard the ragged tail block
        y[i] = a * x[i] + y[i];                      // each lane: its own i, its own data
}
// host side: 256 threads/block, ceil-divide the grid to cover all n elements
int threads = 256;
int blocks  = (n + threads - 1) / threads;
saxpy<<<blocks, threads>>>(n, 2.0f, x, y);
```

The `<<<blocks, threads>>>` launch fixes the grid shape (step 2); `blockIdx*blockDim+threadIdx` is how a lane recovers its slot in the block→warp→lane hierarchy; and the `if (i < n)` guard is block-indivisibility (step 3) made concrete — when $n$ is not a multiple of the block size the final block still dispatches *whole*, running with its surplus lanes masked off. That masked tail is the smallest instance of the packing loss the next paragraph generalizes to occupancy cliffs.

```mermaid
flowchart TB
    H["Host program"] --> R["runtime + driver"]
    R --> Q["stream / command queue"]
    Q --> CP["GPU command processor"]
    CP --> G["kernel grid"]
    G --> B0["thread block 0"]
    G --> B1["thread block 1"]
    G --> BN["thread block N"]
    B0 -->|"admit whole block if all resources fit"| SM0["SM 0"]
    B1 -->|"independent placement"| SM1["SM 1"]
    SM0 --> W0["warp 0"]
    SM0 --> W1["warp 1"]
    W0 --> L["32 per-thread lanes<br/>one issued instruction + active mask"]
```

Notice the two different scheduling levels. The chip-level distributor places **whole blocks** according to capacity; the SM-level scheduler chooses **individual eligible warps** cycle by cycle. A block cannot be split across ordinary SMs merely because some registers remain free on each. This indivisibility creates packing loss and the occupancy cliffs derived in §7.

So the "**block slots**", "**blocks**", and "**warps/block**" that appear in the occupancy formula (§7) are not free knobs — they are this dispatch hierarchy: the launch carves the grid into blocks, the work distributor packs blocks onto SMs subject to the resource `min`, and each block becomes the warps the scheduler feeds. It is also why a kernel with oversized blocks or heavy per-thread resource use launches at low occupancy — the distributor cannot fit enough blocks onto each SM. [End-to-End GPU AI Inference and Serving](../05_AI_Workloads_and_Serving/02_End_to_End_GPU_AI_Inference_and_Serving.md) follows the host/runtime queue through model steps; the hardware fact is that a GPU is a **queue-fed, block-granular work engine** attached to a CPU.

### 1.2 Complete GPU hierarchy — the memory blocks around the compute array

The previous figure follows *work*. A complete GPU also needs the structures that move, translate, cache, route, protect, and store data. The following is a representative NVIDIA-style compute GPU; GPC/TPC/SM counts and the internal partitioning vary by product.

```mermaid
%%{init: {"flowchart": {"defaultRenderer": "elk", "nodeSpacing": 34, "rankSpacing": 42, "htmlLabels": false}}}%%
flowchart TB
    HOST["host CPU + system memory"] -->|"commands, arguments, DMA descriptors"| HOSTIF["PCIe / coherent C2C / NVLink host interface"]

    subgraph GPU["GPU device / package"]
      direction TB
      FE["front end<br/>doorbells, command processor,<br/>contexts, streams, launch descriptors"]
      WD["work distributor<br/>grid / cluster / CTA allocation"]
      CE["copy / DMA engines"]
      GMMU["GMMU, TLB hierarchy, page walkers<br/>translation, protection, fault/replay"]
      PEER["NVLink / peer-fabric engines"]

      subgraph CA["compute array"]
        direction LR
        subgraph G0["GPC 0"]
          T0["TPC(s)"]
          S00["SM"]
          S01["SM"]
          CI0["cluster/SM interconnect"]
          T0 --- S00
          T0 --- S01
          S00 --- CI0
          S01 --- CI0
        end
        GN["GPC 1 ... GPC N<br/>TPCs + SMs + local distribution"]
      end

      NOC["partitioned crossbar / NoC<br/>address routing, arbitration,<br/>return routing, atomics"]

      subgraph MP["memory partitions, repeated"]
        direction LR
        L2S["L2 slice<br/>tags, data, MSHRs"]
        CMP["compression / atomic /<br/>format logic as implemented"]
        MC["HBM controller<br/>queues, channel scheduler,<br/>refresh, ECC/RAS"]
        L2S --> CMP --> MC
      end

      PWR["clock, power, thermal, reset,<br/>telemetry and RAS control"]
    end

    HOSTIF --> FE
    FE --> WD
    WD --> CA
    CE <--> HOSTIF
    CE <--> NOC
    GMMU <--> NOC
    PEER <--> NOC
    CA <--> NOC
    NOC <--> MP
    MC <--> HBM["HBM stacks<br/>channels + pseudo-channels"]
    PEER <--> REM["peer GPUs / NVSwitch"]
```

Read it in three planes:

- **Control plane:** host interface → command processor → work distributor decides *which block becomes resident where*.
- **Execution plane:** GPC/TPC/SM hierarchy fetches and issues instructions to scalar, tensor, load/store, and special-function pipelines.
- **Memory plane:** SM requests cross a NoC to an address-owned L2 slice; an L2 miss goes through its memory partition/controller to HBM. GMMU/TLBs translate virtual addresses, copy engines move bulk data, and peer engines route remote-GPU traffic.

The software-to-hardware mapping is therefore deliberately **not** one-to-one:

| Programming object | Hardware realization |
|---|---|
| CUDA stream | front-end command/dependency state; not an SM |
| kernel/grid | launch descriptor plus a dynamically shrinking set of undispatched blocks |
| block/CTA | a resource reservation that remains on one SM; several blocks may share one SM |
| optional cluster | several blocks co-scheduled within one GPC on supported hardware |
| warp | hardware scheduling state for 32 consecutive thread IDs |
| CUDA thread | architectural PC/predicate/register state; **not a permanently assigned CUDA core** |
| scalar instruction | active lanes time-multiplexed onto compatible FP/INT/SFU/LSU pipelines |
| matrix instruction | cooperative warp/warp-group operands executed by tensor pipelines |

The thread/core distinction is load-bearing. A single thread may use an integer lane for address arithmetic, an LSU for a load, an FP lane for an add, and a tensor pipeline as one participant in a cooperative MMA. Conversely, the same physical FP lanes execute instructions from many different resident warps over time. What remains resident is **state** (registers, PCs, masks, scoreboard bits), not an exclusive physical ALU.

The memory names also mix software address spaces with hardware:

| CUDA-visible name | Physical meaning |
|---|---|
| per-thread registers | allocated in a banked SM register file; compiler spills go to local address space |
| local memory | logically private but normally backed by device memory and cached—“local” does not mean on-chip |
| `__shared__` memory | block-owned allocation in the SM's software-addressed shared SRAM |
| distributed shared memory | remote access to member blocks' separate SM shared memories inside a co-scheduled cluster |
| global/device memory | virtual address space usually backed by HBM, but it may map to peer/system memory |
| L1/TEX and L2 | hardware-managed caches, not storage declared by a CUDA qualifier |
| unified memory | virtual-memory placement/migration/coherence policy, not a new physical memory tier |

Trace one `x = a[i]` load: 32 threads compute 32 addresses → one warp load issues → the LSU applies the active mask and coalesces addresses into sector requests → TLB/L1 lookup → NoC routes misses to the owning L2 slice → the memory controller schedules HBM on an L2 miss → returning sectors are matched to the warp, destination register, and lanes → the scoreboard clears and dependent instructions become eligible. Software chooses `i` and the layout; hardware performs the coalescing, caching, routing, scheduling, and return matching.

---

## 2. SIMT — amortizing the front end over 32 lanes

The **warp** (NVIDIA: 32 threads; AMD wavefront: 32 or 64) is the load-bearing design decision. One instruction is fetched, decoded, and scheduled *once* and executed on 32 datapath lanes in lock-step — Single-Instruction, Multiple-Thread. SIMT is *not* the same bargain as SIMD (single-instruction, multiple-data):

- **SIMD** (a CPU vector unit, [CPU Architecture](../../01_CPU_Architecture/01_Core_Foundations/01_CPU_Architecture.md)) exposes the vector *width to the programmer/compiler*: you write a 512-bit operation and are responsible for masking, alignment, and remainder loops.
- **SIMT** exposes a *scalar thread* programming model; the hardware groups threads into warps and lock-steps them. Each lane has its **own registers and its own memory address**, so lanes can follow data-dependent addresses and (with a cost, §3) data-dependent control flow. This is what makes GPUs pleasant to program relative to hand-vectorized SIMD, and it is a *hardware* choice: the SM builds per-lane register addressing and per-lane address generation into the datapath.

From "one instruction drives 32 lanes," derive what the hardware must hold for each warp:

1. **A single PC** (program counter) (pre-Volta) or a convergence-optimized set of per-thread PCs (Volta+, §3) — the warp advances through the program together.
2. **An active mask** — 32 bits saying which lanes participate in this instruction (lanes are masked off at warp edges and under divergence).
3. **The full register state of every lane, for every resident warp at once** — because the whole latency-hiding scheme (§1) depends on switching warps for free, which is only possible if no context ever has to be saved/restored (§4, §5).

That third item is the expensive one and the reason the register file dominates the SM. Everything in §4–§5 follows from it.

```mermaid
flowchart LR
    F["one fetched warp instruction"] --> D["decode once"]
    D --> P["warp PC + control"]
    P --> M["32-bit active mask"]
    M --> L0["lane 0<br/>private registers"]
    M --> L1["lane 1<br/>private registers"]
    M --> LX["..."]
    M --> L31["lane 31<br/>private registers"]
    L0 --> O["lane-wise results / addresses"]
    L1 --> O
    L31 --> O
```

The shared instruction does **not** mean shared data. Every active lane substitutes its own register operands, produces its own result, and may calculate a different address. The active mask gates architectural effects: an inactive lane must not update its destination register, issue a memory side effect, or count as a participating lane in the wrong synchronization operation.

---

## 3. Warp divergence and reconvergence — the hardware cost of the SIMT bargain

SIMT promises a scalar programming model, but the hardware issues *one* instruction per warp per cycle. So the moment a branch sends some lanes one way and the rest another, the machine faces a problem it must solve in hardware. Derive the mechanism the way we derived the ROB's fields ([OoO_Execution §3](../../01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md)) — from the jobs it must do:

1. **It must remember which lanes go which way.** A divergent branch splits the 32-bit active mask into a *taken* subset and a *not-taken* subset. Both subsets have work to do, but only one instruction can issue at a time — so the hardware must **serialize the paths**, executing one subset under a reduced mask while the other waits.
2. **It must know where the paths rejoin, so it can stop serializing.** Left alone, once-diverged lanes would run separate paths forever and the 32× throughput collapses permanently. Hardware picks the **immediate post-dominator (IPDOM)** of the branch — the first instruction *every* path must reach — as the reconvergence point, and re-merges the full mask there.
3. **It must nest correctly**, because a branch inside a branch splits an already-reduced mask.

The structure that satisfies all three is a **per-warp SIMT reconvergence stack**. Each entry is a triple `(next-PC, active-mask, reconvergence-PC)`. On a divergent branch the hardware pushes the two path entries plus the reconvergence entry; it executes each path with its reduced mask; when a path's PC hits the reconvergence-PC it pops, and when the stack unwinds to the reconvergence entry the full mask is restored. This is a genuine hardware block — a small stack SRAM per warp plus the mask-manipulation datapath — and it is what a GPU has *instead of* a branch predictor and misprediction-recovery machinery.

```mermaid
flowchart TB
    BR["branch at PC B<br/>active mask = 11111111"] --> SPLIT{"evaluate predicate<br/>for every active lane"}
    SPLIT -->|"taken mask = 11001010"| T["execute taken path<br/>PC = T, mask = 11001010"]
    SPLIT -->|"defer"| ST["stack entry<br/>PC = N, mask = 00110101,<br/>reconverge = R"]
    T --> RT["taken path reaches R"]
    RT --> POP["pop deferred entry"]
    POP --> N["execute not-taken path<br/>PC = N, mask = 00110101"]
    N --> RN["not-taken path reaches R"]
    RN --> JOIN["restore mask = 11111111<br/>continue at R"]
```

This trace uses eight bits only to stay readable; a real NVIDIA warp mask has 32 bits. The stack stores **control context**, not lane register data—the latter never left the register file. A nested branch pushes another context, which is why stack depth and overflow handling are real implementation concerns.

**The cost is throughput, and it is quantifiable.** While a warp runs a divergent region, masked-off lanes do no useful work, so the SIMT execution efficiency is

$$\eta_{\text{SIMT}} \;=\; \frac{\overline{\text{active lanes per issued instruction}}}{32}$$

A fully divergent 32-way branch (e.g. a `switch` on `threadIdx`) drops $\eta$ toward $1/32 \approx 3\%$ — the hardware still issues 32-wide but 31 lanes are dark. This is *the* first-order GPU performance rule and it is a direct consequence of amortizing one front end over 32 lanes: you save the control, you pay it back whenever the lanes disagree. Memory divergence (lanes wanting scattered addresses) is the same pathology one level down, and its hardware answer is the coalescer (§6).

**How often is that cost paid? Almost always, for a data-dependent branch.** Model each lane as taking the branch independently with probability $p$; the warp stays convergent only if all 32 lanes agree, so it diverges with probability

$$P_{\text{div}} \;=\; 1 - p^{32} - (1-p)^{32}$$

which is unforgiving: even a lightly-taken branch ($p=0.1$) diverges a warp **~97 %** of the time ($0.9^{32}\approx 0.034$), and a balanced one ($p=0.5$) essentially always. A data-dependent branch *inside* a warp is the common case, not the corner case — which is why hoisting branches to be uniform across a warp is a first-order rule, not a micro-optimization. Once split into a taken side of length $\ell_T$ and a not-taken side $\ell_N$ that run back-to-back, the region's efficiency is $\eta = (q\,\ell_T + (1-q)\,\ell_N)/(\ell_T+\ell_N)$ for a taken fraction $q$ — exactly $1/2$ for any balanced if-else, and multiplied down again by every *nested* level of divergence. The reconvergence stack bounds the damage (paths are guaranteed to re-merge at the IPDOM) but cannot erase it.

**Derive the region efficiency from lane-cycles.** SIMT efficiency is, by definition, the fraction of issued lane-slots that do useful work: $\eta_{\text{SIMT}} = (\text{useful lane-instructions}) / (32\times\text{issued instructions})$. Take one un-nested if-else whose taken arm is $\ell_T$ instructions run by $k$ lanes and whose not-taken arm is $\ell_N$ instructions run by the other $32-k$. Because only one instruction issues per cycle the arms run *serially*, so the region costs $\ell_T+\ell_N$ issued instructions, each occupying all 32 lane-slots — $32(\ell_T+\ell_N)$ lane-slots total — while the useful lane-instructions number only $k\ell_T + (32-k)\ell_N$. Hence

$$\eta \;=\; \frac{k\,\ell_T + (32-k)\,\ell_N}{32\,(\ell_T+\ell_N)} \;=\; \frac{q\,\ell_T + (1-q)\,\ell_N}{\ell_T+\ell_N}, \qquad q=\frac{k}{32}$$

with $q$ = fraction of lanes taking the branch. For **balanced arms** $\ell_T=\ell_N$ the length cancels and $\eta=\tfrac12$ *for every split $q$*: an if-else halves throughput whether it splits 16/16 or 1/31, because the machine pays for both arms' *lengths* no matter how many lanes walk each. Stated as time, this is the **reconvergence cost** — an idealized per-lane MIMD (multiple-instruction, multiple-data) would run the arms concurrently in $\max(\ell_T,\ell_N)$ cycles, but SIMT serialization takes $\ell_T+\ell_N$, a slowdown of $(\ell_T+\ell_N)/\max(\ell_T,\ell_N)$, exactly $2\times$ for balanced arms. The reconvergence stack *bounds* this (the IPDOM re-merge guarantees the paths rejoin, so the penalty is set by branch structure, never unbounded), and **nesting composes multiplicatively**: $d$ independent balanced levels give $\eta = 2^{-d}$ — a 3-deep balanced nest is already $\eta=\tfrac18=12.5\%$, since each level halves the mask of the region beneath it.

*Worked number — a data-dependent branch.* A warp executes `if (data[i] > 0)` with per-lane taken probability $p$ and equal arms $\ell_T=\ell_N=10$. At $p=0.5$ it diverges with probability $P_{\text{div}}=1-2(0.5)^{32}\approx 1$; given divergence $\eta=\tfrac12$, so the region issues $\ell_T+\ell_N=20$ instructions to deliver the useful work of 10 — a hard $2\times$ loss. At $p=0.1$ it still diverges $P_{\text{div}}=1-0.9^{32}-0.1^{32}\approx 96.6\%$ of the time, and — the counter-intuitive part — the efficiency is *still* $\eta=\tfrac12$ in issued-slots, because balanced arm *lengths*, not the 90/10 lane split, set the cost: ~97% of warps have at least one lane on each arm, so both 10-instruction arms are issued regardless. The lever is therefore the arm *length*, not the branch probability: **predication** turns a short arm into masked straight-line code (no second arm issued at all), which is why compilers predicate small, unbalanced `if`s and branch only when both arms are long.

**Independent Thread Scheduling (ITS)** changed the *bookkeeping*, not the physics. Volta-generation and later NVIDIA designs give each thread its own PC and call stack and let the scheduler interleave diverged sub-groups, enabling finer-grained progress and synchronization. Diverged paths still consume separate issue opportunities: ITS improves flexibility and correctness, not the $\eta_{\text{SIMT}}$ ceiling. The trade-off is more per-thread convergence-tracking state. The software contract is to keep control flow uniform where possible; the hardware lesson is that reconvergence is a *paid-for* structure. [Advanced GPU Execution](04_Independent_Thread_Scheduling_and_Asynchronous_Pipelines.md) treats the scheduling and synchronization consequences in depth.

---

## 4. The Streaming Multiprocessor as a hardware block

The SM (AMD: Compute Unit) is the GPU's core — one throughput engine. Do not memorize its parts; *derive* them from the jobs §1–§3 hand it, exactly as the ROB's fields fell out of its three jobs:

1. **Keep enough independent warps resident to hide memory latency (§1).** ⇒ **warp slots** (a hardware cap on resident warps) and — the killer requirement — a **register file large enough to hold the live registers of *every* resident warp simultaneously**, so a warp switch is a pointer change with **zero save/restore** (§5). This is the opposite of a CPU, which context-switches by spilling registers to memory.
2. **Every cycle, pick a ready warp and issue it (§1, §3).** ⇒ **warp scheduler(s)** plus a **scoreboard** that marks a warp ineligible while its next instruction's source registers are still pending (a long-latency load in flight). No rename, no ROB — dependence is enforced by *not scheduling* a warp until its operands land, and latency is hidden by issuing *other* warps meanwhile.
3. **Feed wide datapaths with 3-operand instructions without a prohibitively multi-ported RF.** ⇒ a **banked register file + operand collector** (§5).
4. **Execute the actual instruction mix.** ⇒ **execution units**: FP32/INT arithmetic logic unit (ALU) lanes, **special-function units (SFUs)** for operations such as exponential and reciprocal square root (typically range reduction plus tables/interpolation or iterative refinement — [Floating_Point §8.7](../../../00_Fundamentals/04_Floating_Point.md)), **load/store units** with the coalescer (§6), and **matrix pipelines** that execute cooperative matrix multiply–accumulate (MMA) instructions (§4.1). No one pipeline replaces the others: an AI kernel commonly uses matrix units for dot products, SIMT/SFU lanes for address math and softmax, and load/store/asynchronous-copy units for tile movement.
5. **Supply operands with on-chip reuse and lane-to-lane sharing.** ⇒ a **shared-memory / L1 pool**: a banked SRAM that is *part* software-managed scratchpad (explicit reuse, tiling) and *part* hardware cache.

Modern SMs partition items 2–4 into **processing sub-partitions** (typically 4), each with its own scheduler, RF slice, and execution lanes, so scheduling and operand delivery stay local and scale by replication rather than by ever-wider shared structures. Conceptually:

```mermaid
%%{init: {"flowchart": {"defaultRenderer": "elk", "nodeSpacing": 45, "rankSpacing": 45, "htmlLabels": false}}}%%
flowchart TB
    L1I["L1 I-cache + per-warp instruction buffers"]:::ic
    subgraph SM["Streaming Multiprocessor — one throughput core"]
      direction TB
      subgraph SP["Processing sub-partition (x4)"]
        direction TB
        SCHED["Warp scheduler + scoreboard<br/>(choose a READY warp; no OoO window)"]:::sched
        RF["Register-file slice<br/>(banked SRAM — holds ALL resident warps' state)"]:::rf
        OC["Operand collector<br/>(bank arbiter feeds 3-operand FMA)"]:::oc
        EU["Execution units<br/>FP32/INT lanes | SFU | Tensor Core | LSU(+coalescer)"]:::eu
      end
      SMEM["Shared memory / L1 data<br/>(banked scratchpad + cache)"]:::mem
    end
    HBM["L2 shared and sliced, then HBM"]:::mem
    LEG["Legend: thin solid border is control and issue;<br/>dashed border is storage;<br/>thick border is arithmetic"]:::leg
    L1I --> SCHED --> OC
    RF <--> OC --> EU
    EU <--> SMEM
    SMEM <--> HBM

    classDef ctrl fill:#fde68a,stroke:#b45309,color:#000,stroke-width:1px
    classDef mem fill:#bae6fd,stroke:#0369a1,color:#000,stroke-width:2px,stroke-dasharray:6 3
    classDef exec fill:#bbf7d0,stroke:#15803d,color:#000,stroke-width:4px
    classDef leg fill:#ffffff,stroke:#666,color:#000
    class L1I,SCHED,OC ctrl
    class RF,SMEM,HBM mem
    class EU exec
```

**Contract.** Colour, border style, and border weight all encode the same three-way split, so the figure survives greyscale printing and colour-blind reading: **control and issue** (instruction supply, scheduling, operand arbitration), **storage** (register file, scratchpad, cache tiers), and **arithmetic**. Every arrow is operand or instruction flow; a bidirectional arrow means the block both supplies and receives data.

**Trace one FMA.** `L1I` delivers the instruction to `SCHED`, which finds a warp whose scoreboard bits are clear and issues it to `OC`. `OC` arbitrates the banked `RF` over several cycles until all three operands are collected, then releases them to `EU`. A result destined for reuse lands in `SMEM`; a miss there goes out to `HBM`. Note the shape of the storage class: three of the seven blocks are memory, and they are the only blocks the occupancy budget competes for.

**The trade-off it illustrates.** Replicating items 2–4 per sub-partition keeps scheduling and operand delivery local, but `SMEM` and `HBM` stay shared across all four sub-partitions. Adding sub-partitions therefore scales issue and arithmetic linearly while leaving the storage tier fixed — which is precisely why occupancy is capped by register and shared-memory footprint rather than by scheduler throughput.

### 4.1 Matrix execution is a cooperative dataflow, not one giant scalar instruction

An MMA instruction computes a small matrix update

$$D=A\times B+C$$

but its operands and result are **distributed across a cooperating lane group** rather than stored as four ordinary scalar registers. A compiler/kernel maps fragments of $A$, $B$, and accumulator $C$ to lanes, registers, shared memory, or a matrix-adjacent storage structure. The matrix instruction then drives many fused multiply–accumulate datapaths from one scheduled operation. That is how the front-end and instruction-issue cost is amortized over far more arithmetic than an ordinary lane-wise FMA.

Trace one tiled matrix multiply through the SM:

1. **Coalesced global load.** Producer lanes or an asynchronous tensor-copy engine read aligned tiles from HBM/L2.
2. **Shared-memory staging.** Tiles enter a banked scratchpad in a layout chosen to avoid bank conflicts and match matrix-fragment consumption.
3. **Barrier/phase handoff.** Consumers cannot read a buffer until the copy completes; producers cannot overwrite it until the last consumer releases it.
4. **Fragment delivery.** Register-file banks, operand collectors, shared-memory ports, and any matrix-adjacent storage feed the MMA pipeline.
5. **Matrix issue and accumulation.** A warp or cooperating warp group issues MMA operations while accumulator fragments remain live across the reduction dimension.
6. **Epilogue.** SIMT lanes apply scaling, bias, activation, quantization, or residual operations and coalesce the output store.

With transfer time $T_L$, matrix time $T_M$, and epilogue time $T_E$, a correctly buffered steady-state pipeline approaches

$$T_{tile}\ge\max(T_L,T_M,T_E),$$

not their sum. Achieving that bound requires enough buffers and independent matrix groups, but each buffer consumes shared memory and each accumulator consumes register or matrix-storage capacity. The resource trade is therefore circular: deeper buffering hides latency, raises per-block state, may reduce occupancy, and can leave too few blocks to tolerate remaining stalls.

Matrix peak rate also assumes the requested data type, instruction shape, and sparsity mode, and it counts issued arithmetic rather than useful model work. Edge tiles, padding, masked elements, rejected speculation, or sparse metadata can consume hardware operations without contributing useful output. [AI Workload and Operator Mapping](../05_AI_Workloads_and_Serving/01_AI_Workload_and_Operator_Mapping.md) connects this datapath to GEMM, attention, quantization, and decode shapes; [Advanced GPU Execution](04_Independent_Thread_Scheduling_and_Asynchronous_Pipelines.md) derives the asynchronous/barrier machinery.

### 4.2 Mixed-precision numerics and 2:4 structured sparsity

§4.1 warned that the matrix pipeline's peak "assumes the requested data type, instruction shape, and sparsity mode." Both are load-bearing, and in opposite ways: the input/accumulate **format pairing** sets the peak *and* whether the result is even correct, while the **sparsity mode** sets how many of the issued multiplies are real work. Derive each from the job it must do, as with the ROB fields (§4) and the reconvergence stack (§3).

**Why the multiplier is narrow but the accumulator must stay wide.** A matrix multiply–accumulate reduces along a contraction dimension $K$: every output is a dot product $\sum_{i=1}^{K} a_i b_i$ folded into $C$. Two different numeric pressures act on the two halves of that MAC.

- *The multiply* $a_i b_i$ is where area and energy live. A floating-point multiplier is an $O(p^2)$ partial-product array in the significand width $p$ ([Floating_Point §6](../../../00_Fundamentals/04_Floating_Point.md)), so halving the input mantissa roughly **quarters** the multiplier — the entire reason to feed a tensor core a narrow format: 16-bit floating point (FP16, $1\!\cdot\!5\!\cdot\!10$), brain floating-point 16-bit (BF16, $1\!\cdot\!8\!\cdot\!7$), TensorFloat-32 (TF32, $1\!\cdot\!8\!\cdot\!10$), 8-bit floating point (FP8), or 4-bit floating point (FP4). Narrow inputs are cheap.
- *The accumulate* is where **error** lives, and it cannot be narrowed. A $K$-term sum accumulates rounding error that grows with $K$ ([Floating_Point §6](../../../00_Fundamentals/04_Floating_Point.md)): worst case $\lesssim (K-1)\,u\sum_i|t_i|$, and as a zero-mean random walk $\sim\sqrt{K}\,u\,\|t\|$, where $u=2^{-p_{acc}}$ is the *accumulator's* unit roundoff.

Derive the required accumulator width. To retain $b$ good bits in the result the accumulated relative error must stay below $2^{-b}$, so (worst case) $K\,2^{-p_{acc}}\lesssim 2^{-b}$, i.e.

$$p_{acc}\;\gtrsim\; b+\log_2 K\quad(\text{worst case}),\qquad p_{acc}\;\gtrsim\; b+\tfrac12\log_2 K\quad(\text{stochastic}).$$

The accumulator must carry **about $\log_2 K$ mantissa bits more than the target precision.** The failure it averts is *swamping*: once the running sum exceeds a term by more than the accumulator's unit-in-the-last-place, that term rounds entirely away, so accumulating a long reduction in the *input's* narrow precision silently discards most of the products. Hence the universal tensor-core datapath — and the reason §4.1's accumulator fragments "remain live across the reduction dimension": **multiply narrow, accumulate wide**, FP16/BF16/FP8 in, a 32-bit floating point (FP32) accumulator out. *Worked number:* a $K=4096$ reduction needs $\log_2 4096 = 12$ extra mantissa bits (worst case), 6 (stochastic). Accumulate it in FP8 E4M3 (significand $p_{acc}=4$, unit roundoff $u=2^{-4}$) and the error is $\sim 4096\times2^{-4}=256\times$ the terms — pure noise; accumulate in FP32 ($p_{acc}=24$, $u=2^{-24}$) and it is $4096\times2^{-24}=2^{-12}$ relative, twelve good bits, adequate. The narrow multiplier was free; a narrow accumulator would have destroyed the GEMM (general matrix multiplication).

**The format ladder (peak).** The $1/p^2$ *multiplier-area* law is an upper bound on what narrowing buys — on its own a halved mantissa would quadruple density — but shipped tensor cores step in **2×** increments, because the FP32 accumulator, operand delivery, and register-file bandwidth do not narrow with $p$ and come to dominate. Normalizing FP16/BF16 to $1\times$: TF32 $\approx\tfrac12\times$ (it carries FP16's 10-bit significand in a wider exponent field, so its half rate is a datapath/product decision, not the $1/p^2$ law), FP8 $\approx 2\times$, FP4 $\approx 4\times$. *Worked number:* an H100-class part sustains $\approx 990$ TFLOP/s dense FP16 and $\approx 1980$ TFLOP/s dense FP8; a Blackwell-class part adds FP4 for a further $\sim2\times$. A peak-TFLOP headline is therefore meaningless without naming the format, and the format is bounded *below* by the range/precision the workload tolerates ([Floating_Point §7](../../../00_Fundamentals/04_Floating_Point.md): training buys exponent range, inference spends its last bits on mantissa precision).

**2:4 structured sparsity (a second, orthogonal $2\times$).** Prune the weight matrix so that in every group of four consecutive weights along $K$ exactly two are nonzero. Store the two survivors densely plus, for each survivor, a **2-bit position index** naming its slot within the four — four metadata bits per group of four. The (sparse) tensor core reads that metadata and uses it to drive a $4\!\rightarrow\!2$ selection on the activations: of the four activations the group spans along $K$, only the two that pair with surviving weights are routed into the two MAC lanes. Half the products are never formed, so a given reduction finishes in half the MAC issues:

$$\text{peak}\;\propto\;\underbrace{\frac{1}{p_{in}^2}}_{\text{format}}\;\times\;\underbrace{\frac{1}{1-s}}_{\text{sparsity}},\qquad s=\tfrac12\ (\text{2:4})\;\Rightarrow\;2\times .$$

The metadata **co-travels** with the compressed weight fragment under one valid/tag; if the value and index streams ever separate under backpressure, every later product multiplies the *wrong* activation — the same alignment hazard the NPU sparse datapath guards ([Sparsity, Quantization, and Compression](../../03_NPU_Architecture/02_Mapping_and_Memory/02_Sparsity_Quantization_and_Compression.md)). *Worked number and its caveat:* 2:4 stacks on the format — dense FP16 $990\to$ sparse FP16 $\approx1980$ TFLOP/s; dense FP8 $1980\to$ sparse FP8 $\approx3960$. But 2:4 is a *lossy weight transform*: forcing two-of-four to zero on a fixed pattern discards half the parameters regardless of their importance, so accuracy typically needs retraining/fine-tuning to recover and some layers cannot recover at all. The metadata is a tax that grows as values narrow — four bits atop $2\times16=32$ bits of FP16 survivors is $\sim11\%$, but atop $2\times4=8$ bits of FP4 survivors is $\sim33\%$, eroding much of the win.

**Trade-off — when dense or higher precision is required.** *Format:* narrow inputs raise peak but shrink range/precision, so keep FP32/TF32 or FP16-with-FP32-accumulate for a numerically fragile reduction (long $K$, tight tolerance, unvalidated low-precision accuracy) and for training that needs gradient range ([Floating_Point §7](../../../00_Fundamentals/04_Floating_Point.md)); the accumulator stays wide in every case. *Sparsity:* 2:4 is the **only** sparsity a dense tensor core accelerates — unstructured 90%-zero weights get $0\times$ speedup because the MAC array is dense and would need a gather ([Sparsity, Quantization, and Compression](../../03_NPU_Architecture/02_Mapping_and_Memory/02_Sparsity_Quantization_and_Compression.md)) — so run **dense** when the model cannot absorb a fixed 50% structured prune, when the weights are not pre-pruned (2:4 is a *static weight* property and cannot exploit dynamic activation sparsity), or when the metadata/decode overhead on a very narrow format exceeds the arithmetic saved. Both levers also cut the bytes moved per value, raising arithmetic intensity and pushing a kernel rightward across the roofline knee (§7; §11-problem 3). [AI Workload and Operator Mapping](../05_AI_Workloads_and_Serving/01_AI_Workload_and_Operator_Mapping.md) applies the format and sparsity choices to GEMM, attention, and decode shapes.

The unifying idea, and the reason to read the SM this way: **an SM is a machine that converts *resident parallelism* into *sustained issue*, and its throughput is set by whichever resource runs out first** — warp slots, registers, shared memory, an execution-unit's initiation interval, operand-delivery bandwidth, or memory bandwidth. That is the same “which structure saturates first” diagnosis as the out-of-order core and exactly what a GPU timing simulator reports. Vendor-specific counts should be taken from the target architecture documentation rather than generalized across generations.

---

## 5. The register file and operand delivery — the SM's defining structure

The SM's largest and most characteristic SRAM is not a cache — it is the **register file**. A datacenter-class SM holds **256 KB of registers (65,536 × 32-bit)**, *bigger than its L1*. That inversion is the whole point of §1: the RF must hold **all resident threads' registers at once** so that switching warps costs nothing. Size it: with $W_{\max}$ resident warps of 32 lanes each using $r_t$ registers per thread,

$$R_{\text{needed}} \;=\; W_{\max}\cdot 32 \cdot r_t \quad(\times 4\,\text{B})$$

where $W_{\max}$ = hardware warp-slot cap (e.g. 64), $r_t$ = registers/thread. At 64 warps × 32 lanes × 32 registers × 4 B = 256 KB — which is exactly why the file is that big. The zero-cost context switch that makes latency-hiding work is *bought* with this SRAM.

You cannot build a 256 KB SRAM with enough true ports to feed 32 lanes × 3 operands (FMA: $a\cdot b+c$) every cycle — a true multi-ported array's area grows as $O(\text{ports}^2)$ ([Memory](../00_Design_Methodology/02_GPU_PPA_and_Physical_Implementation.md) on multi-port SRAM). So the RF is built from **many single-ported banks** (4-byte interleaved, ~32 banks), and an **operand collector** arbitrates bank accesses across cycles to assemble each instruction's operands. When two operands a warp needs live in the same bank, they **bank-conflict** and serialize — a real, if second-order, throughput limiter that good register allocation avoids. This is the same area-vs-bandwidth trade as the CPU PRF ([OoO_Execution §2.3](../../01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md)), pushed to an extreme by the 32-wide, all-threads-resident requirement.

The consequence that ripples upward: **registers-per-thread is a hard cap on how many warps can be resident**, hence on how much latency the SM can hide. A kernel that uses 64 registers/thread can keep at most half the warps of one that uses 32 — this is the register term of the occupancy limit in §7, and it is why "register pressure" is a first-order GPU tuning knob.

---

## 6. Memory coalescing — why it exists and the hardware that does it

Section 3 was control divergence; this is its memory twin. A single warp LD/ST presents **32 independent byte addresses** (SIMT gives every lane its own address, §2). But DRAM and caches do not move bytes — they move **fixed-granularity blocks**: GPUs transact global memory in **32-byte sectors**, four of which make a 128-byte L1 line. If the hardware naively issued one transaction per lane, a warp load would cost up to 32 transactions and waste most of the bytes fetched.

**The coalescer** — a hardware unit in the Load/Store Unit — exists to prevent that. It inspects the 32 active per-lane addresses *at issue time* and merges them into the **minimum set of aligned sector transactions** that covers them:

```mermaid
flowchart TD
    A["32 lane addresses + byte enables<br/>inactive lanes removed"] --> S["sector-index calculation<br/>floor(address / 32 B)"]
    S --> M["merge equal sector indices<br/>combine byte masks"]
    M --> T0["sector request 0<br/>address + requested bytes"]
    M --> T1["sector request 1"]
    M --> TN["sector request N-1"]
    T0 --> C["L1 / L2 / memory"]
    T1 --> C
    TN --> C
    C --> R["response fragments<br/>tagged by warp + destination + lane"]
    R --> WB["reassemble and write active lanes"]
```

The coalescer must preserve enough identity to reverse the merge: transaction responses return at sector granularity, but architectural completion is per destination lane. Partial hits, misses, replays, and faults therefore require a pending-fragment mask or count; the destination scoreboard cannot clear when only the first sector returns.

$$N_{\text{txn}} \;=\; \Big|\big\{\ \lfloor a_i / G \rfloor \;:\; i \in \text{active lanes}\ \big\}\Big|$$

where $a_i$ = byte address of lane $i$ and $G$ = transaction granularity (32 B). Best case — 32 lanes read 32 consecutive 4-byte words — the addresses fall in one or a few sectors and the warp is served in the fewest transactions (a 128-byte line = 4 sectors, fully utilized). Worst case — a scattered/strided pattern — every lane lands in a different sector and $N_{\text{txn}}$ explodes toward 32, so the warp fetches up to 32× the bytes it uses and effective bandwidth collapses by the same factor.

Formalized, this is the memory analogue of $\eta_{\text{SIMT}}$ (§3): with $n_a$ active lanes each consuming $w$ bytes, the fraction of moved bytes actually used is

$$\varepsilon \;=\; \frac{n_a\,w}{N_{\text{txn}}\cdot G}$$

which is **1** for a stride-1 float warp ($32\times4 / (4\times32)$) and as low as **1/8** when each lane lands in its own 32-byte sector to use 4 bytes ($32\times4 / (32\times32)$). Coalescing is thus the same "keep the 32 lanes in agreement" discipline as branch convergence, moved from the control plane to the address plane — and the two efficiencies multiply (§11).

**Bounds and the three canonical patterns.** Two inequalities frame $N_{\text{txn}}$: you can never do better than packing the useful bytes into full sectors, $N_{\text{txn}}\ge\lceil n_a w/G\rceil$, nor worse than one sector per lane, $N_{\text{txn}}\le n_a$. So $\varepsilon = \tfrac{n_a w}{N_{\text{txn}} G}\le 1$, with equality iff the accessed words exactly tile whole sectors. Evaluate the three patterns every GPU programmer learns, for an aligned warp of $n_a=32$ lanes reading $w=4$-byte words at granularity $G=32$ B (8 words/sector):

- **Unit stride (stride-1).** The 32 words are contiguous, spanning $32\times4=128$ B $=4$ full sectors: $N_{\text{txn}}=4$, $\varepsilon=\tfrac{32\cdot4}{4\cdot32}=1$. Perfect — the case data layout should always target.
- **Power-of-two stride $s$ (in words).** Consecutive lanes are $4s$ B apart, so $8/s$ lanes share a sector (for $s\le 8$) and the warp touches $N_{\text{txn}}=4s$ sectors, each only $1/s$ used: $\varepsilon = 1/s$. Stride-2 → $N_{\text{txn}}=8,\ \varepsilon=\tfrac12$; stride-4 → $16,\ \tfrac14$. Once $s\ge 8$ (stride $\ge32$ B) every lane owns a sector: $N_{\text{txn}}=32,\ \varepsilon = w/G = \tfrac18$.
- **Random / scattered (`a[idx[i]]`).** Model the 32 sector-indices as i.i.d. uniform over $m$ candidate sectors; by linearity of expectation (each sector empty with probability $(1-1/m)^{32}$),

$$\mathbb{E}[N_{\text{txn}}] = m\Big(1-\big(1-\tfrac1m\big)^{32}\Big)$$

where $m$ = distinct sectors in the footprint. For a footprint far larger than a warp ($m\gg32$) this $\to 32$ — every lane its own sector, $\varepsilon\to w/G=\tfrac18$ (and $\tfrac1{32}$ for 1-byte accesses). For a *confined* footprint the collisions help: $m=32$ gives $\mathbb{E}[N_{\text{txn}}]=32\big(1-(31/32)^{32}\big)\approx 32(1-0.362)=20.4$ sectors, $\varepsilon\approx\tfrac{128}{20.4\cdot32}\approx0.20$ — random-but-local still wastes $\sim5\times$ the bandwidth of unit stride. Efficiency falling as $1/s$ across the stride sweep is why a single badly-strided array can dominate a kernel's HBM (high-bandwidth memory) time.

Why is this *hardware* and not only a compiler job? Because addresses are often data-dependent and known only at runtime (`a[idx[i]]`), so the load/store unit sees the actual address vector and forms the transaction set. The compiler/programmer must choose a layout that makes adjacent lanes touch adjacent data; the hardware coalescer must merge the addresses that actually occur. [AI Workload and Operator Mapping](../05_AI_Workloads_and_Serving/01_AI_Workload_and_Operator_Mapping.md) applies this contract to tensor tiles, KV pages, quantized weights, and MoE dispatch. Simulators model the post-coalescing request stream because those requests, not source-level loads, enter caches and HBM.

---

## 7. The memory hierarchy and occupancy — resource-limited concurrency

A GPU's hierarchy is shaped, like everything else, by throughput. From the lane outward:

- **Registers** (§5) — per-thread, the only truly cheap operand.
- **Shared memory / L1** — a per-SM banked SRAM, split (configurably, up to ~228 KB as shared memory on Hopper-class parts out of a 256 KB structure) between a **software-managed scratchpad** (explicit reuse/tiling — the programmer stages a tile once and reuses it, saving HBM traffic) and a **hardware L1 cache**. The scratchpad half is a GPU-specific idea: because the compiler/programmer knows the reuse pattern of a GEMM tile, an *addressed* SRAM beats a cache that would thrash.
- **L2** — one **shared, sliced/banked** cache across all SMs (tens of MB), address-hashed across slices to avoid a few hot slices serializing traffic (partition camping), the on-die analogue of DRAM bank-hashing ([DDR Controller](../../04_SoC_and_Chiplet_Architecture/02_Shared_Memory/01_DDR_Controller.md)); traffic to it crosses the on-chip crossbar/NoC ([Network on Chip](../../04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/01_Network_on_Chip.md)).
- **HBM** — stacked DRAM behind many controllers, delivering **multi-TB/s** of bandwidth that is a **single pool shared by every SM**. It is the first-class resource of the whole design, and the reason the memory hierarchy exists at all is to keep as much traffic as possible *off* it.

These levels **nest spatially, and the nesting *is* the sharing domain**: each level is shared by — and contended by the traffic of — more lanes than the one it contains, which is exactly why it is larger and slower. A **graphics processing cluster (GPC)** groups several SMs under the chip-wide L2; inside an SM the ~4 sub-partitions each own a register-file slice and 32 lanes. Reading a lane's operand *outward* walks this ladder, each rung wider-scoped and costlier than the last, the final rung off-chip to HBM being the **bandwidth cliff** the whole hierarchy exists to avoid:

```mermaid
%%{init: {"flowchart": {"defaultRenderer": "elk", "nodeSpacing": 40, "rankSpacing": 40, "htmlLabels": false}}}%%
flowchart TB
    subgraph CHIP["GPU die"]
      direction TB
      subgraph GPC["GPC - cluster of several SMs"]
        direction TB
        subgraph SM["SM (one throughput core)"]
          direction TB
          subgraph SP["Sub-partition (x4)"]
            direction TB
            LANE["32 lanes<br/>per-lane private registers"]
            RF["Register-file slice<br/>banked, all resident warps"]
          end
          SMEM["Shared memory / L1<br/>per-SM, ~256 KB"]
        end
      end
      L2["L2 cache<br/>chip-wide, sliced, tens of MB"]
    end
    HBM["HBM - off-chip pool<br/>multi-TB/s, shared by every SM"]

    LANE -->|"cheapest, per-thread"| RF
    RF -->|"per-SM reuse"| SMEM
    SMEM -->|"cross-SM via NoC"| L2
    L2 -->|"bandwidth cliff"| HBM

```

Read the nested boxes as *scope* (who shares this level) and the downward arrows as the *access ladder* (registers cheapest, HBM dearest). The scope is why the occupancy formula below is a per-SM budget — registers and shared memory are carved up *within one SM*, while every SM competes for the *one* L2 and the *one* HBM pool.

**Occupancy** ties this back to §1. It is the ratio of resident warps to the hardware maximum, and it is *capped by whichever per-SM resource runs out first*:

$$\text{warps}_{\text{resident}} = \min\!\Big(\underbrace{\big\lfloor \tfrac{R_{\max}}{32\,r_t}\big\rfloor}_{\text{registers}},\; \underbrace{\big\lfloor \tfrac{S_{\max}}{s_b}\big\rfloor\cdot w_b}_{\text{shared memory}},\; \underbrace{W_{\max}}_{\text{warp slots}},\; \underbrace{B_{\max}\cdot w_b}_{\text{block slots}}\Big), \qquad \text{occupancy} = \frac{\text{warps}_{\text{resident}}}{W_{\max}}$$

where $R_{\max}$ = registers/SM, $r_t$ = registers/thread, $S_{\max}$ = shared memory/SM, $s_b$ = shared memory/block, $w_b$ = warps/block, $W_{\max}$ = warp-slot cap (e.g. 64 = 2048 threads), $B_{\max}$ = resident-block cap. **This is the concrete "which resource saturates first" of §4**: registers (§5), shared memory, or slots — spend too much of any one per thread/block and resident parallelism, hence latency-hiding, drops.

**Why a *minimum* — and why not a sum.** Each budget caps residency independently: registers admit $c_{\text{reg}}=\lfloor R_{\max}/(32 r_t)\rfloor$ warps, shared memory $c_{\text{smem}}=\lfloor S_{\max}/s_b\rfloor\,w_b$, the warp-slot table $c_{\text{warp}}=W_{\max}$, the block table $c_{\text{blk}}=B_{\max}\,w_b$. A residency $n$ is feasible only if it obeys **all** caps at once, so the feasible set is the intersection $\{n:n\le c_k\ \forall k\}$ and the largest admissible residency is $\min_k c_k$ — the single **binding** resource ($\arg\min$). It is a minimum, not a sum, because the resources are not fungible: spare shared memory cannot buy back a warp the register file has no room for. (Hardware allocates registers and shared memory in *quanta* — a warp-allocation granularity, a shared-memory page — so each floor is if anything slightly *more* pessimistic than the clean division; the formula is an upper bound on residency.)

**The tie back to Little's law is the whole point of the metric.** §1 set the *demand* $W_{\text{needed}}=\lceil L_{\text{mem}}/t_{\text{issue}}\rceil$; occupancy sets the *supply* $W_{\text{res}}=\min_k c_k$. Latency is hidden only when supply meets demand, $W_{\text{res}}\ge W_{\text{needed}}$; below it the SM reaches the memory roof only at a **fill factor** $\phi=\min(1,\,W_{\text{res}}/W_{\text{needed}})$ and the rest of the latency is *exposed*. *Worked number — register pressure caps occupancy, latency leaks.* A kernel at $r_t=64$ regs/thread on $R_{\max}=65{,}536$ makes registers bind: $c_{\text{reg}}=\lfloor 65{,}536/(32\cdot64)\rfloor=32$ warps $<W_{\max}=64$, so occupancy is capped at $32/64=50\%$ *by registers alone*, whatever the other budgets allow. Feed that into §1: at per-warp concurrency $k=6$ the demand is $W_{\text{needed}}=\lceil 400/6\rceil=67$ warps, but supply is 32, so $\phi=32/67\approx48\%$ — **under half the memory latency is hidden**, and the kernel runs latency-exposed at roughly half its attainable memory-roof rate *before bandwidth is even the limit*. Recompiling to $r_t=32$ restores $c_{\text{reg}}=64$ warps, lifts $\phi=\min(1,64/67)\approx1$, and closes the leak — the mechanism behind "registers/thread is the highest-leverage occupancy knob" (§5, §11-problem 1).

The subtlety that closes the loop with the roofline ([GPU workload and performance methods](../00_Design_Methodology/01_GPU_Workloads_Performance_and_DSE.md)): **occupancy is a *ceiling on latency-hiding, not throughput itself.*** By Little's law (§1) you need enough resident warps to cover memory latency — but *past* that point, more warps buy nothing, because performance is then set by whether you are left or right of the roofline knee:

$$\text{Perf} = \min\!\big(\text{Peak FLOP/s},\; I \cdot B_{\text{HBM}}\big), \qquad I^\star = \frac{\text{Peak FLOP/s}}{B_{\text{HBM}}}$$

where $I$ = arithmetic intensity (useful FLOP per byte moved from HBM) and $I^\star$ = the knee. The two roofs come from one accounting identity (derived on the DSE page, [GPU roofline model](../00_Design_Methodology/01_GPU_Workloads_Performance_and_DSE.md#3-arithmetic-intensity-and-the-gpu-roofline)): a kernel doing $F$ FLOP while moving $Q$ bytes runs the array and HBM concurrently, so its time is at least $\max(F/\pi,\,Q/B_{\text{HBM}})$ and its attainable rate is $F/\text{time}=\min(\pi,\,(F/Q)B_{\text{HBM}})=\min(\pi,\,I\,B_{\text{HBM}})$ with $\pi$ = peak FLOP/s; the two branches cross at $I=I^\star$. **Left of the knee** ($I<I^\star$, low reuse) the kernel is **HBM-bound** and *every* SM stalls on the same shared pool — adding occupancy or SMs only adds contention, the collapse quantified in [Full_Chip_Modeling §4.3](../../04_SoC_and_Chiplet_Architecture/01_System_Modeling/01_Full_Chip_Modeling.md). **Right of it** ($I>I^\star$) you are compute-bound and want the tensor cores busy. This is why "maximize occupancy" is a rule of thumb, not a law: you need *enough* to hide latency and *reuse* (via shared memory) to move the knee — not the last few percent of warps.

**Where the three SM pathologies move a kernel on the roofline.** The roofline is a *ceiling*; §3, §6, and occupancy each pull attainable performance below it in a distinct, separable direction, and (first order, treating the losses as independent multipliers) the combined attainable rate is

$$P \;=\; \underbrace{\phi}_{\text{occupancy}}\cdot \min\!\Big(\underbrace{\eta_{\text{SIMT}}}_{\text{divergence}}\,\pi,\ \underbrace{\varepsilon}_{\text{coalescing}}\,B_{\text{HBM}}\,I\Big)$$

where $\phi=\min(1,W_{\text{res}}/W_{\text{needed}})$ = latency-hiding fill factor, $\eta_{\text{SIMT}}$ = SIMT efficiency (§3), $\varepsilon$ = coalescing efficiency (§6), $\pi$ = peak FLOP/s. Each factor acts on a different part of the diagram: **divergence lowers the compute roof** $\pi\to\eta_{\text{SIMT}}\pi$ (dark lanes waste FLOP capacity), sliding the ridge *left* to $\eta_{\text{SIMT}}\pi/B_{\text{HBM}}$; **poor coalescing lowers the memory roof** $B_{\text{HBM}}\to\varepsilon B_{\text{HBM}}$ (you move $1/\varepsilon\times$ the useful bytes), sliding the ridge *right* to $\pi/(\varepsilon B_{\text{HBM}})$, so a once-compute-bound kernel can fall back into HBM-bound; **occupancy shortfall drops you straight down** by $\phi$ from whichever roof binds — a vertical loss that moves no ridge and cannot be reclassified away. *Worked number:* a kernel with true $I=8$ FLOP/byte on $B_{\text{HBM}}=3$ TB/s has a memory roof of $I\,B=24$ TFLOP/s; run it with stride-4 access ($\varepsilon=\tfrac14$) at half occupancy ($\phi=0.5$) and it delivers $0.5\times\tfrac14\times3\times8 = 3$ TFLOP/s — an $8\times$ hole under the roof, coalescing owning $4\times$ and occupancy $2\times$, *neither closable by adding SMs.* The roofline names which knob is live; $\phi,\varepsilon,\eta_{\text{SIMT}}$ say how far below the live roof the kernel actually sits.

### 7.1 Beyond one GPU — the multi-GPU domain, and where a kernel's operands live

Everything above is *one* GPU; modern AI work spans many, and the system a GPU sits in is just the on-chip hierarchy's "keep traffic local" logic pushed one level out — into ever-slower, ever-larger shared pools. Past HBM sits **NVLink**, a point-to-point GPU-to-GPU link (~0.9 TB/s per Hopper GPU), and an **NVSwitch** crossbar that fuses 8–72 GPUs into one **NVLink domain** where any GPU reads another's HBM at a large fraction of local bandwidth — a memory pool an order of magnitude larger than one card's 80–192 GB. Past that domain, GPUs reach the host over **PCIe** and other nodes over the datacenter network (InfiniBand / RoCE NICs, usually with GPUDirect-RDMA so the NIC DMAs straight out of HBM, bypassing the CPU). Each boundary is a **bandwidth cliff** — HBM (TB/s) → NVLink domain (hundreds of GB/s per GPU) → network (tens of GB/s) — which is why large-model training pins the heaviest collective (tensor-parallel `AllReduce`) *inside* the NVLink domain and tolerates the slowest (data-parallel gradient sync) across the network. That is the same collective-placement problem the NPU page frames as ring-`AllReduce` over a torus ICI ([NPU_Accelerators §7](../../03_NPU_Architecture/01_Compute_Dataflows/01_NPU_Accelerators.md)). The architect's lesson mirrors §7's roofline one scale up: **past a single GPU the *interconnect* is the roofline, and a kernel's effective bandwidth is set by which pool its operands live in** — registers/shared-memory, local HBM, a neighbor's HBM over NVLink, or another node across the network, each an order of magnitude apart.

---

## 8. GPU DMA and copy engines — four data movers, four hardware scopes

Calling every GPU transfer “DMA” hides the architecture. A modern GPU contains at least four physically different movement mechanisms:

| Mechanism | Command source | Physical endpoints | Where the state lives |
|---|---|---|---|
| **system copy engine / SDMA** | runtime stream packet or driver queue | host memory ↔ HBM, HBM ↔ HBM, peer HBM | chip-level command processor and dedicated read/write engines |
| **page-migration engine** | GPU/CPU page fault or prefetch policy | physical page in host memory ↔ physical page in HBM | memory-management unit, fault/replay queues, copy engine, page tables |
| **SM-local async copy** (`cp.async`/LDGSTS, TMA) | an executing warp/thread issues an instruction | global memory ↔ shared/cluster memory | SM load/store/TMA pipeline and barrier state |
| **NIC or peer RDMA** | NIC/collective engine descriptor | network/link ↔ GPU HBM | external requester plus GPU address-translation/link endpoints |

Only the first is the direct GPU analogue of a conventional platform DMA. The third is part of a kernel's instruction execution; it cannot move host buffers, service an unrelated stream, or migrate virtual-memory ownership. The fourth is often not a GPU-owned DMA engine at all—the NIC or remote GPU is the bus master.

Two figures follow, because these mechanisms live on two different planes and drawing them together produces a graph in which no path can be traced. The first is the **command plane** — how work is submitted and how its completion is reported. The second is the **data plane** — how bytes actually move. In both, **solid arrows are commands or completions** and **thick arrows are bulk data**; the legend node states this inside the figure.

**Command and completion plane.** Nothing here moves payload bytes:

```mermaid
flowchart LR
    API["CUDA runtime<br/>memcpy, prefetch, kernel launch"] -->|"enqueue"| SQ["Per-stream command queues<br/>dependencies and events"]
    SQ -->|"doorbell"| CP["Front-end command processor<br/>queue fetch, dependency scoreboard"]
    CP -->|"copy descriptor"| CE["System copy engines, SDMA"]
    CP -->|"grid launch"| GPC["GPC and SM array"]
    CE -->|"copy done"| CMP["Semaphore and event writes<br/>interrupt or host polling"]
    PF["Fault and migration controller<br/>page state, invalidate, replay"] -->|"migration done"| CMP
    CMP -->|"unblocks dependent commands"| SQ
    LEG["Legend: every arrow here is a<br/>command or a completion, never payload data"]
```

**Contract.** An arrow means "this block hands the next one a descriptor, a doorbell, or a completion record." **Trace.** `cudaMemcpyAsync` writes a packet into the stream queue, rings the doorbell, the command processor checks the stream's dependency scoreboard, and only then hands a descriptor to a copy engine; the engine's semaphore write is what releases the next command in that stream. **Trade-off.** Every hop is queueing, not bandwidth — which is why many small copies are latency-bound in this figure while one large copy is bandwidth-bound in the next.

**Data-movement plane.** The two independent copy paths, and who is bus master on each:

```mermaid
flowchart TB
    PIN["Pinned host pages<br/>or pageable staging"] ==> CE["System copy engines, SDMA<br/>descriptor, AGU, split, tags"]
    PEER["Peer GPU over NVLink"] ==> CE
    CE ==> MMU["GPU MMU and IOMMU or ATS path<br/>GPU VA, host IOVA"]
    NIC["NIC or RDMA requester<br/>external bus master"] ==> MMU
    MMU ==> L2["Unified L2 slices<br/>coherence and visibility point"]
    L2 ==> HBM["HBM partition controllers"]
    GPC["GPC and SM array"] -->|"issues cp.async or TMA"| TMA["Per-SM async copy and TMA<br/>tensor-map AGU, mbarrier"]
    TMA ==> SMEM["Shared and cluster memory"]
    TMA ==> L2
    L2 ==> GPC
    PF["Fault and migration controller"] -->|"retranslate and replay"| MMU
    LEG["Legend: thick arrows are bulk data;<br/>thin arrows are control"]
```

**Contract.** A thick arrow means "payload bytes cross here and consume bandwidth on a named resource"; a thin arrow means an instruction or control action that starts a transfer without carrying it. **Trace.** A host-to-device `memcpy` runs `PIN ⇒ CE ⇒ MMU ⇒ L2 ⇒ HBM` — five bandwidth-consuming hops, with the copy engine as bus master. A `cp.async` inside a kernel runs `GPC → TMA ⇒ L2 ⇒ SMEM` and never touches `CE`; the warp is the initiator. An RDMA write runs `NIC ⇒ MMU ⇒ L2 ⇒ HBM` with the NIC as bus master and no GPU engine involved at all. **Trade-off.** The three paths share `MMU`, `L2`, and `HBM` but nothing upstream of them, so they overlap freely until they collide at the L2 and memory controllers — which is exactly where a copy engine transfer starts stealing bandwidth from a running kernel.

### 8.1 System copy engine: from a CUDA stream command to HBM bytes

`cudaMemcpyAsync` is software's expression of ordering and possible overlap; it is not itself a hardware block. The driver/runtime converts it into one or more command packets in a GPU-visible queue, records the stream dependency, and rings a doorbell. A representative chip-level implementation then executes:

1. **Queue fetch and dependency check.** The front end fetches a packet only after prior operations in that stream have satisfied their semaphore/event dependencies. Commands from independent streams may be admitted together.
2. **Descriptor capture.** Source/destination GPU virtual address, host I/O virtual address, byte count or 2D/3D pitches, context, attributes, and completion semaphore are copied into an internal work entry.
3. **Address-space selection and translation.** GPU virtual addresses go through the GPU MMU; host addresses go through the PCIe/IOMMU/ATS path. A host transfer can proceed directly only from resident, DMA-addressable pages; pageable memory commonly requires pinning or a staged pinned buffer.
4. **Segmentation.** An AGU splits the range at page, PCIe maximum-payload/read-request, L2-sector, HBM-partition, alignment, and link-credit boundaries. First/last requests carry byte masks.
5. **Read issue.** Per-direction engines reserve tags and data-buffer credits, then issue many reads across PCIe, NVLink, or L2/HBM. A tag stores command, logical byte offset, length, destination route, context, and reset epoch.
6. **Return and write.** Out-of-order read data lands in tagged SRAM/FIFO entries, passes ECC/poison and optional swizzle/format logic, and is written to the destination. No reorder is needed for independent byte ranges; overlapping or transform semantics require ordered retirement.
7. **Visibility and completion.** The engine waits for the appropriate L2/fabric/link visibility acknowledgement, updates a GPU semaphore or completion record, and optionally causes a host interrupt. “PCIe packet sent” or “last HBM write queued” is too early.

The minimum silicon state follows directly:

| Block | Per-command / per-request state |
|---|---|
| stream dependency frontend | queue/context ID, sequence, wait/signal semaphores, priority |
| copy scheduler | direction, byte deficit/QoS, engine affinity, outstanding quotas |
| translation frontend | VA/IOVA, address-space selector, page size, permission, translation generation |
| read table | fabric tag, command ID, offset, length, reserved data slot, retry epoch |
| data buffer | payload, byte-valid mask, poison/ECC, destination address/partition |
| write tracker | issued/acknowledged/visible bitmap or counters |
| completion sequencer | status, bytes completed, fault code, semaphore address/value, interrupt route |

Multiple copy engines provide **independent scheduling capacity**, not free bandwidth. Host-to-device, device-to-host, peer, and local copies ultimately contend with kernels at L2, memory partitions, HBM pins, and off-package links. Direction-specialized engines can overlap one upstream and one downstream transfer, but a full HBM kernel can still starve both.

### 8.2 SM-local asynchronous copy is execution hardware, not the system DMA

A conventional CUDA statement such as `shared[i] = global[i]` creates a global load whose value normally passes through a register and then a shared-memory store. Hardware-accelerated asynchronous paths remove or amortize those steps:

- **LDGSTS / `cp.async` class.** Lanes in a warp issue small global-to-shared copies. Coalescing produces memory-sector requests; a per-warp async-copy scoreboard/groups table tracks issued and completed sectors. Data returns directly to shared memory without occupying an intermediate architectural register. A commit closes a producer group; a wait stalls only when the required group remains incomplete.
- **Tensor Memory Accelerator (TMA) class.** One elected thread supplies a prebuilt tensor-map descriptor. A hardware multidimensional AGU expands 1D–5D coordinates, shapes, strides, element formats, bounds/fill rules, and shared-memory layout; bulk requests move global↔shared or cluster-shared data. A transaction barrier (`mbarrier`) carries expected byte/transaction count plus phase/generation so a consumer cannot confuse the next reuse of a ping-pong buffer with the previous transfer.

The per-SM path is:

```text
warp issues async instruction
  -> instruction/descriptor validation
  -> coalescer or tensor-map AGU
  -> SM request queue and L1/L2 route
  -> tagged return data
  -> shared-memory bank write
  -> decrement group/barrier expected count
  -> wake waiting warp(s) when phase and count match
```

This engine needs shared-memory destination bounds checking, bank/sector steering, outstanding-copy slots, a map-descriptor cache, fault propagation into the issuing warp, and generation-tagged completion. The central property is: **no consumer reads a tile before every required byte of its matching phase is written, and no producer overwrites the tile before all consumers release it.** The detailed instruction/barrier pipeline continues in [Independent-Thread Scheduling and Asynchronous Pipelines §3–§5](04_Independent_Thread_Scheduling_and_Asynchronous_Pipelines.md).

### 8.3 Unified-memory migration is copy plus a virtual-memory state transition

A GPU access to a page resident only in host memory can fault. The replayable-fault path records `(context, warp/request, virtual page, access type, engine epoch)` and suppresses or parks dependent requests. Firmware/driver chooses whether to map remotely, migrate, replicate, or evict another page. A migration then requires:

1. allocate destination physical pages and reserve migration-buffer/copy-engine capacity;
2. quiesce or revoke writers to the source mapping;
3. copy the page through a system copy engine;
4. order the copy before updating residency/PTE state;
5. invalidate GPU and CPU/device translation caches as required;
6. publish the new mapping and replay the faulting requests exactly once.

This is why page migration is not “just `memcpy`.” The hardware must serialize data, ownership, PTE update, TLB invalidation, and replay. If the PTE becomes valid before the copy is visible, a replay reads uninitialized HBM; if the old mapping remains writable, CPU and GPU can diverge. Page-fault groups, migration queues, resident-page/dirty state, replay buffers, and invalidation generations are first-class storage structures, and thrashing between host and HBM is a control-policy failure even when raw copy bandwidth is high.

### 8.4 Peer copies, GPUDirect RDMA, and collective data movers

For peer GPU copy, the source copy engine translates the source and destination GPU address spaces, packets the data over NVLink/PCIe, observes link credits/replay, and completes only when the destination visibility contract is met. Some systems instead let the destination pull. The descriptor must name both contexts/devices; peer-access permission and topology determine whether traffic is direct or staged through host memory.

In GPUDirect RDMA, a NIC is the requester. GPU hardware supplies an address aperture/translation and routes coherent or explicitly synchronized transactions into L2/HBM; NIC descriptor, PCIe ordering, IOMMU/peer-memory registration, and GPU visibility must form one contract. A CUDA event does not automatically order an unrelated NIC unless the platform defines a shared semaphore/fence mechanism.

Collective engines add a transform between link receive and HBM/link transmit: reduction ALUs, datatype/rounding state, chunk/rail routing, credit/replay buffers, and per-chunk completion. They are data movers with arithmetic, not SM tensor cores. Their sizing is governed by the slowest of link bandwidth, reduction throughput, and HBM read/write bandwidth.

### 8.5 Ordering domains and the completion that software actually sees

Keep four orderings separate:

1. **stream order:** commands in one CUDA stream observe their defined dependencies;
2. **engine order:** packets accepted by a copy engine may split and return out of order;
3. **memory visibility:** payload writes have reached L2/HBM or a coherent point visible to the next consumer;
4. **system visibility:** host/peer/NIC can observe the bytes after link and cache ordering.

A completion semaphore is released only after the required lower-level visibility event. A dependent kernel waits on that semaphore before block dispatch or before its memory requests may pass the dependency point. Cross-stream overlap is legal only without an event/data dependency; correctness must never rely on an accidental lack of concurrency.

For a tiled copy/compute pipeline, double buffering gives

$$
T_{\text{total}}\approx T_{\text{fill}}+(n-1)\max(T_{\text{copy}},T_{\text{compute}})+T_{\text{drain}},
$$

not $n(T_{\text{copy}}+T_{\text{compute}})$. But that maximum assumes distinct buffers, generation-safe barriers, enough outstanding state, and unused shared bandwidth. If copy and compute both saturate HBM, their overlap is contention and the effective times grow.

### 8.6 Size every path with a bandwidth-delay product

For a link or memory leg with useful bandwidth $B$, round-trip latency $L$, and request payload $C$,

$$
Q_{\text{live}}\ge BL,\qquad
N_{\text{req}}\ge\left\lceil\frac{BL}{C}\right\rceil,\qquad
B_{\text{engine}}\le\min\!\left(B_{\text{src}},B_{\text{link}},B_{\text{dst}},\frac{N_{\text{req}}C}{L}\right).
$$

A 400-GB/s peer link at 500 ns needs 200 kB live. With 256-byte packets that is at least 782 outstanding payloads across request tables, replay storage, and destination credits. Providing 128 tags caps the leg near 65.5 GB/s even if the SerDes advertises 400 GB/s. For host transfers, include PCIe/IOMMU latency; for TMA, use SM→L2/HBM→SM latency and count shared-memory write bandwidth as the destination roof.

Expose counters per engine and per leg: useful versus packet bytes, command queue depth, dependency-wait cycles, translation hits/walks/faults, live tags, buffer-full cycles, source/link/destination stalls, L2/HBM partition traffic, replay/CRC errors, completion latency, and overlap with SM execution. Those counters tell whether to add an engine, tags, buffer SRAM, link width, or memory bandwidth.

### 8.7 GPU DMA verification checklist

- every accepted source byte updates exactly the intended destination byte mask, including unaligned and 2D/3D boundary cases;
- no request issues without tag, return-buffer, and downstream-credit ownership;
- stream/event completion cannot precede payload visibility in the consumer's domain;
- context teardown, page migration, TLB invalidation, fault replay, and reset cannot duplicate writes or leak one context's memory to another;
- peer-link retry/replay preserves byte identity and rejects late old-epoch packets;
- an SM async-copy barrier decrements once per matching transaction and never wakes a later buffer generation early;
- kernels and copies under adversarial HBM/L2 backpressure make forward progress without consuming response resources needed to break the stall;
- randomized host↔device, device↔device, peer, page-fault, and TMA tests compare against a byte-addressed memory/reference model.

The reusable generic DMA block is in [SoC DMA §6](../../04_SoC_and_Chiplet_Architecture/08_Implementation_Blueprints/01_Address_Map_Protocols_and_Memory_Integration_Blueprint.md#6-direct-memory-access-engine-from-descriptor-to-visible-completion). GPU architecture adds the stream dependency plane, GPU/host dual translation, replayable migration, HBM/L2 contention with kernels, and per-SM instruction-driven copy engines.

---

## 9. Clocking and power at throughput — why wide-and-slow wins

A GPU runs at **~1–2 GHz**; a CPU core at **3–5+ GHz**. That is a *deliberate* design choice, and it falls straight out of the power model. Dynamic power is

$$P_{\text{dyn}} = \alpha\,C\,V^2 f, \qquad \text{and since } V \text{ must rise with } f \text{ to meet timing},\; P_{\text{dyn}} \sim f^{3}$$

where $\alpha$ = activity factor, $C$ = switched capacitance, $V$ = supply voltage, $f$ = clock. Now hold *throughput* fixed. Throughput is roughly $T \approx N_{\text{lanes}} \cdot f$. A latency machine has few lanes and buys performance with high $f$ — paying cubically. A throughput machine buys the same $T$ with **many lanes at low $f$**, paying only *linearly* in lane count (area) while each lane sits at an efficient low-voltage point. For a workload that offers thousands of independent lanes, **wide-and-slow is dramatically better perf-per-watt than narrow-and-fast** — which is the entire economic case for the GPU. Concretely, at fixed throughput the energy per operation scales as $V^2 \propto f^2$, so a lane clocked at ~1.5 GHz spends on the order of $(1.5/4.5)^2 \approx 1/9$ the switching energy of a 4.5 GHz CPU lane doing the same work — *before* counting the front-end control SIMT already amortized away (§2). Two multiplicative wins from one choice. The low clock also relaxes the timing pressure that forces a CPU to spend area on deep pipelines and speculative recovery.

The flip side is **power density**: an SM is almost all active datapath and register SRAM, so a full die is a very dense, very hot power source. That makes the GPU a **power- and thermal-capped** device: board power is limited (`nvidia-smi -pl`), and a Boost/DVFS (dynamic voltage-frequency scaling) controller continuously picks the highest clock such that $P \le P_{\text{cap}}$ and $T \le T_{\text{limit}}$. A compute-heavy (tensor-core) phase raises current and the controller *lowers* the clock to stay under the cap; a memory-bound phase draws less core power and may clock *up* (which does not help, since HBM is the bottleneck). Modeling that perf↔power↔thermal loop correctly — rather than quoting peak-TFLOPS × peak-clock × all-SMs — is the job of [Full_Chip_Modeling §3, §4.3](../../04_SoC_and_Chiplet_Architecture/01_System_Modeling/01_Full_Chip_Modeling.md).

Finally, **data-movement energy is the real budget.** Reading an operand from the register file costs a fraction of a pJ; from shared memory a bit more; from L2 more; from **HBM ~1–2 orders of magnitude more per byte** than on-chip, and off-package (NVLink/PCIe) more still ([Full_Chip_Modeling §4.3](../../04_SoC_and_Chiplet_Architecture/01_System_Modeling/01_Full_Chip_Modeling.md) gives representative pJ/bit). So the memory hierarchy of §7 exists **as much to save energy as to save time**: every byte kept in the register file or shared-memory scratchpad instead of HBM is both faster *and* cheaper, and at throughput scale the energy term dominates the design.

### 9.1 Closing the causal loop with observables and properties

An architect should be able to distinguish which evolutionary step is failing from counters, then connect the same boundary to a correctness property:

| Mechanism | Performance evidence that it binds | Minimum correctness property |
|---|---|---|
| SIMT grouping and reconvergence | active lanes/issued instruction, divergent-branch count, reconvergence-stack pressure | only active lanes create register or memory side effects; every deferred path reconverges or exits |
| resident-warp latency hiding | resident versus eligible warps, unused issue slots, long-scoreboard cycles | a warp issues only when its dependencies and synchronization state are legal |
| register file and collectors | RF bank-conflict cycles, collector occupancy/full, selected-but-not-dispatched instructions | each requested operand segment is delivered once to the matching warp generation |
| coalescer and replay | sectors per warp request, useful/requested bytes, replay causes, outstanding sectors | destination readiness clears only after every required sector or defined fault completes |
| shared-memory/L1/HBM hierarchy | hit rates, bytes at every level, bank/partition imbalance, HBM queue occupancy | ordering, address-space, and barrier rules prevent reading stale or overwritten tile data |
| matrix/asynchronous pipeline | matrix issue utilization, copy/barrier/queue stalls, producer/consumer idle | a tile is consumed only after its matching completion phase and freed only after final use |

The diagnosis order follows the datapath: first find unused issue or lane slots, then operand-delivery loss, then excess memory transactions, then the binding memory level, and finally copy/compute imbalance. A single “GPU utilization” percentage cannot distinguish these mechanisms and is insufficient evidence for a design change.

---

## 10. Estimates and design rules

| Quantity | Value | Why it matters |
|---|---|---|
| Warp width | 32 threads (SIMT lock-step) | the unit of fetch/schedule; the divergence granularity |
| Warps to hide latency | $W_{\text{needed}}=\lceil L_{\text{mem}}/t_{\text{issue}}\rceil=\lambda L$ | 400-cyc latency @1 issue/cyc → 400 warps (Little's law, §1) |
| Single-thread scaling | $\text{perf}\propto\sqrt{\text{area}}$ (Pollack) | why many small cores beat one big OoO core for parallel work |
| SIMT efficiency | $\eta=\overline{\text{active lanes}}/32$ | balanced if-else $\to\tfrac12$; $d$-nested $\to2^{-d}$; full 32-way $\to\sim3\%$ (§3) |
| Register file / SM | 256 KB (65,536 × 32-bit) | holds *all* resident warps $\to$ zero-cost warp switch |
| Combined L1 / shared mem / SM | ~256 KB (up to ~228 KB as smem, Hopper) | the reuse pool that keeps traffic off HBM |
| Resident warps / SM (cap) | up to 64 (= 2048 threads) | the warp-slot term of occupancy |
| Coalescing / transaction | 32-B sector; $\varepsilon=n_a w/(N_{\text{txn}}G)$ | stride-$s\to\varepsilon=1/s$; scattered $\to\tfrac18$; 1 vs 32 txns (§6) |
| Occupancy | $\min$(registers, smem, warp slots, blocks) | resource-limited latency-hiding ceiling |
| Roofline knee | $I^\star=\text{Peak}/B_{\text{HBM}}$ | left ($I<I^\star$) = HBM-bound, right = compute-bound (§7) |
| GPU clock | ~1–2 GHz (vs CPU 3–5 GHz) | wide-and-slow: $P\sim f^3$, so throughput/W wins low |
| H100 (Hopper) | 132 SMs, 80 GB HBM3 @ >3 TB/s, 700 W, 80 B tr. | the datacenter reference part |
| B200 (Blackwell) | dual-die (208 B tr.), 192 GB HBM3e @ 8 TB/s, 5th-gen TC | the 2025–26 frontier; FP4 for AI throughput |
| Tensor-core format ladder | FP16/BF16 $1\times\to$ FP8 $2\times\to$ FP4 $4\times$ peak, FP32 accumulate | peak $\propto 1/p_{in}^2$; the TFLOP number is meaningless without the format (§4.2) |
| Accumulator width | $p_{acc}\gtrsim b+\log_2 K$ mantissa bits | why a long-$K$ dot product accumulates in FP32, not the input format (§4.2) |
| 2:4 structured sparsity | keep 2 of 4 + 2-bit index/survivor $\to$ up to $2\times$ | stacks on the format; needs retraining; the only sparsity a tensor core speeds up (§4.2) |

---

## 11. Worked problems

**1 — Occupancy is a *min*, and registers usually bind it (§5, §7).** An SM has $R_{\max}=65{,}536$ registers and $W_{\max}=64$ warp slots (2048 threads). A kernel compiles to $r_t=64$ registers/thread, so the register term caps residency at $\lfloor 65{,}536/(32\times 64)\rfloor = 32$ warps → occupancy $=32/64=50\%$: registers bind well before the slot cap. Recompiling to $r_t=32$ doubles the cap to $\lfloor 65{,}536/1024\rfloor=64$ warps $=100\%$. This is why registers/thread (`__launch_bounds__` / `maxrregcount`) is the highest-leverage occupancy knob — the file is fixed, so every register a thread holds is subtracted directly from latency-hiding depth (§5).

**2 — How many warps actually hide the latency (Little's law, §1, §7).** A warp that issues one global load and then waits $L\approx 400$ cycles contributes only $\approx 1/400$ instr/cycle, so feeding a scheduler that wants 1 instr/cycle from stalled warps alone would need ~400 of them — six times the 64-slot cap. Slots alone cannot hide DRAM. The escape is *per-warp* parallelism: if each warp keeps $k\approx 6$ independent instructions (ILP) or several loads (MLP, memory-level parallelism) in flight before it must wait, the requirement falls to $\approx 400/6 \approx 67$ warps ≈ the cap. So $\lambda L$ is met by *slots × per-warp parallelism together* — the precise reason "just raise occupancy" is only half the story (§7).

**3 — Which side of the roofline, and why $B_{\text{HBM}}$ keeps growing (§7).** An H100-class part: FP16 tensor peak $\approx 990$ TFLOP/s, HBM3 $\approx 3.35$ TB/s → knee $I^\star = 990/3.35 \approx 295$ FLOP/byte. A well-tiled fused-attention kernel keeps the $N\times N$ scores on-chip (FlashAttention), so from HBM it reads only $Q,K,V$ and writes $O$ — $\approx 4Nd$ elements — for $\approx 4N^2d$ FLOP, giving $I \approx N/2$ FLOP/byte (bf16); at sequence length $N\approx 1{,}000$ that is $I\approx 500 > 295$, so it sits *right* of the knee (**compute-bound**) — spend effort on tensor-core utilization, not more warps. A vector-add at $I\approx 0.1$ FLOP/byte sits far *left*: it can reach only $0.1\times 3.35 \approx 0.34$ TFLOP/s, ~0.03 % of peak, and no amount of occupancy helps — only raising $I$ by fusion / shared-memory reuse does. This is also why each generation lifts $B_{\text{HBM}}$ (H100 3.35 → B200 8 TB/s), which *lowers* the knee $I^\star=\pi/B$, and adds low-precision formats (FP4/FP8) that shrink the bytes moved per value and so *raise* a kernel's $I$ — both push more kernels onto the compute side of the knee.

**4 — The two first-order penalties multiply (§3, §6).** A kernel branches on `data[i]` (≈ 50 % of lanes taken, equal-length arms) and reads `src[idx[i]]` through an indirection. Divergence gives $\eta_{\text{SIMT}}\approx 1/2$; the scatter gives coalescing efficiency $\varepsilon\approx 1/8$ (each lane in its own sector). They compose to effective throughput $\approx \tfrac12\times\tfrac18 = 1/16$ of peak. Because the two factors are independent, hoisting the branch and coalescing the access each recover their factor on their own — which is why *uniform control flow* and *coalesced access* are the two rules every GPU kernel is tuned against first.

---

## Design check

Under serialized masked execution, each path uses 16 of 32 lanes. Half the lane slots do useful work during the split, excluding control overhead.

**Read next**

- [Full-Chip Modeling §4.3](../../04_SoC_and_Chiplet_Architecture/01_System_Modeling/01_Full_Chip_Modeling.md) (GPU power/occupancy modeling and the power-cap/DVFS loop)
- [GPU Simulators](../04_Simulation/01_GPU_Simulators.md), and the self-contained [AI Workloads and Serving](../05_AI_Workloads_and_Serving/00_Index.md) section for operator mapping, tensor-core pipelines, KV-cache behavior, multi-GPU inference, and service-level analysis. The companion **AI-infra notebook** [silicon-to-serving](https://github.com/Wty2003328/silicon-to-serving) remains optional product- and software-stack reading rather than a prerequisite

### Abbreviations

| Term | Meaning |
|---|---|
| AI | artificial intelligence |
| ALU | arithmetic logic unit |
| CPU | central processing unit |
| DDR | double data rate |
| DMA | direct memory access |
| DRAM | dynamic random-access memory |
| DSE | design-space exploration |
| DVFS | dynamic voltage and frequency scaling |
| FLOP | floating-point operation |
| FMA | fused multiply-add |
| GB | gigabyte |
| GEMM | general matrix multiplication |
| GHz | gigahertz |
| GPGPU | general-purpose computing on graphics processing units |
| HBM | high-bandwidth memory |
| ILP | instruction-level parallelism |
| ISA | instruction set architecture |
| KB | kilobyte |
| L1 | level-one cache |
| L2 | level-two cache |
| L3 | level-three cache |
| LSQ | load-store queue |
| LSU | load-store unit |
| MB | megabyte |
| MLP | memory-level parallelism |
| MSHR | miss status holding register |
| NoC | network on chip |
| NPU | neural processing unit |
| OoO | out-of-order |
| PC | program counter |
| PCIe | Peripheral Component Interconnect Express |
| PRF | physical register file |
| PTX | Parallel Thread Execution |
| RF | register file |
| ROB | reorder buffer |
| SASS | NVIDIA native machine instructions |
| SIMD | single instruction, multiple data |
| SIMT | single instruction, multiple threads |
| SM | streaming multiprocessor |
| SRAM | static random-access memory |
| TB | terabyte |
| TFLOP | tera floating-point operations per second |

## Cross-references

- **Advanced GPU core machinery:** [SIMT Scheduling and Occupancy](02_SIMT_Scheduling_and_Occupancy.md) → [Operand Collectors, Register Files, and Scoreboards](03_Operand_Collectors_Register_Files_and_Scoreboards.md) → [Independent-Thread Scheduling and Asynchronous Pipelines](04_Independent_Thread_Scheduling_and_Asynchronous_Pipelines.md).

- **Numerics and sparsity (§4.2):** [Floating Point](../../../00_Fundamentals/04_Floating_Point.md) (the range/precision trade, the $O(p^2)$ multiplier cost, and the multiply-narrow/accumulate-wide rule the format ladder rests on), [Sparsity, Quantization, and Compression](../../03_NPU_Architecture/02_Mapping_and_Memory/02_Sparsity_Quantization_and_Compression.md) (the 2:4 select datapath, unstructured sparsity, and metadata alignment).

- **Down the stack:** [Memory](../00_Design_Methodology/02_GPU_PPA_and_Physical_Implementation.md) (the banked / multi-ported SRAM and register-file arrays the RF and shared memory are built from), [Cache Microarchitecture](../../01_CPU_Architecture/04_Cache_Hierarchy/01_Cache_Microarchitecture.md) (MSHRs and sectored lines behind L1/L2), [DDR Controller](../../04_SoC_and_Chiplet_Architecture/02_Shared_Memory/01_DDR_Controller.md) (the HBM/GDDR device and controller behind the bandwidth pool), [Network on Chip](../../04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/01_Network_on_Chip.md) (the SM↔L2 crossbar/mesh contention layer).
- **Up / across the stack:** [OoO Execution](../../01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md) (the latency machine this is defined against, and the "derive what it must hold / which structure saturates first" method borrowed here), [GPU workload and performance methods](../00_Design_Methodology/01_GPU_Workloads_Performance_and_DSE.md) (the roofline/occupancy model), [Full_Chip_Modeling §4.3](../../04_SoC_and_Chiplet_Architecture/01_System_Modeling/01_Full_Chip_Modeling.md) (**GPU power/occupancy modeling** — the HBM knee under the power-cap/DVFS loop; SM→GPC→chip roll-up in §4.1), [GPU Simulators](../04_Simulation/01_GPU_Simulators.md) (**how a GPU is simulated** — GPGPU-Sim/Accel-Sim SIMT-core timing, coalescer, occupancy), [Root Index](../../../Index.md).
- **AI workload and serving depth:** [AI Workloads and Serving](../05_AI_Workloads_and_Serving/00_Index.md) maps GEMM, attention, KV state, quantization, MoE, and serving schedules onto the machinery derived here. The companion [silicon-to-serving](https://github.com/Wty2003328/silicon-to-serving) notebook is optional further reading for product-specific generations and programming examples.

---

## References

- Lindholm, Nickolls, Oberman, Montrym. *NVIDIA Tesla: A Unified Graphics and Computing Architecture.* IEEE Micro, 2008. (The origin of SIMT and the warp.)
- Fung, Sham, Yuan, Aamodt. *Dynamic Warp Formation and Scheduling for Efficient GPU Control Flow.* MICRO 2007. (Divergence, the reconvergence stack, IPDOM.)
- NVIDIA. *NVIDIA H100 Tensor Core GPU Architecture* (Hopper whitepaper) and *NVIDIA Hopper Architecture In-Depth.* 2022. [[blog]](https://developer.nvidia.com/blog/nvidia-hopper-architecture-in-depth/) — 132 SMs, 128 FP32/SM, 256 KB RF/SM, 256 KB L1+smem/SM, 50 MB L2, 80 GB HBM3 @ >3 TB/s, 700 W.
- NVIDIA. *NVIDIA Tesla V100 GPU Architecture* (Volta whitepaper), 2017. (Independent Thread Scheduling: per-thread PC and reconvergence.)
- NVIDIA. *CUDA C++ Programming Guide* — SIMT architecture, independent thread scheduling, coalesced global-memory access (32-byte sectors). [[docs]](https://docs.nvidia.com/cuda/cuda-programming-guide/)
- NVIDIA. *CUDA Programming Guide — Asynchronous Execution and Asynchronous Data Copies*. [[asynchronous execution]](https://docs.nvidia.com/cuda/cuda-programming-guide/02-basics/asynchronous-execution.html) · [[LDGSTS/TMA mechanisms]](https://docs.nvidia.com/cuda/cuda-programming-guide/03-advanced/advanced-kernel-programming.html#asynchronous-data-copies) — stream-level copy/compute overlap versus kernel-internal global↔shared copy hardware (§8.1–§8.2).
- NVIDIA. *CUDA Programming Guide — Programming Systems with Multiple GPUs*. [[peer transfers]](https://docs.nvidia.com/cuda/cuda-programming-guide/03-advanced/multi-gpu-systems.html) — dedicated copy engines, direct peer access, NVLink use, and stream ordering (§8.4–§8.5).
- Xu, Sun, et al. *Microbenchmarking NVIDIA's Blackwell Architecture: An In-Depth Architectural Analysis.* arXiv:2512.02189, 2025. [[html]](https://arxiv.org/html/2512.02189v1) — dual-die 208 B transistors, 192 GB HBM3e, TMEM 256 KB/SM, 5th-gen tensor cores (`tcgen05`), measured FP4/FP8 throughput.
- Modal. *GPU Glossary — Memory Coalescing*, and Cornell Virtual Workshop, *Understanding GPU Architecture — SIMT and Warps.* [[coalescing]](https://modal.com/gpu-glossary/perf/memory-coalescing) · [[SIMT]](https://cvw.cac.cornell.edu/gpu-architecture/gpu-characteristics/simt_warp)
- Hennessy & Patterson. *Computer Architecture: A Quantitative Approach*, 6th ed. (Ch. 4, data-level parallelism and GPUs; the throughput-vs-latency and Pollack's-rule framing.)

---

[Section Index](00_Index.md) · [Root Index](../../../Index.md) · next ➡ [Single Instruction, Multiple Threads (SIMT) Scheduling and Occupancy](02_SIMT_Scheduling_and_Occupancy.md)
