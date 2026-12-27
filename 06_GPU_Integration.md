# GPU workloads and integration

[Contents](README.md)

## Mapping AI operators to GPUs

- Prompt processing multiplies many token rows by the same weights. Reusing each weight across rows increases arithmetic work per byte fetched from device memory.
- Generating one token for one sequence can require streaming the active weights for a single row. Batching compatible sequences shares this transfer until another resource limits throughput.
- Tiled attention computes score blocks and updates the output incrementally. Avoiding a full score matrix saves memory traffic, although individual input tiles may still be reloaded.

## GPU inference and serving

- Time to first token includes request preparation, queueing, prompt processing, sampling and delivery. Faster prompt kernels cannot remove a delay spent waiting for admission.
- The key and value cache stores attention state for earlier tokens. At 320 KiB per token, a 2,048-token sequence occupies 640 MiB before allocator overhead.
- A 40 GiB pool holds 64 such sequences only at fixed length. Reserving pages for generated tokens reduces safe admission below that limit.

## GPU performance diagnosis

- A request timeline separates time waiting behind other work from time executing kernels. Large prompt batches can delay token generation while keeping the GPU continuously busy.
- Estimated weight bytes divided by kernel time can understate physical memory bandwidth. Reloads and partially used sectors increase actual traffic.
- Few eligible warps and long waits on loads suggest a prefetch experiment. If bandwidth is already saturated, reducing transferred bytes offers more leverage than adding outstanding requests.

## GPU compilation and runtime execution

- A compiler can fuse matrix multiplication, bias addition and activation so intermediate values remain in registers. Changed rounding points or observable intermediate outputs can make this transformation invalid.
- The selected kernel assumes particular shapes, strides, alignment and workspace capacity. Runtime dispatch must enforce these assumptions or select another implementation.
- A dependency event can order a write in one stream before a read in another. The allocator can reuse the buffer after all users have finished.

## GPU serving schedules and cache ownership

- Continuous batching rebuilds the active request set between token steps. Limiting prompt work per step bounds the time that existing sequences wait behind a long prompt.
- Logical token positions map to physical key and value cache blocks. Requests can share an immutable prefix, while a branch needs private storage before modifying a shared tail.
- Speculative decoding writes tentative state. Verification commits the accepted prefix, and rejected blocks become reusable after outstanding device accesses finish.

## GPU serving verification and deployment

- A deployment couples the model, tokenizer, compiled kernels, packed weights and runtime versions. Incompatible layouts can produce incorrect output even when every kernel launches successfully.
- Request, batch, stream and allocation identifiers connect a wrong result to the command and buffer generation that produced it.
- A limited rollout compares output quality and requests meeting latency targets against the previous version. Retiring a version requires draining outstanding commands before releasing its memory.

## GPU core and tensor pipeline implementation

- Issue reserves an operand collector and records pending destinations before another instruction can consume those registers. Each operation carries its warp identity and active mask through execution.
- A matrix instruction distributes fragments across lanes and can expand into several internal operations. Accumulator precision and the mapping of lanes to elements determine the result.
- Pipeline latency sets the wait for a dependent result. The initiation interval sets how frequently independent operations can enter the pipeline.

## GPU memory and peer access implementation

- The coalescer records each active lane’s byte selection and groups compatible accesses into transactions. Returning sectors can arrive out of order, so each result must reach the correct lane.
- An instruction completes after all required lane accesses resolve. A fault or retry must preserve completed work without repeating visible side effects.
- Remote GPU access adds translation, link credits and destination queues. Exhausting credits can stall transfers even when local memory has spare bandwidth.

## GPU verification and hardware bring-up

- The launch descriptor supplies the entry point, thread geometry and resource requirements. A mismatch with the compiled kernel can corrupt execution before the first arithmetic result.
- One arithmetic warp isolates instruction delivery and writeback. Adding divergence, barriers and multiple warps separately exposes mask, synchronization and scheduling errors.
- A stalled kernel can leave several queues full. A snapshot of blocked warps, pending registers and outstanding memory operations reveals which completion would allow execution to resume.

[← GPU architecture](05_GPU_Architecture.md) · [Contents](README.md) · [NPU architecture →](07_NPU_Architecture.md)
