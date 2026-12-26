# Quality of Service (QoS), Ordering, and Input/Output (I/O) Coherence

[Course](../../../Start_Here_Learning_Path.md) · [Section](00_Index.md) · [How the tools work](../../../Tool_Theory.md)

**A low-priority burst blocks a latency-sensitive peripheral. What bound would you request?**

Quality of service turns a shared fabric from best effort into an enforceable latency, bandwidth, priority, or fairness policy. Input/output coherence defines how devices and processor caches obtain compatible views of memory. A priority field alone is not a guarantee; every queue, bridge, network, and memory scheduler on the path must preserve the service contract.

> **Prerequisites** · [AHB, AXI, and APB](../03_Transaction_Protocols/01_AHB_AXI_APB.md) (channels, IDs, ordering), [ACE and CHI](../../01_CPU_Architecture/06_Coherence_and_Consistency/03_ACE_and_CHI.md), and [Routing, Flow Control, and Deadlock](../04_On_Chip_Networks/02_Routing_Flow_Control_and_Deadlock.md).

---

## 0. The design problem

A fabric is correct when transactions complete with required ordering. A product is usable only when critical traffic completes within a bounded service envelope despite CPUs, GPUs, NPUs, DMA, refresh, and coherence sharing queues and links.

```mermaid
flowchart TD
    Masters["CPU / GPU / NPU / DMA"] --> Tag["requestor + class + security + ordering tags"]
    Tag --> NI["network interface queues"]
    NI --> NoC["VCs / arbitration / links"]
    NoC --> Home["home / coherence / IOMMU"]
    Home --> Cache["shared cache"]
    Cache --> MC["memory controller"]
    Policy["QoS policy + monitor IDs"] --> NI
    Policy --> NoC
    Policy --> Cache
    Policy --> MC
```

QoS fails when identity or policy disappears at one stage. Ordering fails when two stages assume the other is the serialization point. I/O coherence fails when device caches/DMA use a different visibility domain than software expects.

## Before the details: end-to-end guarantees cross many schedulers

A requester usually passes through a source queue, protocol bridge, on-chip network, memory controller, and return path. Each stage can delay work. A quality-of-service label merely carries intent; a guarantee requires compatible admission control, bounded bursts, arbitration, buffering, and progress rules at every stage. Otherwise a high-priority request can remain trapped behind lower-priority work already occupying an ordered queue.

Bandwidth and latency guarantees are different. Weighted arbitration can provide a long-term bandwidth share while still allowing an unacceptably long burst delay. A strict priority can reduce urgent latency but starve background traffic. Aging, deadlines, reservations, or credit limits address different policies. Ordering constraints may also force one request to wait for an older request even when it has higher priority.

**Beginner checkpoint:** state the protected requester, traffic envelope, metric, time window, and overload behavior. Then derive or measure the worst-case path, including dependent responses and memory timing—not just one router’s arbitration result.

## 1. Define service contracts

| Contract | Example metric | Appropriate mechanism |
|---|---|---|
| minimum bandwidth | ≥ 20 GB/s over 10 µs windows | token/reservation + downstream capacity |
| maximum average latency | mean ≤ 100 ns | priority/weight + utilization control |
| tail latency | p99 ≤ 500 ns | admission, aging, isolation, bounded interference |
| deadline | complete by display/audio period | time-aware scheduling and budget |
| fairness | weighted slowdown or max-min share | weighted arbitration + resource accounting |
| isolation | one tenant cannot exceed allocation | partition/quota at all bottlenecks |

Priority alone does not guarantee latency if a low-priority long packet is non-preemptive, buffers are full, or memory is in an uninterruptible command sequence. Contracts need a traffic envelope and assumptions about maximum blocking.

## 2. Carry identity and intent end to end

A request may carry:

- source/requestor ID;
- transaction/order ID;
- traffic class/priority;
- partition/control ID and monitoring ID;
- VM/security domain;
- coherent/cacheable/shareable attributes;
- latency-sensitive, bandwidth, isochronous, or best-effort class;
- deadline/age;
- read/write/atomic/device ordering attributes.

Bridges must define how fields map, merge, or terminate. If 16 upstream requestors collapse to one downstream ID, per-requestor QoS and ordering may be lost unless sideband context is retained internally.

Monitoring identity should be separable from control identity: several cores may share one allocation while being measured individually, or one VM may span several initiators.

## 3. Arbitration mechanisms

Every arbitration point shares one anatomy: each traffic class has its own queue, an optional **regulator** shapes how large a burst that class may release (the token bucket of §4), and an **arbiter** applies exactly one policy to pick a single winner per cycle. The schemes below differ only in the rule inside that arbiter box — fixed priority, round-robin, weighted/deficit, or age/deadline are alternative policies, not alternative structures.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":32,"padding":8,"wrappingWidth":135,"diagramPadding":12}}}%%
flowchart TD
    Q0["class 0 queue: control / latency"] --> R0["regulator (r,b)"]
    Q1["class 1 queue: bandwidth"] --> R1["regulator (r,b)"]
    Q2["class 2 queue: best effort"] --> R2["regulator (r,b)"]
    R0 --> ARB{"arbiter policy"}
    R1 --> ARB
    R2 --> ARB
    ARB -->|"one grant per cycle"| OUT["downstream port / link"]
    POL["QoS policy: weights, thresholds, age, budgets"] --> ARB
    POL --> R0
    POL --> R1
    POL --> R2
