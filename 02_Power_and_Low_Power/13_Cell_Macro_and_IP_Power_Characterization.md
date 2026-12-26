# Cell, Macro, and IP Power Characterization — Manufacturing the Power Model Before Using It

[Course](../Start_Here_Learning_Path.md) · [Section](00_Index.md) · [How the tools work](../Tool_Theory.md)

**Two cells drive equal loads at equal rates. Why can their internal energy differ?**

> **Prerequisites** · [Power Fundamentals](01_Power_Fundamentals.md) (energy and leakage physics), [Block Activity and Power](02_Block_Activity_and_Power.md) (event counts and annotation), [Standard-Cell Libraries and Timing Characterization](../04_Synthesis/03_Standard_Cell_Libraries_and_Characterization.md) (library views, timing arcs, PVT and interpolation), [Power Gating, Retention, and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) (switches and special cells).

>
> All numbers in worked examples below are constructed teaching inputs, not measured ASAP7, SRAM, or commercial-IP data. Nominal-voltage characterization, post-layout prediction, and actual measured silicon power are three different evidence classes.

---

## 0. The design problem

A gate-level power tool does not simulate every transistor. It maps switching events and loading to precomputed energies and leakage powers. A power-integrity tool needs to go further: it needs the timings and shapes of currents entering the power grid. Where do these numbers come from? From a separate experiment, library characterization, that precedes every design using that library.

It is possible for a design to have a perfect netlist and perfectly annotated activity, yet give a wrong power number because the characterization has the wrong supply, the wrong capacitance units, a missing internal clock arc, or a duplicated memory interface energy. Worse, a plausible average current can hide a wrong current waveform and hence a wrong dynamic IR-drop result. The engineering chain is therefore:

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    M["PDK models and rules"] --> C["Validated transistor topology + extraction"]
    S["Cell legal states / arcs / PG rails"] --> B["SPICE benches"]
    C --> B
    G["PVT, slew, load, sequence grid"] --> B
    B --> W["Raw voltages, port currents, validity"]
    W --> E["Extract event energy, leakage, delay, current waveform"]
    E --> L["Liberty + macro / IP models"]
    L --> A["Gate-level estimates + PI current profiles"]
    A --> H["Block SPICE comparison and held-out cases"]
    H -->|"mapping / testbench / model fixes"| B
    H -->|"release only passing version"| R["Power model catalog"]
