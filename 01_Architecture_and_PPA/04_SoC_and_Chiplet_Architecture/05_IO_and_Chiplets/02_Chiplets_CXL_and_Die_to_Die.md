# Chiplets, Compute Express Link (CXL), and Die-to-Die Architecture

[Home](../../../README.md) · [All chapters](../../../reference/Contents.md) · [SoC and chiplets section](00_Index.md) · [Glossary](../../../reference/Glossary.md)

**A link advertises 64 GB/s. What can a stream of 64-byte payloads sustain with 16 bytes of overhead each?**

A chiplet is one silicon die intended to compose with others inside a package. Compute Express Link provides cache-coherent and memory-semantic protocols beyond a single die; Universal Chiplet Interconnect Express (UCIe) defines die-to-die connectivity. Partitioning trades yield, reuse, and modularity against link latency, energy, bandwidth, packaging, test, security, and failure recovery.

> **Prerequisites** · [Full-Chip Modeling](../01_System_Modeling/01_Full_Chip_Modeling.md), [ACE and CHI](../../01_CPU_Architecture/06_Coherence_and_Consistency/03_ACE_and_CHI.md), [Network on Chip](../04_On_Chip_Networks/01_Network_on_Chip.md), and [IC Packaging](../../../07_Manufacturing_and_Bringup/02_IC_Packaging.md).

---

## 0. The design problem

A chiplet system moves boundaries that were once internal wires onto standardized or proprietary die-to-die links. The move can improve yield, reuse, reticle scaling, technology specialization, and product composition. It also adds serialization, PHY power, protocol conversion, package dependencies, and new reset/RAS/security domains.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":32,"padding":8,"wrappingWidth":135,"diagramPadding":12}}}%%
flowchart TD
    CPU["compute chiplet"] --> D2D0["D2D adapter + PHY"]
    GPU["accelerator chiplet"] --> D2D1["D2D adapter + PHY"]
    IO["I/O chiplet"] --> D2D2["D2D adapter + PHY"]
    D2D0 --> Pkg["package fabric / interposer / bridge"]
    D2D1 --> Pkg
    D2D2 --> Pkg
    Pkg --> Mem["HBM / memory chiplets"]
    CXL["off-package CXL fabric"] --> IO
    Mgmt["discovery, security, RAS, power"] --> D2D0
    Mgmt --> D2D1
    Mgmt --> D2D2
```

The architecture must decide **where semantics terminate**, not only how many gigabits cross the package.

## Before the details: a boundary converts wires into a protocol

Inside one die, nearby blocks may exchange wide signals with tight clocking and shared reset assumptions. Across a chiplet boundary, the design needs physical lanes, training, clock tolerance, flow control, error detection, retry, discovery, and reset sequencing. The boundary therefore adds latency and energy and creates new failure modes even when logical behavior is preserved.

Partitioning can improve yield by replacing one large die with smaller dies, reuse mature process nodes for analog or I/O functions, and enable several products from common components. The benefits depend on known-good-die test, package yield, substrate routing, thermal density, and the traffic placed across the boundary. Fine-grained feedback loops suffer most from added latency; bulk transfers tolerate it better.

**Beginner checkpoint:** quantify bytes per second, round-trip sensitivity, energy per bit, outstanding-credit requirement, and failure behavior for every cut edge. “Use chiplets” is not an architecture until the partition and link contract are explicit.

## 1. Why partition a die?

Partitioning benefits:

- yield improvement from smaller dies;
- reuse of validated I/O, compute, cache, and analog tiles;
- mixing process nodes (dense logic, SRAM, analog/PHY);
- scaling past reticle limits;
- product binning and configurable chiplet counts;
- independent development schedules and suppliers.

Costs:

- duplicated PHY/adapters, clocks, test, management, and keepout;
- higher latency/energy per crossing;
- package/interposer area, yield, and routing constraints;
- limited edge/bump bandwidth;
- cross-die coherence/directory complexity;
- known-good-die test and repair;
- thermal and power-delivery coupling;
- security/trust between dies.

The right partition cuts few latency-critical, high-bandwidth paths and many modular/technology-specific ones.

## 2. A first partition cost model

For boundary $b$ with traffic $T_b$ bytes/s, energy $E_b$ J/byte, and latency sensitivity coefficient $\lambda_b$, crossing cost is

$$
C_b=T_bE_b+\lambda_bL_b+ A_{adapter,b}+P_{idle,b}.
$$

Total value also includes die yield and reuse. With defect density $D_0$ and die area $A$, a simple Poisson yield is

$$
Y\approx e^{-D_0A}.
$$

Because $Y$ falls exponentially in $A$, dividing the function across $n$ dice of area $A/n$ each raises per-die yield to $e^{-D_0A/n}>e^{-D_0A}$.

Splitting reduces individual die area but package yield multiplies component/assembly yields and adds link/test overhead. More chiplets are not automatically cheaper.

Use traffic matrices from representative workloads. An average boundary traffic number hides bursts and coherence fanout that set queue/credit requirements.

## 3. Semantic partition choices

### 3.1 Protocol tunneling

Carry an existing on-die transaction/coherence protocol across the link. Benefits: preserves semantics and can make remote agents look local. Costs: link must carry fine-grained messages, ordering, retries, and virtual channels; latency may expose protocol assumptions designed for short wires.

### 3.2 Protocol termination and translation

Terminate on-die protocol at an adapter, then use a die-to-die transport and reconstruct transactions remotely. This localizes domains and supports heterogeneous chiplets, but bridges need reorder buffers, flow-control translation, error mapping, and precise completion semantics.

### 3.3 Message/software boundary

Partition at coarse queues, DMA, or software messages. It minimizes coherence and fine-grained latency coupling, but shifts data placement and synchronization to software/compiler.

Choose the coarsest boundary compatible with product latency and programmability.

## 4. UCIe stack as an architectural framework

Universal Chiplet Interconnect Express (UCIe) standardizes die-to-die physical/link capabilities and protocol mappings so chiplets can interoperate. Conceptually:

| Layer | Owns |
|---|---|
| protocol | PCIe/CXL or streaming/raw protocol semantics |
| die-to-die adapter | flitization, CRC/retry, ordering/flow mapping |
| physical | lanes, training, repair, clocking, electrical signaling |
| management/DFx | discovery, test, telemetry, reset, power, debug |

The layers are peers across the boundary: each die's layer cooperates with the *same* layer on the far die — the protocol layer reconstructs transactions, the adapters exchange retry and flow control between themselves, and the two PHYs train and repair the lanes. The physical link splits into a wide **mainband** (data plus a forwarded clock) and a small always-on **sideband** that trains the link and negotiates parameters before any protocol traffic flows.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    subgraph DIEA["die A"]
        direction TB
        PA["protocol: PCIe / CXL / streaming"] --> AA["D2D adapter: flit, CRC/retry, arb/mux"]
        AA --> HA["PHY: train, repair, signaling"]
    end
    subgraph DIEB["die B"]
        direction TB
        HB["PHY: train, repair, signaling"] --> AB["D2D adapter: flit, CRC/retry, arb/mux"]
        AB --> PB["protocol: PCIe / CXL / streaming"]
    end
    HA -- "mainband: data lanes + fwd clock + valid" --> HB
    HA -. "sideband: training + parameters" .-> HB
```

