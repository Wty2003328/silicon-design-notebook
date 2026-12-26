# EM, Electrothermal, and Reliability Signoff — Making the Chip Survive Its Mission

[Course](../Start_Here_Learning_Path.md) · [Section](00_Index.md) · [How the tools work](../Tool_Theory.md)

**A short burst meets average current limits. What other reliability checks are needed?**

> **Prerequisites** · [Power Fundamentals](01_Power_Fundamentals.md) (power and leakage), [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) (electrical and thermal budgets), [PDN, Static and Dynamic IR Drop](15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md) (current waveforms and extracted power grids), [Signal Integrity and Reliability](../05_Backend_Physical_Design/02_Signal_Integrity_Reliability.md) (physical failure mechanisms), [IC Packaging](../07_Manufacturing_and_Bringup/02_IC_Packaging.md) (die, package and cooling boundaries).

---

## 0. The design problem

Passing timing and functional verification on a fresh chip does not prove that the chip is safe to operate throughout its intended life. A transient voltage drop (IR drop) asks whether enough voltage reaches devices **at a specific instant**; electromigration (EM) asks whether stressed interconnect remains reliable **over a mission profile**. Thermal analysis asks whether local device and metal temperatures stay within their safe operating envelope. Aging asks whether device parameters and insulation remain within assumptions as stress accumulates. These are related but not interchangeable.

Consider a chip whose average rail power is within budget, whose most active accelerator has a marginal power-grid via, and whose test mode shifts every clock domain concurrently. The device can pass its normal simulation, fail a test pattern through supply droop, and slowly develop a power-grid open in the field. These three observations have different observables, causes, timescales, and remedies.

| Claim | Observable | Characteristic window | Signoff owner / partner |
|---|---|---|---|
| Rail delivers voltage | minimum effective cell supply, overshoot, duration, path slack | transient through sustained state | power integrity (PI) + STA |
| Conductors survive stress | line/via currents and temperature, rule utilization, lifetime evidence | waveform through mission life | EM + foundry/reliability |
| Junction and package stay within thermal limits | temperature map, gradient, transient maximum | burst through cooling equilibrium | thermal + package + power |
| Transistors remain functional | aged timing, SRAM operating envelope, leakage, approved operating voltages | mission life plus recoverable stress | library/device reliability + STA |
| Test measures defects, not test-induced stress | pattern-specific currents, capture timing, test coverage, temperature | scan edge, pattern set, tester dwell | DFT/ATPG + PI + test |

There is **no universal current-density, lifetime, junction-temperature, or percent-droop limit**. Every limit must be tied to the process design kit (PDK), stack, IP specification, product mission, and a qualified analysis deck (the process-specific models, rules, and run settings consumed by a signoff tool). All numbers below are deliberately illustrative engineering exercises, not production process design rules.

---

## 1. From product intent to a reliability analysis specification

### 1.1 The contract before the solver

The power engineer should not accept a request saying only "run EM/IR on the latest GDS." The geometric layout by itself contains neither the loads nor their temporal stress, and a voltage map without a current source and thermal boundary is not reproducible.

Define the **mission profile**: what the product can do, for how long, under which electrical and environmental conditions. Product requirements supply intended life, allowable failure rate or reliability percentile, voltage/frequency operating performance points (OPPs), allowable junction temperature, cooling envelope, active and standby use cases, on/off events, and manufacturing-test limits. Include realistic simultaneous operation. Do not average out short legal high-load bursts unless the chosen metric and qualified rule explicitly permit averaging.

Example mission ledger (fictional values only):

| Mode | Calendar residency | VDD | f | Activity source | Ambient / cooling | Why include it |
|---|---:|---:|---:|---|---|---|
| Idle-retentive | 65% | 0.55 V retention rail | clocks mostly off | idle firmware trace | product low-airflow case | leakage and retention-path stress |
| Typical inference | 25% | 0.75 V | 1.0 GHz | mixed held-out inference workload | normal forced air | sustained EM/temperature |
| Turbo | 10% | 0.85 V | 1.4 GHz | compute and memory stress cases | maximum allowed inlet temperature | high current + hot spot |
| Wake-up | event count/day; overlaps transitions | 0.55→0.85 V | initially stopped | switch-sequence waveform | hot and cold | rush current, virtual-rail and switch stress |
| Scan shift / capture / BIST | patterns/device, production and periodic field tests | test OPP | separate shift, at-speed capture | actual compressed patterns | tester/socket boundary | test IR, EM/RMS and thermal checks |

The residency percentages describe *functional calendar time*. The event count is separate: adding wake-up percentages to a distribution already summing to 100% double counts. Manufacturing stress is accounted for in the qualified test model, not by treating it as another continuous functional workload.

For each scenario request:

- PDK release, qualified tool and version, device and interconnect corner, metal stack, design lifetime/reliability level, and analysis-deck revision.
- Extracted power/ground connectivity and resistance, local cell-pin connections, via arrays and dimensions, power-bump positions, package and board electrical models, and source reference planes. Signal EM requires the signal netlist and routing parasitics, not just the PG grid.
- Library/device active and leakage power, current profiles where available, IP macro per-rail activity and models (including hard-macro internal checks or supplier signoff evidence), clock tree and test configuration.
- Workload/region-of-interest (ROI), waveform time base, activity coverage, operating voltage/frequency history, power-domain states, mode residency and transition policy.
- Physical heat sources and coordinates; thermal material layers, heat capacity/conductivity, interfaces, heat sink, airflow or coolant, ambient/inlet boundary, and initial temperature.
- Acceptance: which rules, corners and windows must be clean, how model validity and numerical convergence are checked, who may accept an exception, and what evidence must be retained.

A design is not ready when a worst number improves; it is ready when every required scenario has a relevant, auditable disposition.

### 1.2 Ownership and checkpointing

Power analysis owns load construction and validation. Physical design owns the actual connectivity, metal/via geometry and route modifications. Package and board teams supply boundary models, not one unexplained "package derate." Thermal engineers identify boundary conditions and interface uncertainties. Architecture/firmware owns the mission distribution, throttling and legal power-state transitions. DFT owns pattern generation, clocking, and fault observability. Device/foundry reliability owns rule qualification and statistical lifetime assumptions. The signoff lead assembles approval evidence. These responsibilities often overlap by company, but someone must own each artifact.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":32,"padding":8,"wrappingWidth":135,"diagramPadding":12}}}%%
flowchart TD
    M["Mission profile and legal modes"] --> A["Activity and power<br/>Rail, location and time"]
    G["Layout, netlist, package and grid RC"] --> V["Solve rail current and voltage"]
    A --> V
    V --> H["Cell and I²R heating"]
    H --> T["Solve temperature field"]
    B["Stack, cooling and boundary conditions"] --> T
    T -->|"Update resistance and leakage"| V
    V --> X["Converged electrical and thermal maps"]
    T --> X
    X --> E["Line, via and cell EM checks"]
    X --> L["Aging and test stress"]
    X --> S["Voltage-aware timing"]
    L --> S
    E --> D{"All checks pass?"}
    S --> D
    L --> D
    D -->|"No"| F["Repair layout and repeat extraction"]
    D -->|"Yes"| R["Freeze reports and release manifest"]