```

PG means power and ground. PI means power integrity. PVT means process, voltage, temperature. The arrows identify responsibility: the foundry or predictive-kit author supplies device models and rules, the cell/IP team supplies topology and models, the power-methodology engineer creates and audits the measurement contract and downstream interpretation, and the physical-design/signoff team consumes the qualified views. Exact organizational boundaries vary; the chip-level power engineer may not own library generation but must know how to find errors in it.

---

## 1. The artifacts: why a CDL is not a transistor model, and a Liberty file is not a circuit

The following artifacts are related but not interchangeable.

| Artifact | Information carried | Required consistency check |
|---|---|---|
| PDK (process design kit), compact-model card | Device equations and parameters; transistor flavors, process corners; temperature model; possibly variation and reliability models | Model revision, simulator implementation, valid bias/temperature ranges, corner section, device identifiers |
| CDL (Circuit Description Language), schematic SPICE subcircuit | Cell connectivity, device instance dimensions and terminal order, logical topology, supplies and body/well references | Cell and pin names, terminal order, model bindings, LVS equivalence |
| Extracted transistor netlist | Topology plus local wire/contact/via resistance and capacitance/coupling, depending on extraction setup | Extraction corner, RC units, pin/reference-net conventions, device-parasitic duplication |
| Liberty ASCII, compiled library | Logic function; pin capacitance; delay, slew, setup, hold; event energies, leakage, PG association; optionally supply/driver/receiver current-waveform models | Units, arc directions, conditions, PVT and voltage ranges, interpolation limits, PG connectivity |
| LEF/GDS/OASIS | Physical abstracts and/or real polygons; placements, obstructions, metal/pin access; does not provide event energy | Cell dimensions and supply-pin geometry, extraction correspondence, version |
| Verilog cell/macro model | Functional and possibly timing-check simulation behavior | Pin/bus mapping, truth table, sequencing, power-off semantics |
| SPEF (Standard Parasitic Exchange Format), SDF (Standard Delay Format) | Design-level timing/signal-net parasitics; delays and checks for timing-aware simulation | Same netlist revision, RC corner, name map, extraction boundary; SPEF is not a transistor PDK or necessarily the extracted power grid |
| Macro or IP model bundle | Memory/analog/PHY operational power, per-rail current pulses, footprints and legal modes | Operation semantics, timing of events, included/excluded loads and external energy, revision |

A compact-model file may be called .spmodel, .pm, .scs, .lib, or something else. Extension does not establish contents. In SPICE, a .lib file may simply be an include with named process-model sections, not Synopsys Liberty. Inspect the actual commands and model names. A model card holds fitted equations (threshold, mobility, geometry effects, capacitances, leakage and other behavior). It does not tell a simulator that two NMOS form a NAND stack. The CDL holds that connectivity. Conversely, a CDL that references an undefined NMOS model is not electrically simulatable.

Layout-versus-schematic (LVS) checks ensure extracted topology implements the schematic. Parasitic extraction (PEX) adds wire and device-related layout effects according to the deck; local parasitics may make current peaks smaller, delays larger, or internal activity larger than a schematic-only model. The foundry model itself may already contain junction/overlap parasitic capacitance. Do not append those again through explicit components. A simulated cell may be written as a subcircuit with a wrapping model instead of elementary MOS instances. Preserve that hierarchy if it is a device/model contract.

What a new PDK release means: revalidate device-model behavior, cell topology, extraction, all four physical/logical views, and the characterization. Never silently combine a new SPICE deck with an old Liberty file and then claim that a design's power was computed at the new process point.

### 1.1 The minimum defensible experiment identity

For every measurement record include:

- Source provenance: PDK/model revision and hash, device flavor (regular/low/super-low threshold etc.), model section names, simulator/version and model implementation, CDL/PEX files and top subcircuit, extraction rules/corner.
- Electrical setup: rail voltages, body bias, temperature, input source and measured slew thresholds, output load network rather than only an ambiguous fanout, logic and sequential initial states, transition(s), and timing relation.
- Numerical settings: operating point convergence, integration method and tolerance, maximum time step, waveform compression settings, measurement limits, run status and functional correctness.
- Outputs: currents with signs and units for every boundary, output/internal-node voltage where accessible, energy, baseline leakage, delay, slew, state validity, and separate failure code (non-convergent or logically wrong is **not** zero power).

Use a script or database whose primary key includes all experimental axes. A result at 0.65 V, 25 °C, a 30 ps slew and an 8 fF load is not the appropriate result for a 0.65 V, 85 °C, 5 ps, 80 fF instance. A signoff library typically stores separate PVT views; some flows have explicit interpolation rules across operating voltages. A guessed multiplier for an arbitrary outside point is not that rule.

---

## 2. What a SPICE power measurement actually measures

### 2.1 The electrical boundary

At every terminal $k$ of a system, let current $i_k(t)$ be positive *into* the system and voltage $v_k(t)$ be relative to a stated common reference. A closed boundary with no unmeasured ports obeys

$$
E_{\rm net}=\int_{t_0}^{t_1}\sum_k v_k(t)i_k(t)\,dt
=E_{\rm diss}+\Delta U,
$$

where $E_{\rm diss}$ is energy dissipated within the boundary and $\Delta U$ is the change in stored energy (capacitors, inductors and device charge under the model). If the output load is outside the boundary, the output energy crossing the boundary must be included with the appropriate sign. Input-signal ports can also transfer energy by capacitive coupling or gate leakage. An ideal source holding an input at logic high can supply energy into the DUT (device under test), even though that source is not the DUT's local VDD rail. For a closed periodic cycle with the same start/end state, stored-energy change vanishes. The signal-source contribution can be small or important depending on the circuit and modeling boundary.

For an isolated single-rail measurement, source current is often what the chip architect wants:

$$
E_{DD}=\int_{t_0}^{t_1}V_{DD}(t)I_{\rm into\,DUT,DD}(t)\,dt.
$$

With a fixed source $V_{DD}=V$, $E_{DD}=VQ_{DD}$, where $Q_{DD}=\int I_{DD}dt$. In ngspice a voltage-source branch current is positive from its positive to negative terminal; a positive supply connected from VDD to ground normally has **negative** branch current when it delivers power to the circuit. Record the sign once and test it on a resistive load. A zero-volt series voltage source can serve as a branch ammeter without changing the ideal circuit equations. For measured droop, use local differential $V_{DD}(t)-V_{SS}(t)$ and current into the cell; do not replace local voltage with nominal source voltage in a time-varying integral.

### 2.2 Charge, switching, stored energy and the factor of two

Ideal CMOS driving an initially discharged grounded load $C_L$ raises it from 0 to $V$:

$$
Q=C_L V,\qquad E_{\rm supply}=C_L V^2,\qquad U_C=\tfrac12 C_L V^2.
$$

Half the supplied energy is stored in the capacitor, half is dissipated in the charging path for ordinary resistive charging from a stiff supply. During ordinary discharge, the stored half is dissipated in the discharge path; there is ideally no VDD supply energy for the external load during that fall. The full rise/fall cycle consumes $C_L V^2$. If using the average *total output transitions per second* $r_{01}+r_{10}$ for a balanced long-running trace, the accounting is $\tfrac12 C_L V^2(r_{01}+r_{10})$. If using *only charges per second* $r_{01}$, it is $C_L V^2 r_{01}$. They agree over complete cycles, not necessarily over a finite one-sided transition. A netlist tool's energy convention has to agree with the table generation (§3). Do not label both transition count and rising-event count by the same alpha without defining it.

Example at 0.7 V and 10 fF: charge is 7 fC, source energy 4.9 fJ per rise, stored energy 2.45 fJ. A 500 MHz full-clock-cycle event stream that pulses once each cycle draws 2.45 microW from that capacitor term. If a report instead uses 500 million **total transitions per second**, the capacitor term is 1.225 microW.

For nonlinear capacitance, $Q(V)=\int_0^V C(v)dv$ and stored energy is $\int_0^V v\,dQ$, so even this ideal decomposition is approximate when capacitances depend on voltage, or a capacitive load is coupled to another moving signal. Peak current cannot be recovered from energy alone.

### 2.3 Baseline leakage and the switching experiment

Start in a legal, stable state $s_0$; measure the DC or averaged settled current. Apply stimulus and end in $s_1$; verify the output and internal state really reached the specified value and allowed slew/noise limits. Restore a legal initial state in a separate interval or measure a complete repeating cycle. A separate long stable hold of each state determines their leakage powers $L(s_0)$ and $L(s_1)$. An energy table intended to carry *dynamic* energy must exclude whatever baseline leakage its downstream model independently accounts for:

$$
E_{\rm event}=E_{\rm supply}-\int_{t_0}^{t_1} L(s_{\rm ref}(t))\,dt.
$$

$s_{\rm ref}(t)$ is a **declared convention** for how to assign the stable dwell time to the two states in the transient experiment; for complex transitions use the approved tool/library method. Leakage is not strictly separable during a transition when several paths conduct; the split is an accounting approximation, not three independently measurable ideal wires. The integral of all current is the physically auditable quantity. If the bench window doubles and leakage subtraction is correct, event energy converges as the waveform settles.

Suppose at one PVT point the measured supply integral for an inverter rise is 7.3 fJ; stable-state baseline over the window contributes 0.4 fJ. The switching event energy is 6.9 fJ. With a 10 fF external load at 0.7 V, 4.9 fJ is assigned to the external charging term and 2.0 fJ remains for internal effects under a rise-only subtraction convention. On the fall the measured supply integral might be 1.5 fJ including 0.4 fJ baseline: 1.1 fJ event energy remains. The full-cycle dynamic energy delivered by the measured VDD rail is 8.0 fJ (input-source energy is excluded; this is not necessarily the dissipated energy across all ports). A downstream model predicting 12.9 fJ has included the 4.9 fJ external load twice. This check does not require proprietary tool access.

### 2.4 Observable convergence, not just SPICE success

The simulation may converge numerically but fail electrically: a low-voltage SRAM read never resolves, an asynchronous reset pulse is too short, or a driven output never reaches the required logic swing. Never fit energy to an invalid operation. Conversely, a simulator's adaptive time step may miss a narrow current peak. Check both:

- halve the maximum integration time step, tighten relative and absolute tolerances, and compare energy, delay, peak current and time of peak against the original run;
- extend preconditioning/post-settle time and compare current and event-energy convergence;
- verify output truth/state, delay thresholds, actual slew measurement (e.g. 20–80% vs 10–90%), and pin voltages;
- detect clipping in exported waveforms or lossy resampling. For transient PI, preserve enough current-waveform bandwidth and charge.

At low leakage, let tolerance be based on absolute error appropriate to pA/nA currents rather than accepting a percentage of a numerically tiny residual.

---

## 3. Liberty power: event energies in tables, not a ready-made number of watts

### 3.1 How the power analyzer gets a cell's average

An illustrative continuous-operation model for cell $j$ over observation interval $T_{\rm obs}$ is

$$
P_j =
\sum_s p_j(s)L_j(s)
+\frac{\sum_{a,d,s,r}N_{j,a,d,s,r} E^{\rm int}_{j,a,d,s,r}(u,C,PVT)}{T_{\rm obs}}
+ P_{j,\rm net},
$$

where $p_j(s)$ is valid-state occupancy; $L_j(s)$ is state leakage power in W, $a$ is the triggering/sensitized arc, $d$ is rise/fall, $s$ is a condition, $r$ is supply association, $N$ is a count, $E^{\rm int}$ is event energy in J, $u$ is the actual pin slew and $C$ is the relevant load. For the per-rail form, use only its associated energies and leakage and sum rails exactly once. $P_{j,\rm net}$ is the external signal-net switching power assigned to the driver under the selected convention. A tool can reconstruct these quantities from propagated or measured activities and STA-derived slew/load. SAIF (Switching Activity Interchange Format) gives aggregate counts and residency rather than waveform history; a VCD (Value Change Dump) or equivalent transition trace helps resolve conditional arc activation and temporal correlation. See [Block Activity and Power](02_Block_Activity_and_Power.md).

The names in Liberty can mislead: rise_power and fall_power tables in internal_power carry **energies per transition** rather than an already time-averaged mW number. The reference manual documents the interpretation and the indexing. In standard internal-energy units derived from capacitance and voltage, one unit is $C_{\rm unit} V_{\rm unit}^2$; a 1 pF capacitance unit and 1 V voltage unit imply 1 pJ entries. With a 1 fF unit the corresponding energy unit is 1 fJ. Do not confuse these with leakage_power_unit or current_unit. Confirm the library and consuming tool's format/version and unit conversion independently with a one-cell run. The following is a **schematic excerpt**, not a complete production library:

```liberty
library (example) {
  time_unit : "1ns";
  voltage_unit : "1V";
  capacitive_load_unit (1,pf);
  leakage_power_unit : "1nW";
  nom_voltage : 0.7;
  char_config() {
    internal_power_calculation : exclude_switching_on_rise;
  }
  power_lut_template (pw2) {
    variable_1 : input_transition_time;
    variable_2 : total_output_net_capacitance;
    index_1 ("0.010, 0.050");
    index_2 ("0.005, 0.015");
  }
  cell (INV_DEMO) {
    pg_pin (VDD) { pg_type : primary_power; voltage_name : VDD; }
    pg_pin (VSS) { pg_type : primary_ground; voltage_name : VSS; }
    leakage_power () { when : "!A"; related_pg_pin : VDD; value : 2.0; }
    leakage_power () { when : "A";  related_pg_pin : VDD; value : 7.0; }
    pin (A) {
      direction : input;
      capacitance : 0.003;
      related_power_pin : VDD;
      related_ground_pin : VSS;
    }
    pin (Y) {
      direction : output;
      function : "!A";
      related_power_pin : VDD;
      related_ground_pin : VSS;
      internal_power () {
        related_pin : "A";
        related_pg_pin : VDD;
        rise_power (pw2) {
          values ("0.001, 0.002", "0.003, 0.006");
        }
        fall_power (pw2) {
          values ("0.001, 0.0015", "0.002, 0.004");
        }
      }
    }
  }
}
```

These are hypothetical energy values, not a cell model to use in an analysis without timing, operating conditions and other required library data. The rise/fall direction in a pin-level table refers to the enclosing pin's transition under the stated related pin and condition: an inverter output rises when its input falls. An input-pin arc can account for an input transition even when no output toggles. The power analyzer and library must agree on arc/event attribution.

At 30 ps and 10 fF, both axes lie halfway between the four surrounding rise-energy points. Bilinear interpolation gives $(1+2+3+6)/4=3$ fJ. At $0.7$ V it excludes external switching; add 4.9 fJ for a load charge. Fall table gives $(1+1.5+2+4)/4=2.125$ fJ. At 400 million rises and 400 million falls per second, total internal dynamic is $(3+2.125)\,400\times 10^6$ fJ/s = 2.05 microW; external switching is 1.96 microW; equal occupancy leakage is 4.5 nW = 0.0045 microW. Total 4.0145 microW. This is a single instance and a fixed illustrative voltage, under the rise/fall rates and equal occupancy stipulated, not a characterization of technology.

The voltage squared intuition applies directly to a linear external capacitance term. The characterized internal entries vary with slew, load, rail, mode and PVT; no general rule states all of them scale exactly as $V^2$. See §6.

### 3.2 The switching-energy convention is a contract, not a cosmetic report category

Liberty defines several internal-power computation policies through internal_power_calculation, including excluding switching energy on the rise, sharing the subtraction over rise and fall, or including switching energy in the table. In long balanced full-swing cycles, switching energy assigned once per cycle is $CV^2$. A common pair of internally consistent accounting methods are:

| Constructed example: physical rise 6.9 fJ, fall 1.1 fJ | Internal table for rise | Internal table for fall | External contribution over pair | Pair total |
|---|---:|---:|---:|---:|
| Deduct $CV^2=4.9$ fJ on rise | 2.0 fJ | 1.1 fJ | 4.9 fJ | 8.0 fJ |
| Allocate $\frac12 CV^2$ to each edge | 4.45 fJ | -1.35 fJ | 4.9 fJ | 8.0 fJ |
| Keep output switching included | 6.9 fJ | 1.1 fJ | 0 | 8.0 fJ |
| Include in table, then add output term again | 6.9 fJ | 1.1 fJ | 4.9 fJ | **12.9 fJ (wrong)** |

The negative *accounting residual* in the second row does not imply a negative physical full-cycle dissipation. It arises because the actual supply did not source half the external load charge at the fall. Some real tables have negative entries due to conventions, transferred charge or baseline subtraction; check tool policy and reconstruct the total, not blindly clamp them to zero. This example uses an idealized linear grounded load and the assumed subtraction rules; actual tool/library behavior must be checked against its convention. The [Liberty 2017.06 Reference Manual](https://media.c3d2.de/mgoblin_media/media_entries/659/Liberty_User_Guides_and_Reference_Manual_Suite_Version_2017.06.pdf) covers these options. Treat the table schema and manual as inputs to the experiment, not evidence that all power engines implement every option in the same way.

The "internal" term in a design-level report typically includes internal-node capacitive switching and short-circuit energy among other effects. It is not an independent ammeter for short-circuit current. When reading PrimeTime PX/PrimePower or another tool's summary, first map the report categories (internal, switching, leakage, clock/macro hierarchy) to the library tables and counted nets. Clock power is often a hierarchy/function breakdown across switching and internal terms, not a new fourth physical term to add to a fully decomposed total.

### 3.3 The silent power arcs: why reading only output toggles fails

Test NAND2, $Y=\overline{AB}$. If $A=0$, toggling $B$ leaves $Y=1$. A transistor connecting an internal stack node may still change charge, and gate/drain coupling and input-driver capacitance draw energy. With $A=1$, toggling $B$ changes $Y$. If the model contains only arcs that toggle output, it misses the first case. Similarly, a clocked flop with $D=Q=0$ and every clock toggling still has internal clock-buffer and storage-node power even with no output transitions. A gating cell that holds the downstream clock low still sees input-clock/control activity. An SRAM may consume energy for a disabled clock, internal precharge, or a read with unchanged output data, depending on its implementation.

Build the coverage matrix by legal event rather than timing arc alone:

| Event | Pre-state | Check signal changes | Required energy |
|---|---|---|---|
| NAND input changes with output sensitized | Other input high | Y makes specified full swing | Internal + output switching per convention |
| NAND input changes with output held | Other input low | Y retains value, internal node may switch | Input-conditioned internal event; external output no full swing |
| Flop clock with D=Q | D stable, correct setup | Q unchanged; internal clock toggles | Clock-pin and internal state activity |
| Flop clock with D≠Q | D stable, correct setup | Q changes on expected edge | Clock/data/state-dependent internal and output terms |
| Scan/async set/reset | In legal mode, prior state set | Recovery/removal and output checked | Special arc and stable-state leakage |
| ICG disable/enable | Clock gate safe window | No truncated/unexpected output pulse | Input-clock/enable energy and gated-load elimination |
| Two arriving inputs | Constrained skew / slew from design | Output pulse may or may not pass threshold | Multi-input correlation/glitch model or direct transient reference |

Characterize output-held arcs and conditioned clock arcs, and explicitly mark simultaneous switching cases that single-event tables approximate. A full-power-mode trace is more revealing than a library having all timing arcs populated.

---

## 4. From integrated energy to power-grid current waveforms

Average current converts correctly only under fixed voltage: $I_{\rm avg}=P_{\rm avg}/V$. Dynamic droop, however, depends on **when, where, and on which rail current flows**, not simply its average. An 8 fJ event at 0.8 V draws 10 fC net from the supply in that interval. A 10 ps rectangular excess-current pulse carrying that charge is 1 mA; a 100 ps pulse is 0.1 mA. Both produce 8 fJ and, one event per ns, the same 8 microW average. A region containing 1,000 such synchronized cells could draw 1 A vs 0.1 A peak in the respective illustrative cases, before accounting for local decoupling, waveform interaction, and grid dependence. No average-power scalar distinguishes them.

For actual electrical modeling, current must be assigned to power and return terminals. Characterize the current waveform vector per legal arc/mode and per rail, with time relative to a named reference transition at the input or clock. Supply return (VSS) has its own waveform; internal displacement and signal current pathways can make instantaneous PG currents differ. Model intrinsic supply capacitances consistently with the current-waveform formulation so the PI solver does not add the same capacitive current twice. Distinguish load current demanded by a cell from current delivered at a distant bump; decoupling capacitors and alternate paths can absorb or supply the difference.

Composite Current Source (CCS) **timing** models contain driver and receiver waveform information for timing. CCS **power** models describe power/ground terminal currents using constructs such as dynamic_current, switching_group, and pg_current. A timing-driver current waveform at an output is not automatically a VDD consumption waveform. The Liberty user guide's CCS-power section documents current vectors and scaling/conditioning structures and intrinsic-parasitic information for some models. Other signoff formats and proprietary tools carry similar physical inputs with their own scope. Open-source timing/power tools do not necessarily support all of these waveform models. Confirm what is read.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    A["Annotated event: instance, arc, time, mode"] --> B["Select legal model and PG-pin current waveform"]
    S["STA slew + load / waveform"] --> B
    C["PVT, rail and cell revision"] --> B
    B --> D["Place demands at physical PG ports; align time"]
    D --> E["Solve PDN with package / on-die RC or RLC"]
    E --> F["Local VDD-VSS(t), segment current, timing impact"]
    F -->|"If qualified coupled workflow: update voltage-dependent load and temperature"| B
```

