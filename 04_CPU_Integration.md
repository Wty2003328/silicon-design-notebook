# CPU workloads and integration

[Contents](README.md)

## AI inference serving on CPUs

- Time to first token includes request queuing, tokenization, prompt processing and generation of the first output. Faster matrix arithmetic helps only the portions of this path that use it.
- Prompt processing can reuse weights across many input tokens. Autoregressive decoding must wait for each preceding token, which limits parallelism within one request.
- Batching several requests lets one weight read support more output tokens. Waiting to fill a batch can increase response latency even as total tokens per second rise.

## AI operators on CPU hardware

- A matrix multiplication kernel holds an output tile in registers while accumulating partial products. Larger tiles increase operand reuse until register spills introduce extra memory traffic.
- Four-bit weights reduce raw storage to half a byte per parameter. Scales, padding and unpacking consume additional bandwidth or execution cycles, limiting the gain from compression.
- Attention reads cached keys and values from earlier tokens. Grouping query heads that share a key-value head can prevent repeated reads of the same cache lines.

## Profiling AI workloads

- A kernel’s throughput ceiling is the smaller of compute capacity and sustainable bandwidth times useful operations per byte. The byte count and bandwidth must refer to the same memory interface.
- Streaming seven billion four-bit weights once per token at 200 GB/s takes at least 17.5 ms per token before metadata and other traffic.
- At fixed batch size, longer contexts increase attention traffic while the weight matrices stay the same size. Measuring bytes per token against context length helps separate these costs.

## AI execution plans and kernels

- A tensor view describes a shape and strides over existing storage. Overlapping views can let an apparently separate output overwrite a still-live input.
- Kernel dispatch checks instruction support, data layout, alignment, precision and workspace before selecting a fast implementation. A kernel tuned for one shape may perform poorly on another.
- Packing weights arranges them in the order a kernel consumes them. Retaining packed copies on multiple processor sockets reduces remote reads at the cost of memory capacity and loading time.

## Inference scheduling and request state

- Admission accounts for growing attention state, temporary buffers and output queues. A request that fits during prompt processing can still exhaust memory as generation continues.
- Splitting a long prompt into chunks lets the scheduler interleave active decoding requests. Smaller chunks reduce waiting between tokens but can reduce arithmetic efficiency.
- Cancellation changes the request generation so late completions cannot publish stale tokens. Buffers still referenced by running tasks remain allocated until those tasks release them.

## Inference verification and deployment

- A release binds model weights to a tokenizer, numerical configuration and compatible execution plan. A tokenizer change can alter outputs even when the weight files are identical.
- Comparing intermediate tensors against a reference isolates the first numerical divergence. End-to-end quality tests determine whether the accumulated error changes application behavior.
- A staged rollout sends limited traffic to a warmed version while existing requests retain their original state format. Rollback requires compatible cached state, an explicit migration or draining the old requests.

## Implementing a CPU execution core

- Each fetched instruction needs an identity that survives queueing and distinguishes it from later work at the same address. Redirects invalidate younger identities across pipeline stages.
- At four committed instructions per cycle and 45 cycles of average residence, useful work occupies about 180 reorder entries if each instruction uses one entry. Wrong-path allocations require additional capacity.
- Recovery must restore the rename map and physical register ownership together. Reclaiming a still-live register lets a later write corrupt an older instruction’s source.

## Implementing a CPU memory subsystem

- A nonblocking cache records each outstanding line miss and its waiting consumers. A second load to that line can join the existing request if the entry has space.
- At 0.25 new misses per cycle and 80 cycles per request, 20 tracking entries are occupied on average. Extra entries help only when allocation stalls limit progress.
- Evicting a dirty line transfers responsibility for its data to a writeback buffer. Incoming coherence probes must still find the newest bytes before the writeback completes.

## CPU integration and bring-up

- Reset release requires valid power and sufficient clock edges for local synchronizers. A processor fetching before its interconnect and boot memory are ready can stall on its first request.
- Halting instruction retirement for debug can leave coherence requests outstanding. Gating every clock at that point can strand a response needed by another core.
- A retirement trace records each committed instruction and its architectural effects. Comparing it with a reference locates the first visible divergence, which can precede a software failure by many cycles.

[← CPU memory systems](03_CPU_Memory.md) · [Contents](README.md) · [GPU architecture →](05_GPU_Architecture.md)
