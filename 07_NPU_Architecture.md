# NPU architecture

[Contents](README.md)

## NPU workload mapping and design trade-offs

- Multiplying matrices of shape $M\times K$ and $K\times N$ requires $MNK$ multiply-accumulates. Counting a multiply and an addition separately gives $2MNK$ operations.
- A 96-row output uses 75% of a 128-row array in one pass. A 64-row array averages the same utilization across two passes.
- The larger array can finish sooner only if the memory system feeds the extra active rows. Actual layer shapes determine how often that advantage applies.

## NPU power, area and timing

- A matrix array consuming 128 one-byte activations and 128 one-byte weights each cycle needs 256 GB/s at 1 GHz before output traffic.
- Eight banks delivering 32 bytes each per cycle meet that demand only with conflict-free reads. Simultaneous refills and output writes need additional ports or separate cycles.
- Larger on-chip memory can reduce external transfers, but longer wires and slower bank access can lower the clock. Elapsed layer time reflects both effects.

## NPU simulation and cycle accounting

- Multiplying two square matrices of side 512 requires 134,217,728 multiply-accumulates. An array of 16,384 units performing one each per cycle needs at least 8,192 cycles.
- When every weight tile adds 256 cycles for array fill and drain, 16 tiles extend the schedule to 12,288 cycles even without memory stalls.
- A stalled array and a partially filled array both lose useful work. Per-layer stall counts distinguish delayed operands from time spent propagating data across the array.

## NPU accelerator architecture

- A neural processing unit issues commands for whole tensor tiles. Local processing elements reuse operands across multiple multiply-accumulates, spreading instruction and control costs over many operations.
- A scratchpad holds explicitly placed inputs, weights and partial sums. A transfer engine moves the next tile while arithmetic proceeds on the current one.
- Keeping weights resident saves repeated fetches. If that choice forces partial sums into external memory, total movement and energy can still increase.

## Systolic arrays and vector dataflows

- In a systolic array, adjacent processing elements pass operands along rows and columns. Staggered arrival times align the inputs for each multiplication.
- A fully occupied $R\times C$ array with local output accumulation and reduction length $K$ takes about $K+R+C-2$ cycles per isolated tile. Short reductions spend a larger fraction filling and draining.
- Vector engines handle irregular tails and elementwise operations. Sending a thin edge tile to a vector engine can avoid an almost empty array pass.

## Transformer and attention engines

- Attention forms query and key scores, normalizes each row with softmax and combines the resulting probabilities with values. Matrix products and row reductions use different execution resources.
- Online softmax tracks a running maximum, normalization sum and weighted value sum. A higher maximum requires rescaling earlier contributions before adding the next tile.
- If the matrix engine emits two rows per cycle and normalization consumes one, the queue grows by one row per cycle. A deeper queue only postpones the stall.

## Dynamic sparsity and mixture of experts

- Sparse execution replaces some arithmetic with index decoding, routing and merging. A tile completes when its busiest processing group finishes, so the distribution of nonzero values matters.
- A mixture-of-experts router can send each token to two of 64 experts. For 4,096 tokens that gives 8,192 assignments, averaging 128 per expert.
- An expert receiving 230 assignments overflows a 160-slot buffer by 70. Preserving every assignment requires extra capacity or another dispatch round.

## Tensor tiling and data movement

- A square matrix tile of side $T$ with double-buffered eight-bit inputs and one four-byte accumulator per output needs $8T^2$ bytes before alignment and metadata.
- Doubling the tile side quadruples that storage. In a square matrix product without reuse across output tiles, it halves input traffic because each loaded value serves twice as many products.
- Fusion removes an intermediate write and read but increases simultaneous storage demand. Smaller tiles or spilled partial sums can erase the traffic saving.

## Quantization and sparse compression

- An affine quantizer represents a real value as $s(q-z)$ using integer code $q$, scale $s$ and zero point $z$. Nearest rounding limits error to half a step before clipping.
- In 16 groups of 16 one-byte values, keep eight per group. Four-bit positions within each group cost 64 bytes. The 128 retained bytes plus positions and an eight-byte header total 200 bytes.
- If each block starts on a new 64-byte boundary and transfers use whole 64-byte units, both formats need four transfers. Packing adjacent blocks can recover bandwidth savings.

## Decoupled memory access and execution

- Independent load, matrix, vector and store engines can process different tiles simultaneously. A dependency event releases an operation only after its inputs become available.
- The longest stage limits steady throughput when engines are independent. If loads take 420 cycles and stores take 220 on a shared engine, that engine needs at least 640 cycles per tile.
- A buffer stays allocated through its final read or transfer. Recycling it early can overwrite data while a store is still draining.

## NPU host interface and memory visibility

- The host writes a command descriptor before notifying the accelerator through a doorbell register. Required memory barriers and cache maintenance depend on whether the device shares coherent memory.
- An idle matrix engine does not imply a host-visible result. If visibility arrives at cycle 1230, a transfer ending at cycle 1200 cannot justify an earlier host completion.
- Saving 8 MiB at 100 GB/s takes about 84 microseconds. A 10-microsecond scheduling quantum favors preemption at boundaries with less live state.

## Accelerator simulators and energy models

- Timeloop explores loop order, tiling and storage placement. The resulting counts of reads, writes and arithmetic operations provide inputs to an energy model such as Accelergy.
- SCALE-Sim models the progress of work through an array. Access traces reveal whether bank conflicts or delayed refills interrupt the intended schedule.
- If 1,024 cycles of useful arithmetic occupy 2,048 scheduled cycles within a 3,277-cycle run, useful array utilization is about 31%, although the schedule occupies 62.5% of elapsed time.

[← GPU workloads and integration](06_GPU_Integration.md) · [Contents](README.md) · [NPU workloads and integration →](08_NPU_Integration.md)