This is a causal data flow, not a claim that every industrial PI analysis is self-consistently iterative. Some use fixed nominal-voltage cell currents; others use voltage-aware models or refine a subset. Document the boundary. Similarly, if activity is collected in coarse bins, waveform placement within each bin may be synthetic. A trace with 1 ns bins cannot establish exact 10 ps clock-edge coincidence without additional timing and an assumption about distribution. A vectorless current-profile generator is an alternate model with assumptions, not a measured trace.

For waveform-library QA, integrate each PG waveform over time at the characterized supply and compare to the event's *corresponding total/rail integral* with baseline and external-net terms reconciled. Do not compare raw full supply-current area directly to an internal-only energy value. Also compare peak, leading/trailing alignment, rise time and frequency content. A long narrow pulse and a broad pulse can match charge while exciting different PDN resonances.

---

## 5. Glitches and incomplete transitions: why timing passes and power fails independently

Passing setup and hold checks under the analyzed assumptions establishes the timing conditions at the sampled endpoint, not absence of intermediate glitches. A reconvergent XOR-like function can momentarily switch and return before sampling. [Block Activity and Power](02_Block_Activity_and_Power.md) explains why the transition count depends on relative arrival times. Library characterization must address the electrical question that even a delayed digital simulation cannot fully resolve: is the pulse full swing?

