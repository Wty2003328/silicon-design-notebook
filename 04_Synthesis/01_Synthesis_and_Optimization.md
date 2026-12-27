# Logic synthesis — from RTL to a mapped circuit

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Synthesis](00_Index.md) · [Glossary](../reference/Glossary.md)

**Why can two equivalent Boolean expressions map to different cell counts?**

Start with [gates and multiplexers](../00_Fundamentals/02_Logic_Building_Blocks.md) and [synthesizable RTL](../03_Frontend_RTL_and_Verification/01_RTL_Design_Methodology.md). You need Boolean algebra and an understanding of what a register samples.

## 0. One function, two circuits

A peripheral raises an interrupt when it is enabled and either of two events occurs. Let $a$ be the enable and $b,c$ the events. In Boolean notation, juxtaposition means AND and $+$ means OR.

$$
y = ab + ac = a(b+c).
$$

![The expanded circuit uses two AND gates followed by OR. Factoring moves the enable to the last gate.](../figures/circuits/factor.png)

Trace $a=1,b=0,c=1$. Both circuits assert the output. Now imagine that the enable arrives late. Count the gates **after the enable** in each drawing. That path loses one gate when we factor, while each event still travels through two. This is a prediction about topology. To predict time we need a delay model.

## 1. What the tool knows at each step

| Representation | Decision | First thing to inspect |
|---|---|---|
| Elaborated RTL | Resolve parameters, widths, signedness and hierarchy | Was a carry bit truncated? |
| Processes and operators | Lower branches to muxes, infer state and memory ports | Was a latch intended? |
| Boolean graph | Rewrite, merge or duplicate logic | Which nodes actually disappeared? |
| Mapped netlist | Bind functions to available cells and pins | Which arcs lie on the tight paths? |
| Estimated or placed network | Size, buffer, replicate or remap | Does the improvement survive wiring and other corners? |

The stages can repeat. Suppose two distant blocks need the same enable condition. One shared gate must drive a long wire to reach both blocks. Giving each block its own copy of the gate can shorten the wires and reduce delay, at the cost of an extra cell. A real run also needs clock and interface [constraints](02_Constraints_SDC.md), a target [cell library](03_Standard_Cell_Libraries_and_Characterization.md) and a policy for area, power and physical limits.

## 2. From RTL to the right problem

Consider this process.

```systemverilog
always_ff @(posedge clk)
    if (en) q <= d;
```

At a rising edge, the next state is $q^+ = en ? d : q$. The feedback describes a hold. A library with an enabled flip-flop can absorb the select. Otherwise a mux can feed a plain flip-flop. A clock-gating transformation needs additional checks for glitch freedom, reset, test mode and enable timing.

Replace the clocked process with a combinational process missing the else branch. Holding the previous output now implies level-sensitive storage, which conflicts with the intended combinational behavior. Resolve the diagnostic **before** comparing area. A smaller implementation of the wrong state machine has no value.

## 3. How the search changes structure

### 3.1 Represent the network

An AND-inverter graph (AIG) uses two-input AND nodes and optional inversion on edges. By De Morgan’s law, $b+c=\overline{\bar b\,\bar c}$. Thus the factored circuit needs an AND for the complemented inputs and an AND for the final result, with inversion marks on edges. A mark is free in this representation. A physical inverter can still cost area and delay.

Structural hashing stores an AND by its ordered pair of input identities and inversion marks. Sort the two inputs first, so $ab$ and $ba$ share a node. This catches identical structure. Recognizing $ab+ac$ and $a(b+c)$ needs a functional rewrite or an algebraic transformation.

### 3.2 Evaluate a local replacement

1. Select an output and a small set of boundary inputs, called a **cut**. Every path into the selected cone passes through a cut input.
2. Compute the truth table in a fixed input order. In binary order from 000 to 111, the example produces `00000111`.
3. Generate alternatives for that table. **Factoring** removes a repeated enable. **Balancing** changes a four-input AND chain of depth three into two pairs and a final AND of depth two.
4. Count removable nodes and newly needed nodes. If another output still uses $ab$, the old AND for $ab$ survives. Replacing the interrupt logic then removes two gates and adds two. The apparent one-gate saving vanishes.
5. Recheck depth, arrivals and fanout. A local move can also expose a later simplification. Practical search limits the number of cuts and candidates it keeps.