```

The feedback from temperature to electrical analysis is physical, not a procedural nicety: hotter cells leak more in many operating regimes; hot metal changes resistance; the changed electrical solution changes both droop and heat.

---

## 2. Electromigration — from electron wind to an actual rule

### 2.1 The mechanism, not just the equation

Electrons flowing through metal exchange momentum with atoms. Atoms can diffuse along surfaces, interfaces, grain boundaries, or through the lattice depending on material and geometry. Electron wind can bias atomic motion. An interconnect may initially be electrically continuous yet progressively develop depleted regions (voids), increasing resistance or eventually interrupting current, and accumulated material may produce protrusions or other mechanical damage.

A useful one-dimensional flux model, with a consistent choice of sign convention, is:

$$
\mathcal{J}_a = \frac{D C_a}{k_B T}
\left[ Z^* e \rho j - \Omega\frac{\partial\sigma}{\partial x}\right].
$$

- $\mathcal{J}_a$ is atomic flux per area and time; $D$ is atomic diffusivity (m²/s), $C_a$ atomic concentration (atoms/m³).
- $j$ is signed electrical current density (A/m²), $\rho$ resistivity (Ω m); $Z^*e\rho j$ is the effective electric driving force (N). $Z^*$ includes the sign for the chosen current convention.
- $\sigma$ is the stress variable under a selected sign convention, and $\Omega$ is atomic volume (m³); $\Omega\,\partial_x\sigma$ has units of force.
- $T$ is absolute temperature. The simplified equation assumes constant composition and neglects explicit thermal-gradient and chemical-composition terms.

If flux into a small volume differs from flux out, atoms accumulate or are depleted. The continuity equation for an isolated uniform conductor is $\partial C_a/\partial t=-\partial \mathcal{J}_a/\partial x$. A via, width transition, interface, local temperature gradient, or branched junction can change flux even when current is conserved. Therefore **current density identifies stress, but flux divergence and boundary conditions help locate failure.**

A more detailed physics-based model couples atomic flux to mechanical stress over time; the Korhonen model is one foundation [3]. Once a void changes cross-section, current redistributes, so stress in neighboring segments can change. Production design rules commonly abstract these phenomena into characterized geometry-, material-, temperature-, direction-, and waveform-dependent limits. Do not replace such a deck with a hand-coded flux model simply because it has more physics.

### 2.2 Black's relation: use it for sensitivity, not universal qualification

For a characterized failure mechanism and structure, an empirical accelerated-stress model is:

$$
t_f = A j^{-n} \exp\left(\frac{E_a}{k_B T}\right).
$$

Here $t_f$ is the calibrated characteristic failure time, $A$ includes process, geometry, units and fit convention, $n$ is an empirical current-density exponent, and $E_a$ is activation energy. Black's 1969 work [1] established influential current- and temperature-dependent EM models. The fitted failure statistic could be mean time to failure or a characteristic/median time, depending on the dataset and model; a mean is **not** a guarantee about every device.

For the same mechanism and structure, divide two conditions to eliminate $A$:

$$
\frac{t_{f,2}}{t_{f,1}} =
\left(\frac{j_1}{j_2}\right)^n
\exp\!\left(\frac{E_a}{k_B}\left[\frac1{T_2}-\frac1{T_1}\right]\right).
$$

**Worked example:** use illustrative $n=2$, $E_a=0.7$ eV and $k_B=8.61733\times 10^{-5}$ eV/K. The same evaluated conductor goes from 85 °C to 105 °C and carries 20% higher current density. Thus

$$
\frac{t_{f,2}}{t_{f,1}} =
(1/1.2)^2
\exp\left(
8123.16[1/378.15-1/358.15]
\right) \approx 0.209.
$$

An otherwise identical condition has about 4.8 times the relative damage rate in this toy model. It does **not** follow that a rule-passing wire now fails at a particular calendar date: the lifetime distribution, geometry, mechanism, and process qualification are missing. At design review use this to show why temperature and current reductions should be co-optimized, then rerun the real rule.

For reliability targets, a product may be constrained by a maximum fraction failed, not median lifetime. For example if the calibrated time-to-failure population is lognormal, then $F(t)=\Phi((\ln t-\mu)/s)$, with log-location $\mu$ and log-standard-deviation $s$. The 1% failure quantile is $\exp(\mu+s\Phi^{-1}(0.01))$ and is much smaller than median $\exp(\mu)$ for broad distributions. A chip with many candidate failure sites needs a system reliability allocation; summing small individual failure probabilities is an upper bound, not an assumption that all failures are independent. Neither $A$ nor $n$ is transferable across unrelated layers, liners, via types, or process nodes.

### 2.3 Why Blech short-length behavior is conditional

In a confined metal line, redistribution can generate a stress gradient opposing electromigration. With blocked atomic boundaries and uniform current density, zero steady-state atomic flux requires

$$
\frac{\partial\sigma}{\partial x} = \frac{Z^* e \rho j}{\Omega}.
$$

Integrating a segment of physical length $L$ gives

$$
|\Delta\sigma| = \frac{|Z^*|e\rho |j|L}{\Omega}.
$$

If the stress difference sustainable before failure in this specific line is $\Delta\sigma_{crit}$, the idealized critical product is

$$
(|j|L)_{crit} = \frac{\Delta\sigma_{crit}\Omega}{|Z^*|e\rho}.
$$

Blech's experiments found a length-dependent EM threshold in an aluminum-film system [2]; the physical effect motivates conditional length rules. A branch network, via reservoir, temperature-dependent diffusivity, initial stress, blocking boundaries, confinement, or failure mechanism can invalidate simple application of the formula. A short line is not automatically immune to all EM, via damage, or thermal and dielectric failure. Use a Blech exemption only where the qualified rule explicitly recognizes that geometry, direction, stress state, and effective length. Do not split a long conductive line into arbitrary extraction segments to manufacture exemptions. Segmentation belongs to the atomic-transport model, not the file format.

### 2.4 Current statistics: there is no single "EM current"

Choose a consistent direction along a branch and evaluate one relevant window $W$:

$$
I_{mean}={1\over W}\int_0^W i(t)\,dt,\qquad
I_{abs}={1\over W}\int_0^W |i(t)|\,dt,
$$
$$
I_+={1\over W}\int_0^W\max(i(t),0)\,dt,\qquad
I_-={1\over W}\int_0^W\max(-i(t),0)\,dt,
$$
$$
I_{RMS}=\sqrt{{1\over W}\int_0^W i(t)^2\,dt},\qquad I_{pk}=\max_t|i(t)|.
$$

All currents have units of amperes; $I_{mean}=I_+-I_-$ and $I_{abs}=I_++I_-$. Notice $|I_{mean}|\le I_{abs}\le I_{RMS}\le I_{pk}$ for a common window. A rule might specify positive and negative averages independently, direction-weighted damage or recovery, pulse width/duty constraints, RMS or peak with a specified time support, a current-density metric normalized to effective width, or an explicit stress solver.

| Metric | Representative purpose | What not to infer |
|---|---|---|
| DC / signed mean | unidirectional net mass-transport stress under an approved quasi-steady model | that transient or reversal stress is irrelevant |
| positive, negative, absolute average | capture directional charge and total transported charge; possible inputs to qualified AC rules | that absolute average is always the correct EM metric |
| RMS | $I^2R$ average heating if $R$ approximately constant in the window; may be an explicit process rule | that bidirectional current cancels its RMS heating |
| peak + duration | pulse/instantaneous current limit, current crowding and short thermal excursion | that a peak alone sets lifetime without its duration/repetition |
| mission-weighted stress | time in each validated current-temperature regime | that damage from different regimes adds linearly without qualification |

**Trace two wires, same 1 ns period.**

- Wire A: +2 mA for 100 ps, then zero for 900 ps. $I_{mean}=I_{abs}=0.2$ mA, $I_{RMS}=0.632$ mA, $I_{pk}=2$ mA.
- Wire B: +2 mA for 100 ps, −2 mA for 100 ps, zero for 800 ps. Signed mean is zero; absolute average is 0.4 mA; RMS is 0.894 mA; peak is 2 mA.

At fixed resistance 10 Ω, A dissipates $0.632^2\times10\ \mu$W ≈ 4 µW and B dissipates 8 µW. Wire B may have less net directional EM driving stress but **twice the Joule heat**, and the reversals do not guarantee cancellation of accumulated mechanical stress or via damage. The depletion and accumulation interfaces, waveform history, thermal acceleration, recovery kinetics and directional rules determine the result.

A signal driving capacitance has charge packets approximately $CV$ on each full transition, not a constant DC current. Clock nets may be active every cycle, which is not the same as current continuously flowing 100% of each period. Power/ground networks often have unidirectional net load currents but local branches with decap discharge, recharge or current redistribution can reverse. Inspect the actual waveform or qualified abstraction.

If a deck gives alternate AC and DC limits, apply the correct *metric and qualification* rather than multiplying a DC limit by an arbitrary "2×" or "10×." Pulsed-current experiments on distinct materials and geometries have shown that a simple average-current lifetime model is not universally predictive [4].

### 2.5 Duty, temperature and mission accumulation

A simple illustrative irreversible damage model treats the instantaneous damage rate as proportional to $j^n \exp[-E_a/(k_B T)]$. If regime changes are slow relative to its assumed stress response, temperature is constant within each regime, there is no recovery, and the same calibrated mechanism remains valid, normalize damage rate to a reference:

$$
a_m =
\left(\frac{|j_m|}{|j_{ref}|}\right)^n
\exp\!\left[\frac{E_a}{k_B}\left(\frac{1}{T_{ref}}-\frac{1}{T_m}\right)\right],\qquad
D_{rel}=\sum_m d_m a_m,\quad \sum_m d_m=1.
$$

$d_m$ is fractional time, $a_m$ dimensionless relative damage rate, and $D_{rel}$ damage over the mission relative to constant reference stress over the same duration. This linear accumulation is a *screening model*, not a substitute for foundry duty-cycle/recovery rules.

Example: 10% at $1.2j_{ref}$ and 105 °C, 90% at $0.5j_{ref}$ and 85 °C; reference temperature 85 °C, $n=2$, $E_a=0.7$ eV. Then $a_{turbo}\approx4.78$, $a_{low}=0.25$, and $D_{rel}=0.1(4.78)+0.9(0.25)=0.703$. Using average current density $0.57j_{ref}$ at reference temperature would give 0.325 and understate the example stress. Replacing temperature by an average without respecting its correlation with current can likewise be wrong.

The value of the model is operational: it shows why residency histograms and temperature profiles matter. If product policy changes turbo from 10% to 30%, compute the new mission evidence; do not assume the old signoff remains valid. For alternating stress and backstress evolution, recovery, stress saturation behavior, or mechanism changes, this simplified accumulation breaks down.

---

## 3. The geometry and signal cases that distinguish a real EM engineer

### 3.1 Line rule and width: from a current to a first-pass candidate

Assuming a uniform conductor and a hypothetical limit $j_{max}$, the geometric screening equation is

$$
j = I/(wt),\qquad w_{min}=I/(j_{max}t).
$$

A fictional 2 mA path, thickness $0.20\ \mu$m, width $0.50\ \mu$m has cross-section $0.10\ \mu$m² = $10^{-9}$ cm², giving $j=2\times10^6$ A/cm². Suppose a **toy** limit of $1.5\times10^6$ A/cm² applies at the relevant temperature. First-pass width is $0.667\ \mu$m. A 0.75 µm proposal seems comfortable. The actual new layout still needs extraction and rerunning because:

- effective cross-section may differ from drawn width due to process etch, liner and thickness variation;
- short-line eligibility/width-dependent rules may differ;
- widening a branch decreases resistance, redistributing current from adjacent paths;
- a landing pad, endcap, neck-down or via transition can remain the limiting geometry;
- signal-wire widening changes routing area, coupling and capacitance;
- power-grid widening can steal signal tracks, causing timing ECOs with new power consumption.

For a simple example with fixed total load current, two parallel branches initially have $R_A=10$ mΩ, $R_B=10$ mΩ and carry 100 mA total, 50 mA each. Widening A to half its resistance yields 66.7/33.3 mA if total current is fixed, rather than 50/50 mA. The A current rises by 33%; if its connecting vias did not change, their stress worsens. For voltage-dependent loads, total current can change as well.

### 3.2 Vias: use per-cut current, not a count

A via connects layers through a finite conductive cross-section and a material interface. Its line entrance/exit geometry can crowd current into nearby cuts. Direction and topology matter for EM; some decks specify different upward/downward cut limits, effective width, end configuration, multi-cut derating, enclosure constraints, and separate contact or cell-pin rules.

Trace a 6 mA branch through four vias. Equal sharing assumes 1.5 mA each; the extracted distributed network instead reports 2.4, 1.6, 1.1, 0.9 mA. A toy 2 mA/cut limit gives utilization ratios 1.20, 0.80, 0.55, 0.45. The count-based calculation incorrectly reports 75% for the entire array. The first via fails although average capacity seems sufficient. The cause may be the rail entering a corner rather than its center.

**Physical remedies and their conditions:**

| Remedy | When it helps | Recheck |
|---|---|---|
| add cuts / larger qualified via array | limiting transition has space and well-distributed current | enclosure, spacing, per-cut current, effective resistance |
| widen the landing metal or change entry direction | current crowds into nearest cuts | all directions/branches, adjacent track blockage |
| add parallel feed from separate source region | same path carries too much load; a second reachable source exists | new source/return paths, package budget and other grid branches |
| move a high-current instance closer to stronger grid | current hotspot follows localized demand | signal timing, connectivity, neighboring IR and thermal hot spots |
| reduce workload activity or stagger wake | transient or sustained stress caused by legal operating scheduling | architectural latency, functional guarantee, coverage, mission assumptions |

Redundancy improves tolerance to defects only if extracted sharing and an applicable reliability model support the claim. To study potential post-void rerouting one may perturb resistance/open one candidate cut in a model, but lifetime prediction across progressive damage requires qualified stress and geometry evolution, not arbitrary fault insertion.

### 3.3 Other EM targets, beyond large VDD straps

PV (physical verification) connectivity and EM are different: a DRC-clean, LVS-matching net can still be electrically unreliable.

- **Power and return grid:** assess both rails, local standard-cell rails, straps, rings, mesh intersections, headers/footers in switched rails, always-on paths, tap distribution, bumps and package conductors. Return currents do not disappear into ideal ground.
- **Signals and clocks:** driver strength, extracted distributed resistance/capacitance, simultaneous activity, duty/frequency and slew determine local branch current. Do not use a hierarchy's average toggle rate to replace a high-fanout clock or highly correlated burst. A buffer's output and supply pin can both be stressed.
- **Cell EM:** backend interconnect checking may not cover buried internal metal/contact/pin paths in standard cells; cell EM constraints or qualified library data set the legal slew, load, drive current and activity domain. A larger buffer can fix timing and violate cell or downstream signal EM.
- **Macro/IP EM:** hard SRAM bitlines, wordline drivers, PHY termination, analog regulators and sense circuits are not observable from an abstract LEF boundary. The IP vendor owns internal evidence; integrators own boundary pin/strap/via and mode constraints. Confirm simultaneous port use, duty, clock/refresh, power state, V/f/T and variation are covered.
- **Power switch fabric:** flow includes steady load and wake inrush. A distributed switch ring can carry unequal current; look at switch devices, virtual-rail connectors and always-on control supplies as well as the main rail. Sequencing is only a valid fix if the sequencer really enforces the limit in reset, test and firmware recovery.

A practical EM report should show object ID, geometry and layer, coordinates, net and branch direction, metric, actual current or density, applicable limit, utilization ratio, temperature, source mode/window, and rule ID. A heatmap without those fields is a locator, not adequate closure evidence.

---

## 4. Temperature — when average watts cease to be a useful predictor

### 4.1 From heat equation to RC compact model

Conservation of energy in a solid with heat capacity and conduction gives

$$
\rho_m c_p\,\frac{\partial T(\mathbf{x},t)}{\partial t}
=\nabla\cdot(\kappa(\mathbf{x},T)\nabla T)+q'''(\mathbf{x},t),
$$

where material mass density $\rho_m$ is kg/m³, specific heat $c_p$ J/(kg K), thermal conductivity $\kappa$ W/(m K), and volumetric heat generation $q'''$ W/m³. $\rho_m$ here is not electrical resistivity. Boundary conditions define what heat can leave and where. At a convective surface, heat flux out can be modeled by $-\kappa\nabla T\cdot \hat n=h(T-T_{fluid})$, with heat transfer coefficient $h$ W/(m² K). Actual convection/cold-plate conditions may need fluid or experimentally correlated models.

Discretize a slab of thickness $L$, area $A$, constant $\kappa$:

$$
R_\theta={L\over \kappa A}\quad[\mathrm{K/W}],\qquad C_\theta=\rho_m c_p LA\quad[\mathrm{J/K}].
$$

A contact/interface may have a separately characterized thermal resistance, not just the bulk material value. The circuit analogy: electrical voltage corresponds to temperature rise, current to heat flow (W), conductance to inverse thermal resistance, and capacitance to stored heat per degree. For a single lumped node:

$$
C_\theta {dT\over dt}=P(t)-{T-T_a\over R_\theta}.
$$

At fixed step power, $T(t)=T_a+P R_\theta+(T_0-T_a-P R_\theta)e^{-t/(R_\theta C_\theta)}$. At steady state, temperature rise is $P R_\theta$. A $40$ W, 5 ms burst into a node with $R_\theta=1$ K/W and $C_\theta=0.02$ J/K has $\tau=20$ ms and from ambient raises it $40(1-e^{-0.25})=8.85$ K, not 40 K yet. If the node starts warm after previous work, this result changes with initial temperature. Repeated bursts can pile up thermally; an isolated-window peak-power limit is not a sufficient thermal policy.

Real chips have lateral heat spreading, vertical paths and many time constants. Use a network of thermal nodes:

$$
\mathbf C_\theta \dot{\boldsymbol\theta}+\mathbf G_\theta\boldsymbol\theta
=\mathbf P,\qquad \boldsymbol\theta=\mathbf T-T_a\mathbf{1}.
$$

Assume constant properties and equal fixed ambient/reference boundary; otherwise include boundary source terms. $\mathbf G_\theta$ contains diagonal total conductance and negative off-diagonal mutual conductance. At steady state, $\boldsymbol\theta=\mathbf G_\theta^{-1}\mathbf P$. A compact model such as HotSpot [5,6] is excellent for architecture exploration and thermal-policy prototyping when floorplan/package assumptions are supplied. Finite-element (FEM) or finite-volume analysis resolves three-dimensional materials, irregular heat sources, detailed package geometry and boundary conditions; computational cost is higher and mesh/material/calibration errors remain. Signoff requires a qualified model and tested boundary, not a claim that a finer mesh is automatically accurate.

### 4.2 Same power, different floorplan temperature

Two blocks each have 1 W/K vertical conductance to the same boundary, and 0.25 W/K coupling conductance to each other. Ambient = 30 °C. With power in watts:

$$
\begin{bmatrix}1.25&-0.25\\-0.25&1.25\end{bmatrix}
\begin{bmatrix}\theta_A\\\theta_B\end{bmatrix}=
\begin{bmatrix}P_A\\P_B\end{bmatrix}.
$$

For (30 W, 10 W), inversion gives $(\theta_A,\theta_B)=(26.67,13.33)$ K, so the hotspot is 56.67 °C. For (20 W, 20 W), both rise 20 K and hotspot is 50 °C. Both consume 40 W, and both reject 40 W through their combined vertical paths. **Spatial distribution alone changes the hottest temperature by 6.67 K.** The average die temperature in this symmetrical toy case is equal; the hottest operating constraint is not.

Moving high-activity logic beside a cooler block or changing compute scheduling can reduce hotspots at equal total power. In production such a suggestion must be verified with actual heat-source area, interconnect proximity, placement and timing impacts, neighboring chiplets, and cooling boundary.

### 4.3 Make a heat map that obeys energy conservation

Map electrical power to material and position, not just a block name:

1. For each instance/macromodel, determine whether reported power is dissipated locally, in attached on-die signal routing, shared domain circuits, or off-die components. Associate instance coordinate and region, rail and time bin.
2. Include on-die grid Joule heating $I^2R$ and power switch/regulator losses at their physical locations, but avoid double-counting if the report's source-power boundary already includes them. Place off-chip voltage-regulator losses on the board's thermal model, not on the die.
3. For macro power distributed over its area, use an IP-supplied spatial map if available. An SRAM's bank periphery and bit array or a PHY's driver lanes can have unequal density; uniform W/mm² hides those distinctions.
4. Align die/chiplet coordinate systems, orientation transformations, stack layer indices and units. A mirrored/misaligned floorplan can make the hot plot visually plausible yet physically wrong.
5. Verify integrated total equals the intended heat boundary and check all material/interfacial paths: die thickness, thermal interface material (TIM), lid/heat spreader, substrate, backside stack, heat sink or cold plate, coolant inlet/flow, and external neighbor loads.
6. Sweep environmental and contact uncertainties (e.g. maximum inlet temperature, TIM thickness/tolerance, fan/coolant conditions) against allowed product configurations.

Electrical source power $V_{src}I_{src}$ is not necessarily all cell heat. With ideal capacitors or inductors and a finite time interval there is also change in stored electromagnetic energy. In periodic steady-state or over a sufficiently long matched-energy interval,

$$
E_{source}=E_{cell}+E_{grid}+E_{other}
$$

for a correctly bounded system. During a rail ramp or wake-up include $\Delta E_{storage}$. Distinguish this from thermal storage $C_\theta\,\Delta T$, which is not another electrical load.

### 4.4 Where the temperature model can fail

- An average power trace sampled at 100 ms suitable for a slow heat sink may miss 1 ms hotspots if die nodes have shorter relevant time constants. Choose timestep based on fastest retained thermal dynamics and sample workload power accordingly; check convergence against smaller steps and a refined spatial mesh.
- $\theta_{JA}$ (junction-to-ambient thermal resistance) is a property measured/reported under particular package and environmental conditions; it is not a universal portable scalar. Do not use a data-sheet board-test value as a cold-plate or tester-socket boundary.
- Ambient temperature, average junction temperature, maximum local junction temperature, interconnect temperature after local self-heating, and sensor-reported temperature are five different quantities.
- A sensor has spatial offset, accuracy, ADC quantization, response lag, and sampling/firmware delay. A simulated hotspot at 105 °C does not imply a sensor can trigger exactly at 105 °C. Guardbands and control verification bridge the difference.
- Package power alone may hide stacked die, interposer, HBM, PHY, and regulator heat paths; validate each component's junction/operating envelope.
- Don't confuse a model fitted to one fan setting/waveform with proof of a different product variant. Hold out workloads and cooling states where possible.

---

## 5. Coupled electrothermal iteration

### 5.1 Derive the feedback before invoking a solver

Electrical resistance rises with temperature over a qualified range; for a local toy linear model, $R(T)=R_0[1+\alpha_R(T-T_0)]$. $\alpha_R$ is K$^{-1}$ and depends on material/geometry/model. Leakage often increases with temperature (its relationship depends on VDD, device, state, and process). A hot block therefore can draw extra current, suffer more droop, heat its metal and neighbors, or be throttled by the PMU (power management unit).

For a single node with fixed non-leakage power $P_d$ and illustrative leakage $P_L(T)=P_{L0} e^{\beta(T-T_a)}$ where $\beta$ is inverse kelvin, steady-state temperature rise obeys

$$
\theta=R_\theta[P_d+P_{L0}e^{\beta\theta}].
$$

Linearizing the thermal dynamics about an equilibrium $\theta^*$ gives

$$
C_\theta {d\,\delta\theta\over dt}=
\left[\frac{dP}{dT}\Big|_{T^*}-{1\over R_\theta}\right]\delta\theta .
$$

For this scalar model, the equilibrium is locally asymptotically stable when the dimensionless loop gain $R_\theta \frac{dP}{dT}<1$. At equality the linearized restoring term vanishes; beyond it positive perturbations grow in this model. Stability is **not** the same as meeting a maximum temperature: a stable equilibrium can be unacceptably hot. Nor does a numerical solver's divergence by itself prove physical thermal runaway; it can result from bad iterations, discretization or model extrapolation.

For multiple temperature nodes and coupled electrical loads, the dynamic local condition is determined by the eigenvalues of $\mathbf C_\theta^{-1}(\mathbf J_P-\mathbf G_\theta)$, where $\mathbf J_P$ is the Jacobian of temperature-dependent power including the response of electrical variables. All real parts must be negative in the applicable continuous model; the simple scalar gain is then only intuition.

**Numerical example.** Let $T_a=35$ °C, $R_\theta=1$ K/W, $P_d=20$ W, $P_{L0}=2$ W, $\beta=0.03$/K. A constant leakage estimate predicts a 57 °C equilibrium. The coupled fixed point is instead approximately $\theta^*=24.12$ K (59.12 °C), since $20+2e^{0.03(24.12)}\approx24.12$. The local loop gain is $1\times0.03\times4.12\approx0.124$. If a fictional limit is 58 °C, constant leakage incorrectly passes while coupled analysis fails, even though it is stable.

### 5.2 Actual iteration sequence

A steady-state or quasi-steady coupled solve:

1. Initialize temperature from ambient, known warm state, or a prior matched scenario.
2. Select models/resistance/leakage using local temperatures and process; set actual sources and voltage-domain states. Map workload activity/current to physical instances and rail sources.
3. Solve PDN and load currents, including both supply and return. If the load model depends on voltage, honor its specified validity and iterate or use a coupled nonlinear solver. A constant-current model and a constant-power model are not interchangeable.
4. Compute dissipated power with explicit source/load/metal-loss boundary; transfer to thermal mesh.
5. Solve compact/FEM temperature with correct cooling and prior state for transient runs.
6. Update local material/device temperature and recompute. Converge temperatures, power balance, voltage and current distribution, not merely the maximum $T$.
7. If poor convergence: check load polarity/unit scale, disconnected thermal nodes, out-of-range tables and source consistency; use qualified coupled/smaller-step solvers or relaxation as appropriate; evaluate physical runaway/stability separately. Never silently clip temperature/power outside model range to achieve convergence.
8. Apply EM limits to converged local interconnect conditions and hand per-instance effective voltage and temperature to voltage-aware STA/aged timing, using coherent scenarios. Check surge/test separately if its timescale differs.

For transients, fast electrical simulation (ps/ns current bins) can be coarsened into thermal energy bins when thermal time constants allow it. Preserve electrical peak and directional statistics for EM/IR even if the thermal solver uses coarser $I^2R$ energy averages. If the device's local self-heating response is comparable to the pulse duration, a separate qualified local thermal model or finer bins are necessary.

### 5.3 Wire and device self-heating

At fixed local resistance, time-averaged wire heating is $P_{wire}=R\,I_{RMS}^2$. An isolated thermal approximation gives $\Delta T_{wire}\approx R_{\theta,wire} P_{wire}$. A real metal conductor may share dielectric thermal paths, and heat diffusion depends on line length, material, neighboring conductors and transient duration. If the thermal solver already resolves the wire temperature and heat, adding a blanket self-heating rise could double count. Otherwise use deck/device-specific self-heating model.

Fictional conductor: $R=2\ \Omega$, $I_{RMS}=10$ mA, effective steady thermal resistance $5\times10^4$ K/W. Then $P=0.2$ mW and $\Delta T=10$ K. A block thermal map at 90 °C can therefore imply a local 100 °C conductor in this toy model. At $E_a=0.7$ eV, even at equal current density, the illustrative EM acceleration factor is $\exp[8123(1/363.15-1/373.15)]\approx1.82$. The temperature is a local device/metal value, not a new ambient specification.

Fine-grained device self-heating may matter even if the die-level map is well calibrated: FinFET and gate-all-around (GAA) channel temperatures and self-heating can influence transistor degradation [7]. Device reliability models and compact thermal submodels are process-specific. Do not derive them from package thermal resistance.

---

## 6. Aging and material reliability: where power analysis stops and evidence handoff begins

### 6.1 BTI, HCI, and TDDB are not three versions of EM

| Mechanism | Stress driver | Symptom / result | Power engineer provides | Qualification owner |
|---|---|---|---|---|
| Bias temperature instability (BTI), NBTI/PBTI | gate bias, temperature, stress/recovery history | threshold shift, delay/leakage changes, SRAM margin | legal supply and state residency, signal stress duty where needed, T | foundry/device + library/STA + macro |
| Hot-carrier injection/degradation (HCI/HCD) | fields/current, switching stress and self-heating | device parameter/drive degradation | transition activity, slew/load, voltage/T waveform or summarized profiles | device/IP reliability + timing |
| Time-dependent dielectric breakdown (TDDB) | electric field, dielectric material, voltage, T, time, statistical defect population | progressive leakage or breakdown | field-relevant operating voltage histories, overshoot and mode exposure | foundry and IP/device reliability |
| EM | interconnect current density/geometry/direction, thermal and stress history | resistance change/open or related damage | qualified current and local T per geometry and mode | PI/EM + foundry |
| Package thermomechanical stress | temperature cycles, CTE (coefficient of thermal expansion) mismatch, mechanical stack | fatigue, delamination or interconnect damage | spatial T, cycle counts, boundary and package loads | package/mechanical reliability |

An illustrative BTI fit has $\Delta V_{th}=K(V,T,\mathrm{history})t^m$ with calibrated stress exponent $m$ and voltage-temperature-recovery dependence. $m<1$ means rate decreases with time in that stress model, not that degradation necessarily saturates. HCI has field and self-heating dependencies, not simply proportional to activity; TDDB may need statistical field-acceleration and voltage history models. NIST's dielectric-reliability studies include temperature and pulsed bias stress [8,9], illustrating that extrapolation and mechanism qualification matter.

Use a product's qualified aged Liberty/timing models or approved derates, and explicitly label beginning-of-life (BOL) versus end-of-life (EOL) scenario. A power engineer should not invent BTI or dielectric margins based on a textbook millivolt-per-year number. Provide time at each rail, temperature history, states, transition activity, duty and slew exposures as requested. STA must verify both setup and hold with the approved aging, temperature and voltage scenario; aging is not just a scalar frequency reduction. SRAM/analog IP may have Vmin, retention, read/write or oscillator constraints that require separate characterization. Alternatives to raising VDD permanently include fixing critical paths, reducing thermal hotspots, policy changes only when enforceable, or improving delivery margin. Raising VDD can itself accelerate device stress, leakage and heat, so evaluate the changed mission.

### 6.2 Statistics and qualification boundary

A reliability report may show a process-qualified pass/fail, accelerated-stress fit, characteristic lifetime, percentile, or modeled failure probability. Do not claim a specific field failure rate from a signoff ratio alone. FIT (failures in time, often failures per billion device-hours) is a population reliability metric; the mapping from a conductor's modeled lifetime to product FIT needs failure distributions, dependence, use condition and product-level reliability allocation. Product qualification may include high-temperature operating life, temperature cycling or other process/package-specific tests; the design report is one piece of that evidence, not the qualification test itself.

---

## 7. What chiplets and backside power delivery change

An SoC can pass individual die checks and fail at the shared package boundary. In a 2.5D/3D system, multiple dies can draw highly correlated currents; interposer routing, bumps and microbumps, through-silicon vias (TSVs), hybrid bonds, bridge/base die, package layers and regulators add electrical regions and thermal coupling. Use qualified rules for each geometry/material. Package reliability includes solder fatigue and mechanical stress; applying a frontside BEOL (back-end-of-line) line rule to a microbump is not qualification.

**Simple stack example:** two dice dissipate 20 W and 10 W and each has a different path to a shared spreader. If the common spreader-to-coolant path is 0.5 K/W, both share a 15 K rise from total power before their individual junction-to-spreader contributions. An independently modeled die at 20 W would predict only 10 K shared rise and understate its condition by 5 K. For stacked die, the buried layer can have a longer or weaker path; power density and vertical arrangement are major design variables. Coupled 2.5D/3D models should preserve die/stack coordinate transforms, thermal interfaces, and source-plane definitions. Commercial electrothermal analyses combine power integrity and thermal modeling across package/die boundaries, for example the vendor-described RedHawk-SC Electrothermal certification for specific process flows [10]; certification is specific to the supported stack/deck, not blanket across all technology.

**Backside PDN (BSPDN):** moving coarse power routing to the backside can reduce frontside signal competition, shorten or change resistance paths, and permit different power distribution. It changes what must be extracted: backside metal and vias/contacts, their landing interfaces, return path, local current crowding, and coupling to package/thermal boundary. The layer stack, thermal behavior and allowed rules must match the actual process. For example Intel has documented a PowerVia product-like test vehicle and described the associated process integration/thermal investigation [11]. That evidence is about a particular technology and test chip, not a universal percentage improvement. A backside PDN can relocate a bottleneck rather than eliminate it.

For multichip integration establish a signed interface table before each full-system run:

| Interface field | Why |
|---|---|
| electrical ports and ground return, bump/contact IDs, coordinate transforms | current and voltage mapping across physical die boundaries |
| frequency-valid impedance model, reference plane and ports | avoid omitting or double-counting resistance/inductance |
| temperature-dependent resistance/material data and rules | compare actual local temperatures to qualified limits |
| power/heat map ownership and boundaries | ensure each physical heat source included once |
| workload concurrency, memory/link/PHY power state and application phase | expose shared-current and shared-heating peak |
| cooling geometry, common heat spreader and thermal contacts | identify shared heat-removal bottlenecks |
| approval and package supplier evidence | distinguish integrated evidence from a die-local pass |

---

## 8. Why scan/test power is a distinct signoff workload

### 8.1 Trace test from the tester to the rail

Scan-based testing replaces functional state progression with a test configuration so fault effects can be controlled and observed. During **shift**, test clocks move encoded patterns into or out of scan chains; many flops and clock paths can toggle for thousands of edges. During **launch and capture**, one or more at-speed pulses exercise the launch-to-capture path. ATPG (automatic test pattern generation) selects values needed to detect faults; unspecified bits may be chosen to reduce toggles subject to coverage constraints. LBIST (logic built-in self-test) and MBIST (memory built-in self-test) can have their own high-current repetitive patterns and concurrency.

A scan pattern can satisfy the ATPG logical constraints yet violate the actual electrical operating envelope, causing an otherwise good part to fail. Shift can cause sustained heating, repeated current stress and droop at its own clock edges. Capture can cause localized correlated voltage droop, skew/jitter or timing failures, and thermal initial conditions depend on the preceding pattern history. Neither is exempt from the other mechanism: shift is not *only* thermal and capture not *only* transient.

![Qualitative test windows, not an exact ATPG protocol](../figures/timing/087-em-electrothermal-and-reliability-s.svg)

Qualitative test windows, not an exact ATPG protocol

OCC means on-chip clock controller. In practice launch-on-shift, launch-on-capture, compression logic, multiple clocks, and domain sequencing differ. The diagram illustrates why an engineer must save the actual sequence, not infer it from clock frequency alone.

### 8.2 Slow shift versus capture current

Hypothetical test workload with 2 million scan flops at 0.9 V: effective **data** capacitance switched per 0→1-equivalent event = 60 fF, and activity factor in this convention is 0.25 rising-equivalent events per cycle from random data (0.50 is total rising/falling toggles; clock capacitance accounted separately). At 50 MHz,

$$
P_{data}=2\times10^6(0.25)(60\,\text{fF})(0.9)^2(50\,\text{MHz})=1.215\,\text{W}.
$$

Assume clock-tree power 0.80 W, miscellaneous switching power 0.185 W, leakage 0.30 W. Total 2.50 W. Reducing the shift frequency to 25 MHz, keeping toggles/cycle and voltage fixed, halves all three dynamic terms to 1.10 W but does not halve the assumed leakage: total 1.40 W. If a pattern takes double the time, dynamic energy for the same number of edges is unchanged in this simplified example; leakage energy doubles and test time increases. Actual temperature-dependent leakage and changed clock/pattern statistics can change the calculation.

Now assume only capture sees a 0.2 ns extra 0.4 A local pulse. The charge demanded is 80 pC. An ideal 2 nF local capacitor supplying the entire pulse would drop 40 mV; the actual droop depends on initial voltage, resistor-inductor-capacitor topology, upstream source and current waveform, so this is only a charge bound under the stated assumption. Slowing the unrelated shift clock does not necessarily fix that capture pulse.

To preserve defect-detection intent, use:

- Regional capture-power constraints / capture-aware X-fill: reduce toggles in electrically weak areas while preserving sensitization and propagation. Re-run fault coverage, pattern count, fault model, clock and power-aware verification. Published power-aware ATPG studies report design-specific improvements, including regional targeting and silicon results [12,13].
- Scan partitions, test-mode clock gating or group staggering: reduce concurrent edge loads. Validate scan shift hold timing, chain integrity and clock switching; same total transitions may still produce same average energy, and changing phase can excite another PDN resonance.
- Reduce shift frequency or add rest slots where thermal/current limits require: re-evaluate thermal accumulation and test-time economics.
- Reorder scan chains/physical placement or reinforce the PDN if required: rerun extraction, scan mapping, timing, coverage.
- Change capture timing/test rail only under approved test qualification: simply increasing voltage or reducing at-speed frequency can mask marginal timing defects, and lowering activity must not remove fault sensitization.

A weighted switching activity (WSA) scalar is useful screening, not a proof of worst voltage at every spatial location. Suppose two patterns have 20 and 15 arbitrary WSA units; the 15-unit pattern excites an underfed macro next to a delayed launch clock and causes a larger local droop. Include per-region, per-rail, path-aware, and synchronized windows as well as global high-rank patterns. Pattern ranking needs a validated coverage criterion, or a qualified vectorless envelope, and targeted checks beyond the selected patterns. The selected top N is not automatically coverage of the other patterns.

### 8.3 Test signoff outputs

Save actual test-mode netlist/constraints, compressed patterns and waveform expansion method, OCC pulse sequences, scan enable and power-domain state, shift grouping, capture launch/capture clocks and prior shift history, test source/thermal boundary, active frequencies, ATPG coverage and pattern count, and highest-stress IDs by regional/rail and timing metric. Track manufacturing test and periodic field-test policy separately. If changing a pattern passes power but reduces transition or path-delay test coverage, this is not automatically acceptable.

---

## 9. The engineer's signoff procedure

### 9.1 Build a scenario matrix rather than a global worst-case myth

No single PVT (process, voltage, temperature) corner dominates everything. High source voltage might maximize switching energy; low effective supply can threaten setup; a hot/high-current scenario may dominate EM; a colder corner can have different delay, margin or inrush behavior. Temperature and voltage extremes should be chosen based on the qualified process/mode criteria, not arbitrarily stacked into an impossible scenario or ignored because another corner passed.

Example matrix (letters identify artifacts, not real signoff data):

| Scenario ID | Key state / waveform | Grid & power | Thermal / EM | Timing / coverage gate |
|---|---|---|---|---|
| F-SUS | sustained mixed functional work, legal simultaneous CPU/NPU/IO | average PG current/voltage | coupled equilibrium, directional and RMS line/via checks | coherent V/T timing, workload coverage |
| F-TURBO | turbo OPP with max permitted concurrency, high local activity | peak current, dynamic effective supply + source current | qualified high-load residency and local T | path-aware worst windows |
| F-IDLE | clocks gated, retention/always-on rails | leakage and state-specific rail current | long residency/stress | retention and wake correctness |
| F-WAKE | domain switch on, back-to-back legal wakes | inrush, package/source limits, virtual rail | pulse/current rules, switch temperature and lifetime | wake deadline and sequencing |
| F-RES | burst or cross-domain periodic traffic close to PDN resonance | dynamic droop and overshoot | repeat duty/RMS | aggressor/victim concurrent clock and data |
| TEST-SH | compressed shift groups, repeated patterns | shift peaks and averaged supply | socket/dwell thermal, repetition and EM metrics | hold, chain integrity |
| TEST-CAP | qualified launch/capture and prior shift | localized peak and effective V(t) | relevant pulse and repetition | at-speed capture, path timing, coverage |
| MBIST/LBIST | memory bank and logic test concurrency, rest slots | rail currents and temporal windows | sustained/peak as relevant | macro test coverage |
| PKG-CONC | compute dies + memory + link active together | source/bump/interposer limits and droop | package/shared cooling and component constraints | die-level operating envelope |
| EOL | qualified aging mission plus legal electrical/thermal state | eligible rail/current/v maps | mission/lifetime check | aged cell and macro models, setup/hold |

Each row expands into a set of approved corners, temperatures and operating policies. Examples of scenario elimination: a documented hardware mutual exclusion prevents simultaneous turbo loads, with formal/functional/firmware enforcement verified; or a qualified envelope dominates multiple rows for a specific metric. Record the proof, not just that a scenario consumes licenses.

### 9.2 Tools and the evidence manifest

Typical commercial PI tools include RedHawk-SC and Cadence Voltus (with appropriate qualified decks and workflow versions) while PrimePower/PrimeTime PX classes analyze electrical power and activity. Which tool owns a signal-EM, internal cell-EM, electrothermal or voltage-aware timing check is project-specific; verify the installed version, foundry-approved flow and supported handoff before selecting options. The published Ansys product training covers dynamic voltage-drop and timing handoffs [10,14], but does not imply availability of a production deck. Avoid pasting guessed Tcl commands into release scripts.

OpenROAD's static Power Grid Analysis module (PSM/PDNSim) can be used for a transparent learning lab. Its documentation lists PG connectivity, worst IR drop/current density reports and per-segment current export [15]. This is a static model, not a certified process EM lifetime assessment. A starting fragment within a successfully loaded, placed and PDN-generated design (select project corner, real VDD net and source map) follows documented options:

```tcl
# Example: requires the design, library, PDK, actual PG nets,
# correct source locations, resistance and instance power already configured.
# Replace placeholders with project's actual rails and reference planes.
check_power_grid -net VDD
set_pdnsim_net_voltage -net VDD -voltage 0.80
analyze_power_grid -net VDD -vsrc vdd_sources.loc -enable_em \
  -em_outfile vdd_segments.txt -voltage_file vdd_instances.csv
