# Engineering practice

[Contents](README.md)

## Hardware security architecture

- A hardware access policy specifies which initiators may read, write or execute each resource. Direct memory access engines and debug logic can reach paths independent of the processor.
- An immutable boot verifier authenticates the next stage before execution. The verified image must remain protected from modification until the processor uses it.
- Lifecycle state controls permissions for manufacturing, normal use and service. Reset and invalid states need defined restrictions, and verification must cover both permitted and denied transactions.

## Functional safety and reliability

- A safety mechanism must detect a dangerous fault and complete its reaction within the allowed interval. An 8 ms diagnostic period plus 3 ms reaction can exceed a 10 ms budget.
- Failure analysis separates harmless faults from faults that can violate a safety goal. Diagnostic coverage reduces the residual dangerous rate only for faults addressed in time.
- Redundant channels can share power, clocks or reset. A common failure can disable both channels or their checker, limiting the benefit of duplication.

## Design automation and reproducibility

- A reproducible run identifies source revisions, tool builds, libraries, constraints, scripts and random seeds. A library update can change timing with identical logic.
- A build dependency graph determines which outputs become stale. Changing a timing library can invalidate mapping and timing reports while leaving source formatting checks unaffected.
- License availability can limit concurrent jobs even when cores are idle. Comparing checkout delays with scheduler wait reasons distinguishes license contention from compute saturation.

## Reusable block integration and register generation

- A reusable block’s interface specifies clock and reset behavior, address units, byte enables and completion signaling. Passing a word address to a byte-addressed peripheral can leave offset zero working while other registers fail.
- One register description can generate hardware, software headers and documentation. Agreement across generated files still permits an incorrect source specification.
- With hardware-set priority on a write-one-to-clear bit, a simultaneous event and software clear leave the bit set. A collision test must check the next register value.

[← Signoff and silicon](18_Signoff_and_Silicon.md) · [Contents](README.md)
