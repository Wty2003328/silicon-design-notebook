# Power Delivery Networks and Static/Dynamic IR Drop — From a Workload to a Voltage Map You Can Sign Off

[Course](../Start_Here_Learning_Path.md) · [Section](00_Index.md) · [How the tools work](../Tool_Theory.md)

**A shared 20 mΩ supply segment carries 0.6 A. How much voltage does it lose?**

> **Prerequisites** · [Power Fundamentals](01_Power_Fundamentals.md), [Block Activity and Power](02_Block_Activity_and_Power.md), [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md), [Floorplanning and Power Planning](../05_Backend_Physical_Design/03_Floorplanning_and_Power_Planning.md), and [STA](../06_Signoff/01_STA.md).
> **Ownership:** §06 introduces the signoff questions; this chapter owns the electrical models, data preparation, solving, diagnosis, mitigation, and signoff handoff for the power-delivery network (PDN). Reliability and thermal analysis consume the same current and voltage evidence, but use different time windows and pass criteria. The examples here are analytical or synthetic teaching cases, not measured silicon or foundry qualification results.

## 0. The design problem: a good power report can coexist with a failed chip

A chip-level report says 120 W, 10 W below budget. An SRAM near a macro corner fails only when a neighboring accelerator begins a burst. The report is not necessarily wrong. It answers a different question: how much energy a workload consumed over the measurement interval. The SRAM fails because the *local supply difference at a particular time* was too small. The power engineer must reconstruct where the current went, through which physical conductors, and which timing or circuit operation was active when the disturbance arrived.

The failure cannot be explained by saying "IR drop = current times resistance" and adding a global margin. That relation is true for a resistor; a chip is a network. Current divides between paths; the return network rises; charge is drawn from local capacitance; package and board inductances delay replenishment; demand depends on switching, temperature, voltage, and power state. We need a spatial and temporal mechanism.

### 0.1 The three distinct reports

| Report | Inputs that matter most | Output | Claim it cannot make |
|---|---|---|---|
| Power estimation | Workload, activity, cell and macro energy, PVT (process, voltage, temperature), clocks, signal parasitics | Average/peak W, energy J, by hierarchy and rail | Local voltage is safe |
| Static IR | Placed/routed power-grid resistances, source locations and voltages, average current per supply pin, temperature | VDD/VSS voltages, DC branch current and resistive loss | Transient droop, ringing, safe timing at every edge |
| Dynamic voltage drop (often called dynamic IR) | Everything needed to place current, plus time-dependent cell/rail demand, decap, package/board/regulator models, initial state | Voltage and current waveforms, min/max and duration, hotspot timing | Lifetime, timing, or functional signoff unless their limits were also evaluated |

An EM (electromigration) report looks at branch currents through a reliability model; a thermal report looks at heat deposition, cooling, and thermal impedance. Neither is another name for IR. Conversely, a voltage violation is not automatically a lifetime violation: a high-resistance connection carrying a modest current can fail voltage while passing current-density limits.

### 0.2 Terms and measurement points

- **Nominal voltage**, or the requested operating performance point (OPP): the target supply and frequency the architecture asks for.
- **Regulator output**: the real delivered voltage at the defined sense terminals. Load line, DC tolerance, transient control, and output impedance matter.
- **Bump voltage**: after the board/package paths included upstream of die bumps. Do not assume it equals the regulator output.
- **Local effective supply**: $\displaystyle V_{\mathrm{eff},k}(t)=V_{\mathrm{DD},k}(t)-V_{\mathrm{SS},k}(t)$, at the actual cell or macro supply pins. Ground bounce is the local rise of VSS; it matters even when VDD looks good.
- **Total droop** relative to a stated reference: $D_k(t)=V_{\mathrm{ref}}-V_{\mathrm{eff},k}(t)$. If the reference is the nominal regulator target, this includes its offset and upstream loss; if the reference is the constant bump voltage, it does not.
- **Transient increment** relative to the pre-event operating state: $D_k(t)-D_k(t_0)$. A separate DC scenario using long-term average current is not necessarily the pre-event state. Do not add two reports that already include the same loss.
- **Undershoot/overshoot**: respectively the minimum and maximum effective voltage relative to the intended electrical range. Both need checking. A return-to-idle overshoot can be important even when timing passes under droop.

### 0.3 Contract, ownership, and evidence

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":32,"padding":8,"wrappingWidth":135,"diagramPadding":12}}}%%
flowchart TD
    A["Architecture + workload<br/>OPP / power budget / modes"] --> B["RTL / gate activity<br/>time, state, placement mapping"]
    LIB["Cell and macro models<br/>energy / rail current / PVT"] --> C["Current injection<br/>per pin or validated region"]
    B --> C
    D["Layout + extraction<br/>VDD/VSS grid, via, bump, cap"] --> E["DC and transient solve"]
    P["Package / board / regulator<br/>ports, return, RLC, control"] --> E
    C --> E
    E --> M["Voltage per location/time<br/>branch currents + heat"]
    M --> S["Timing / memory / reliability<br/>compare qualified limits"]
    S --> T["Pass evidence or debug"]
    T -->|"ECO: physical / RTL / firmware"| A