# Use corresponding ground/source definition and repeat VSS.
```

This is an example of a documented command family, not a tool execution report. Confirm version and options, supply the project's actual source model, solve ground as required, ensure annotation and current conservation. The exported branch currents enable hand-checking of assumed line cross-sections/rule utilization. They do not give dynamic peak current, qualified EOL stress, signal-EM, or certified foundry pass results.

Reproducible run directory (illustrative):

```text
run/
  manifest.json              # RTL/gate/layout/package/PDK/lib/tool/deck hashes, settings
  scenarios.csv              # IDs, legal modes, corner, temperature boundary, ROI
  activity/                  # traces, mapping and coverage, window selector
  load_maps/                 # rail/source/load summaries, per-instance power
  extraction/                # PG/signal net geometry, via/bump model references
  pi/                        # effective supply maps, time traces, source balance
  thermal/                   # mesh/RC config, power deposition, temperature history
  em/                        # raw findings, rule categories, per-object currents/limits
  timing/                    # matched voltage/temp/aging handoff and slack summaries
  test/                      # pattern IDs, ATPG stats, OCC/test thermal boundaries
  findings.csv               # violation fingerprint, scenario, owner and disposition
  regression/                # baseline vs ECO, changed artifacts, all rerun IDs
```

Never export proprietary PDK, deck, macro, or detailed customer data into an unapproved public report. Store hashes/authorized references where restricted. The manifest also includes model validity (e.g. temperature/table range, activity coverage, missing macro data), solver convergence criteria and achieved residuals.

### 9.3 Debug walk: one new local via failure

Assume a fictional floorplan with a 0.8 V rail. Signoff reports 1.20 utilization on via V17 during F-TURBO and 60 mV local drop; a sibling stripe is 0.72, the overall chip watt budget passes, and the thermal map shows hotter than average region. Do not start by requesting a higher operating voltage.

1. **Reconstruct context.** Verify exactly which layout/deck/scenario, whether utilization refers to average, directional, RMS, pulse, or temperature-adjusted limit; inspect V17's coordinates/cut, raw current and local T, operating modes and source. Check units and mapping.
2. **Trace upstream/downstream paths.** Identify nearby loads, bump and shared power/return current. Compare alternate feeds, local landing geometry and per-cut currents. A sparse via region at a macro blockage can explain both stress and drop.
3. **Check model causality.** Run the same load map with fixed original T versus coupled T to isolate thermal feedback. Compare baseline and ECO at identical workload, extraction rules and source boundary; if an activity change was made, rerun matched workload rather than equating total watts. Check if the failure follows the physical location or the load.
4. **Select a fix.** If current crowding on V17 is limiting rather than global current, alter the landing/via topology. If a temperature-driven limit is binding, spread heat and reduce sustained local dissipation. If the stress occurs only on a rush event, consider supported staging; verify that all legal transitions enforce it.
5. **Re-extract and replay.** New via/strap can transfer stress to surrounding segments and change timing/congestion. Evaluate all EM metrics on VDD/VSS plus signal and internal/IP checks as relevant; repeat coupled thermal, static/dynamic IR, timing, DRC/LVS, low-power state and scan scenarios. Do not "fix" report count by deleting the pattern or changing the units.
6. **Compare quantitative results.** Example synthetic accepted candidate might lower V17 utilization from 1.20 to 0.78 and local drop 60→40 mV yet raise neighbor V18 from 0.72 to 0.96. Whether 0.96 is acceptable depends on project criteria, uncertainty, and deck. Check changes in neighboring paths, all required scenarios, and report any residual guardband requirement.
7. **Record evidence/design decision.** Owner, original and new geometry IDs, fix rationale, test coverage, all matching run IDs, outstanding constraints and signoff decision. An engineering change order (ECO) can reopen signoff on a previously clean region.

### 9.4 Failure-mode and effects analysis (FMEA)

| Observation | Competing causes | Fast discriminating experiment | Remedy boundary |
|---|---|---|---|
| Static drop good, burst fails | correlated current, resonance, source/return mismatch | preserve geometry and average load; compare time and spatial current distributions | PDN/decap/schedule, not averaged SAIF alone |
| EM hotspot but IR fine | narrow neck/via current crowding, thermal derate | inspect branch currents + geometry + local metal T | geometry/thermal, not global droop margin |
| Clock signal zero signed mean, EM/cell limit fails | RMS/peak heating, unequal charge/reversal, internal driver | capture bidirectional waveform/load and rule metric | split fanout, routing/pin/driver, activity |
| Thermal hotspot persists after global power reduction | workload moved, concentrated P density, thermal contact | compare spatial W/mm² and boundary with equal calibration | floorplan/cooling/workload policy |
| Iteration does not converge | leakage feedback, bad source, out-of-range library, solver error | check balances and fixed-temperature baseline, timestep/mesh sensitivity | qualified model, solver/physical stability |
| EOL timing misses despite fresh timing | aging duty, voltage drop, path temperature, derate mismatch | matched aged-library vs BOL, same scenario and delay components | timing/library/reliability; adjust mission only if enforceable |
| Capture fails on otherwise good functional part | local pattern droop, clock skew, actual silicon defect | regional pattern vs fault diagnosis; compare monitors/test timing | DFT/PI/quality jointly, preserve coverage |
| Only multi-die concurrency fails | shared source/return, interposer, common cooling | run separate and joint matched activity; inspect port currents and T | package and SoC concurrency |
| Many violations disappear after ECO but new ones appear | current redistribution or routing changes | merged geometry+scenario fingerprint diff | full connected-region regression |

**Waivers:** Prefer fixing a violation, proving with qualified analysis it is not a real violation, or explicitly constraining an impossible scenario with verified policy. If a waiver is needed, record rule ID, object ID/geometry and version, scenario, numerical margin, uncertainty, reason, approved mitigation, accountable technical approvers, validity scope and expiry/revalidation trigger. A waiver is not proof of pass and must not be implied by a script filter. A changed mask/layout, OPP, mission profile, deck/model, firmware concurrency, test pattern or package may invalidate it. A power engineer must escalate unsupported reliability risk rather than self-approve foundry exceptions.

---

## 10. Small executable thought experiment: branch stress and thermal feedback

The following independent Python 3 teaching example uses only the standard library. It models pulse statistics, illustrative relative EM damage, a constant two-node thermal network and a scalar leakage feedback. It is analytically checkable; it does not read a real PDK, perform certified EM, capture waveforms, or model physical wire geometry. Extend it by using a qualified resistance/current input from a static run, but keep real design data within its approved environment.

```python
from math import sqrt, exp, isclose

