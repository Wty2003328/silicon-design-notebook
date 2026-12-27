# Load-Store Unit and Memory Ordering — Speculating Without Breaking the Instruction Set Architecture (ISA)

[Home](../../../README.md) · [All chapters](../../../reference/Contents.md) · [CPU section](00_Index.md) · [Glossary](../../../reference/Glossary.md)

**A younger load reads before an older store resolves its address. What if the addresses match?**

Suppose a load is ready but an older store still lacks an address. The load-store unit (LSU) can predict that the accesses are independent and let the load run. The load-store queue (LSQ) records the in-flight accesses. When the store address becomes known, the LSU checks for overlapping bytes. If the load used stale data, the core must re-execute the load and any dependent work.

> **Prerequisites** · [Out-of-Order Execution](01_OoO_Execution.md) (renaming, ROB, issue, LSQ overview), [Cache Microarchitecture](../04_Cache_Hierarchy/01_Cache_Microarchitecture.md), and [Memory Consistency and Atomics](../06_Coherence_and_Consistency/02_Memory_Consistency_and_Atomics.md).

---

## 0. The design problem

Registers bind early: rename assigns a physical name before execution. Memory addresses bind late: a load may execute while older stores still lack addresses or data. The load-store unit (LSU) must speculate to expose memory-level parallelism, then prove that the observed value is consistent with older instructions and the architectural memory model.

```mermaid
flowchart TD
    Issue["memory µop issue"] --> AGU["address generation"]
    AGU --> TLB["DTLB / permissions"]
    TLB --> LQ["load queue"]
    TLB --> SQ["store queue"]
    SQ --> Fwd["store-to-load forwarding"]
    LQ --> Fwd
    Fwd --> DC["L1 D-cache"]
    DC --> Resp["data + exception + ordering result"]
    Resp --> Validate["violation / replay checks"]
    Validate --> Commit["retire; drain stores"]
    Validate -. replay .-> Issue
```

The LSU is simultaneously an address pipeline, an associative dependency checker, a speculative value producer, and a protocol endpoint.

### 0.1 The evolution path: memory parallelism is purchased with proof and recovery

The simplest correct processor executes memory operations in program order and waits for each to finish. It needs almost no disambiguation logic, but one cache miss stops every later memory operation. The modern load-store unit (LSU) emerges by relaxing that serialization one constraint at a time:

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    A["Blocking in-order memory<br/>one operation completes before the next"]
    B["Committed store buffer<br/>retire before cache drain"]
    C["Split store address and data<br/>disambiguate as soon as address is known"]
    D["Conservative LQ/SQ<br/>loads wait for all older unknown stores"]
    E["Speculative disambiguation<br/>predict independence; detect violations"]
    F["Store-to-load forwarding<br/>youngest older source selected per byte"]
    G["Nonblocking cache + selective replay<br/>MSHRs, epochs, dependency poison"]

    A -->|"store/cache latency blocks retirement"| B
    B -->|"late store data need not hide an early address"| C
    C -->|"unrelated older stores still block loads"| D
    D -->|"lost MLP behind unknown addresses"| E
    E -->|"true aliases should not wait for cache"| F
    F -->|"misses, bank conflicts, and late invalidations remain"| G
