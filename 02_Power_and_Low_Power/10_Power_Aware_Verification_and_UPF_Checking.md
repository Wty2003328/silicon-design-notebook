# Power-Aware Verification and UPF Checking — Proving the Power Intent

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Power](00_Index.md) · [Glossary](../reference/Glossary.md)

**Power-aware simulation passes every steady state. Which transitions can still fail?**

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    RTL["RTL<br/>(function)"]:::in
    UPF["UPF<br/>(power intent)"]:::in
    S["1 · static UPF checks<br/>consistency, connectivity,<br/>ISO / LS / RET rules, PST analysis<br/>no stimulus needed"]:::static
    D["2 · power-aware simulation<br/>corruption, isolation, retention,<br/>sequences, X-propagation<br/>needs stimulus"]:::dyn
    F["3 · formal<br/>PST reachability, ISO-enable<br/>connectivity, control-signal AON"]:::formal
    G["4 · PA gate-level / PA-LEC<br/>the cells actually inserted,<br/>with real timing"]:::gls
    SIL["silicon: the sequences<br/>nobody simulated"]:::sil
    RTL --> S
    UPF --> S
    S -->|"clean intent"| D
    S --> F
    D --> G
    F --> G
    G --> SIL
    D -.->|"every X is a bug<br/>until proven otherwise"| D
    classDef in fill:#e5e7eb,stroke:#4b5563,color:#000
    classDef static fill:#bbf7d0,stroke:#15803d,color:#000
    classDef dyn fill:#bae6fd,stroke:#0369a1,color:#000
    classDef formal fill:#ddd6fe,stroke:#6d28d9,color:#000
    classDef gls fill:#fde68a,stroke:#b45309,color:#000
    classDef sil fill:#fecaca,stroke:#b91c1c,color:#000
```

> **Prerequisites** · [UPF/CPF Power Intent](05_UPF_and_CPF_Power_Intent.md) — this page assumes the UPF language (§10), the simstate lattice and corruption semantics (§11), and the power state table as an artifact (§6). It verifies what that page specifies and re-derives none of it. [Power Gating, Retention and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) §§8–12 (what retention, isolation, and the power-up/down sequences are *supposed* to do), [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) §§3–5 and §14 (the PMU and its state machine — the thing under test), [Assertions and Coverage](../03_Frontend_RTL_and_Verification/09_Assertions_and_Coverage.md) and [UVM Methodology](../03_Frontend_RTL_and_Verification/10_UVM_Methodology.md) (the testbench machinery this page adds a power axis to), [Verification Planning and Coverage Closure](../03_Frontend_RTL_and_Verification/11_Verification_Planning_and_Coverage_Closure.md).

---

## 0. The design problem

A design with power intent is two specifications that must agree. The RTL says what the chip computes; the UPF says which parts of it are allowed to be dark, at what voltage, with what preserved, and in what order the lights go on and off. Ordinary functional verification proves the first specification with the second one *switched off* — every simulator that ignores UPF is simulating a chip that never powers anything down, which is to say a chip that does not exist.

The bugs that live in the gap are a specific and unpleasant family:

- They are **not visible in normal simulation**, because normal simulation never corrupts anything.
- They are **not visible in most directed tests**, because they need a *sequence* — power down while a transaction is outstanding, wake in the middle of a burst, two domains transitioning in the wrong order — and the sequence space is large.
- They are frequently **fatal rather than degraded**: a chip that will not wake, a block that comes back with corrupted configuration, a domain that latches X into a state machine that never recovers. There is no software workaround for a lost retention register.
- And they are **found late by default**, because power intent tends to be written after the RTL and verified after the function.

So the discipline exists to move that discovery early, and it has a shape worth stating up front: **static checks find structural mistakes without stimulus; power-aware simulation finds behavioural mistakes but only on the sequences you thought to run; formal covers the sequence space for a few narrow, high-value properties; and gate-level power-aware simulation is the only place the *actual inserted cells* are exercised.** No one of the four is sufficient, and the common failure of a project is to do only the second one and believe it.

[UPF/CPF Power Intent](05_UPF_and_CPF_Power_Intent.md) is the specification page — the language, the semantics, the flow. This is the *execution* page: what to prove, how to build the environment that proves it, how to read the failures, and when you are allowed to say it is done.

---

## 1. What power-aware verification must prove

For each legal transition, identify the required behavior, the checks that can observe it and the failures they can miss. The nine claims below form a starting point for this architecture.

| # | Claim | Failure it prevents | Primary method | Backed up by |
|---|---|---|---|---|
| 1 | **Corruption is confined.** When a domain is off, its state and outputs are unknown *inside* the domain and nowhere else. | X leaks into a live domain and poisons a state machine | PA simulation (X-prop) | static ISO checks |
| 2 | **Isolation exists on every crossing that needs it**, with the right sense and the right clamp value. | a floating output is read as a spurious request/grant | static ISO checks | PA sim, formal |
| 3 | **Isolation enables are themselves always-on**, correctly ordered, and asserted for the whole dark window. | a clamp powered by the switched rail loses its drive just when the receiver needs a defined value | static (AON path) + formal | PA sim sequence tests |
| 4 | **Each crossing meets its electrical limits**, with level shifting in the required direction. | logic-level mismatch: a 0.6 V "1" read as a 0 by a 0.9 V receiver | static LS checks | PA-GLS |
| 5 | **Retention saves and restores exactly the state the architecture promised**, across a real power-down. | the block wakes with a corrupted pointer / lost configuration | PA simulation with a scoreboard | formal retention checks |
| 6 | **The power-up / power-down sequences are correct and complete**, including acknowledge handshakes and ordering between domains. | wake hangs; rush current; reset released before supply is stable | PA simulation (sequence tests) | formal on the PMU FSM |
| 7 | **The design never enters a state the PST does not allow**, and every state the PST allows is reachable and works. | an illegal supply combination that no cell was characterized for | formal reachability + PA sim coverage | static PST analysis |
| 8 | **Control logic that manages power is itself powered** — the PMU, clock control, isolation enables, retention controls, and the wake path. | the controller switches itself off | static AON checks | review, formal |
| 9 | **What was inserted matches what was intended**, at every implementation stage. | synthesis or P&R dropped/mis-connected a strategy | PA-LEC + post-synthesis / post-route static checks | PA-GLS |

Static checks can catch missing strategies, wrong supply connections and unpowered controls before stimulus exists. They cannot establish that the architecture chose the right retained state or that the PMU always waits for the last transaction. Those claims need independent expectations and evidence about behavior over time.

---

## 2. The four methods, and the boundary of each

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    subgraph WITHOUT["no stimulus required"]
      ST["static UPF / PA-static checks<br/>structure, connectivity, rules"]:::a
      FM["formal<br/>bounded proofs over all sequences"]:::b
    end
    subgraph WITH["stimulus required"]
      PA["PA RTL simulation<br/>behaviour over chosen sequences"]:::c
      GL["PA gate-level simulation<br/>the real cells, with timing"]:::d
      EM["emulation<br/>real firmware, long sequences"]:::e
    end
    ST --> PA --> GL
    FM --> PA
    PA --> EM
    classDef a fill:#bbf7d0,stroke:#15803d,color:#000
    classDef b fill:#ddd6fe,stroke:#6d28d9,color:#000
    classDef c fill:#bae6fd,stroke:#0369a1,color:#000
    classDef d fill:#fde68a,stroke:#b45309,color:#000
    classDef e fill:#e5e7eb,stroke:#4b5563,color:#000
```

