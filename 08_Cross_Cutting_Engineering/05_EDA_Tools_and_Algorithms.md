# EDA tools and algorithms from RTL to routed silicon

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Engineering practice](00_Index.md) · [Glossary](../reference/Glossary.md)

**Why can a synthesis tool choose the fastest circuit it sees and still deliver a path that fails after routing?**

A peripheral captures an interrupt request in a register. Either of two events can raise the request, but a late enable can mask both. Synthesis sees a choice of gates. Placement sees the distance from those gates to the register. The router may find a memory macro between them. Each stage learns something that changes which implementation is best.

Electronic design automation (EDA) tools represent the same chip in several ways. The engineering skill is knowing which representation can answer a given question. The running example below extends the [interrupt circuit](../04_Synthesis/01_Synthesis_and_Optimization.md#41-a-hand-calculation) with illustrative placement and timing data. The Ibex and TPU examples describe separate, published implementations.

## 1. What the tools exchange

```mermaid
flowchart TD
    A["RTL and constraints"] --> B["Synthesis<br/>Choose connected cells"]
    B --> C["Placement<br/>Assign sites"]
    C --> D["Clock tree and routing<br/>Connect pins"]
    D --> E["Extraction and timing<br/>Check actual wire geometry"]
    E -->|Failing path| F["Repair a gate, net or location"]
    F --> C
```

The return arrow is the cost of a repair. A larger gate needs a legal site and presents a different input load. A timing improvement predicted on the old placement must survive the new placement and routing.

| Input | Information the algorithm needs |
|---|---|
| RTL and synthesis constraints | Intended behavior, clock relationships, external timing and exceptions |
| Liberty timing library | Which cell functions exist and how delay changes with input slew, output load and operating conditions |
| LEF physical abstracts and the floorplan | Cell dimensions, accessible pin shapes, blockages, routing layers and available sites |
| Placed or routed design database | Actual instance positions, connectivity and wire shapes as the design evolves |
| Extracted parasitics, often exchanged as SPEF | Wire resistances and capacitances used to recompute delay and slew |

A design team may use several commercial products or an integrated implementation system. The named algorithms below come from public papers and open implementations. A tool’s report can establish what it changed without disclosing its internal search strategy.

## 2. Synthesis turns behavior into choices

### Identify state before optimizing logic

Suppose the three inputs have already been synchronized to the capture clock. The peripheral samples the request on every rising edge.

```systemverilog
always_ff @(posedge clk)
  irq_q <= (enable_q & event_b) | (enable_q & event_c);
```

The [Yosys process passes](https://yosyshq.readthedocs.io/projects/yosys/en/latest/using_yosys/synthesis/proc.html) lower procedural decisions into hardware. Here, `irq_q` needs a flip-flop. Its input is combinational. If the enable is low, the next value is zero. Moving the enable into an `if` with no `else` would hold a previous interrupt instead. No area saving justifies that change in behavior.

### Rewrite a small part of the graph

Let $a$ be the enable and $b,c$ the events. An AND-inverter graph (AIG) represents logic with two-input AND nodes and optional inversion on edges. An OR can be written as an inverted AND of inverted inputs. This small vocabulary lets the optimizer recognize repeated operations even when the RTL looks different.

A **cut** is a set of signals that intercepts every input path into a chosen output. At the cut $\{a,b,c\}$, the rewriter can evaluate all eight input combinations and compare equivalent implementations.

```mermaid
flowchart TD
    subgraph E["Expanded"]
      direction TB
      AB["a AND b"] --> O["OR"]
      AC["a AND c"] --> O
    end
    subgraph F["Factored"]
      direction TB
      BC["b OR c"] --> G["AND with a"]
    end
```

The enable passes through two gates in the expanded form and one in the factored form. Factoring helps when the enable arrives late. The change also appears to remove a gate. But if a diagnostic output still needs $ab$, its AND gate stays. Only two old gates disappear and two new gates enter.

That accounting is the point of [DAG-aware rewriting](https://people.eecs.berkeley.edu/~alanmi/publications/2006/dac06_rwr.pdf). A directed acyclic graph can share a node across outputs. Rewriting one output saves only the logic that actually becomes unused. In a [Yosys and ABC flow](https://yosyshq.readthedocs.io/projects/yosys/en/latest/cmd/index_passes_techmap.html), the enabled passes and target library determine which alternatives reach mapping.

### Map a function onto real cell types

The mapper asks which cells can implement each cut, including legal pin permutations. For a candidate match, add each input’s arrival time to its own pin delay. The latest sum determines when the output can settle.

For this comparison, assume no other output uses either product term. Inputs $a,b,c$ arrive at 80, 10 and 20 ps. The teaching library assigns the OR a delay of 40 ps and an area of 1.2 units. The AND takes 30 ps and occupies 1.0 unit. The compound OA21 implements the OR and AND together in 1.8 units. Its delay is 45 ps from the enable pin and 55 ps from either event pin.

| Candidate | Latest arrival | Relative area | Margin to 120 ps |
|---|---:|---:|---:|
| Two ANDs followed by an OR | 150 ps | 3.2 | −30 ps |
| OR followed by an AND | 110 ps | 2.2 | +10 ps |
| One OA21 | 125 ps | 1.8 | −5 ps |

For the factored pair, the OR finishes at 60 ps. The AND waits for the enable at 80 ps and finishes at 110 ps. In the compound cell, the enable alone takes 45 ps to reach the output. The area winner misses the deadline.

On a tree with fixed delays, **dynamic programming** builds a solution from the leaves upward. It retains candidates that trade earlier arrival against smaller area and discards a candidate if another is at least as good on both measures and better on one. At 130 ps, the OA21 becomes eligible again. Shared logic, changing loads and wire delays make the real problem harder, so practical mappers limit the alternatives and refine the result.

A combinational equivalence checker can XOR corresponding outputs and ask a Boolean satisfiability solver whether any legal input makes them differ. A counterexample identifies a functional problem. An equivalence result leaves the timing question open.

## 3. Placement gives wires a cost

### Large blocks constrain small cells

A memory macro occupies a fixed shape. Turning its pin side toward the interrupt controller can shorten a bus, yet crowd the same narrow channel used by the enable net. Macro placement changes which routes will be possible later.

**A production example.** [Google describes using AlphaChip on TPU floorplans](https://deepmind.google/blog/how-alphachip-transformed-computer-chip-design/). A learned policy places components sequentially and receives a score for the resulting layout. The policy can reuse experience from previous blocks. To judge a particular floorplan, the implementation team still needs the downstream evidence, including pin access, routing congestion and timing after extraction.

### Move thousands of cells at once

A placer represents a multi-pin net as one connection among several instances. A quick length estimate is the width plus height of the box enclosing its pins, called **half-perimeter wirelength**. If all connected cells could occupy the same spot, the length objective would be excellent and the layout impossible.

An analytical placer balances two costs.

$$
F(x,y)=\sum_n w_n\,\widetilde{L}_n(x,y)+\lambda D(x,y)
$$

Here $x,y$ are cell coordinates, $\widetilde{L}_n$ is a smooth wirelength estimate, $w_n$ weights net $n$, and $D$ penalizes crowding. The weight $\lambda$ balances spreading against wirelength.

[OpenROAD global placement](https://openroad.readthedocs.io/en/latest/main/openroad/gpl/README.html) uses an electrostatic density model. Dense regions repel cells. Wirelength gradients pull connected pins together. Nesterov’s method carries momentum from earlier moves and evaluates the gradient at a look-ahead position. A timing-driven pass can increase the weight of low-slack nets. A congestion-driven pass can reserve more space in overloaded regions.

For the interrupt path, pulling the final AND toward the capture register shortens the output net but may lengthen the late enable. The useful comparison is the delay of the **whole path**. [Legalization](https://openroad.readthedocs.io/en/latest/main/openroad/dpl/README.html) moves cells to allowed row sites without overlap. A crowded row can undo a promising continuous move.

## 4. Clock trees change the deadline

Clock-tree synthesis (CTS) groups clock sinks, connects the groups with branches and chooses buffers to drive the wire and pin loads. Grouping nearby sinks reduces local wiring. Overloading a leaf buffer slows its transitions and changes arrival time at every sink it serves. [TritonCTS in OpenROAD](https://openroad.readthedocs.io/en/latest/main/openroad/cts/README.html) characterizes candidate buffers and wire segments during tree construction.

Let $s$ be capture-clock arrival minus launch-clock arrival. For a single-cycle path with the same active edge and all data delays measured from the launch edge, a simplified setup deadline and hold boundary are

$$
R_{\mathrm{setup}} = T + s - t_{\mathrm{setup}} - U_{\mathrm{setup}}
$$

$$
R_{\mathrm{hold}} = s + t_{\mathrm{hold}} + U_{\mathrm{hold}}.
$$

$T$ is the period and $U$ represents uncertainty for each check. Moving the capture clock 6 ps later gives the data 6 ps more time for setup. It also requires old data to remain stable 6 ps longer for hold. Real reports use the appropriate early and late clocks for each analysis view.

## 5. Routing turns distance into a capacity problem

**Global routing** divides the chip into regions. Edges represent usable routing capacity between adjacent regions on each layer. A multi-pin net can share wire through branch points called Steiner points. The router chooses a connection pattern and paths that trade length, vias and scarce capacity.

Consider two nets competing for one remaining track. The first uses the direct edge. During a trial route the second can temporarily overfill it.

```mermaid
flowchart LR
    S((S)) -->|3 plus penalty| T((T))
    S -->|2| X((X))
    X -->|3| T
```

A least-cost search compares a direct cost of $3+p$ with a detour cost of 5. At $p=2$ they tie. At $p=4$ the detour wins. A negotiated-congestion router raises the cost of persistently overloaded edges, removes selected routes and searches again. Keeping a congestion history discourages nets from swapping the same conflict back and forth.

For fixed nonnegative costs, Dijkstra’s algorithm expands the cheapest known path first. A* adds a lower bound on the remaining cost to guide the search toward the target. An optimal path for one net at current prices need not produce the best set of paths for all nets.

**Detailed routing** chooses actual pin access points, tracks, layers and vias. A global corridor may have free capacity while every legal approach to one pin is blocked. [OpenROAD’s global router](https://openroad.readthedocs.io/en/latest/main/openroad/grt/README.html) is based on FastRoute. Its [TritonRoute detailed router](https://openroad.readthedocs.io/en/latest/main/openroad/drt/README.html) includes pin access analysis, track assignment and local search and repair. A congested channel suggests moving demand. An inaccessible pin may call for changing the placement or orientation of just one cell.

## 6. Extraction and timing decide whether the repair worked

[OpenRCX](https://openroad.readthedocs.io/en/latest/main/openroad/rcx/README.html) estimates resistance, ground capacitance and coupling capacitance from routed geometry and neighboring wires. A long detour can slow the signal twice. The wire adds delay, and the larger load slows the gate driving it.

[Static timing analysis](https://openroad.readthedocs.io/en/latest/main/openroad/sta/README.html) propagates arrivals forward through a timing graph and required times backward from endpoints. In a simple setup view, a merge keeps the latest arrival and a branch inherits the tightest downstream deadline. Hold analysis follows the earliest arrivals. The timing engine can update affected regions after a local change.

Return to the interrupt. Assume a latest permitted arrival of 120 ps and an earliest permitted arrival of 26 ps in their respective views. The table uses complete path arrivals, including the modeled load at each stage. All values are illustrative and in picoseconds.

| Implementation | Latest | Setup slack | Earliest | Hold slack |
|---|---:|---:|---:|---:|
| Factored logic, estimated wires | 110 | +10 | 31 | +5 |
| Routed around the memory | 128 | −8 | 33 | +7 |
| Stronger driver, same corridor | 116 | +4 | 24 | −2 |
| Repositioned gate, original drive | 118 | +2 | 30 | +4 |

Setup slack is the deadline minus the latest arrival. Hold slack is the earliest arrival minus the hold boundary. The stronger driver fixes setup but makes the short path too fast. The placement change clears both checks in the two views shown. Other endpoints, modes and corners still need review.

An incremental optimizer ranks candidate changes such as resizing a driver, buffering a branch or cloning a high-fanout gate. It updates parasitics and timing to check where the change costs slack. A setup repair can expose a hold failure, as the stronger driver did here. [OpenROAD’s resizer](https://openroad.readthedocs.io/en/latest/main/openroad/rsz/README.html) repairs setup before hold and normally protects setup during hold repair.

## 7. Reading a published implementation report

The [OpenROAD flow tutorial](https://openroad-flow-scripts.readthedocs.io/en/latest/tutorials/FlowTutorial.html#timing) shows a final timing report for the Ibex RISC-V core on SKY130 HD. The displayed worst negative slack (WNS) is −0.99 and total negative slack (TNS) is −1.29 in the report’s time units.

WNS describes the deepest violation. TNS sums negative endpoint slacks within the report scope. Even if the worst endpoint alone were brought to zero, the remaining deficit would be about 0.30 in those units, assuming no other endpoint changed. The totals cannot tell us which net to resize.

The next useful evidence is a list of failing endpoints with their launch and capture clocks. If paths share a late driver, one repair can help several endpoints. If they first become late after routing and cross the same congested corridor, compare placement and extracted net delays before changing the RTL. If the unexpected delay is in the clock relationship, check the constraints and propagated clocks first.

## Design check

**Why did the fastest mapped circuit miss timing after routing?**

The mapper ranked three covers using assumed pin delays and loads. The routed path acquired 18 ps of additional total delay, consuming its 10 ps margin. The first repair fixed the late path and broke the early one. The second satisfied both illustrated bounds. The implementation decision depends on the updated timing graph and legal geometry.

For more detail, see [mapping and sharing](../04_Synthesis/01_Synthesis_and_Optimization.md), [placement](../05_Backend_Physical_Design/04_Placement_Legalization_and_Optimization.md), [clock trees](../05_Backend_Physical_Design/05_Clock_Tree_Synthesis.md), [routing and extraction](../05_Backend_Physical_Design/06_Routing_and_Parasitic_Extraction.md) and [timing analysis](../06_Signoff/01_STA.md).

← [Reusable block integration and register generation](04_IP_Reuse_Integration_and_Register_Automation.md) · [All chapters](../reference/Contents.md) · [Interview questions](../interview_prep/00_Index.md) →