Consider a driver with first-order effective time constant $\tau=RC$ driving a grounded capacitor. If it connects toward $V$ for a positive pulse width $w$ and then discharges,

$$
V_{\rm peak}=V(1-e^{-w/\tau}),\qquad
Q_{\rm supplied}=CV_{\rm peak},\qquad
E_{\rm supply}=CV^2(1-e^{-w/\tau}).
$$

These hold for a simple stiff voltage source, linear resistance/capacitance, initially discharged load, ideal switch drive and no overlap/charge-sharing. They describe the **supply** energy of charging and later discharging in the idealized model, not the energy stored at the intermediate peak, which is $\tfrac12 CV_{\rm peak}^2$. At $w=\tau/5$, $V_{\rm peak}=0.1813V$ and the source energy is about 18.1% of the full event even if the pulse never crossed a digital threshold. Counting the glitch as a full rise/fall pair would assign 100%. Counting only changes crossing the logic threshold would assign zero. A real gate adds internal-node transitions, short-circuit conduction, nonlinear capacitance, and possible charge sharing/Miller coupling, so there is no universal 18.1% correction.

For a characterization extension, take a two-input cell for which both inputs switch to opposite values so logical output starts and ends equal. Sweep input skew sign and magnitude, drive slew, load, PVT; compare with independent single arcs. Record output amplitude, pulse width at the specified voltage threshold if it passes it, internal-node responses, port-current energy and peak. The output glitch may be suppressed but power still drawn. Generate truth-table stable states first, then ordinary sensitized arcs, then skewed multi-input cases prioritized by actual workload timing and concern for IR. Exhaustively crossing all simultaneous inputs and temporal histories is generally impractical. A signoff flow might use waveform-based glitch estimation or timing-aware gate simulations rather than a comprehensive skew-dependent Liberty model; understand and quantify the approximation.

---

## 6. Characterization axes, corners, leakage and interpolation

### 6.1 Choose the grid from the operating envelope

The two basic dynamic-table axes are input slew and output load. Start from legal drive strengths, extraction predictions, and constraints. A 5–80 fF load axis suitable for a buffer family may miss minimum loads of a small latch. Effective loads in coupled interconnect are not identical to a shunt-capacitance characterization fixture; a consuming engine approximates them through its model. Power can be nonlinear near a transition from robust to slow signal, so refine points where interpolation fails and avoid unqualified extrapolation beyond the validated envelope.

For an operating-performance-point (OPP) sweep, enumerate rail voltages, supported PVT sets and device flavors. Frequency is not generally a cell table axis for isolated combinational transition energy, since a fully settling single event lacks a clock rate. But frequency bounds the assumed separation of events and slew, cell mapping/timing, repetition and temperature; at high frequency pulses interact. Sequential and macro models do depend on internal cycle timing (especially incomplete precharge, wordline/clock duty). A voltage-frequency table must be qualified for operation at that frequency, not just for energy.

Examples of axis interactions:

- Slower input edges prolong time when both PMOS and NMOS can conduct; internal short-circuit energy may rise, but a changed output slew/load can alter the direction and size of current peaks. Do not assert monotonic internal power with slew/load without a physical/model check.
- Process alters thresholds, mobility, capacitance and leakage. A timing-fast corner is not universally maximum chip power; switching and standby worst scenarios may be different.
- Temperature changes leakage and transistor mobility. Timing temperature inversion at low voltage and state/device-dependent leakage preclude a universal hot/cold scaling rule.
- Interconnect resistance and coupling affect slew and pulses, which feed cell tables. An extraction corner must pair legally with the cell PVT according to the methodology, not all possible permutations or one arbitrary corner.

A characterized $E_{\rm int}(u,C,V,T,p)$ and $L(s,V,T,p)$ plus domain event counts form the power model. At a changed voltage, reevaluate STA, timing feasibility, event activity, and leakage when needed. If interpolating $E$ between voltages, validate that the same function/mode operates at both endpoints and intermediate points and quantify holdout error. Using a fitted power-vs-frequency curve from nominal-voltage data to infer a safe lower voltage is logically invalid without independent timing/circuit qualification.

### 6.2 Bilinear interpolation and holdouts

For a two-axis table with $(x_0,x_1)$ slew and $(y_0,y_1)$ load, set $u=(x-x_0)/(x_1-x_0)$ and $v=(y-y_0)/(y_1-y_0)$:

$$
E(x,y)=(1-u)(1-v)E_{00}+(1-u)vE_{01}+u(1-v)E_{10}+uvE_{11}.
$$

This is a model over a bracketed rectangle. It does not assume that the true energy behaves linearly across an entire corner. Use error on random interior held-out SPICE points and points near the axis boundaries. Suppose the rise-energy table in §3 predicts 3 fJ at the midpoint but a separately run waveform gives 3.6 fJ residual under the same convention. Error relative to reference is $-16.7\%$ for internal energy, or $-7.1\%$ for the 8.5 fJ total rise including the fixed 4.9 fJ net term. Reporting only total hides the internal error. Refine the grid near that steep interval, verify re-fit against *separate* holdouts, and preserve original points as regression tests. Out-of-grid instances must be reported, counted with importance by energy/timing/rail and re-characterized or corrected in design if required. Always state denominators; tiny near-zero energy residuals need absolute as well as relative error.

