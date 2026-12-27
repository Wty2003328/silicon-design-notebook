# Synthesis and EDA algorithms

[Contents](README.md)

## How EDA tools search for an implementation

- A logic rewriter compares equivalent circuits at a small set of boundary signals. Shared gates save area only when their last use disappears.
- Analytical placement balances wirelength against crowding. A global router assigns scarce tracks a higher cost so competing nets can take different routes.
- Extracted wire resistance and capacitance change path delay. A stronger driver can fix a late arrival while making another path too fast, so timing repair checks both setup and hold.

## Logic synthesis and technology mapping

- Elaboration resolves parameters and generated structures. Boolean optimization then exposes common terms and restructures logic before mapping it to available standard cells.
- Factoring `ab + ac` into `a(b + c)` can reduce duplicated logic and shorten the path from a late input `a`. A compound library gate can change that comparison.
- Mapping weighs cell area against arrival time under load and slew constraints. Equivalence checks preserve the function while timing reports distinguish the implementations.

## Timing constraints and exceptions

- Generated clocks describe how divided or shifted edges relate to the source. Missing relationships can leave real transfers outside the reported timing checks.
- With a 2 ns period, 1.2 ns external arrival, 0.05 ns setup and 0.1 ns uncertainty, internal logic has 0.65 ns. Earliest arrival determines the input hold check.
- For a same-clock three-cycle transfer, a two-cycle hold adjustment restores the original same-edge check. The receiver must ignore intermediate edges and the source must preserve the data.

## Standard cells and library characterization

- A timing library describes each input-to-output arc by transition direction and operating corner. A rising input on an inverter selects the falling output table.
- Tabulated delay models interpolate between neighboring input slews and output loads. The resulting output transition helps determine the next cell’s delay.
- A passing transition limit can still leave an arc outside its characterized grid. Comparing table bounds with reported loads and slews identifies extrapolations that warrant circuit simulation.

## Synthesis flow and timing closure

- Elaboration reports expose unexpected widths, inferred memories and unresolved instances. Comparing mapped area or slack requires matching design revisions, libraries, constraints and operating corners.
- A slow driver with excessive load and transition time can dominate a path. Buffering or cloning divides the load, but upstream capacitance and neighboring hold paths can offset the gain.
- Clock gating saves switching on idle downstream branches. Comparing the same workload before and after mapping reveals whether savings exceed gate and enable logic overhead.

## Physical synthesis and partition planning

- Physical synthesis estimates wire delays from tentative placement, macro blockages and routing layers. An unavailable buffer site can turn an apparently short connection into a critical detour.
- A partition budget reserves time for clock-to-output delay, setup, uncertainty and interconnect before allocating logic delay. Moving a boundary can consume slack on several neighboring paths.
- A register at a block boundary shortens the combinational path and adds latency. The interface must preserve control alignment, ordering and enough outstanding work to sustain throughput.

[← Verification](15_Verification.md) · [Contents](README.md) · [Physical design →](17_Physical_Design.md)