```

**Contract.** Every arrow from `POL` is *configuration*, not traffic: the policy block sets weights, thresholds, and bucket parameters, and never carries a transaction. Every other arrow carries one request. `ARB` emits exactly one grant per cycle, which is what makes the arbiter — not the queues — the point where fairness is decided.

**Trace one best-effort burst.** Class 2 floods `Q2`. Its regulator `R2` releases requests only while its token bucket has credit, so the flood reaches `ARB` as a shaped stream rather than a wall. `ARB` still applies its policy among whatever the three regulators offer, so class 0 keeps winning grants during the burst. Remove `R2` and the same flood arrives unshaped: a work-conserving arbiter will hand class 2 every cycle class 0 happens not to want, and class 0's tail latency degrades even though its *priority* never changed.

**The trade-off.** The regulator is what bounds the damage one class can do, and it is also what leaves bandwidth unused when the other classes are idle — a shaped class cannot burst into spare capacity it has no tokens for. Choosing $(r,b)$ is therefore choosing how much idle bandwidth you are willing to waste to protect a latency guarantee.

### Fixed priority

Low latency for critical traffic, but starvation unless aging or budgets constrain it.

### Round-robin

Simple fairness by grants, not bytes or service time. A requester with long bursts receives more bandwidth per grant.

### Weighted round-robin / deficit round-robin

Weights allocate service; deficit accounting handles variable packet sizes. Over a long interval, class $i$ target share is approximately

$$
s_i=\frac{w_i}{\sum_jw_j}
$$

when all classes are backlogged. Hierarchical scheduling can reserve first by tenant/class, then arbitrate requestors within each.

### Age/deadline aware

Age prevents starvation; earliest-deadline policies serve real-time traffic when admission ensures total utilization is feasible. Unbounded priority escalation can disrupt lower-class guarantees, so define budgets.

## 4. Bounding latency

Worst-case path latency sums fixed pipeline/transport plus interference at each shared resource:

$$
L_{worst}\le L_{base}+\sum_k B_k,
$$

where $B_k$ is bounded blocking at NI queues, router VCs, links, home nodes, shared caches, and memory controller. One unbounded queue makes the end-to-end bound unbounded.

Sources of non-preemptive blocking:

- maximum packet/burst already on a link;
- DRAM read/write batch or refresh;
- cache miss/coherence transaction holding an entry;
- atomic or device transaction;
- retry/backoff interval;
- bridge packetization.

Admission control limits offered load so reservations are feasible. Burstiness needs token-bucket parameters $(r,b)$: long-term rate $r$ and burst $b$. A rate guarantee without a burst bound cannot guarantee finite short-window latency.

**Token bucket, intuitively.** Picture a bucket filled with tokens (one token per byte of credit) at a steady rate $r$, holding at most $b$. A request spends tokens equal to its size; an empty bucket makes it wait. Sitting idle refills the bucket, so a class that has been quiet may release a burst of up to $b$ at once — its reward for saving credit — after which it is throttled to exactly the drip rate $r$. The burst cap is what makes interference finite: the most any class can inject in a window of length $T$ is bounded by $b + rT$, an arrival curve downstream stages can size buffers and latency against.

*Worked number.* Take $r = 20$ GB/s and $b = 4$ KB. Because $20\text{ GB/s} \times 1\,\mu\text{s} = 20\text{ KB}$, any 1 µs window admits at most $b + rT = 4 + 20 = 24$ KB — an idle class may burst 4 KB immediately, then sustains 20 GB/s. Drop $b$ and the same 20 GB/s-average source could legally deliver a megabyte in one cycle, so a latency-critical neighbor sharing the next queue faces unbounded short-window backlog: the concrete failure the burst bound prevents.

## 5. Ordering domains and IDs

Transaction protocols often allow out-of-order completion across IDs while preserving order within defined ID/address/domain combinations. More IDs increase MLP but enlarge reorder buffers at bridges/targets.

An ordering point may be:

- source store buffer;
- coherent home node;
- shared cache/memory controller;
- device endpoint;
- bridge crossing into a stronger domain.

Document each operation's completion meaning. “Write response received” might mean accepted into a target buffer, visible to coherent observers, or committed to a device. Software synchronization must wait for the right point.

Responses returning out of order need source-side tags and reorder semantics. Never infer age from arrival order after adaptive routing or independent channels.

**Worked example — same ID versus different ID.** A producer must land a data payload *before* it sets a `ready` flag the consumer polls. Give both writes the same ordering ID (say `AWID=7`) to a common destination and the fabric must present them in issue order: the flag can never overtake the payload, and no barrier is needed. Give them different IDs (`AWID=7` payload, `AWID=8` flag) and that guarantee vanishes — the two IDs may complete in either order, so on separate queues or adaptive routes the flag can land first. The consumer then observes `ready=1` and reads stale payload. The remedies are the three levers of this section: reuse one ordering ID, insert a barrier between the writes, or lean on same-path posted-write ordering (the trick §14 uses to make a message-signalled interrupt need no explicit fence). This is precisely why arrival order across IDs proves nothing about age.

## 6. Coherent versus noncoherent I/O

### Noncoherent DMA

Device reads/writes memory without participating in CPU cache coherence. Software/firmware must clean dirty CPU lines before device reads, invalidate stale CPU lines before consuming device writes, and order descriptor/doorbell operations.

### I/O coherent

Device requests enter the coherent domain so homes/snoop filters resolve CPU cache copies. This simplifies shared buffers but adds protocol traffic, directory state, ordering, and potentially device caches.

### Device cache coherent

A device cache can hold shared/owned lines and respond to probes. It needs transaction capacity, eviction/writeback, reset/error behavior, and deadlock-safe request/response resources like any other coherent agent.

Coherence scope may be inner, outer, system, or device-specific. “Coherent” must state which agents and memory types participate.

**Protocol names for the three modes.** In Arm AMBA terms the taxonomy above has standard names, and naming the snoop *direction* is the quickest way to keep them straight. Noncoherent DMA is a **no-snoop** access (plain AXI, or ACE-Lite with coherency disabled): the device reaches memory directly and software does the cache maintenance. I/O coherent is **one-way (unidirectional) snoop**, the domain of an **ACE-Lite** master (CHI RN-I): its read or write makes the home snoop the fully coherent CPU caches so the device always sees the current copy — but the device exposes no snoop input, so it is never snooped back. Coherence flows *toward* the device, not *from* it. Device cache coherent is **two-way snoop**, a full **ACE** master (CHI RN-F): its cache holds shareable lines and answers snoops like any CPU. The asymmetry is the whole point — one-way snoop buys correct visibility for a cacheless or write-through device without the writeback, eviction, and deadlock-avoidance burden of being a snoopable agent. The coherent read path is then just device → home → one-way snoop of the CPUs → LLC/memory → device:

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    DEV["I/O device read (ACE-Lite, no snoopable cache)"] --> HN["interconnect home / snoop filter"]
    HN -->|"one-way snoop"| CPU["fully coherent CPU caches"]
    CPU -->|"dirty data or clean ack"| HN
    HN -->|"on miss, fetch"| LLC["LLC / memory"]
    LLC --> HN
    HN -->|"current data"| DEV
    NS["no-snoop or DMA: snoop skipped;<br/>software cleans and invalidates first"] -.-> HN
```