# Piecewise-constant samples: duration fraction and amperes.
def stats(samples):
    assert all(d >= 0 for d, _ in samples)
    assert isclose(sum(d for d, _ in samples), 1.0)
    avg = sum(d*i for d, i in samples)
    absolute = sum(d*abs(i) for d, i in samples)
    rms = sqrt(sum(d*i*i for d, i in samples))
    peak = max(abs(i) for d, i in samples if d > 0)
    return avg, absolute, rms, peak

a = stats([(0.1, 0.002), (0.9, 0)])
b = stats([(0.1, 0.002), (0.1, -0.002), (0.8, 0)])
assert isclose(b[0], 0.0, abs_tol=1e-12)
assert isclose((b[2]/a[2])**2, 2.0)
for label, m in (("A", a), ("B", b)):
    print(label, "avg/abs/rms/peak in mA:",
          tuple(round(1000*x, 3) for x in m))

# Relative Black-type stress rate; illustrative n and activation energy.
KB = 8.617333262e-5  # eV/K
def acceleration(j_relative, t_c, ref_c=85.0, n=2.0, ea=0.7):
    return abs(j_relative)**n * exp(
        ea / KB * (1/(ref_c + 273.15) - 1/(t_c + 273.15)))

rate = acceleration(1.2, 105)
mission = 0.1*rate + 0.9*acceleration(0.5, 85)
print("turbo relative rate, toy mission:", round(rate, 3), round(mission, 3))

