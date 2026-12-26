# Lab 1 · Can a stalled link lose a word?

[Home](../README.md) · [Course](../Start_Here_Learning_Path.md) · [Flow control](../03_Frontend_RTL_and_Verification/15_Flow_Control_and_FIFOs.md)

A pipeline crosses a long wire. The receiver can stall on any cycle. The timing engineer wants to cut the combinational path from the receiver’s readiness to the sender. Your job is to preserve order and sustain one byte per clock when the receiver runs continuously.

## 1. Specify what counts

Use one rising-edge clock. A source transfers a byte only when valid and ready are both high just before that edge. While stalled it holds the same valid byte. An active-low reset clears both slots and cancels pending traffic. Start traffic only after reset is released. Reset distribution and analog recovery/removal checks are outside this lab.

Sketch a one-slot design. If it accepts only while empty, transfer and refill alternate. If it accepts while draining, the decision depends on the current receiver readiness. **Add a spill slot** so the input can depend entirely on local registered state.

## 2. Predict the trace before opening the RTL

Cover columns 3–5. After edge 2, which word can the receiver see? Can the sender withdraw C on edge 3?

![Where A, B and C reside before and after each handshake](../figures/timing/buffer.svg)

A remains at the output. B occupies the spill slot. Both slots are full before edge 3, so C has to wait even though A leaves on that edge. At edge 4, B leaves as C enters. The output order is A, B, C.

**Invariant.** Between resets, accepted inputs minus accepted outputs equals the number of occupied slots. Check that the count stays between zero and two. Count alone cannot distinguish A,B from B,A, so also compare the oldest byte.

## 3. Inspect two implementations of the same contract

Read [the RTL](skid_buffer.sv). Locate the assignment to `s_ready` and verify it reads only registered state. Then read [the independent queue checker](scoreboard.sv). It derives the expected front byte and occupancy from accepted transfers without reading either internal slot.

For a paper check, trace all five edges through both implementations. For the automated checks, use Yosys with ABC installed and run these commands inside `lab`.

```sh
yosys -s check.ys
yosys -s synth.ys
yosys -s factor.ys
```

| Experiment | Reference result from Yosys 0.72 | Boundary |
|---|---|---|
| [Bounded queue check](check.ys) | SAT found no counterexample to `ok` at steps 2–10 after reset at step 1 | One clock, binary values, sampled reset model. Input and output controls are free. No unbounded proof or guarantee of eventual service. |
| [Generic synthesis](synth.ys) | 18 enabled storage bits, 8 muxes, 5 AND, 3 OR and 3 NOT cells | Two bytes and two valid bits explain the storage. Generic cell counts may vary with the tool version. |
| [Boolean factoring](factor.ys) | Two equivalence queries pass. ABC maps three primitive gates to two. | A separate combinational experiment. No library delay or physical area was measured. The script writes `mapped.v` in the current directory. |

The first script converts the asynchronous reset to a sampled model for this check. The reference compares every valid output, including while stalled. It does not constrain the source to hold an unaccepted offer, so the property deliberately speaks only about accepted bytes.

**Negative test.** In a scratch copy of the RTL, replace the spill capture assignment `skid_valid <= 1'b1` with `skid_valid <= 1'b0`. Rerun the first command. A second accepted byte can disappear during a stall. Find the earliest disagreement in readiness or data. In the reference negative run the first failed comparison was at step 4. Two zero bytes had been accepted and neither had left. The expected queue was full, while the broken implementation still asserted readiness. Revert the edit before continuing.

## 4. Take the design to review

1. **Synthesis.** Explain all 18 storage bits. Use [the gate example](../04_Synthesis/01_Synthesis_and_Optimization.md) to explain why a smaller circuit may miss timing.
2. **Timing.** For a 1,000 ps period, zero skew, 80 ps clock-to-Q, 720 ps data delay, 80 ps setup and 50 ps uncertainty, setup slack is 70 ps. If routing adds 100 ps, it falls to −30 ps. For 90 ps earliest arrival and an 80 ps hold boundary, hold slack is +10 ps. These are illustrative inputs. Check [both inequalities](../06_Signoff/01_STA.md).
3. **Power.** The RTL writes the data register even when its value will be invalid. Try suppressing that update when the buffer empties. Check equivalence under the valid mask and compare toggles for a fixed idle-heavy trace. Account for the new enable logic.
4. **Physical design.** Check that the implemented input-ready path still starts at a local flop. Request post-route timing, activity coverage and reset checks before claiming closure.
5. **Bring-up.** Send a tagged sequence under controlled stalls. Compare accepted counts and byte order. Capture the first divergence, clock mode and reset history.

Submit a one-page decision with the trace, checker result, synthesis counts, assumptions and the evidence still missing. A design reviewer should be able to reproduce each claim from the named artifact.