| Method | Proves | Cannot prove | Cost | Runs when |
|---|---|---|---|---|
| **Static UPF / PA-static** (Synopsys VC LP, Cadence Conformal Low Power, Siemens Questa PA-static) | intent is self-consistent; every crossing has the strategy it needs; enables and controls are on live supplies; the design's structure matches the intent | anything about *time* — ordering, handshakes, whether the sequence actually works | minutes to a couple of hours; no testbench | from the first day the UPF exists, and at every implementation stage |
| **PA RTL simulation** (VCS NLP, Xcelium with UPF, Questa PA) | corruption behaviour, retention save/restore, sequence correctness, X-propagation, functional recovery after wake | anything you did not stimulate; timing; the real cells | a full testbench, plus 10–30 % simulation-speed penalty | as soon as static is clean |
| **Formal** (property checking, PST reachability, connectivity apps) | properties over *all* sequences within a bound: "the PMU can never reach an illegal PST state", "ISO enable is always asserted before the domain goes off" | large behavioural properties; anything needing deep sequential depth | expert effort, per property | in parallel, on the few properties worth it |
| **PA gate-level simulation** (post-synthesis and post-route, with real ISO/LS/retention cells and SDF) | that the inserted cells behave, with timing; that retention flops save on the real clock edges; X behaviour of the actual library | not a substitute for RTL PA sim — far too slow for sequence coverage | very slow; days of runtime for a handful of tests | at each implementation milestone, on a small hand-picked test list |

A word on **emulation**, which is not a fifth method so much as an accelerator for the second: firmware-driven power sequences (a real driver putting a GPU into and out of a low-power state a thousand times) are simply not runnable in software simulation, and they are the stimulus most likely to resemble what silicon will do. Whether the emulator models UPF corruption depends on the platform; many flows emulate the *sequence* with corruption disabled and rely on RTL PA sim for the corruption semantics. Know which one your project does before you claim coverage from it.

---

## 3. Static checks: the first and cheapest gate

Run these before any simulation. Every violation class below is a bug that would otherwise cost hours of waveform debug.

### 3.1 The rule classes

| Class | Representative violation | What it means | Typical fix |
|---|---|---|---|
| **UPF consistency / syntax-semantics** | a strategy references a port that does not exist; a supply set is declared but never associated; a `-domain` name typo | the intent file does not describe this design | fix the UPF; usually a hierarchy path that changed |
| **Connectivity / PG** | a power domain's primary supply is not connected; a switch has no control; a macro's PG pins are unconnected | the supply network is incomplete | connect the supply; check the `connect_supply_net` / supply-set handles |
| **Isolation (ISO)** | a signal crosses from an off-able domain to an always-on domain with **no** isolation strategy; isolation enable connected to the data pin; clamp value inconsistent with the receiver's expectation; isolation placed in the *switched* domain | the classic X-leak, or an isolation cell that dies with its domain | add/repair the strategy; move the cell's location to the parent |
| **Level shifter (LS)** | a crossing between 0.9 V and 0.6 V domains with no LS; an LS in the wrong direction; a missing enable-LS (ELS) on a signal that must also be isolated | logic-level failure in silicon, invisible in RTL sim | add the strategy; check `-rule low_to_high` / `high_to_low` |
| **Retention (RET)** | a retention strategy whose save/restore signals are not always-on; retention on a register whose reset would clobber it anyway; retention declared but no retention cells available in the library | state loss on wake | fix the control's supply; re-scope the retained set |
| **Power state / PST** | a state in the PST that no combination of switch controls can produce; two strategies that assume contradictory states; a crossing whose ISO is only required in a state the PST says is unreachable | either the PST is wrong or the design is | reconcile PST with the PMU's actual state space |
| **Always-on (AON) path** | A switch, isolation or retention control passes through a buffer powered by the switched rail. | Once that rail turns off, the buffer cannot drive a valid control level (claims 3 and 8). | Power every buffer along the path from an available supply and describe that supply in UPF. |
| **Structural (post-synthesis/P&R)** | an isolation cell present in the netlist that the UPF did not ask for, or vice versa; a retention flop mapped to a non-retention cell; a level shifter with the wrong supplies | implementation dropped or altered the intent — claim 9 | back to synthesis/P&R constraints |

Commercial static low-power checkers ship on the order of hundreds of rules across these classes; the classes are what you should be able to name, not the rule IDs.

### 3.2 How to read a static violation

A well-formed PA-static report has four layers, and reading them in order is the whole skill:

1. **The architecture view** — which strategies exist, on which domains, with what options. Start here to confirm the intent is what you thought.
2. **The design-element view** — where the corresponding cells/ports actually are in the hierarchy.
3. **The connectivity view** — the source port, the sink port, the supplies of each, and the file/line in UPF, HDL, and Liberty that each fact came from.
4. **The violation** — the rule, the specific path, and why it fired.

The most common novice mistake is to start at layer 4 and try to fix the rule. Most ISO/LS violations are not missing strategies at all; they are *hierarchy mismatches* — the UPF names a path that moved, so the strategy landed on nothing. Layer 3 tells you that in one line, and layer 4 never will.

### 3.3 The order that saves a week

1. **Elaborate the UPF alone** and fix every consistency error. No simulation yet.
2. **Run the RTL-stage static checks** (ISO/LS/RET/AON/PST). Fix all of them; a waiver at this stage needs a written reason, because each waived structural rule is a rule that will reappear as a mysterious X later.
3. **Only then** build the PA simulation environment (§4).
4. **Re-run static after synthesis and after P&R** on the netlist plus the refined UPF. This is claim 9, and it is a different run with different rules — the RTL run checks *intent*, the netlist run checks *insertion*.

---

## 4. Building the power-aware simulation environment

### 4.1 What the simulator is doing, in one paragraph

Elaboration reads the RTL *and* the UPF, builds the supply network as a set of simulated supply nets with `{state, voltage}` values, and instruments every design object with its domain's **simstate**. When a domain's simstate says the supply is off, the simulator corrupts that domain's registers and outputs to X; isolation strategies override the corruption at the boundary with the clamp value; retention strategies preserve the retained subset across the corruption; and level-shifter strategies are checked (and, in a voltage-aware run, modelled). The full semantics — the simstate lattice, exactly which objects corrupt and when, the retention save race, and the cycle-by-cycle power-down/up trace — are derived in [05 §11](05_UPF_and_CPF_Power_Intent.md); this section assumes them and builds the testbench on top.

A waveform can now explain why a register becomes unknown. If its rail entered an off state, corruption inside that domain may be expected. An unknown value reaching a live receiver points to a boundary, control or sequencing problem.

### 4.2 Separating a functional failure from a power-state failure

Consider a read that passes in ordinary RTL simulation but hangs after a power-aware wake. The useful comparison holds the RTL, inputs, reset and transaction timing fixed. Power-aware elaboration adds the UPF at the correct hierarchy, supply states and the configured corruption and protocol checks.

The first divergent signal is more informative than the final timeout. If the response goes unknown as the source domain powers down, the isolation enable and the clamp’s own supply explain whether it could hold the receiver safe. If the response is defined but the first read returns stale data, the save and restore controls and retained-state scoreboard become relevant. A difference between the two runs can also expose an incorrect UPF scope or testbench assumption.