The exact feature set depends on specification version and package class. Architecture models should parameterize lane count, data rate, flit overhead, retry buffer, training, and repair rather than hard-coding a headline bandwidth.

Effective bandwidth:

$$
BW_{eff}=N_{lane}R_{lane}\eta_{encoding}\eta_{flit}\eta_{protocol}\eta_{retry}.
$$

Small coherence/control packets can have lower efficiency than large streaming transfers because headers/CRC/flow-control consume a larger fraction.

**Beachfront (shoreline) bandwidth density.** The formula above gives *total* link bandwidth, but a chiplet can only place die-to-die bumps along its **die edge**, so the scarce resource is edge length — not the lane count you can name on paper. Beachfront density measures bandwidth per millimeter of edge: with micro-bumps at pitch $p$ in $r$ rows within the edge band and a signal fraction $f$ (the rest carry power, ground, and clock), signal lanes per mm $= f\,r\,(1000/p)$ for $p$ in $\mu\text{m}$, so density $= f\,r\,(1000/p)\,R$ at per-lane rate $R$. *Illustrative:* $p=45\,\mu\text{m}$, $r=4$, $f=0.5$, $R=16$ Gb/s gives $0.5\times4\times(1000/45)\times16 \approx 711$ Gb/s/mm $\approx 89$ GB/s per mm of edge, so a chiplet with 8 mm of usable edge is capped near 710 GB/s however many lanes the logic wants. The only levers up are tighter pitch (advanced-package micro-bumps or hybrid bonding, §11.1) or higher per-lane rate $R$ — which is why edge and bump bandwidth is a first-class partition constraint (§11), not a packaging afterthought.

**Beyond UCIe.** UCIe is one die-to-die standard, not the only one: Bunch of Wires (BoW, an Open Compute Project PHY) targets simpler organic packages with parallel single-ended wires, trading UCIe's richer adapter, repair, and protocol-mapping feature set for lower complexity and cost. The stack framework above still applies — parameterize the PHY rather than assume a specific one.

## 5. Link latency and credit sizing

Crossing latency includes source adapter, serialization, PHY/link, package propagation, destination adapter, and protocol reconstruction:

$$
L_{D2D}=L_{src}+L_{ser}+L_{phy}+L_{pkg}+L_{dst}+L_{protocol}.
$$

Round-trip coherence or load latency crosses twice and may visit a remote home/cache. Link replay after CRC errors adds a tail, so retry-buffer depth must cover the link round-trip bandwidth-delay product.

Credits need enough outstanding bytes to fill the pipe:

$$
C_{bytes}\gtrsim BW_{target}L_{credit}.
$$

Partition credits by virtual channel/protocol class to keep mandatory responses moving. A wide physical link can still underperform if transaction limits or adapter reorder entries are too small.

## 6. Coherence across chiplets

Options:

- one system-wide coherent domain with distributed homes/directories;
- coherent within compute chiplets, noncoherent/DMA across selected boundaries;
- hierarchical coherence: local directories summarized to a global level;
- memory-side coherence through a host/home agent;
- explicit software-managed sharing.

System-wide coherence improves programmability but makes remote latency, directory placement, snoop filtering, and failure recovery architectural. A hierarchical directory can track one bit per chiplet at the upper level and finer sharers locally, trading extra hop/lookup for scalable storage.

Coherence deadlock proof must include adapter queues and link VCs. A chiplet reset must not discard dirty owned data or outstanding acknowledgements silently.

### 6.1 Follow one coherent read across the boundary—and recover without completing it twice

Take a CPU on compute chiplet A that loads cache line `X`. `X` is absent locally, and the address-to-home map assigns its coherence home and attached memory to I/O/memory chiplet B. This one load crosses four different contracts: CPU/cache, coherence protocol, die-to-die transport, and physical link. Keeping their state and completion meanings separate is the key to a correct adapter.

**1. Admit the miss before transmitting it.** The local cache allocates a miss-status entry and requester transaction tag `T37`. That entry records at least `{line X, requesting core/load, requested permission, returned-beat mask, error state}`. The coherence requester creates a `ReadShared(X, requester=A, txn=T37)` message. If the miss table, request queue, or remote-link credits are exhausted, admission backpressures the cache; it must not emit a request it cannot later match.

**2. Convert protocol identity into transport identity.** Chiplet A's protocol adapter maps the coherence request class to a request virtual channel (VC), adds destination/home and ordering attributes, and packetizes it. The link layer then assigns link sequence number `S418`, consumes request-VC credit, calculates a cyclic redundancy check (CRC), and retains an exact copy in a **retry buffer**. `T37` survives end to end so the coherence response finds the cache miss. `S418` exists only between the two adjacent link adapters so a corrupted flit can be replayed. Confusing these tags leads either to duplicate cache transactions or to a retry buffer that can never retire.

