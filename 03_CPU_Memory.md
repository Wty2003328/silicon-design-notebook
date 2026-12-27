# CPU memory systems

[Contents](README.md)

## Cache organization and miss handling

- Cache capacity equals sets times ways times bytes per line. Increasing associativity at fixed capacity reduces the number of sets and increases the number of candidate tags per lookup.
- Average access time equals hit time plus miss probability times additional miss penalty. Each deeper level’s local miss rate applies only to requests reaching that level.
- Eight unmerged eight-byte writes and one dirty 64-byte eviction carry equal payload. Write-back saves requests in this example, while actual bandwidth also depends on bus beats and fills.

## Prefetching, replacement and cache sharing

- A stream consuming one line every four cycles needs a lead of about 40 lines to hide a 160-cycle fill. An earlier prefetch risks eviction before use.
- Prefetch accuracy counts useful prefetches among issued requests. Demand misses avoided relative to a baseline measure a different effect because a late prefetch may merge with a demand miss.
- An extra cache way can help a thread with costly misses more than one with frequent but hidden misses. Reserving ways for one thread reduces the capacity available to others.

## Cache indexing and address translation

- A virtually indexed, physically tagged cache reads a set while the address translator produces the physical tag. The tag comparison determines which candidate line matches.
- Keeping all index and line-offset bits inside the page offset limits capacity to associativity times minimum page size. Eight ways and 4 KiB pages allow 32 KiB under that rule.
- If an index uses a translated bit, aliases of one physical line can select different sets. Without additional handling, a write through one mapping can leave stale data in another.

## Translation buffers and page sizes

- A translation lookaside buffer caches virtual-to-physical page mappings and access permissions. Address-space identifiers distinguish identical virtual page numbers belonging to different processes.
- An aligned 1 GiB region spans 262,144 ordinary 4 KiB pages or 512 large 2 MiB pages. Larger pages reduce first-touch walks even if translations never see reuse.
- Changing a page table can leave cached translations valid on other cores. Reusing a physical frame requires completing the relevant invalidations before stale mappings can reach its new contents.

## Page walks and device address translation

- A page walker follows a chain of page-table entries. Caching upper levels skips dependent reads for addresses sharing a virtual prefix.
- With two four-level translation trees, each guest page-table read can require four additional translation reads. Translating the final guest address brings the total to 24 page-table reads without hits.
- An input-output memory management unit translates device requests and enforces permissions. Revoking a mapping can require invalidating device-side translations and draining outstanding transfers before memory is reassigned.

## Cache coherence and ownership

- Coherence permits multiple readers of a line or one writer with exclusive permission. A dirty owner may hold the newest bytes while memory still holds an older value.
- A cache upgrading a shared line waits for write permission. A transient state records outstanding invalidations so a delayed acknowledgment cannot be mistaken for a completed upgrade.
- A full sharer vector for 48 agents costs six bytes per tracked line. Tracking every 64-byte line of a 32 MiB cache therefore consumes 3 MiB before tags and state.

## Memory ordering and consistency

- Coherence orders writes to one location. A memory consistency model also constrains which combinations of values loads may observe across different locations.
- On a system that allows a load to bypass an earlier store to another address, two threads can each store to one variable and still read the old value of the other.
- A release store can publish initialized data through a flag. An acquire load that reads that release orders the consumer’s subsequent data reads after the producer’s earlier writes.

## AMBA ACE and CHI coherence

- AXI Coherency Extensions (ACE) add snoops that query peer caches. One bus broadcast to seven peers can trigger seven tag lookups.
- In the Coherent Hub Interface (CHI), a home node coordinates ownership of a line. Directory information can narrow the snoop destinations to the likely sharers.
- Direct cache transfer lets a peer send data to the requester while the home coordinates permissions. Returning data sooner does not by itself grant permission to write.

## Atomic operations and contention

- An atomic read-modify-write has a single position in the modification order of its target. Ordering accesses to other locations depends on the operation’s ordering semantics.
- A load-reserved instruction establishes a reservation. A store-conditional can fail if another writer modifies the reservation region, even when the target word itself is unchanged.
- A counter requiring 80 ns per serialized update has a ceiling of 12.5 million updates per second. Independent shards spread the writes, but reading their sum requires additional synchronization for an exact snapshot.

## XiangShan Kunminghu architecture

- In the documented Kunminghu configuration, a 160-entry reorder buffer tracks retirement and a separate 256-entry buffer tracks register renaming history. Either can block dispatch independently.
- Four integer issue queues hold 24 entries each. An operation restricted to one full queue can stall while slots remain available in the other three.
- Recovery restores a snapshot and walks the remaining rename records. At six records per cycle, a gap of 61 records requires at least 11 walk cycles plus restore overhead.

## CPU simulation with gem5

- gem5 schedules events in simulation ticks. Changing a core’s clock period changes the tick spacing between its cycles while a fixed physical memory delay can span more or fewer cycles.
- A pipelined adder with four-cycle latency and one issue per cycle finishes eight independent adds in 11 cycles from first issue. A dependent chain takes 32.
- System-call emulation substitutes host services for target operating-system execution. Booting the target kernel in full-system mode exposes scheduling, interrupts and device behavior that can change workload timing.

## On-chip network and coherence simulation

- A packet occupies an integer number of link transfer units called flits. A 64-byte line with an eight-byte header takes five 16-byte flits, consuming 30 flit transfers over six hops.
- When injection exceeds delivery, queued traffic grows. A short run can hide saturation in buffers even as high-percentile latency begins to climb.
- A fixed trace may inject dependent requests before earlier replies arrive in a slower network. Execution-driven simulation feeds those delays back into issue timing and changes the offered load.

[← CPU execution](02_CPU_Execution.md) · [Contents](README.md) · [CPU workloads and integration →](04_CPU_Integration.md)