```

The root cause is usually found at an ownership boundary. The power engineer owns scenario coverage, model consistency, mapping, solver evidence, and quantifying the trade-off; the physical-design (PD) engineer owns geometry and route implementation; the package/board team owns bump allocation and package/board extraction; the library/IP owner owns characterized supply current and voltage validity; the STA owner owns approved timing analysis and constraints; firmware/PMU (power-management unit) owners enforce allowed transitions and throttling. In a small team one person may own several; the artifacts stay distinct.

## 1. Physical reconstruction: where the resistance comes from

Imagine one path from voltage-source terminals through the package bump, global top-metal mesh, distribution stripes, via stack, local cell rail, and transistor power pin. Current comes back through ground. A real mesh has many parallel paths, shared bottlenecks, macro blockages, voltage-domain boundaries, switched virtual rails, and a finite number of source terminals.

For an ideal rectangular conductor with length $l$, thickness $t$, width $w$, resistivity $\rho$,

$$
R=\rho\frac{l}{wt}=R_{\rm sheet}\frac{l}{w},\qquad R_{\rm sheet}=\rho/t.
$$

$R_{\rm sheet}$ is in ohms per square; a square of the same thickness/resistivity has the same resistance regardless of side length in this model. At nanometer widths, scattering and barrier geometry make effective resistivity depend on width, thickness, and process. Use extracted per-layer/per-width resistance and via models from the process design kit (PDK), not bulk copper as a signoff resistor. Temperature also changes resistance; a linear approximation $R(T)\approx R(T_0)[1+\beta(T-T_0)]$ is useful only over the characterized range. A via array is not automatically $R_{\rm via}/N$: asymmetrical access metal can force unequal currents through its cuts. Extract the actual connectivity and access.

| Physical segment | Typical failure class | Early design control |
|---|---|---|
| VRM/connector/board planes | Source impedance, load line, connector/plane loss | Sense point, regulator model, board/cap selection |
| Package planes, redistribution layer, bump or microbump | Sparse source placement, necks, return path inductance | Rail-specific power/ground pin budget, package stack and bump map |
| Top-level mesh/straps | Insufficient local conductance or reach into block | Width, pitch, orientation, more feeds, legal layer use |
| Via stacks | Missing or limited cuts, current crowding, layer transition constriction | Redundant vias, intersections, connectivity, placement constraints |
| Cell rails/followpins, macro PG pins | Too long from stripe, macro obstruction, sparse PG-pin access, floating rails | Row/strap access, macro orientation, additional correct PG connections |
| Power switch/virtual rail | On-resistance, concentrated switch current, wake ramp | Switch-bank sizing and distributed placement, sequencing |
| Memory/PHY/analog IP internal grid | Hidden pin-to-array loss, isolated supply or noise sensitivity | Qualified macro PG model, operation-specific current and local check |

Do not infer electrical connections from shapes that overlap in x-y: overlapping metals on different layers are connected only by legal electrical vias. Likewise a VDD label does not mean two nominally same-voltage domains are shorted; a switched supply must remain separated from its upstream rail except through the switch network. Extraction and power-intent connectivity checks are necessary before numerical solving.

### 1.1 The baseline that fails: one effective resistance

An architecture budget may estimate $R_{\rm eff}\le D_{\rm budget}/I$, with allowed loss $D_{\rm budget}$ in V and peak/average current $I$ selected for the question. This is useful to reject an impossible package or grid budget early. But $D_{\rm budget}/I_{\rm total}$ is a single source-to-load effective ratio under a *chosen* current distribution; it is not the resistance of every path.

For an evenly loaded rail of length $l$, end-to-end resistance $R$ and total load $I$, one-end feed gives $I(x)=I(1-x/l)$, and integrating $dV=I(x)(R/l)dx$ yields $IR/2$. Feeding both ends gives $IR/8$ at the center. That simple comparison from the floorplanning chapter assumes ideal feeds and uniform distributed load. Place all $I$ at the far end and the one-end loss becomes $IR$; place it at the source and local loss is near zero. The total current did not change.

In real designs, a tile's load density in A/mm² describes *spatial demand*, whereas wire cross-section $wt$ in mm² or µm² determines *current density in a conductor*. Conflating them gives the wrong EM check.

### 1.2 Mapping geometry to a graph

Input artifacts are the final or stage-appropriate physical database (for example DEF plus technology and cell LEF, or a routed layout/database), rail names and power intent, metal/via extraction assumptions, package/bump locations and source voltages, macro power-grid views, and placed instance power pins. LEF is the Library Exchange Format, an abstract description of cells and routing technology; DEF is Design Exchange Format, including placement and routing geometry. A PG (power-ground) extraction deck may consume more detailed layout and qualified technology data than those abstracts.

Construct nodes at physical intersections, via interfaces, boundary pins, current-load attachment points, and source terminals. Edges represent conductive segments. For DC, assign conductance $g_{ab}=1/R_{ab}$. Preserve:

1. rail and domain of each node, including separately switched rails;
2. coordinate, physical layer, branch length/cross-section and extraction model version;
3. mapping from cell/macro ID and PG pin to grid nodes; large pins may require several nodes;
4. source ID, location and source boundary condition;
5. branch identity for current and EM reporting.

Ordinary signal SPEF (Standard Parasitic Exchange Format) constrains timing and switching-power estimation, but do not assume it contains the full PDN. The PDN extraction must actually include both power and ground conductors, via arrays, switches or their characterized effective models, and relevant package connectivity. Gate-level activity and PG extraction belong to the same design revision.

## 2. Static analysis from first principles

Static or DC analysis answers: given a spatial distribution of average *rail* currents, what voltages are implied by the resistive network? Capacitors are open circuits after steady state. Inductors are ideal shorts at DC, with their series resistance retained. A fixed-voltage source at a bump idealizes the upstream path. A finite resistance or a matched boundary equivalent represents more of that path.

### 2.1 Kirchhoff's current law (KCL) gives the matrix

Take $v_a$ as node voltage measured relative to a fixed reference. Define $j_a$ as current injected *into* the node (positive injection; a sink is negative). The current leaving node $a$ on edge $a-b$ is $g_{ab}(v_a-v_b)$. Summing gives

$$
\sum_b g_{ab}(v_a-v_b)=j_a.
$$

For nodes with known source voltages $v_s$, move those terms to the right-hand side:

$$
G_{aa}=\sum_b g_{ab},\quad G_{ab}=-g_{ab}\ \text{for unknown neighbors }b,\quad
G\mathbf v=\mathbf j+\mathbf b_s,\quad
(b_s)_a=\sum_{s}g_{as}v_s.
$$

Units: $G$ in siemens, $\mathbf v$ in volts, right-hand side in amps. For a VDD current sink of magnitude $I_k>0$, put $-I_k$ at its VDD pin and $+I_k$ at its VSS pin. This makes current flow through the physical return path. For an isolated floating component there is no fixed reference, so the system can be singular or ill-defined. Numerical regularization is not a repair for a disconnected rail. Fix connectivity or prove that the component is intentionally unpowered and excluded under a legal power state.

With fixed current sinks and positive resistances the reduced grounded conductance matrix is sparse and symmetric positive definite if all unknown connected components have a source/reference. Factor once and solve for many right-hand-side workloads at fixed geometry, or exploit iterative/multigrid techniques. Directly inverting $G$ is wasteful: sparsity is a major scaling opportunity. Grounded positive-definite assumptions can change in a coupled nonlinear or full modified-nodal problem.

### 2.2 Worked two-rail case: calculate all voltages, branch currents and watts

One 0.800 V source and ideal 0 V return feed two regions:

![Two loads share supply and return resistance](../figures/circuits/two-rail-grid.png)

This circuit is a toy steady-state two-rail grid, not a proposed chip geometry. A and B are two concentrations of load; the trunk is shared by both. The grounds labeled $g_t,g_A,g_B$ are node voltages in volts, not conductances. VDD matrix entries in siemens are

$$
\begin{bmatrix}
50+33.333+25 & -33.333 & -25\\
-33.333 & 33.333 & 0\\
-25 & 0 &25
\end{bmatrix}
\begin{bmatrix}v_t\\v_A\\v_B\end{bmatrix}
=
\begin{bmatrix}50(0.8)\\-0.4\\-0.2\end{bmatrix}.
$$

Solving (or using the obvious branch currents of this tree), $v_t=0.788$, $v_A=0.776$, $v_B=0.780$. On the ground network the trunk carries 0.6 A, A receives 0.4 A, B receives 0.2 A. Thus $g_t=0.006$, $g_A=0.014$, $g_B=0.012$ V.

| Region | VDD (V) | VSS (V) | Effective supply (V) | Total loss vs 0.800 V |
|---|---:|---:|---:|---:|
| A | 0.776 | 0.014 | 0.762 | 38 mV |
| B | 0.780 | 0.012 | 0.768 | 32 mV |

Suppose that for this illustrative DC run the project allocated at most 35 mV loss to this modeled path for *both* regions. Region A fails. A report using only VDD would say 24 mV and pass incorrectly. A global average of the two drops is 35 mV, also concealing the failure.

A natural ECO (engineering change order) is to halve A's local VDD resistance, from 30 to 15 mΩ, by adding a correctly connected parallel path. Recalculate: A local effective V rises by 6 mV to 0.768 V; B stays 0.768 V because the shared trunk current remains unchanged at 0.6 A in this fixed-current model. The DC limit is met, but one must still assess local via current, new signal congestion, extraction, dynamic response, and the real voltage-dependence of the load. More metal is not a proof by itself.

Now put all 0.6 A in B instead of splitting the workload. Its local loss is $0.6(0.02+0.01+0.04+0.03)=60$ mV, while unloaded A sees only the 18 mV common-trunk drop. Same chip current; a different worst hotspot. If current changes at A, B's voltage changes too through shared impedance, even though B did not schedule any more work. For a general linear grid, with $Z=G^{-1}$, element $Z_{ab}$ expresses that transfer resistance. It is not necessary to explicitly form the dense inverse to evaluate a few sensitivities: solve $G\Delta v=\Delta j$ for the perturbation.

### 2.3 Power integrity and power models are coupled, but are not one report

At equilibrium, the source power in this two-rail example is $P_s=0.8(0.6)=0.480$ W. The actual power delivered to the fixed-current modeled loads is

$$
P_{\rm load}=0.762(0.4)+0.768(0.2)=0.4584~{\rm W}.
$$

The difference, 21.6 mW, is resistive dissipation:
$I_t^2(20+10)\,\mathrm{m}\Omega + I_A^2(30+20)\,\mathrm{m}\Omega + I_B^2(40+30)\,\mathrm{m}\Omega=21.6\,\mathrm{mW}$.
It is not "saved computational power." The PDN becomes a heat source. A model using nominal voltage and these fixed currents predicts source power, whereas a load-rail model with actual local voltages predicts a different boundary. At the DC operating point the identity is $P_s=P_{\rm load}+\sum_e i_e^2R_e$. If regulator conversion is included, board input power at steady state is $P_{\rm regulator,out}/\eta$, assuming the efficiency definition includes that regulator's own losses. Off-die memory and fans may be separate.

Consider three distinct experiments for a nominal 0.8 V supply and a 0.76 V cell operating point:

1. Ideal 0.8 V at every cell (no grid), measure switching and leakage.
2. Ideal, uniformly lower 0.76 V at every cell (no grid) with **the same legal workload and frequency**; idealized switching energy ratio $0.76^2/0.8^2=0.9025$. This estimates a cell-voltage effect, not a source-rail saving.
3. 0.8 V at the source, realistic resistive distribution, per-pin local voltage. Measure cell-rail energy, supply energy and wire losses separately, re-evaluate timing and current; no reason the energy ratio equals 0.9025.

In experiment 3, even two cells with the same nominal voltage may see different voltages and current waveforms. A pre-silicon power model based on counters at one characterized nominal point cannot universally compensate this with a single effective voltage. If the model is for timing/IR design, it may need region or pin resolution, voltage-sensitive coefficients and iterative coupling. A higher nominal voltage added to guard against drop raises switching energy for all cells on that rail, not just the failing ones. Running a damaged operation that no longer produces correct work is not an efficiency optimization.

### 2.4 Constant current, constant power and voltage-dependent load

The linear solve is valid for a fixed current distribution. An early analysis often obtains average current as $I_{0,k}=P_{0,k}/V_{\rm char,k}$ from characterized point power. This is a **constant-current approximation**, not a universal physical law for a cell. Consider a scalar path with round-trip resistance $R$ and source $V_s$.

- Fixed current: $V=V_s-RI_0$.
- Fixed capacitance switched at fixed frequency and activity: ignoring internal/leak terms, $I(V)=\alpha C f V$, hence $V=V_s/(1+R\alpha C f)$. Voltage falls, so switching current also falls in this idealization.
- Constant power load: $I(V)=P/V$, hence $V^2-V_sV+RP=0$. The high-voltage branch is $[V_s+\sqrt{V_s^2-4RP}]/2$; for $4RP>V_s^2$ no real operating point exists in this model. Here lower voltage draws more current, a negative incremental impedance. This can be relevant for a regulated downstream load within limits, but is not the default CMOS-switching model.

Worked: $V_s=0.8$ V, $R=0.10~\Omega$, $P_0=0.8$ W at 0.8 V. Fixed-current result is 0.700 V. With switching-only $I=1.25V$, result is $0.8/1.125=0.7111$ V. Fixed-power result is $(0.8+\sqrt{0.32})/2=0.6828$ V. Merely choosing a load model changes the prediction by 28.3 mV across the last two cases.

For a grid with such nonlinear loads, solve $Gv=b_s+j(v,T,m)$ where $m$ denotes legal mode. Fixed-point iteration recomputes currents and solves again (possibly with damping); or use Newton iteration on $F(v)=Gv-b_s-j(v)=0$, with Jacobian $G-\partial j/\partial v$. Iteration must check residuals, convergence of the worst voltage, and local model validity. If voltage leaves the characterization range or the workload ceases to operate correctly, stop and flag a violation instead of extrapolating silently. For thermal coupling, update current and metal resistance versus temperature and compare thermal/PDN convergence. Frequency and activity need reconsideration if throttling or timing changes actual work.

### 2.5 What to sanity-check before trusting a static heatmap

- **KCL residual:** check maximum and relative residual in a meaningful normalization, including source current; it should be small compared with the mapped branch currents, not merely small relative to matrix entries.
- **Current balance:** sum supply-source current = total load current for each closed rail network, with ground return balance. Explain leakage across modeled domains and converter boundaries if applicable.
- **Energy balance:** in a fixed-resistance DC network verify the source-vs-load loss identity. Independently check a handful of branches against voltage difference divided by resistance.
- **Connectivity:** no floating active pin, strap, via or ground. Compare instance-pin count and mapped current/energy by rail, not only top-level total.
- **Model and corner validity:** no invented placement of macro currents, absent source map, unmatched PG pin names, wrong units, or impossible voltage.
- **Fingerprint:** record layout hash, extraction model, RC/temperature corner, PVT, power-state intent, source locations, current file, and solver/tool configuration. Otherwise a later ECO comparison is worthless.

A converged numerical solution proves the solved equations, not the adequacy of the chosen current sinks, geometry or source boundary. Those are separate validation gates.

---

## 3. Turning a real workload into a spatial current map

This step often dominates the validity of the final analysis. A beautiful grid solver cannot reconstruct activity discarded at the workload abstraction. The job is to take an architecture or RTL (register-transfer-level) simulation, and preserve precisely the timing, hierarchy and rail information the voltage question requires.

### 3.1 Average demand: energy per event divided by elapsed time and voltage

For cell $k$, and rail $r$, let its measured or modeled input energy over a window of duration $\tau$ be $E_{k,r}$. A typical fixed-voltage approximation is

$$
P_{k,r}=\frac{E_{k,r}}{\tau},\qquad
\bar I_{k,r}=\frac{P_{k,r}}{V_{\mathrm{char},r}}.
$$

$E_{k,r}$ includes the appropriate internal, switching, and leakage contributions consistently at that rail boundary. Internal energy (for example switching internal nodes and short-circuit conduction) is not identical to output-net charging energy, and library conventions must be checked so output capacitance is not charged twice. Clock buffers and leaf flop clock transitions contribute even if no register value changes. A macro model may assign energy to read/write/idle/retention operations, by port or bank, data pattern and voltage; total energy alone is not enough if the macro has more than one supply (array, periphery, retention or I/O). A level shifter can draw from two rail voltages. Characterization and power-tool semantics govern that split.

Suppose a bank executes 200 reads and 40 writes in 2 µs, with given operation energies 20 pJ/read and 30 pJ/write, and leakage at the characterized rail 0.2 mW. The dynamic energy is $200(20)+40(30)=5200$ pJ $=5.2$ nJ, dynamic average 2.6 mW, total 2.8 mW, and for a single 0.8 V supply average current 3.5 mA. If the reads are on one rail and writes split between two, this last scalar is invalid for individual supply analysis unless the energy was already partitioned by rail.

Source the energy from the intended workload and implementation stage:

- Architecture estimator / performance or C-model (cycle-level or approximate): event counters times calibrated coefficients, split by block and OPP, then map to provisional area/density or known macro regions. Useful before RTL or placement exists; not a transistor-level current map. Multiplying counters by energy may match average power while missing stalls, retries, memory bank concurrency, data-dependent switching and clock tree distribution.
- RTL plus synthesis estimates: real enables and waveforms, coarse floorplan/clock-tree assumptions; hierarchy and activity survive, but optimization, placement, loads, glitches, real CTS (clock-tree synthesis) buffers and wiring are uncertain.
- Gate-level or physically-aware estimation: mapped netlist, characterized standard-cell/macro libraries, extracted signal parasitics, actual CTS and legal supply mapping. Ideally align activity to implemented instances; some tools map RTL activity or reconstruct delays. Compare zero-delay and timing-aware activity and the effect on current.
- Custom circuit or hardened IP: transistor-level simulation and a characterized PG-view/electrical abstraction, with pin identities, rail currents, placement geometry, permitted supply and thermal states. A SRAM black-box with only capacity and nominal average power cannot establish its local transient droop.

A common input for *average* activity is SAIF (Switching Activity Interchange Format): counts and time spent in logic states over a specified window. It does not preserve which transitions happened at the same instant. For dynamic analysis use time-resolved VCD (Value Change Dump), FSDB (Fast Signal Database), reconstructed event timing, or appropriately constrained vectorless transient scenarios. These methods can coexist; distinguish the observed vector and inferred timing/loads in the evidence.

### 3.2 Dynamic demand: build current pulses, not just toggle counts

At finite time resolution, idealized event $e$ on instance $k$, rail $r$ consumes charge $q_e=\int i_e(t)\,dt$; if the rail is fixed at a characteristic voltage $V_r$, energy is $V_r q_e$. Thus

$$
i_{k,r}(t) \approx i_{\mathrm{leak},k,r}(s(t),V,T) +
\sum_e h_{e,r}\bigl(t-t_e;\ {\rm input\ slew,load,state},V,T\bigr).
$$

$h_{e,r}$ is a supply-current pulse, $t_e$ is event timing. Input slew is transition time; load is electrical capacitance and/or a circuit model. The formula assumes enough characterization to approximate event superposition; overlapping transitions and nonlinear waveform feedback may invalidate simple addition. A waveform model must preserve pulse shape, sign and arrival as well as integral. A library entry indexing dynamic/internal energy by load and input slew provides an energy quantity or the appropriate engine power information; it does not uniquely determine a peak current. Two pulses with the same area can have arbitrarily different peaks and spectra.

As a toy example take a 4 pJ energy draw at 0.8 V, giving 5 pC. A rectangular 20 ps pulse corresponds to 250 mA; a rectangular 200 ps pulse corresponds to 25 mA. Both integrate to 5 pC. Neither pulse is claimed to represent a real standard cell. A defensible power-integrity flow uses characterized supply-current waveforms where available, or explicitly documented pulse models, and validates their effective charge, shape and group timing against more detailed simulation.

Do not confuse two types of CCS (Composite Current Source) characterization: an output-driver current model models current driving a signal; supply/ground pin current and noise/power tables are separate electrical quantities where characterized and supported. A logic output current is not automatically the VDD or VSS waveform. A falling output may return charge through ground and draw internal switching current from VDD; a short-circuit path can flow through both rails without driving an output. Libraries that lack a qualified rail-current model require the flow's supported reconstruction/characterization method, with its limitations tracked. The [Synopsys PrimePower product documentation](https://www.synopsys.com/implementation-and-signoff/signoff/primepower.html), for example, describes CCS-aware power analysis, timing-shifted activity and export formats (including IPF, STA and glitch-aware FSDB) used in interoperability with RedHawk; these are versioned handoff contracts, not a guarantee that arbitrary waveform files already contain supply-current vectors. Check what the IPF format in that release represents, the associated mapping, and how pulses are actually generated.

### 3.3 Exact schedule-to-grid pipeline

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":32,"padding":8,"wrappingWidth":135,"diagramPadding":12}}}%%
flowchart TD
    A["Executable workload<br/>clock / voltage / memory config"] --> T["Event trace or constrained activity<br/>time units, ROI, state"]
    G["Mapped logical netlist<br/>RTL-to-gate equivalence/map"] --> M["Attach instances + delays<br/>match names and arcs"]
    T --> M
    L["Qualified cell / macro rail-current model"] --> I["Generate rail-specific current<br/>include clock & leakage"]
    M --> I
    D["Physical database<br/>instance-to-PG-pin or region mapping"] --> P["Inject signed pin currents<br/>VDD sink, VSS source"]
    I --> P
    P --> Q["Verify charge and coverage<br/>energy reconciliation, time correlation"]
    Q --> S["Electrical grid + package solve"]
    Q -->|"mismatch: repair inputs"| M
```