```

Each step adds a new correctness burden. A store buffer separates **retirement** from **global visibility**, so fences must know which point they require. Speculative disambiguation allows a load to read before all older store addresses are known, so every later-resolving store must search younger executed loads and trigger recovery on overlap. Forwarding avoids a cache round trip, but turns one address match into a youngest-older, byte-granular selection. A nonblocking cache overlaps misses, but every response now needs an identity and generation so a killed request cannot complete into reused state.

This gives the LSU's central contract: **produce a load value early, then retain enough age, address, source, and epoch evidence either to prove that value legal or to revoke every consumer that used it.** A design that specifies the early data path without the proof/replay path is not a speculative LSU; it is a silent-corruption generator.

## Before the details: memory operations carry both an address and an age

A register operation names its inputs directly. A memory operation first computes an address, and two operations that use different register names may still touch overlapping bytes. The load-store unit must therefore reason about **program age**—which operation is older—and **address overlap**—which bytes refer to the same storage.

For a load, the correct value may come from the cache, one older store, or several partially overlapping older stores plus cache bytes. If an older store’s address is still unknown, the CPU may wait or predict that the load is independent. Prediction gains time, but a later discovered overlap requires violation detection and replay. Stores add another boundary: computing store data is not the same as making that data visible to other cores.

**Beginner checkpoint:** the load-store queue is a set of tracking entries, not a magic ordering box. Correctness comes from comparisons, forwarding selection, replay rules, fences, cache responses, and retirement conditions acting together. The detailed structures below are derived from those required decisions.

## 1. Split the memory operation into independently scheduled pieces

A memory instruction may decompose into:

- address generation (base + index/offset);
- translation and protection check;
- store-data production;
- cache/tag access;
- forwarding or merge;
- miss allocation and response;
- ordering validation;
- commit/drain.

Store address and store data often become ready at different times. Holding them separately lets an early address disambiguate younger loads even if data is late. Loads can issue address work as soon as operands are ready, then wait for translation/cache ports.

For $A$ address-generation units and average memory-instruction rate $r_m$ per retired instruction at IPC $I$,

$$
\lambda_{addr}=Ir_m\le A
$$

is a necessary throughput condition. It is not sufficient: TLB, cache banks, load ports, and store-data paths also constrain issue.

## 2. Load and store queue entries

Before the field lists, fix the mental model: the two queues are ledgers the LSU keeps so it can answer two out-of-order questions later. *For this load, did an older store already write these bytes?* — search the **store queue** (this is forwarding). *For this store, did a younger load read these bytes too early?* — search the **load queue** (this is disambiguation). Nearly every field below exists to make one of those two associative searches decisive, or to drive recovery when the answer is yes.

A load-queue (LQ) entry commonly tracks:

- instruction age/ROB tag and destination physical register;
- virtual/physical address and byte mask;
- execution, completion, exception, and replay state;
- observed cache-line version or snoop interaction;
- older-store dependency prediction;
- miss/MSHR and split-access identity.

A store-queue (SQ) entry tracks:

- age, address validity, data validity, and byte enables;
- translation/exception state;
- committed status and cache-drain status;
- ordering/atomic attributes;
- merge or write-combining information.

The two ledgers feed two associative (content-addressable) searches that run in opposite directions: a load searches the store queue for older writers; a resolving store searches the load queue for younger early readers.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":34,"padding":6,"wrappingWidth":125,"diagramPadding":12,"curve":"linear"}}}%%
flowchart TB
    AGU["AGU + DTLB<br/>address, byte mask, age"]
    SQe["Store queue by age<br/>per store: age, addr, mask<br/>data, data-valid, drained"]
    LQe["Load queue by age<br/>per load: age, addr, mask<br/>dest reg, executed, replay"]
    AGU -->|"load path"| FSRCH["load scans SQ<br/>youngest older overlap"]
    AGU -->|"store path"| DSRCH["store scans LQ<br/>younger executed overlap"]
    FSRCH --> SQe
    DSRCH --> LQe
    SQe -->|"hit + data valid"| FMUX["forward mux<br/>youngest older per byte"]
    SQe -.->|"hit + data late"| STALL["stall or replay load"]
    L1["L1 D-cache"] -->|"bytes no store covers"| FMUX
    FMUX --> RES["load value to dest reg"]
    LQe --> VIO{"younger load<br/>read too early?"}
    VIO -->|"overlap"| RPL["replay load + dependents<br/>train predictor"]
    VIO -->|"none"| OK["no action"]
```

A load reaches its value along the *forwarding* path (search store queue, then forward mux, with the cache supplying only bytes no store owns). A store that resolves its address drives the *disambiguation* path: if a younger already-executed load overlaps, that load read too early and must replay. The dashed edge is the forward-versus-stall fork detailed in Section 4 — an address hit whose store data is still late cannot fall back to the cache.

Sizing follows residence time, not only the in-flight instruction mix:

$$
N_{LQ}\ge\lambda_L T_L,\qquad N_{SQ}\ge\lambda_S T_S.
$$

Committed stores can remain in the SQ or a separate store buffer until the cache accepts them, so $T_S$ may exceed ROB residence. A full store buffer can stop retirement even when execution is otherwise idle.

## 3. Memory disambiguation: predict before all older addresses exist

When a load address is ready, older stores fall into three classes:

1. address known and non-aliasing — safe to bypass;
2. address known and overlapping — forward or wait;
3. address unknown — speculate or wait.