Section 6.1 traces that one-way-snoop path in full; the no-snoop path is the manual-maintenance baseline it replaces.

**Naming the maintenance: what "software does the cache maintenance" compiles to.** The no-snoop path is cheap only because the work moved, not because it vanished. Making every device fully coherent puts a snoop lookup at every cached agent on the path of every device access: a 100 Gb/s network interface sustaining 12.5 GB/s of DMA touches $12.5\times10^{9}/64\approx195$ M lines/s, so on a 64-core system a broadcast design would demand $1.25\times10^{10}$ tag lookups/s of snoop bandwidth — the protocol traffic and directory pressure §6.1 charges to I/O coherence. Noncoherent DMA declines that bill and issues one **cache-maintenance operation (CMO)** per block instead, on the core that already holds the data. Those operations have architectural names in both instruction set architectures (ISAs), and a driver writer needs the mapping:

| What the driver needs | Arm A-profile | RISC-V |
|---|---|---|
| write dirty copies back so the device reads current data, block stays valid | `DC CVAC` (clean by virtual address to the point of coherency) | `cbo.clean` (Zicbom) |
| write back **and** drop the block — the conservative form before handing a buffer to a device | `DC CIVAC` | `cbo.flush` (Zicbom) |
| drop stale copies before consuming a buffer the device wrote, **without** writeback | `DC IVAC` | `cbo.inval` (Zicbom) |
| establish a whole block of zeros without first reading it | `DC ZVA` | `cbo.zero` (Zicboz) |
| non-binding prefetch hint for read, write, and instruction fetch | `PRFM PLD…`, `PRFM PST…`, `PRFM PLI…` | `prefetch.r`, `prefetch.w`, `prefetch.i` (Zicbop) |

Both columns share one definition shape — the operand is an effective (virtual) address, translated, and the effect lands on the *physical* block, which is what makes the operation reachable through any alias ([Address Translation and Cache Indexing §9](../../01_CPU_Architecture/04_Cache_Hierarchy/03_Address_Translation_and_Cache_Indexing.md)).

**Why `cbo.zero` is a bandwidth mechanism, not a convenience.** A store to a cold write-back line first *fetches* the line — 64 B read from memory — and later writes it back: 128 B of DRAM traffic per 64 B the program actually wrote. `cbo.zero` establishes the block as zeros without the fetch, so zeroing a 4 KiB page moves 4 KiB instead of 8 KiB. That is a 2× cut on an operation the kernel performs on every page it hands to a process and on every DMA buffer it scrubs before reuse.

**The CMO block size is a discoverable platform parameter, and it is not the cache line size.** A driver flushing a 4 KiB buffer needs the stride to advance by. RISC-V deliberately does not let software read that stride out of a cache-geometry register, because a portable binary would then have to ask *which* cache — L1, L2, and the last level need not share a line size, and the answer changes on the next implementation. Instead the platform description reports one **CMO block size per extension** (a device tree carries `riscv,cbom-block-size` and `riscv,cboz-block-size` as separate properties), and every `cbo.*` acts on exactly that granule whatever the hardware does underneath: a design with 32 B lines and a declared 64 B block applies the operation to two lines. The indirection is what keeps the software application binary interface (ABI) independent of the microarchitecture, and it is why `cbo.zero`'s granule is permitted to differ from `cbo.flush`'s.

**`menvcfg` and `senvcfg` decide who may issue them at all.** Three fields of the machine-level environment-configuration control and status register (CSR) `menvcfg` — `menvcfg.CBIE`, `menvcfg.CBCFE`, and `menvcfg.CBZE` — control whether S-mode and below may execute the invalidate, the clean/flush, and the zero operations respectively; `senvcfg` carries the same fields for U-mode and `henvcfg` for a guest. Closed, the instruction raises an illegal-instruction exception rather than silently doing nothing, so the level above gets control. `CBIE` is two bits rather than one, and the extra encoding is the mechanism: it can permit `cbo.inval` *but redefine it to behave as `cbo.flush`*. A hypervisor wants that because `cbo.inval` **discards** dirty data — a guest invalidating a block that holds a line another domain has not yet written back destroys it, and the loss is silent. The hypervisor's three positions are therefore trap-and-emulate, allow, and allow-but-make-it-safe, and only the first costs a world switch per operation. This is the same permission-revocability argument [Privileged Architecture, CSRs, and Traps §11.2](../../01_CPU_Architecture/01_Core_Foundations/04_Privileged_Architecture_CSRs_and_Traps.md) makes for `mcounteren`: an operation that is a capability rather than a hint must be revocable per level, and the trap is a hook for the level above, not a refusal.