For comparison, a two-level sum of products minimizes product terms or literals within that form. An $n$-input parity has $2^{n-1}$ isolated true minterms, yet a tree uses $n-1$ two-input XORs. Two abstract levels also assume adequate fan-in. A library of small gates cannot implement an arbitrarily wide product in one level.

### 3.3 Sharing an operator

`sel ? a+b : c+d` can use two adders followed by a mux, or one adder with a mux on each operand. Match widths, signedness and carry handling first. A late select travels through just the output mux in the first version and through a mux **and the adder** in the second. Compare that path even if the shared version saves area. Sharing across different cycles additionally needs a schedule and control state.

### 3.4 When an input can be ignored

A combination that upstream logic cannot generate is a *satisfiability don’t-care*. A result that cannot affect an observed output is an *observability don’t-care*. For example, a masked data value may be irrelevant when valid is low, but the valid signal itself still matters. State the legal environment and observability explicitly. Check reset, scan and recovery behavior before treating a state as unreachable. A simulation X alone gives no proof.

## 4. Technology mapping as a covering problem

### 4.1 A hand calculation

Suppose a teaching library offers the following cells. All delays assume fixed slew and load. Area is in arbitrary units. The compound gate OA21 implements $(b+c)a$.

| Cell | Area | Pin delay |
|---|---:|---:|
| AND2 | 1.0 | 30 ps |
| OR2 | 1.2 | 40 ps |
| OA21 | 1.8 | 45 ps from a, 55 ps from b or c |

Let $a$ arrive at 80 ps, $b$ at 10 ps and $c$ at 20 ps. The output is due at 120 ps. For each candidate, add the corresponding arc delay to **each input arrival** and keep the latest result.

| Cover | Latest arrival | Area | Setup margin |
|---|---|---:|---:|
| Expanded | max(110, 110) + 40 = 150 ps | 3.2 | −30 ps |
| Factored | max(80, 20 + 40) + 30 = 110 ps | 2.2 | +10 ps |
| OA21 | max(80 + 45, 10 + 55, 20 + 55) = 125 ps | 1.8 | −5 ps |

The factored pair is the only feasible cover. Relax the deadline to 130 ps and OA21 becomes the smallest feasible choice. Keep 120 ps but make all inputs arrive at zero and OA21 wins on both measures. **A smaller gate count alone cannot choose the implementation.**

### 4.2 Why a tree admits a simple solution

Set primary-input area cost to zero. For each possible cell match $m$ rooted at node $v$, add the area of its independent input subtrees. Keep the cheapest match and a pointer to its children.

$$
C(v) = \min_{m\in M(v)} \left(A_m + \sum_{u\in L(m)} C(u)\right).
$$

Here $M(v)$ is the set of matches and $L(m)$ is the set of leaves the match consumes. For **minimum worst-case arrival** with fixed pin delays, replace the sum with

$$
T(v) = \min_{m\in M(v)}\max_{u\in L(m)}(T(u)+d_{m,u}).
$$

With a deadline and an area objective, keep nondominated (arrival, area) pairs. A solution is dominated if another is no worse in either coordinate and better in at least one. In the example, discard the expanded cover but keep both of the others until the deadline is known.

### 4.3 Where the simple model breaks

- **Sharing.** In a directed acyclic graph one node can feed several outputs. Adding independent subtree areas counts it more than once. A mapper can estimate shared cost, select a cover, count actual references and revisit local choices.
- **Matching.** Input negation, input permutation and output negation give NPN classes that narrow the search. Account for missing polarities and pin-specific timing after matching. Swapping two Boolean-equivalent pins can change the arrival.
- **Loading.** A larger downstream cell changes upstream delay. Actual timing needs slew, capacitance, wire resistance and corner-specific tables. The simple recurrence assumes these interactions are fixed.
- **Target.** A lookup table can realize any function of its allowed inputs. A standard cell has a particular function and pin arcs. A depth result for one target need not transfer to the other.