Always waiting is correct but serializes loads behind unrelated stores. Always speculating exposes MLP but can cause violations and replays. A memory-dependence predictor learns which loads should wait for which older store.

Predictor styles include store sets, load-wait tables, dependence distance, and PC-pair correlation. The prediction output may name a specific store, a store-set last-fetched-store, or a conservative “wait for all older addresses.”

Expected cost for speculating a load is

$$
C_{spec}=p_vL_{replay}+(1-p_v)L_{fast},
$$

while waiting costs $L_{wait}$. Speculate when the expected saved latency and extra MLP exceed violation/recovery cost and wasted energy.

### 3.1 Evolving from one global rule to a learned store set

A single global policy is poor because most static loads almost never alias an older store, while a small set—stack spills/reloads, object-field updates, and producer-consumer queues—alias repeatedly. A **memory-dependence predictor** moves the decision from “all loads” to “this load PC in this context.” A store-set design does so with two small tables:

- The **Store Set Identifier Table (SSIT)** maps a load or store program counter (PC) to a store-set identifier. Operations that have violated with each other are trained into the same set.
- The **Last Fetched Store Table (LFST)** maps that set identifier to the youngest currently in-flight store in the set.

At dispatch, a store with set ID `s` replaces `LFST[s]` with its own queue/ROB identity. A load with the same set ID records a dependency on the current `LFST[s]`; it may issue after that store's address and data make the dependence safe. A load with no trained set speculates freely. On a violation, hardware assigns or merges the load's and store's sets, so the next dynamic instance waits on the known troublemaker rather than every older store.

```mermaid
flowchart TD
    LPC["load PC"] --> SSIT["SSIT lookup<br/>PC → store-set ID"]
    SSIT -->|"no valid set"| FREE["issue when address/ports ready"]
    SSIT -->|"set s"| LFST["LFST lookup<br/>set s → youngest in-flight store"]
    LFST -->|"no live store"| FREE
    LFST -->|"store Q17 still live"| WAIT["record Q17 dependency; wait"]
    WAIT --> READY["Q17 address/data resolved or store completes"]
    READY --> FREE
    FREE --> CHECK["later older-store resolution checks executed load"]
    CHECK -->|"overlap: violation"| TRAIN["replay load; assign/merge store set; update SSIT/LFST"]
    TRAIN -.-> SSIT
```

The predictor stores a *relationship*, not an address. That matters because the same static instructions can operate on changing addresses while preserving their dependence pattern. It also explains the losing cases: hashed PCs can merge unrelated operations into one set and cause false waits; a phase change can leave a stale set; and a load may depend on different stores across iterations. Periodic clearing/aging, larger tags, or more context reduce those costs at storage and training complexity.

Useful observables are `loads_waited_for_predicted_store`, `wait_cycles`, `violations_after_prediction`, `false_waits` (the named store resolves nonoverlapping), set merges, and SSIT/LFST alias events. The predictor is valuable only if **cycles saved by independent speculation exceed wait cycles from false dependencies plus replay cycles from missed dependencies**.

## 4. Store-to-load forwarding is a byte-granular associative operation

The youngest older store overlapping every requested load byte should supply that byte. Cases:

- exact address/size match — fast path;
- store wider than load — select subset;
- load wider than store — merge store bytes with cache or multiple stores;
- partial overlap — merge and track sources;
- address match but store data not ready — wait or predict/replay;
- page-offset match before translation — beware physical alias mismatch.

For load byte mask $M_L$ and candidate store masks $M_{S_i}$, forwarding is complete when the union of youngest-per-byte older stores covers $M_L$. Choosing one “matching store” is insufficient for a load assembled from multiple earlier stores.

Forwarding delay scales with queue depth, compare width, priority selection, and data mux width. Designers filter comparisons using page offset, hashed address bits, age windows, or predicted dependence, then confirm with the physical address.

### 4.1 The classic 4K alias

Before translation completes, two virtual addresses with the same 12-bit page offset may be conservatively treated as aliases. If their physical pages differ, the load may be delayed or replayed unnecessarily. Counter this as a false-alias event; it reveals a translation/LSQ interaction, not a cache miss.

### 4.2 Worked byte merge: why one matching-store mux is insufficient