### 4.3 The testbench architecture

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    SEQ["power sequence library<br/>(sleep / wake / abort /<br/>wake-during-traffic / illegal)"]:::tb
    PWRAG["power agent<br/>drives PMU requests,<br/>observes acks"]:::tb
    FUNCAG["functional agents<br/>(bus, stream, config)"]:::tb
    DUT["DUT + UPF"]:::dut
    PRED["power-state model<br/>(the PST, in the TB)"]:::chk
    SB["retention scoreboard<br/>save snapshot -> compare on wake"]:::chk
    MON["supply / simstate monitor<br/>+ X monitor on live boundaries"]:::chk
    COV["coverage:<br/>states, transitions,<br/>crosses with traffic"]:::cov
    SEQ --> PWRAG --> DUT
    FUNCAG --> DUT
    DUT --> MON --> PRED
    DUT --> SB
    MON --> COV
    PRED --> COV
    classDef tb fill:#bae6fd,stroke:#0369a1,color:#000
    classDef dut fill:#e5e7eb,stroke:#4b5563,color:#000
    classDef chk fill:#bbf7d0,stroke:#15803d,color:#000
    classDef cov fill:#fde68a,stroke:#b45309,color:#000
```

Four components are specific to power-aware verification and do not exist in an ordinary UVM environment:

**(a) The power agent.** A UVM agent whose transactions are *power state requests*: "enter RET", "wake", "abort a pending sleep", "switch the voltage". Its driver pokes the PMU's register interface or its Q-/P-Channel port; its monitor observes acknowledgements and the resulting supply changes. Treating power as a protocol with an agent — rather than as a few `force` statements in a directed test — is what makes randomized power sequences possible.

**(b) The power-state predictor.** A model of the PST in the testbench. It knows which states are legal and which transitions are allowed, so it can flag "the design just entered a state the PST does not contain" independently of the tool's own checks. This is the testbench's copy of claim 7.

**(c) The retention scoreboard.** Before a power-down, snapshot the values the architecture promised to retain; after wake, compare. This is the *only* way to prove claim 5, and it is the component most often missing — many projects check that the block still works after wake, which catches a corrupted control register but not a corrupted data value that the next test happens to overwrite.

**(d) The X monitor.** An always-on checker asserting that signals in live domains are never X. This is the enforcement of claim 1, and it deserves a design decision: it should watch the *boundary* of every switchable domain and every input of every always-on state machine, not every signal in the design (too noisy).

### 4.4 Reaching supply state from the testbench

Checkers need to know the power state, and there are three ways to get it, in decreasing order of robustness:

1. **The tool's UPF query/probe API** — a supply-net or simstate value readable from SystemVerilog. This is the correct way; it reads what the simulator actually believes. The function names are vendor-specific (the standard defines UPF query functions; each simulator also offers HDL-visible supply objects).
2. **The design's own power-state registers** — the PMU's status register, which is what firmware would read. Good for end-to-end tests; useless for checking that the *tool's* corruption matches the *design's* belief, which is precisely the disagreement you are hunting.
3. **Hierarchical references to the switch control signals** — fragile, but sometimes the only option in a mixed environment.

Use (1) for checkers and (2) for tests. When they disagree, you have found a real bug: the design thinks it is powered and the supply network says otherwise, or vice versa.

### 4.5 Randomizing power sequences

The sequence space is the reason PA verification is hard, and constrained randomization is the only practical answer. A useful sequence-item shape:

```systemverilog
class pwr_seq_item extends uvm_sequence_item;
  rand pwr_state_e   target_state;    // ON, CLK_OFF, RET, OFF, ...
  rand int unsigned  delay_cycles;    // when to request, relative to traffic
  rand bit           abort_midway;    // withdraw the request after N cycles
  rand int unsigned  dwell_cycles;    // how long to stay there
  rand bit           traffic_active;  // is functional traffic running?

  // The interesting bugs cluster where power transitions collide with traffic.
  constraint c_interesting {
    traffic_active dist { 1 := 70, 0 := 30 };
    delay_cycles inside {[0:64]};
    abort_midway dist { 0 := 85, 1 := 15 };
  }
endclass
```

The constraint that matters is `traffic_active`: the vast majority of power bugs are *collisions*, not steady-state errors. A sleep request that arrives while a burst is in flight, a wake that lands during a cache fill, an abort that arrives one cycle after the acknowledge — these are where claims 5 and 6 fail. A regression that only sleeps an idle block proves almost nothing.

---

## 5. Isolation verification

Isolation is the single most common source of power-aware bugs, and the reason is that it has four independent things to get right and each fails differently.

### 5.1 The four questions

| Question | Wrong answer looks like | Found by |
|---|---|---|
| **Does it exist?** Every signal leaving an off-able domain into a domain that stays on needs a strategy. | X propagates into live logic on power-down | static ISO check; X monitor in PA sim |
| **Which value does it clamp to?** 0, 1, or latch-the-last-value. | no X, but the receiver sees a spurious `request = 1` and starts a transaction to a dead block | functional check / assertion; the clamp choice is a *design* decision, see [07 §10](07_Power_Gating_Retention_and_Wake_Sequencing.md) |
| **Is the enable correct in sense and timing?** Asserted before the supply goes, released after it returns and the outputs are valid. | a window where the domain is off and the outputs are unclamped — a short X pulse that may or may not be captured | PA sim with sequence tests + SVA |
| **Is the cell itself powered?** The isolation cell and its enable must live on a supply that stays up. | the clamp evaporates exactly when it is needed | static AON check |

The clamp-value question is the one that separates people who have done this from people who have read about it. **The correct clamp value is a protocol question, not a default.** For a `valid`/`request` output, clamp to **0** — a dead block must not appear to be asking for anything. For a `ready`/`grant`/`ack` input to a live arbiter, clamping to 0 may *hang* the live side waiting for a response, so the right value may be 1, or the live side must be told the block is gone by other means. For a bus that feeds a parity or ECC checker, clamping to a value that computes to a valid codeword avoids a spurious error interrupt at every power-down. Getting this wrong produces a design that is X-clean and still broken — which is why claim 2 needs a functional check on top of the structural one.

### 5.2 The timing window, drawn

![isolation must enclose the dark window on both sides](../figures/timing/085-power-aware-verification-and-upf-ch.svg)

isolation must enclose the dark window on both sides

**Check both edges of the isolation enable.** Assert isolation early enough for the clamp to settle before the source loses power. On wake, power-good confirms the supply level. The registers can still contain unknown or reset values. Wait until the source drives valid outputs before releasing isolation. Otherwise a neighbor could sample a false request.

### 5.3 The assertions

```systemverilog
// Bind this to every isolated boundary. `pwr_off` comes from the supply probe
// (§4.4), not from the design's own status register.

// (1) While the domain is off, the isolated output equals its clamp value.
property p_iso_clamped;
  @(posedge clk) pwr_off |-> (iso_out == CLAMP_VALUE);
endproperty
a_iso_clamped : assert property (p_iso_clamped)
  else $error("ISO: output not clamped while domain is off");

// (2) Isolation is enabled before the supply drops (ordering, not just value).
property p_iso_before_off;
  @(posedge clk) $fell(supply_on) |-> $past(iso_en, 1);
