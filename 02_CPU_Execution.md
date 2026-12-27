# CPU execution

[Contents](README.md)

## CPU workload analysis and design trade-offs

- Execution time equals retired instructions times cycles per instruction divided by clock frequency. A 5% cycle reduction and a 5% frequency loss cancel for unchanged instruction count.
- Miss penalties overlap when independent instructions continue executing. Summing isolated stall counters can charge the same lost cycle to several causes.
- A wider core can issue more ready operations but cannot shorten a serial dependence chain. Workload phases with different dependencies can rank the same designs differently.

## CPU implementation costs

- An associative lookup compares a search key against several entries in parallel. Adding entries increases comparison logic and the load on each broadcast key.
- Memory port count determines how many accesses can proceed together. Banking replaces expensive ports with arbitration, but simultaneous requests to one bank can still stall.
- A 3% throughput gain for 12% extra core area reduces throughput per area to $1.03/1.12$, about 92% of baseline. Energy per instruction also depends on total core power.

## CPU simulation and evidence

- Functional simulation checks architectural results. Timing simulation adds dependencies, queue occupancy and resource contention, so identical instruction streams can produce different elapsed times.
- Restoring architectural state can leave caches and predictors cold. Counting instructions during warm-up can overstate steady-state misses and change the ranking of designs.
- Weighting each interval’s cycles per instruction by its share of retired instructions gives the program average. The reciprocal gives overall instructions per cycle.

## CPU pipelines and hazards

- Pipelining overlaps different instructions. Shorter stages can raise frequency, but each boundary adds register delay and can lengthen the recovery path after a branch mistake.
- Forwarding routes a result to a dependent operation before register writeback. A consumer still stalls if a load returns after its operand deadline.
- A memory request taking 200 cycles needs 12 concurrent requests to sustain three instructions per cycle at one request per 50 instructions. A dependent pointer chain cannot provide that concurrency.

## The RISC-V instruction set

- Base integer instructions use fixed register field positions where those operands appear. Register reads can start while the decoder determines the operation.
- Compressed instructions occupy 16 bits alongside 32-bit instructions. They reduce fetch traffic but allow a longer instruction to straddle a fetch boundary.
- A vector loop advances by the length returned by `vsetvli`. Eight 32-bit elements fit in one 256-bit register, but a two-lane unit needs at least four cycles to process them.

## Threads and vector lanes

- Simultaneous multithreading gives each thread its own architectural state while sharing execution resources. Higher aggregate throughput can coincide with slower progress for each thread.
- Two vector fused multiply-adds per cycle with three 512-bit inputs and one output each imply 512 bytes of logical operand traffic per cycle. Forwarding can reduce register-file traffic.
- An eight-lane unit processing 100 elements in chunks of 32, 32, 32 and 4 needs at least 13 cycles. Padding the final chunk to four cycles reduces utilization from 96% to 78%.

## Privileged execution and traps

- RISC-V `CSRRS` with source register `x0` reads a control and status register without writing it. Another source register containing zero still requests a write, illegal for a read-only register.
- Trap entry records the interrupted or faulting instruction address and cause. Another trap to the same privilege level can overwrite that state before software saves it.
- Clearing the current privilege level’s interrupt enable blocks ordinary interrupts at that level. Higher-privilege interrupts can remain eligible, and a synchronous exception can still occur inside the handler.

## Branch prediction

- A branch target buffer predicts where fetching should resume. A direction predictor decides whether to use the target, and a return stack predicts the address following a call.
- Combining the branch address with recent outcomes lets one branch select different counters at different loop positions. Unrelated histories can still collide in a finite table.
- Eight mispredictions per thousand instructions at 14 exposed cycles each add 0.112 cycles per instruction. A slower lookup can offset an improvement in accuracy.

## Fetch and decode bandwidth

- An eight-instruction decoder consuming four bytes per instruction needs 40 fetched bytes per cycle if only 80% of fetched bytes are useful.
- A micro-operation cache supplies previously decoded instructions without repeating decode. A hit still needs the right path prediction and enough delivery bandwidth.
- Covering a 12-cycle supply gap at six micro-operations per cycle takes 72 ready entries. An empty queue provides no protection regardless of its capacity.

## Speculative execution

- A predicted branch lets younger instructions execute before its direction is known. Recovery restores the correct fetch address, rename mapping and speculative history.
- A load may bypass an older store whose address is unresolved. If the store subsequently overlaps the load and changes its value, the load and affected consumers need replay.
- Squashing an instruction prevents it from committing its result. Cache fills and predictor updates can outlive the squash, leaving timing differences observable by later code.

## Out-of-order execution

- Register renaming gives each new destination a physical register. Readers keep the tag of their actual producer, so later writes to the same architectural name need not wait for them.
- The scheduler selects instructions with ready operands and available resources. The reorder buffer retires completed instructions in program order, so one old miss can block many completed results.
- At four dispatches per cycle, a 300-cycle retirement stall requires 1,200 free reorder entries to sustain dispatch. Concurrent misses can finish together without shortening that stall.

## Load and store execution

- A load obtains each overlapping byte from the youngest older store that writes it. Partial overlap can require merging data from several stores and the cache.
- A store can retire into a committed buffer before other cores observe the write. Its address, data and pending ordering obligations must survive subsequent pipeline recovery.
- At five instructions per cycle with 28% loads and a 36-cycle mean load lifetime, average load queue occupancy is 50.4 entries. Bursts can fill a 64-entry queue.

## Retirement and precise recovery

- A precise exception exposes older instructions’ effects while excluding younger speculative work. For a faulting load, the saved program counter identifies the instruction to retry after the fault is resolved.
- A physical register remains unavailable for reuse while a surviving mapping or recovery checkpoint can still reference its value.
- A late memory response can target a recycled destination. A generation tag distinguishes old requests only if it cannot wrap while an old response remains possible.

## Scheduling and replay

- A distributed scheduler shortens local selection paths, but free slots in one issue queue cannot absorb operations restricted to another queue.
- Speculative wakeup schedules a consumer before the producer returns. A missed load prediction requires canceling or replaying consumers that expected the unavailable value.
- With two issue slots per cycle and 12% of new loads replaying once, 1.8 new loads demand 2.016 slots per cycle. A larger queue merely delays backpressure.

[← Digital foundations](01_Digital_Foundations.md) · [Contents](README.md) · [CPU memory systems →](03_CPU_Memory.md)
