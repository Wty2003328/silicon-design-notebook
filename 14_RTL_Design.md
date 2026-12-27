# RTL design

[Contents](README.md)

## Register-transfer level design

- At each active edge, registers sample their next values. Combinational logic derives those values from current state and inputs.
- A missing assignment on a combinational path can infer a latch. An omitted update in a clocked process holds the register through that edge.
- Reset, flush and acceptance need a defined priority. If reset discards a command, the interface must prevent its sender from counting a successful transfer.

## SystemVerilog types and arithmetic widths

- Four-state signals preserve unknown and high-impedance values. A monitor that converts an unknown bit to two-state storage can silently record zero.
- Widening a signed byte of −1 directly to 16 bits gives `0xFFFF`, even for an unsigned destination. Concatenating the byte first makes the expression unsigned and gives `0x00FF`.
- Two unsigned bytes can sum to 510. Extending both to nine bits before addition preserves the carry for saturation or overflow detection.

## Simulation scheduling and process communication

- Blocking assignments update immediately within a process. If one clocked process writes a variable that another reads on the same edge, execution order can change the sampled value.
- Nonblocking assignments evaluate the right side now and schedule the update later. With `a <= b` and `b <= a`, each register receives the other’s previous value.
- A named event can fire before a listener starts waiting. A mailbox retains queued items and a bounded mailbox blocks a producer when full.

## Clock division and switching

- Toggling a register every N input periods divides frequency by 2N. Unequal rising and falling delays can distort the nominal 50% duty cycle at a receiver.
- Alternating division by four and five at 100 MHz produces 40 ns and 50 ns periods. A peripheral requiring 42 ns between starts still fails.
- An interlocked clock multiplexer disables the old branch before enabling the new one, each during its own low phase. Both clocks must run and the request must stay stable through handoff.

## Clock generation and distribution

- A phase-locked loop compares a reference with a divided oscillator output. With feedback division by 50 and no other division, a 50 MHz reference sets a 2.5 GHz target.
- Loop bandwidth affects how reference and oscillator noise reach the output. Frequency lock alone gives no bound on integrated jitter or residual spurs.
- A delay-locked loop adjusts delay to align edges at the reference frequency. Clock routing then adds branch delays that change the sampling margin between registers.

## Clock-domain crossings

- A two-flop synchronizer gives a sampled level time to settle. A 2 ns pulse can fall entirely between sampling edges 10 ns apart.
- A toggle encodes an event until the next change. Two toggles between samples can cancel, so closely spaced events need acknowledgment or a queue sized for the burst.
- In a dual-clock queue, registered Gray pointers change one bit per increment and require bounded bus skew. Delayed synchronization can keep empty asserted briefly after a write.

## Lint and crossing signoff

- Lint identifies structural risks such as unintended storage, multiple drivers and width loss. A passing simulation may never exercise the input that exposes them.
- Clock-domain crossing analysis traces source logic, synchronizer stages and downstream fanout. Independently synchronized control bits can reach a common decoder on different cycles.
- Reset-domain crossings can occur on one clock when a source resets while its receiver remains active. A waiver needs evidence that the receiver cannot consume the transition.

## Pipeline and arbitration design

- A pipeline register splits a long combinational path and adds a cycle of latency. Data, valid bits and control decisions need matching delays through stalls and flushes.
- Retiming redistributes existing registers across logic. Reset behavior, feedback paths and externally visible state constrain which moves preserve the design.
- Round-robin priority advances on accepted grants. Among four continuously requesting clients, at most three other grants intervene, but a bound in clock cycles also requires bounded receiver stalls.

## Flow control and queues

- A transfer occurs on an edge with both `valid` and `ready` asserted. During a stall the source holds `valid` and the pending payload stable.
- Registering backpressure can admit one extra item after the receiver stalls. A two-entry skid buffer stores it behind the blocked output and preserves order.
- Each credit authorizes one send. A slot freed at the receiver remains unavailable to the sender until its credit returns, so link latency affects the capacity needed for full throughput.

## Fixed-point arithmetic and memory behavior

- A signed fixed-point word with four fractional bits represents its integer code divided by 16. Widening intermediate products preserves precision until the specified rounding step.
- Round-to-nearest-even maps both 1.5 and 2.5 to 2. Saturation clamps an out-of-range result instead of wrapping through the opposite sign.
- A simultaneous read and masked write needs defined collision behavior. Updating the low byte of `0x1234` to `0xAB` must return `0x12AB` on a write-first port.

[← Power analysis and delivery](13_Power_Analysis.md) · [Contents](README.md) · [Verification →](15_Verification.md)