# Two nodes, h vertical conductance and g lateral conductance, W/K.
def temperatures(pa, pb, h=1.0, g=0.25, ambient=30.0):
    det = (h+g)**2 - g**2
    ta = ((h+g)*pa + g*pb)/det
    tb = (g*pa + (h+g)*pb)/det
    assert isclose(h*(ta+tb), pa+pb)
    return ambient+ta, ambient+tb

assert max(temperatures(30, 10)) > max(temperatures(20, 20))
print("concentrated:", temperatures(30, 10), "balanced:", temperatures(20, 20))

# Scalar feedback toy: search only within stated model-valid interval.
# A numerical failure is not proof of physical runaway.
def equilibrium(r=1.0, pd=20.0, pl0=2.0, beta=0.03,
                max_rise=80.0, niter=500, damping=0.5):
    theta = 0.0
    for _ in range(niter):
        candidate = r*(pd + pl0*exp(beta*theta))
        if not 0 <= candidate <= max_rise:
            raise ValueError("outside model interval; investigate")
        if abs(candidate-theta) < 1e-8:
            return theta, r*pl0*beta*exp(beta*theta)
        theta += damping*(candidate-theta)
    raise RuntimeError("no convergence; investigate model/solver/stability")

theta, gain = equilibrium()
assert abs(theta - 24.12) < 0.02
assert gain < 1.0
print("junction C, local loop gain:", 35+theta, gain)
```

Expected analytical outputs (rounded): wire A statistics (0.2, 0.2, 0.632, 2.0) mA; wire B (0, 0.4, 0.894, 2.0) mA. The relative turbo rate ≈ 4.8 and mission ≈ 0.70. The hotspot is ≈56.67 °C versus 50 °C balanced. Coupled scalar junction ≈59.12 °C, gain ≈0.124. These are calculated expectations, not experimental results.

**Investigate:**

- Double only the frequency of periodic current pulses without changing pulse width; adjust duty fractions (keep them valid) and compare directional mean, RMS and heating. What physical assumptions make this extrapolation fail as duty grows?
- Change the profile so the high-current state is cold, the low-current state hot; compare accumulated damage under the toy model. Why must temperature/time be aligned to stress?
- Change lateral conductance and keep total power fixed. Explain why hotspot can change and energy balance remains intact.
- Increase $P_d$ gradually, limit model range and detect failure to converge. Compare the local gain at equilibria. Do not claim physical instability merely because an iteration exceeds a model interval.
- For a small routed open design, export static currents and reconstruct one line's current density using known geometry. Compare manually against only a clearly labeled educational threshold, reroute a candidate feed, and repeat. Check per-branch redistribution. None of this demonstrates dynamic droop, foundry EM or lifecycle qualification without the corresponding models.

---

## 11. Deliverables, numbers to remember, and interview drills

### 11.1 Delivery checklist

For pre-silicon signoff a candidate should be able to produce:

- **Requirements contract**: approved modes, voltage/temp limits, mission distributions and transition counts, reliability targets, qualified tool/deck rules, product cases and acceptance/waiver authority.
- **Run and data contract**: each scenario's netlist/layout/model hashes, activity provenance and mapping/coverage, per-rail current/energy balance, package/thermal ports, temperature initialization, timestep and convergence.
- **EM and thermal outputs**: source-referenced/coordinate-correct voltage and heat maps, line/via/signal/cell/IP findings with actual metric and rule limit, local temperatures, per-corner/mode stress proof, and device/package reliability handoffs.
- **Test outputs**: shift and capture current windows, tester cooling, pattern and clock identity, coverage/test-time constraints and results.
- **ECO report**: same-workload comparison, geometry and conditions, violation fingerprint changes, regressions on neighboring paths and linked metrics, final signoff/qualification disposition.

### 11.2 Facts that transfer across technology

The portable numbers are mathematical constants and correctly labeled ratios, not a foundry current limit. Boltzmann's constant $k_B=8.617333262\times10^{-5}$ eV/K; 1 µm = $10^{-4}$ cm; 1 µm² = $10^{-8}$ cm². $I_{RMS}^2R$ calculates heat for fixed $R$; temperature in an exponent uses kelvin; thermal R times C gives seconds. Current direction and averaging window are part of the metric. A static EM solver is not a dynamic wave solver; an EM design pass is not a measured field reliability rate.

### 11.3 Worked reasoning drills

**Q1. A power-grid cut with zero net current over a complete burst period passes DC EM. Is it safe?**

A: No conclusion without the qualified rule: positive/negative directional stresses, RMS and peak may still violate, local thermal history and boundary conditions matter, and the via may have asymmetric transport. Check actual waveforms and duration, direction-specific limits, self-heating and adjacent geometry. A net-zero mean is not negligible damage proof.

**Q2. Can a designer use an EM rule at 105 °C for a local 95 °C nominal block?**

A: Maybe only if deck specifies how 105 °C covers its metal temperature and all relevant stress conditions or permits using appropriate local temperature. A 95 °C block-average map may coexist with a hotter local wire. Conversely applying excessive margin everywhere can waste routing and lower attainable PPA. Identify actual temperature and rule model, then apply the design qualification.

**Q3. Why does the thermal engineer ask for energy-bin traces if power engineer already supplied a TDP number?**

A: TDP (thermal design power) is an envelope specification, not a spatial/temporal heat-source map. A local transient may be limited by die heat capacity and coupling, while sustained heat depends on package boundary/cooling. The time-aligned map preserves location and energy. Use bins appropriate to the retained thermal dynamics, keeping fast waveform info for electrical checks.

**Q4. One code revision increases a gated clock's frequency and decreases total execution time. Is EM improved because total energy decreased?**

A: Neither necessarily. Decreased energy per job may reduce sustained heat or duty across a mission, but higher clock frequency can raise RMS/peak current, local supply droop and signal/cell wear-out metrics. Compare same completed workload plus legal residency/throughput, compute electrical and thermal metrics separately, and rerun corresponding deck.

**Q5. A capture-aware ATPG modification lowers global WSA 30%, but a GPU macro row still fails voltage-aware STA. What next?**

A: Debug the regional waveform and critical clock/data path timing. Current might now concentrate on a weak feed or align differently with launch/capture. Rank regional or path-sensitive patterns. Constrain regional switching or reinforce local PDN without invalidating fault coverage and recheck both capture and shift.

**Q6. Why is EOL timing not just adding 10% delay to every path?**

A: Different device types, signal states, stress exposure, temperature, load and recovery produce different degradation. Use approved aging-aware timing models/derates, V/T conditions and setup/hold treatment. Macro Vmin/retention and dielectric reliability need separate qualification. An arbitrary factor is a toy screen, not EOL acceptance.

**Q7. How would you explain a 20% EM utilization violation to a physical-design lead?**

A: Name the exact geometry, rule, current metric, local T and scenario. Show the current path and real per-cut sharing, explain a candidate geometry/schedule fix, predict redistribution and identify affected timing/IR/thermal/DRC checks. The percentage describes the selected rule, not a direct lifetime percentage.

### 11.4 Research boundary and open problems

The highest-fidelity signoff model is not necessarily the best architecture iteration model. Research questions include fast stress-evolution approximations for branched grids, physically valid current/temperature envelope extraction from long software workloads, sparse thermal sensor inference, interposer and backside-grid co-optimization, and near-real-time reliability-aware scheduling. Demonstrate value against a qualified reference or carefully delimited stronger model, report input conditions/uncertainty, and distinguish simulation from accelerated stress/field measurement. An appealing result that reduces average watts is not evidence for longer device lifetime unless the stress and reliability model are actually evaluated.

## How temperature and resistance couple

An electrothermal iteration uses dissipated power to solve a thermal network, updates resistances at the new temperatures and resolves current distribution. Stop when both temperatures and electrical results converge within the stated tolerance.

**Try it.** At fixed 1 A, raising a 10 mΩ segment to 12 mΩ raises Joule heating from 10 to 12 mW. In a mesh the current may redistribute. Check local branch currents after each update and use the process-specific reliability deck.

## Design check

Apply the process rules for peak and RMS current, geometry, duty cycle, direction and temperature. Inspect vias and local heating as well as the main wire.

**Read next** · physical design (metal/via and placement fixes), package/board power-integrity and thermal engineers (multi-die delivery and cooling), static timing analysis (STA) and device reliability specialists (voltage- and age-aware timing), design-for-test (DFT) engineers (test-pattern and clock architecture), and product qualification (mission profile and failure-rate targets).

## Cross-references

Related reading: [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md), [PDN, Static and Dynamic IR Drop](15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md), [Signal Integrity and Reliability](../05_Backend_Physical_Design/02_Signal_Integrity_Reliability.md), [DFT and ATPG](../06_Signoff/02_DFT_and_ATPG.md), [IC Packaging](../07_Manufacturing_and_Bringup/02_IC_Packaging.md).

## References

1. J. R. Black, "Electromigration—A brief survey and some recent results," IEEE Transactions on Electron Devices, 16(4), 338–347, 1969. [DOI](https://doi.org/10.1109/T-ED.1969.16754). Early empirical lifetime/geometry/thermal treatment.
2. I. A. Blech, "Electromigration in thin aluminum films on titanium nitride," Journal of Applied Physics 47, 1203–1208, 1976. [DOI](https://doi.org/10.1063/1.322842). Threshold and length in a particular experimental system.
3. M. A. Korhonen, P. Børgesen, K.-N. Tu, C.-Y. Li, "Stress evolution due to electromigration in confined metal lines," Journal of Applied Physics 73, 3790–3799, 1993. [DOI](https://doi.org/10.1063/1.354073); [author institution record](https://research.ibm.com/publications/stress-evolution-due-to-electromigration-in-confined-metal-lines). Confined-line stress model.
4. IBM Research, [Electromigration and reliability in submicron metallization and multilevel interconnection](https://research.ibm.com/publications/electromigration-and-reliability-in-submicron-metallization-and-multilevel-interconnection). Experimental results on specific Al/Al-Cu structures and pulsed stress; not a universal duty factor.
5. K. Skadron et al., "Temperature-Aware Microarchitecture," ISCA 2003. [Authors' extended report](https://www.cs.virginia.edu/~skadron/Papers/hotspot_tr2003_08.pdf). Spatial, temporal and sensor aspects of architecture thermal modeling.
6. W. Huang et al., "HotSpot: A Compact Thermal Modeling Methodology for Early-Stage VLSI Design," IEEE Transactions on VLSI Systems, 14(5), 501–513, 2006. [Author PDF](https://www.cs.virginia.edu/~skadron/Papers/hotspot_tvlsi06.pdf).
7. IBM Research, [Analysis of BTI, SHE Induced BTI and HCD under Full VG/VD Space in GAA Nano-Sheet N and P FETs](https://research.ibm.com/publications/analysis-of-bti-she-induced-bti-and-hcd-under-full-vlessinfgreaterglessinfgreatervlessinfgreaterdlessinfgreater-space-in-gaa-nano-sheet-n-and-p-fets); also [Reliability Modeling and Analysis of Hot-Carrier Degradation in Multiple-Fin SOI n-Channel FinFETs With Self-Heating](https://research.ibm.com/publications/reliability-modeling-and-analysis-of-hot-carrier-degradation-in-multiple-fin-soi-n-channel-finfets-with-self-heating). These are device experiments/models, not transferable lifetime constants.
8. NIST, [Temperature Dependence of Soft Breakdown and Wear-Out in Sub-3 nm SiO2 Films](https://www.nist.gov/publications/temperature-dependence-soft-breakdown-and-wear-out-sub-3-nm-sio2-films).
9. NIST, [Time Dependent Breakdown of Ultra-Thin Gate Dielectrics Under Pulsed Biased Stress](https://www.nist.gov/publications/time-dependent-breakdown-ultra-thin-gate-dielectrics-under-pulsed-biased-stress).
10. Ansys, [TSMC collaboration for thermal analysis of 3D IC designs](https://investors.ansys.com/news-releases/news-release-details/ansys-collaborates-tsmc-thermal-analysis-solution-3d-ic-designs); [specific advanced-node certification](https://investors.ansys.com/news-releases/news-release-details/ansys-strengthens-collaboration-tsmc-advanced-node-processes). Vendor descriptions of qualified process-specific electrothermal workflow.
11. Intel, [PowerVia product-like test chip and backside integration](https://www.intel.com/content/www/us/en/newsroom/news/powervia-intel-achieves-chipmaking-breakthrough.html), 2023; contextual primary vendor account.
12. "SAT-based post-processing for regional capture power reduction in at-speed scan test generation," [IEEE Xplore paper](https://ieeexplore.ieee.org/abstract/document/7519327).
13. "Comprehensive Power-Aware ATPG Methodology for Complex Low-Power Designs," [IEEE Xplore paper](https://ieeexplore.ieee.org/abstract/document/9983937).
14. Ansys official learning center, [RedHawk-SC dynamic voltage drop analysis](https://learninghub.ansys.com/c/ansys-redhawk-sc-getting-started/298) and [Voltage Timing Flow with Synopsys PrimeTime](https://learninghub.ansys.com/c/ansys-redhawk-sc-voltage-timing-flow-with-synopsys-primetime/578). Verify installed versions and process authorization in practice.
15. OpenROAD, [PSM IR Drop Analysis](https://openroad.readthedocs.io/en/latest/main/openroad/psm/README.html). Documented static analysis model and Tcl options.

---

⬅ [15 · PDN, Static and Dynamic IR Drop Analysis](15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md) · [Power index](00_Index.md)