### 6.1 Follow one coherent device read: ordering, service class, and fault are one contract

Use a network-interface controller (NIC) transmit descriptor as the concrete path. The CPU writes a packet buffer and descriptor in write-back cache, rings a memory-mapped doorbell, and the NIC reads the descriptor/data. A baseline noncoherent design can work only if software cleans every dirty cache line before the doorbell and invalidates completion lines afterward. Missing one maintenance operation exposes stale data. **I/O coherence removes that manual visibility step by letting the home snoop CPU caches; it does not remove ordering, translation, QoS, or fault state.**

```mermaid
%%{init: {"sequence": {"actorMargin": 25, "width": 116, "height": 68, "messageMargin": 30}}}%%
sequenceDiagram
    participant CPU as CPU + cache
    participant DEV as coherent NIC
    participant IOM as IOMMU
    participant FAB as NoC/QoS fabric
    participant H as Home<br/>directory
    CPU->>CPU: write packet<br/>+ descriptor D52
    CPU->>DEV: release/fence,<br/>doorbell D52
    DEV->>IOM: ReadShared IOVA,<br/>RID=9, context,<br/>control class
    opt mapping fault
        IOM-->>DEV: fault(RID=9),<br/>retain D52 as<br/>fault-pending
        CPU->>IOM: repair mapping, invalidate/fence
        DEV->>IOM: bounded replay<br/>of D52 read
    end
    IOM->>FAB: PA, requester,<br/>order and QoS,<br/>security and<br/>coherence
    FAB->>H: admit and<br/>arbitrate under<br/>control-class<br/>budget
    H->>CPU: snoop dirty descriptor/cache<br/>line if needed
    CPU-->>H: data + downgrade/ack
    H-->>FAB: Data(RID=9,<br/>coherence state,<br/>poison status)
    FAB-->>DEV: ordered response,<br/>retire RID=9 once
    DEV->>DEV: fetch payload,<br/>transmit
    DEV->>CPU: coherent<br/>completion<br/>write,<br/>interrupt after<br/>visibility point
```

**1. Publish before notifying.** CPU stores may sit in a store buffer or cache and the interconnect may use independent channels. A release operation/fence orders the descriptor and payload writes before the doorbell. The doorbell's arrival tells the device that descriptor `D52` exists; it is not by itself proof that unordered older stores are visible. Coherence answers *which copy is current* when the device reads, while the fence answers *whether the producer was allowed to advertise the work yet*.

**2. Allocate identity before issue.** The NIC retains descriptor state `{ring/sequence D52, I/O virtual address, length, operation, retry count, completion target}` and allocates request ID `RID=9`. Its outbound request adds device/stream or process context, ordering domain, coherent/cacheable/shareable attributes, security domain, monitoring ID, and requested service class. These fields have different owners: `RID` matches completion, the order domain prevents illegal overtaking, the context selects translation/protection, and the QoS class affects service but not correctness.

**3. Translate and police intent.** The IOMMU resolves the I/O virtual address through its context/IOTLB/page walker and checks read permission. It emits a physical address while preserving or trusted-remapping requester, order, coherence, and monitoring identities. An untrusted NIC cannot promote itself to an unrestricted highest class: platform policy maps its device/context plus operation into allowed QoS. Translation miss entries and page-walk bandwidth are part of the end-to-end service path; priority preserved after the IOMMU is useless if the walk queue itself has unbounded interference.

**4. Enforce QoS at every finite queue.** Descriptor/control reads may use a low-latency class while bulk payload reads use a bounded-bandwidth class. Source credits prevent the device from filling all fabric/home entries; virtual channels or reserved buffers preserve mandatory responses; weighted/age arbitration carries the class through NoC and memory-controller service. A priority value alone cannot preempt a long packet already on a link, an active DRAM burst, or a coherence transaction holding a home entry, so the service contract includes maximum burst/outstanding counts and admission bounds.

**5. Resolve coherence at the home.** If the CPU owns the descriptor line dirty, memory is stale. The home sends a snoop, receives data plus downgrade/ack, updates directory state, and returns the current line to `RID=9`. The NIC need not force a CPU cache clean, but the coherent path consumes home transaction state, snoop/response capacity, and possibly an ownership transfer. Response/data traffic must retain a progress path independent of new device requests.

**6. Preserve completion meaning.** The NIC cannot post “transmit complete” when its read was merely accepted. It consumes the descriptor/payload, performs the I/O operation, then writes a coherent completion record. The interrupt is ordered after the completion's declared visibility point. The CPU's handler performs the matching acquire/read before reusing the buffer. This creates the software happens-before chain `CPU publish → doorbell → device read/use → completion visible → interrupt/CPU consume`.

