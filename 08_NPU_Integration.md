# NPU workloads and integration

[Contents](README.md)

## Mapping AI graphs to NPUs

- A compiler selects a supported shape, tensor layout and execution schedule for each graph region. Unsupported operators can force transfers and synchronization at processor boundaries.
- Padding 300 tokens to 512 retains about 59% useful projection work. A dense attention score matrix retains only 34% because both dimensions grow.
- A 320-token profile raises that score fraction to about 88%. Additional profiles can reduce padding but split available requests into smaller batches.

## NPU inference and serving

- Cold startup includes reading model files, packing weights, loading executables and warming the device. A warm request can reuse this resident state.
- If a decode step reads the weights once for $B$ sequences and emits one token per sequence, each token accounts for $1/B$ of those bytes. Each sequence still needs its own attention state.
- Transferring 2 GiB of attention state at 50 GB/s takes about 43 ms before setup. Emitting the first token locally can shift the visible transfer delay to the second token.

## NPU profiling and performance limits

- When each unit can issue one multiply-accumulate per cycle, useful utilization equals the required multiply-accumulates divided by the product of unit count and elapsed cycles.
- At each memory interface, useful operations per byte times maximum sustainable bandwidth gives a throughput bound. Repeated scratchpad reads can limit execution even when external bandwidth remains available.
- Combining small inputs that share weights can reduce repeated array fill time. Waiting for those inputs adds queueing delay to the earliest request.

## NPU compiler and executable format

- The compiler converts graph regions into commands, packed constants, buffer assignments and dependency events. The executable records supported shapes, precision, resource bounds and target versions.
- A shape guard checks whether an input fits the selected plan. An uncovered shape requires a compatible fallback, a new plan or rejection before dispatch.
- Runtime relocation fills approved addresses. Load-time validation checks memory ranges and command dependencies so an incompatible executable cannot silently reuse a different scratchpad layout.

## NPU serving schedules and persistent state

- The scheduler selects a compiled profile whose shape, layout and precision constraints cover the batch. A wider profile accepts more requests but may execute more padding.
- Admission accounts for temporary workspace and persistent attention state separately. Reserving space for another cache block allows active sequences to progress even when new admissions stop.
- Cancellation discards a request’s result. Its cache blocks remain allocated until all readers and transfers finish, preventing a late write from corrupting another request.

## NPU serving verification and deployment

- Comparing intermediate tensors before and after each compiler transformation localizes errors in layout, rounding or fusion. Final model quality also matters when reduced precision changes individual values.
- A request identifier links the selected executable and profile to device commands, memory transfers and returned tokens. Sequence and generation numbers distinguish reused slots.
- A limited rollout exposes profile-specific latency or quality regressions. Rollback redirects new work while existing requests finish with their original executable and state layout.

## NPU command and arithmetic implementation

- A matrix command specifies operand locations, dimensions, strides, precision and accumulation behavior. Processing elements use validity masks to prevent padded lanes from updating real outputs.
- Accumulating 1,024 products of two signed eight-bit values can reach $2^{24}$ when both operands are −128. A signed accumulator needs at least 26 bits for that case.
- The placement of rounding, saturation and output conversion affects the result. A bit-accurate reference must reproduce the hardware’s sequence of operations.

## NPU scratchpad and transfer control

- A direct memory access engine tracks outstanding transfers by identifier. At 64 outstanding requests of 128 bytes each and 200 ns latency, concurrency caps bandwidth at 40.96 GB/s.
- A scratchpad allocation records its bank mapping, owner, producer and remaining consumers. Two independent buffers can reuse the same addresses when their live intervals do not overlap.
- A completion identifies the slot and its generation. An old completion cannot release a new buffer if the generation never wraps while older transfers remain outstanding.

## NPU verification and hardware bring-up

- A high-level model defines the intended operator. A bit-accurate reference captures quantization and accumulation, while a cycle model predicts stalls and completion timing.
- A no-operation command isolates host submission and completion. A known-pattern copy then isolates transfer and addressing faults before matrix execution introduces arithmetic state.
- Correct full tiles alongside incorrect edge tiles point to masks, bounds or strides. Errors appearing only with overlapped tiles suggest premature buffer reuse or a missing event dependency.

[← NPU architecture](07_NPU_Architecture.md) · [Contents](README.md) · [System architecture and memory →](09_SoC_and_Memory.md)
