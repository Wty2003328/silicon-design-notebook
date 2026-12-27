# Digital foundations

[Contents](README.md)

## CMOS circuits and delay

- A CMOS inverter uses a p-channel transistor to charge its output and an n-channel transistor to discharge it. A larger load takes longer to switch at the same drive current.
- Switching power is approximately $\alpha C V^2 f$, where $\alpha$ counts rising transitions per cycle. Lower voltage saves energy per transition but reduces drive current and timing margin.
- Wire resistance and capacitance both grow with length. Doubling an unbuffered uniform wire can quadruple its distributed delay, making repeater placement as important as gate sizing.

## Logic and storage elements

- A two-input multiplexer can implement a Boolean function of $x$ and other inputs. Its data inputs give the results for $x=0$ and $x=1$, and $x$ selects between them.
- A transparent latch passes data throughout its open phase. A flip-flop samples around a clock edge, with setup and hold constraints on either side.
- A synchronous channel transfers data on an edge with both `valid` and `ready` asserted. While stalled, the sender holds the payload and `valid` stable.

## Adders and multipliers

- Each adder bit either generates a carry, propagates the incoming carry or kills it. A prefix tree combines these decisions in logarithmic depth at the cost of more wiring.
- Radix-4 Booth recoding examines overlapping three-bit windows and selects zero, the multiplicand or twice the multiplicand, with either sign. Negative partial products require sufficient width for negation.
- A carry-save compressor reduces three operands to a sum and a shifted carry. Only the final two rows need a full carry-propagating addition.

## Floating-point arithmetic

- Floating-point addition aligns exponents by right-shifting the significand of the operand with the smaller exponent. A sticky bit records whether any discarded bit was one.
- Under round-to-nearest-even, an exact midpoint selects the neighbor with an even least significant bit. A rounding carry can force another exponent increment.
- Fused multiply-add rounds once after adding the full product to the third operand. Near cancellation, separate multiplication can discard the only bits that would survive the subtraction.

## SystemC and transaction-level modeling

- SystemC methods writing `sc_signal` schedule updates after evaluation. Two methods triggered by the same edge can swap values because each reads the previous state.
- A blocking transaction returns a completed result and may annotate elapsed time. Nonblocking request and response phases expose arbitration and overlap between outstanding transfers.
- Temporal decoupling lets a model run ahead of the simulation kernel. Larger synchronization intervals reduce host overhead but can delay observation of an interrupt relative to a polling loop.

## Memory cells and arrays

- Two cross-coupled inverters store one SRAM bit. Hold static noise margin is the largest sustained DC disturbance the cell tolerates without changing that bit while the word line is inactive.
- A read develops a bitline voltage difference $\Delta V$ in roughly $C_{\mathrm{BL}}\Delta V/I_{\mathrm{cell}}$. Shorter columns reduce bitline capacitance at the cost of more peripheral circuits.
- DRAM stores charge that leaks away. Refresh blocks some accesses, and shorter, more frequent refresh operations can reduce the longest pause while increasing total blocked time.

## Fixed-point signal processing

- With $n$ fractional bits, adjacent values differ by $2^{-n}$. Rounding to nearest limits error to half a step when the rounded result is representable.
- For a finite impulse response filter with input magnitude bounded by $X$, the output magnitude is at most $X\sum_k |h_k|$, where $h_k$ are the coefficients. Accumulator sizing must include the positive endpoint.
- Rounding inside a recursive filter can sustain oscillations after the input goes to zero. Extra state precision shrinks the residual but does not guarantee decay.

[Contents](README.md) · [CPU execution →](02_CPU_Execution.md)
