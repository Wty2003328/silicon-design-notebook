# Dynamic Random-Access Memory (DRAM) Simulators — Timing, Scheduling, and Power

[Home](../../../README.md) · [All chapters](../../../reference/Contents.md) · [SoC and chiplets section](00_Index.md) · [Glossary](../../../reference/Glossary.md)

**What does replaying a fixed DRAM request trace miss?**

A DRAM simulator applies memory command timing rules to queued requests, tracks banks and open rows, and estimates latency or bandwidth. Some tools also estimate power. A fixed trace can evaluate controller policies, but it cannot reproduce feedback in which a slower memory fills CPU queues and changes the future request stream.

> **Prerequisites** · [SoC/chiplet simulation methodology](../00_Design_Methodology/03_SoC_Chiplet_Simulation_Methodology_and_Evidence.md) (trace and execution boundaries in §3, discrete events in §3.1), [Memory](../00_Design_Methodology/02_SoC_Chiplet_PPA_and_Physical_Implementation.md) (the 1T1C cell, sense amp, and refresh *physics* these tools abstract), [DDR Controller](../02_Shared_Memory/01_DDR_Controller.md) (Joint Electron Device Engineering Council (JEDEC) timing, row-buffer policies, first-ready, first-come, first-served (FR-FCFS), and bandwidth math).

---

## 0. The design problem

For most modern workloads the memory system, not the core, sets performance — so the credibility of a whole study often rests on one component: the DRAM model. A fixed-latency memory ("every access costs 100 ns") has *no queue*, so it cannot show bandwidth saturation and is optimistic by construction ([SoC/chiplet simulation methodology](../00_Design_Methodology/03_SoC_Chiplet_Simulation_Methodology_and_Evidence.md)). A cycle-level DRAM simulator exists to compute the one thing that model cannot: **achieved bandwidth and access latency as *outputs* of contention** for banks, buses, and the row buffer, under real JEDEC timing and a real scheduler.

**Why a constant cannot work — the error is unbounded, not merely large.** Make the flat model's failure quantitative. The device latency of one read is already a random variable set by state: $t_{CL}$ on a row hit, $t_{RCD}+t_{CL}$ on an empty bank, $t_{RP}+t_{RCD}+t_{CL}$ on a conflict (§4) — a **3× spread** ($14$ vs $42$ ns at DDR5 timings) *before any request queues*. Contention then multiplies that by the queueing factor $1/(1-\rho)$ (§8): at offered load $\rho$ the mean access obeys $\bar L \approx \bar L_{\text{svc}}/(1-\rho)$, which **diverges as $\rho\to1$**. A flat model commits to a single constant $L_0$, so its signed per-request error $L(\text{state},\rho)-L_0$ ranges over $[\,t_{CL}-L_0,\ \infty)$ — no finite $L_0$ bounds it. Concretely, calibrate $L_0$ to the *unloaded* mean $\approx 28$ ns and drive the channel to $\rho=0.85$: the true mean is $28/(1-0.85)=187$ ns, so the flat model under-reports latency by $187/28\approx 6.7\times$, and the gap grows without limit as the workload leans harder on the channel. This is why a flat model's error cannot honestly be quoted as a single "±X %": it is a *function of load* — smallest exactly where memory is idle and does not matter, largest exactly at the saturation where the study is decided. Everything below is the machinery that replaces $L_0$ with the state- and load-dependent $L$ it throws away.

This page is not a second copy of the [DDR Controller](../02_Shared_Memory/01_DDR_Controller.md) page. That page derives the timing parameters and explains the *hardware* controller; this page explains how four simulators — **Ramulator (1.0/2.0), DRAMSim3, DRAMPower, and USIMM** — turn those same constraints into an *executable state machine* whose statistics you can trust to a known error bar. The division of labor: [Memory](../00_Design_Methodology/02_SoC_Chiplet_PPA_and_Physical_Implementation.md) = device physics, [DDR Controller](../02_Shared_Memory/01_DDR_Controller.md) = the real controller, *this page* = the model of both.

### System view — an address becomes a legal command schedule

The simulator does not assign one fixed latency to a request. It maps the address, queues it, chooses among ready commands, checks every JEDEC timing guard, mutates bank/rank/channel state, and only then records completion and energy.

```mermaid
flowchart TD
    R["Core / trace requests"] --> A["Address mapping<br/>ch / rank / bank / row / col"]
    A --> Q["Read + write queues"]
    Q --> F["FR-FCFS / policy"]
    F --> G["JEDEC timing guards"]
    G --> B["Bank / row-buffer FSMs"]
    B --> C["Command + data buses"]
    C --> X["Latency / bandwidth stats"]
    B --> P["State residency + commands"]
    P --> E["DRAMPower / energy"]
    B -->|completion| Q
```

---

## 1. What a DRAM simulator models — and what it deliberately doesn't

