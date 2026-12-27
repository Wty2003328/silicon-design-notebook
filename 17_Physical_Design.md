# Physical design

[Contents](README.md)

## Physical implementation

- Floorplanning sets the space and pin locations available to placement. Two facing banks of memory pins can exhaust local routing tracks even when most of the core is empty.
- Clock-tree construction replaces assumed clock arrival times with delays through buffers and wires. Changes in launch and capture arrival can expose short-path failures.
- Routing determines the actual layer changes, detours and neighboring wires. Extracted delays feed timing analysis, and a placement repair can require another routing and extraction pass.

## Signal integrity and reliability

- Capacitive coupling can slow an edge when a neighbor switches oppositely or speed it when both switch together. Timing windows determine which interactions are plausible.
- Resistive voltage loss follows current times resistance. A short burst also draws charge from local capacitance, so a passing static rail analysis can miss a transient dip.
- High current density and temperature accelerate electromigration. A strap with adequate average width can still fail where current crowds into a narrow landing or a few vias.

## Floorplanning and power delivery

- At 75% utilization, 0.60 mm² of standard cells needs 0.80 mm² of usable placement area. Macro footprints and blocked rows require additional space.
- Macro orientation controls where buses enter routing channels. A channel with adequate gross width can lose critical tracks to power rings, reserved spacing and pin access.
- A 360 pC charge deficit with a 30 mV droop allowance requires 12 nF of effective capacitance. Rail impedance limits how much distant capacitance can help during a short pulse.

## Placement and legalization

- Global placement trades estimated wire length against density. A net’s half-perimeter wire length is the width plus height of its pin bounding box, so interior moves can appear free.
- Legalization moves cells onto valid sites without overlap. A small total displacement can hide a large timing loss if critical cells move around a blockage.
- Local padding can relieve pin congestion but may lengthen nearby paths. Routing overflow and slack after legalization show whether the move helped.

## Clock tree synthesis

- Clock tree synthesis groups sinks and inserts buffers to meet arrival, load and transition limits. A macro’s internal clock delay matters when balancing its registers against surrounding logic.
- Delaying one register’s clock by 30 ps adds 30 ps of incoming setup slack and removes 30 ps of incoming hold slack. It also delays launches to the next stage.
- A low-transparent clock-gating latch closes on the rising edge. The library’s enable timing checks protect that boundary, including the applicable test controls.

## Routing and parasitic extraction

- Global routing distributes demand across regions with finite track capacity. Detailed routing assigns legal wires and vias while meeting spacing and pin-access rules.
- Moving a long net to a lower-resistance layer can reduce delay. On a short net, extra via resistance and scarce upper tracks can outweigh the benefit.
- For one receiver, Elmore delay sums each resistance on its path multiplied by the total capacitance downstream of that resistor. Another branch can add delay through the shared trunk.

[← Synthesis and EDA algorithms](16_Synthesis.md) · [Contents](README.md) · [Signoff and silicon →](18_Signoff_and_Silicon.md)
