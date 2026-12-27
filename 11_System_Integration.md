# System integration

[Contents](README.md)

## AI serving across heterogeneous chips

- An operator taking 200 microseconds on a GPU and 80 on a neural processor saves 120 microseconds of computation when offloaded. A 161-microsecond transfer round trip erases that saving.
- Keeping the intermediate tensor on the neural processor lets two such operators share one round trip. The chain then takes 321 microseconds versus 400 on the GPU.
- Placement depends on tensor lifetime and the location of the next consumer. Returning every intermediate to the original processor defeats this reuse.

## Tensor traffic and chiplet placement

- A tensor can cross several boundaries during one inference phase. Local memory reads, transfers through the on-chip network and die-to-die messages each consume capacity at a different interface.
- At 0.5 TB/s, transferring 20 GB between dies needs at least 40 ms. A new partition moving 60 GB raises that bound to 120 ms without changing the arithmetic.
- Placing successive operators with their intermediate tensor can remove crossings. Overlapping communication with independent work hides some waiting but still consumes link bandwidth.

## Serving capacity and queueing delay

- At a single first-come, first-served resource, 40 requests per second and 20 ms mean service imply 80% utilization. Waiting time also depends on service variability.
- With Poisson arrivals and constant service, mean queueing time is 40 ms. Exponential service with the same mean doubles the wait to 80 ms.
- Including service, mean response rises from 60 to 100 ms. Breaking long prompt jobs into smaller scheduling units can reduce blocking at the cost of extra dispatches.

## AI platform control and placement

- A placement controller filters devices by executable compatibility, health and available memory. A model split across devices also requires a group with adequate connectivity and communication buffers.
- Reserving the whole group atomically prevents a failed placement from holding devices that cannot run a complete replica. Model loading and warm-up precede admission to the serving pool.
- Routing updates carry a generation number. Removing a worker stops new assignments while existing requests drain or transfer their state.

## Distributed inference state transfer

- Moving a sequence between workers requires the destination to reserve compatible storage for its attention keys and values. The source freezes or versions the transferred range before copying.
- The destination verifies the layout, byte counts and checksums before declaring readiness. A coordinator then commits the change of ownership.
- A timeout before commit leaves the source authoritative. After commit, recovery follows the destination, and the old storage remains allocated until outstanding readers finish.

## AI platform reliability and deployment

- A retry can repeat an operation whose acknowledgment was lost. Committing the result and its request identifier together lets the receiver recognize retries without repeating the operation.
- Injecting a worker crash immediately before and after a state transfer commits exposes ownership errors. Recovery must leave exactly one worker authorized to modify the transferred state.
- A limited release compares quality, error rates and latency against a validated version. Failed checks stop promotion while affected workers drain.

## System address maps and memory integration

- Address decoding selects a target and its memory attributes. Combining adjacent writes may be valid for ordinary memory but can change the behavior of a device register with side effects.
- A width-converting bridge tracks byte masks, transaction identifiers and remaining responses. It must account for every required downstream operation before reporting successful completion.
- A strided copy of 32 rows with 64 useful bytes and 128-byte source spacing transfers 2 KiB. Advancing the destination by 64 bytes packs the rows together.

## Device and chiplet integration

- An input-output memory management unit translates device addresses and enforces access permissions. Bridges must retain the requester identity needed to select the correct translation context.
- A link delivering 200 GB/s with a 500 ns response time requires 100,000 bytes in flight, or at least 391 outstanding 256-byte requests.
- A 32 KiB buffer held until final response caps that path near 65.5 GB/s. Additional request identifiers cannot compensate for the missing buffer space.

## Full-chip integration and bring-up

- Boot depends on stable power, clocks and a reachable instruction store. Firmware can train external memory only after the processor can fetch code through an already functioning path.
- A first-error record preserves the failing address, transaction identity and timestamp. An error marker traveling with unreliable data identifies downstream results that may also be invalid.
- A local reset must stop new traffic and resolve outstanding requests. Changing the transaction generation prevents late responses from being mistaken for new completions.

[← Interconnects and I/O](10_Interconnects.md) · [Contents](README.md) · [Low-power design →](12_Low_Power_Design.md)