**3. Receive or replay at link granularity.** Chiplet B checks framing and CRC before exposing the request to its coherence engine. If the check fails, B does not create a home transaction; it requests replay of `S418`. A resends the retained bytes, not a newly constructed coherence request. If the check passes, B accepts `S418` once, suppresses any duplicate sequence, advances its receive sequence, and acknowledges it. A may then release retry-buffer entry `S418`. Separately, B returns flow-control credit when the receive-buffer slot is actually reusable. An acknowledgment retires replay state; a credit grants future storage. Combining them is possible in an encoding, but their logical invariants remain different.

**4. Execute coherence at the remote home.** The B-side protocol adapter reconstructs `ReadShared(X,T37)` and allocates a home transaction entry. The directory lookup determines whether memory is authoritative or another cache owns modified data. If memory is current, the home reads it. If an owner holds dirty data, the home sends a snoop, waits for owner data and required acknowledgments, updates directory sharer/owner state, and only then forms the permitted data response. Link receipt of the request was therefore *not* architectural completion; coherence can still be waiting hundreds of cycles after `S418` was acknowledged.

**5. Return data under an independent progress path.** The response/data message carries `{requester=A, txn=T37, line X, permission/state, beat number, error/poison}` on response/data VCs. B's transmit adapter repeats the credit, sequence, CRC, and retry procedure in the reverse direction. Independent request and response credit pools are a liveness feature: a flood of new reads must not consume the storage needed by the data that releases their miss entries.

**6. Complete exactly once at the requester.** A verifies and accepts each return flit, reconstructs the coherence data response, and uses `T37` to update the original miss entry. Only after all required data beats and coherence conditions arrive may the cache install the line in the granted state, wake the CPU load, and free `T37`. A duplicate link flit is suppressed by link sequence state; a duplicate protocol completion is rejected because `T37` is no longer live. These are complementary defenses at different layers.

```mermaid
%%{init: {"sequence": {"actorMargin": 25, "width": 116, "height": 68, "messageMargin": 30}}}%%
sequenceDiagram
    participant CPU as CPU/cache A
    participant AA as coherence +<br/>D2D adapter A
    participant AB as D2D +<br/>coherence<br/>adapter B
    participant H as Home B
    participant M as memory or<br/>dirty owner
    CPU->>AA: miss X, allocate<br/>T37, ReadShared<br/>(X,T37)
    Note over AA: request VC<br/>credit--,<br/>assign S418, save<br/>retry copy, CRC
    AA->>AB: flit S418<br/>containing<br/>txn T37
    opt CRC error
        AB-->>AA: NAK/replay<br/>from S418,<br/>no coherence<br/>request created
        AA->>AB: replay<br/>identical S418
    end
    AB-->>AA: link ACK S418,<br/>credit when<br/>receive<br/>slot frees
    AB->>H: deliver<br/>ReadShared<br/>(X,T37)<br/>exactly once
    H->>M: directory<br/>lookup, memory<br/>read or snoop<br/>dirty owner
    M-->>H: data + required<br/>ownership<br/>response
    H-->>AB: Data X, T37,<br/>state, beats
    Note over AB: spend VC credit<br/>new link ID<br/>keep retry copy
    AB->>AA: response flits<br/>with txn T37
    AA-->>AB: link ACK/credits
    AA->>CPU: match T37,<br/>install line,<br/>wake load,<br/>free T37
```

The enabling state can be reviewed as a layered ledger:

| Layer/state owner | Minimum live metadata | Freed when |
|---|---|---|
| cache requester/miss entry | line, requester, `T37`, permission, beat mask, error | coherence data/completion conditions satisfied |
| source coherence adapter | opcode, home/destination, ordering class, protocol VN, `T37` | protocol handoff/response contract permits |
| D2D link transmitter | link sequence `S418`, exact flit copy, CRC, retry/ack state, VC | peer acknowledges valid receipt |
| D2D flow control | credits and in-flight accounting per VC | receiver declares buffer reusable |
| remote home transaction | line lock/transient directory state, requester/`T37`, snoop/ack/data masks | directory transition commits and response launches |
| destination reassembly | packet length/flit mask, poison/error, protocol class | complete message is delivered or aborted |

**Transient corruption uses replay; link-state loss uses recovery.** A CRC error leaves both adapters in the same session with retry/receive sequence state intact, so link-local replay is invisible to coherence apart from latency. A link-down event, peer reset, or lost retry/credit state is different: the receiver may no longer know whether `S418` was accepted. Blindly replaying or resetting credits can create a duplicate request or overwrite a full buffer. Recovery must be an explicit distributed state machine:

```mermaid
stateDiagram-v2
    [*] --> Serving
    Serving --> Quiescing: link loss,<br/>timeout or reset
    Serving --> LinkReplay: CRC<br/>error
    LinkReplay --> Serving: ACK
    LinkReplay: LinkReplay<br/>Session intact
    Quiescing --> Training: stop injection, snapshot or abort in-flight state
    Training --> Reconcile: lanes train/repair, exchange capabilities and epoch
    Reconcile --> Serving: same epoch<br/>window reconciled
    Reconcile --> ProtocolRecovery: peer epoch changed or transport state lost
    ProtocolRecovery --> Serving: resolve old requests<br/>rebuild credits<br/>enable routes
```

During **quiescing**, stop new injection, mark the route unavailable, and retain retry/protocol tables. During **training**, repair or down-width lanes and re-establish electrical/link framing. During **reconciliation**, exchange a session epoch, accepted-sequence/replay-window state, and fresh credit baseline. Replay is safe only if both peers prove the same session and agree which sequences were accepted. If the peer epoch changed, raise a transport abort into the coherence layer: the requester/home tables must resolve each old transaction, roll back or finish transient directory state, and reissue only under a new transaction identity after the old one cannot complete. If an unreachable chiplet may own dirty data, recovery cannot invent a clean copy; policy must preserve the owner through reset, reach it over another route, poison/isolate the affected lines, or declare a fatal containment event.

**PPA and losing cases.** Retry depth follows link bandwidth × acknowledgment round trip; credit storage follows bandwidth × credit round trip; home/requester outstanding depth follows coherence bandwidth × full remote latency. These are three related but non-interchangeable windows. Deeper windows sustain throughput and tolerate bursts, but cost SRAM, leakage, sequence comparators, timers, muxing, and reset retention. More protocol VCs isolate request/response/data progress but multiply buffers and arbitration. A narrower repaired link preserves availability at reduced bandwidth and longer serialization; continuing at full injection rate merely moves congestion into adapters. Fine-grained false sharing, ownership ping-pong, or remote atomics can be latency-bound despite a link that reaches peak streaming bandwidth, so “GB/s passed” is not a sufficient partition result.