**7. Fault without duplicating work.** If translation or permission fails, the IOMMU creates a fault record containing device/context, address, access type, `RID=9`, reason, and timestamp; no home request is issued. For a recoverable page-request design, the NIC keeps `D52` in a `fault-pending` state while software installs/repairs the mapping, performs the required IOTLB invalidation and fence, and authorizes a bounded replay. Replay may use a new transport request ID, but it remains tied to the same descriptor sequence, and only one successful device operation/completion is permitted. A permission violation, poison returned by coherence/memory, retry limit, device reset, or inaccessible dirty owner instead produces a declared error completion/containment path. Retrying indefinitely at top priority would turn one fault into denial of service.

The implementation state follows directly: descriptor/fault/retry tables in the device; context, IOTLB and walk-MSHR state in the IOMMU; per-class token/deficit/age and outstanding quotas at each arbitration point; per-ID order/reorder entries; home transient/snoop masks; and completion visibility/interrupt state. More coherent outstanding work hides latency but expands every one of those tables. Reserved queues and bandwidth improve isolation but strand capacity when idle unless borrowing/reclaim is safe. Stronger ordering reduces reorder logic but serializes independent payload reads. Coherent I/O removes software cache-maintenance cost while adding snoop traffic, directory pressure, device-reset rules, and verification state.

**Replayable observation and verification.** Correlate descriptor `D52`, device/context, `RID`, physical address, order domain, QoS/partition/monitor IDs, home transaction, and completion sequence across timestamped probes. Attribute latency to doorbell wait, device queue, translation/walk, fabric admission/serialization, home/snoop, memory, return/reorder, and device service; count offered/admitted/completed bytes, throttled cycles, borrowed/reclaimed capacity, snoops/dirty interventions, faults/replays, poison, deadline misses, and maximum age by class. Assertions should prove publish-before-doorbell and completion-before-interrupt under the declared memory model; no request reaches the home after a translation denial; QoS/security remapping is authorized; retries cannot create two live operations or two completions for `D52`; same-domain ordering is preserved despite different classes; mandatory responses progress; and device reset drains/aborts transactions and coherent ownership before state is discarded. Replaying the captured boundary events with the same contract/policy must reproduce the same fault decision and terminal completion.

## 7. IOMMU, address identity, and QoS

Translation can change request attributes and latency. The IOMMU associates device/process context, permissions, memory type, and sometimes QoS IDs. Its context/IOTLB miss queues are shared bottlenecks that need partitioning or bounded service.

A device request flow can be blocked by:

1. command queue;
2. IOMMU context lookup/walk;
3. coherent home transaction;
4. NoC and cache;
5. memory scheduler;
6. response/reorder queue.

QoS tags must survive translation, or be intentionally remapped by trusted policy. Untrusted devices should not assert the highest priority directly.

## 8. Resource partitioning

End-to-end isolation may require:

- NI ingress queue quotas;
- VC/buffer reservation;
- weighted link arbitration;
- maximum outstanding transaction credits;
- home/directory transaction quotas;
- cache capacity and MSHR partitions;
- memory-controller bandwidth/command budgets;
- IOMMU walk/context quotas.

Allow elastic borrowing when capacity is idle, but reclaim without deadlock and preserve minimum guarantees. A two-threshold scheme—guaranteed minimum and hard maximum—often balances isolation and utilization.

Memory-system partitioning architectures such as Arm MPAM transport partition identifiers so downstream components can implement capacity/bandwidth controls and monitoring.

## 9. Feedback control and stability

Controllers measure bandwidth/latency and adjust weights/throttles. Risks:

- delayed measurements cause oscillation;
- local controllers fight (cache throttles while memory raises priority);
- phase bursts are mistaken for permanent demand;
- accumulated credits produce post-throttle bursts;
- priority inversion through dependencies (critical response waits on low-priority request).

Use coordinated objectives, bounded update rates, hysteresis, and dependency-aware priority inheritance. Mandatory coherence responses may inherit the class of the transaction they unblock.

## 10. Error, reset, and maintenance traffic

QoS policy must reserve progress for:

- coherence responses and writebacks;
- IOMMU invalidations/fences;
- DRAM refresh and RAS scrub;
- interrupts and fault reports;
- power-management handshakes;
- device reset/drain;
- debug/firmware control.

Starving maintenance to maximize foreground bandwidth can cause data loss or permanent deadlock. During reset, block new traffic, drain/cancel outstanding requests with defined completion, invalidate coherent/device state, then release resources.

## 11. Verification and observability

Invariants:

- ordering within each defined domain/ID is preserved;
- responses match exactly one request despite retries/reordering;
- hard partition limits and security remaps are enforced;
- mandatory traffic eventually progresses under admitted load;
- noncoherent cache-maintenance sequences produce correct visibility;
- coherent device reset cannot leave dirty/untracked data;
- QoS IDs cannot be forged across trust boundaries.

Counters per hop/resource and class:

- offered, accepted, serviced bytes/transactions;
- queue occupancy/age and maximum blocking;
- arbitration grants, deficit/tokens, throttled cycles;
- latency percentiles and deadline misses;
- cache/MSHR/walker/memory share;
- coherent probes/ownership transfers and DMA maintenance;
- policy changes and saturation events.

## 12. Estimates and design rules

- Priority is not a latency guarantee without bounded blocking and admitted load.
- End-to-end QoS is only as strong as the least-controlled shared resource.
- IDs define ordering and concurrency; bridges must preserve or explicitly terminate them.
- Noncoherent DMA requires cache maintenance plus ordering; coherent I/O pays protocol/state costs.
- Monitoring and control identities serve different purposes.
- Reserve progress for responses, invalidations, refresh, RAS, and reset traffic.
- A wired interrupt costs a pin and route per source and does not scale; an MSI is a posted write — thousands of vectors at zero pins, but subject to fabric QoS and blocking (§14).
- An MSI must share the ordering domain of the data it announces (posted-write ordering), or the handler can read stale memory — §6.1's publish-before-notify, enforced here by write ordering (§14).
- IPIs are register-write-triggered software interrupts (GIC SGI / RISC-V CLINT software bit) carrying reschedule and TLB shootdown; interrupt latency is bounded by the least-controlled queue on the MSI/translation path plus the longest interrupt-masked software region (§14).