A cycle-level DRAM simulator is a **discrete-event, cycle-approximate** timing model ([SoC/chiplet simulation methodology](../00_Design_Methodology/03_SoC_Chiplet_Simulation_Methodology_and_Evidence.md)). It does **not** simulate charge sharing, sense-amp settling, or bit-line voltages ([SoC/chiplet DRAM physical implementation](../00_Design_Methodology/02_SoC_Chiplet_PPA_and_Physical_Implementation.md#3-dram-1t1c-sensing-and-refresh)) — those are collapsed into *timing constants* (a `tRCD` of 14 ns already contains all the analog physics). What it *does* model, cycle by cycle, is:

1. the **hierarchy** channel → rank → bank-group → bank → row → column, each level a small finite-state machine;
2. the **JEDEC timing constraints** as guards that decide when the next command on each FSM is legal;
3. the **row buffer** (open/closed-page) as a per-bank one-entry cache with destructive read;
4. the **address mapping** physical-address → (channel, rank, bank, row, col);
5. the **request scheduler** (FR-FCFS and kin) that picks, each cycle, which ready command to issue.

The output is not "the latency" — it is a *distribution* of per-request latencies and an achieved bandwidth, both emergent from how those five machines interact under the offered load.

**The per-cycle work is a constraint-satisfaction problem — derive its form.** Collapse the five machines into what the engine evaluates each cycle. A candidate command $C$ (say `RD` to bank $b$) carries one precondition per JEDEC constraint that names it as the *following* command; each is a scalar deadline $\text{next\_allowed}[\text{node}][C]$ that some earlier command wrote (§2–§3). $C$ is **issuable at cycle $t$ iff its FSM state permits it and $t$ has passed every deadline**, so the earliest legal issue time is a single maximum,

$$t_{\text{issue}}(C)=\max\!\Big(t_{\text{state-ready}},\ \max_{k=1}^{K_C}\ \text{next\_allowed}_k[C]\Big),$$

where $K_C$ = number of timing guards constraining $C$, drawn from the ~15 JEDEC parameters $\{t_{RCD},t_{RP},t_{RAS},t_{RC},t_{RRD},t_{FAW},t_{WTR},t_{RTW},t_{WR},t_{CCD\_L},t_{CCD\_S},t_{CL},t_{CWL},t_{RFC},t_{REFI}\}$. Issuing $C$ then **writes those deadlines forward** for every command it constrains (an `ACT` sets $\text{next\_allowed}[b][\text{RD}]{=}t{+}t_{RCD}$, $[b][\text{ACT}]{=}t{+}t_{RC}$, and advances the rank's rolling $t_{FAW}$ window). The whole simulator is that one *max-then-write-forward* rule iterated over the command stream — the [DDR_Controller §1](../02_Shared_Memory/01_DDR_Controller.md) "constraint-satisfaction scheduler over a timed automaton" made executable. **The flat model is the degenerate $K_C=1$ with a constant deadline $t+L_0$**: it discards the $\max$, and with it every interaction the max encodes (a conflict blocked on $t_{RP}$ *and* the command bus *and* $t_{FAW}$ at once). The cost of a memory model is exactly the information in that $\max$.

**A DRAM simulator is, at bottom, a structural realization of a queueing system whose service rate is degraded by row misses, refresh, and bus turnarounds** — §8 makes that precise.

---

## 2. The bank/rank/channel hierarchy as nested state machines

Every simulator here represents the DRAM as a tree of FSMs. Ramulator makes this explicit and general: the device is a **lookup-table-based finite-state machine** where each node (rank, bank-group, bank, row) has a *state* (`Closed`, `Opened`, `Refreshing`, `PowerDown`, …) and, crucially, a **per-node table of "next-earliest-cycle" timestamps**, one entry per command type. DRAMSim3 uses a "generic parameterized DRAM bank model which takes DRAM timing and organization inputs" and instantiates the same tree per protocol.

A single bank *is* one such FSM — the "Bank / row-buffer FSMs" box of the §0 system view, opened up. Its states, the command that drives each transition, and the JEDEC guard (§3) that decides when the transition becomes *legal*:

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Closed
    Closed: Closed<br/>ACT after tRP
    Opened: Opened<br/>PRE after tRAS
    Closed --> Opened : ACT
    Opened --> Opened : RD or WR<br/>tRCD after ACT<br/>then observe tCCD
    Opened --> Closed : PRE
    Closed --> Refreshing : REF<br/>tREFI budget
    Refreshing --> Closed : after tRFC
    Closed --> PowerDown : CKE low
    PowerDown --> Closed : CKE high
```

**Follow a read through one bank.** A row hit takes the `Opened` self-loop. The bank keeps the same row open and the first data returns after $t_{CL}$ from the read command. A **row-empty** access takes the `Closed → Opened →` self-loop path. Activation adds $t_{RCD}$ before the read. A **row conflict** follows the `Opened → Closed → Opened →` self-loop path. Closing the old row and activating the new one add $t_{RP}+t_{RCD}$ when precharge can start immediately. These examples exclude queueing and bus contention. Auto-precharge schedules the close without a separate `PRE` command. The model also tracks time in `PowerDown` for the energy calculation in §9.

The core loop each cycle is a **readiness check**, not a computation of latency:

```
command C on bank B is issuable at cycle t  iff
    state(B) permits C                       # FSM transition legal (e.g. RD needs Opened)
    AND t >= next_allowed[node][C]           # every JEDEC timing guard satisfied
    for every node on the path rank→bankgroup→bank
```

When a command *is* issued, the FSM (a) transitions state and (b) **pushes forward** the `next_allowed` timestamps of every command it constrains — an `ACT` sets `next_allowed[bank][RD] = t + tRCD`, `next_allowed[bank][ACT] = t + tRC`, `next_allowed[rank][ACT_4th_ago] += tFAW`, and so on. This is the same "latency is data, not control flow" idea from [SoC/chiplet simulation methodology](../00_Design_Methodology/03_SoC_Chiplet_Simulation_Methodology_and_Evidence.md): a timing parameter is an *addend* on a scheduled deadline, which is why swapping DDR4→DDR5 is a config change, not a code change. Ramulator 2.0's headline contribution is making that config change *cheap*: DDR4's timing table dropped from **82 lines of C++ to ~32** (a 61% cut) by expressing constraints as string-literal command permutations resolved at compile time with C++20 `consteval`, so there is *no runtime cost* to the extra generality.

**How the FSM turns state into a latency — the timestamp arithmetic.** The three cost cases of §4 are not looked up; they are *computed* as a difference of scheduled timestamps, which is precisely what lets contention lengthen them. Take a `RD` that arrives at cycle $t_a$ and finds bank $b$ holding the *wrong* row (a conflict). The engine resolves the command chain by a recurrence, each step a $\max$ of "as soon as I want it" against "as soon as it is legal":

$$
\begin{aligned}
t_{\text{PRE}} &= \max\!\big(t_a,\ t_{\text{ACT}_{\text{prev}}}+t_{RAS}\big) && (\text{cannot close before the restore deadline})\\
t_{\text{ACT}} &= \max\!\big(t_{\text{PRE}}+t_{RP},\ \text{RRD/FAW guards}\big) && (\text{cannot open before precharge clears})\\
t_{\text{RD}} &= t_{\text{ACT}}+t_{RCD} && (\text{cannot read before the sense latches})\\
t_{\text{data}} &= t_{\text{RD}}+t_{CL} && (\text{column pipeline to the pins})
\end{aligned}
$$

where $t_{\text{ACT}_{\text{prev}}}$ = when the wrong row was opened. The access latency is the emergent $L=t_{\text{data}}-t_a$. When the bank is already restored and idle and nothing contends, every $\max$ takes its first argument and the chain **telescopes** to $L=t_{RP}+t_{RCD}+t_{CL}$ — recovering [DDR_Controller §2.2](../02_Shared_Memory/01_DDR_Controller.md)'s closed form as the *unloaded special case*. The simulator earns its cost in the other case: when the RRD/FAW guard or a busy command bus makes the *second* argument of a $\max$ win, $L$ grows above the closed form by exactly that contention delay — the term no paper model can see. So the 1:2:3 latencies are the floor the sim reproduces on an empty channel; everything it adds on top is contention.

**Bank/rank/channel parallelism = independent FSMs coupled only through the shared buses.** Each bank owns its state and its `next_allowed` table, so $N_b$ banks advance $N_b$ command chains *concurrently* — that is the modeled parallelism. They are not fully independent: every bank on a rank shares **one command bus** (one command per beat, `ACT`s spaced $\ge t_{RRD}$, columns spaced $\ge t_{CCD}$), and every rank on a channel shares **one data bus** (one burst at a time, plus a $t_{WTR}/t_{RTW}$ bubble on a direction change). The engine models exactly this: per-bank state is private, while three shared resources — the command bus, the data bus, and the rank-level $t_{FAW}$ counter — serialize the otherwise-parallel FSMs. This is why bank parallelism *hides* latency but cannot multiply *bandwidth* past the single data bus: overlapping many banks' $t_{RC}$ packs the bus with back-to-back bursts, but the bus still delivers one at a time. *Worked number (the sim reproduces [DDR_Controller §7.2](../02_Shared_Memory/01_DDR_Controller.md)).* One bank streaming conflicts opens a new row every $t_{RC}\approx49$ ns and delivers one $t_{\text{burst}}\approx2.5$ ns burst — bus utilization $\eta_{1\text{bank}}=2.5/49\approx5\%$. To saturate the data bus the scheduler must hold $\lceil t_{RC}/t_{\text{burst}}\rceil=\lceil49/2.5\rceil=20$ conflict chains in flight (Little's law $L=\lambda W$: service window $W=t_{RC}$, demand $\lambda=1/t_{\text{burst}}$, one chain per bank). More banks can help, but activation and command timing still constrain the available parallelism.

---

## 3. JEDEC timing constraints as the transition guards

The timing parameters are the guards in §2. The [DDR_Controller §3](../02_Shared_Memory/01_DDR_Controller.md) page *derives* them from the device; here they are simply the numbers the FSM enforces. The load-bearing set (define at first use):

$$t_{RC} = t_{RAS} + t_{RP}$$

where $t_{RCD}$ = ACT→RD/WR (row-to-column) delay; $t_{RP}$ = PRE→ACT (row precharge) delay; $t_{RAS}$ = ACT→PRE minimum (row-active time, the sense amp must fully restore the destroyed row); $t_{RC}$ = ACT→ACT on the *same* bank (row cycle); $t_{RRD}$ = ACT→ACT on *different* banks; $t_{FAW}$ = four-activate window (no more than 4 ACTs to a rank in any rolling $t_{FAW}$, a current-draw limit); $t_{WTR}$ = internal write-to-read turnaround; $t_{WR}$ = write recovery; $t_{RFC}$ = refresh cycle time (the rank is *unavailable* during it); $t_{REFI}$ = average refresh interval (7.8 µs, halved to 3.9 µs above 85 °C).

The simulator enforces each as `next_allowed[node][following] = t_issue + t_param`. Two are structurally interesting because they are **not** a single pairwise deadline:

- **$t_{FAW}$ is a rolling window.** The model keeps a queue of the last four `ACT` timestamps on each rank and blocks a fifth until the oldest is more than $t_{FAW}$ in the past. This is what caps activate-heavy (row-thrashing) streams — you can open banks no faster than $4/t_{FAW}$ regardless of how idle the data bus is.
- **Refresh is a periodic blackout.** Every $t_{REFI}$ the refresh manager injects a `REF`; the rank's banks are all busy for $t_{RFC}$ (which grows with density — hundreds of ns at 16 Gb). Averaged, refresh steals $t_{RFC}/t_{REFI}$ of every rank's time (~3–9%); the simulator models the *bursty* reality, not the average, so it captures the latency spikes of requests that arrive mid-refresh.

**The $t_{FAW}$ window as a bandwidth rate-limiter — derive the cap.** Two guards bound the activate rate and the engine enforces the tighter. Pairwise $t_{RRD}$ spaces consecutive `ACT`s → at most $1/t_{RRD}$ opens/s; the rolling $t_{FAW}$ caps four opens per window → at most $4/t_{FAW}$. The realized ceiling is $\min(1/t_{RRD},\,4/t_{FAW})$. At DDR4-3200 ($t_{RRD\_S}\approx2.5$ ns, $t_{FAW}\approx30$ ns): $1/t_{RRD}=400$ M/s versus $4/t_{FAW}=133$ M/s, so **$t_{FAW}$ binds**, forcing an *average* `ACT` spacing of $30/4=7.5$ ns — $3\times$ wider than $t_{RRD}$ alone would permit. Turn opens into bandwidth: a conflict stream draws one fresh row (hence one BL8 $=64$ B) per `ACT`, so activate-bound traffic is capped at $133\times10^6\ \text{ACT/s}\times64\ \text{B}\approx8.5$ GB/s — **only 33% of the 25.6 GB/s data-bus peak, and independent of how fast that bus runs.** This is "$t_{FAW}$ protects the power grid" ([DDR_Controller §3](../02_Shared_Memory/01_DDR_Controller.md)) rendered in GB/s: the engine keeps a 4-deep queue of `ACT` timestamps per rank and blocks the fifth until the oldest $+\,t_{FAW}$, throttling a row-thrashing kernel to this rate *even with the data bus idle* — a ceiling only a model that carries the rolling window can report.

**The readiness time of a command is the `max` over all its guards** — the whole subtlety of DRAM performance is that these constraints overlap across banks, so the binding one shifts with the access pattern. That `max` is exactly what a fixed-latency model throws away.

---

## 4. Row-buffer management — open vs closed page

A DRAM read is *destructive*: `ACT` copies a whole row (typically 1–2 KB) into the bank's sense-amp latches — the **row buffer** — and every `RD`/`WR` then hits that buffer. The simulator tracks one open-row register per bank and classifies each incoming request ([DDR_Controller §4](../02_Shared_Memory/01_DDR_Controller.md) derives the hit-rate math; don't re-derive it):

| Case | Condition | Commands needed | Latency (read) |
|---|---|---|---|
| **Row hit** | request's row already open | `RD` | $t_{CL}$ |
| **Row empty** | bank precharged (closed) | `ACT`, `RD` | $t_{RCD}+t_{CL}$ |
| **Row conflict** | *different* row open | `PRE`, `ACT`, `RD` | $t_{RP}+t_{RCD}+t_{CL}$ |

where $t_{CL}$ (a.k.a. $t_{CAS}$) = column-access (CAS) latency. A conflict costs roughly **3×** an empty and much more than a hit — so the *page policy* the simulator models is first-order for both latency and energy:

- **Open-page**: leave the row open after an access, betting on spatial locality (next access hits). Great for streaming/row-local patterns; a *conflict* on a mispredicted stream is the worst case.
- **Closed-page (auto-precharge)**: issue `RD`/`WR` with the auto-precharge bit so the bank closes immediately. Every access pays $t_{RCD}$ but never a $t_{RP}$ conflict — better for random, low-locality access (server, GPU-scatter).
- **Adaptive / open-adaptive**: keep the row open only while a hit is queued, else precharge — the policy most real controllers and both Ramulator and DRAMSim3 can model.

The page policy is a config knob; the simulator's job is to *measure* its effect (row-buffer hit rate → effective service rate, §8), not to assume it.

---

## 5. Address mapping — physical → (channel, rank, bank, row, col)

Before any of §2–4 runs, the physical address must be sliced into coordinates. This mapping is a **first-order performance knob**, not bookkeeping: it trades **bank/channel parallelism** against **row-buffer locality**. Put the channel and bank bits *low* (just above the cache-line offset) and consecutive cache lines spray across channels/banks — maximal parallelism, low row-hit rate. Put them *high* and long runs stay in one row — maximal locality, but a hot bank serializes.

Both simulators make the mapping fully programmable. DRAMSim3 exposes "a location mapping function which allows users to input any arbitrary address-bit remapping"; Ramulator implements the address mapper as a swappable component. A representative open-page mapping, low→high bit:

```
[ column | channel | bank | bank_group | rank | row ]
```

Real controllers and these models also **XOR-hash** bank bits with row bits (`bank ^= row_bits`) to break pathological strides that would otherwise hammer one bank — the same permutation-diffusion trick GPUs use on L2 slices and NoCs use on home nodes ([Network on Chip](../04_On_Chip_Networks/01_Network_on_Chip.md)). Because the mapping is swappable, the simulator is the tool you use to *choose* it for a workload — a canonical DRAM-simulator study.

---

## 6. The request scheduler — FR-FCFS and its variants

At each issue opportunity the controller model selects among pending requests subject to timing constraints. One baseline is **FR-FCFS — First-Ready, First-Come-First-Served** ([DDR Controller §5](../02_Shared_Memory/01_DDR_Controller.md)). The following rules describe the policy used here.

1. **First-Ready**: among commands whose timing guards (§3) are satisfied *and* whose row is already open (a row hit), pick one — i.e. **prefer row hits**.
2. **FCFS** breaks ties by age (oldest request first).

FR-FCFS can advance a younger row hit ahead of an older row conflict when the hit is ready. Compare the same trace under arrival-order scheduling and FR-FCFS. A higher row-hit rate can raise bandwidth while increasing the worst wait for a competing stream. Report both effects.

**Why bandwidth is an *output*, not a dial — the realized-hit-rate derivation.** The scheduler never "sets" bandwidth; it sets the *realized* row-hit rate $h$, and $h$ fixes the effective service rate (§8). The mechanism: at any instant a bank holds one open row, and its queued requests split into would-be *hits* (same row) and *misses* (other rows). Serve a miss first and the `PRE` it forces **demotes every queued hit to a conflict** — which is exactly what arrival-order FCFS does, realizing far less locality than the stream actually contains. FR-FCFS drains all ready hits before closing the row, converting the queue's *available* locality into *realized* hits and driving $h$ toward the window's intrinsic locality. Since per-bank throughput is $1/\bar L(h)$ with $\bar L(h)=h\,t_{CL}+(1-h)(t_{RP}+t_{RCD}+t_{CL})$ linear in $h$ ([DDR_Controller §5](../02_Shared_Memory/01_DDR_Controller.md)), each point of realized $h$ is worth $t_{RP}+t_{RCD}\approx28$ ns of service — so the *same address trace* delivers different bandwidth under different schedulers, and reporting which is the simulator's whole job. That is the operational content of "achieved bandwidth is measured, not assumed": it equals $1/\bar L(h_{\text{realized}})$, and $h_{\text{realized}}$ is a property of the *ordering*, produced by running §6 over the trace — never supplied by the modeler.

Layered on top, the models also handle:

- **Read/write batching** — writes are drained in bursts because each read↔write turnaround costs bus idle ($t_{WTR}$, $t_{RTW}$); the model batches to amortize it, at the cost of latency for reads stuck behind a write drain.
- **Refresh interleave** — postpone/pull-in `REF` within the JEDEC slack window ([DDR_Controller §6](../02_Shared_Memory/01_DDR_Controller.md)) to avoid blocking a hot burst.

Ramulator 2.0 makes the scheduler (and refresh manager, and RowHammer mitigations) a **plugin** on a fixed controller: each plugin gets an `update(cmd, addr)` callback per issued command, so PARA, Graphene, Hydra, TWiCe, and friends "plug into the same baseline controller without changing its code." This is why Ramulator is the vehicle of choice for *new-mechanism* research. USIMM (§10) took the extreme version: contestants wrote **only** a `schedule()` function and the framework guaranteed timing correctness — the cleanest possible statement of "the scheduler is a policy over a fixed timing model."

---

## 7. Driving the model — trace-driven or coupled to a core

A timing model needs a request stream. There are two ways to feed a DRAM simulator, and for DRAM the *addresses and their arrival times* are the faithful stimulus, so trace-driven is sound here in a way it is **not** for a core ([SoC/chiplet simulation methodology](../00_Design_Methodology/03_SoC_Chiplet_Simulation_Methodology_and_Evidence.md)):

- **Trace-driven (standalone).** A trace of `(cycle, read/write, physical address)` — usually already filtered through the last-level cache — is replayed into the controller. It is fast and repeatable for comparing memory policies under a fixed offered stream, but it does not by itself reproduce core throttling when memory timing changes. This is USIMM's primary stimulus style and every standalone tool supports it.
- **CPU-coupled (execution-driven).** The DRAM model is a *backend* to a core simulator, and the loop closes: a load's latency stalls the core, which changes *when* the next request arrives, which changes contention. **This feedback is why memory latency and core IPC cannot be studied independently under load.** Ramulator plugs into gem5 and ships a simple built-in out-of-order core (a small [ROB](../../01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md) model) to generate realistic timing without a full CPU sim; DRAMSim3 integrates as the memory backend for **gem5, SST, and zSim**; both are the DRAM tier behind the [gem5](../../01_CPU_Architecture/08_Simulation/01_gem5.md) memory system.

### 7.1 Where a real DRAM request trace comes from

The full path begins much earlier than the DRAM tool:

~~~text
compiled load/store instruction
  -> dynamic effective virtual address
  -> TLB/page-table translation
  -> physical address
  -> L1 access
  -> private/shared lower-cache access
  -> LLC miss, writeback, prefetch, or coherence request
  -> memory-controller request trace
~~~

A trace captured before the cache hierarchy contains far more requests than DRAM will see. Feeding every CPU load/store directly into Ramulator invents traffic, loses writeback/coherence behavior, and can overstate bandwidth demand by orders of magnitude. A standalone DRAM trace should normally contain requests at the memory-controller boundary: physical block address, read/write type, source/core identity if needed, and an arrival cycle or inter-arrival gap.

Virtual addresses are insufficient unless the trace player reproduces address translation, because DRAM channel/bank/row mapping uses physical bits. Likewise, a read trace alone misses dirty evictions and write-drain phases; a demand-only trace misses prefetch traffic. Record the producer, trace point, cache configuration, address mapping, time unit, line/request size, and whether requests already include coherence and DMA agents.

### 7.2 What standalone replay does each cycle

At trace time $a_i$, the frontend offers request $i$ to the controller. If the finite request queue cannot accept it, the driver must define whether it retries and stalls later arrivals, buffers outside the modeled controller, or drops the request; dropping is almost never correct. Once accepted:

1. address mapping splits the physical address into channel/rank/bank-group/bank/row/column;
2. the request enters a read or write queue;
3. the scheduler searches for a request whose next command is legal now;
4. issuing the command changes bank/row state and future timing guards;
5. read/write data-bus events and completion callbacks are scheduled;
6. completion time $d_i$ is recorded and the queue entry is freed.

The raw outputs are accepted/completed requests, queue occupancy over time, command counts, row hits/conflicts, bank/channel utilization, and each $d_i-a_i$. Bandwidth and latency in §8 are reductions of those primitives.

### 7.3 The exact trace-driven validity boundary

A committed address sequence is often stable for a single-thread deterministic program, so trace replay is excellent for comparing DRAM standards, address mappings, schedulers, refresh, or RowHammer policies under the **same offered request stream**. But arrival timestamps are not automatically faithful after memory timing changes: a slower memory fills core/cache queues, which delays future misses. A fixed trace cannot reproduce that closed-loop throttling.

Therefore:

- use standalone traces for memory-service behavior and controlled offered-load comparisons;
- use a dependency-aware/core wrapper for approximate system slowdown;
- couple to a CPU/GPU/NPU model when the claim is application execution time, IPC, synchronization, or queue-feedback behavior.

The rule is narrower than “DRAM never changes the instruction path”: the address *order* may remain valid while injection *time* does not. State which one the experiment assumes fixed.

### 7.4 One replay, end to end: trace line → command events → final metrics

A concrete two-request replay shows where every reported number comes from. Assume a 1 GHz command clock, an accept-before-schedule frontend, $t_{RCD}=14$ cycles, $t_{CL}=14$, $t_{CCD}=4$, and a four-cycle data burst. Address-map function `M` produces:

~~~text
# arrival  op  physical-address  source  bytes
100        R   PA0               CPU0    64    -> M(PA0)=(ch0,r0,bg0,b2,row12,col0)
102        R   PA1               CPU0    64    -> M(PA1)=(ch0,r0,bg0,b2,row12,col8)
~~~

Bank 2 begins closed. The first line is not converted into “latency = 32” at ingestion; it becomes request record `R0={arrival=100, tuple, op, source, bytes, state=queued}`. The engine then creates and consumes events:

```mermaid
%%{init: {"sequence": {"actorMargin": 25, "width": 116, "height": 68, "messageMargin": 30}}}%%
sequenceDiagram
    participant T as trace frontend
    participant Q as Request<br/>queue
    participant S as scheduler +<br/>timing tables
    participant B as Bank and<br/>bus state
    participant M as metric reducer
    T->>Q: t=100 accept R0,<br/>decoded row12
    Q->>S: R0 next<br/>command ACT
    S->>B: t=100 ACT<br/>b2,row12
    Note over S,B: write RD<br/>earliest=114,<br/>ACT/FAW/RAS<br/>deadlines
    T->>Q: t=102 accept R1,<br/>same bank/row
    S->>B: t=114 RD R0,<br/>reserve DQ<br/>[128,132)
    S->>B: t=118 RD R1<br/>after tCCD,<br/>reserve DQ<br/>[132,136)
    B-->>Q: t=132 complete R0
    Q-->>M: R0: arrival100, done132, 64 B
    B-->>Q: t=136 complete R1
    Q-->>M: R1: arrival102, done136, 64 B
```

**From request to events.** At cycle 100 the mapper and finite queue accept `R0`. Because the bank is closed, command preparation selects `ACT`; readiness succeeds, so the event mutates `open_row[b2]=12` and writes future deadlines, notably `next_allowed[b2][RD]=114`. `R1` arrives at 102 and waits against the same state. Cycles 101–113 are not assigned arbitrary idle latency: each readiness check fails with the explicit $t_{RCD}$ guard. At 114 the scheduler issues `RD R0`, records a command event, and reserves DQ cycles 128–131. The next same-group column command is legal at 118, so `RD R1` reserves 132–135. Completion is defined here as the edge after the final beat, producing $d_0=132$ and $d_1=136$. A simulator that defines completion at first beat may emit different absolute latencies; that convention must be declared and used consistently.

**From events to the final report.** The metric reducer never infers activity from peak bandwidth. It reduces the accepted/completed ledger:

$$
L_0=d_0-a_0=32\ \text{cycles},\qquad L_1=d_1-a_1=34\ \text{cycles},\qquad \bar L=33\ \text{cycles}.
$$

The run issued one `ACT` and two `RD` commands, served 128 bytes, realized one initial row miss plus one same-row request, and occupied DQ for eight cycles. If the declared measurement region is `[100,200)` at 1 GHz, achieved bandwidth is

$$
BW=\frac{128\ \text{B}}{100\ \text{cycles}/10^9}=1.28\ \text{GB/s}.
$$

Using only the 36-cycle first-arrival-to-last-completion span would report 3.56 GB/s; neither denominator is universally right, but silently choosing the busy span discards idle demand and inflates application bandwidth. Warm-up and region-of-interest (ROI) boundaries therefore belong to the metric definition. Percentiles are computed from the same $d_i-a_i$ samples, queue delay from acceptance-to-first-command timestamps, and row-hit/command/bus counters from events—not from addresses alone. DRAMPower consumes the ordered command ledger `{ACT@100,RD@114,RD@118}` plus state-residency intervals; it cannot obtain correct activate/background energy from the original two request lines without the command expansion.

**Why the event feature is needed.** A fixed-latency baseline could return both reads 28 ns after arrival, but it would not know that one `ACT` serves both, that $t_{CCD}$ spaces their reads, that their bursts reserve one DQ bus, or which energy commands occurred. The timed bank state, per-command `next_allowed` deadlines, DQ reservation calendar, finite queues, scheduler state, completion event queue, and metric ledger are the minimum control/state that repairs those omissions. Add a competing bank, refresh, or write drain and the same maximum-of-deadlines mechanism extends the schedule rather than changing the metric formulas.

**Replay and cost boundary.** Preserve the input trace hash and trace-point provenance; simulator/code version; complete DRAM organization/timing/address-map and scheduler/refresh configuration; queue sizes and frontend full-queue behavior; clock/unit conversion; initial bank/power state; random seed/tie-breaking; warm-up/ROI/drain rules; and the metric completion convention. A short golden event digest—accepted requests, issued commands with cycle/address tuple, completions—lets another run identify the first divergence before comparing averages. Assert request conservation, no queue overflow/drop, legal state/timing for every command, nonoverlapping DQ reservations, monotonic time, completion after all beats, and exact byte/command counter reductions.

The cost is proportional to simulated time plus the scheduler's search over queued requests; coupled execution also pays the core/cache model and closes injection feedback. Full per-request logs can dwarf the simulation, so retain detailed events for debug windows and stream aggregate counters/histograms elsewhere. Trace replay wins speed and determinism but loses timing feedback when a changed memory delays future requests (§7.3); a final application-runtime claim must move to a coupled model rather than pretending a longer trace fixes that structural loss.

---

## 8. How bandwidth and latency are computed — the queueing intuition

This is the payoff and the part people misread. **Achieved bandwidth is measured, not assumed:**

$$\text{BW}_{\text{achieved}} = \frac{\text{bytes served}}{\text{cycles} / f}, \qquad \bar{L} = \frac{1}{N}\sum_{i=1}^{N} \big(t^{\text{done}}_i - t^{\text{arrive}}_i\big)$$

where $f$ = command-clock frequency, $N$ = requests served, and each request's latency includes **queueing delay + command service**. The simulator gets these by running §2–7; there is no closed form. But the *shape* of the result is pure queueing theory, and it is worth carrying in your head.

Model the channel as a single server. Requests arrive at rate $\lambda$; the channel serves at an **effective** rate $\mu_{\text{eff}}$. Utilization $\rho = \lambda/\mu_{\text{eff}}$, and for an M/M/1-like queue the mean latency is

$$\bar{L} \;\approx\; L_{\text{service}} \cdot \frac{1}{1-\rho},$$

so latency is roughly flat at low load and **runs to the knee as $\rho \to 1$** — exactly the $\sim 1/(1-\rho)$ law derived in [Full-chip modeling](../01_System_Modeling/01_Full_Chip_Modeling.md) §2.2.

**Watch the knee — the flat model's error is a curve, not a constant.** Hold service at the unloaded mean $\bar L_{\text{svc}}\approx 28$ ns (§0) and read $\bar L=\bar L_{\text{svc}}/(1-\rho)$ across offered load; a flat model calibrated to that same idle mean reports 28 ns at *every* load:

| Offered load $\rho$ | Timing model $\bar L = 28/(1-\rho)$ | Flat model | Under-report |
|---|---|---|---|
| 0.30 | 40 ns | 28 ns | 1.4× |
| 0.60 | 70 ns | 28 ns | 2.5× |
| 0.85 | 187 ns | 28 ns | 6.7× |
| 0.95 | 560 ns | 28 ns | 20× |

The two agree while the channel is idle and diverge without bound exactly where a memory-bound study is decided — the §0 error argument, now a curve.

The entire value of a cycle-level DRAM model is that it computes the *true* $\mu_{\text{eff}}$, which is **far below the peak data-bus rate** because every non-ideal event steals service time:

$$\mu_{\text{eff}} \;=\; \mu_{\text{peak}} \cdot \underbrace{(1 - o_{\text{refresh}})}_{t_{RFC}/t_{REFI}} \cdot \underbrace{(1 - o_{\text{turnaround}})}_{\text{rd/wr }t_{WTR}} \cdot \underbrace{g(\text{row-hit rate},\ \text{bank parallelism},\ t_{FAW})}_{\text{ACT/PRE overheads}}$$

Read this as: a row *miss* injects $t_{RCD}$ (or a conflict $t_{RP}+t_{RCD}$) of bank-busy time that no data crosses the bus for; $t_{FAW}$ throttles how fast you can open rows; refresh blacks out the rank; bus turnarounds idle the DQ lines. **So the achieved bandwidth of a random-access stream can be 30–60% of peak while a well-mapped streaming pattern reaches 80–90%** — same hardware, different $\mu_{\text{eff}}$, and *only the simulator tells you which you have.* This is also precisely why the FR-FCFS reordering of §6 matters: by lifting the row-hit rate it raises $\mu_{\text{eff}}$, which pushes the latency knee out to higher offered load — the scheduler literally buys you headroom on the $1/(1-\rho)$ curve.

**Worked number — achieved BW at low vs high row-hit rate (the two ends of the claim above).** Fold $h$ through the loss product on a DDR4-3200 channel (peak $25.6$ GB/s; refresh $\rho_{\text{ref}}=4.5\%$, turnaround $\rho_{\text{turn}}=2\%$, residual bank/FAW loss $\eta_{\text{bank}}=0.97$), using the first-order occupancy proxy $\eta_{\text{row}}(h)=t_{CL}/\bar L(h)$ from [DDR_Controller Problem 1](../02_Shared_Memory/01_DDR_Controller.md) with $t_{CL}=14$ ns and conflict $=42$ ns:

- **Random stream, $h=0.15$:** $\bar L=0.15(14)+0.85(42)=37.8$ ns → $\eta_{\text{row}}=14/37.8=0.37$; $\text{BW}=25.6\times0.37\times0.955\times0.98\times0.97\approx 8.6$ GB/s $=\mathbf{34\%}$ of peak.
- **Streaming, $h=0.95$:** $\bar L=0.95(14)+0.05(42)=15.4$ ns → $\eta_{\text{row}}=14/15.4=0.91$; $\text{BW}=25.6\times0.91\times0.955\times0.98\times0.97\approx 21.2$ GB/s $=\mathbf{83\%}$ of peak.

Same silicon and same peak, **$2.4\times$ the delivered bandwidth** purely from the realized hit rate — precisely the "$\sim$30–60% vs $\sim$80–90%" band, now derived rather than asserted. And the scheduler *moves* $h$: an FR-FCFS reordering that lifts a stream from $h=0.2$ to $0.6$ wins $\bar L(0.2)/\bar L(0.6)=36.4/25.2=1.44\times$ per-bank throughput ([DDR_Controller §5](../02_Shared_Memory/01_DDR_Controller.md)) — the payoff of §6 measured on the $1/(1-\rho)$ curve, not modeled.

Use the row-hit estimate to choose traces for a controller comparison. Replay a sequential stream and a conflicting stride at several injection rates in a simulator such as [Ramulator](https://github.com/CMU-SAFARI/ramulator2). If row hits improve without increasing bandwidth, inspect data-bus idle time and activation limits in the issued command stream.

---

## 9. DRAMPower — energy as Σ(time-in-state × IDD current × voltage)

Performance and energy are separable: DRAMPower consumes a **command trace** (`cycle, command, rank, bank`) — the *same* trace a Ramulator/DRAMSim3 run emits — plus a memory spec, and returns Joules. Its model is the industry-standard **current-based (IDD) method** (Micron's DRAM power methodology, formalized by Chandrasekar et al.). The identity is simply $P = I\cdot V_{DD}$ and $E = P\cdot t$, applied per state and per command. DRAMSim3 embeds the same model to report "power on the fly," and gem5 ships DRAMPower to power its `MemCtrl`.

The **IDD taxonomy** (datasheet currents, each a state or an operation):

| Current | State / operation | Role in the model |
|---|---|---|
| $I_{DD0}$ | one bank ACT→PRE cycle | activation+precharge energy source |
| $I_{DD2N}$ / $I_{DD2P}$ | precharge standby / power-down | background, all banks closed |
| $I_{DD3N}$ / $I_{DD3P}$ | active standby / power-down | background, a row open |
| $I_{DD4R}$ / $I_{DD4W}$ | read / write burst | data-transfer energy |
| $I_{DD5B}$ | burst refresh at $t_{RFC}$ | refresh energy |
| $I_{DD6}$ | self-refresh | low-power retention |

Energy is then **time-in-state × current × voltage**, with the background subtracted out so each command is charged only its *incremental* cost. The canonical decompositions (Micron/DRAMPower form):

$$
\begin{aligned}
E_{\text{ACT+PRE}} &= \Big(I_{DD0} - \big[\,I_{DD3N}\tfrac{t_{RAS}}{t_{RC}} + I_{DD2N}\tfrac{t_{RC}-t_{RAS}}{t_{RC}}\,\big]\Big)\, V_{DD}\, t_{RC}\\[2pt]
E_{\text{RD}} &= (I_{DD4R} - I_{DD3N})\, V_{DD}\, t_{\text{burst}}, \qquad
E_{\text{WR}} = (I_{DD4W} - I_{DD3N})\, V_{DD}\, t_{\text{burst}}\\[2pt]
E_{\text{REF}} &= (I_{DD5B} - I_{DD3N})\, V_{DD}\, t_{RFC}\\[2pt]
E_{\text{bg}} &= V_{DD}\!\!\sum_{s\in\{2N,2P,3N,3P\}}\!\! I_{DD_s}\cdot t_s
\end{aligned}
$$

where $t_{\text{burst}}$ = data-burst duration and $t_s$ = cycles spent in background state $s$ (all four counted from the command trace). Total device energy is the sum over all commands plus background plus I/O and termination power (the last taken from Micron's calculator). **The whole scheme is "count exactly how long the trace kept each bank in each state, and how many of each command it issued, then multiply by the datasheet current" — activity × per-event energy, the same principle as McPAT for logic** ([Full_Chip_Modeling §1.1](../01_System_Modeling/01_Full_Chip_Modeling.md)). Its accuracy is therefore bounded by two things: the datasheet IDD values (vendor-to-vendor spread) and the fidelity of the command trace — which is why coupling DRAMPower to a *good* timing model matters.

**Why each command is charged *incrementally* — derive the subtraction.** The datasheet $I_{DD0}$ is the *average* current over one full `ACT→PRE` cycle of length $t_{RC}$, measured with the rest of the device idle — but during those same $t_{RC}$ ns the bank draws background current *anyway*: active-standby $I_{DD3N}$ while the row is open (for $t_{RAS}$) and precharge-standby $I_{DD2N}$ after it closes (for $t_{RC}-t_{RAS}$). Billing the operation the full $I_{DD0}$ would double-count that background, which $E_{\text{bg}}$ already charges against wall-clock time. So the *incremental* activate energy subtracts the time-weighted background — the bracket in $E_{\text{ACT+PRE}}$ — and identically $E_{\text{RD}}$, $E_{\text{WR}}$, $E_{\text{REF}}$ subtract $I_{DD3N}$ (a row is open during a burst or refresh). The invariant preserved is **no joule counted twice**: total energy $=E_{\text{bg}}(\text{whole run})+\sum_{\text{commands}}E_{\text{incremental}}$, and the two pieces partition the current–time integral exactly.

**Per-device command energy.** Consider illustrative DDR4-3200 ×8 currents at $V_{DD}=1.2$ V ($I_{DD0}=50$, $I_{DD2N}=34$, $I_{DD3N}=44$, $I_{DD4R}=160$, $I_{DD5B}=180$ mA) with $t_{RC}=49$, $t_{RAS}=35$, $t_{RFC}=350$ ns and $t_{\text{burst}}=2.5$ ns. The time intervals must be in nanoseconds for mA × V × ns to give pJ.

$$
\begin{aligned}
E_{\text{ACT+PRE}} &= (50\cdot49-44\cdot35-34\cdot14)\cdot1.2 = \mathbf{520.8\ pJ}\\
E_{\text{RD}} &= (160-44)\cdot1.2\cdot2.5 = \mathbf{348\ pJ} \quad(\text{per 8 B} \Rightarrow 5.44\ \text{pJ/bit})\\
E_{\text{REF}} &= (180-44)\cdot1.2\cdot350 = \mathbf{57{,}120\ pJ} \approx 57.1\ \text{nJ}
\end{aligned}
$$

A ×8 device contributes eight bytes to an eight-transfer burst. Eight devices in a 64-bit rank supply a 64 B line and together spend $8\times348=2784$ pJ on the read. The energy per bit stays the same.

**Refresh continues during idle periods.** With 8192 all-bank refreshes in 64 ms, each device spends about $8192\times57.1\ \text{nJ}=468\ \mu\text{J}$ on refresh alone. Across eight devices that is 3.74 mJ per window. Halving $t_{REFI}$ doubles that component at fixed command energy ([DDR_Controller §6](../02_Shared_Memory/01_DDR_Controller.md)).

**Layout changes the activation cost.** Opening a new row for each read costs $520.8+348=868.8$ pJ per device in incremental command energy. Serving 128 bursts from one open row reduces that to $520.8/128+348\approx352$ pJ per burst. The roughly $2.5\times$ difference applies to these commands alone. Background and refresh depend on how long the transfer keeps the rank powered.

---

## 10. The four tools at a glance

| Tool | Paradigm | Standards | Speed (5–10 M reqs) | Validation / niche |
|---|---|---|---|---|
| **Ramulator 1.0** (CAL'15) | cycle-approx, lookup-FSM | DDR3/4, LPDDR3/4, GDDR5, WIO, HBM + academic | ~85 K req/s (random) | fastest of its era; hard to extend |
| **Ramulator 2.0** (CAL'23) | same engine, **modular/plugin** | DDR3/4/5, LPDDR5, HBM2/3, GDDR6 | ~99 K req/s (random), ~191 K (stream) | timing verified vs Micron DDR4 Verilog; the RowHammer/new-standard vehicle |
| **DRAMSim3** (CAL'20) | cycle-accurate, **thermal-capable** | DDR3/4, LPDDR3/4, GDDR5/5X, HBM, HMC | ~20% faster than DRAMSim2, ≥2× others | first validated vs **both** DDR3 *and* DDR4 Verilog; on-line thermal (§below) |
| **DRAMPower** (tukl-msd) | trace-driven **energy** model | DDR2/3/4, LPDDR, WIDE-IO | n/a (post-processes traces) | standard IDD energy engine; embedded in gem5 & DRAMSim3 |
| **USIMM** (MSC'12) | trace-driven, DDR3, ROB core | DDR3 | teaching/competition scale | Memory Scheduling Championship reference |

**What "validated" actually proves — and what it doesn't.** The last column's validation claims have a precise content: the simulator's command stream is replayed against the vendor's **cycle-accurate Verilog golden model** (Micron's DDR4 model for Ramulator 2.0; both DDR3 *and* DDR4 for DRAMSim3) and checked two ways — (a) *legality*, no issued command ever violates a JEDEC guard (the Verilog model asserts if one does), and (b) *timing agreement*, every command lands on the same cycle. Passing (a)+(b) certifies that the $\max$-of-guards engine (§1) is a faithful executable of the JEDEC state machine — it drives *model* error toward zero. It does **not** certify *workload* error: whether the trace, address map, and scheduler you chose represent the real system (the §7 provenance question). So "validated DRAM simulator" means the timing engine is exact; the achieved-BW number it emits is only as good as the stimulus — which is why the tool differences are really *fit to purpose*: Ramulator 2.0 for new-mechanism breadth (plugin scheduler/refresh/RowHammer, §6), DRAMSim3 for the perf→power→**thermal** loop (below), DRAMPower for energy sign-off (§9), USIMM for teaching the scheduler-as-policy (§10a). One JEDEC physics; a different question each answers best.

**DRAMSim3's thermal path** is its distinctive feature: it distributes each command's energy (§9) to physical die locations via an address→location map and solves the compact transient heat equation $C\,\tfrac{d\mathbf{T}}{dt} = P - G\mathbf{T}$ (equivalently $C\dot{\mathbf{T}}+G\mathbf{T}=P$) per epoch — where $\mathbf{T}$ = node-temperature vector (rise over ambient), $P$ = per-node power from §9, and $C,\,G$ = the thermal capacitance and conductance matrices of the RC network; at steady state $\dot{\mathbf{T}}=0$ gives $\mathbf{T}=G^{-1}P$ (temperature rise $\propto$ power). This closes a performance→power→temperature loop *inside* the DRAM model, the memory-side analogue of the chip-level loop in [Full Chip Modeling](../01_System_Modeling/01_Full_Chip_Modeling.md). It matters because $t_{REFI}$ *halves* above 85 °C, so temperature feeds back into refresh overhead and thus $\mu_{\text{eff}}$ (§8).

## 10a. USIMM in one paragraph

**USIMM (Utah SImulated Memory Module)** was released for the **Memory Scheduling Championship at ISCA-2012**. It is trace-driven, models DDR3 channels/ranks/banks with real JEDEC timing ($t_{RCD}, t_{RP}, t_{CAS}, t_{WTR}$, refresh), and — its teaching move — puts a **simple out-of-order core with a 128–160-entry [ROB](../../01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md) per core** in front of the memory, so a scheduler's effect on *memory stalls* turns into a *system* metric (execution time), not just an average latency. The framework owns all correctness (DRAM state, timing, the Micron power model); competitors wrote only `schedule()`, choosing from the ready commands USIMM presents each cycle, under a 68 KB storage budget. It reports execution time, Energy-Delay Product, and a Performance-Fairness product. It is small and slow (~12 K req/s) and no longer state-of-the-art, but it remains the cleanest pedagogical model of "a scheduler is a policy over a fixed timing machine," and it seeded much of the scheduling literature Ramulator now hosts as plugins.

---

## 11. How a DRAM model explains a bandwidth shortfall

Consider a DMA engine reading a 64 B block from each row of a tiled image. The rows start 8192 B apart. A wide channel can still deliver little useful bandwidth if every request has to precharge and reopen the same bank. The controller team needs to distinguish that pattern from a shortage of outstanding requests.

### 11.1 The boundary of the model

A saturated DRAMsim3 trace isolates what the memory controller can sustain for this physical address sequence. Ramulator 2.0 also lets the team vary the controller policy. A coupled [gem5](../../01_CPU_Architecture/08_Simulation/01_gem5.md) model adds the client’s response to backpressure and contention with other traffic. That feedback determines whether a gain at the channel shortens a frame.

### 11.2 From device parameters to address bits

The [DRAMsim3 DDR4-3200 model](https://github.com/umd-memsys/DRAMsim3/blob/master/configs/DDR4_8Gb_x8_3200.ini) supplies the device and controller parameters for the example in §12.

| Parameter group | Values used here |
|---|---|
| Device | Four bank groups of four banks, 65,536 rows per bank, 1,024 columns, ×8 devices and burst length 8 |
| Timing | 0.63 ns clock, `CL`, `tRCD` and `tRP` each 22 cycles, `tRAS` 52, `tRFC` 560 and `tREFI` 12,480 |
| Command spacing | `tCCD_S` 4 cycles, `tCCD_L` 8 and `tFAW` 34 |
| Power | 1.2 V supply, 168 mA read current and 52 mA active standby current per device |
| Channel | One 64-bit channel, 16,384 MiB, open pages and staggered rank refresh |
| Controller | Eight command entries per bank and a 32-entry transaction queue |

The timing values count DRAM clock cycles except for `tCK` itself. Here `tRCD = 22` means $22\times0.63=13.86$ ns. A 14-cycle delay would instead allow a read just 8.82 ns after activation.

The burst length and device geometry determine transfer size, capacity and peak bandwidth.

$$
\begin{aligned}
\text{request\_size} &= \tfrac{\text{bus\_width}}{8}\times \text{BL} = 64\ \text{B} \Rightarrow \text{shift\_bits}=6, \\
\text{banks/rank} &= 4\times4 = 16, \\
\text{row size} &= \tfrac{1024\times 8}{8}\times \tfrac{64}{8} = 8\ \text{KiB}, \\
\text{rank size} &= 8\ \text{KiB}\times 65536\times 16 = 8\ \text{GiB}, \\
\text{ranks} &= \tfrac{16384\ \text{MiB}}{8192\ \text{MiB}} = 2, \\
\text{peak BW} &= 8\ \text{B}\times\tfrac{2}{0.63\ \text{ns}} = 25.4\ \text{GB/s}.
\end{aligned}
$$

DRAMsim3 derives the number of ranks from channel capacity and geometry. The nominal 3200 MT/s rating corresponds to 25.6 GB/s on this bus, but the rounded clock period in the model gives about 3175 MT/s. The denominator for utilization in §12 is therefore 25.4 GB/s.

| Field | Governs | A wrong value produces |
|---|---|---|
| `protocol` | command set, bank-group rules, refresh model | DDR4 timings under DDR3 drops bank groups — $t_{CCD\_L}$ vanishes and column bandwidth is over-reported |
| `CL`, `tRCD`, `tRP`, `tRAS` | the three-case latencies of §4 | the distribution shifts; a small `tRAS` shrinks `tRC` and inflates single-bank throughput (§12) |
| `tCCD_S` / `tCCD_L` | column spacing across / within a bank group | the *streaming* ceiling: at `tCCD_L = 8`, one 64 B burst per 8 cycles caps one bank group at $64/(8\times0.63) = 12.7$ GB/s — half of peak on a perfectly row-local stream |
| `bankgroups`, `banks_per_group` | how many independent command chains exist | fewer banks lowers saturation; §2's $\lceil t_{RC}/t_{\text{burst}}\rceil\approx20$ is the target |
| `rows`, `columns`, `device_width`, `BL`, `bus_width` | row size, request size, peak, address-field widths | changes *which* address bits are the bank bits — silently changing the experiment in §12 |
| `address_mapping` | the physical→coordinate slice of §5 | **§12 measures a 13.6× bandwidth swing from this field alone** |
| `row_buf_policy` | `OPEN_PAGE` or `CLOSE_PAGE` (§4) | closing early sacrifices row hits but can hide precharge time before a later conflict |
| `cmd_queue_size`, `trans_queue_size` | how far ahead the scheduler can see | §12 shows a 1.8× sequential bandwidth change as the transaction queue grows |
| `refresh_policy` | rank-simultaneous / rank-staggered / bank-staggered | simultaneous blacks out every rank at once and exaggerates the latency tail |

The controller’s scheduling logic also affects the result. A comparison of scheduling policies needs the same queue organization, arrival process and address mapping for each policy.

**Reading the `address_mapping` string.** Exactly twelve characters: six two-character fields from `ch`, `ra`, `bg`, `ba`, `ro`, `co`, **most-significant field first**, with bit positions assigned from the right-hand end upward after shifting off the `shift_bits` byte-select bits. For this configuration `rochrababgco` means:

| Address bits | Width | Field |
| --- | --- | --- |
| 33–18 | 16 | Row |
| 17 | 1 | Rank |
| 16–15 | 2 | Bank within group |
| 14–13 | 2 | Bank group |
| 12–6 | 7 | Burst column |
| 5–0 | 6 | Byte offset |

One channel needs zero channel-select bits.

The burst consumes three column bits, leaving $\log_2(\text{columns})-\log_2(BL)=10-3=7$ bits for selecting a burst. A sequential stream visits $2^7=128$ bursts in an aligned 8 KiB row. An 8192 B stride skips those columns and increments the bank-group field directly. A controller that XORs row bits into the bank selection can produce a different sequence.

### 11.3 How the frontend changes the stream

In Ramulator 2.0 a configuration selects a frontend, address translator, controller and device model. A flat sequence of physical loads sent to the controller bypasses the core and cache. The `SimpleO3` frontend instead consumes an instruction trace, models a finite instruction window and filters requests through a cache. Even the same program can offer very different loads at those boundaries.

For example, a frontend-to-memory clock ratio of $8{:}3$ gives eight frontend ticks per three memory ticks. If those ticks generate more misses than the controller can serve, the queue grows. Reducing the ratio can make a slow memory configuration look adequate by reducing demand.

An example configuration with two ranks of `DDR4_8Gb_x8` and timing preset `DDR4_2400R` uses a different speed bin from §11.2. To isolate a change in row policy, both cases must use the same bin, mapper, scheduler and clock ratio.

### 11.4 What a trace represents

A DRAMsim3 trace records the physical byte address, operation and earliest arrival cycle in that order.

```text
0x2000D5C0 READ   30
0x1FF96FC0 WRITE  160
0x2000D600 READ   165
```

When the queue is full, the driver holds the current request and delays later ones. The timestamps give earliest arrival times in memory cycles. Setting them all to zero keeps demand high enough to expose saturation for the stream in §12.

Ramulator 2.0 accepts several input types depending on where the trace starts.

```text
# SimpleO3  —  <non-memory-instruction count> <load address> [<store address>], decimal
3 20734016
1 20846400
8 20841280 20841280

# LoadStoreTrace  —  LD|ST <address>, hex with 0x or decimal
LD 0x2000D5C0
ST 0x1FF96FC0

# ReadWriteTrace  —  R|W <comma-separated coordinate vector>
R 0,0,1,2,4096,0
```

The first field of a `SimpleO3` record counts non-memory instructions before the memory operation. Those instructions occupy issue slots. A `ReadWriteTrace` record already contains device coordinates, so it bypasses address mapping and cannot test an alternative assignment of bank bits.

**Trace location.** A program-level load may hit in a cache. At the memory-controller port, a gem5 probe instead sees the requests that reach DRAM, including writebacks and prefetches. An analysis of traffic generated by a new cache policy needs the cache model upstream of that port ([Cache Microarchitecture](../../01_CPU_Architecture/04_Cache_Hierarchy/01_Cache_Microarchitecture.md)).

**Address translation.** With 4 KiB pages, bit 13 of the physical address depends on the page frame chosen by the allocator. Consecutive virtual image rows 8 KiB apart may therefore access entirely different banks from the physically contiguous example. A translated trace or explicit frame allocation model exposes this dependency ([TLB and Virtual Memory](../../01_CPU_Architecture/05_Virtual_Memory/01_TLB_and_Virtual_Memory.md)).

**Feedback.** A change to memory timing can fill the core’s miss buffers and delay later requests. A fixed trace cannot reproduce this response. A core model or a DMA model with a finite number of requests in flight can.

### 11.5 Saturation and service delay

A DMA engine with room for one 64 B read at a time can achieve at most $64/100=0.64$ GB/s if a response takes 100 ns. Sustaining 16 GB/s at that latency requires an average of $16\times100/64=25$ outstanding reads. A trace that always offers another request can expose the channel limit while hiding a shortage of DMA credits.

### 11.6 Interpreting the counters

These illustrative DRAMsim3 counters cover 200,000 cycles of the 8 KiB stride case with mapping `rochrababgco` (§12).

```text
num_cycles                     =       200000   # Number of DRAM cycles
num_reads_done                 =        35894   # Number of read requests issued
num_writes_done                =            0
num_read_row_hits              =            0   # Number of read row buffer hits
num_act_cmds                   =        35975   # Number of ACT commands
num_pre_cmds                   =        35964   # Number of PRE commands
num_ref_cmds                   =           32   # Number of REF commands
rank_active_cycles.0           =       189211   # Cycles of rank active rank.0
all_bank_idle_cycles.0         =        10789   # Cycles of all banks idle rank.0
read_latency[60-79]            =         3726   # Read request latency (cycles)
read_latency[100-119]          =         6461
read_latency[200-]             =         7613
act_energy                     =  2.41752e+08   # Activation energy
read_energy                    =  1.59904e+08   # Read energy
ref_energy                     =  3.40623e+07   # Refresh energy
act_stb_energy.0               =  9.44541e+07   # Active standby energy rank.0
average_read_latency           =       459.05   # Average read request latency (cycles)
total_energy                   =  6.32332e+08   # Total energy (pJ)
average_power                  =      3161.66   # Average power (mW)
average_bandwidth              =      18.2319   # Average bandwidth
```

**Row locality.** The model reports zero read hits and 35,975 activations for 35,894 completed reads. This is consistent with opening a row for each read. The sequential case serves 33,191 reads with 282 activations, about 118 reads per activation. Refresh and work still in flight at the end of a window can affect the counts.

**Bank and rank utilization.** `rank_active_cycles` and `all_bank_idle_cycles` sum to `num_cycles` per rank ($189211+10789=200000$). "Active" means *at least one bank has a row open*, not that the data bus is busy — so a 94.6% active fraction beside a 70% bandwidth number is no contradiction. It is a *power* input (§9), the residency that multiplies $I_{DD3N}$; reading it as utilization is a common and expensive mistake.

**Bandwidth.** `average_bandwidth = 18.23` GB/s is $(\text{reads}+\text{writes})\times\text{request\_size}/(\text{num\_cycles}\times t_{CK}) = 35894\times64\ \text{B}/(200000\times0.63\ \text{ns})$, i.e. 71.8% of this part's 25.4 GB/s peak. The denominator is the **whole run**, idle cycles included — §7.4's measurement-window choice, made for you. Right for a saturating driver; wrong for a bursty trace with long gaps, where it reports the application's average *demand* rather than the memory system's *capability*.

**Loaded and unloaded latency.** The mean read latency of 459 cycles, or 289 ns, includes waiting behind other requests. With arrivals spaced 400 cycles apart, the most frequent latency in the example is 49 cycles. The empty-bank estimate is $t_{RCD}+t_{CL}+\text{BL}/2=22+22+4=48$ cycles, close to the model once the completion boundary is taken into account. A request arriving during refresh can wait hundreds of additional cycles.

**Tail latency.** The text summary groups 7,613 of 35,894 reads into a single bucket starting at 200 cycles. That bucket hides the 99th percentile. The detailed histogram in the JSON report resolves a median of 141 cycles and a 99th percentile of 4,783 cycles in this example. A client with a deadline can miss it even if mean bandwidth looks adequate.

**Energy by component.** Activations account for about 38% of the reported total, reads 25% and refresh 5%. Most of the remainder comes from standby current. Opening a new row for almost every burst explains why activation costs more than reading the data.

**Units.** In this implementation the [command increments](https://github.com/umd-memsys/DRAMsim3/blob/master/src/configuration.cc#L186-L201) multiply volts by milliamps and **cycles**. The [statistics code](https://github.com/umd-memsys/DRAMsim3/blob/master/src/simple_stats.cc#L394-L429) divides their sum by elapsed cycles to obtain milliwatts. Despite its pJ label, the raw `total_energy` here is in mW·cycles. Multiplying by $0.63$ ns per cycle gives $6.32332\times10^8\times0.63\approx3.98\times10^8$ pJ. Dividing by 126 µs recovers the reported 3.16 W.

A cross-check uses the read current above. Each eight-device burst costs $(168-52)\times1.2\times8\times4\times0.63\approx2806$ pJ beyond active standby. A unit error would scale every absolute energy estimate while leaving the percentage breakdown unchanged.

### 11.7 Coupling to gem5

In a coupled model, gem5 supplies physical requests from the simulated system. DRAMsim3 or Ramulator owns the memory queues, address mapping, scheduling and timing. A read completion returns data to the client and can release a credit for the next request. The memory clock determines how much simulated time each DRAM cycle takes.

The built-in gem5 path uses `MemCtrl` for the controller and `DRAMInterface` for device timing. Switching the backend may also change queue depth, refresh scheduling and whether latency ends at the first or last data beat. To attribute a speedup to a mapping change, the baseline and proposed mapping need the same backend and completion convention.

### 11.8 Observing commands and changing policy

A Ramulator 2.0 controller plugin can count activations by bank and row. A high count for a few rows can prompt a review of repeated activation stress. High counts spread across many rows point instead to a locality problem. A passive counter leaves request selection unchanged. A policy that delays selected requests also changes contention, so its cost must include delays to other clients.

---

## 12. A layout decision for a strided read stream

The DMA engine reads one 64 B block per image row from a physically contiguous buffer. The controller designer can distribute consecutive rows across banks or keep them in a single bank. The following modeled case separates the effect of that choice from the device speed.

### 12.1 Predicting the single-bank limit

At an 8 KiB stride the first changing bit is bit 13. If it selects a bank group, successive accesses can overlap. If it selects a row and higher bank bits stay constant, each access must wait for a new row cycle in the same bank. Allowing for time lost to rank refresh gives a first estimate of useful bandwidth.

$$
\text{BW}_{\text{1 bank}} = \frac{\text{request\_size}}{t_{RC}}\Big(1-\tfrac{t_{RFC}}{t_{REFI}}\Big)
= \frac{64\ \text{B}}{74\times0.63\ \text{ns}}\Big(1-\tfrac{560}{12480}\Big) = 1.31\ \text{GB/s},
$$

This is about **5.1% of the 25.4 GB/s peak**, with $t_{RC}=t_{RAS}+t_{RP}=52+22=74$ cycles. A larger result would warrant checking bank selection and row reuse.

### 12.2 Comparing two address maps

| Arm | `address_mapping` | Field order, low bits first | Immediately above the column field |
|---|---|---|---|
| **A** (bank-interleaved) | `rochrababgco` | col, bankgroup, bank, rank, row | bank group, at bit 13 |
| **B** (row-interleaved) | `chrabgbaroco` | col, row, bank, bankgroup, rank | row, at bit 13 |

The sequential control uses 64 B steps. The other strides are 8 KiB, 128 KiB and 256 KiB. They increment bit 13, 17 or 18 respectively. The tables use KB for 1024 B.

Both maps use the channel, queues and timing in §11.2. Each 200,000-cycle window starts with 300,000 reads available at cycle zero. Demand exceeds capacity throughout, and no writes introduce bus turnarounds. The comparison therefore isolates saturated read bandwidth.

### 12.3 Warm-up and the measurement window

The queues start empty and all banks precharged. Four consecutive 50,000-cycle intervals of 31.5 µs each show how throughput changes as queues fill. For A at 8 KiB stride, the counters give the following values.

| Epoch | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| Bandwidth (GB/s) | 19.31 | 18.06 | 17.78 | 17.78 |
| Reads served | 9503 | 8887 | 8752 | 8752 |

The initial interval is 8.6% above the last two. The bandwidth comparison uses epochs 2 and 3, covering cycles 100,000 through 199,999.

### 12.4 Converting counters to bandwidth

In epoch 2, $8752\times64$ B transferred over 31,500 ns gives **17.78 GB/s**. The whole window gives $35894\times64/126000=18.23$ GB/s, about 2.5% higher. Mixing these windows would hide part of the effect of startup.

### 12.5 Results

Bandwidth and peak utilization use epochs 2 and 3. Read and activation counts, hit rates and mean latencies cover all four epochs. The peak is 25.4 GB/s.

| Arm | Stride | Reads served | Row-hit % | ACT cmds | BW (GB/s) | % peak | Mean read latency |
|---|---|---|---|---|---|---|---|
| A | 64 B | 33191 | 99.2 | 282 | 16.88 | 66.5 | 285 cyc (179 ns) |
| A | 8 KB | 35894 | 0.0 | 35975 | **17.78** | **70.0** | 459 cyc (289 ns) |
| A | 128 KB | 5157 | 0.0 | 5167 | 2.61 | 10.3 | 1876 cyc (1182 ns) |
| A | 256 KB | 2576 | 0.0 | 2582 | 1.31 | 5.1 | 3106 cyc (1957 ns) |
| B | 64 B | 22712 | 99.2 | 194 | 11.54 | 45.4 | 377 cyc (237 ns) |
| B | 8 KB | 2576 | 0.0 | 2582 | **1.31** | **5.1** | 3106 cyc (1957 ns) |
| B | 128 KB | 2615 | 0.0 | 2622 | 1.35 | 5.3 | 3071 cyc (1934 ns) |
| B | 256 KB | 2617 | 0.0 | 2622 | 1.31 | 5.2 | 3066 cyc (1932 ns) |

At an 8 KiB stride, changing the map alone gives a **$17.78/1.31=13.6\times$ difference in simulated bandwidth** for this read stream.

### 12.6 Why the stride matters

**One bank at a time.** In A at 256 KiB and B at all three larger strides, the low changing bits select rows. Long sequences of accesses stay in one bank until a carry reaches a higher bank bit. For B at 8 KiB the mean interval is $200000/2576=77.6$ cycles, close to the predicted $74/(1-560/12480)=77.5$ cycles.

**Two banks.** With A at 128 KiB, bit 17 alternates between ranks. The bank number and group remain fixed within each rank. Two independent row cycles can overlap, giving 2.61 GB/s, almost twice the single-bank rate.

**Many banks.** With A at 8 KiB the stream cycles through four bank groups, four banks per group and two ranks. That exposes 32 independent banks. The shared command bus and the limit on activations per rank still restrict the rate at which rows can open. The resulting 17.78 GB/s uses 70% of the channel peak.

**Sequential access.** Both maps give 99.2% row hits. Within one group, $t_{CCD\_L}=8$ limits the rate to $64/(8\times0.63)=12.7$ GB/s even with hits. B reaches 11.54 GB/s. With A, the queue can hold requests on both sides of an 8 KiB boundary. Alternating groups then allows some commands just $t_{CCD\_S}=4$ cycles apart. The benefit depends on how far ahead the queue can see.

**Energy per delivered bit.** Over the whole window, A at 8 KiB uses about $3.98\times10^8$ pJ to deliver 35,894 lines of 512 bits, or **21.7 pJ/bit**. For B, $2.24\times10^8$ mW·cycles converts to $1.41\times10^8$ pJ for 2,576 lines, or **107 pJ/bit**. B draws less average power over 126 µs, about 1.12 W versus 3.16 W. Each bit carries more of the background and refresh cost because so few bits move.

### 12.7 Which changes affect the decision

Moving the base address from `0x10000000` to `0x2ABC1000` leaves whole-window bandwidth at 18.23 and 1.31 GB/s for the 8 KiB stream. Extending the window to one million cycles gives 17.95 and 1.31 GB/s. With random traffic, A and B instead deliver 18.51 and 18.85 GB/s. The large gap depends on the stride.

Queue depth matters most when the stream crosses bank groups slowly. The sequential row below uses the steady window. The 8 KiB rows use whole-window averages.

| `trans_queue_size` | 8 | 16 | 32 | 64 |
|---|---|---|---|---|
| A, 64 B stride (GB/s) | 13.41 | 14.42 | 16.88 | 23.85 |
| A, 8 KB stride (GB/s) | — | — | 18.23 | 18.55 |
| B, 8 KB stride (GB/s) | — | — | 1.31 | 1.31 |

Increasing the queue from 8 to 64 entries raises sequential bandwidth in A by about $1.8\times$. For the 8 KiB stride, only the 32- and 64-entry results are available. Doubling depth over that range changes A by less than 2% and leaves B at 1.31 GB/s. More queue storage alone cannot make those requests use more banks.

### 12.8 Choosing a layout

For this DMA stream, A is the stronger candidate. A system-wide mapping change also affects CPU, display and other DMA clients. If their deadlines suffer, a local alternative is to store several blocks from each column together so consecutive DMA reads share an open row. The cost is a layout conversion or a change in how the producer writes the image.

A decision for the chip depends on frame completion time, the competing clients’ worst delays and energy per frame under the intended traffic mix. A coupled model can expose a credit limit or contention that the saturated trace hides. The 13.6× ratio describes the modeled channel under one access pattern. It gives no general bound on application speedup.

---

## Why trace replay and a live model disagree

A trace reader injects requests at recorded times or whenever capacity permits. A closed-loop client waits for designated responses before generating dependent requests. Slower memory can change both arrival rate and scheduling order in the second model.

**Pointer chase.** A client learns the next address only when the previous load returns. If memory dominates and latency rises from 100 ns to 200 ns, the issue rate falls from about 10 million to 5 million loads per second. A trace that keeps offering 10 million requests per second instead builds an artificial queue.

## Estimates and design rules

| Quantity | Value / form | Why it matters |
|---|---|---|
| Row hit / empty / conflict latency | $t_{CL}$ / $t_{RCD}+t_{CL}$ / $t_{RP}+t_{RCD}+t_{CL}$ | page policy is first-order for latency |
| Row-cycle identity | $t_{RC} = t_{RAS} + t_{RP}$ | the same-bank ACT→ACT floor |
| Four-activate window | ≤ 4 ACTs per rank per $t_{FAW}$ | caps activate-bound (row-thrash) BW |
| Refresh overhead | $t_{RFC}/t_{REFI}$ ≈ 3–9% (worse hot) | steals $\mu_{\text{eff}}$; bursty, not smooth |
| $t_{REFI}$ | 7.8 µs (3.9 µs > 85 °C) | temperature feeds back into BW |
| Achieved BW (random vs stream) | ~30–60% vs ~80–90% of peak | it is an *output*, not a spec |
| Latency-vs-load law | $\bar L \approx L_{\text{svc}}/(1-\rho)$ | why latency explodes near saturation |
| DRAM energy identity | $E=\sum(\text{time-in-state}\times I_{DD}\times V_{DD})$ | activity × per-event energy |
| FR-FCFS payoff | ↑ row-hit rate → ↑ $\mu_{\text{eff}}$ → knee moves right | why the scheduler exists |
| Ramulator 2.0 speed | ~99 K (random) / 191 K (stream) req/s | the working DRAM-sim throughput |
| Flat-model latency error | load-dependent, $\to\infty$ as $\rho\to1$ (~6.7× at $\rho{=}0.85$) | why a constant memory model is not credible (§0) |
| Issue legality | $t_{\text{issue}}=\max$ over ~15 JEDEC guards | the per-cycle constraint-satisfaction problem (§1) |
| Banks to saturate bus | $\lceil t_{RC}/t_{\text{burst}}\rceil\approx20$ | bank parallelism the sim reproduces (§2) |
| $t_{FAW}$ activate-rate cap | $4/t_{FAW}\Rightarrow\sim\!8.5$ GB/s ($\sim$33% of peak) on conflicts | rolling window as a BW rate-limiter (§3) |
| Achieved BW vs hit rate | $h{=}0.15\to$ 34%, $h{=}0.95\to$ 83% of peak | BW is an output of realized $h$ (§6, §8) |
| Per-device command energy in §9 | REF $\approx$ 57 nJ, ACT+PRE $\approx$ 0.52 nJ, RD $\approx$ 0.35 nJ | an eight-device rank pays eight times each increment |
| Row-hit rate as energy lever | about $2.5\times$ lower command energy per bit with 128 bursts per activation | excludes background and refresh (§9) |
| Single-bank bandwidth floor | $\text{req}/t_{RC}\approx1.3$ GB/s $\approx5\%$ of peak | what one serialized bank delivers; measured to 0.2% (§12.6) |
| Address-mapping penalty | up to $13.6\times$ achieved BW on a stride-matched stream | the mapping is a first-order knob, not bookkeeping (§12.5) |
| Column-command ceiling | $\text{req}/t_{CCD\_L}\approx12.7$ GB/s within one bank group | a perfectly row-local stream still caps near 50% of peak (§11.2) |
| Unloaded-latency check | histogram mode $=t_{RCD}+t_{CL}+\text{BL}/2$ (49 vs 48 cyc) | the check that the timing engine is faithful (§11.6) |
| Queue depth as a confound | sequential BW moved $1.8\times$ for `trans_queue_size` 8→64 | report queue sizes or the result is not reproducible (§11.2, §12.7) |

---

## Design check

A new latency can change when the core generates later requests. Compare an open-loop trace with a feedback-driven run before extrapolating application speedup.

**Read next** · [Full Chip Modeling](../01_System_Modeling/01_Full_Chip_Modeling.md) (how a DRAM model plugs into a perf→power→thermal chip flow), and the gem5 / GPU / accelerator pages that consume a DRAM model as their memory backend.

### Abbreviations

| Term | Meaning |
|---|---|
| CPU | central processing unit |
| DDR | double data rate |
| FCFS | first come, first served |
| FSM | finite-state machine |
| GB | gigabyte |
| GPU | graphics processing unit |
| HBM | high-bandwidth memory |
| I/O | input/output |
| IPC | instructions per cycle |
| KB | kilobyte |
| L2 | level-two cache |
| LLC | last-level cache |
| NoC | network on chip |
| OoO | out-of-order |
| PA | physical address |
| RAS | reliability, availability, and serviceability |
| ROB | reorder buffer |
| TLB | translation lookaside buffer |
| VA | virtual address |
| XOR | exclusive OR |

## Cross-references

- **Down the stack:** [Memory](../00_Design_Methodology/02_SoC_Chiplet_PPA_and_Physical_Implementation.md) (the 1T1C cell, sense amp, and refresh physics collapsed into these timing constants), [DDR Controller](../02_Shared_Memory/01_DDR_Controller.md) (§2.2 the three-case FSM latencies this page *computes* as timestamp differences, §3 timing derivations + the $t_{FAW}$ power-grid physics, §4 row-buffer policy math, §5 the $\bar L(h)$ FR-FCFS payoff, §6 the refresh density tax this page re-derives in joules, §7.2 the bank-parallelism Little's law, §7.3 the loaded-latency $1/(1-\rho)$ law — this page *runs* what those sections *derive*), [OoO Execution](../../01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md) (the ROB whose stalls turn memory latency into system time).
- **Up the stack:** [SoC/chiplet simulation methodology](../00_Design_Methodology/03_SoC_Chiplet_Simulation_Methodology_and_Evidence.md) (discrete events in §3.1 and DRAM trace replay in §6), [gem5](../../01_CPU_Architecture/08_Simulation/01_gem5.md) (which mounts Ramulator/DRAMSim3 as its memory backend), [Full Chip Modeling](../01_System_Modeling/01_Full_Chip_Modeling.md) (composing the DRAM model into a perf→power→thermal chip flow; its McPAT §1.1 is the logic-side twin of the §9 activity × per-event-energy method), [Block Activity and Power](../../../02_Power_and_Low_Power/02_Block_Activity_and_Power.md) (the same time-in-state × current accounting applied to logic blocks), [All chapters](../../../reference/Contents.md).
- **Trace interpretation** · [Cache Microarchitecture](../../01_CPU_Architecture/04_Cache_Hierarchy/01_Cache_Microarchitecture.md) explains the last-level cache filter. [TLB and Virtual Memory](../../01_CPU_Architecture/05_Virtual_Memory/01_TLB_and_Virtual_Memory.md) explains why physical page placement matters.
- **Sibling:** [GPU Simulators](../../02_GPU_Architecture/04_Simulation/01_GPU_Simulators.md) (whose GDDR/HBM tier is the same kind of model, wider and hotter).

---

## References

- Kim, Yang, Mutlu. *Ramulator: A Fast and Extensible DRAM Simulator.* IEEE CAL 2015. [pdf](https://users.ece.cmu.edu/~omutlu/pub/ramulator_dram_simulator-ieee-cal15.pdf)
- Luo, Olgun, Yağlıkçı, et al. *Ramulator 2.0: A Modern, Modular, and Extensible DRAM Simulator.* IEEE CAL 2023. [arXiv](https://arxiv.org/abs/2308.11030) · [GitHub](https://github.com/CMU-SAFARI/ramulator2)
- Li, Yang, Reddy, Walker, Jacob. *DRAMsim3: A Cycle-Accurate, Thermal-Capable DRAM Simulator.* IEEE CAL 2020. [pdf](https://par.nsf.gov/servlets/purl/10216399) · [GitHub](https://github.com/umd-memsys/DRAMsim3)
- Chandrasekar, Weis, Li, et al. *DRAMPower: Open-Source DRAM Power & Energy Estimation Tool.* [GitHub](https://github.com/tukl-msd/DRAMPower)
- Micron. *TN-40-07: Calculating Memory Power for DDR4 SDRAM* (the IDD method DRAMPower implements). [pdf](https://www.mouser.com/pdfDocs/tn4007_ddr4_power_calculation.pdf)
- Chatterjee, Balasubramonian, et al. *USIMM: the Utah SImulated Memory Module* (Memory Scheduling Championship, ISCA 2012). [pdf](https://users.cs.utah.edu/~rajeev/pubs/usimm.pdf)

---

← [Interrupt delivery and service](../05_IO_and_Chiplets/05_Interrupt_Architecture.md) · [All chapters](../../../reference/Contents.md) · [AI serving across heterogeneous chips](../07_AI_Workloads_and_Serving/01_End_to_End_AI_Serving_on_SoCs_and_Chiplets.md) →
