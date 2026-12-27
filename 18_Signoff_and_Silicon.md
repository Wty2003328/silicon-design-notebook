# Signoff and silicon

[Contents](README.md)

## Static timing analysis

- Setup slack is required time minus latest data arrival. Hold slack is earliest data arrival minus required time, so a negative value signals a violation in either report.
- With 40 ps setup slack and 10 ps hold slack, delaying capture by 20 ps leaves 60 ps setup and −10 ps hold, all else fixed.
- Extra data delay can repair same-edge hold. Its maximum delay consumes setup margin, so both timing checks must use the repaired path at their respective corners.

## Scan and automatic test pattern generation

- Scan mode links registers into shift chains. A tester loads a starting state, captures the circuit response and shifts out the result for comparison.
- A pattern must excite a fault and propagate its effect to an observable output. For `(a AND b) OR c`, a stuck-low AND output is visible with both inputs high and `c` low.
- Test time scales with pattern count and the longest shift chain. Compression can shorten internal chains while increasing pattern count or shift power.

## Physical verification

- Design rule checking compares polygons with fabrication constraints such as minimum width, spacing and via enclosure. A legal-width bridge can join two nets without triggering a spacing violation.
- Layout versus schematic comparison extracts devices and connectivity from geometry. A merged net or missing contact can therefore fail comparison even when the geometry passes.
- Metal fill changes local capacitance. Final timing and connectivity checks must correspond to the same filled layout intended for manufacture.

## Signoff and engineering changes

- A timing scenario combines an operating mode, cell corner, interconnect model and analysis type. Different endpoints can be worst at different temperatures, particularly at low voltage.
- A metal-only change reconnects existing cells. The useful spare count depends on reachable cell types, available routing layers and access to clocks and resets.
- After a repair, updated extraction drives both setup and hold analysis. Equivalence, geometry and connectivity results must all identify the same revised design and applicable exceptions.

## Fabrication and yield

- Lithography defines a pattern that etching transfers into a layer. A contact becomes conductive after the opening reaches the intended surface and conductive material fills it.
- For independent random defects, yield is approximately $e^{-AD}$ for die area A and defect density D in matching units. At 0.1 defects per cm², a 6 cm² die yields about 55%.
- Screening small tiles before assembly lets good tiles from different wafer locations form complete systems. Bonding losses and test costs reduce that economic benefit.

## Packaging and thermal design

- Area-array connections distribute supply, return and signal paths across the die. A 200 A rail with 35 mV permitted resistive drop has a total path budget of 0.175 milliohms.
- A current ramp of 1 A/ns through 100 pH generates 100 mV of inductive voltage. Nearby decoupling reduces the current slew demanded from the package.
- In a stacked package, heat from the die farther from the cooler crosses extra interfaces. Stack order and hotspot alignment can limit sustained clock frequency.

## Tapeout and silicon bring-up

- The mask release combines the final layout with its process options, layer mapping and matching signoff evidence. A later geometry change can invalidate those results.
- A working debug port does not prove that the processor left reset. Comparing boot straps, clock status and the first instruction fetch isolates the earliest difference from a working board.
- Voltage and frequency sweeps map the pass region at a controlled temperature. Scattered failures require repeat trials before a boundary can support a production margin.

[← Physical design](17_Physical_Design.md) · [Contents](README.md) · [Engineering practice →](19_Engineering_Practice.md)
