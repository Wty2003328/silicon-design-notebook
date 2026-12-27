# Verification

[Contents](README.md)

## Constrained random verification

- Transaction classes group fields, constraints and operations. A derived transaction can restrict burst lengths while reusing the same driver.
- With one legal short packet and seven legal long packets, uniform sampling across all eight gives a short packet only one time in eight on average.
- Forcing a long burst tests whether the constraints permit it. Comparing generated and accepted lengths helps distinguish sampling bias from driver filtering or backpressure.

## Assertions and coverage

- A clocked implication can pass vacuously when its trigger never occurs. Separate coverage of the trigger and the complete sequence distinguishes inactivity from a checked response.
- Requests at cycles 4 and 5 with one-to-two-cycle deadlines share cycle 6. One untagged response there can satisfy both assertions, so one-to-one service needs accounting by queue or identifier.
- Code coverage records executed structures. Functional coverage records selected behaviors, while a checker determines whether their results are correct.

## UVM testbench architecture

- In UVM, the Universal Verification Methodology, a sequencer delivers transaction requests to a driver. The driver converts them to interface activity and signals completion.
- A passive agent keeps its monitor when the integrated controller takes over driving the bus. Publishing only accepted transfers avoids counting the same request repeatedly during stalls.
- A scoreboard that queues two handles to one mutable transaction may later see the second address twice. Publishing a fresh object or clone preserves each transfer.

## Verification planning and closure

- A verification plan ties each requirement to a stimulus, a checker and a measurable coverage point. Hitting a bin alone does not demonstrate correct behavior.
- An empty bin can reflect missing stimulus, an incorrect sampling edge or an unreachable condition. A trace at the sampling edge distinguishes the first two.
- A smaller set of seeds can reproduce all measured coverage while losing previous failure cases. Retaining bug reproducers and rotating fresh traffic preserves checks beyond the measured bins.

## Formal verification and equivalence

- Bounded model checking searches for allowed counterexamples through a chosen depth. A clean ten-step result leaves step eleven open unless a completeness argument or induction extends it.
- Assumptions restrict the environment. If a required error response is unreachable, a cover trace for the initiating request helps distinguish overconstraint from a missing response path.
- Combinational equivalence compares logic between matching state points. Retiming moves register boundaries and may require sequential equivalence under the specified reset behavior.

## Gate-level simulation and emulation

- Gate-level simulation exposes the mapped reset, scan and clock-gating circuitry. With delay annotation, timing checks can inject unknown values that were absent from the register-transfer model.
- Comparing runs with and without annotation helps locate the first divergence. An unknown in both runs points toward initialization or logic before timing.
- Emulation supports long hardware and software workloads. A transaction interface batches communication with the host so software calls do not pace every simulated clock.

[← RTL design](14_RTL_Design.md) · [Contents](README.md) · [Synthesis and EDA algorithms →](16_Synthesis.md)
