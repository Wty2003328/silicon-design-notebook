# Low-power design

[Contents](README.md)

## Switching energy and leakage

- A full charge of capacitance $C$ draws $CV^2$ from a constant supply $V$. Half remains stored until discharge.
- Load switching power is $\alpha CV^2 f$ when $\alpha$ counts rising transitions per clock cycle at frequency $f$. A 10 fF load charged once every four cycles at 0.8 V and 1 GHz draws 1.6 µW on average.
- Cell internal transitions and leakage add power. A stopped clock can leave a warm, powered block leaking current.

## Activity and workload phases

- A block drawing 1 W for 2 ms and 0.1 W for 8 ms uses 2.8 mJ in 10 ms. Its average power is 280 mW.
- The 1 W interval still matters for supply droop. Averaged toggle counts lose information about which circuits switch together.
- Two paths from the same input can reach a gate at different times. A short pulse can charge a load even when the settled output is unchanged.

## Power domains and shared supplies

- A power domain groups circuits that can turn off together. A voltage domain shares a supply voltage. Independent clock gates can stop switching on one core while its neighbors run.
- On ROCKPro64 the four small RK3399 cores share one rail. Its configured targets are 850 mV at 816 MHz and 925 mV at 1008 MHz.
- Moving a task within that group cannot lower one core’s supply independently. Moving it across groups can change both active time and energy per completed task.

## Choosing a power reduction technique

- Clock gating suppresses clock pulses. Operand isolation holds unused inputs stable. Power gating reduces idle leakage at the cost of entry energy and wake delay.
- For fixed work, a 15% active power reduction with 25% longer runtime multiplies active energy by $0.85\times1.25=1.0625$. The task uses 6.25% more active energy.
- Lowering the supply reduces switching energy but slows logic. In an SRAM cell, weaker feedback also reduces the noise the stored bit can tolerate.

## Power intent and boundary cells

- Unified Power Format (UPF) and Common Power Format (CPF) describe supply connections, legal power states and what must happen to signals and state when a domain powers down.
- An isolation cell clamps an invalid source to a safe value. A live active-low interrupt input needs a high clamp to avoid a false request.
- A level shifter converts between voltage ranges. A crossing may need both functions, with a supply that remains available whenever the clamp is required.

## Power and supply integrity signoff

- Power analysis combines net switching, internal cell energy, leakage and macro activity. Differences between reports can come from unmatched workloads, corners, time windows or hierarchy boundaries.
- A chip can meet its average power budget while a cluster of simultaneously switching cells pulls the local supply below the voltage used for timing.
- Overlay the voltage map with active paths. A drop near an idle block and the same drop on a critical path during capture have different timing consequences.

## Power switches and retained state

- Sleep saves energy once leakage savings exceed entry and exit costs. An 8 µJ transition cost at 4 mW net savings requires 2 ms asleep to break even.
- Before power removal, stop new requests, drain accepted work, save required state and isolate outputs while they are still valid.
- Staggering switch activation limits charging current. Keep outputs isolated until the supply is stable and the restored or reset logic can drive valid values. Wake latency also counts against the deadline.

## Runtime voltage and frequency control

- A controller selects a qualified voltage and frequency pair from measured demand, temperature and timing margin. A request can precede the physical change by many cycles.
- For a faster point requiring more voltage, wait for the higher supply to settle before raising frequency. Reduce frequency before lowering voltage.
- Short bursts may finish before the transition repays its cost. Hysteresis and minimum residence times limit repeated changes when demand fluctuates near a threshold.

## Clock gating and operand isolation

- An RTL register enable can become a feedback multiplexer, an enabled flip-flop or a shared clock gate. The mapped netlist reveals which clock loads actually stop switching.
- In a gate with a low-transparent latch, the rising clock edge closes the latch. Enable setup and hold depend on the gate’s library arcs and local clock arrival.
- A disabled result register leaves upstream logic free to toggle. Isolating multiplier inputs saves energy only if avoided transitions outweigh the isolation logic.

## Power-aware verification

- Structural checks find missing isolation, unsuitable supplies and unsupported voltage crossings. A structurally correct clamp can still activate too late.
- Power-aware simulation can mark unpowered state unknown. A live receiver must see the specified clamp through shutdown and until the source recovers.
- A wake request during shutdown tests the transition logic. Check whether the controller remembers the request, restores retained data and prevents a second acceptance of work already completed.

[← System integration](11_System_Integration.md) · [Contents](README.md) · [Power analysis and delivery →](13_Power_Analysis.md)