**Counters, fault injection, and assertions.** Measure protocol requests/completions by class, remote-home/dirty-owner cases, request-to-first-data and full completion tails, credits and retry-buffer high-water marks, credit/ack stalls separately, CRC/sequence errors, replays and replayed bytes, duplicate suppressions, lane repair/down-width time, link epochs, quiesce/retrain/reconcile latency, aborted/reissued transactions, and outstanding dirty ownership at faults. Assert:

- credits never underflow/overflow and `free + occupied + in_flight` matches declared capacity;
- an unacknowledged sequence retains an immutable retry copy, and an accepted sequence is delivered upward at most once;
- link ACK cannot complete `T37`; only the coherence response may free the miss entry;
- response/data traffic has a reachable, fairly served progress path independent of request pressure;
- a session-epoch change prevents ambiguous old replay and forces explicit protocol resolution;
- reset/link loss cannot silently discard a dirty owner, home transient, accepted request, or completion;
- every admitted coherent read eventually completes, reports poison/error, or enters a declared containment state under the platform's fault assumptions.

## 7. CXL: coherent and memory semantics off package

Compute Express Link (CXL) layers cache/memory protocols with PCIe-based discovery/I/O. Architecturally, devices can expose:

- accelerator functions with coherent access to host memory;
- device-attached memory accessed by the host;
- memory expansion/pooling through switches/fabrics;
- device caches participating under host-managed coherence rules.

The host typically remains a key coherence/management authority. CXL memory is not “slow DRAM with a different connector”; it has fabric/host bridge latency, device controllers, failure domains, poison/RAS, hot-plug/fabric management, and NUMA placement.

For tiered memory, break-even migration follows

$$
N_{reuse}(L_{remote}-L_{local}) > L_{copy}+L_{coherence}+L_{mapping}.
$$

Capacity-only data may remain remote; hot latency-sensitive data may migrate or be replicated under consistency constraints.

*Worked latency adder.* Representative idle load-to-use numbers make the inequality concrete. Local DDR5 is $L_{local}\approx 90$ ns; direct-attached CXL.mem is $L_{remote}\approx 220$ ns (about $2.4\times$), because the load crosses $L_{D2D}$ (§5) twice plus the device-side memory controller, and a switch hop adds roughly 50–100 ns more. The per-access penalty of staying remote is therefore $L_{remote}-L_{local}\approx 130$ ns. If migrating a page costs $L_{copy}+L_{coherence}+L_{mapping}\approx 2\,\mu\text{s}$ (copy the page, rebuild mappings, settle coherence), break-even is $N_{reuse} > 2000/130 \approx 15$ touches before migration pays. Cold capacity data touched a handful of times stays remote; a hot line reused dozens of times migrates — the same break-even shape as the §7.2 bias flip ($N>L_{flip}/\Delta$), because a tier migration *is* a per-page ownership move.

### 7.1 The three multiplexed sub-protocols: CXL.io, CXL.cache, CXL.mem

CXL earns its place by carrying **three protocols on one physical link**, because one device edge has three unlike needs and neither separate links (wasted pins) nor a single tunnel (wrong latency/overhead) serves all three:

| Sub-protocol | Initiator and semantics | Coherence role |
|---|---|---|
| **CXL.io** | PCIe-based enumeration, configuration, register access, DMA, interrupts, hot-plug | non-coherent; always present — it bootstraps and manages the device |
| **CXL.cache** | device coherently caches host memory (device-to-host, D2H, requests; host-to-device, H2D, snoops/responses) | device is a coherent agent under the host home/directory (asymmetric — the device holds no directory) |
| **CXL.mem** | host accesses device-attached memory (master-to-subordinate, M2S, reads/writes; subordinate-to-master, S2M, data) | device memory is subordinate; the host home resolves coherence; optional metadata + poison |

**Mechanism — one link, dynamic multiplex.** A flex-bus arbitration multiplexer (ARB/MUX) interleaves .cache and .mem on a **latency-optimized fixed-format flit** with .io on the **PCIe transaction-layer packet (TLP)** format, choosing per flit. The coherent classes share a slim, fixed header to minimize per-message overhead; .io keeps the full PCIe packet because it must stay enumeration-compatible with existing software. **Why not tunnel everything over .io?** Tie it to §4's efficiency identity $BW_{eff}=N_{lane}R_{lane}\eta_{encoding}\eta_{flit}\eta_{protocol}\eta_{retry}$: a small coherent message pays a much smaller header on the .cache/.mem flit path than as a PCIe TLP. *Worked number:* a 64-byte line as a PCIe memory-write TLP carries roughly 24–30 B of header/sequence/framing → $\eta_{protocol}\approx 64/(64{+}28)\approx 70\%$; as a CXL.mem flit slot the header is a few bytes → $\eta_{protocol}\gtrsim 90\%$. That ~20-point efficiency gap on line-grained coherent traffic — exactly the "small coherence/control packets have lower efficiency" remark of §4 — is why .cache/.mem exist as distinct formats rather than riding .io.

Structurally, the two coherent protocols converge on the slim flit link layer while .io keeps the full PCIe path, and the ARB/MUX chooses per flit onto one shared Flex Bus PHY:

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TB
    IO["CXL.io: enumerate, config, DMA, hot-plug"]
    CACHE["CXL.cache: device caches host memory"]
    MEM["CXL.mem: host reads device memory"]
    IO --> TLP["PCIe transaction + data-link layers, TLP format"]
    CACHE --> FLIT["CXL.cache/.mem link layer, slim fixed flit"]
    MEM --> FLIT
    TLP --> MUX["ARB/MUX: choose format per flit"]
    FLIT --> MUX
    MUX --> PHY["Flex Bus physical layer: logical + analog"]
    PHY --> LINK["one shared off-package link"]