endproperty
a_iso_before_off : assert property (p_iso_before_off)
  else $error("ISO: supply removed before isolation was enabled");

// (3) Isolation is released only after the supply is stable AND the domain
//     has been reset/initialized (project-specific: `dom_valid`).
property p_iso_release_late;
  @(posedge clk) $fell(iso_en) |-> supply_on && dom_valid;
endproperty
a_iso_release_late : assert property (p_iso_release_late)
  else $error("ISO: released before the domain was valid");

// (4) The enable itself never goes X — it lives on the always-on supply.
a_iso_en_known : assert property (@(posedge clk) !$isunknown(iso_en))
  else $error("ISO: enable is X — it is probably in the switched domain");
```

Assertion (4) is small and catches claim 3 directly: if the isolation enable can be X, the cell driving it is not always-on, and a static AON check should already have said so.

### 5.4 The redundancy question

A crossing that is isolated *and* whose receiver is also off does not need isolation — both sides are dark. Static tools report these as "redundant isolation", and the temptation is to delete them. Do not, until you have checked the PST: the isolation is redundant only in the states the PST *currently* contains, and adding an independent-sleep state later makes it necessary again. Redundant isolation costs a cell and a small delay; missing isolation costs a respin. The reviewable answer is to keep it and record why.

---

## 6. Level-shifter verification

Level shifting is structurally simpler than isolation and is verified almost entirely statically, but it has two traps.

**Trap 1: the combined cell.** A crossing that goes *both* between voltages and between an off-able and an on domain needs isolation *and* level shifting, usually as one **enable level shifter (ELS)**. Declaring only the LS strategy leaves the crossing unisolated; declaring only the ISO strategy leaves it un-shifted. Static tools catch this when both domains are correctly described — which is why claim 4's real prerequisite is that the *voltages* in the UPF match the ones the design will actually use.

**Trap 2. A digital high can mask an electrical failure.** A logic-only RTL model propagates a 1 across the boundary even if the driver’s physical high voltage falls below the receiver’s threshold. A voltage-aware simulator can flag some incompatible rail combinations. Static checks compare the required direction and available cells, and gate-level checks inspect the inserted implementation. The electrical limits come from the qualified libraries.

---

## 7. Retention verification

Retention is where the interesting testbench work is, because it is the only claim that requires remembering something across a corruption.

### 7.1 The protocol, and its four failure modes

A retention register has a save control, a restore control, and a retained shadow on an always-on supply. The sequence is: quiesce → **save** → isolate → power off → (dark) → power on → **restore** → release isolation → resume. The failures:

| Failure | Symptom | Check |
|---|---|---|
| **Save too late** — the register changed after the snapshot | wake with a value one transaction stale | scoreboard compares against the value *at the save edge*, not the last value the test wrote |
| **Restore too early** — restore asserted before the supply is stable | retained value corrupted by the restore itself; often intermittent | assertion on ordering vs the supply probe |
| **Retention set is wrong** — a register the architecture assumed retained is not | block wakes and behaves oddly under a specific later stimulus | scoreboard over the *specified* set, plus a review of the spec |
| **Save/restore controls not always-on** | controls go X exactly when needed | static AON check + assertion (4) pattern from §5.3 |

### 7.2 The scoreboard

```systemverilog
// Retention scoreboard. Snapshot at the save edge; compare after restore.
// The `ret_set` is the architectural promise: read it from a list, not from
// whatever happens to be convenient to sample.
class ret_scoreboard extends uvm_component;
  bit [63:0] snapshot [string];

  function void take_snapshot();
    foreach (cfg.ret_set[i])
      snapshot[cfg.ret_set[i]] = read_hier(cfg.ret_set[i]);
  endfunction

  function void check_restore();
    foreach (cfg.ret_set[i]) begin
      bit [63:0] now = read_hier(cfg.ret_set[i]);
      if (now !== snapshot[cfg.ret_set[i]])
        `uvm_error("RET", $sformatf("%s: saved %0h, restored %0h",
                   cfg.ret_set[i], snapshot[cfg.ret_set[i]], now))
    end
  endfunction
endclass
```

Two design points. **The snapshot is taken on the save event**, driven by the power monitor, not at an arbitrary time chosen by the test — otherwise a legitimate write between the snapshot and the save looks like a retention failure. And **the retained set comes from a specification list**, so that a register that was *supposed* to be retained and is not shows up as a mismatch rather than being silently excluded.

### 7.3 The negative test that is worth more than the positive one

The positive test — sleep, wake, everything matches — passes on day one and stays passing. The test that finds bugs is the **corruption-injection** test: while the domain is off, deliberately verify that the *non*-retained state really is destroyed, so that no downstream logic has quietly grown a dependency on state that will not survive silicon. PA simulation gives this for free (non-retained flops corrupt to X), and the value is that any test which then passes *because* a non-retained register kept its value is exposed immediately. A project that disables corruption "because it makes the tests noisy" has deleted its most valuable checker.

### 7.4 Partial retention, and what "state" means

Real designs retain a small fraction of their flops — the architectural state that is expensive to rebuild (configuration, pointers, credit counters, a few control-FSM states) and not the pipeline. That makes wake a *reconstruction* problem, and the verification question becomes: **is the retained set sufficient to reconstruct a consistent machine?** A credit counter retained while the queue it counts is not is a classic inconsistency — the block wakes believing it has outstanding credits for entries that no longer exist. This is a review-and-formal question more than a simulation one: enumerate the retained set, and for each, name the invariant that ties it to the non-retained state around it.

---

## 8. Sequence verification: switches, acknowledges, and ordering

Claim 6 is the one that hangs chips. The power-down and power-up sequences are derived edge by edge in [07 §12](07_Power_Gating_Retention_and_Wake_Sequencing.md); the verification job is to prove the design implements them, including the cases where the sequence does not complete.

### 8.1 The sequence as a checkable ordering

Power-down, as a partial order the checker enforces:

```
quiesce request  →  quiesce accept (no outstanding transactions)
                 →  clocks stopped
                 →  retention save
                 →  isolation enabled
                 →  switch acknowledge deasserted / supply removed
```

Power-up reverses it, with two additions that have no power-down counterpart:

```
supply restored  →  (rush current staged: switch ack asserts in phases)
                 →  supply stable / ack complete
                 →  reset released (if the domain is reset on wake)
                 →  retention restore
                 →  isolation released
                 →  clocks started
                 →  quiesce request withdrawn / block resumes
```

Every arrow is an assertion. The two that catch the most bugs:

```systemverilog
// Nothing may be in flight when the domain goes dark.
a_no_outstanding_at_off : assert property (@(posedge clk)
  $fell(supply_on) |-> (outstanding_cnt == 0))
  else $error("SEQ: powered down with %0d transactions outstanding", outstanding_cnt);

// Retention restore happens after the supply is stable, before isolation release.
a_restore_ordering : assert property (@(posedge clk)
  $rose(ret_restore) |-> supply_stable && iso_en)
  else $error("SEQ: restore asserted outside the safe window");
```

### 8.2 The cases that are not the happy path

A sequence test list that only contains "sleep, then wake" is a test list that will let a bug through. The list that matters:

| Test | What it catches |
|---|---|
| Sleep request **denied** (block is busy) | the refusal path exists and the PMU handles it — the Q-Channel `qdeny` case |
| Sleep **aborted** after the request but before the acknowledge | a half-committed transition that leaves isolation on and clocks off |
| Wake **during** power-down (request reversal) | the most common hang: the FSM has no path back from a partial power-down |
| Wake **immediately** after sleep (minimum dwell) | timers and delays that assume a long dark period |
| Two domains transitioning **simultaneously** | ordering dependencies between domains, and rail droop |
| Traffic arriving **exactly at** the isolation boundary | the ISO enable window of §5.2 |
| Repeated sleep/wake for thousands of cycles | slow leaks: a counter that does not reset, a queue that grows by one each cycle |
| Reset **during** a power transition | the interaction nobody specifies and everybody hits in bring-up |

### 8.3 Formal is the right tool for a piece of this

The PMU's state machine is small, its properties are simple, and the sequence space is enormous — which is the exact profile for formal property checking. Three properties worth proving formally rather than simulating:

- **No deadlock:** from every reachable state, `ON` is reachable. This is the "will it wake?" property, and it is worth more than any single simulation.
- **Ordering:** `iso_en` is asserted in every state where `supply_off` is asserted (an invariant, not a sequence — cheap to prove).
- **PST containment:** the set of supply-control combinations the FSM can produce is a subset of the PST's legal states (§9).

[Formal Verification](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md) has the machinery; [08 §14.2](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) has the PMU-specific framing.

---

## 9. Power state table verification

The PST is the contract that collapses the combinatorial explosion of supply states into an enumerated, verifiable list ([05 §6](05_UPF_and_CPF_Power_Intent.md)). Verifying it has two directions, and both are required.

### 9.1 Direction 1 — the design never leaves the table

Every state the design can actually produce must be in the PST. If it is not, some cell in the design is operating in a combination that was never characterized, and timing and function are both undefined there. Two ways to prove it:

```systemverilog
// Simulation: the testbench's PST model flags any unlisted combination.
always @(supply_states) begin
  if (!pst_model.is_legal(supply_states))
    `uvm_error("PST", $sformatf("illegal supply combination: %p", supply_states))
end
```

and, more strongly, formally: constrain the inputs, let the tool explore the PMU's reachable state space, and assert that the projection onto supply controls lies inside the PST. This is a small, high-value formal property.

### 9.2 Direction 2 — every state in the table is reachable and works

The opposite failure is a PST that lists states the design cannot reach. It sounds harmless and is not: those states were characterized, constrained, and timed at cost, and — worse — a state listed in the PST but never simulated is a state whose isolation and level-shifting requirements were *derived* by the static tool from an assumption nobody tested. Coverage closes this direction: **every PST state must be visited, and every legal transition between PST states must be taken**, in simulation.

```systemverilog
covergroup cg_power_state @(posedge clk);
  cp_state : coverpoint cur_pst_state {
    bins all_states[] = {PST_ON, PST_CLK_OFF, PST_RET, PST_OFF};
  }
  cp_trans : coverpoint cur_pst_state {
    bins legal_trans[] = (PST_ON => PST_CLK_OFF), (PST_CLK_OFF => PST_RET),
                         (PST_RET => PST_ON),     (PST_CLK_OFF => PST_ON),
                         (PST_RET => PST_OFF),    (PST_OFF => PST_ON);
    illegal_bins bad   = (PST_OFF => PST_RET);   // no path exists; must not happen
  }
  // The cross is where the real coverage lives: power states against traffic.
  cx_state_traffic : cross cp_state, cp_traffic_active;