## 13. Worked problems

### Problem 1 — weighted share

Three saturated classes have weights 4:2:1 on a 70 GB/s link. Long-term targets are 40, 20, and 10 GB/s. If class 1 is idle, an elastic scheduler may let others borrow; guarantees define how quickly its 40 GB/s is restored when it returns.

### Problem 2 — non-preemptive blocking

A 256 B low-priority packet is already transmitting on a 32 B/cycle link when a critical packet arrives. Minimum blocking is 8 cycles (or remaining serialization), even with strict priority. Bounding maximum packet size bounds this interference term.

### Problem 3 — incomplete partition

Two VMs each receive half the LLC ways, but VM A occupies all memory-controller entries with long row misses. VM B's hits are isolated; its misses are not. Add outstanding/queue quotas and bandwidth/age policy downstream before claiming latency isolation.

## 14. Interrupt architecture: routing, inter-processor interrupts, and message-signalled interrupts

An interrupt is the fabric's asynchronous control plane: the mechanism that turns "a source needs attention" into "the right core takes a prioritized trap," without the core polling. This page owns it because a modern device interrupt is not a wire — it is a **message-signalled interrupt (MSI)**, an ordinary posted memory write that must obey the very ordering, translation, and quality-of-service rules developed above. An interrupt that overtakes the data it announces is the same stale-read hazard as a missing cache-maintenance step in §6.1.

**Why routing must be architected.** A shared system-on-chip has hundreds of interrupt sources — per-device completion and error lines, timers, performance-counter overflows, mailboxes — and a handful to dozens of cores, each possibly hosting several virtual machines. Delivery must (a) select a target core by affinity or policy, (b) prioritize so an urgent source preempts a background one, (c) mask per core during critical sections, and (d) ideally reach a guest without a hypervisor trap. Software polling of every source wastes energy and destroys latency, so a dedicated **interrupt controller** performs the select/prioritize/mask decision in hardware. Its minimal structure is two-tier — a global **distributor** holding source→target routing, per-source priority, and pending state; and a per-core **interface/redistributor** holding the running-priority comparison that raises the core's interrupt pin. The split exists for the same reason a network-on-chip separates global routing from local arbitration (§3): affinity and priority are a chip-wide table, but the accept/preempt decision is per core and must be fast.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    DEVw["device wire (SPI, level or edge)"] --> DIST["distributor / PLIC (priority, affinity, pending)"]
    COREx["core issuing an IPI"] -->|"SGI or MSIP register write"| DIST
    DEVm["PCIe or coherent device"] -->|"MSI posted write (addr, data)"| ITS["ITS or IMSIC<br/>translate DeviceID and Event<br/>to INTID and target, IOMMU-checked"]
    ITS --> DIST
    TMR["per-core timer (PPI / CLINT)"] --> RD0["redistributor / CPU interface (running-priority compare)"]
    DIST --> RD0
    DIST --> RD1["redistributor / hart context (claim, complete)"]
    RD0 -->|"IRQ if priority beats running"| C0["core 0 takes trap"]
    RD1 --> C1["core N takes trap"]