### 6.3 Leakage is state occupancy weighted, not one number per cell

Establish DC conditions for every legal stable input and sequential state (or a defensible reduction class). Leakage of a NAND stack under 00 may differ materially from 11; one nominal leakage average is not a high-confidence idle estimate for a specific logic state. Input probabilities alone do not determine joint occupancy. If states 00, 01, 10, 11 have illustrative powers 2, 5, 6, 10 nW and measured occupancy 0.80, 0.05, 0.05, 0.10, weighted leakage is 3.15 nW. Uniform occupancy gives 5.75 nW, a +82.5% difference for exactly the same cell and temperature. For clocks and power states, distinguish disabled, retained, actively clocked-but-idle, and off. Uninitialized/unknown signals are not physical leakage states; use documented bounds or valid-state characterization and expose uncovered fractions.

Where statistical variability models are available, sample correlated global process shifts and local mismatch with the PDK-approved method. Leakage can be skewed: if $V_{th}\sim N(\mu,\sigma^2)$ and a simplified subthreshold current is proportional to $\exp[-V_{th}/(nU_T)]$, then

$$
\mathbb E[I]\approx I(\mu)\exp\left[\frac{\sigma^2}{2(nU_T)^2}\right]
$$

under the stated one-variable model. Thus current at the mean threshold is not mean current. With $nU_T=40$ mV and $\sigma=30$ mV (hypothetical), the factor is $\exp(0.28125)\simeq 1.325$. Distinguish global variation from independent local effects before scaling to millions of cells; correlated die-wide effects do not average down like independent mismatch. This simple result is not a foundry-tail estimate; real device models contain other mechanisms, spatial correlation, body/leakage dependencies, and temperature feedback. Use nominal models, PVT-corner models, and statistical models for their separate purposes rather than inventing sigma from corner endpoints.

---

## 7. Multiple rails, low-power cells and mode transitions

Unified Power Format (UPF, IEEE 1801) describes design-level power intent: supply sets, legal combinations, isolation, level shifting, retention, and power switches. The *physical* cell/IP model implements those decisions. UPF correctness verification cannot substitute for rail-resolved electrical characterization.

- **Level shifter.** A low-to-high shifter draws from input and output supply domains depending on topology, input slew, load and the voltage pair. Measure both. Check functional range across legal pairs including overlap and the case one domain powers down if the library specifies that mode. Forced invalid states can reveal back-powering but are not normal energy coefficients.
- **Isolation cell.** With clamp asserted, data may still arrive at the powered input side; characterize control timing, leakage and activity of the alive supply with dead source rail as permitted. Verify clamp remains valid throughout legal power sequencing.
- **Retention flop.** Measure active capture as well as save/restore pulses, hold/leakage in retention, isolation control and data that persists. The small always-on rail can be current-limited precisely when many bits simultaneously save/restore.
- **Header/footer switch.** Characterize on resistance or I–V under intended current and voltage, off-state leakage, control capacitance/delay, virtual-rail charging dynamics, body bias, and safe operating envelope. A single fixed resistance inferred from one load is only a local approximation. The switch network, distributed virtual rail, decap and enable sequence jointly determine inrush. Charge for virtual-rail capacitors and their settling loss must be counted separately from the switch's own internal command energy, once.

A useful inventory matrix is (instance, rail pins, legal mode, voltage tuple, temperature, event, included current/energy components). In Liberty, pg_pin describes power/ground connections and related_pg_pin associates power/ leakage with the appropriate rail if per-PG data is supplied. Signal pins can carry related_power_pin and related_ground_pin information. Never mix unqualified whole-cell totals with the same cell's per-rail totals. Some cells have current-carrying input/signal and bias ports too; specify the source and how receiver-side gate leakage is counted.

Worked budget: repeated low-to-high level-shifter event costs 0.8 fJ on 0.5 V rail and 3.2 fJ on 0.8 V rail, explicitly including external output-net energy (hypothetical). At 500 million specified events/s:

- low rail: 0.4 microW, 0.8 microA mean;
- high rail: 1.6 microW, 2 microA mean;
- total load power: 2 microW, total source current **cannot be inferred as 2 microW divided by either one of the voltages**.

Energy sums across rails, but charge/current and load limits remain separate. For a parent supply feeding both through converters, input energy/power includes conversion efficiency and quiescent losses; do not add output power on top of already counted converter input. For dynamic PI, use each rail's waveform and shared return geometry, not one synthesized pulse divided between rails.

For a wake-energy contract, measure complete sequence from known off/retained state to ready and declare whether output includes restored functional work and dependent modules. For example, a 2 nF virtual rail recharged from zero through an ordinary dissipative path from a stiff 0.7 V source draws $CV^2=0.98$ nJ in the idealized case. Other loads add energy, while ramped or charge-recovering supplies can differ; peak current and short-circuit losses are separate questions. Energy is not a fixed switch "per-enable toggle" independent of capacitance, initial voltage, ramp, and load switching.

---

## 8. SRAM, register-file and other hard-IP models

### 8.1 Why a memory toggle is not one stored-bit toggle

An SRAM read can be decomposed into decode, wordline drive, bitline precharge/charge redistribution, cell access, sensing, multiplexing and output drive. An SRAM write additionally drives bitlines and changes selected cell state (sometimes the value is unchanged but circuitry still toggles). Standby, retention, shutdown, wake, sleep control, optional voltage assists and repair/ECC (error correction code) can be different circuit paths with different rail requirements. A memory macro often has identical external data for successive reads even though internal sensing and restoration consume energy.

Characterize an exact macro configuration rather than merely "64 KiB SRAM." Include dimensions, depth/width, banking, data and byte masks, row/column muxing, ports, read/write latency, true multiported vs banked behavior, synchronous/asynchronous enable, data pattern, row/column transitions, address-Hamming distance, precharge timing, output loading, ECC/repair/spares, supply arrangement, operating modes, PVT, and mode entry/exit.

A legal operation starts before its first internal charge event and ends after the necessary recovery/restoration. For a pipelined memory, an interval of successive operations can amortize initial fill, but some internal resources overlap. Measure legal sequences of reads/writes and simultaneous port accesses, not just isolated events multiplied by a peak rate the macro cannot actually sustain. Characterize idle clock and disabled operation control separately if those internal circuits still run. The first access after sleep may cost extra energy and time not seen in a steady read stream.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    R["Accepted read / write + address, mask, data"] --> D["Decode and select word / bank"]
    D --> B["Bitline, precharge, sense or write"]
    B --> O["Mux / register / output"]
    O --> C["Restore / ready for next access"]
    S["Mode and supply"] --> D
    S --> B
    C -->|"repeating operation may overlap"| D