1. Freeze a valid workload: binary/firmware or operator schedule, clocks, OPP, power states, memory configuration, reset and initialization, and region of interest (ROI). Track accepted requests, actual completed work and cycles. For a short microbenchmark, initialization and warm-up may be comparable to the kernel; avoid silently averaging in reset or excluding a burst that is part of the operation being signed off.
2. Acquire activity with known hierarchy and timescale. Check that macro instances, leaf clocks, reset and power switches are represented. Selective waveform dumping can omit most of a chip. A high net-count coverage is meaningless if the uncovered cells include dominant clock buffers, memories or high-capacitance nets. Record observed/propagated/defaulted activity separately, by hierarchy, rail and relevant estimated energy or current.
3. Reconcile logic identity: synthesis/physical optimization clones, inserts, removes and re-encodes logic. Use the supported mapping; if gate timing is approximated, document clock propagation, SDF (Standard Delay Format), STA-derived timing shifting, or power tool timing reconstruction. False X transitions from uninitialized state are not real toggles. Conversely suppressing all unknown activity may hide a malformed run. Treat both as coverage questions.
4. Map each cell's power model to actual PG pins and nets, including VSS and switched rail connections. For soft IP at pre-placement use provisional tiles; for hard macros use port-distributed current or an electrical model. If location mappings do not exist, clearly label the output as a region-level estimate.
5. Construct time waveforms and inspect energy/charge balance at the characterized voltage. Changing the pulse width at fixed charge changes peak; changing pulse alignment changes simultaneous switching while preserving individual energy. Check clock-source phase, data activity, and multi-clock asynchronous relationships. Do not dump a waveform with nanosecond time rounding into a picosecond pulse analysis and expect accurate edges.
6. Join current injection with physical positions, check a per-rail aggregate waveform and local waveform before solving. If the scenario's current was already modeled using pessimistic envelope pulses, document that as part of the input margin so it is not counted twice.
7. Record the source model and grid, solve and join with the timing/functional event history. A minimum-voltage map without the corresponding timestamp cannot identify which launch, capture, read, wake or interface operation was at risk.

### 3.4 What counts to select for a dynamic run?

Average W of a long simulation is not an efficient criterion for window selection. Use a hierarchy of trigger candidates: largest local charge over a short window $q_{r,k}(\tau)=\int_{t}^{t+\tau}i_{r,k}(u)du$; large aggregate load slopes; all-core or cluster wake; clock ungate and gating release; DMA/NoC traffic aligned with memory refresh; compute array ramp-up; clock-domain crossings during power transition; consecutive bursts near PDN resonant modes; high leakage/hot sustained state; scan shifting and at-speed launch/capture events. Keep prehistory and post-burst recovery. The peak of a global power trace, the worst on-die pin droop, the worst package transient and the worst timing-aligned path may be in different windows.

Real vector-based analysis reconstructs actual reachable concurrency for the selected workload. It is limited to the vectors tested. Vectorless methods may create estimated switching at selected cells/regions with probabilities and timing windows, construct worst-case reachable combinations from constraints, or stress voltage-sensitive paths. They can overestimate concurrency by ignoring mutually exclusive states, or underestimate by missing correlated workload/clocks. A measured average SAIF cannot prove the maximum dynamic voltage. Vendor-supported vectorless transient analysis is not simply a DC solver; it has a model of pulses and possible timing and must be validated.

Use an evidence matrix: workload class, legal power mode/transition, rail, clock relationship, estimated demand peak windows, static voltage, dynamic minimum, timing impact, EM/thermal stress and source of activity. Compare functional and design-for-test (DFT) scenarios separately. Include rare but valid wake, reset, recovery and repeated burst sequences if they materially affect current. Do not create electrically impossible combined vectors just to fill a spreadsheet, nor assume that one ordinary benchmark equals exhaustive coverage.

---

## 4. Dynamic PDN solution: R, L and C, solved together

Static analysis leaves no place to store energy. A current change instantly becomes a new solved DC voltage. Capacitors and inductors add state. Local decoupling capacitance supplies a transient deficit; the upstream current ramps as inductance permits; the network may ring due to energy exchange. The source may have feedback delay. This is why the "dynamic IR drop" label, while common, denotes more than the IR term.

### 4.1 A resistor + inductor feed and local capacitance

Begin with a **differential loop** representation in which R and L already include the modeled supply and return path. Only use this one-node representation when the supply and return can be combined meaningfully. For spatial multi-rail timing and cross-domain ground bounce, retain both physical networks.

![Series R and L supply a local capacitor and load](../figures/circuits/dynamic-droop.png)

