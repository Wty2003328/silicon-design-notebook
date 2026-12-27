# GPU architecture

[Contents](README.md)

## GPU workload limits and design trade-offs

- Arithmetic intensity divides useful operations by bytes crossing a particular memory interface. At 10 operations per byte and 3 TB/s, memory limits throughput to 30 trillion operations per second.
- Moving 400 GB takes at least 133 ms at that rate. Doubling arithmetic capacity leaves this bound unchanged.
- Low bandwidth alongside many partially used memory transactions points to data layout. Adjacent lane addresses can reduce transferred bytes per useful result.

## GPU power, area and timing

- Adding tensor pipelines increases demand on register banks, operand collectors and shared memory. A bottleneck in any of these paths can leave the new arithmetic units idle.
- If operand supply limits issue to the old peak, raising utilization from 85% to 100% gives at most 1.18× the original work per cycle.
- A 4% clock reduction from additional routing cuts that gain to about 1.13×. Energy per completed kernel includes power consumed by the wider operand paths.

## GPU simulation and validation

- Execution-driven simulation runs the device program and can generate different control paths or memory addresses when timing changes affect execution.
- A trace captures the compiled instructions, active lanes and addresses of one run. Replaying it can test a cache change, but a new compiler schedule requires a new trace.
- Matching runtime can conceal excess instructions offset by optimistic memory latency. Instruction counts, transaction counts and stall cycles isolate these errors.

## GPU execution architecture

- A streaming multiprocessor shares instruction issue across a group of threads called a warp. An active mask determines which lanes update architectural state.
- When two equal-length branch paths execute separately, each lane contributes useful work on only one path. Half the available lane slots do useful work during the split.
- Switching to another ready warp can cover a memory wait. It cannot recover the inactive lane slots of an instruction already issued.

## Warp scheduling and occupancy

- Occupancy is the fraction of hardware warp slots occupied by resident warps. Register allocation, shared memory and block limits determine how many blocks fit together.
- A resident warp can wait for an operand or barrier. The scheduler can issue only an eligible instruction to an available pipeline.
- When shared memory and registers both limit residency to four blocks, reducing register use alone admits no fifth block and may introduce spill loads.

## Register banks and operand collectors

- A scoreboard tracks outstanding register writes. A consumer waits until its source operands are available, preventing it from reading stale values.
- An operand collector holds an instruction while its register reads compete for bank ports. Distinct words in one bank may require several cycles even when all values are ready.
- At two instructions per cycle and three cycles per collection, six collectors are occupied on average. Bursty bank conflicts can require additional entries to sustain issue.

## Thread synchronization and asynchronous pipelines

- Independently scheduled lanes can reach a shared-memory exchange at different times. An explicit synchronization operation orders the participating threads before they read one another’s data.
- An asynchronous copy allows arithmetic on one tile while another arrives. The producer must wait for the last reader before overwriting a buffer.
- A 900-cycle transfer latency at one tile every 300 cycles requires three transfers in flight. A tile still being consumed may require another buffer.

## GPU memory transactions and shared memory

- A coalescer groups lane loads by memory sector. Thirty-two adjacent four-byte loads use four aligned 32-byte sectors, or five when the first address shifts by four bytes.
- Five sectors deliver 128 useful bytes from 160 transferred bytes. Cache reuse can reduce the traffic that reaches external memory.
- With 32 shared-memory banks indexed by word number modulo 32, a column stride of 32 words targets one bank. Padding the stride to 33 distributes accesses across all banks.

## High-bandwidth memory

- High bandwidth memory stacks expose many parallel channels. Multiplying data pins by transfers per second per pin gives peak bit rate before refresh, command spacing and direction changes.
- At 600 GB/s and a 200 ns round trip, 120,000 bytes must be in flight on average. With 128-byte transactions this requires at least 938 slots.
- A stride can concentrate requests on one channel. Extra queue space elsewhere cannot relieve that channel’s congestion.

## GPU atomics and synchronization

- An atomic increment preserves each update to a shared counter. A separate payload needs release and acquire ordering at a scope that covers both producer and consumer.
- When many lanes increment one address, a warp can combine their increments and send a single atomic update. The returned base plus each lane’s rank assigns distinct positions.
- Floating-point atomic additions can occur in different orders. Bitwise reproducibility requires a defined accumulation order or an exact representation with proven range.

## Multi-GPU communication and scaling

- A ring all-reduce partitions a buffer, reduces chunks across participants and distributes the results. Each of $p$ GPUs sends $2(p-1)/p$ times the original buffer size.
- With eight GPUs and a 4 GiB buffer, each sends 7 GiB. At 100 GB/s this takes at least 75 ms before additional startup costs.
- Only communication that delays dependent work extends the step. Smaller chunks can start earlier, but each additional transfer incurs startup overhead.

## GPU simulator timing models

- GPGPU-Sim models warp issue, execution pipelines and memory contention. Accel-Sim can feed a timing model with a trace of native instructions captured on a GPU.
- Counting warp instructions per cycle gives each instruction the same weight regardless of active lanes. Equal issue rates can therefore represent very different amounts of useful work.
- A coalescer request can hit in cache. External bandwidth comes from bytes transferred at the memory controllers divided by elapsed time.

[← CPU workloads and integration](04_CPU_Integration.md) · [Contents](README.md) · [GPU workloads and integration →](06_GPU_Integration.md)