## 5. Mapping and equivalence of an interrupt enable

An interrupt block originally implements $ab+ac$. Factoring the shared enable gives $a(b+c)$. A synthesis review has two independent questions. Did the mapper reduce the gate count, and does the emitted netlist still raise the interrupt for every legal input combination? An XOR of the original and candidate outputs flags any disagreement.

| Observation in the Yosys 0.72 run | What it establishes |
|---|---|
| The XOR of the two RTL outputs cannot be 1 | The functions agree for every binary input |
| Before ABC, two ANDs and one OR | The expanded structure survives the initial generic passes |
| After `abc -g AND,OR`, one AND and one OR | The restricted mapping found a two-gate cover |
| The emitted netlist passes a second mismatch check | The saved result agrees with the factored reference |

The restricted ABC mapping establishes that two gates suffice for this implementation. The run supplied no characterized library, arrival times or wiring. The 110 ps result in §4 depends on the illustrative cell delays and late enable. A timing decision requires the actual library, constraints and load. See the [Yosys mapping interface](https://yosyshq.readthedocs.io/projects/yosys/en/latest/cmd/index_passes_techmap.html) and [Berkeley ABC’s representation and algorithms](https://people.eecs.berkeley.edu/~alanmi/abc/abc.htm).

**Counterexample.** An incorrect edit replaces the event OR with AND, giving $abc$. At $a=1,b=0,c=1$, the original output is 1 and the edited output is 0. The XOR becomes 1, identifying an enabled interrupt that would be lost when only event $c$ occurs.

### 5.1 Sizing and buffering

For an unbranched path with fixed stage count $N$, the logical-effort estimate is $D=\sum_i(g_i h_i+p_i)$ in normalized delay units. The stage effort is $g_i h_i$, where $g_i$ represents gate topology and $h_i=C_{out}/C_{in}$. Their product is fixed at $GH$. The arithmetic–geometric mean inequality gives $D\ge N(GH)^{1/N}+\sum_i p_i$, with equality at equal stage effort.

For three inverter stages driving 64 times the first input capacitance, equal effort suggests sizes 1, 4 and 16, driving 64. Real drive strengths are discrete. Recalculate upstream load, output slew and both timing checks after rounding. A network with branches also needs branching effort.

## 6. Retiming and its limits

Moving registers across logic changes how much work falls between clock edges. In a simplified single-clock graph let $w(u,v)$ count registers on an edge. Integer labels $r(v)$ define the new counts

$$
w_r(u,v)=w(u,v)+r(v)-r(u)\ge 0.
$$

To test a period, require at least one register along any path whose combinational delay exceeds it. The edge counts telescope along each path, so these conditions become inequalities on pairs of labels. A negative cycle in the resulting difference-constraint graph signals infeasibility. Search smaller periods only after finding a feasible one.

Follow a directed path through the circuit back to its starting node. Each retiming label appears once with each sign, so the differences cancel. **Retiming preserves the number of registers on that cycle.** With ten units of delay and two registers, the period is at least five units. An indivisible gate taking seven units makes five impossible. Reset values, enables, scan, clock boundaries and interface latency can restrict movement further. Check sequential equivalence using the correspondence between old and new states. Adding an extra pipeline stage changes the latency contract.

## 7. Interpreting quality of results

First reject invalid comparisons. Match the design, modes, library corners, path exceptions, activity and wire assumptions. Then ask which resource is limiting the design.

| Evidence | Candidate change | Cost to recheck |
|---|---|---|
| Late select dominates | Move the select nearer the output | Duplicated arithmetic and switching |
| High load or slow slew | Resize, buffer or clone the driver | Upstream input load, leakage and minimum delay |
| Positive slack on leaky cells | Try higher threshold options | Slow-corner setup and transition limits |
| Wide idle bank toggles | Infer a legal clock enable or gate | Enable timing, scan bypass and real idle residency |
| Rare path appears impossible | Verify reachability with the design owner | Incorrect exceptions can hide a real failure |

Increasing search effort expands the candidates considered. Log runtime and compare the same path groups. Negative slack after a heuristic search does not prove the target impossible. A clean report covers only the paths and conditions it analyzed.

## 8. Why layout changes the answer

Suppose the factored implementation in §4 gains 18 ps of net delay on its critical path after placement. Its arrival becomes 128 ps and its margin falls to −8 ps. Look at the routed segment and fanout before changing the RTL. If the long wire feeds distant users, two locally placed copies may outperform sharing. If a logic chain dominates, return to the Boolean structure.

Follow the result into [constraints](02_Constraints_SDC.md), [library interpolation](03_Standard_Cell_Libraries_and_Characterization.md), [report triage](04_Synthesis_Flow_and_QoR_Closure.md) and [physical synthesis](05_Physical_Synthesis_and_Design_Planning.md). For implementation examples see [OpenROAD’s gate resizer](https://openroad.readthedocs.io/en/latest/main/openroad/rsz/README.html).

---

## Design check

With the 120 ps deadline in §4, the factored pair meets timing with 10 ps to spare. The smaller OA21 cell misses by 5 ps. At 130 ps the area decision reverses, while the Boolean equivalence requirement stays the same.

## Cross-references

- **Down the stack (what synthesis maps onto):** [CMOS Fundamentals](../00_Fundamentals/01_CMOS_Fundamentals.md) (Vt flavors, drive strength, and the FO4 unit — the knobs of §5 and §7), [Logic Building Blocks](../00_Fundamentals/02_Logic_Building_Blocks.md) (the gates, flops, and latches inferred and mapped), [Adders and Multipliers](../00_Fundamentals/03_Adders_and_Multipliers.md) (the carry-save / Wallace datapath structures that §3.2's resource sharing rearranges).
- **Up / adjacent (what drives and consumes synthesis):** [RTL Design Methodology](../03_Frontend_RTL_and_Verification/01_RTL_Design_Methodology.md) (the RTL contract and coding-for-inference that fixes the care set and enables gating), [Constraints SDC](02_Constraints_SDC.md) (the $T_{\text{spec}}$ / DRV specification synthesis optimizes against), [STA](../06_Signoff/01_STA.md) (the signoff engine that scores the timing synthesis chases), [Physical Design](../05_Backend_Physical_Design/01_Physical_Design.md) (placement, routing, and the wire delay of §8), [Formal Verification](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md) (LEC — combinational for mapping, sequential for retiming), [Power Reduction Techniques](../02_Power_and_Low_Power/04_Power_Reduction_Techniques.md) (clock gating, multi-Vt, and operand isolation as a power methodology).

---

## References

1. De Micheli, G., *Synthesis and Optimization of Digital Circuits*, McGraw-Hill, 1994. Two-level and multi-level optimization, algebraic division, technology mapping.
2. Hachtel, G.D. and Somenzi, F., *Logic Synthesis and Verification Algorithms*, Springer, 1996.
3. Leiserson, C.E. and Saxe, J.B., "Retiming Synchronous Circuitry," *Algorithmica*, 6(1), 1991. The retiming theory of §6.
4. Keutzer, K., "DAGON: Technology Binding and Local Optimization by DAG Matching," *DAC*, 1987. Tree covering by dynamic programming for technology mapping.
5. Cong, J. and Ding, Y., "FlowMap: An Optimal Technology Mapping Algorithm for Delay Optimization in Lookup-Table Based FPGA Designs," *IEEE TCAD*, 13(1), 1994. Cut-based depth-optimal mapping of §4.2.
6. Sutherland, I., Sproull, R., and Harris, D., *Logical Effort: Designing Fast CMOS Circuits*, Morgan Kaufmann, 1999. The sizing law of §5.1.
7. Brayton, R.K. et al., "MIS: A Multiple-Level Logic Optimization System," *IEEE TCAD*, 6(6), 1987. Multi-level optimization lineage of §3.

---

← [Fixed-point arithmetic and memory behavior](../03_Frontend_RTL_and_Verification/16_Arithmetic_and_Memory_RTL.md) · [All chapters](../reference/Contents.md) · [Timing constraints and exceptions](02_Constraints_SDC.md) →