KVL (Kirchhoff's voltage law) along the series path and KCL at the load yield

$$
L\frac{di_s}{dt}=V_s(t)-R i_s(t)-v(t),\qquad
C\frac{dv}{dt}=i_s(t)-i_{\rm load}(t).
$$

Before an event, with constant input $i_{\rm load}=I_0$, $i_s=I_0,\ v=V_s-RI_0$. At the moment of a load step upward, capacitor voltage and inductor current cannot jump in this ideal model. The capacitor initially supplies the difference; $dv/dt\approx-\Delta I/C$. For a current deficit over a time interval, integration gives

$$
\Delta V_C = \frac{1}{C}\int_{t_0}^{t_1}[i_{\rm load}(t)-i_s(t)]\,dt.
$$

The often-quoted $C\ge I_{\rm step}\Delta t/\Delta V_{\rm cap}$ is a sizing estimate if upstream supply current is frozen and capacitance ideal; it is not a complete transient solution.

The $R i_s+L\,di_s/dt$ expression is exact for the series feeding branch here, but **the current through it is not necessarily load current**. After a step with a local capacitor, $i_{\rm load}\ne i_s$. Substituting load $di/dt$ into every upstream inductance double-counts the decap deficit. In a multi-path network there is no single series branch covering all loads. Dynamic voltage drop follows simultaneous network equations; do not add independently computed maximum $IR$ and $Ldi/dt$ terms from different locations/times and call the sum measured droop.

Eliminating $i_s$ for constant $V_s$ gives

$$
LC\frac{d^2v}{dt^2}+RC\frac{dv}{dt}+v
=V_s-Ri_{\rm load}-L\frac{di_{\rm load}}{dt}.
$$

The natural angular frequency is $\omega_0=1/\sqrt{LC}$, damping ratio $\zeta=(R/2)\sqrt{C/L}$. For the simple series RL feeding ideal shunt C, sinusoidal load variations see

$$
Z(j\omega)=\frac{R+j\omega L}{1-\omega^2LC+j\omega RC}.
$$

Thus $Z(0)=R$, and around $\omega_0$, the network can have a large impedance peak. Finite ESR (equivalent series resistance), ESL (equivalent series inductance), package plane modes and other capacitors change the peak. This exact expression also shows why a high-Q approximation such as $Z_{\rm peak}\simeq Q\sqrt{L/C}$ cannot be indiscriminately extrapolated to heavily damped or multi-mode networks. A regulator's control loop changes the small-signal source impedance and may have slower settling than the local RLC loop. The lowest frequency behavior depends on load line and control. Nothing in these equations prescribes a universal "first/second/third droop" frequency.

### 4.2 Full network modified nodal analysis (MNA)

For a grounded node vector $v$, let $G$ be resistor conductance matrix (the DC graph), $C_m$ the capacitance matrix, $L_m$ an inductance matrix that includes mutual inductance if the model calls for it, $R_L$ series resistance of inductive branches, and $B_L$ the branch-node incidence matrix. A directed inductor branch from node a to b has column $+1$ at a, $-1$ at b, and its branch current $i_L$ flows a to b. $B_V$ similarly stamps ideal voltage-source branches, and $e(t)$ is their prescribed voltage. KCL and branch relations:

$$
C_m\dot v+Gv+B_L i_L+B_V i_V=j(t,v,T),
$$
$$
L_m\dot i_L+R_Li_L-B_L^T v=0,\qquad B_V^T v=e(t).
$$

Here $i_V$ is the unknown current in ideal source branches. A capacitor between VDD and VSS contributes $+C$ on the two diagonal entries and $-C$ on their off-diagonals, rather than being two unrelated capacitors to ideal ground. Inductance matrices must correspond to consistent loop/return port definitions and a passive physical model. Controlled sources or regulator macromodels may add state/constraints; for nonlinear loads and switches use their voltage/current relationships.

The implementation can express this as a descriptor system $M\dot x+Kx=b(t,x)$, $x=[v;i_L;i_V]$. The block structure is

$$
\begin{bmatrix}C_m&0&0\\0&L_m&0\\0&0&0\end{bmatrix}
\dot x+
\begin{bmatrix}G&B_L&B_V\\-B_L^T&R_L&0\\B_V^T&0&0\end{bmatrix}x=
\begin{bmatrix}j\\0\\e\end{bmatrix}.
$$

The algebraic voltage-source rows have no derivative; the system is not a simple ordinary differential equation with an invertible $M$. Elimination of known source nodes, reduced-order modeling and domain decomposition can reduce computational cost if interfaces and accuracy are preserved.

For a linear network, a backward Euler discretization with time step $h$ is

$$
(K+M/h)x_n=b(t_n)+(M/h)x_{n-1}.
$$

The time step is now part of the numerical model. Backward Euler is implicit and robust, but numerical damping can suppress a narrow resonance when $h$ is large. Trapezoidal integration can preserve oscillations more faithfully but can introduce numerical ringing in stiff systems; practical solvers use timestep controls, local error estimates, breakpoints at source events, suitable integration methods and nonlinear iteration. For nonlinear $j$, solve the step by iteration instead of using unknown future current as if already known.

Check the DC initial state from pre-event current. Otherwise initializing every capacitor at nominal V, or every inductor current at zero, can create artificial droop or hide pre-loaded conditions. A sleep-to-wake case needs the prior legal sleep steady state, actual partially discharged virtual rails, control sequencing and charge recovery, not the active-state DC solution. A repeated burst test needs previous periods if the ring-down has not completed.

### 4.3 Worked experiment: same mean current, very different droop

Use $V_s=0.8$ V, $R=40$ mΩ, $L=50$ pH, $C=5$ nF (illustrative differential loop). $f_0=318.3$ MHz, $\zeta=0.2$. Start at idle $I_0=0.1$ A, voltage $0.796$ V. Two sub-blocks each draw an additional 0.2 A for 0.4 ns once every 8 ns. Simultaneous start generates an extra 0.4 A; sequential start staggers the second by 2 ns. Both have the same modeled load charge per period (feed charge over a finite window may differ due to stored C/L state), $0.16$ nC plus baseline $0.8$ nC, so average current $0.12$ A and averaged DC result $0.7952$ V. The ideal fixed-voltage energy per period is $0.8(0.96\,\mathrm{nC})=0.768$ nJ; actual transient energy depends on voltage and the network.

The following standalone Python 3 script solves the two-equation RLC model using fixed-step backward Euler. No external modules are needed. It generates two voltage traces as CSV (comma-separated values): save the code as `rlc_ab.py` and run it. The pulse shape is purposefully rectangular, not a characterized chip current. Time is integer picoseconds to avoid fractional remainder selecting an extra sample on pulse boundaries.

```python
import csv

VS, R, L, C = 0.8, 0.040, 50e-12, 5e-9
BASE = 0.1
PERIOD_PS = 8000
START_PS, WIDTH_PS = 1000, 400

def simulate(shift_ps, step_ps=1, filename=None):
    dt = step_ps * 1e-12
    i, v = BASE, VS - R * BASE   # consistent idle DC state
    ymin, ymax = float("inf"), -float("inf")
    sum_load, samples = 0.0, 0
    q_check = 0.0
    # Unknowns: new i_s and v. Implicitly solve 2x2 system.
    a, b, c = 1 + dt * R / L, dt / L, -dt / C
    output = open(filename, "w", newline="") if filename else None
    writer = csv.writer(output) if output else None
    if writer:
        writer.writerow(["time_ps", "load_A", "feed_A",
                         "effective_voltage_V"])
    for t_ps in range(step_ps, 5 * PERIOD_PS + 1, step_ps):
        p = t_ps % PERIOD_PS
        load = (BASE + 0.2 * (START_PS <= p < START_PS + WIDTH_PS)
                + 0.2 * (START_PS + shift_ps <= p <
                         START_PS + shift_ps + WIDTH_PS))
        rhs_i = i + dt * VS / L
        rhs_v = v - dt * load / C
        i_new = (rhs_i - b * rhs_v) / (a - b * c)
        v_new = rhs_v - c * i_new
        # KCL: charge in capacitor equals integrated net branch current.
        q_check = max(q_check, abs(C * (v_new - v)
                                  - dt * (i_new - load)))
        i, v = i_new, v_new
        if t_ps > 4 * PERIOD_PS:   # discard startup; inspect final 8 ns
            ymin, ymax = min(ymin, v), max(ymax, v)
            sum_load += load
            samples += 1
        if writer and t_ps % 20 == 0:
            writer.writerow([t_ps, load, i, v])
    if output:
        output.close()
    return (ymin, ymax, sum_load / samples, q_check)

for shift in [0, 2000]:
    for step in [4, 2, 1]:
        vals = simulate(shift, step,
                        f"trace_{shift}ps.csv" if step == 1 else None)
        lo, hi, avg_i, residual = vals
        print(f"shift={shift:4d} ps, h={step} ps:"
              f" min={lo:.6f} V, max={hi:.6f} V,"
              f" avg={avg_i:.6f} A, KCL={residual:.2e} C")
```

Numerically solving the same update equation for 1 ps steps gives approximately the following for the last period (rounded; rerun locally to inspect convergence and plot the full waveform):

| Schedule | Average modeled current | Min effective V | Max effective V | Maximum loss vs nominal |
|---|---:|---:|---:|---:|
| Simultaneous | 0.120 A | 0.768 V | 0.812 V | 32 mV |
| Staggered | 0.120 A | 0.781 V | 0.804 V | 19 mV |

In the example, staggering reduces the drop by about 13 mV and the overshoot; an average-current DC solver assigns identical voltages. The minimum is not determined solely by the instantaneous peak: current through the inductive feed may continue after the pulse and build overshoot. The second 2 ns-delayed pulse in this particular test arrives at a different phase of the ringing. Different delay, repetition, RLC or initial state could make staggering worse. A realistic ECO must therefore sweep delay, clock phase, pulse widths and burst patterns at the actual impedance modes, check architectural throughput/deadline and EM/thermal effects. It is not sufficient to show one convenient waveform.

To validate the scalar model in a circuit simulator, the equivalent netlist is below for ngspice (SPICE circuit simulator). Use the documented `.tran` and `PULSE` syntax of the installed version and compare operating point and waveform with the Python code. Save as `rlc_ab.cir`; alter second delay from 1 ns to 3 ns for the staggered case. The finite 1 ps edges here differ from the Python rectangular model by a tiny amount of charge; use tolerances and time-step refinement rather than requiring bit-exact traces. The modeled VSS is ideal except for the resistance/inductance already lumped into this differential loop. Do not confuse it with a full two-rail layout extraction.

```spice
* Teaching-only lumped differential-loop model
Vsource src 0 DC 0.8
Rloop src n1 0.04
Lloop n1 die 50p
Cdie die 0 5n
Iidle die 0 DC 0.1
Ione die 0 PULSE(0 0.2 1n 1p 1p 399p 8n)
Itwo die 0 PULSE(0 0.2 1n 1p 1p 399p 8n)
* TSTEP, TSTOP, TSTART, TMAX
.tran 1p 40n 0 1p
.meas tran vmin MIN v(die) FROM=32n TO=40n
.meas tran vmax MAX v(die) FROM=32n TO=40n
.end
```

Run `ngspice -b rlc_ab.cir`. The [ngspice manual](https://ngspice.sourceforge.io/docs.html) describes initial DC operating-point calculation and transient settings. We did not execute this SPICE deck or a physical layout in this chapter; it is a reproducibility exercise. The teaching circuit nevertheless provides a clear expected direction and scale, against which a solver setup can be checked.

### 4.4 Time windows, mesh resolution and numerical sanity checks

A dynamic signoff report needs at least three axes of coverage: time, physical location and legal scenarios. Select an **analysis duration** long enough to include prior load, transient onset, sustained events and recovery; and a **numerical timestep** short enough to resolve the fastest materially relevant current rise/clock edge and electrical modes included in the model. A waveform's dump interval, current pulse resolution, solve timestep, and output/reporting bin are four distinct quantities. A solver can be stable with coarse steps while losing the very overshoot or droop peak being audited.

Practical checks:

- Run with a smaller timestep and compare minimum/maximum local voltage, occurrence time and duration below threshold. Repeat until the conclusions are stable relative to budget. For stiff models or event-driven waveforms verify pulse charge and solver breakpoints, not just the printed sampling period.
- Compare cell-region binning or model reduction against a finer model in the hotspot. Spatial averaging can remove narrow via/rail bottlenecks; time averaging can remove edge correlation. Calibrate the reduction on both typical and worst patterns.
- Validate the limiting DC solution against Section 2 for constant activity. For a passive linear network, after transients settle the voltage should tend toward the DC result. Energy balance holds over periodic steady state or after including changes in stored capacitor and inductor energy over a finite window:
  $E_s=E_{\rm load}+\int \sum R_e i_e^2\,dt+\Delta E_C+\Delta E_L$ for this passive model. Add other modeled losses or source behavior where relevant.
- Check that the electrical model does not output unphysical self-generated energy: passive package/board models should be passive and causal; active regulators require a valid closed-loop model and stable operating conditions. Spot-check waveforms against a more detailed model and known unit tests.
- Record context for each min/max: instance pin, rail, x-y coordinate and layer/node, time, waveform ID, OPP/temperature, clock/operation at that timestamp, upstream source and uncertainty.

One global "99th percentile" map is insufficient. The 99th percentile across cells is different from the fraction of time one cell spent above a limit. Neither alone guarantees all timing-sensitive events pass.

---

## 5. Package, board, voltage regulator and the return path

A die-only analysis with ideal sources at every top-metal intersection can pass while the actual package starves a region. The [power-planning chapter](../05_Backend_Physical_Design/03_Floorplanning_and_Power_Planning.md) explains how physical sources are selected; this section explains the electrical contract a power engineer must request from the package/board team.

### 5.1 Ports and reference planes: what it means to join models

A port is a defined pair of terminals and voltage/current reference direction. "VDD bump 27" is insufficient for an AC model unless the return terminal/path and physical model's reference plane are also defined. For a common-return model, explicitly identify common VSS connection and whether different rails share return impedance. A port at a bump cannot simultaneously be treated as an ideal voltage source and as a free electrical connection to a finite-impedance package model. That would constrain its voltage incorrectly or count the same loss twice.

Use a boundary ledger:

| Segment model | Upstream port | Downstream port | Includes |
|---|---|---|---|
| Regulator small-/large-signal model | Board input rail or reference | Sense/output pads | Setpoint tolerance, load line, feedback bandwidth, limits as characterized |
| PCB/package extraction | Regulator/board/sense terminals | Die VDD/VSS bumps | Planes/traces, via/connector access, package paths, mounted cap networks if modeled |
| On-die PG extraction | Die VDD/VSS bump landings | Cell/macro PG pins | Die routing, vertical vias, power switches if represented, die decap if included |
| IP macro model | External PG pin(s) | Internal load or validated electrical reduction | Internal grid/losses and local current, macro capacitance if included |

Partition by actual modeled boundaries. A detailed package model can include die-side decap or mounting inductance; do not add those a second time. A pin capacitance may already be present in the macro PG abstraction. A board-level model may include regulator output impedance or only passive traces. The port list and provenance must say which.

### 5.2 Impedance matrices, mutual coupling and S-parameters

For small-signal linear operation at a chosen bias, let $\Delta i_r(f)$ be current variation at rail-region port $r$, and define its positive direction into the passive PDN. Then $\Delta v(f)=Z(f)\Delta i(f)$. For *increase in load current* the passive-PDN injected current has opposite sign; voltage droop is the corresponding decrease. The impedance matrix $Z(f)$ has self-impedances $Z_{aa}$ and transfer impedances $Z_{ab}$. The scalar target

$$
|Z_{\rm target}| = D_{\rm available}/\Delta I_{\rm step}
$$

is a screening heuristic for an assumed current envelope, with the budget remaining *after* separately allocated source/DC tolerance. For several ports, droop depends on $\sum_b Z_{ab}(f)\Delta I_b(f)$, including phase, transfer coupling and different local limits. At one sinusoidal frequency this expression directly relates voltage amplitude to current amplitude. Bounding $|Z(f)|$ alone across a selected band does not prove the peak time-domain response to arbitrary waveforms; verify the transient for the permitted current spectrum and phases.

Package or board EM (electromagnetic field) extraction can give a lumped RLC network or frequency-dependent multiport model; S-parameters describe normalized incident-to-reflected waves at ports. The Touchstone file format records such network parameters, frequency and reference impedances. For consistent power-wave definitions with positive real diagonal reference impedance $Z_{\rm ref}$, conversion to impedance can be written

$$
Z=Z_{\rm ref}^{1/2}(I+S)(I-S)^{-1}Z_{\rm ref}^{1/2}.
$$

Derive the common equal-reference case from $v=\sqrt{Z_{\rm ref}}(a+b)$, $i=(a-b)/\sqrt{Z_{\rm ref}}$, $b=Sa$. Here $S$ and $I$ are matrices, $a,b$ are incident/reflected wave vectors. Near short/long-wavelength limits or an $I-S$ singularity, conversion can be ill-conditioned, so use the solver's validated representation rather than hand-editing data. Check file units, port order, reference impedance, single-ended versus mixed-mode conventions, reference plane, frequency extent, extraction/measurement temperature, DC resistance continuity, passivity and causality. S-parameter sampling that omits DC must be connected to a validated low-frequency/DC model; frequency extrapolation can create a false transient. A frequency-domain model generally needs a causal time-domain representation (for example a fitted passive rational model) to drive the transient solver. [IBIS Open Forum's Touchstone 2.1 specification](https://ibis.org/touchstone_ver2.1/touchstone_ver2_1.pdf) is the primary format reference; it is not a qualification of a particular model.

Mutual inductance is another reason that "N bumps in parallel divides inductance by N" is an assumption, not a law. For $N$ identical paths with self-inductance $L_s$, uniform mutual inductance $M$ of matching polarity and equal currents, flux linkage of each is $[L_s+(N-1)M]I_{\rm total}/N$. Effective inductance is $[L_s+(N-1)M]/N$. If $M=0$ it reduces to $L_s/N$; for positive coupling the benefit saturates. Actual loop inductance depends on return geometry and unequal path currents. Extra supply bumps without corresponding return paths may reduce one DC bottleneck but not the AC loop you wanted to fix.

### 5.3 Anti-resonance and decap placement

A real decap (decoupling capacitor) has impedance

$$
Z_C(j\omega)=R_{\rm ESR}+j\omega L_{\rm ESL}+1/(j\omega C).
$$

In isolation it has a minimum near $f=1/(2\pi\sqrt{L_{\rm ESL}C})$, and is inductive above that. Adjacent decap bands and package inductance form modes: at some frequencies branches' susceptances cancel in parallel and impedance peaks. For a sinusoidal current at such a mode, voltage amplitude can be large even if average current is modest. Verify the result in the actual multiport impedance and time-domain response; simply adding capacitance can move the peak into the dominant repeated-burst band. Neither "fastest tier has zero latency" nor "the regulator is always too slow" is a general circuit property; distances, parasitics and feedback design define the response.

Worked lower-bound sizing: in an illustrative 0.8 V island, suppose a 0.20 A increment remains unsupported by the upstream feed for 0.5 ns and the decap's allowed capacitive droop is 20 mV. Ideal charge sizing gives $C\ge0.20\cdot0.5\mathrm{ns}/0.020=5$ nF. But if local decap/access ESR is 10 mΩ and the pulse rises approximately linearly in 50 ps through a modeled 2 pH local series inductance, the corresponding drops are 2 mV and 8 mV for that branch at peak/ramp-end respectively. If the *whole branch budget* was 20 mV and these are conservative simultaneous allowances, only 10 mV remains for charge depletion, giving a conservative $C\ge10$ nF under these assumptions. A coupled network can share supply current, so this arithmetic is a pre-sizing bound, not signoff. Compare with actual area/density, leakage, voltage dependence, physical availability, metal layer usage, inrush and regulator stability. In a fixed-current DC solve, adding an ideal capacitor has no effect at all. Decap placement informed by static hot regions is a heuristic prioritization, not evidence of reduced static resistive drop.

Decap strategies are complementary:

- On-die: closest to fast local loads, effective only if the connecting metal/rail has sufficiently low impedance. MOS decap may leak and occupy logic area; other technologies have process-specific density, leakage and integration costs.
- In/near package: supports larger charge transfer at longer times, constrained by loop inductance, attachment and package modes; interacts with on-die capacitance.
- On board: bulk energy and slower source response, constrained by traces, planes, connector and regulator loop. Large capacitance may increase power-up charging and change stability.
- Damping: reduce high-Q anti-resonance with properly placed, intentionally lossy but appropriately AC-coupled elements. Adding arbitrary series DC resistance may worsen static budget; damping is not always equivalent to a bad source resistor.

The power engineer sketches the expected impedance modes, examines their frequency and amplitudes in the extracted model, identifies workload excitation bands, proposes a physical/sequence change, and reruns the transient. Report the **entire** path to closure; a pretty impedance plot without the load spectrum is incomplete.

### 5.4 Regulators, power switches, and multi-domain transitions

The source is not always a linear fixed-voltage network. An integrated voltage regulator (IVR), buck regulator or low-dropout regulator (LDO) has bandwidth, current limits, soft-start, voltage slew, efficiency and possible load-line/adaptive voltage positioning. Use its approved model for the intended OPP and output capacitor configuration to test steady state, load step, load release, repeated pulse, and DVFS transitions (dynamic voltage and frequency scaling). A load-line offset is a DC design choice; the real dynamic window depends on controller response and cannot be assumed to halve for every load step.

For a switched virtual rail, the supply switch network must both sustain active load (on-resistance and EM) and fill local capacitance at wake. Charge needed to raise capacitance $\Delta V$ is $C\Delta V$; if upstream allowed current increment is $I_{\rm lim}$, the fastest possible ideal ramp is bounded below by $C\Delta V/I_{\rm lim}$, excluding active load and resistive/switch/feedback constraints. Example: 50 nF from 0 V to 0.8 V requires 40 nC. With 0.5 A spare feed it needs at least 80 ns, even before active current or switch transition constraints. Distributed/segmented switches alter current path and timing; an actual staged wake must also honor power-good detector thresholds, retention, reset, clock and isolation contracts from [Chapter 07](07_Power_Gating_Retention_and_Wake_Sequencing.md). The supply network can droop in *another already-running domain* during wake through shared VDD/VSS. Test that victim path, not only the waking rail.

---

## 6. Block, subsystem and full-chip flow: what actually goes in and comes out

Full-chip circuits are too large to simulate each transistor and all extracted metal branches naively at every workload event. Partitioning is required, but partitioning must not erase shared impedance or macro current concentration.

### 6.1 Hierarchy and boundary reduction

At DC, with external grid boundary $v_b$ and internal node vector $v_i$, a linear block can be represented as

$$
\begin{bmatrix}G_{bb}&G_{bi}\\G_{ib}&G_{ii}\end{bmatrix}
\begin{bmatrix}v_b\\v_i\end{bmatrix}
=\begin{bmatrix}j_b\\j_i\end{bmatrix}.
$$

Eliminate internal unknowns $v_i=G_{ii}^{-1}(j_i-G_{ib}v_b)$ to obtain

$$
(G_{bb}-G_{bi}G_{ii}^{-1}G_{ib})v_b
=j_b-G_{bi}G_{ii}^{-1}j_i.
$$

This Schur complement preserves boundary electrical interactions for the given linear DC network and current sources, provided $G_{ii}$ is invertible under the boundary definition. It does *not* retain interior node voltages explicitly: reconstruct them or retain designated observables for internal signoff. In AC/transient analysis, reduced-order networks need frequency-dependent or state-space behavior, with validated passivity/coupling, internal observation points and the same PG port semantics. Internal voltage-sensitive loads need qualified treatment rather than freezing their behavior to one arbitrary source voltage.

A power-grid view (PGV) or other vendor-specific macro abstraction may carry such electrical behavior and current mapping; exact file contents depend on tool/IP flow. [Cadence's Voltus-XFi documentation](https://www.cadence.com/en_US/home/resources/datasheets/voltus-xfi-custom-power-integrity-solution-ds.html) describes handing transistor-block PG models to Voltus for full-chip analysis. Check the actual view's ports, included R/L/C, switch states, leakage/dynamic models and validated internal voltage limits. A macro's current drawn entirely at one fictitious corner pin will look different from distributed PG-pin current; a block analyzed with all pins at perfectly fixed VDD/VSS may miss the subsystem's real boundary variation. Establish a contract at macro instance placement, not just library identity.

Verification of a hierarchical flow:

1. Run a small flat reference (one or a few representative macros or regions) with a detailed grid.
2. Apply the same source, current, rail and temperature assumptions to the hierarchical model. Compare boundary current/voltage and internal sentinel nodes, DC and transient, across multiple current patterns and port excitations.
3. Vary boundary conditions and neighboring load, not just the nominal isolated block. For the reduced model, expose internal limit violations or conservatively characterize the allowable boundary voltage waveform.
4. Reject or refine a model that misses the actual worst node, even if boundary power matches. Measure computational cost and accuracy separately.
5. Use full-chip package/source attachments and report top-level rail currents, cross-block/rail coupling, source voltage and worst conditions. Validate no double counting of grid resistance, load energy or decap at interfaces.

### 6.2 Stage contracts and ownership

| Stage | What already exists | What analysis is meaningful | What is missing / gate |
|---|---|---|---|
| Product spec / architecture | Workloads, OPPs, power/thermal target, macro estimate, package concept | Top-down rail/current allocation, target impedance, preliminary density and power-state transition bounds | No detailed locations/current pulses; reject impossible budgets, not sign off |
| Floorplan | Area, domain and macro coordinates, proposed bump/source distribution, straps, estimated block loads | Provisional static map, high-current routes, macro pin access and bump/strap feasibility, coarse dynamic envelope | Validate all rails and routes before placement, preserve routing and timing resources |
| Placement and power-grid generation | Cell locations, instantiated PG structures, preliminary signal and clock assumptions | Distributed static IR and current hot regions, candidate decap and region sizing, early transistor/macro power-model placement | Clock tree, signal RC and routed PG may change; include known missing power separately |
| Post-CTS / post-route | Clock tree, final/sufficiently detailed PG connections, parasitics, mapped gate activity | Repeat static, dynamic and branch current, targeted windows, voltage-aware timing analysis | Run all project-qualified conditions, remove placeholders |
| Tapeout gate | Frozen physical and logic databases, package/board/OPP/DFT models, qualified libraries and extraction rules | Final chip/package dynamic and static voltage maps, current/EM reports, voltage-timing/functional checks, hot-temperature checks | All unresolved violations explained/closed by responsible owners, approved waivers only |
| Silicon characterization | Board/regulator configuration, on-die/board sensors, measured faults and power | Compare operational envelopes and bounded droop observations to predictions, diagnose reference-point and workload mismatch | Limited bandwidth/spatial observability; silicon passing tested workload does not prove exhaustive safety |

### 6.3 Concrete artifact manifest

A run directory should be deterministic to inspect regardless of commercial tool. The following filenames are a suggested *project schema*, not claimed vendor-native names:

```text
runs/pdn/<design_rev>/<scenario_id>/<corner_id>/
  manifest.yaml               # hashes, tool versions, method, units, timestamps
  inputs/
    design.odb                # or qualified implementation database/layout
    implemented.v             # frozen netlist
    constraints.sdc           # timing/clock constraints and generated clocks
    intent.upf                # Unified Power Format, legal power states
    libraries.manifest        # library, macro and rail-current model versions
    pg_extract.manifest       # geometry/RC decks, switches, macro PG views
    package_ports.csv         # rail+terminal, x/y, return and reference plane
    package_and_board.manifest
    source_model.manifest     # regulator, DC source voltages and package boundary
    activity.manifest         # workload hash, ROI, timescale, VCD/FSDB/SAIF
    pin_current_map.csv       # instance/rail/pin/node, average I or waveform ID
  reports/
    connectivity.log          # floating rail / missing source / PG pin
    activity_coverage.csv     # matched/propagated/defaulted by block, rail
    rail_balance.csv          # source/load/return currents, energy reconciliation
    static_voltage.csv        # instance, coordinates, VDD, VSS, Veff, drop_ref
    branch_currents.csv       # branch/layer/via, current and extraction geometry
    dynamic_extrema.csv       # location, min/max, time and duration, scenario
    voltage_traces/           # local extrema + clock/data/timing reference traces
    rail_current_traces/      # source port and targeted local demand
    impedance/                # frequency response, port identities, limit
    violations.csv            # rule ID, margin, owner, current status
    voltage_aware_timing.csv  # path/clock event, reference and new slack
  debug/
    worst_hotspot.png         # overlay voltage, load, layer, bumps/blockages
    path_to_source.csv        # high-loss/current branches for revision comparison
    change_vs_baseline.csv    # matches scenario/model versions and physical IDs
```

Keep exact input paths and hashes in the manifest regardless of where the files live. An entry in `static_voltage.csv` should include instance, coordinate, rail/pin, source-referenced voltage and effective supply, corner, scenario, limit, signed margin and currents; avoid ranking incomparable reference voltages in one column. The current mapping file needs explicit units and whether its values are A, mA or power-derived average currents.

Solver outputs should be accompanied by warnings that affect interpretation (missing macro models, unmapped instances, disconnected rails, model fallback, convergence failure, extrapolation). A successful process exit code and nonempty report do not resolve those. A final pass gate rejects stale inputs, unapproved defaults for significant current, uninformed source boundaries and invalid voltage characterization.

### 6.4 Representative commercial tool flow (not guessed CLI syntax)

| Task | Representative tool family | What to validate in the handoff |
|---|---|---|
| Logical activity/power; including delay/glitch-aware estimation and per-hierarchy power | Synopsys PrimePower (older environments may expose PrimeTime PX); Cadence power flow | Exact netlist, signal parasitics, library voltage/state and rail models, clocks, activity coverage, time bins, report boundary |
| Full-chip voltage drop, including static and dynamic, and current-based EM | Ansys RedHawk-SC / Cadence Voltus IC Power Integrity | Routed PG or proper stage geometry, bump and source conditions, package/board models, macro PG abstractions, current pulse or vectorless method, temperature/extraction and rule deck |
| Voltage/timing integration | Voltage-aware STA (e.g., RedHawk-SC/PrimeTime integration; Voltus/Tempus PI) | Instance map, voltage-sensitive clocks and data arcs, event alignment, interpolation/derates, clock uncertainty and timing output |
| Custom macro/grid electrical modeling | SPICE/custom power integrity and qualified macro models | Supply-terminal waveforms/pin mapping, model scope, validated internal response and limits |

These are supported capability *examples* from the [PrimePower official page](https://www.synopsys.com/implementation-and-signoff/signoff/primepower.html), [Cadence Voltus official page](https://www.cadence.com/en_US/home/tools/digital-design-and-signoff/silicon-signoff/voltus-ic-power-integrity-solution.html), [Ansys RedHawk-SC training](https://learninghub.ansys.com/c/ansys-redhawk-sc-getting-started/298), [RedHawk-SC–PrimeTime timing flow](https://learninghub.ansys.com/c/ansys-redhawk-sc-voltage-timing-flow-with-synopsys-primetime/578), and [Cadence Tempus PI flow](https://www.cadence.com/en_US/home/company/newsroom/press-releases/pr/2019/cadence-announces-tempus-power-integrity-solution-for-signoff-ti.html). Actual Tcl/CLI command names, library requirements and file formats depend on licensed versions and foundry methods. Obtain the approved per-project setup and tool help rather than using an unattributed script. The trained workflow is the reproducibility contract: read/sanity-check design, extract and validate PG, establish source ports, establish rail currents, run static and current reports, configure transient and scenario timing, run electrical solve, export per-pin voltage/time and branch traces, check timing/reliability rules, debug and repeat.

---

## 7. From local voltage to timing and functional consequences

The gate delay on data, and the arrival time of the clocks that launch and capture that data, can all move with voltage. Voltage-dependent setup/hold checks, maximum transition and noise margins can change as well. A minimum-voltage heatmap is useful for placement/debug; it is not equivalent to a timed launch/capture proof.

### 7.1 Device delay and its local voltage dependence

For an illustrative inverter model, using alpha-power-like current $I_{\rm on}\propto(V_{\mathrm{eff}}-V_t)^\gamma$ and transition charge approximately proportional to $V_{\mathrm{eff}}$, $t_d\propto V_{\mathrm{eff}}/(V_{\mathrm{eff}}-V_t)^\gamma$. The sensitivity is

$$
\frac{d\log t_d}{dV_{\rm eff}}
=\frac{1}{V_{\rm eff}}-\frac{\gamma}{V_{\rm eff}-V_t}.
$$

The model typically captures the trend that delay rises as supply falls, but it is valid only within its assumptions; input/output swing, data state, stack structure, advanced-node behavior, temperature inversion, body effects, slew and load change the delay. These coefficients are not qualified STA derates. Use actual library characterization across allowed voltage/temperature points, approved voltage interpolation/derating and path analysis; do not extrapolate below the library validity range. Effective supply alone may also be insufficient for certain multi-rail or interface cells with distinct absolute input/output voltage relationships.

Worked sensitivity for intuition only: $V_{\rm nominal}=0.8$ V, $V_t=0.3$ V, $\gamma=1.3$, then a decrease by 40 mV gives $t_d(0.76)/t_d(0.8)=0.95(0.5/0.46)^{1.3}\approx1.059$, about 5.9% in this toy model. A 200 ps data path would gain about 12 ps if every arc obeys the same approximation and local droop persists through traversal. Actual paths involve propagation through individually characterized cells and wires, spatially different rail voltages and clock arrival changes. The result is not a universal ps/mV slope or a signoff pass.

### 7.2 Setup and hold: why clock location changes the sign

Let $t^L_c$ and $t^C_c$ be clock arrivals at launch and capture registers relative to their respective ideal edge times, $T$ the period, $t_{cq}$ clock-to-Q delay, $d_{\max/\min}$ data propagation delay, $t_{setup},t_{hold}$ timing checks and $u$ timing uncertainty in the relevant analysis. For the simple same-clock single-cycle case,

$$
S_{\rm setup}=T+t^C_c-t^L_c-t_{cq,\max}-d_{\max}-t_{setup}-u_{\rm setup},
$$
$$
S_{\rm hold}=t^L_c+t_{cq,\min}+d_{\min}-t^C_c-t_{hold}-u_{\rm hold}.
$$

A slower capture clock can *help setup* while *hurting hold*. A slower launch clock does the opposite. Slower data generally hurts setup but may help hold. Clock path common segments share timing variations (including voltage events at their actual traversal times); applying independent worst-case droop to common arcs in every check can introduce unsupported pessimism. But same location does not guarantee same time or same effect: launch and capture may traverse that segment on different edges. Coupled timing and voltage analysis must respect common-path correlation, time alignment and qualified uncertainty/derate composition.

Example (ps, illustrative). Original setup slack is 25 ps at $T=500$ ps and original hold slack 18 ps. Suppose correlated voltage timing evaluation for a valid scenario yields $\Delta t^L_c=10$, $\Delta t^C_c=28$, $\Delta(t_{cq,\max}+d_{\max})=31$, $\Delta t_{setup}=3$, unchanged uncertainty. Setup change $=28-10-31-3=-16$ ps, leaving **9 ps**. If only the minimum-delay data path changes by 5 ps (including min clock-to-Q) and hold check grows 2 ps, hold change $=10+5-28-2=-15$ ps, leaving **3 ps**. If the next event's capture clock instead adds only 4 ps while the other setup delays remain unchanged, setup change $=4-10-31-3=-40$ ps, leaving **−15 ps**. The same data-path sensitivity does not prove the same slack. These are two plausible hypothetical scenarios, not measured design timing.

A static per-instance voltage map can drive spatially-aware DC timing at that mode. Dynamic waveform analysis must account for time overlap between each cell's voltage disturbance and its switching interval, plus clock jitter/edge propagation. Where a tool uses worst-envelope or path-specific voltage instead of explicit full transient timing, record the bound and conservatism, and use the qualified integration scheme. If the library characterization lacks dynamic waveform dependence, a conservative supported model may be necessary. Picking the maximum reported IR loss anywhere on the die and applying it to all data arcs, without clocks, is neither an accurate correlated result nor automatically a rigorously conservative timing bound for hold.

### 7.3 Other validity boundaries: memory, analog, clock generation

Timing closure of standard-cell paths is not all functionality. SRAM read stability, write ability, sense-amp timing and retention have legal operating voltage/temperature/operation limits given by IP characterization. PLL (phase-locked loop) and clock distribution can be sensitive to rail noise and phase jitter; analog/PHY (physical-layer interface) supplies may impose ripple/overshoot and cross-rail sequencing envelopes. Receiver compatibility depends on both driving and receiving rails, including VSS shift. Clock stretching or droop detection may preserve digital data-path setup, but cannot repair an analog reliability violation or an SRAM read whose rail crossed its functional floor before recovery. Brownout/undervoltage detection and reset policy are part of architecture/firmware for the conditions they can safely recover from.

The outcome of voltage analysis should therefore be at least:
- timing startpoint/endpoint path, launch/capture event, clock/data split, local voltage/timestamp or envelope, setup/hold slack and methods;
- memory/analog/IO validity check using IP-defined voltage limits and time conditions;
- maximum excursion for supply stress, power-switch and regulator conditions;
- issue list with owner and legal scenario, not just red pixels.

If a circuit fails, verify architectural recovery or prevent entry to the scenario. Do not lower design requirements by labeling failed function as power saving.

---

## 8. Debugging a voltage hotspot: from symptom to fix

Treat the first bad report as a hypothesis generator, not an ECO instruction. The same red voltage pixel may come from a real switching bottleneck or an input error. First prove the run is electrically valid, then identify where the budget was spent and whether it is a DC, transient or timing-alignment problem.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12},"htmlLabels":false}}%%
flowchart TD
    A["Hotspot at instance, rail and time"] --> B{"Inputs valid?<br/>PG connectivity, mapped current, sources"}
    B -->|"no"| FIX["Repair setup / model and rerun"]
    B -->|"yes"| C{"Static loss also high?"}
    C -->|"yes"| D["Trace DC path: bump, strap,<br/>via, local rail, power switch, return"]
    C -->|"no"| E["Compare current pulse / phase /<br/>local decap / package impedance"]
    D --> F["Change one physical or<br/>load-distribution variable"]
    E --> G["Change stimulus timing or<br/>decap / impedance variable"]
    F --> H["Same-scenario A/B solve"]
    G --> H
    H --> I{"Improves actual voltage,<br/>timing and other limits?"}
    I -->|"no"| J["Reject or reclassify"]
    I -->|"yes"| K["Check new hotspots / EM /<br/>STA / DRC / other modes"]
    K --> L["Freeze evidence or iterate"]
```

### 8.1 Step-by-step: a practical debug session

Suppose, in the suggested run-directory schema (§6.3), `dynamic_extrema.csv` marks an execution cluster cell at 0.725 V when the project-specific allowed local minimum for that operation is 0.750 V. Nominal voltage is 0.8 V. A static map for the same legally active mode and chosen average-current window shows 0.779 V (21 mV loss). It is tempting to call the difference 54 mV of dynamic droop, but first inspect the voltage immediately before the event; if the pre-event state was 0.792 V, then the incremental drop at that node was 67 mV. The separately solved average mode is not the initial condition.

1. Open `connectivity.log`, source map and `activity_coverage.csv`. Verify VDD/VSS domain exact name, location, pin ID, power-state legality and voltage model. Count total mapped dynamic and leakage charge/energy by hierarchy and compare with the independently estimated power. A missing macro, missing VSS terminal or unrealistic default toggle can create false confidence or pessimism.
2. Open `static_voltage.csv` and `branch_currents.csv`. Inspect supply and return separately, local rails as well as top-level stripes; choose neighboring known-good cells for comparison. For each high-loss branch compute $IR$ from extracted resistance and reported branch current. In a mesh, many currents are shared; a high current branch need not be the maximum voltage contributor if it is very low resistance. Use sensitivity or controlled reroute/change rather than pretending there is one path. Check obvious local necks and via-access arrays.
3. Open `voltage_traces/` and `rail_current_traces/` at the hotspot timestamps. Overlay load current at nearby blocks, upstream branch current, capacitor charge/voltage and package ports. Inspect phase relationships, not just magnitude. If all nearby loads ramp on the same edge while feed current lags, local charge deficit is implicated. If bump voltages all sag together and distant regions correlate, inspect package/regulator modes. If VDD is normal but VSS rises sharply, return routing/package coupling is implicated.
4. Compare impedance at the hotspot and transition/repetition rates with `impedance/`. Vary a single current timing or impedance parameter in an exploratory run while preserving charge and work; use this as a causal A/B test. Example: replay the same two groups with legal phase staggering, preserving total events; if local minimum improves, alignment matters. Separately run with idealized bump ports or exaggerated local decap to isolate supply path sensitivity, but label these diagnostic non-production configurations. They cannot be used as final signoff runs.
5. Inspect `voltage_aware_timing.csv` for actually sensitive launch/capture or macro operations. Some tiny voltage violations may not cause timing failure, but if they cross a hard functional or reliability limit they are still failures. Conversely timing failure can occur while all cells satisfy a crude global percentage.
6. File a violation with exact baseline hash, model boundary, scenario, location, margin, implicated physical/current path, proposed owner and next falsification test. Attach a focused trace/overlay and before-after numbers. Avoid reporting generic "IR bad, add decap."
7. Apply the chosen ECO to a separate design revision, keep the original workload/mode/source assumptions fixed, rerun. Re-extract after physical changes, re-simulate activity as needed after RTL/clock changes, compare same completed work and timing constraints. Inspect unaffected scenarios and migrated hotspots before declaring closure.

### 8.2 Common mechanisms and remedies, ordered by diagnosis

| Observed failure | Likely mechanism and confirming experiment | Possible repair | Cost or new risk |
|---|---|---|---|
| Thousands of cells near macro edge at lower DC voltage | Sparse top-to-local feed or blockage; trace local branch voltage differences, compare aligned neighboring region | Wider/closer stripes, extra legal via stack, macro orientation/channel planning | Signal routing resource, macro legality, coupling, extra metal and via verification |
| Single cell row or island at implausibly low voltage | Missing/misconnected power rail or switch, or invalid source/drain mapping; rail-connectivity check | Correct physical connectivity, domain intent and macro pin mapping | May invalidate previous assumptions; rerun all states |
| Local DC hotspot with high demanded current concentrated in narrow region | Load density, high cell leakage, clock buffering, bank placement; compare same total load spread spatially | Cell spreading, local clock/memory access shaping, legal macro/logic relocation, lower leakage cells where slack allows | Wirelength/load, timing, area, congestion, changed event timing |
| Transient dip while low average IR and source current lag | Local charge deficit; overlay $i_{\rm load}-i_s$, test equal-charge stagger and extra local capacitance | Decap near load, reduce series access, reshape wake/enable timing | Cap leakage/area, inrush, performance delay, CDC/clock-control validation |
| Ringing recurring at a burst rate, multiple correlated regions | Package or board mode, common-return coupling; compare transfer impedance and pulse repetition | Package/return path improvement, tuned capacitance/damping, control or scheduling change | New resonant peak, regulator stability, board/package redesign, firmware latency |
| Ground bounce dominant although VDD alone passes | VSS path/return congestion or simultaneous switching | More robust return paths, source/ground bump planning, legal activity spreading | Package pin and routing budget |
| Waking domain droops another active domain | Inrush through shared source or return; compare staged wake with same starting state | Distributed switch sequence, slew shaping, separate supply if justified | Wake latency, switch area/leak, state handshakes, functionality during transition |
| Capture-only DFT violation | At-speed launch/capture current concentration, clock alignment; inspect test-specific vectors, not average shift | ATPG (automatic test pattern generation) constraints / X-fill / partitioned capture or stagger validated for timing | Test coverage, vector count, test time, capture realism |
| Worst timing path fails with acceptable scalar voltage map | Local time-correlated data and clock effects | Voltage-aware path ECO, clock route change, lower OPP frequency if product accepts, adaptive clocking | Hold/setup interplay, clock jitter, guardband/throughput, other corners |
| Steady drop grows after heating | Leakage + effective network resistance change with temperature | Lower leakage, reduce local sustained load, cooling or grid improvement | Thermal and performance budgets, timing/VT trade-offs |

The remedy is chosen by mechanism, not by tool-recommended quantity alone. For example, a lower-threshold-voltage cell or larger driver can improve data delay but increases leakage or transition current and may worsen droop, erasing the gain. A temporary peak reduction by scheduling may extend runtime or increase static/background energy; compare equal completed work and latency requirements. Widened straps can improve DC but occupy space that forces longer high-capacitance signal routes. A physical ECO needs timing, DRC (design rule checking), LVS (layout versus schematic), PG connectivity, extraction, EM and all relevant power states rerun.

### 8.3 Small-signal sensitivities to guide—not substitute for—closure

For a fixed-current linear network $Gv=j+b_s$, a perturbation of source/load at unchanged geometry satisfies $G\delta v=\delta j+\delta b_s$. A geometry perturbation changes conductance and source stamps, yielding to first order

$$
G\delta v\approx \delta j+\delta b_s-(\delta G)v.
$$

For an internal resistor $a-b$ with conductance change $\delta g$, the stamp is $\delta G=\delta g\,dd^T,\ d=e_a-e_b$. Hence its sensitivity is related both to the branch's existing voltage difference $d^Tv$ and the transfer effect of injection location: $\delta v=-\delta g\,G^{-1}d(d^Tv)$, at fixed loads/sources. This explains why adding metal across a large-voltage-gradient bottleneck often helps more than adding the same conductance in a region with near-equal potential. Where one end is a fixed source the source-stamp change must be included. Finite, topology-changing and nonlinear ECOs require a fresh solve, especially if load distribution or temperature shifts.

Linear sensitivity is also useful to prioritize current reductions in a neighbor whose transfer impedance strongly couples to the failing node. An aggressor need not be the top hierarchy by average watts. In the dynamic case a transfer impulse response determines which time pattern at an aggressor port affects the victim at time $t$; moving an event may avoid the vulnerable path time even when the total energy is unchanged. Always check the displacement's legality and new worst event.

---

## 9. What is a "pass" on an industrial signoff gate?

The criteria originate in product, foundry, IP and electrical specifications, not a universal rule of "5% static / 10% dynamic." Chapter 06's percentages and frequency scales are useful for illustrative calculations; treat them as examples, not specifications or guaranteed safety. Some circuits have much smaller allowable droop than others. A minimum voltage over one duration may have a different meaning from a sustained loss or a high-frequency ripple. Some constraints are absolute VDD/VSS levels at specified pins, not percentages. The right limits may differ by OPP, rail, macro type, operating mode, temperature, activity, tested reliability objective and analysis model boundary.

### 9.1 Budget partition with an evidence ledger

Illustrative product situation: source request 0.800 V, qualified circuit/timing minimum local voltage 0.730 V in a specified mode; separately assess max voltage. Allowable total low-voltage loss vs source request = 70 mV. One preliminary allocation could give source tolerance 8 mV, upstream path DC loss 12 mV, on-die DC loss 18 mV, additional transient response up to 25 mV from defined pre-event operating point and 7 mV residual modeling/design margin. This sum is an allocation of *distinct contributions*, not a claim that their peaks occur simultaneously. Define each boundary and correlation and check the actual worst legal local waveform. In a full system transient including all source/path/DC/transient components, compare its absolute minimum directly against the approved minimum plus any separately justified unresolved uncertainty. Do not add the DC report again. Do not add "aging" twice if voltage and library limits already account for it.

| Check | Evidence | Criterion ownership |
|---|---|---|
| Correctness of supply network | PG connectivity, all active pin mappings, known source/return and legal supply state | UPF/PD/PG verification owner |
| Static loss | Worst and distribution by rail, node and source reference; voltage/current balance | Local rail/circuit/PD budget, project spec |
| Dynamic low/high voltage | Event traces, boundary model, min/max and duration across valid scenarios, numerical accuracy/coverage | Circuit/IP, package/regulator and product specs |
| Timing | Approved voltage-aware STA or equivalent bound, clock/data correlations, setup/hold and relevant check reports | Timing/signoff owner, qualified libraries |
| EM current reliability | Segment/via or cell PG-pin average/directional, RMS and peak current as specified; geometry, local temperature and lifetime/activity | Foundry-qualified EM deck and IP rules by metal/cell |
| Thermal / voltage-current feedback | Local heat incl. PDN losses, thermal boundary/cooling and temperature iteration or qualified envelope | Thermal and product teams |
| Functional power states and recovery | Wake/sleep/DVFS sequence, ramp/rush, power-good/reset and isolation, victim domains | Architecture/firmware, low-power verification, IP owners |
| Test mode | Shift/pattern activity, launch/capture trace, tester assumptions, voltage and EM/thermal tradeoffs | DFT/test and signoff method |
| Exhaustiveness and uncertainty | Scenario matrix with coverage gaps, corner validity, H/W–firmware restrictions and reviewed waivers | Signoff lead and responsible domain owners |

EM uses conductor-specific/current-density and time/temperature rules; RMS current captures resistive heating, average/directional current relates to net transport under appropriate models, and peak limits can address short stress or current capacity, but the exact rules and recovery/duty treatment come from the foundry/IP deck. For example, in a resistor with current $I_p$ for a fraction $d$ of a period and zero otherwise, $I_{\rm avg}=dI_p$, $I_{\rm rms}=\sqrt{d}I_p$; identical average currents can have different RMS heating. Feed both appropriate quantities to reliability specialists. The electrothermal analysis should include $I^2R$ heating and active/load temperature; comparing wire current to a single mA-per-µm value from a different process is not signoff. See [Chapter 06](06_Power_Analysis_and_Signoff.md) and [Signal Integrity and Reliability](../05_Backend_Physical_Design/02_Signal_Integrity_Reliability.md) for EM and aging fundamentals.

### 9.2 Multi-corner and multi-mode scenario selection

A credible analysis matrix considers process/library corner, nominal/regulator voltage tolerance and OPP, temperature profiles, PG extraction/RC corner, package and board variation, workload/clock/activity, power-state combinations/transitions, and DFT modes. Do not simply select "FF" for all current, "SS" for all timing, "hot" for all delay and assume this spans every worst case. A fast device/short slew can increase peak concurrency and current; resistive drop depends on PG resistance and current simultaneously. Near threshold and modern technologies can exhibit nontrivial delay-temperature dependence. Use named qualified views and physics, then show the worst *actual criterion* for each. Product constraints must establish which combinations can physically coexist. A legal but untested scenario is a coverage gap; an impossible scenario is not evidence of a product failure. Record why a combination was excluded, and enforce mode restrictions in firmware/hardware and verification where they are relied on.

For dynamic analysis, combine curated representative workloads and timing-/location-aware stress exploration. Record whether input patterns are measured, derived/reconstructed, vectorless or intentionally overconstrained. Statistical sampling or ML (machine learning) hotspot predictors may prioritize runs, but evaluate false negatives, holdout transfer to new designs and workload families, and retain a qualified physics solver for release evidence. A prediction error averaged across all nodes can hide the one high-risk node. The [OpeNPDN paper by Chhabria and Sapatnekar](https://doi.org/10.1109/TCAD.2021.3132554) studies automated grid synthesis; learning a grid template policy is not the same task as voltage signoff. The [ICCAD 2023 contest problem on static IR estimation](https://doi.org/10.1109/ICCAD57390.2023.10323767) likewise illustrates the distinct research objective of estimating maps from design features; check the reference solver, labels and held-out layout diversity before using such models.

### 9.3 Validate and close a real change

Run pair A/B with a frozen baseline revision, ECO revision, workload identity and duration/retirement marker, PVT/OPP, source model, activity/coverage methodology and extraction settings. If an ECO changes execution time, provide at least two comparisons: current/voltage at matched relevant operations or periods, and energy/performance over the same work. A single averaged power number may improve because execution slowed; a single hotspot may disappear because the vulnerable workload was omitted. Compare worst over all required modes, both supply and return, actual timing, all EM and thermal limits, DRC/LVS and power-aware equivalence as applicable. Preserve the exact outputs and manifest for reviewers. Report residual risk and explicit owner/conditions of any waived item, not a numerical threshold silently overwritten.

---

## 10. Hands-on static IR lab using OpenROAD PSM

The [OpenROAD PSM (power-grid static analysis) documentation](https://openroad.readthedocs.io/en/latest/main/openroad/psm/README.html) describes the PDNSim-based DC solver, connectivity check, per-instance voltage export, segment-current output and SPICE export. This is enough to reconstruct the first stages of the workflow without a commercial license. It is explicitly a **static** analyzer; the example does not establish dynamic, qualified EM signoff, or full chip/package timing. Use the scalar RLC lab from §4 separately to learn transient behavior.

### 10.1 Preparation

Use a small placed design such as the gcd demonstration in the [OpenROAD-flow-scripts tutorial](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/master/docs/tutorials/FlowTutorial.md) or a CPU/accelerator RTL block already run through the flow. The precise installed version, PDK, names and artifact directory depend on your checkout; record git commits and OpenROAD version in the run manifest. Begin with a valid implementation database in which PDN generation has succeeded, with technology data, placed instances and PG connectivity, plus the loaded timing/power libraries appropriate to its OPP and analysis corner. Confirm that clocks/constraints and activity or current/power overrides are valid. If not, the computed default power is only a setup test.

Check available commands with local help. The current documented PSM interface (not executed here) supports the following Tcl shape. Run inside OpenROAD after loading the placed/power-grid database and the flow's exact Liberty/constraints and power assumptions. Replace rail names, nominal voltage and source paths with actual design values. The "FULL" source mode is intentionally optimistic, making all modeled top layer nodes sources; it is a diagnostic comparison only. For meaningful final static analysis use actual supply/ground source locations and source impedance within the available model, not just FULL. Review source-file coordinates and units per installed version's `VSRC Description` documentation.

```tcl
# Example schematic flow: database and power/clock setup precede this script.
file mkdir reports
set vdd VDD
set vss VSS
set vnom 0.80 ;# use the actual characterized nominal supply

# Connectivity before solving.
check_power_grid -net $vdd -error_file reports/vdd_conn.log
check_power_grid -net $vss -error_file reports/vss_conn.log

set_pdnsim_net_voltage -net $vdd -voltage $vnom
set_pdnsim_net_voltage -net $vss -voltage 0.0

# Diagnostic upper-bound on source placement quality (not a signoff source map).
analyze_power_grid -net $vdd -source_type FULL \
    -voltage_file reports/vdd_full.csv -enable_em \
    -em_outfile reports/vdd_full_segments.csv
analyze_power_grid -net $vss -source_type FULL \
    -voltage_file reports/vss_full.csv -enable_em \
    -em_outfile reports/vss_full_segments.csv

# Coordinate files must describe real source locations and voltages
# in the simulator's documented VSRC format, separately by rail.
set vdd_src inputs/vdd.loc
set vss_src inputs/vss.loc
# Omit -allow_reuse for changed sources or changed power; inspect result validity.
analyze_power_grid -net $vdd -vsrc $vdd_src -source_type BUMPS \
    -voltage_file reports/vdd_bumps.csv -enable_em \
    -em_outfile reports/vdd_bumps_segments.csv
analyze_power_grid -net $vss -vsrc $vss_src -source_type BUMPS \
    -voltage_file reports/vss_bumps.csv -enable_em \
    -em_outfile reports/vss_bumps_segments.csv

# Optional resistive circuit export; use actual matching source setup.
write_pg_spice -net $vdd -vsrc $vdd_src -source_type BUMPS reports/vdd.sp
write_pg_spice -net $vss -vsrc $vss_src -source_type BUMPS reports/vss.sp
```

The tool can model a source external resistance through `set_pdnsim_source_settings` per documented configuration; an effective scalar is not a multiport regulator/package model, and its boundary must be consistent with the chosen voltage definition. If the platform uses different ports, multiple supplies or power-gated rail shapes, adapt the method; do not connect every rail just because two names are similar. If per-instance voltages are emitted for both VDD and VSS, join them by instance/actual supply pin mapping and subtract to get local effective supply where both reports use a common voltage reference. Check output column semantics/units and log the join mismatch, especially for macro/multi-rail instances. Do not assume CSV headers or native instance power formats across versions.

### 10.2 Three experiments that change one variable

Run these on the same database and static corner; save separate directories.

**A. Source condition.** Compare FULL against physically plausible actual bump locations. Use the same active current map and library/clock configuration. Predict that ideal sources typically reduce loss: compare worst voltage locations, median and distribution, source/segment currents, and any changed bottleneck. It isolates sensitivity to source distribution, not total package inductance.

**B. Spatial concentration.** Use a deterministic set of placed instances in one small region and another set on the opposite side. Reload the untouched baseline database for each comparison rather than accumulating overrides. Using documented `set_pdnsim_inst_power -inst <name> -power <value>` to override computed power, redistribute the same total modeled power across the regions (keep baseline for everyone else; explicitly set changed instances and preserve unchanged totals). The documented OpenROAD instance-power override is in watts; verify this in the installed version and keep the supply assumptions fixed. Verify total drawn currents per rail, particularly for multi-rail macros, independently. Run and record the change in hotspot and cross-region voltage. This is a synthetic counterexample to uniform average-current assumptions, not a measured activity. For actual activity, replace the synthetic overrides with approved VCD/SAIF/timing-power inputs appropriate to the stage and report coverage.

**C. Physical conductance.** Make a copy of the implementation database, regenerate or modify the legal grid to add a feed/strap/via where branching resistance is implicated; keep source/current assumptions constant for the exploratory comparison. Recheck grid connectivity and solve. Report segment currents, min/percentile per-instance supply and ground maps, changed local resistance and timing/resource costs. For a production comparison, re-extract signal/PG parasitics and re-evaluate power after the geometry/mapping changes.

PSM also exposes decap insertion in regions with high computed IR; again the underlying static solve will not show capacitive transient improvement from ideal capacitance. To study dynamic changes, a validated RLC/network model and time-dependent stimuli are separate requirements. SPICE export from a static grid supplies a resistive topology, not an automatic production transient-capable package+die model. Add explicitly modeled components for a small educational test and validate boundary conditions. Do not claim dynamic signoff from that extension.

### 10.3 Lab deliverables and exit checks

- Reproducible versioned input database and run manifest; source map, per-instance power/current map assumptions, mode and clock note.
- Connectivity and load balance explanation; if a tool cannot supply some quantity, document the missing check.
- VDD and VSS voltage exports, combined location-specific effective voltage where possible, segment-current reports and a focused overlay on layout.
- Three controlled comparisons above, with identical or explicitly accounted workload/power boundaries. Show at least one case with same total average current but different spatial hotspot, and reproduce the Python same-average/different-timing experiment.
- Report why changes helped, which assumption made the experiment possible, and what additional extraction/device/package/current/timing evidence would be needed to claim production signoff. Where a physical-design project does not expose package source files or licensed rule decks, stop at the explicitly scoped educational results.

---

## 11. Silicon correlation and research boundaries

Pre-silicon dynamic voltage maps represent predictions within a chosen model and scenario. After tapeout, analog probes at board locations, package telemetry, digital droop monitors, ring oscillators, on-die current/voltage proxies and timing fault sensors expose different observables. A board oscilloscope at a regulator terminal has different spatial location and bandwidth from a cell supply. An on-die ring oscillator can respond to both voltage and temperature/process changes, and needs calibration. A sampled sensor can miss a short pulse; no observed droop is not proof the local voltage never crossed threshold. Pre-silicon and silicon comparison requires aligned reference points, measurement bandwidth, sensor location and calibration, OPP, temperature, completed work, clocks, phase and initial conditions. Include board/package configuration and actual firmware versions.

When measurements disagree, separate:
1. workload/concurrency and counter/ROI mismatch;
2. current reconstruction or library/IP model error (including variation and clock/pulse timing);
3. source/load line and package/board model error or wrong reference point;
4. extraction/resistance/temp variation or missing PG details;
5. sensor/time sampling/trigger/calibration error;
6. timing failure not actually due to droop, such as separate SI (signal integrity), clock, memory or logic issues.

A controlled correlation series changes one factor: same workload while varying legal source OPP, clock grouping, wake schedule, temperature condition or enabled region; use electrical limits and qualified platform procedures. Compare shape, peak location/time, observed correctness/throughput and voltage/power energy where instrumentation supports them. Hold out modes to validate updated parameters; do not fit arbitrary model coefficients to one waveform and then announce full-chip accuracy.

Droop-adaptive clocks illustrate how hardware policy can alter cause and response. A purely synchronous fixed clock needs a supply guard margin or some protection if legal load events reduce delay slack. A local adaptive clock can stretch/retime its period around local droop, but response latency and detection threshold matter, and coupling via clock domain crossings, shared resources and restoration can impose throughput and verification costs. The 2019 [fine-grained GALS (globally asynchronous, locally synchronous) SoC paper from NVIDIA researchers](https://research.nvidia.com/publication/2019-05_fine-grained-gals-soc-pausible-adaptive-clocking-16-nm-finfet) demonstrates such a silicon mechanism. Its experimental results under applied supply-noise conditions are not a guarantee of universally improved workload power, and the method does not eliminate the PDN, IP voltage envelope or EM checks. An architectural counter model might predict reduced average watts; to claim local adaptive-clock margin recovery, reproduce the relevant supply-noise waveform and validate timing/correctness and performance in that scenario.

Potential research directions are accelerated but trustworthy voltage map prediction, physically aware power estimation from early RTL/counters, hierarchical macro model error bounds, spatially/time-varying electrothermal coupling, workload-aware stress window selection, and distributed sensing/adaptive clocks. For all, comparison against a qualified higher-fidelity baseline and held-out workloads or physical revisions is indispensable. A fast predictor is useful if its errors do not erase the budget and if hotspot/violation recall is known, not just mean absolute error. Separate modeled results, tool-derived signoff analysis and measured silicon.

---

## 12. The power/PI engineer's actual work products

A real chip program is an iteration loop. Early on, the power engineer and architecture team build pessimism-aware block/rail budgets and workloads. As RTL and placement mature, they return to the data with progressively accurate physical maps and activity. Near tapeout, reviews focus on *which stage of the evidence chain failed*: grid connectivity, charge estimation, source impedance, transient voltage, timing, functionality or reliability.

| Review artifact | Minimum content |
|---|---|
| Rail budget and preliminary floorplan review | Per-mode/OPP average/peak current boundary, spatial demand estimate, source/return definition, PG capacity estimates, source voltage and budget ledger |
| Static IR dashboard | All rail connectivity and pin mapping, current totals, resistance model, per-instance/macro local effective supply, location of worst drop, branch-current traces, criteria by scenario |
| Dynamic voltage analysis | Waveform provenance and coverage, candidate window and prehistory/initial state, load-current pulses and mapping, package/board/VRM boundaries, timestep/reduction validation, min/max/duration and timestamps |
| Hotspot ticket | Exact revision/mode/location, current and voltage trace, offending branch or shared impedance, victim timing/IP operation, quantitative hypothesis, responsible owner, ECO verification plan |
| Signoff matrix | PVT/OPP, workloads and test modes, legal power states, worst voltage and timing/functional impacts, current/EM/temperature limits, criteria/waivers, model version and solver evidence |
| ECO or architecture rollback sheet | Same-scenario before/after metrics, performance and power boundary, DRC/LVS/timing/EM/IR/functional regression, new worst hotspot and unresolved risks |
| Silicon-correlation report | Measured boundary and bandwidth, calibration, workload equivalence, predicted vs observed operating envelope, mismatch diagnosis and documented calibration changes |

Day-to-day examples: diagnose a voltage violation near a switching SRAM; review rail-level current for an OPP transition; compare an activity-driven gate-level current map against an RTL estimator; advise PD on a via bottleneck; help firmware adjust a wake sequence without violating latency or handshake requirements; check that a package model covers the intended bump and return ports; hand voltage-aware timing data to the STA owner; validate post-layout ECO regression; reconcile rail power/droop telemetry and characterize the model's residual errors for the next design. Roles may be specialized across teams, but a chip power engineer needs to understand these handoffs and distinguish what is proved at each.

## How the static rail solver builds its matrix

Each resistor of conductance g adds g to both endpoint diagonals and −g to both off-diagonals. Move known supply voltages to the right-hand side. Solve the sparse current-balance equations for unknown node voltages. A floating island lacks a voltage reference.

**Try it.** Connect a node through two 0.1 Ω paths to 1 V and draw 0.2 A. The equation is 20V = 20 − 0.2, so V = 0.99 V. Each branch supplies 0.1 A. Remove one path and the drop doubles. Compare source assumptions with [OpenROAD IR analysis](https://openroad.readthedocs.io/en/latest/main/openroad/psm/README.html).

## Worked problems and interview checks

1. **Rail drop versus effective voltage.** A cell has VDD 0.742 V, VSS 0.021 V and nominal VDD 0.800 V. What drop is relevant for a local differential supply check? **Answer:** $V_{\rm eff}=0.721$ V, so total loss vs nominal is 79 mV, not $0.8-0.742=58$ mV. Whether it fails depends on the IP/timing limit and duration. Explain why two reports using different VSS references cannot simply be combined.

2. **Why the source condition matters.** A static solver models 40 A drawn uniformly from a region with an effective 0.4 mΩ on-die path, while the real bump voltage relative to board source is 12 mV lower from upstream loss. **Answer:** under this simplified fixed-current boundary model on-die loss 16 mV; total source-to-region loss 28 mV. If the reported 0.4 mΩ already contains package resistance or relevant source model, adding 12 mV again is wrong. Obtain boundary definitions.

3. **DC current versus dynamic timing.** Two 0.2 A domains each run 2 ns in every 20 ns, baseline 0.1 A. **Answer:** average current $0.1+2(0.2)(2/20)=0.14$ A. Simultaneous peak 0.5 A, separated peak 0.3 A. Neither peak alone determines droop: feed current, decap, phase, package impedance and position matter. Reproduce §4's experiment with these pulse widths and assess whether staggering still helps.

4. **Decap failure diagnosis.** A proposed change adds ideal 2 nF decap to a fixed-current DC grid. Worst DC voltage is unchanged. **Answer:** expected: ideal capacitor carries no DC load; if leakage is modeled it can slightly worsen DC. Quantify transient deficit and parasitics to determine whether capacitor helps; compare min/max waveform under same legal current.

5. **What does power modeling under IR mean?** A colleague reports 10% lower cell energy from 5% lower local VDD, claims 10% lower package power. **Answer:** even ideal switching energy changes by $1-0.95^2=9.75\%$ only for the same switched capacitance/correct work; short-circuit/leakage/clock/memory/temperature/rate terms differ. Source voltage may not change at all; include PDN loss and converter efficiency. Compare uniform lower voltage with real local drop as in §2.3, validate timing and hold work equal.

6. **Peak versus lifetime.** Same 1 A average, case A constant 1 A and case B pulses of 2 A for half the time. In a fixed 20 mΩ resistor, heating is 20 mW vs 40 mW because RMS currents 1 A and $\sqrt2$ A respectively. Lifetime analysis depends additionally on local temperature, materials/geometry and rule-specific directional/peak limits. Equal average current is not equal EM/thermal stress.

7. **Debug question.** Dynamic drop at a block worsened after a grid ECO despite lower static R. What do you inspect? **Answer:** confirm same workload and source reference; inspect actual PG/ground extraction and new current distribution; compare RLC transfer and modes with current spectrum, decap access, source impedance and timing. Reducing R can reduce DC loss while lowering damping; displaced power/cell/clock activity can create a new hotspot. Confirm causality with a controlled A/B and check all modes.

8. **Voltage aware setup and hold.** A localized droop delays only the capture clock by 25 ps. What happens in the simple check? **Answer:** setup slack grows by 25 ps and hold slack falls by 25 ps, before accounting for uncertainty, $t_{setup}/t_{hold}$, data and common-path changes. A global scalar derate on data delay cannot model this; use approved voltage/clock timing integration.

9. **Coverage.** A long SAIF says two blocks have matching total toggle counts and mean activity. What dynamic claim follows? **Answer:** at most a matched-count/mean input comparison under its stated assumptions; spatial/timing correlation, pulse shapes and phase are missing. A stress scenario based only on uniform vectorless activity may overcount unreachable simultaneous events or miss real bursts.

10. **Design question.** You receive a new macro with an average power table and abstract LEF, no internal PG/voltage-current model. What can you deliver? **Answer:** an early, explicitly scoped average-current estimate and provisional grid/budget feasibility under stated pin distribution. Request port-specific operation currents, qualified PG views, actual rail/pin geometry and allowed local voltage/thermal constraints. A top-level static pass cannot prove hidden internal node voltage or transient margin.

## Essential equations and distinctions

| Relation | Meaning and limitation |
|---|---|
| $V_{\rm eff}=V_{\rm DD}-V_{\rm SS}$ | At matching physical supply pins and reference; critical for both rails |
| $Gv=j+b_s$ | Resistive DC solve with fixed loads and source stamps; KCL sign convention |
| $C\dot v=i_s-i_{\rm load}$ | Local deficit determines ideal capacitor voltage slope |
| $L\dot i_s=V_s-Ri_s-v$ | Feed current through a series RL branch differs from load current |
| $Z(j\omega)=(R+j\omega L)/(1-\omega^2LC+j\omega RC)$ | Specific series-RL/shunt-C linear network, not a universal package model |
| $C\gtrsim\int\Delta i\,dt/\Delta V$ | Idealized transient charge sizing; include ESR/ESL, feed and voltage dependence |
| $P_s-P_{\rm load}=\sum I^2R$ | DC steady-state resistive loss; transient adds change in stored energy |
| $I_{\rm load}\approx P_{\rm char}/V_{\rm char}$ | Fixed-current conversion at characterized voltage; not constant physical current at changed voltage |
| $Z_{\rm target}\sim\Delta V/\Delta I$ | Early impedance budget under stated current bound; multiport transient verification still required |
| $\Delta S_{\rm setup}=\Delta t^C_c-\Delta t^L_c-\Delta(t_{cq,\max}+d_{\max}+t_{setup})-\Delta u$ | Simple clock/data correlation; sign does not generalize without actual timing topology |

## Design check

The shared loss is 12 mV. Add the local branch drop and return rise to obtain the reduction in voltage actually seen by the cell.

## References and further reading

- [OpenROAD PSM IR Drop Analysis](https://openroad.readthedocs.io/en/latest/main/openroad/psm/README.html): documented static solver commands and evidence boundaries.
- [OpenROAD-flow-scripts tutorial](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/master/docs/tutorials/FlowTutorial.md): example placed design, grid generation and static IR tutorial.
- [ngspice documentation and User's Manual](https://ngspice.sourceforge.io/docs.html): DC operating point, transient integration, PULSE sources and measurement syntax.
- [IBIS Open Forum Touchstone v2.1 file format specification](https://ibis.org/touchstone_ver2.1/touchstone_ver2_1.pdf), January 2024: port/network parameter format and reference impedance conventions.
- [Synopsys PrimePower](https://www.synopsys.com/implementation-and-signoff/signoff/primepower.html): gate/RTL activity-based power, timing/glitch methods and power-to-IR interface capabilities.
- [Cadence Voltus IC Power Integrity Solution](https://www.cadence.com/en_US/home/tools/digital-design-and-signoff/silicon-signoff/voltus-ic-power-integrity-solution.html) and [Voltus-XFi](https://www.cadence.com/en_US/home/resources/datasheets/voltus-xfi-custom-power-integrity-solution-ds.html): digital/full-chip and transistor-level/PG view analysis boundaries.
- [Ansys RedHawk-SC Getting Started](https://learninghub.ansys.com/c/ansys-redhawk-sc-getting-started/298) and [RedHawk-SC voltage timing flow with PrimeTime](https://learninghub.ansys.com/c/ansys-redhawk-sc-voltage-timing-flow-with-synopsys-primetime/578): vendor training on dynamic voltage drop, EM and timing handoff.
- [Cadence Tempus Power Integrity announcement](https://www.cadence.com/en_US/home/company/newsroom/press-releases/pr/2019/cadence-announces-tempus-power-integrity-solution-for-signoff-ti.html): voltage/timing coupling as a signoff task.
- Vidya A. Chhabria and Sachin S. Sapatnekar, [OpeNPDN: A Neural-Network-Based Framework for Power Delivery Network Synthesis](https://doi.org/10.1109/TCAD.2021.3132554), IEEE TCAD, 2022: grid synthesis, static solver-based evaluation and research methodology.
- [A Fine-Grained GALS SoC with Pausible Adaptive Clocking in 16 nm FinFET](https://research.nvidia.com/publication/2019-05_fine-grained-gals-soc-pausible-adaptive-clocking-16-nm-finfet), ASYNC 2019: concrete silicon exploration of local adaptive clocks and supply noise.

Commercial and open-source tool capabilities/documentation were checked during chapter preparation; the commands remain version-sensitive. Numerical examples are explicitly synthetic and analytically calculated or exercised through the stated simple numerical update, not measurements on an industrial chip.

## Cross-references

- [06 · Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md): high-level budget, peak versus average, EM/thermal/DFT; return here for the detailed electrical flow.
- [02 · Block Activity and Power](02_Block_Activity_and_Power.md): workload traces, glitch, activity estimation, annotation and proxy models.
- [07 · Power Gating, Retention, and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) and [08 · Runtime Power Management and Adaptive Voltage Frequency](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md): switch/virtual-rail startup, power-state sequencing and sensing/actuation.
- [Floorplanning and Power Planning](../05_Backend_Physical_Design/03_Floorplanning_and_Power_Planning.md) and [Routing and Parasitic Extraction](../05_Backend_Physical_Design/06_Routing_and_Parasitic_Extraction.md): placement, grid design and electrical extraction geometry.
- [16 · EM, Electrothermal and Reliability Signoff](16_EM_Electrothermal_and_Reliability_Signoff.md): qualified EM, thermal coupling and mission profile.
- [Signal Integrity and Reliability](../05_Backend_Physical_Design/02_Signal_Integrity_Reliability.md) and [STA](../06_Signoff/01_STA.md): voltage impact on timing and reliability boundaries.
- [Power track index](00_Index.md).