```

The macro interface should expose or let the integrator reliably derive accepted accesses (not requested accesses on a stalling interface). Event-energy tables can expose per-read/per-write and state powers or use Liberty pin/clock conditions. Do not use both as independent energy when they describe the same circuit. Some IPs also have a current waveform profile with per-rail and physical-port placement for PI; that is a different model aspect from the access-energy table.

Suppose one macro model explicitly includes all internal energy but excludes external signal-net energy and leakage. At 0.7 V and an illustrative fixed temperature:

| Quantity | Hypothetical value |
|---|---:|
| accepted read | 18 pJ/access |
| accepted write | 24 pJ/access |
| disabled-but-clocked overhead | 2 pJ/disabled cycle |
| active leakage | 1.1 mW |
| retention leakage | 0.25 mW |
| off leakage | 0.05 mW |
| complete entry+exit transition overhead above dwell baseline | 12 nJ |

Over a 1 ms active-mode interval at 500 MHz there are 500,000 cycles. If 200,000 accepted reads, 100,000 accepted writes and 200,000 disabled cycles (single-operation-per-cycle simplified contract), dynamic energy is $3.6+2.4+0.4=6.4$ microJ, leakage energy is 1.1 microJ, total 7.5 microJ, mean 7.5 mW **plus excluded external signal switching**. A logic toggle count on the data bus would miss this even if every data word were identical. 200,000 read requests rather than accepted reads could also produce wrong power if a bank arbitrates conflicts.

Compare keeping it in retention versus off over a known idle interval, assuming the only incremental off-entry/exit cost relative to staying retained is 12 nJ, excluding equal useful work and external costs. Static break-even is $12\text{ nJ}/(0.25-0.05)\text{ mW}=60$ microseconds. If off requires losing data and refill/checkpoint, add those incremental costs and require latency/state functionality before the decision. This directly changes architecture policy.

A register file built from discrete flop cells should use the mapped-instance model (including clock tree) or a validated high-level macro abstraction, not add both. For custom RF or SRAM, Liberty plus vendor macro models are the preferred reference. [OpenRAM](https://github.com/VLSIDA/OpenRAM) includes real compiler characterization workflows; [CACTI](https://github.com/HewlettPackard/cacti) estimates access energy, leakage, area and timing analytically for memory structures. Their target configurations and technology assumptions must be documented. CACTI's model of one organization or a fake SRAM timing/area abstract is not a transistor-extracted exact hard-macro power model. A threshold-flavor called "SRAM" in a PDK also does not establish that a complete SRAM macro exists.

### 8.2 PHY, SerDes, off-chip memory and the power accounting boundary

A physical-layer transceiver (PHY) may contain analog bias, PLLs (phase-locked loops), training and calibration, I/O drivers/receivers, termination, equalizers or link lanes, as well as digital controller-side logic. Its active, low-link-power, clock-off, training/retry and standby modes can have different static and dynamic components. A black box with "pJ/bit" is insufficient unless that number specifies:

1. Rate and encoded or useful bit definition, number of lanes, direction and traffic mix.
2. Supply rails, load/termination settings, swing, signal integrity conditions, temperature and mode.
3. Whether fixed bias, clock and package/channel/termination energy are included.
4. Overhead of coding, protocol framing, retraining, idle symbols, retry, startup and channel quality.
5. Which die and endpoint supplies the energy (TX, RX, controller, DRAM or system).

Use the exact IP vendor's qualified mode/rail models and corresponding measurement or datasheet methods; if not accessible, carry a bounded assumption rather than claiming extracted power. For DRAM/High Bandwidth Memory (HBM), separate controller/PHY on the accelerator die, the link and termination boundaries, and memory stacks' background/refresh/command-dependent energy. AC/DC supply currents in a data sheet under prescribed patterns are not directly per-command increments without subtracting the appropriate background and respecting mode/voltage definitions. [DRAMPower](https://github.com/tukl-msd/DRAMPower) uses supported memory specifications and command traces, and a simulator such as [Ramulator](https://github.com/CMU-SAFARI/ramulator) can provide command traces; verify exact HBM generation and version support rather than assuming one tool supports every stack.

A typical abstraction with documented event and residency semantics is

$$
E_{\rm IP}=
\sum_m P_{\rm background}(m)T_m+
\sum_c N_c E_{\rm incremental}(c,m)+
\sum_q N_q E_{\rm transition}(q)
$$

where $c$ may represent a command or encoded data transfer and $q$ a mode transition. Incremental cost is important: if a command-energy term already includes background over its duration then remove that duration from the residency term or redefine one coefficient. At an illustrative 1 pJ per physical bit, 400 Gb/s carries 0.4 W; if a payload uses only 320 Gb/s of the physical stream during that interval, transfer energy is 1.25 pJ per *payload* bit before adding anything excluded. If 0.6 W standing bias is explicitly excluded, actual power is 1.0 W, not 0.4 W. Neither this toy figure nor a normalized peak-bandwidth ratio characterizes HBM or a particular SerDes.

---

## 9. A practical re-characterization campaign (ASAP7-style)

The [ASU/ARM ASAP7 predictive 7-nm PDK](https://asap.asu.edu/) provides model-based technology collateral; the [kit repository](https://github.com/The-OpenROAD-Project/asap7) and published [design-flow paper](https://pages.hmc.edu/harris/research/asap7.pdf) provide descriptions and examples of library/extraction flows. It is predictive, not tied to a specific foundry silicon implementation. Exact contents and simulator compatibility depend on the library/PDK version and available extraction models. Verify the release in hand, not a presumed file path. The compact devices use BSIM-CMG (a multigate transistor model family); simulator support for that model and input dialect must be confirmed (a HSPICE deck is not automatically an ngspice input deck). A validated commercial SPICE/characterizer with licensed kit, or an open setup with confirmed model compatibility, can run the same measurand. [PrimeLib](https://www.synopsys.com/implementation-and-signoff/signoff/primelib.html) is one commercial example; Cadence Liberate is another family. Script option details and signoff acceptance are version- and flow-specific.

### 9.1 Staged workflow from files to V/f power data

1. **Freeze originals / inspect.** Record PDK, library views, process sections, simulator and extractor checksums and existing cell functions, supplies, threshold flavors, named corners and units. Do not overwrite the original library. Compare schematic CDL to parasitic CDL/PEX and pin order; identify any scaled physical representations before using geometry or parasitics.
2. **Device smoke test.** Single NMOS/PMOS test: DC $I_D$ versus $V_G$ at representative $V_D$, subthreshold slope, $I_{\rm off}$ and output conductance, capacitance and dynamic charge test where available. Verify flavor and temperature. These test model interpretation, not validate real process accuracy.
3. **Cell smoke test.** Same inverter at the original nominal corner, stable state leakage and rise/fall arcs against original table at matched slew, load and voltage/units. Compare schematic and extracted. Establish measurement convention and tolerance. Add NAND, buffer, flop, clock-gating and representative complex cells before sweeping all.
4. **Derive schedule.** Build legal state/arc list from cell function and sequential state semantics plus power intent. Generate actual device-level stimuli at each slew/load point for every legal PVT/rail tuple. Ensure clocks/data/reset initialized where required; set observation interval and baseline method. Characterize timing, capacitance, internal energy, leakage and PG waveform models as required; lower voltage may need much longer settle/period and valid-function checks.
5. **Automate jobs and validation.** Each job has a manifest entry, generated bench, simulator log, unit-tagged measurements, sampled PG waveforms, convergence status. Failure classification: naming/model-binding, unsupported device, electrical functional fail, numerical convergence, invalid setup, extraction/model mismatch. Retry only with controlled changes and keep original evidence. Never interpolate across a missing electrically invalid point.
6. **Construct models / compare.** Build state/arc/rail tables and metadata with a real characterizer or approved export method; inspect LUT dimensions, monotonic axis indexes, units, slew threshold conventions, technology identifiers, leakage states and fallback coverage. Hand-check reconstruction from currents. Use held-out points and entire short traces against SPICE, including gated clock and simultaneous inputs.
7. **Integrate into STA, synthesis and power tools.** Run a one-cell test and a small clocked block with known stimulus. Compile or load equivalent model views for each consumer. At matched netlist and RC use the new .lib in a fixed design flow to isolate voltage characterization from synthesis remapping. A second experiment can enable re-optimization to measure design-level benefits, but must not conflate the two. Validate gate count/reference clocks, propagated activity, gating and parasitic coverage, timing WNS/TNS (worst/total negative slack), internal/net/leakage partition and rail totals. Compare with original corner.
8. **Create a frequency-voltage characterization contract.** At each rail voltage run STA for a fixed netlist under declared PVT/RC and constraints; find highest frequency meeting project timing criteria or a conservative search over legal clocks. Evaluate representative workload power at the feasible points (actual activity/slew/leakage, not automatically frequency-scaled). Frequency is a design/path-level result, not determined by a single inverter or ring alone. Preserve failing path IDs and distinguish core logic, SRAM/PHY, clock and interface voltage limits. For analytical architecture models use the qualified operating points, interpolation rule and uncertainty; the V/f curve is specific to design/netlist, PVT, constraints, margin and operating mode.

For workload power at a point, the chain is functional simulation or emulation generating switching activity; gated clock/netlist/SDF or equivalent approved timing-aware reconstruction when needed; library timing/power models plus parasitic/SPEF and actual annotation; power analysis per instance/hierarchy and per rail. Gate-level extraction provides cell/internal and external-net partitions; it is not automatically a measurement of silicon, package input power, or a transient IR-drop simulation. Inspect coverage and all conditional/default power assumptions before using any number as a model fitting reference.

### 9.2 Example V/f interpretation

Suppose synthetic qualified fixed-netlist operating points at 0.70 V, 1.70 GHz and 0.65 V, 1.60 GHz. Assume workload uses exactly same accepted-event sequence but runtime depends on core cycles. Ideal external switching energy per completed workload scales by $(0.65/0.70)^2=0.8622$ (13.8% lower); ideal average switching power in a purely clock-bound interval scales by that factor times $1.60/1.70=0.9412$, giving 0.8115 (18.9% lower). Active time grows by $1.70/1.60=1.0625$, so leakage energy could increase even if leakage power falls modestly; memory-bound execution or frequency-dependent scheduling can change event sequence. Internal event energies have their own model, and actual timing margin may require higher rail voltage. This is why changing the V/f table in a simulator without recharacterizing the power terms and defining workload boundary gives an incomplete result.

To isolate PDN effects from voltage dependence, compare (a) same workload, ideal nominal rails, (b) ideal uniform reduced rails, and (c) nominal source with actual extracted resistive grid carrying nonuniform local loads. Case (b) tests voltage sensitivity, case (c) tests distribution loss/delay and local variation. For case (c), report source power, cell terminal power and grid loss separately with consistent voltages/currents; only a time-resolved power-integrity setup with suitable currents/package models justifies transient droop conclusions. Passing a static IR map plus SAIF average does not establish dynamic timing safety. See [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md).

---

## 10. Open ngspice lab: validate an energy measurement before trusting a library

This standalone teaching deck uses only ideal voltage sources, an inverter made from simple level-1 MOS models and a capacitor. It does not model FinFETs, calibrated device leakage, or a real cell. Its goal is to make supply-current integration and the external load term reproducible independently of proprietary PDKs. Run with an installed ngspice version supporting the .measure INTEG form (see [ngspice user's manual](https://ngspice.sourceforge.io/docs/ngspice-manual.pdf)). The script is a proposed reproducible exercise; no simulator run or measured technology result is claimed here.

```spice
* inv_energy.cir -- synthetic level-1 CMOS energy check
* SPICE current through VDD is positive into its positive terminal.
* Thus negative integrated I(VDD) is positive supply-delivered charge.
VDD vdd 0 DC 0.7
VA a 0 PULSE(0 0.7 1n 20p 20p 480p 1n)
MP y a vdd vdd PM_TOY L=0.18u W=2u
MN y a 0   0   NM_TOY L=0.18u W=1u
CL y 0 10f

