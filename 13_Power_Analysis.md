# Power analysis and delivery

[Contents](README.md)

## Processor and accelerator power

- A CPU can spend energy on instructions later discarded after a branch misprediction. Energy per retired instruction accounts for that wasted work at a fixed workload.
- A GPU warp with few active lanes can still incur instruction and memory transaction costs. Grouping related work can increase useful results per transaction.
- An accelerator can reuse a tensor locally to reduce external traffic. The extra storage, idle intervals and wake deadlines determine whether local buffering and deeper sleep pay off.

## Event-based power models

- An event model multiplies counts such as cache reads by energy per event, then adds elapsed-time costs such as leakage. Separate idle clock energy from useful operations.
- If a unit consumes energy on idle cycles, its energy per issued operation rises as utilization falls. A single fitted coefficient can hide that dependence.
- Holding out entire workloads exposes errors masked by random splits of neighboring trace windows. Residuals that grow with temperature suggest checking the leakage model.

## Characterizing cells and memories

- A cell’s internal energy depends on which input switches, the transition direction, input slew, output load and the state of other inputs.
- Characterization integrates supply current over the event and accounts for leakage and load energy according to the library convention. Adding the same load energy again inflates the estimate.
- A memory macro can have separate costs for reads, writes and standby. Event counts scale access energy, while time in each mode scales background power.

## Pre-silicon power analysis

- Representative workload windows preserve the time spent computing, waiting and sleeping. Short stress windows capture simultaneous activity that the average can conceal.
- Activity annotation maps recorded signal changes onto the implementation. An unmatched net has unknown activity and may receive a default rate from the tool.
- Missing a high-capacitance clock can distort the estimate more than thousands of missing local signals. Compare activity coverage by clock, hierarchy and switched load before interpreting totals.

## Voltage drop and transient demand

- A shared 20 mΩ supply path carrying 0.6 A loses 12 mV. Local supply losses and a rise in the return voltage further reduce the voltage across the cell.
- A static grid solve balances currents through extracted resistances. Fast load changes also involve package inductance and local charge storage.
- A wider strap lowers resistance. Nearby decoupling capacitance supplies transient charge until the upstream network responds. The location and duration of a violation determine which change helps.

## Electromigration and self-heating

- High current density can move metal atoms and gradually damage a conductor. A narrow segment or a single heavily loaded via can limit an otherwise wide path.
- Resistive heating scales with mean squared current. Two waveforms with equal average current can produce different heating when one has sharper bursts.
- Local temperature changes resistance and lifetime. Evaluate the process-specific average, root-mean-square and peak limits with the actual wire geometry, current direction and operating duty cycle.

## Correlating power models with silicon

- A board input meter includes converter losses and any other loads on that rail. A block model may include neither.
- Align current and voltage samples to workload markers and integrate their product. An idle run at comparable temperature and frequency helps separate background energy from the task’s incremental cost.
- A mismatch proportional to runtime suggests a background term. A mismatch tracking memory traffic suggests checking access counts, energy per access and which memory devices the meter includes.

## Closing a product power budget

- Average watts constrain sustained operation. Energy per completed task determines how much work a fixed energy budget permits. Peak current and local voltage constrain which events can overlap.
- Powering down more tiles can reduce leakage yet increase wake current when the tiles restart together. Staging the restart reduces overlap but adds latency.
- A feasible schedule meets the energy, voltage, timing and response limits on the same workload, including entry, recovery and the first request after wake.

[← Low-power design](12_Low_Power_Design.md) · [Contents](README.md) · [RTL design →](14_RTL_Design.md)