```

**Arm GIC — distributor, redistributor, translation.** The **Generic Interrupt Controller (GIC)** splits sources by scope. The distributor owns **Shared Peripheral Interrupts (SPIs)** — device interrupts routable to any core by an affinity value, each with priority, group (security), enable, and pending state. The per-core redistributor and CPU interface own **Private Peripheral Interrupts (PPIs)** (per-core sources such as the core's own timer), **Software Generated Interrupts (SGIs)** (the inter-processor mechanism below), and **Locality-specific Peripheral Interrupts (LPIs)** — the MSI-backed, memory-configured class. An interrupt is delivered only when its priority beats the core's *running priority*; the CPU interface performs that compare and asserts the interrupt pin. LPIs are translated by the **Interrupt Translation Service (ITS)**, which maps a device's identity and event number to an LPI number and a target redistributor through memory-resident tables.

**RISC-V PLIC/CLINT — priority plus claim/complete.** The **Platform-Level Interrupt Controller (PLIC)** is deliberately simpler: a global priority per source, a per-hart (hardware thread) enable mask, and a per-hart threshold. A hart with a pending, enabled source above threshold sees its external-interrupt bit set; it **claims** (reads a register that atomically returns the highest-priority pending source identifier and clears its pending bit), services, then **completes** (writes the identifier back). Claim/complete is the handshake that serializes delivery and prevents double service — the RISC-V analogue of the GIC's priority-drop and end-of-interrupt. Timer and software interrupts bypass the PLIC: the **Core-Local Interruptor (CLINT)** raises the timer interrupt from a per-hart compare register and the software interrupt from a per-hart bit. The **Advanced Interrupt Architecture (AIA)** adds an **Incoming MSI Controller (IMSIC)** per hart to receive MSIs as writes and an **Advanced PLIC (APLIC)** that routes wired interrupts and can convert them to MSIs — the same MSI-first direction as the GIC's LPIs. (See the CPU book's [RISC-V ISA](../../01_CPU_Architecture/01_Core_Foundations/02_RISC_V_ISA.md) §5.2 for the trap control-and-status registers, CLINT/PLIC base addresses, and the ≤1023-source, 0–7-priority PLIC bounds.)

**Inter-processor interrupts (IPIs).** A core must interrupt another core to reschedule it, to run a cross-call, and above all to perform **translation-lookaside-buffer (TLB) shootdown** — because there is no hardware TLB fan-out, invalidating a mapping means interrupting every core that may cache it and waiting for acknowledgements ([TLB and Virtual Memory](../../01_CPU_Architecture/05_Virtual_Memory/01_TLB_and_Virtual_Memory.md) §8). An IPI is a **software-generated interrupt raised by a register write**: in the GIC, writing the `ICC_SGI1R` system register with a target affinity and SGI number makes the target redistributor set that SGI pending; in RISC-V, one hart sets another's software-interrupt bit in the CLINT with a store. There is no wire per core pair — the "wire" is a register write routed by the controller. The shootdown cost $T_{shoot}(N)\approx t_{IPI}+(N{-}1)\,t_{flush}+t_{sync}$ (TLB page §8) makes the IPI issue/deliver latency $t_{IPI}$ the fixed cost that directed and batched shootdown amortize; the interrupt architecture is why $O(N)$ can be cut to $O(K)$ by sending the IPI only to the $K$ cores that hold the mapping.

**Message-signalled interrupts (MSIs) — and the ordering tie-in.** Giving each source a dedicated wire to the controller needs a pin and a fabric route per source and does not scale — a modern network or storage device has one interrupt per queue per core, thousands in all. An MSI removes the wire: the device signals by performing an ordinary **posted memory write** to a controller-decoded address with a data payload naming the vector. At enumeration the device is programmed with an MSI address (the controller's translation window) and a per-vector data value; to raise vector $v$ it issues a write of `data = v` to that window. The controller (GIC ITS, or RISC-V IMSIC) decodes the target from the address and the event from the data; an input-output memory management unit (IOMMU)/ITS translates the device's requester identity plus event through a device table into an interrupt number and target, sets it pending, and delivers. MSI-X generalizes this to a large per-function table of independent (address, data) pairs.

The **ordering rule is the reason this lives on this page.** Because the MSI is a posted write on the *same ordered path* as the device's direct-memory-access (DMA) data writes, the producer/consumer ordering already developed here — a posted write cannot pass an earlier posted write on the same path (§5; Peripheral Component Interconnect Express, PCIe, states this explicitly) — guarantees the interrupt write drains *behind* the data writes it announces. So when the core takes the interrupt and reads the buffer, the payload is already globally visible, with **no device-side fence required**. This is exactly §6.1's "publish before notifying," but the fence is free: the interrupt *is* a write in the same ordered stream, not a separate doorbell on a separate channel. Break the rule — let the MSI ride a relaxed-ordering path or a different, unordered virtual channel than the data — and the handler can observe stale memory, the identical hazard §6.1 warns of, now caused by broken write ordering rather than missing cache maintenance. The architectural requirement: **the interrupt-signalling write must share the data's ordering domain, or an explicit barrier must precede it.** The same ITS/IOMMU translation also provides isolation (interrupt remapping): a device may raise only the vectors and targets its device-table entry permits, so a malicious or buggy device cannot inject an interrupt into another domain — the interrupt-side counterpart of the untrusted-device QoS rule in §7.

*Worked number — the pin blowup MSI removes.* $N$ device interrupts each wanting a distinct controller input need $N$ dedicated wires. PCIe legacy `INTx` collapses to only four shared wires per link, so many functions and queues share a line and the handler must poll all sharers to find the source — $O(\text{sharers})$ dispatch and no per-queue steering. MSI-X gives up to **2048 vectors per function** with **zero** additional pins, each just a distinct (address, data) write. A 64-core server network card wanting one completion vector per core per queue ($64\times 8 = 512$ vectors) is impossible as wires but trivial as MSI-X table entries: the pin cost goes from 512 impossible dedicated lines to none, because the interrupts ride the existing memory-write path.

*Worked number — an interrupt-latency budget.* End-to-end device-to-handler latency is $t_{signal}+t_{translate}+t_{controller}+t_{deliver}+t_{core}$. For a 5 µs deadline: the MSI posted write crosses the fabric under a control service class (§4), bounded by the maximum non-preemptible blocking $B$ (a 256 B packet on a 32 B/cycle link is 8 cycles, Problem 2) — small *unless* an uncontrolled ITS/IOMMU table walk sits behind bulk traffic (§7), which can add microseconds; budget fabric + translate ≤ 1 µs by reserving a walk/response class. Redistributor set-pending plus priority compare is tens of ns; trap entry (pipeline drain + vector fetch) is tens to hundreds of cycles. That leaves ~3.8 µs for the worst-case **interrupt-masked software region**, which usually dominates: a driver holding interrupts off for 20 µs blows any hardware budget. The lesson mirrors §4 — the hardware terms are small and boundable; the guarantee is only as strong as the least-controlled queue on the MSI/translation path plus the longest software mask.

**Trade-off — wired versus MSI.** A wired line (GIC SPI/PPI, RISC-V CLINT) has the lowest, most deterministic latency, needs no memory write or translation, and works before the IOMMU and memory are up — so it is kept for a small fixed set of always-critical, on-die sources: the per-core timer, watchdog, performance-counter overflow, and the reset/boot path. Its cost is a pin and route per source; it does not scale and does not virtualize naturally. An MSI scales to thousands of vectors at zero pins, rides the ordered fabric (inheriting data ordering for free), and is remappable and virtualizable — at the cost of fabric bandwidth subject to QoS/blocking, memory-resident tables (GIC LPI configuration/pending, ITS device/collection tables), a live IOMMU, and edge-only delivery (a lost write is a lost interrupt, so the path must be reliable). *When the simpler option wins:* a microcontroller-class SoC with a dozen peripherals and no virtualization is smaller and lower-latency with a flat wired controller or a bare PLIC; the ITS-plus-tables machinery earns its area only when source count and virtualization demand it — the same "spend complexity where it pays" logic as the AXI/APB tiering.

**Virtualized delivery.** A hypervisor must deliver a device's interrupt to a guest virtual CPU (vCPU). Trap-and-emulate — physical interrupt → hypervisor trap → software injection into the guest's virtual controller — costs a world switch on *every* interrupt. GICv3 **list registers** let the hypervisor queue virtual interrupts the core delivers as virtual interrupts without re-trapping per interrupt; GICv4 **direct injection** goes further, giving the ITS a virtual-processor (vPE) table so an incoming LPI targeting a *resident* vCPU is set pending in that vCPU's virtual-LPI pending table and delivered directly, with no hypervisor trap at all (a doorbell interrupt notifies the hypervisor only when the target vCPU is not scheduled). RISC-V AIA gives each hart guest interrupt files in the IMSIC for the same purpose. *Worked number:* trap-and-emulate may cost ~1–2 µs of hypervisor overhead per interrupt; at $10^5$ interrupts/s that is 10–20% of a core spent shuttling interrupts, which direct injection removes almost entirely — at the cost of per-vPE memory-resident tables and more controller state (a migrating vCPU must carry its pending virtual-LPI state). *When the simpler option wins:* software injection via list registers suffices at low interrupt rates or without GICv4 hardware; direct injection pays off only for interrupt-heavy virtualized network/storage I/O.

## Design check

Specify maximum non-preemptible service time, arbitration delay and downstream backpressure assumptions. Exercise the worst legal burst just before the urgent request.

**Read next** · cache/memory partitioning, IOMMU/device integration, real-time policy, and package/off-die fabrics. This page owns the end-to-end enforcement path.

### Abbreviations

| Term | Meaning |
|---|---|
| ACE | AXI Coherency Extensions |
| AHB | Advanced High-performance Bus |
| APB | Advanced Peripheral Bus |
| AXI | Advanced eXtensible Interface |
| CHI | Coherent Hub Interface |
| CLINT | Core-Local Interruptor |
| CPU | central processing unit |
| DDR | double data rate |
| DMA | direct memory access |
| DRAM | dynamic random-access memory |
| GB | gigabyte |
| GIC | Generic Interrupt Controller |
| GPU | graphics processing unit |
| IOMMU | input-output memory management unit |
| IOTLB | input-output translation lookaside buffer |
| IPI | inter-processor interrupt |
| ITS | Interrupt Translation Service |
| LLC | last-level cache |
| LPI | locality-specific peripheral interrupt |
| MLP | memory-level parallelism |
| MSHR | miss status holding register |
| MSI | message-signalled interrupt |
| NoC | network on chip |
| NPU | neural processing unit |
| PLIC | Platform-Level Interrupt Controller |
| RAS | reliability, availability, and serviceability |
| VC | virtual channel |

## Cross-references

- **Transport/protocol:** [AHB, AXI, and APB](../03_Transaction_Protocols/01_AHB_AXI_APB.md), [ACE and CHI](../../01_CPU_Architecture/06_Coherence_and_Consistency/03_ACE_and_CHI.md), [Routing, Flow Control, and Deadlock](../04_On_Chip_Networks/02_Routing_Flow_Control_and_Deadlock.md).
- **Memory controls:** [Prefetching, Replacement, and QoS](../../01_CPU_Architecture/04_Cache_Hierarchy/02_Prefetching_Replacement_and_QoS.md), [DDR Controller](../02_Shared_Memory/01_DDR_Controller.md).
- **Devices/translation:** [Page Walkers, IOMMUs, and Virtualization](../../01_CPU_Architecture/05_Virtual_Memory/02_Page_Walkers_IOMMUs_and_Virtualization.md), [Host Interface, Memory Visibility, and Scheduling](../../03_NPU_Architecture/03_System_Integration/01_Host_Interface_Memory_Visibility_and_Scheduling.md).
- **Interrupts/traps (§14):** [RISC-V ISA](../../01_CPU_Architecture/01_Core_Foundations/02_RISC_V_ISA.md) (trap CSRs, CLINT/PLIC), [TLB and Virtual Memory](../../01_CPU_Architecture/05_Virtual_Memory/01_TLB_and_Virtual_Memory.md) (IPI-driven TLB shootdown); MSI ordering builds on §5 and §6.1 of this page.

## References

1. Arm, AMBA AXI/ACE/CHI architecture specifications.
2. Arm, [MPAM deployment overview](https://developer.arm.com/community/arm-community-blogs/b/servers-and-cloud-computing-blog/posts/practice-in-mpam-deploy-and-verify-mpam-on-ubuntu).
3. RISC-V International, IOMMU QoS Identifiers Extension in the [IOMMU specification](https://docs.riscv.org/reference/iommu/index.html).
4. W. Dally and B. Towles, *Principles and Practices of Interconnection Networks*.
5. K. Goossens et al., “QoS for On-Chip Communication,” in *Networks on Chips*, 2003.

---

**Navigation:** [System Fabrics index](00_Index.md) · [Interconnect index](../00_Index.md)

---

[Section Index](00_Index.md) · [Root Index](../../../Index.md) · next ➡ [Chiplets, Compute Express Link (CXL), and Die-to-Die Architecture](02_Chiplets_CXL_and_Die_to_Die.md)