.model NM_TOY NMOS (LEVEL=1 VTO=0.25 KP=200u LAMBDA=0.02)
.model PM_TOY PMOS (LEVEL=1 VTO=-0.25 KP=100u LAMBDA=0.02)
.tran 1p 5n 0 1p
* Complete steady-period window starts and ends before A rises.
.measure tran qdd_signed INTEG I(VDD) FROM=2.9n TO=3.9n
.measure tran ylow MIN V(y) FROM=2.9n TO=3.9n
.measure tran yhigh MAX V(y) FROM=2.9n TO=3.9n
.end
```

Run in batch mode, inspect the output:

```bash
ngspice -b -o inv_energy.log inv_energy.cir
```

Calculate the raw delivered energy in joules as $-0.7\,qdd_{\rm signed}$. Compare it to external full-cycle energy $10$ fF $\times(0.7)^2=4.9$ fJ. The window begins and ends while the source is low and should contain one input rise/output fall and one input fall/output rise. Verify yhigh and ylow reach near the expected rails; if they do not, the full-swing formula no longer describes the run. A practical exercise is to compare 5/10/20 fF, 20/80 ps input rise/fall (ensure period/hold allows settling), repeat with smaller transient step, inspect input-driver current and compare stable DC currents in two input states. Unit conversion: if signed integrated current is $-9.0\times10^{-15}$ C in one hypothetical trial, energy is 6.3 fJ. That is an example arithmetic result, not an observed simulator result. Test current sign against a known resistor driven by the same source. If waveform output is saved for independent Python integration, ensure sufficient time resolution and preserve the time column; integrate voltage/current samples with e.g. the trapezoidal rule in SI units.

A simple toy reference against total-supply accounting can detect bugs before a full campaign: add a grounded capacitor of known size, check the scale of change in cycle charge, then test a disabled logic path. Delta energy with load need not be exactly $V^2\Delta C$ because internal short-circuit energy/load trajectory can change; treat exact equality as a limiting ideal case, not a rule for transistors.

---

## 11. Release checks, debug triage, and day-to-day deliverables

The power engineer's job is not just to regenerate a successful .lib. It is to make the numerical assumptions inspectable across groups. A minimum model release package is:

| Delivered artifact | Owner / consumer | Acceptance proof |
|---|---|---|
| source manifest and revision lock | characterization/methodology; library, signoff, architecture | reproducible netlist/model/corner/bench inputs, include paths, tool version and checksums |
| valid arc/mode/state/rail coverage and limitations | library/IP to power engineer | every promised event modeled or explicit non-applicability; no non-converged entries masquerading as zero |
| raw current/voltage, event-energy, leakage, delay and slew measurements | characterization team | functional checks, numerical convergence, unit/sign and charge-integral ledger |
| machine-readable models (Liberty/macro/PG waveform) | power/STA/PI/implementation | parser/tool compatibility and same-cell cross-view mapping audit |
| held-out SPICE and block correlation report | methodology | absolute and relative error by cell family, rail, mode, corner, workload, waveform peak/time where required |
| operating-point and macro-mode catalog, validity masks | architectural, firmware and RTL power models | supported voltage/frequency and sequencing boundaries, provenance, uncertainty |
| downstream comparison at representative trace and regression gates | signoff / project review | same functionality and observation window, annotation coverage, timing feasibility, power boundary and no double count |
| issue and waiver log | all teams | open problems, owner, severity, recharacterization plan, qualified-versus-estimated labeling |

Compare error at the right level. If a block's total power is close but leakage under the sleep mode is wrong, that is a failed sleep-power model. If rail totals disagree but total watts match, that is a failed rail-budget model. If integrated energy is right but pulse peaks/positions are wrong, that is a failed droop model. Aggregate accuracy does not imply physical correctness.

Typical diagnostic order:

1. **Units / sign / provenance.** Was energy in fJ or pJ? Is leakage a per-cell scalar or nW unit? Did a model use VDD 0.7 V while report assumes 1.0 V? Are device and liberty flavors related?
2. **Boundary and denominator.** Is power reported on the same window, domain and mode? Were child hierarchies counted twice? Is package/VRM/MEM included on both sides? Is current by rail or source total?
3. **Arc and waveform selection.** Did clock activity, output-held arcs, conditions, simultaneous switching, receiver cap, and state probability map correctly? Is the trace gate-level or an RTL proxy?
4. **Physical context.** Did the tested load and slew match STA and actual extracted RC? Are topology, local voltage and temperature assumptions wrong? Do out-of-grid points dominate power or timing?
5. **Isolated reference.** Drive one cell or macro with the same conditions in SPICE and compare the raw per-rail supply integral and delay/slew; then expand to a small cluster; only then debug full design.

Example symptom-to-test map:

| Symptom | First discriminating test |
|---|---|
| Switching power approximately 2x reference | Pin a single toggling net, count rises vs all edges, check load energy included/excluded by table |
| Leakage differs only when gate clocks stop | Compare stable state distribution, special-cell rails, and whether fallback/default leakage substituted |
| Dynamic power overestimated on a register file | Determine whether a hard macro model and mapped flop representation were both counted; compare accepted ports |
| PI hotspots not matching energy profile | Audit PG pins, return paths, timing alignment, charge and peak waveforms, distributed loads and PDN model |
| Low-voltage tables show surprisingly low energy at highest frequency | Check failed/incomplete transitions and holdout timing; a nonfunctional transition can use little energy |
| Same cell at same PVT gives different values | Fix extraction topology, pin/source loads, simulator flavor/threshold, include order and leakage subtraction, compare in isolation |
| Good mean but poor memory-intensive workload | Test read/write/background, address/data dependence, controller/PHY/DRAM boundaries and legal concurrency |

Do not use a universal percentage accuracy claim for library or chip power. Set error tolerance per downstream decision and model class, record the evidence and acceptance near limits, and carry uncertainty upward. Exploratory modeling can use simplified data with bounds; tapeout signoff requires the project's qualified views and procedures. Open models are excellent for methodology validation but not a substitute for foundry qualification.

---

## Worked problems and interview drills

1. **A library energy table entry is 0.003 with 1 pF and 1 V units. At 500 million associated events/s, what is its dynamic-power contribution?** It is 0.003 pJ = 3 fJ per event, so 1.5 microW. Verify the entry represents internal energy and event direction before adding an external-net term. The library time unit controls time axes; it does not turn an energy into watts by itself.

2. **You see 0.8 V nominal source, 0.75 V local supply, and 10 mA DC branch burden through a series grid.** Source delivers 8 mW, load receives 7.5 mW, grid dissipates 0.5 mW (effective drop/branch current = 5 ohm). These illustrative steady quantities balance. If current changes at lower local voltage, re-solve rather than assuming 10 mA; for transient conditions capacitor/inductor stored-energy changes matter. No one-resistor example is a real PDN.

3. **A flop reports no output transitions but 200 MHz clock. Why nonzero dynamic power?** Its clock input and internal latch/control nodes still switch; some input/clock arcs do not have associated output transitions. Clock tree also draws switching and internal power even if the flop retains output. Use matched clock-conditioned arcs and net switching, not just Q's transitions.

4. **The macro's read energy is accurate and its average power still differs for a scan workload. What next?** Verify macro accesses in that test mode (may be disabled or controlled through dedicated test logic), idle clock behavior, supply states, external clock and output-net power, scan capture schedule and which hierarchy the macro model includes. A read coefficient is not a scan-mode model.

5. **Which output model would support near-term architecture DSE and which supports dynamic droop?** Per-mode leakage and per-event energy with validated counters/slew/load and legal voltage points may support design-space exploration (DSE). PI requires timed rail-current profiles, placement/PG ports, effective network and package models, and voltage-aware timing qualification. The first cannot alone prove the second.

6. **Why is recharacterizing ASAP7 at 0.45 V not merely changing nom_voltage in the .lib?** Scaling the field does not simulate new delay, slew, leakage, internal charge, capacitance, gate function/validity or macro retention constraints. The predictive compact-model validity range and the actual netlist/path must be assessed; new operating points require qualified data and STA.

7. **A power decrease after a Vt swap is not as large as predicted. What does characterization predict and what else matters?** Vt-dependent stable leakage and event energy may differ from a scalar ratio; resizing/buffering to recover timing, changed slew/load, clocking and activity can remove the anticipated saving. Compare same netlist activity first to isolate cell substitution, then closed design with equal functional throughput and timing constraints.

8. **What is the minimum characterization benchmark suite?** Single inverter device-model/supply sign sanity; small gate with output-held input arcs; flop with output stable and active clock; level shifter/retention or power switch if used; macro steady/active/transition with actual enabled accesses; held-out slew/load and PVT; small multi-cell SPICE vs tool trace and integrated/peak current comparison where the model promises waveform support.

## Design check

Match input slews, transition direction, side-input state and characterization conventions. Compare the relevant library arcs before scaling by event count.

**Read next**

- [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) (the instance-level power and PG-current inputs)
- [Low-Power Architecture](03_Low_Power_Architecture_and_Domain_Partitioning.md) (per-mode and per-rail costs)
- [Runtime Power Management](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) (energy and time to change states)

## Cross-references

- [Standard-Cell Libraries and Timing Characterization](../04_Synthesis/03_Standard_Cell_Libraries_and_Characterization.md) owns physical views, timing arc characterization and the timing-model side of CCS.
- [Power Fundamentals](01_Power_Fundamentals.md) gives the basic device power derivation; [Block Activity and Power](02_Block_Activity_and_Power.md) gives the event-rate and trace side.
- [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) connects the model outputs to cell-level estimates, PI, electromigration and voltage-aware timing.
- [Power Gating, Retention, and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) owns switch topology and control design; this chapter measures their electrical costs.

## References and evidence boundary

- Synopsys, [Liberty User Guides and Reference Manual Suite, Version 2017.06](https://media.c3d2.de/mgoblin_media/media_entries/659/Liberty_User_Guides_and_Reference_Manual_Suite_Version_2017.06.pdf), particularly power modeling, advanced low-power modeling, CCS power, internal-power calculation, and pin-level internal_power groups. Use the version supported by the actual consuming tools.
- Synopsys, [PrimeLib](https://www.synopsys.com/implementation-and-signoff/signoff/primelib.html), [PrimePower RTL-to-signoff](https://www.synopsys.com/implementation-and-signoff/signoff/primepower.html): commercial characterization and power-analysis capability context, not universal accuracy figures.
- L. T. Clark et al., [ASAP7: A 7-nm FinFET Predictive Process Design Kit](https://doi.org/10.1016/j.mejo.2016.04.006) (2016); [Design Flows and Collateral for the ASAP7 7nm FinFET Predictive PDK](https://pages.hmc.edu/harris/research/asap7.pdf); [author institute](https://asap.asu.edu/) and [kit source](https://github.com/The-OpenROAD-Project/asap7). Predictive technology collateral, not fabricated foundry silicon.
- ngspice, [User's Manual](https://ngspice.sourceforge.io/docs/ngspice-manual.pdf): branch-current measurement and transient analysis.
- [OpenSTA source](https://github.com/The-OpenROAD-Project/OpenSTA) and [power analysis examples](https://openroad.readthedocs.io/en/latest/main/openroad/sta/doc/Examples.html): check actual supported Liberty features, event/arc handling, and unit conventions at the version in use.
- [OpenRAM characterization documentation](https://github.com/VLSIDA/OpenRAM/blob/stable/docs/source/characterization.md); [CACTI repository](https://github.com/HewlettPackard/cacti): open macro generation/characterization and architectural estimation, respectively.
- [DRAMPower source](https://github.com/tukl-msd/DRAMPower); [Ramulator source](https://github.com/CMU-SAFARI/ramulator): command-trace memory modeling, only for the corresponding supported specifications and configurations.

---

⬅ [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) · [Power track index](00_Index.md)