Suppose an older 4-byte store `S0` writes addresses `A+0..A+3`, a younger 2-byte store `S1` overwrites `A+1..A+2`, and then load `L` reads four bytes from `A+0`. Program order is `S0 < S1 < L`. The correct source is selected independently for every load byte:

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":32,"padding":8,"wrappingWidth":135,"diagramPadding":12}}}%%
flowchart LR
    L["L requests A+0, A+1, A+2, A+3"]
    S1["S1 — youngest older match<br/>valid bytes: A+1, A+2"]
    S0["S0 — next older match<br/>valid bytes: A+0..A+3"]
    C["L1 cache / fill data<br/>used only for uncovered bytes"]
    B0["L.byte0 ← S0.byte0"]
    B1["L.byte1 ← S1.byte0"]
    B2["L.byte2 ← S1.byte1"]
    B3["L.byte3 ← S0.byte3"]
    M["merge 4 bytes; sign/zero extend; write destination tag"]

    L --> S1
    L --> S0
    L --> C
    S0 --> B0
    S1 --> B1
    S1 --> B2
    S0 --> B3
    B0 --> M
    B1 --> M
    B2 --> M
    B3 --> M
```

Implementation proceeds from youngest to oldest. Begin with an uncovered mask equal to the load's byte mask. For each older store in descending age order, compute `claim = address_overlap & uncovered`. If `claim` is nonzero and the store data is valid, route those bytes into the merge network and clear them from `uncovered`. If the data is not valid, mark the claimed bytes **blocked** and stop older stores or the cache from supplying them—the youngest matching store already owns those bytes even though its value has not arrived. Only bytes never claimed by an older store may come from the cache. Allowing an older store or cache to fill a claimed-but-not-ready byte would return a stale value.

This is both a content-addressable search and a wide priority mux. For a 64-entry store queue, two load pipes, and a 64-bit access, the naive structure compares two load addresses against all 64 entries, performs age priority per byte, and routes up to eight byte lanes per load every cycle. Common timing reductions—checking page offset before full physical address, splitting the queue into banks, predicting one forwarding store, or supporting only simple aligned matches on the fast path—save power and delay but create false stalls or replay slow paths. Therefore report exact-match forwards, multi-store merges, partial overlaps, data-not-ready waits, and forwarding replays separately.

The core assertion is per byte: if `L` completes, byte `b` equals the data of the youngest valid older store covering that physical byte, or cache data only if no such store exists. This assertion catches the subtle failure where the correct store is found but the priority is reversed, or a wide load incorrectly treats one partial store as covering every byte.

### 4.3 One address match, three outcomes: forward, stall, or read cache

The merge above assumes every contributing store already holds its data. But the *same* full address match behaves very differently depending on whether the youngest older overlapping store has produced its data yet. Take load `L` reading 4 bytes at `A` and the youngest older store `S` that fully overlaps `L`:

| State of `S` when `L` searches the store queue | Correct action for `L` |
|---|---|
| address valid, data valid | forward `S`'s bytes from the SQ; skip the cache |
| address valid, data not ready | stall `L` on `S`; it may not read cache or an older store |
| address unknown, predicted independent | read cache now; re-check when `S`'s address resolves |

The middle row is the trap. The cache does hold bytes at `A`, but `S` is older and overlaps, so the architectural value of those bytes is `S`'s not-yet-computed data — the cache copy is stale from `L`'s viewpoint, and the next-older store does not own the byte either. An address match with data-not-ready is a **stall**, not a forward; a design that counts it as a forwarding hit will mistune the dependence predictor.

Using Section 3's cost model with $L_{fast}=4$ and $L_{replay}=30$ cycles: the first row costs about 4 cycles, the second costs however long `S`'s data takes (say 6 cycles of wait), and mispredicting the third row into a stale-cache read costs the full $\approx 30$-cycle replay. That climb from 4 to 6 to 30 cycles is exactly why the memory-dependence predictor of Section 3 exists — to keep genuine aliases out of the 30-cycle bucket while letting truly independent loads take the 4-cycle path.

## 5. Detecting ordering violations

Suppose a younger load executes before an older store address is known. When that store resolves, compare it against younger executed loads. An overlap means the load may have read a stale value.

Recovery choices:

- replay only the load and its dependent slice;
- replay all younger memory operations;
- flush all younger instructions from the violating load;
- train the dependence predictor to prevent recurrence.

Selective replay saves work but requires poison/dependency tracking and care with already-issued dependents. Full flush is simpler and expensive. The load's result cannot become irrevocable until the machine has a proof or a recovery path.

Coherence probes create another validation point. If a speculative load read a line that an external request invalidates before the load becomes architecturally ordered, the LSU may need replay or a rule proving the value remains legal under the consistency model.

### 5.1 The violation lifecycle: detect, poison, replay, retrain

Take an older store `S` whose address operand is delayed and a younger load `L` whose address is already known. The predictor says independent, so `L` reads the cache and wakes dependent instructions. Later `S` computes the same address. Merely reissuing `L` is not enough: every consumer that used the stale value must also be prevented from committing.

```mermaid
%%{init: {"sequence": {"actorMargin": 16, "width": 106, "height": 68, "messageMargin": 30}}}%%
sequenceDiagram
    participant SQ as Store queue:<br/>older S
    participant LQ as Load queue:<br/>younger L
    participant DC as L1 data<br/>cache
    participant WB as Broadcast<br/>to users
    participant RP as Replay<br/>controller
    participant ROB as ROB /<br/>retirement

    LQ->>LQ: issue L past<br/>unresolved S
    LQ->>DC: read address A
    DC-->>LQ: return old<br/>value V0
    LQ->>WB: write V0, wake<br/>dependent slice
    SQ->>SQ: S address<br/>resolves to A,<br/>data is V1
    SQ->>LQ: compare<br/>against<br/>younger<br/>executed loads
    LQ-->>RP: violation: L observed<br/>before older overlapping S
    RP->>ROB: block L<br/>and younger<br/>commits
    RP->>WB: kill dependent<br/>results<br/>and requests
    RP->>LQ: reset L completion,<br/>wait for or forward from S
    RP->>RP: train<br/>load/store<br/>PCs into one<br/>dependency set
    LQ->>WB: replay L with V1, then<br/>re-execute dependents
    ROB->>ROB: retire only<br/>after replayed<br/>chain is valid