endcovergroup
```

`cx_state_traffic` is the line that matters. Visiting every power state with the block idle is easy and proves little; visiting them with traffic in flight is the coverage goal that corresponds to the bug population of §8.2.

### 9.3 When the PST and the PMU disagree

When the power-state table and controller disagree, the architecture specifies the intended behavior.

1. **The architecture spec wins.** Both the PST and the FSM are supposed to encode it.
2. **If the FSM can reach a state the PST omits**, either the FSM is wrong (fix the design) or the PST is incomplete (fix the UPF, then re-run static ISO/LS analysis — because new states can create new isolation requirements).
3. **If the PST lists a state the FSM cannot reach**, either the FSM is missing a feature or the PST is aspirational. Aspirational PST entries should be deleted, because they inflate the verification and characterization burden and give false confidence.

Note the second-order effect in step 2: **adding a PST state can create new isolation and level-shifting requirements**, because a strategy is only needed in the states where one side is off and the other is on. This is why PST changes are not "just UPF edits" and why the static checks must be re-run after any PST change.

---

## 10. The X-debug cookbook

An X in a power-aware simulation is the tool telling you something is unpowered. Most of the debugging skill is knowing the small number of causes and the order to check them.

### 10.1 The taxonomy

| Where the X is | Likely cause | First thing to check |
|---|---|---|
| Inside a domain that is off | **Correct behaviour.** Corruption is working. | Nothing — unless the domain should not be off |
| On a boundary output, domain off | Missing or wrong isolation (claim 2) | static ISO report for that crossing |
| On a boundary output, domain on | Isolation released too early, or the domain woke without reset/init | ordering assertions of §5.3 |
| In an always-on domain, arriving from a switched one | Isolation exists but the *enable* is wrong, or the X came through a path the UPF did not classify as a crossing (a hierarchy problem) | trace back to the last known-good signal |
| In a retention register after wake | Restore failed or fired outside the safe window | the retention scoreboard and the restore ordering assertion |
| In an isolation/retention **control** signal | The control is in a switched domain (claims 3 and 8) | static AON report |
| Everywhere, from the first cycle | Reset not applied to a domain, or the UPF's supply network is not connected | static connectivity/PG report |
| Only in gate-level, not RTL | A real cell's X behaviour, or a missing level shifter that RTL cannot model | PA-GLS-specific; §6 and §13 |

### 10.2 The procedure

1. **Find the first X in time**, not the one you noticed. Power-aware Xs propagate fast; the symptom is usually many cycles downstream.
2. **Identify the domain and its simstate at that instant.** The supply nets must be in the waveform (§4.2) or this step is impossible.
3. **Ask: should this domain be off right now?** If no, the bug is in the sequence, not in the isolation — stop and debug the PMU.
4. **If yes: is this signal a domain crossing?** If it crosses to a live domain, it needs isolation. Check the static report for that exact crossing; most of the time the strategy exists but the hierarchy path in the UPF no longer matches the design.
5. **If the strategy exists, check the enable** — value, timing, and its own supply.
6. **If everything checks out, suspect the RTL**: a signal that was X *before* power-down (an uninitialized register, an unreachable case default) and was simply invisible until corruption made everything X-sensitive. This is more common than people expect, and it is a real bug being surfaced rather than a false one.

### 10.3 A worked debug session

*Symptom.* A GPU sub-module's regression fails only in PA mode, ~4000 cycles after the first sleep/wake cycle: the block's AXI master issues a read to an address of all X.

*Step 1.* Search backwards for the first X. It appears 3800 cycles earlier, in `u_core/u_desc/desc_base_q[31:0]` — a descriptor base-address register — at the exact cycle the domain's supply goes off.

*Step 2.* Check the simstate: the domain is legitimately `OFF`. So corruption is correct, and the question becomes why `desc_base_q` is X *after* wake.

*Step 3.* Look at the retention report: `desc_base_q` is not in the retained set. Look at the spec: it should have been — it is configuration written once at initialization, and nothing rewrites it on wake.

*Step 4.* Two candidate fixes, and the choice is architectural, not a verification decision. Either **retain it** (a handful of retention flops, and the always-on save/restore controls they need) or **re-initialize it on wake** (firmware or a hardware init sequence rewrites the descriptor base). Cost of the first: retention cell area and a slightly longer save/restore. Cost of the second: wake latency, and a firmware dependency.

*Step 5.* Add the check at the earliest point required by the chosen repair. For retention, include `desc_base_q` in the save/restore scoreboard (§7.2) and compare its value after restore. For reinitialization, verify the write completes with the correct address before the first DMA request. Suppress that write in a negative test and confirm the checker fails before any transaction can use the stale base.

---

## 11. Coverage: when are you done?

Functional coverage for power intent has four axes. A verification plan that names all four is a plan that will close.

| Axis | Coverage goal | Typical closure |
|---|---|---|
| **Power states** | every PST state visited | easy; the first thing to hit 100 % |
| **Transitions** | every legal PST transition taken, in both directions where both exist | moderate; needs the sequence library of §8.2 |
| **Strategies** | every isolation strategy exercised with the domain off; every retention strategy exercised through a full save/restore; every level shifter's crossing toggled in both directions | this is the axis people forget — a strategy that never fired is a strategy that is not verified |
| **Crosses** | power state × traffic active; transition × outstanding-transaction count; transition × reset; wake × each functional mode | the axis where the bugs are; close last, and expect it to find things |

Two supplementary metrics worth reporting to a project lead, because they answer "is the *environment* any good?" rather than "is the *design* any good?":

- **X-cleanliness of live domains** across the whole regression — a single unexplained X in an always-on domain is a stop-ship until it is explained.
- **Static-check waiver count and age.** Waivers accumulate silently; a growing waiver list is the leading indicator of a power-intent problem, because each waiver is a structural guarantee traded for a schedule.

Coverage records which power states and transitions the simulation visited. A scoreboard or assertion can still detect wrong data or incorrect sequencing on a fully covered transition. The verification argument needs both the stimulus record and the results of the checks.

---

## 12. The reusable checker library

Power-aware checks are highly repetitive across domains, which makes them a natural `bind` target. Own one checker module per strategy type, bind it once per instance from a single file, and the project gets uniform coverage of claims 1–3 and 5 for free.

```systemverilog
// ----------------------------------------------------------------------------
// pa_domain_checker — bind one per switchable power domain.
//   supply_on / supply_stable come from the UPF supply probe (§4.4).
//   iso_en, ret_save, ret_restore are the design's control signals.
// ----------------------------------------------------------------------------
module pa_domain_checker #(
  parameter string   DOMAIN         = "PD_UNNAMED",
  parameter bit      CLAMP          = 1'b0,
  parameter int      MAX_OFF_CYCLES = 100000   // bound the liveness check
)(
  input logic clk, rst_n,
  input logic supply_on, supply_stable,
  input logic iso_en, ret_save, ret_restore,
  input logic dom_valid,            // domain has been reset/initialized
  input logic outstanding,          // any transaction still in flight
  input logic [31:0] boundary_out   // a representative isolated output
);
  // C1 corruption confinement is checked by the X monitor, elsewhere.

  // C2/C3 isolation: enclose the dark window on both sides.
  a_iso_before_off : assert property (@(posedge clk) disable iff (!rst_n)
      $fell(supply_on) |-> $past(iso_en))
    else $error("[%s] supply removed before isolation", DOMAIN);

  a_iso_release_late : assert property (@(posedge clk) disable iff (!rst_n)
      $fell(iso_en) |-> supply_on && supply_stable && dom_valid)
    else $error("[%s] isolation released before the domain was valid", DOMAIN);

  a_clamped : assert property (@(posedge clk) disable iff (!rst_n)
      (iso_en && !supply_on) |-> (boundary_out == {32{CLAMP}}))
    else $error("[%s] boundary not at clamp value while dark", DOMAIN);

  a_ctrl_known : assert property (@(posedge clk) disable iff (!rst_n)
      !$isunknown({iso_en, ret_save, ret_restore}))
    else $error("[%s] a power control signal went X - not always-on?", DOMAIN);

  // C5 retention ordering.
  a_save_before_off : assert property (@(posedge clk) disable iff (!rst_n)
      $fell(supply_on) |-> $past(ret_save, 1) || $past(ret_save, 2))
    else $error("[%s] powered down without a save", DOMAIN);

  a_restore_window : assert property (@(posedge clk) disable iff (!rst_n)
      $rose(ret_restore) |-> supply_stable && iso_en)
    else $error("[%s] restore outside the safe window", DOMAIN);

  // C6 sequencing: nothing in flight when the lights go out.
  a_quiesced : assert property (@(posedge clk) disable iff (!rst_n)
      $fell(supply_on) |-> !outstanding)
    else $error("[%s] powered down with traffic outstanding", DOMAIN);

  // Liveness: from any off state, the domain returns within a bounded window.
  // Bounded rather than `##[1:$]` on purpose: an unbounded eventuality can only
  // be reported at end-of-simulation, which is far too late to be useful, and a
  // real design always has a specified maximum wake latency to check against.
  a_wakes : assert property (@(posedge clk) disable iff (!rst_n)
      $fell(supply_on) |-> ##[1:MAX_OFF_CYCLES] supply_on)
    else $error("[%s] did not wake within %0d cycles", DOMAIN, MAX_OFF_CYCLES);

  // Coverage that proves the checker was exercised at all.
  c_full_cycle : cover property (@(posedge clk)
      $fell(supply_on) ##[1:$] $rose(supply_on) ##[1:$] $fell(iso_en));
endmodule

// One bind file for the whole project.
bind gpu_tex_core pa_domain_checker #(.DOMAIN("PD_TEX"), .CLAMP(1'b0),
                                      .MAX_OFF_CYCLES(200000))
  u_pa_chk (.clk(clk), .rst_n(rst_n), /* ... */);
```

Two habits make this library actually useful. **Every assertion has a `cover` twin** — an assertion that never fires because its antecedent never occurred is worse than no assertion, and `c_full_cycle` is the proof that the domain really went through a complete cycle in this test. And **the checker takes supply state as an input rather than reaching into the design**, so the same module works at RTL, at gate level, and in an emulation shell.

---

## 13. Across the implementation stages

Power intent is verified four times against four different objects, and the checks are not the same each time. Being able to say what changes at each stage is a standard senior-level question.

| Stage | Object under check | What is proved here and nowhere else | Method |
|---|---|---|---|
| **RTL + UPF** | the intent, against the RTL hierarchy | that the intent is complete and consistent; behaviour of corruption, isolation, retention, and sequences | static + PA RTL sim + formal |
| **Post-synthesis netlist + refined UPF** | the *inserted cells* | that synthesis inserted every strategy, with the right cells, on the right supplies; that no strategy was dropped or duplicated | static (structural rules) + **PA-LEC** + a small PA-GLS list |
| **Post-P&R netlist + final UPF** | placement and the physical supply network | that isolation/retention cells are in the domains their supplies require; always-on routing survived; power switches are connected and staged | static (PG/physical rules) + PA-GLS with SDF |
| **Silicon** | the real thing | the sequences nobody simulated; droop; firmware races | bring-up and lab debug |

Three stage-specific points worth knowing:

**Successive refinement.** UPF is written once at the top and *refined* down the flow — the RTL-stage file describes intent abstractly; the implementation-stage file adds cell names, supply-net connections, and physical detail. The verification consequence is that **the file you check at each stage is a different file**, and a mismatch between them is itself a bug class. [05 §12](05_UPF_and_CPF_Power_Intent.md) covers the mechanism.

**PA equivalence checking.** Ordinary LEC compares RTL to netlist and would flag every inserted isolation cell as a difference. Power-aware LEC understands the strategies: it proves the netlist is equivalent to the RTL *given* the power intent, i.e. that the inserted cells implement exactly the declared strategies and change nothing else. This is claim 9, and it is the check that catches "synthesis put the isolation cell in the switched domain."

**Why PA-GLS is small and precious.** Gate-level power-aware simulation is the only place the real ISO/LS/retention cells run with real timing, and it catches things nothing else can: a retention flop whose save happens on the wrong clock edge, a level shifter with a slow enable, an X-behaviour difference between the RTL model and the library cell. It is also brutally slow. So the list is hand-picked — one power-down/up per domain, one retention save/restore, one multi-domain sequence — rather than a regression.

---

## 14. Emulation, firmware, and regression strategy

**What emulation adds.** Real firmware doing real power management for millions of cycles: the driver's idle detection, the actual sleep/wake cadence under a workload, thermal throttling entering and leaving states thousands of times. This finds the *policy* bugs and the slow leaks (§8.2's "repeated sleep/wake" row) that simulation cannot reach. Verify first whether your emulation flow models UPF corruption; many do not, in which case emulation proves the sequences run, not that the corruption semantics hold.

The example below separates short checks on each change from longer runs at implementation milestones.

| Tier | Content | Frequency | PA mode |
|---|---|---|---|
| Smoke | one sleep/wake per domain, retention scoreboard, all static checks | every commit | on |
| Main | the full sequence library × functional traffic, randomized seeds | nightly | on |
| Functional | the ordinary functional regression | nightly | off (faster), with a weekly PA-mode pass |
| Deep | PA-GLS list; emulation firmware runs; formal property regression | per milestone | on |

**The seed discipline.** Power bugs are collision bugs, so seed count matters more than test count. Prefer 200 seeds of one well-constrained random power sequence over 20 directed tests, and record which seed found what — a PA bug that reproduces on one seed and not another is usually an ordering bug, which tells you where to look before you open the waveform.

---

## 15. Failure catalogue

| # | Symptom | Root cause | Where it should have been caught |
|---|---|---|---|
| 1 | X floods a live domain the moment a block sleeps | missing isolation on a crossing | static ISO check, day one |
| 2 | Live arbiter hangs when a block sleeps | isolation clamps `ready`/`ack` to 0; the live side waits forever | clamp-value review + functional assertion (§5.1) |
| 3 | Spurious transaction to a sleeping block | isolation clamps `request` to 1 | same |
| 4 | Isolation enable goes X exactly at power-down | the enable is generated inside the switched domain | static AON check |
| 5 | Block wakes with a corrupted configuration register | register not in the retention set, and nothing re-initializes it | retention scoreboard against the *specified* set (§10.3) |
| 6 | Wake is intermittent; fails ~1 in 50 | restore asserted before the supply was stable | restore-ordering assertion |
| 7 | Chip never wakes | PMU FSM has no path back from a partially completed power-down | formal liveness (§8.3) |
| 8 | Works in RTL PA sim, fails in silicon at low voltage | missing level shifter — RTL cannot model it | static LS check; PA-GLS |
| 9 | Post-synthesis netlist behaves differently from RTL | synthesis dropped a strategy or mapped a retention flop to a plain flop | PA-LEC + post-synthesis static |
| 10 | Rail droop / reset at wake | switches turn on together; no staged daisy chain | sequence check + [07 §6](07_Power_Gating_Retention_and_Wake_Sequencing.md) |
| 11 | Everything is X from cycle 0 | supply network not connected in UPF, or a domain never reset | static connectivity check |
| 12 | Test passes only because a non-retained register kept its value | corruption disabled in that run | never disable corruption; §7.3 |
| 13 | PST-illegal supply combination reached in a rare sequence | PMU FSM and PST diverged | formal PST containment (§9.1) |
| 14 | Sleep during an outstanding burst loses a response | quiescence handshake accepted while transactions were in flight | `a_quiesced` (§12) and the Q-Channel deny path |
| 15 | A crossing is fine in the current PST and breaks after a new state is added | isolation requirements are state-dependent | re-run static after every PST change (§9.3) |

---

## 16. A GPU texture slice loses a response during sleep

A shader submits a texture read just before a sleep request. The texture slice acknowledges sleep, powers down and never returns the texel. The example below separates three plausible failures using the [UPF strategies in §10](05_UPF_and_CPF_Power_Intent.md) and independent transaction observations.

### 16.1 The supply boundaries

An always-on island controls clocks, power switches and configuration. The address generator and filter can turn off. The texture cache uses a separate rail for its tag, control and data arrays.

```mermaid
flowchart TD
    PMU["PD_AON · 0.75 V<br/>Power and clock control"]:::aon --> C["Power switches, isolation,<br/>save and restore"]:::aon
    CFG["Always-live configuration"]:::aon --> A["PD_TEX · address generator<br/>0.75 V, no retention"]:::tex
    C --> A
    C --> T["PD_CACHE · retained tag and control<br/>0.85 V active, 0.65 V retained"]:::cache
    A -->|"ELS up + isolation"| T
    T --- D["Cache data array"]:::cache
    T -->|"ELS down + isolation"| F["PD_TEX · filter"]:::tex
    F -->|"Clamp to zero"| PMU
    classDef aon fill:#bbf7d0,stroke:#15803d,color:#000
    classDef tex fill:#bae6fd,stroke:#0369a1,color:#000
    classDef cache fill:#fde68a,stroke:#b45309,color:#000
```

The texture logic operates at 0.75 V and the cache at 0.85 V when active. In this design the interfaces require level conversion in both directions. A combined enable level shifter can also clamp an output when the driver loses power and a receiver stays live. The response-valid clamp is zero so an off block cannot announce a new response.

### 16.2 What survives each state

| State | Texture logic | Cache | Required behavior |
|---|---|---|---|
| `RUN` | 0.75 V | 0.85 V | Requests and responses can transfer. |
| `TEX_GATED` | Off | 0.85 V | Texture outputs stay isolated. Cache state remains live. |
| `CACHE_RET` | Off | 0.65 V | Retained tag and control state survive. Data contents are unspecified. |
| `DEEP_OFF` | Off | Off | The cache reinitializes before new hits are allowed. |

The always-on island remains at 0.75 V in every row. A retained tag alone cannot authorize a hit when its data may have been lost. On wake the controller must invalidate such entries or block hits until refill and validation. This example assumes a read-only texture cache with a backing copy.

### 16.3 The last accepted transaction

Suppose the slice accepts request 41 and has returned all responses through 40. In this design, a sleep request while a read is outstanding must be denied. Power remains on and the response for 41 can still transfer. A later sleep request can succeed once the slice has stopped accepting new work and the outstanding count reaches zero.

An idle sleep test never creates this overlap. A transaction scoreboard that counts accepted requests and completed responses exposes the missing response. A sequence assertion on the outstanding count at sleep acceptance identifies the earlier control error.

### 16.4 Three failures with different signatures

| Defect | First distinguishing evidence | Repair |
|---|---|---|
| The response clamp draws power from the switched texture rail. | The implemented supply connection is wrong. The response-valid signal can become unknown when that rail falls. | Power the isolation cell and its control from a supply available throughout shutdown. Cell location alone cannot establish this. |
| `u_tag` is absent from the retention strategy. | An independently specified scoreboard sees a mismatch after `CACHE_RET`. A checker reading its expected set from the same UPF can miss the omission. | Restore the required tag and control state. Corrupt unretained data in the model to reveal any premature hit on wake. |
| The PMU acknowledges one cycle early. | The acknowledge appears with `outstanding == 1`, before the last response can transfer. The supply connections can all be correct. | Include pending responses in the stop condition and prevent new acceptance while committing to sleep. |

### 16.5 What closes the failure

For the lost transaction, the earliest failure is the premature acknowledge. A different clamp value cannot recover the missing data. The corrected controller must preserve request 41 across the collision, handle a canceled sleep request and resume after a legal shutdown. Structural checks still matter because a successful traffic test may never expose a wrongly connected supply.

At RTL the evidence concerns the power intent and sequence. After synthesis it includes the inserted isolation, level-shifting and retention cells. After routing it includes the actual supply connections, control paths and cell timing. The same observable transaction contract ties those checks together.

---

## Design check

Delay isolation, interrupt a save and release reset before restore. Check live outputs for corruption and compare retained contents across each legal wake sequence.

**Read next**

- [Gate-Level Sim and Emulation](../03_Frontend_RTL_and_Verification/13_Gate_Level_Sim_and_Emulation.md) (the PA-GLS runs of §13)
- [Formal Verification](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md) (the property and equivalence machinery §12 uses)
- [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) (what happens after the intent is proved correct)
- [Tapeout and Post-Silicon Bring-up](../07_Manufacturing_and_Bringup/03_Tapeout_and_Post_Silicon_Bringup.md) (the sequences that only silicon finds)

## Cross-references

- **Down the stack (what this page proves):** [UPF/CPF Power Intent](05_UPF_and_CPF_Power_Intent.md) — the language (§10), the simstate lattice and corruption semantics (§11), the PST as an artifact (§6), and successive refinement (§12); this page verifies all of it and re-derives none of it. [Power Gating, Retention and Wake Sequencing](07_Power_Gating_Retention_and_Wake_Sequencing.md) — what isolation, retention, and the power-up/down sequences are supposed to do, including clamp-value selection and rush-current staging. [Runtime Power Management and AVFS](08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md) — the PMU, its state machine, and the Q-/P-Channel quiescence handshake that §8 checks. [Low-Power Architecture and Domain Partitioning](03_Low_Power_Architecture_and_Domain_Partitioning.md) — where the domains being verified came from.
- **Sideways (the machinery this page uses):** [Assertions and Coverage](../03_Frontend_RTL_and_Verification/09_Assertions_and_Coverage.md) — SVA and functional coverage. [UVM Methodology](../03_Frontend_RTL_and_Verification/10_UVM_Methodology.md) — the agent/scoreboard structure of §4.3. [Verification Planning and Coverage Closure](../03_Frontend_RTL_and_Verification/11_Verification_Planning_and_Coverage_Closure.md) — how claims become a plan. [Formal Verification](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md) — the property checking and equivalence machinery of §§8.3, 9.1, and 13. [Gate-Level Sim and Emulation](../03_Frontend_RTL_and_Verification/13_Gate_Level_Sim_and_Emulation.md) — PA-GLS and the emulation flow of §14. [Lint, CDC, RDC Signoff](../03_Frontend_RTL_and_Verification/07_Lint_CDC_RDC_Signoff.md) — the neighbouring static-checking discipline, and the reset-domain crossings a power-gated block creates.
- **Up the stack (what comes after):** [RTL Low-Power Design and Coding](09_RTL_Low_Power_Design_and_Coding.md) — the design side of the same boundary; [operand isolation](09_RTL_Low_Power_Design_and_Coding.md) saves switching while a power-domain clamp protects a live receiver, and the liveness assertion of [09 §2.4](09_RTL_Low_Power_Design_and_Coding.md) is the block-level version of §12's `a_wakes`. [Low Power in CPU, GPU, and NPU](11_Low_Power_in_CPU_GPU_and_NPU.md) — the domain structures and power states that make each architecture's verification plan different. [Power Analysis and Signoff](06_Power_Analysis_and_Signoff.md) — what happens once the intent is proved correct. [Tapeout and Post-Silicon Bring-up](../07_Manufacturing_and_Bringup/03_Tapeout_and_Post_Silicon_Bringup.md) — the sequences only silicon finds.
- **Related questions** — [Power and Low-Power Questions](../interview_prep/02_Power_and_Low_Power_Questions.md), [Frontend RTL and Verification Questions](../interview_prep/03_Frontend_RTL_and_Verification_Questions.md), [Digital-IC Frontend Interview Bank](../interview_prep/10_Digital_IC_Frontend_Interview_Bank.md).

---

## References

1. IEEE Std 1801-2024, *IEEE Standard for Design and Verification of Low-Power, Energy-Aware Electronic Systems* (UPF 4.0). The current standard; 1801-2018 (UPF 3.1) remains the deployed baseline in many flows.
2. Accellera Systems Initiative, *Introduction of IEEE 1801-2024 (UPF 4.0)* workshop materials, 2025. Topics include retention modelling, value conversion methods, refinable macros, mixed-signal support.
3. M. Keating, D. Flynn, R. Aitken, A. Gibbons, K. Shi, *Low Power Methodology Manual: For System-on-Chip Design*, Springer, 2007. The isolation/retention/level-shifter contracts and the sequence definitions this page verifies.
4. P. Khondkar, *Low-Power Design and Power-Aware Verification*, Springer, 2018. Book-length treatment of the static/dynamic PA verification split, the check taxonomy of §3, and PA-GLS.
5. Siemens EDA, *Power Aware Simulation User's Manual* (Questa). Vendor documentation for corruption semantics, PA static checks, and the check/report structure of §3.2.
6. Synopsys, *A Unified Solution for End-to-End Low Power Verification* (white paper). The VC LP static-check classes, VCS NLP power-aware simulation, and power-aware equivalence of §13.
7. Verification Academy (Siemens EDA), *Power Aware Verification* course materials. The testbench architecture and coverage-model framing of §§4 and 11.
8. S. Sutherland and D. Mills, "Standard Gotchas: Subtleties in the Verilog and SystemVerilog Standards," DVCon. Background for the X-semantics reasoning in §10.
9. Accellera/DVCon, "Debug Challenges in Low-Power Design and Verification." The X-tracing procedure of §10.2 in its published form.
10. IEEE Std 1800, *SystemVerilog*. The assertion and coverage constructs used throughout §§5, 9, and 12.

---

← [Clock gating and operand isolation](09_RTL_Low_Power_Design_and_Coding.md) · [All chapters](../reference/Contents.md) · [Processor and accelerator power](11_Low_Power_in_CPU_GPU_and_NPU.md) →