```

**Device types (needed for §7.2).** The sub-protocol mix defines the device class: **Type-1** = .io + .cache (an accelerator with no local memory that coherently caches host memory — e.g. a coherent network adapter); **Type-2** = .io + .cache + .mem (an accelerator *with* device-attached memory that both caches host memory and exposes its own — e.g. a GPU or FPGA); **Type-3** = .io + .mem (a pure memory expander or pool, the §8 case). **Trade-off / when the simpler option wins:** a memory expander needs only .io + .mem — adding .cache would force a coherent agent's snoop/response machinery onto a device that never caches host memory, pure waste; and a streaming accelerator that only bulk-reads host data can often use plain PCIe DMA with no .cache at all. Spend a coherent sub-protocol only where the access pattern needs its granularity.

### 7.2 Host bias versus device bias for a Type-2 device

**Why bias exists.** A Type-2 accelerator constantly touches its *own* attached memory during a compute kernel. If every such access must resolve host coherence — snoop the host in case it cached the line — the accelerator pays a full **off-package host round-trip to reach memory millimeters away**, precisely in the inner loop where bandwidth and latency matter most. Bias removes that cost for data the device owns.

**Mechanism.** A **per-page bias bit**, tracked in a bias table (typically resident in device memory), selects where coherence for that page resolves. Under **host bias** it resolves at the host home: the host may cache the page and device accesses route through the host coherence path (CXL.mem with a host snoop) — correct while the host is producing or consuming that data. Under **device bias** it resolves *locally* at the device, which is guaranteed no host-cached copy exists, so the device reads and writes its attached memory with **no host snoop** — correct during the accelerator's compute phase. Flipping host→device requires a **barrier**: the host flushes/invalidates any cached copies of those pages before the device may assume exclusivity. **Structural argument:** this is the **off-die cousin of the Exclusive state** ([Cache Coherence](../../01_CPU_Architecture/06_Coherence_and_Consistency/01_Cache_Coherence.md)) — a line in E is guaranteed to have no other cacher and so can be written with zero bus traffic; device bias is "E-state at page granularity across the package boundary."

```mermaid
stateDiagram-v2
    [*] --> HostBias
    HostBias: Host bias<br/>Device accesses resolve at host home.
    DeviceBias: Device bias<br/>Device accesses resolve locally.
    HostBias --> DeviceBias: host flushes page<br/>no cached copies
    DeviceBias --> HostBias: host needs page<br/>device yields exclusivity
```

**Derivation — flip cost versus snoop-per-access.** Let a kernel make $N$ accesses to a device-attached page. Host bias costs $\approx N\,\Delta$, where $\Delta$ is the per-access penalty of routing through host coherence (a snoop/ownership check adds link + home latency and consumes host directory bandwidth even when pipelined). Switching to device bias costs $L_{flip}$ for the host barrier and page flush. The device still performs local memory accesses, but their added host-coherence cost is $N\cdot 0$ in this model. Device bias wins when
$$N\,\Delta > L_{flip}\quad\Longleftrightarrow\quad N > \frac{L_{flip}}{\Delta},$$
the same shape as §7's tiered-memory migration inequality $N_{reuse}(L_{remote}-L_{local})>L_{copy}+L_{coherence}+L_{mapping}$ — a **bias flip** changes which coherence agent handles the page’s accesses. The page can stay in device memory throughout. For example, with $L_{flip}\approx 2\,\mu\text{s}$ (barrier plus flushing ~64 lines/page across the link) and a snoop penalty $\Delta\approx 200\,\text{ns}$ avoided per access, device bias reduces this overhead for $N>10$ accesses per page. With ten accesses the savings just cover the transition. With eleven they exceed it under the stated assumptions. Repeated host and device accesses can require repeated ownership changes, each with its own barrier and cache flush. Keep host bias for frequently shared pages. Consider device bias when the device can reuse a page across a long phase without host access.

### 7.3 Inter-chip accelerator scale-up is a third semantic class

CXL is centered on host/device I/O, cache, and memory roles. Accelerator scale-up fabrics instead connect peer GPUs/NPUs through direct links or switches and optimize frequent remote memory operations, atomics, and collectives. Representative proprietary families include NVLink/NVSwitch and Infinity Fabric/xGMI; UALink defines an open accelerator scale-up protocol. Their exact operations and coherence guarantees differ by version.

Do not collapse these into “coherent links”:

| Property | Same-package coherent D2D | CXL host/device fabric | Accelerator scale-up | RDMA scale-out |
|---|---|---|---|---|
| natural initiator | cache/home agent | host or CXL device | peer accelerator | NIC queue pair |
| basic operation | coherence message | `.io`, `.cache`, `.mem` | remote read/write/atomic/DMA | send/receive, RDMA read/write/atomic |
| coherence authority | distributed/home directory | named host/home role | protocol-specific; often software across peers | software ownership/message completion |
| typical granularity | line/flit | line/memory request/TLP | cache line or larger transfer | packet/message |
| management | package firmware | enumeration + fabric manager | fabric manager/runtime | subnet/network manager |

Memory semantics alone do not mean a snooping, fully hardware-coherent cache domain. UALink 1.0, for example, provides peer reads, writes, atomics, and an I/O-coherency contract inside the destination system node while software maintains coherence among accelerator caches across nodes. The design must state which cached copies are invalidated by hardware and which phase boundary/cache operation software owns.

### 7.4 Scale-up endpoint microarchitecture

```mermaid
flowchart TD
    CORE["GPU/NPU cores, DMA,<br/>collective engine"] --> GMMU["Address translation<br/>local versus remote"]
    GMMU --> ORD["Memory-order and scope tracker"]
    ORD --> REM["Remote operation builder<br/>read/write/atomic/message"]
    REM --> TXQ["Per-class TX queues<br/>request, response, data, control"]
    TXQ --> RT["Destination/route selection<br/>striping and sequence"]
    RT --> LL["Link layer<br/>credits, CRC, replay, encryption"]
    LL --> PHY["SerDes/PHY lanes"]
    PHY --> SW["Direct peer or switch fabric"]
    SW --> RPHY["Remote PHY/link endpoint"]
    RPHY --> RX["Protection + duplicate check<br/>operation reconstruction"]
    RX --> HOME["Remote L2/home/memory<br/>or collective target"]