```

There are three recovery granularities:

1. **Flush from L.** Restore the backend to the instruction before `L` and refetch. This is easiest to prove because all younger work disappears, but pays frontend refill and redoes independent work.
2. **Replay L and all younger instructions already issued.** Keep frontend/rename state but reset completion for a broad suffix. This saves refetch and still has simple age logic.
3. **Selective dependent-slice replay.** Mark `L`'s destination poisoned and propagate that poison only through consumers and derived memory requests. Independent younger instructions remain valid. This saves the most work but needs a dependence/replay graph, cancellation of outstanding requests, and a rule for consumers that already broadcast further results.

The implementation must close a race: retirement cannot pass `L` between the early cache response and the later store-address check. Designs achieve this by requiring all older store addresses to be resolved before a load is considered ordering-safe, or by retaining a replayable/validated state until that proof exists. `executed` is therefore not the same bit as `order_validated` or `retire_ready`.

Measure violation MPKI, detection latency, replayed µops per violation, poisoned dependents, cancelled memory requests, and cycles until forward progress. Assert that a violating load cannot retire with its old completion generation, every stale dependent is killed or replayed, and all late responses carry an epoch that prevents them from resurrecting poisoned state. A liveness property should also bound repeated replay when resources are available; otherwise a correct design can livelock on the same alias.

## 6. Cache access, banking, and split requests

A load may cross a cache-line, bank, page, or alignment boundary. The LSU splits it into subrequests, tracks each response/exception, and reassembles bytes. Atomic operations generally cannot be implemented as two unrelated line requests.

With $P$ load pipelines and $B$ independently accessible cache banks, peak accepts are at most $\min(P,B)$ per cycle before conflicts. For uniformly random bank selection, the expected number of occupied banks from $P$ requests is

$$
E[busy]=B\left(1-\left(1-\frac1B\right)^P\right).
$$

A given bank is missed by one request with probability $1-\frac1B$, so is idle after all $P$ requests with probability $\left(1-\frac1B\right)^P$; summing the busy probability $1-\left(1-\frac1B\right)^P$ over the $B$ banks (linearity of expectation) gives the result.

Four requests into four banks occupy only $4(1-(3/4)^4)\approx2.73$ banks on average, showing why banking alone does not equal porting.

Misses allocate MSHRs and retain LQ state. Multiple loads to the same line merge but still need separate destination and ordering metadata. Backpressure must be defined when the L1 has no MSHR, fill buffer, TLB miss slot, or response port.

## 7. Store commit and visibility

Stores normally become architecturally irrevocable in order, then drain from a committed store buffer to the cache. This separates precise exceptions from variable cache latency.

Three events must not be confused:

1. **store executes:** address/data computed;
2. **store retires/commits:** no older exception can cancel it;
3. **store becomes globally visible:** other observers may read it according to the memory model.

A fence may wait for subsets of loads/stores to reach specified ordering points, not necessarily for all bytes to reach DRAM. The LSU, cache, coherence controller, and interconnect collectively implement that guarantee.

Store merging combines adjacent bytes/lines to reduce cache traffic, but it must preserve ordering, device-memory attributes, and fault granularity. Memory-mapped I/O usually forbids speculative, merged, or reordered access allowed for normal cacheable memory.

## 8. Atomics and reservations

An atomic read-modify-write is not an ALU operation with a slow operand. It is a protocol transaction with several completion conditions, and it occupies queue entries in both the load and the store queue at once — which is why it interacts with every mechanism in §§2–7: disambiguation cannot speculate past it, store-to-load forwarding must not satisfy a younger load from its pending write, and retirement must be able to unwind it precisely if it faults partway.

The load-store unit therefore contributes three things to an atomic: the queue entry and its lifetime, the reservation monitor for load-reserved/store-conditional, and the guarantee that a fault leaves architectural state as though the operation never began. All three, together with the choice of where the operation serializes and the arithmetic that decides it, are developed on their own page.

> **→ [Atomic Operations](../06_Coherence_and_Consistency/04_Atomic_Operations.md)**, especially §6 (inside the reservation monitor), §9 (the atomic in an out-of-order core), and §10 (precise faults and cancellation).

## 9. Replays: classify causes or optimization becomes guesswork

Useful replay categories:

- predicted store dependence wrong;
- store address violation;
- forwarding data not ready or partial-overlap failure;
- cache bank/port conflict;
- cache-line or page split;
- TLB miss or translation replay;
- coherence invalidation / value validation;
- cache miss-resource shortage;
- memory-ordering or fence serialization;
- speculative exception or permission uncertainty.

Count original issues, replay issues, and dependent work squashed. Replay amplification

$$
A_{replay}=\frac{\text{all load issue attempts}}{\text{architectural loads}}
$$

is both a performance and energy metric.

## 10. Safety invariants

- A load never reads from a younger store.
- For each byte, forwarding selects the youngest older overlapping store.
- A retired load's value is legal under the architectural memory model.
- A store cannot affect architectural memory before it is non-speculative.
- Exceptions identify the architecturally oldest faulting instruction.
- Killed/replayed requests cannot later write a physical register under a reused tag.
- Device/uncacheable accesses obey stronger ordering and side-effect rules.
- Atomic operations have exactly one serialization point and result.

Assertions should track age, byte masks, epochs, and transaction IDs through late responses.

### 10.1 A verification plan derived from the data-source decision

For every completing load, record a small verification tuple in the testbench or formal abstraction: `(load age, physical byte addresses, selected source age per byte, response epoch, ordering-validated)`. Compare it with a slow reference search over all older stores. That reference algorithm is simple: for each requested byte, scan older stores from youngest to oldest; choose the first address-valid overlapping store and require its data to be ready, otherwise choose memory. It directly checks the LSU's defining rule without reproducing its optimized banking or hashing.

Then force the boundary conditions that change the selected source:

- identical addresses with different sizes and every alignment;
- two or more partial stores composing one load;
- an older matching store whose address is known but data is late;
- equal 4 KiB page offsets that translate to different physical pages, and different virtual addresses that translate to the same physical page;
- a split load where one half hits and the other misses or faults;
- a violation coincident with branch recovery, TLB replay, cache invalidation, or destination-tag reuse;
- a committed store blocked from draining while a fence or atomic waits;
- device/uncacheable accesses surrounded by speculative normal-memory operations.

Counters form the performance proof: address-pipe utilization, LQ/SQ/store-buffer occupancy histograms, full-stall cycles, DTLB and bank conflicts, forwarding source/merge classes, dependence-predictor waits and violations, MSHR stalls, replay amplification, store execute-to-retire latency, retire-to-visible latency, and fence wait cause. A wider LSU is successful only if useful load completions rise without a disproportionate rise in replay amplification, associative-search energy, or store-buffer backpressure.

## 11. Estimates and design rules

- LQ/SQ sizing is arrival rate × residence time; committed stores extend SQ/buffer residency.
- Store-to-load forwarding is byte-granular and selects the youngest older source per byte.
- Page-offset matches can cause false 4 KiB alias stalls before physical addresses are known.
- Cache banks provide probabilistic throughput, not the same guarantee as true ports.
- Store execute, retire, and global visibility are three separate events.
- Replay amplification measures hidden LSU work and energy.

## 12. Worked problems

### Problem 1 — queue sizing

A core sustains 5 IPC with 28% loads. Loads reside in the machine for 36 cycles on average:

$$
N_{LQ}\ge5\times0.28\times36=50.4.
$$

A 64-entry LQ gives about 27% headroom for burstiness; it does not guarantee tolerance of long cache-miss bursts. Capture occupancy on each allocation attempt. If the queue fills mostly behind one unresolved head load, first test whether an earlier refill reduces blocked dispatch.

### Problem 2 — bank utilization

Three independent loads target four cache banks uniformly:

$$
E[busy]=4\left(1-(3/4)^3\right)=2.3125.
$$

Although the cache has four banks, three offered loads produce only about 2.31 accepted distinct-bank accesses on average without replay/queuing. Replay actual load addresses. If a matrix stride maps all three loads to one bank, test padding one row or hashing the bank index before adding a read port.

### Problem 3 — speculation threshold

Waiting for unknown stores costs 8 cycles. Speculation succeeds in 97% of cases at 1 cycle and violations cost 35 cycles:

$$
C_{spec}=0.97(1)+0.03(35)=2.02\ \text{cycles}.
$$

Collect exposed recovery cycles by load/store PC pair. Train a dependency for repeated offenders and check whether the reduced replay burst offsets the new waiting time.

## Design check

Check byte overlap and which value the load consumed. Forward if still possible or replay the stale load and affected consumers before retirement.

**Read next**

- [Retirement, Recovery, and Precise State](03_Retirement_Recovery_and_Precise_State.md) for replay/flush completion
- [Cache Coherence](../06_Coherence_and_Consistency/01_Cache_Coherence.md) after a physical request enters the hierarchy

### Abbreviations

| Term | Meaning |
|---|---|
| AGU | address-generation unit |
| ALU | arithmetic logic unit |
| CPU | central processing unit |
| DRAM | dynamic random-access memory |
| IPC | instructions per cycle |
| KiB | kibibyte |
| L1 | level-one cache |
| LQ | load queue |
| LSQ | load-store queue |
| LSU | load-store unit |
| MLP | memory-level parallelism |
| MSHR | miss status holding register |
| PC | program counter |
| RISC | reduced instruction set computer |
| ROB | reorder buffer |
| SQ | store queue |
| TLB | translation lookaside buffer |

## Cross-references

- **Window and scheduling:** [Out-of-Order Execution](01_OoO_Execution.md).
- **Ordering contract:** [Memory Consistency and Atomics](../06_Coherence_and_Consistency/02_Memory_Consistency_and_Atomics.md), [Cache Coherence](../06_Coherence_and_Consistency/01_Cache_Coherence.md).
- **Recovery/commit:** [Retirement, Recovery, and Precise State](03_Retirement_Recovery_and_Precise_State.md).
- **Translation/cache:** [TLB and Virtual Memory](../05_Virtual_Memory/01_TLB_and_Virtual_Memory.md), [Cache Microarchitecture](../04_Cache_Hierarchy/01_Cache_Microarchitecture.md).

## References

1. G. Chrysos and J. Emer, “Memory Dependence Prediction Using Store Sets,” ISCA 1998.
2. A. Moshovos and G. Sohi, “Streamlining Inter-operation Memory Communication via Data Dependence Prediction,” MICRO 1997.
3. RISC-V International, [RVWMO Memory Consistency Model](https://docs.riscv.org/reference/isa/unpriv/rvwmo.html).
4. Intel, *64 and IA-32 Architectures Software Developer's Manual* and Optimization Reference Manual.
5. A. Roth, “Store Vulnerability Window (SVW): Re-Execution Filtering for Enhanced Load Optimization,” ISCA 2005.

---

**Navigation:** [Out-of-Order Backend index](00_Index.md) · [CPU index](../00_Index.md)

---

← [Out-of-order execution](01_OoO_Execution.md) · [All chapters](../../../reference/Contents.md) · [Retirement and precise recovery](03_Retirement_Recovery_and_Precise_State.md) →
