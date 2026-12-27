# System architecture and memory

[Contents](README.md)

## Shared resources and system performance

- A system on a chip can run a CPU, neural processor and display simultaneously. Demands of 80, 500 and 40 GB/s exceed a shared memory system delivering 600 GB/s.
- Reusing tensor data on chip can reduce neural processor traffic to 420 GB/s, bringing average utilization down to 90%.
- A long transfer can still empty the display buffer before the next refill. Reserving display service or limiting burst length bounds that interruption.

## Chiplet yield and physical cost

- Under a simple random-defect model, the probability of a defect-free die is $e^{-DA}$, where $D$ is defect density and $A$ is die area in matching units.
- Smaller chiplets let a manufacturer discard a defective piece while retaining the other good dies. The saving shrinks as the fabrication process improves.
- Package assembly can destroy already tested dies. The cost per usable package includes interface area, die testing, bonding and losses from assembly failures.

## Coupled system simulation

- A processor with eight outstanding read slots stops issuing when all eight are occupied. Memory completion frees a slot, so a slower controller also changes future request times.
- With all eight slots occupied and 20 million completions per second, Little’s law gives a mean read latency of 400 ns.
- A prerecorded request stream can ignore this feedback. More than eight unmatched requests from that processor would reveal a missing capacity constraint in the simulation.

## Full-chip performance and thermal modeling

- Shared-resource contention changes when operations finish and how much communication overlaps computation. A transfer that extends past the last independent computation adds time to the critical path.
- Power depends on event rates, clock activity and leakage. Junction temperature rises with dissipated power, and higher temperature can increase leakage.
- A thermal governor can reduce frequency during a sustained burst. The slower clock changes completion times and activity rates, so a fixed-frequency model can overestimate sustained throughput.

## DDR memory controllers

- A dynamic memory bank holds an active row in its sense amplifiers. A request to another row must close the current row and activate the new one before accessing its columns.
- The controller can issue commands to other banks while one waits for timing constraints. Enough independent requests keep the shared data bus busy.
- Prioritizing ready row hits improves locality but can delay older misses. An age threshold limits how long those misses yield to newer traffic.

## DRAM signaling and training

- At 6,400 million transfers per second, adjacent data symbols are only 156.25 picoseconds apart. Differences in package and board delays shift the sampling window of each bit.
- Training sweeps delay settings to find where known patterns read correctly. A shared sampling delay must lie inside every bit’s passing window.
- If individual windows span 65 picoseconds and their centers differ by 50 picoseconds, only 15 picoseconds remain in common. Per-bit adjustment can recover margin against temperature drift.

## Memory scheduling and address mapping

- Address mapping selects the channel, bank and row for each transfer. A regular stride that skips all bank-select bits can repeatedly close and reopen rows in one bank.
- Mixing higher address bits into the bank index can spread that stride across banks. Activations are still limited by timing rules shared across the device.
- Batching writes reduces bus direction changes but delays urgent reads. A batch limit bounds this delay even when new writes keep arriving.

## DRAM simulation and measurement

- A memory simulator translates each address into channel, rank, bank and row. Bank state determines the required commands, and timing constraints determine when each command becomes legal.
- A stride that repeatedly changes rows in one bank can leave the data bus idle. Comparing command traces under two address mappings reveals whether requests spread across banks.
- Delivered bandwidth equals completed payload bytes divided by elapsed time. A request generator without backpressure can create delays that a real processor could never sustain.

## System atomics and exclusive access

- An exclusive load establishes a reservation. A conflicting write to the monitored region can invalidate it, causing the conditional store to fail even when the target word itself is unchanged.
- A frequently modified counter can force cache ownership to migrate between processors. Performing the update at the node responsible for that address avoids repeated line transfers.
- Private counters remove contention when readers can wait for a sum. They cannot provide each writer with the previous value of one globally ordered counter.

## AMBA bus protocols

- The Advanced Peripheral Bus (APB) uses setup and access phases for simple registers. The Advanced High-performance Bus (AHB) pipelines address and data phases for successive transfers.
- The Advanced eXtensible Interface (AXI) separates read addresses, read data, write addresses, write data and write responses. Each channel transfers when valid and ready are both asserted at a clock edge.
- With 40 cycles of waiting and 16 cycles of data, each read occupies a slot for 56 cycles. Starting one burst every 16 cycles needs at least four slots.

## AXI transfers and low-power handshakes

- In an incrementing AXI burst with an unaligned start, the first beat covers only the remainder of its aligned transfer unit. Subsequent addresses follow the transfer alignment.
- Writing six bytes from `0x1005` in two-byte units requires four beats. Byte strobes enable one, two, two and one bytes respectively, preserving neighboring data.
- A low-power Q-Channel request asks a device to stop activity. The device can deny the request while work remains or accept after reaching a safe state.

[← NPU workloads and integration](08_NPU_Integration.md) · [Contents](README.md) · [Interconnects and I/O →](10_Interconnects.md)