```

Per outstanding remote operation retain:

```text
source accelerator/context and remote destination
local virtual address, translated remote address/handle
operation, size, byte mask, atomic operand
ordering semantic and scope/domain
end-to-end transaction/sequence ID
route/plane/striping choice
packet/response bitmap and timeout
link/replay epoch, error/poison, completion state
```

Address translation can use a partitioned global address-space scheme: software imports a remote allocation, the source MMU maps a local virtual range to `{destination accelerator, remote address/handle, permissions}`, and the destination validates the exporter/importer identity before touching memory. A raw remote physical address without protection, lifetime, and revocation state is not a secure programming model.

### 7.5 Follow one remote atomic

Suppose accelerator A performs a release-qualified fetch-add on a counter in accelerator B's memory:

1. A's memory-order tracker waits until selected older writes reach the required source/fabric ordering point.
2. Address translation resolves the pointer to destination B and checks remote-atomic permission.
3. The endpoint allocates transaction `T90`, records the old-value destination register, and packetizes the request.
4. Each link hop uses its own sequence/CRC/replay identity; switches route by destination and traffic class.
5. B validates source/process/key and sends the operation to the home/L2 atomic queue for that address.
6. The home serializes against overlapping operations, reads `old`, writes `old+operand` exactly once, and forms a response carrying `old`.
7. A matches `T90`, completes acquire-side obligations if requested, writes the result register, and retires the operation.

```mermaid
%%{init: {"sequence": {"actorMargin": 25, "width": 116, "height": 68, "messageMargin": 30}}}%%
sequenceDiagram
    participant A as accelerator A
    participant EA as A scale-up<br/>endpoint
    participant S as switch fabric
    participant EB as B endpoint
    participant H as B home/atomic<br/>unit
    A->>EA: release<br/>fetch_add(remote<br/>counter),<br/>allocate T90
    Note over EA: older release<br/>set reaches<br/>ordering point
    EA->>S: AtomicAdd(T90,<br/>B, address,<br/>operand)
    S->>EB: routed packet,<br/>hop replay<br/>invisible above<br/>link layer
    EB->>H: authorize<br/>and serialize
    H->>H: old=counter,<br/>then<br/>counter=old+operand<br/>exactly once
    H-->>EB: AtomicResp(T90,<br/>old)
    EB-->>S: response
    S-->>EA: response
    EA-->>A: match T90,<br/>satisfy<br/>acquire if any,<br/>return old
```

If a link retries before B accepts the request, the atomic is not performed. If B performed it but the response is lost, A must not blindly resend as a new atomic. End-to-end duplicate identity or a terminal “performed/not performed” recovery protocol is mandatory for non-idempotent operations.

### 7.6 Switch, topology, and collective hardware

A scale-up switch has ingress PHY/link endpoints, request validation, route/partition lookup, per-class/VC buffers, crossbar or multistage switching, schedulers, egress endpoints, and a management/telemetry processor. A topology can be:

- direct all-to-all for a small fixed accelerator count;
- one switch stage for uniform reach;
- leaf/spine or multistage for more endpoints;
- several parallel planes striped by address, packet, or collective chunk;
- hierarchical: coherent inside a node, software-coherent scale-up across nodes.

Bisection—not sum of port rates—sets all-to-all throughput. For traffic demand $D_{sd}$ and route incidence $R_{sd,l}$, the load on link $l$ is

$$L_l=\sum_{s,d}D_{sd}R_{sd,l}.$$

The fabric is nonblocking for a claimed traffic set only when every legal simultaneous permutation can be routed without oversubscribing an internal cut. “Every endpoint has 1 TB/s of ports” does not prove 1 TB/s between every pair simultaneously.

Optional collective offload can combine contributions in switches. A reduction context stores group/collective ID, generation, datatype/op, chunk offset, contributor bitmap/count, partial accumulator, output tree, timeout, and error. The switch cannot mix generation `k+1` with late packets from `k`; reset/reroute must abort or reconstruct the exact contributor set.

### 7.7 Software/hardware boundary

Hardware supplies:

- link discovery, routes, partitions, protection, remote read/write/atomic, completion/error;
- memory ordering and cache-maintenance primitives;
- peer DMA and optionally switch collective operations;
- counters for topology and failure.

System software supplies:

- remote-memory allocation/import/export and lifetime;
- topology discovery and process isolation;
- cache ownership transitions when the fabric is not fully snoop coherent;
- choice among direct peer access, staged copy, collective library, or RDMA;
- path/plane-aware scheduling and failover;
- kernel/stream/event dependencies around remote operations.

A CUDA/HIP/NCCL-style collective call is not a wire operation. The library chooses ring/tree/switch offload, divides the tensor into chunks, assigns channels/planes, launches copy/reduce kernels or engines, and converts device completion into stream semantics. The hardware must expose enough independent queues and ordering domains for communication to overlap compute without one global fence.

### 7.8 Inter-chip design checklist

- Which semantic class terminates at each boundary: coherence, CXL, peer memory, or message/RDMA?
- What is the destination ordering/atomic serialization point?
- Are cached peer copies maintained by hardware or software?
- How do virtual/process addresses become protected remote addresses and how are mappings revoked?
- Are ACK, credit, architectural completion, and cache visibility distinguished?
- What outstanding/replay/reorder window is required by $B\times RTT$?
- Which traffic classes/VCs guarantee request/response/control progress?
- What bisection is guaranteed for collectives and all-to-all, not just endpoint injection?
- Can a lost response duplicate a remote atomic or DMA write?
- What happens to dirty data, collective generations, and imported mappings after peer reset/link loss?
- Which firmware/fabric-manager actions are required before the data plane becomes usable?

## 8. Memory pooling and sharing

Pooling raises utilization by assigning memory capacity dynamically among hosts/devices. Architecture questions:

- allocation granularity and address-map updates;
- fabric manager availability and failover;
- isolation/encryption/key ownership;
- bandwidth oversubscription and QoS;
- poison containment and error attribution;
- coherent versus exclusive ownership;
- migration/quiescence during reallocation;
- topology-aware NUMA placement.

A pooled capacity number is useless without bisection bandwidth and contention policy. Ten hosts cannot each receive peak device bandwidth simultaneously through one oversubscribed switch.

## 9. Clock, reset, power, and discovery

Each chiplet may have independent clocks/voltages/power states. Links need:

- clock-domain crossing and elastic buffering;
- training and lane repair after reset/power-up;
- ordered power-state entry/exit;
- retention or re-discovery of routing/configuration;
- timeout behavior when a peer disappears;
- firmware ownership and version compatibility;
- telemetry for link errors and margins.

Reset is a distributed protocol: stop injection, drain/cancel transactions, resolve dirty coherence state, reset/train link, rediscover capabilities, re-enable routing. Partial reset should not force a full package reset unless the architecture chooses that availability trade.

## 10. Security and trust

Multi-vendor or separately managed chiplets enlarge the trust boundary. Protect:

- identity/authentication and lifecycle state;
- configuration and debug access;
- memory/request address permissions;
- protocol conformance and malformed flits;
- denial of service through credits/priority;
- replay/injection on links;
- data confidentiality/integrity where threat model requires;
- side channels in shared caches/fabrics.

Adapters should validate protocol fields before allocating scarce downstream resources. Rate-limit faulting peers and contain errors to a declared domain.

## 11. Physical/package co-design

Logical topology is constrained by bumps and package routing. A full crossbar among many chiplets may be unroutable; ring/mesh/package switches trade hops against wires. PHY placement fixes die edges and competes with memory interfaces and power delivery.

Thermal gradients affect link timing and stacked memory. Power delivery must handle simultaneous switching on wide die-to-die interfaces. Package escape, microbump pitch, interposer reticle/stitching, bridges, and organic substrate choices change bandwidth density and cost.

Feed package estimates back into architecture before freezing chiplet shapes and link counts.

### 11.1 2.5D versus 3D integration: the bandwidth-density / thermal taxonomy

**Why the geometry is architectural.** Section 1 partitioned the design into chiplets and §11 warned that the package constrains architecture; the *join geometry* is where that constraint bites, because it sets the achievable inter-die **bandwidth density** and the **thermal/power-delivery** envelope, which together decide which partition (§1–§2) is even viable. The architect must therefore choose between two families before assigning traffic to a cut edge.

**2.5D — lateral, side-by-side.** Dies sit next to each other on a shared carrier that supplies dense lateral wiring: a **silicon interposer** (fine wires plus through-silicon vias, TSVs, down to the package; reticle-area-limited), a cheaper and coarser **organic or redistribution-layer (RDL) interposer**, or a localized **silicon bridge** (e.g. an embedded multi-die interconnect bridge, EMIB) buried only under the die-to-die gap. Links are lateral; micro-bump pitch is tens of µm; each die keeps its own back side facing the lid/heat sink.

**3D — vertical, stacked.** Dies are stacked and joined by TSVs with micro-bumps, or by **hybrid bonding** (direct copper-to-copper, no solder). Vertical contact density is far higher and the vertical wire is ~µm rather than ~mm, so bandwidth per area is enormous and energy/bit is low — but a die buried in the stack must reject heat *through* its neighbors, and current for upper dies must climb through TSVs.

**Derivation — bandwidth density versus thermal.** Contact density is $\rho = 1/p^2$ for pitch $p$. A 2.5D micro-bump at $p=45\,\mu\text{m}$ gives $\rho\approx(1000/45)^2\approx 4.9\times10^2/\text{mm}^2$; hybrid bonding at $p=9\,\mu\text{m}$ gives $\rho\approx(1000/9)^2\approx 1.2\times10^4/\text{mm}^2$ — about **25× denser**. At 2 Gb/s per contact that is ~124 GB/s/mm² for 2.5D versus ~3.1 TB/s/mm² for 3D, plus roughly an order-of-magnitude lower energy/bit from the shorter wire. The thermal counter-pressure is equally physical: stacking **sums power through one footprint**, and junction rise is $\Delta T = P\,\theta_{JA}$. Two dies dissipating $q$ each present $\sim 2q$ through the same sink area while the escape path is unchanged and the buried die conducts through the stack. *Worked number:* a logic die near its air-cooled limit at ~100 W/cm², stacked with a second like it, presents ~200 W/cm² through one footprint — beyond a typical ~50–100 W/cm² ceiling. **So 3D is reserved for a low-power die over a hot one** — memory-on-logic or cache-on-core (stacked last-level SRAM, e.g. 3D stacked cache) — not two maximum-power compute dies; and power delivery must push upper-die current through TSVs whose IR drop and keep-out compete with signal routing.

**Trade-off / when the simpler option wins.** 2.5D gives moderate-to-high bandwidth density (HBM-on-interposer already reaches ~TB/s aggregate) with each die independently cooled, on a mature, lower-cost flow and a larger area budget (bounded by interposer reticle/stitching). 3D wins *only* where bandwidth density and energy/bit dominate **and** the thermal stack is favorable (a cool memory/cache die over hot logic). When both dies are high-power compute, or lateral links already meet the bandwidth need, or cost/yield/test dominate (stacking multiplies known-good-die yields, §2), 2.5D is the right call. The physical fabrication detail — bonding, TSV formation, underfill, warpage, and assembly test — is deferred to [IC Packaging](../../../07_Manufacturing_and_Bringup/02_IC_Packaging.md).

## 12. Evaluation checklist and counters

Evaluate:

- boundary traffic matrix, burst/fanout, and locality by workload;
- effective bandwidth and tail latency by packet class;
- adapter/credit/reorder occupancy;
- flit overhead and small-message efficiency;
- retry, lane repair, degraded-width performance;
- remote coherence/home transactions and directory storage;
- power/energy per transferred byte including adapters;
- package routing/yield/cost scenarios;
- reset/recovery time and fault containment;
- memory-tier placement/migration benefit.

Simulate protocol and traffic jointly. A link-level bandwidth test cannot reveal coherence serialization or home-node hot spots.

## 13. Estimates and design rules

- Partition at boundaries with low latency-critical traffic and high reuse/technology value.
- Chiplet economics combine die yield, package yield, adapter overhead, test, and reuse—not die yield alone.
- Effective link bandwidth multiplies lane rate by encoding/flit/protocol/retry efficiency.
- Credit and retry storage follow bandwidth × round-trip latency.
- Coherence across a resettable/fallible boundary needs explicit dirty-state and transaction recovery.
- CXL memory is a NUMA/fabric tier with management, RAS, security, and contention semantics.
- CXL multiplexes three sub-protocols on one link — .io (PCIe enumerate/config/DMA), .cache (device caches host memory), .mem (host reads device memory) — with the coherent classes on a slim flit for higher small-message efficiency (§7.1).
- A Type-2 device's per-page bias bit is an off-die Exclusive state: device bias skips host snoops on locally-owned pages and repays its flush/barrier flip after $N>L_{flip}/\Delta$ local accesses (§7.2).
- 3D (hybrid bonding, ~µm pitch) offers ~25× the bandwidth density and ~10× lower energy/bit of 2.5D micro-bumps, but is thermally limited to a cool-die-over-hot-die stack (§11.1).

## 14. Worked problems

### Problem 1 — effective link bandwidth

Sixteen lanes each provide 32 Gb/s raw. Combined encoding/flit/protocol efficiency is 82%:

$$
BW=16\times32/8\times0.82=52.48\ \text{GB/s}
$$

for the modeled direction. Compare that ceiling with useful bytes delivered over the same interval in a link trace. If small messages underperform, check the payload-size distribution and time waiting for credits before adding lanes.

### Problem 2 — credit window

A 50 GB/s link has 80 ns credit round trip:

$$
C\ge50\times10^9\times80\times10^{-9}=4000\ \text{B}.
$$

At 256 bytes per payload, that requires at least 16 payload slots. Replay a mix of reads and writes and check for idle link cycles while one traffic class has exhausted its allocation. Redistribute credits only if the response path retains enough capacity to make progress.

### Problem 3 — hierarchical directory

An eight-chiplet system with eight cores per chiplet can replace 64 global sharer bits with eight chiplet bits. Each participating chiplet tracks its local sharers. Count the additional local probes in a shared-line trace and compare their latency with the global SRAM area saved.

## Design check

Ignoring other stalls and encoding costs, payload efficiency is 64/80. The upper bound is 51.2 GB/s in that direction.

**Read next** · package implementation, signal/power integrity, thermal design, and system software. This page owns partitioning and link/protocol architecture.

### Abbreviations

| Term | Meaning |
|---|---|
| ACE | AXI Coherency Extensions |
| CHI | Coherent Hub Interface |
| CPU | central processing unit |
| D2D | die-to-die |
| D2H | device-to-host |
| DMA | direct memory access |
| DRAM | dynamic random-access memory |
| EMIB | embedded multi-die interconnect bridge |
| GB | gigabyte |
| GPU | graphics processing unit |
| H2D | host-to-device |
| HBM | high-bandwidth memory |
| I/O | input/output |
| KiB | kibibyte |
| NUMA | non-uniform memory access |
| PCIe | Peripheral Component Interconnect Express |
| PHY | physical-layer interface |
| QoS | quality of service |
| RAS | reliability, availability, and serviceability |
| RDL | redistribution layer |
| SRAM | static random-access memory |
| TLP | transaction-layer packet |
| TSV | through-silicon via |
| UCIe | Universal Chiplet Interconnect Express |
| VC | virtual channel |

## Cross-references

- **Protocols and coherence:** [ACE and CHI](../../01_CPU_Architecture/06_Coherence_and_Consistency/03_ACE_and_CHI.md), [Cache Coherence](../../01_CPU_Architecture/06_Coherence_and_Consistency/01_Cache_Coherence.md).
- **Transport/package:** [Network-on-Chip Architecture](../04_On_Chip_Networks/01_Network_on_Chip.md), [Routing, Flow Control, and Deadlock](../04_On_Chip_Networks/02_Routing_Flow_Control_and_Deadlock.md), [IC Packaging](../../../07_Manufacturing_and_Bringup/02_IC_Packaging.md).
- **Memory/system:** [HBM and Advanced Memory Systems](../../02_GPU_Architecture/02_Memory_System/02_HBM_and_Advanced_Memory_Systems.md), [Full-Chip Modeling](../01_System_Modeling/01_Full_Chip_Modeling.md).
- **CXL bias and confidential links (§7.1–§7.2, §11.1):** [Cache Coherence](../../01_CPU_Architecture/06_Coherence_and_Consistency/01_Cache_Coherence.md) (the Exclusive state that device bias mirrors), [AHB, AXI, and APB](../03_Transaction_Protocols/01_AHB_AXI_APB.md) (§12 root of trust and memory/link encryption reused at §10), [IC Packaging](../../../07_Manufacturing_and_Bringup/02_IC_Packaging.md) (2.5D/3D fabrication behind §11.1).

## References

1. UCIe Consortium, [UCIe Specifications](https://www.uciexpress.org/specifications).
2. Compute Express Link Consortium, [CXL Specification 4.0](https://computeexpresslink.org/).
3. R. St. Amant et al., “Die-to-Die Interconnects and Chiplet-Based Systems,” IEEE Micro.
4. Arm, [Chiplet System Architecture overview](https://developer.arm.com/community/arm-community-blogs/b/architectures-and-processors-blog/posts/arm-a-profile-architecture-developments-2024).
5. UALink Consortium, [UALink Specifications](https://ualinkconsortium.org/specification/) — accelerator remote reads/writes/atomics, software coherence, switch/link, chiplet, and management profiles.
6. PCI-SIG, [PCI Express Base Specification Revision 7.0](https://pcisig.com/PCIExpress/Spec/Base/_7.0).
7. [IC Packaging](../../../07_Manufacturing_and_Bringup/02_IC_Packaging.md) and its primary references.

---

**Navigation:** [System Fabrics index](00_Index.md) · [Interconnect index](../00_Index.md)

---

← [Service guarantees and device coherence](01_QoS_Ordering_and_IO_Coherence.md) · [All chapters](../../../reference/Contents.md) · [High-speed links and peripheral buses](03_High_Speed_IO_and_Peripheral_Protocols.md) →
