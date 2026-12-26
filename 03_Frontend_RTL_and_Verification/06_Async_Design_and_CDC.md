# Asynchronous Design and Clock-Domain Crossing

[Course](../Start_Here_Learning_Path.md) · [Section](00_Index.md) · [How the tools work](../Tool_Theory.md)

**A one-cycle pulse at 500 MHz enters a 100 MHz domain. Can a two-flop chain miss it?**

> **Prerequisites** · [Logic building blocks](../00_Fundamentals/02_Logic_Building_Blocks.md) (the cross-coupled pair as an unstable third equilibrium, the device-level MTBF law §4.4, and Gray-code encoding §7), [Data types and basics](02_Data_Types_and_Basics.md) (flops and `always` blocks).

---

## 0. The design problem

The destination samples only at its own edges. A short source pulse can rise and fall between two of them. If it changes near an edge, the first receiving flip-flop can also take longer than usual to resolve. These failures require different remedies.

## 1. Separate sampling risk from message delivery

For unrelated clocks, the designer cannot assume a safe phase at every crossing. Under a uniform phase model an isolated transition falls inside an aperture of width $T_a$ with probability approximately $T_a/T_{dst}$. An aperture violation can induce metastability. It does not imply the next stage will fail.

| What must arrive? | Starting structure | Condition to verify |
|---|---|---|
| A sustained level | Destination synchronizer (§3) | Stable long enough to sample, with adequate resolution time |
| Every event | Toggle with a spacing constraint or a handshake (§§6, 8) | Prove that two toggles cannot occur undetected between destination samples |
| Position in a sequence | Registered Gray pointer (§5) | Adjacent transitions, bounded bus skew and tolerance of skipped counts |
| An occasional word | Bundled-data handshake (§6) | Data settles before capture and stays stable until acknowledged |
| An ordered stream | Dual-clock FIFO (§7) | Pointer synchronization, capacity, flag behavior and reset agreement |

A low probability of metastability escaping the synchronizer says nothing about whether an event was sampled. Start with the delivery requirement, then size the synchronizer for the failure-rate budget.

---

## 2. Metastability and the MTBF model

Metastability is the flop's third equilibrium. A latch is two inverters in a loop; its two stable states (0 and 1) are separated by an unstable midpoint $V_m \approx V_{DD}/2$. A setup/hold violation leaves the internal node *near* $V_m$, and the loop's small-signal dynamics carry it away exponentially:

$$
\frac{dV}{dt} = \frac{V - V_m}{\tau} \;\;\Rightarrow\;\; V(t) = V_m + (V_0 - V_m)\,e^{\,t/\tau}
$$

where $V_0$ = initial node voltage at the sampling instant, $\tau$ = regeneration time constant of the cross-coupled pair (set by its small-signal gain–bandwidth; a few ps in modern nodes). The device-level derivation of this equation lives in [Logic building blocks §4.4](../00_Fundamentals/02_Logic_Building_Blocks.md); here we take it as given and build the *system* consequence.

**Resolution time is logarithmic in the perturbation.** The node is "resolved" once it swings a fixed $\Delta V_{logic}$ away from $V_m$:

$$
t_r = \tau \ln\!\left(\frac{\Delta V_{logic}}{|V_0 - V_m|}\right)
$$

The nearer the sample landed to $V_m$, the smaller $|V_0-V_m|$, and the longer resolution takes — with no upper bound. You cannot guarantee resolution by *any* fixed deadline; you can only make missing the deadline exponentially rare.

**The MTBF law.** A failure is a sample that is *still unresolved* after the time $t_r$ you allotted it. The effective input aperture that leads to such a failure shrinks exponentially with the resolution budget, $T_a(t_r) = T_0\,e^{-t_r/\tau}$. Multiplying by how often you sample and how often the source presents a violating edge gives the failure rate, and its reciprocal is the mean time between failures:

$$
\boxed{\;\text{MTBF} = \frac{e^{\,t_r/\tau}}{f_c\,f_d\,T_0}\;}
$$

where
- $t_r$ = resolution time budgeted before the value is used (s),
- $\tau$ = regeneration time constant of the synchronizer flop (s),
- $T_0$ = intrinsic metastability window — a technology constant (~fs) capturing the aperture width per $\tau$ of resolution,
- $f_c$ = destination (capture) clock frequency — how often you roll the dice,
- $f_d$ = rate of asynchronous transitions on the crossing signal — how often a violating edge is offered.

For fixed $t_r$, doubling the asynchronous transition rate halves the estimated MTBF. Adding resolution time $\Delta t$ multiplies it by $e^{\Delta t/\tau}$. Slowing the destination can improve both factors by reducing the sample rate and increasing the available settling time.

---

## 3. The synchronizer: buying resolution time exponentially

A two-flop synchronizer gives the first stage time to settle before the second samples it. Only the second output feeds functional logic.

```verilog
// Keep the first stage private to this chain.
reg [1:0] sync;

always @(posedge clk_dst or negedge rst_n)
    if (!rst_n) sync <= 2'b0;
    else        sync <= {sync[0], data_async};   // data_sync = sync[1]
```

![One possible outcome. The first stage resolves before the next sample. A late resolution can still reach the second stage.](../figures/timing/089-async-design-and-cdc.svg)

One possible outcome. The first stage resolves before the next sample. A late resolution can still reach the second stage.

The hatched interval represents uncertainty. An RTL simulator cannot predict the analog resolution time.

Check the implemented fanout and routing. Synchronizer attributes convey intent to particular tools. They cannot guarantee placement, timing or a settled sample.

Estimate the first stage’s budget by subtracting relevant clock-to-Q, setup, wiring, uncertainty and adverse skew from the available interval. Use characterized parameters and avoid double counting margins already in the cell model. For several stages add their actual available resolution intervals.

**Worked estimate.** Let $\tau=50$ ps, $T_0=100$ fs, $f_c=2$ GHz, $f_d=1$ GHz and $t_r=360$ ps. Then $e^{7.2}/(2\times10^5)$ s is about 6.7 ms. This is an illustrative parameter set. A further 400 ps of usable resolution multiplies that estimate by $e^8$, about 2,981. Use the implemented intervals, transition rates, characterized corners and aggregate product failure budget to choose depth.

---

## 4. The coherency problem: why one synchronizer cannot carry a bus

If a binary bus changes from `0111` to `1000`, independently sampled bits can assemble `0000` or `1111`. Neither was an offered word. Giving each bit more resolution time still leaves the sampling cycles unrelated.

Three common ways to preserve coherency follow.

- **Constrain the data so only one bit ever moves** → Gray code, for counters/pointers (§5).
- **Freeze the data and cross only a 1-bit control** → handshake, for arbitrary occasional transfers (§6).
- **Buffer the data and cross only the (Gray) pointers** → async FIFO, for streams (§7).

---

## 5. Gray code: coherency by construction

If one registered bit changes between neighboring codes, a sample spanning that transition can resolve to either neighbor. This argument requires that two different source transitions cannot overlap at the receiving bank.

Gray code is the encoding that gives every counter this property. With `gray = bin ^ (bin >> 1)` (so `gray[MSB] = bin[MSB]`), one increment flips one Gray bit:

```verilog
gray = bin ^ (bin >> 1);   // binary→Gray: adjacent counts differ in 1 bit
```

**Proof (one increment ⇒ one Gray-bit change).** Let $k$ be the position of the least-significant `0` in binary value $B$. Then $B\!+\!1$ flips bits $0..k$: bits $0..k{-}1$ go `1→0`, bit $k$ goes `0→1`, bits above $k$ are unchanged. Since $\text{gray}[i]=\text{bin}[i]\oplus\text{bin}[i{+}1]$:
- $i>k$: both operands unchanged ⇒ $\text{gray}[i]$ unchanged.
- $i=k$: $\text{bin}[k]$ flips, $\text{bin}[k{+}1]$ unchanged ⇒ $\text{gray}[k]$ **flips**.
- For $i<k$, both operands of the XOR flip. Complementing both leaves the XOR unchanged, including $i=k-1$ where the two bits toggle in opposite directions.

Only $\text{gray}[k]$ changes. ∎ (This encoding is developed further, with the FSM-encoding view, in [Logic building blocks §7](../00_Fundamentals/02_Logic_Building_Blocks.md).)

**Check the wrap and the wires.** Reflected Gray code also changes one bit from the maximum count back to zero over the full power-of-two range. Truncating that sequence can break adjacency. Register the encoded output, synchronize each bit and constrain inter-bit skew so successive source changes stay separated. A slower receiver may skip counts. See [bus skew constraints](https://docs.amd.com/r/en-US/ug903-vivado-using-constraints/About-Bus-Skew-Constraints).

---

## 6. Handshake: coherency by holding data still

The sender stores the word and asserts a request. After synchronizing the request, the receiver captures the held bus and returns an acknowledgment. The sender keeps the word stable until acknowledgment returns. For a four-phase protocol the sender then drops request and the receiver drops acknowledgment. Constrain the data path to settle before the earliest permitted capture. Both the data and control paths cross domains.

```verilog
// Coherency by construction: data_hold is frozen before req is raised,
// so when the destination sees req_sync it may sample data_hold directly.
if (start) begin data_hold <= data_in; req <= 1'b1; end   // src: freeze, request
// ... req --2FF--> req_sync (dst) ; ack --2FF--> ack_sync (src)
if (req_sync) begin data_out <= data_hold; ack <= 1'b1; end // dst: capture, ack
```

**4-phase (return-to-zero) vs 2-phase (toggle).** The version above is 4-phase: `req`↑, `ack`↑, `req`↓, `ack`↓ — four crossings, each ~2 destination cycles, so **~8–12 cycles per transfer**, but it is level-based and resets to a trivially safe all-zero state. The 2-phase variant encodes each transfer as an *edge* (toggle) of `req` and `ack`, halving crossings to two and roughly doubling throughput, at the cost of edge-detect logic on each side and no natural reset level.

**The trade-off is safety/simplicity vs throughput.** A handshake is the safest and lowest-area way to move an arbitrary word across domains, and it needs no memory. But it is fundamentally *serial*: the sender cannot launch word $n{+}1$ until the round trip for word $n$ completes, so throughput is one transfer per full req→ack→release latency — a few tens of megatransfers/s at GHz clocks regardless of how fast either domain runs. When the data is a *stream* rather than an occasional message, that round-trip latency is intolerable, and the answer is to stop paying it per word — the async FIFO.

---

## 7. The asynchronous FIFO: coherency at full throughput

A dual-clock FIFO overlaps transfers. The writer stores each accepted word in a dual-port memory and advances its local pointer. The reader consumes in order using its own clock. Each side synchronizes the other side’s registered Gray pointer and computes a conservative status flag. Check reset sequencing and pointer timing in both directions.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":26,"rankSpacing":40,"padding":10,"wrappingWidth":164,"diagramPadding":12}}}%%
flowchart TD
    subgraph WR["Write domain (wr_clk)"]
        WP["wr_ptr (bin)"] --> WG["→ Gray"]
        WF["full logic"]
    end
    subgraph RD["Read domain (rd_clk)"]
        RP["rd_ptr (bin)"] --> RG["→ Gray"]
        RE["empty logic"]
    end
    RAM["Dual-port RAM"]
    WG -->|2-FF sync| RE
    RG -->|2-FF sync| WF
    WP --> RAM
    RP --> RAM
```

**Pointer width = $\text{ADDR\_W}+1$.** The extra MSB is a *wrap bit* that distinguishes full from empty. A FIFO of $2^{\text{ADDR\_W}}$ entries is full and empty at the *same address*; with one extra bit, full and empty differ in whether the writer has lapped the reader.

**Empty (read domain).** Gray coding is a bijection, so equality of Gray words is equality of the underlying counts. The buffer is empty exactly when the reader has caught the writer:

$$
\text{empty} = \big(\text{rd\_gray} == \text{wr\_gray\_sync}\big)
$$

Because `wr_gray_sync` lags the true write pointer by the synchronizer latency, `empty` can only *over*-report (assert briefly when a word has just arrived) — it never claims data exists when it does not. The error is in the **safe** direction.

**Full (write domain).** The buffer is full when the writer is exactly one lap ahead: same low address bits, opposite wrap bit. In binary that is $\text{wr\_bin}[\text{MSB}]\neq\text{rd\_bin}[\text{MSB}]$ with all lower bits equal. Converting to Gray with the standard `gray[MSB]=bin[MSB]` convention makes the condition fall out as **the top two Gray bits inverted, all lower bits equal**:

$$
\text{full} = \big(\text{wr\_gray}[N{-}1{:}N{-}2] \neq \text{rd\_gray\_sync}[N{-}1{:}N{-}2]\big)\ \wedge\ \big(\text{wr\_gray}[N{-}3{:}0] == \text{rd\_gray\_sync}[N{-}3{:}0]\big)
$$

*Why the top two bits.* With opposite MSB but identical lower binary bits: $\text{gray}[N{-}1]=\text{bin}[N{-}1]$ differs (the wrap bit itself); $\text{gray}[N{-}2]=\text{bin}[N{-}2]\oplus\text{bin}[N{-}1]$ also flips because only $\text{bin}[N{-}1]$ changed; every $\text{gray}[i\le N{-}3]$ combines two *unchanged* lower bits and so is equal. Two bits differ, the rest match. (The commonly-cited "top two MSBs differ" is exactly this — provided you use `gray[MSB]=bin[MSB]`; deriving it with the wrong convention is what makes textbook proofs go in circles.) Like `empty`, `full` uses the lagged `rd_gray_sync`, so it can only *falsely assert* full, never falsely clear it — again the safe direction.

**Depth is a rate/burst problem, not a safety one.** Correctness never depends on depth; *throughput* does. If the writer bursts $B$ words at rate $f_{wr}$ into a reader draining at $f_{rd}<f_{wr}$, the occupancy climbs and the minimum depth to avoid stalling is

$$
D \;\gtrsim\; B\left(1 - \frac{f_{rd}}{f_{wr}}\right) + D_{sync}
$$

where $B$ = burst length (words), $f_{wr},f_{rd}$ = write/read throughputs, and $D_{sync}$ = the few entries of slack lost because the synchronized pointers lag by ~2–3 cycles each way (so `full`/`empty` react late). For sustained streams with matched average rates, depth covers only jitter and the synchronizer lag; for bursty producers it covers the burst. Round the result **up to a power of two** so the Gray wrap stays Hamming-1 (§5) — the reason a "depth = 12" custom Gray FIFO corrupts at its wrap point and a depth-16 one does not.

Each port can transfer at most one word per local edge in this design. The long-run rate is limited by the slower service rate, including full and empty stalls. The memory absorbs short mismatches. It cannot absorb a permanent rate imbalance.

### 7.1 The RTL: the composition made concrete

**The whole FIFO is five small synthesizable modules.** A top level wires them together; a dual-port RAM holds the data; one reusable 2-flop synchronizer (instanced twice) crosses each Gray pointer; and one pointer+flag block per domain generates a pointer and a flag. Each piece maps directly onto the block diagram above — every domain emits its own Gray pointer, receives the *other* domain's Gray pointer through a synchronizer, and produces one flag. `DEPTH` is a power of two, `ADDR_W = log2(DEPTH)`, and every pointer is `ADDR_W+1` bits wide: the extra wrap bit derived above.

Two pointers live in each domain, and the contrast between them is the entire trick. **The binary pointer indexes the RAM and performs the +1 arithmetic; the Gray pointer is a re-encoding of that same count used for nothing except crossing to the other domain.** They are never interchanged — the RAM is never addressed by Gray, and a synchronizer never carries binary — because only the Gray form is Hamming-1 per step and therefore safe to sample mid-flight (§5).

```systemverilog
// ---------------------------------------------------------------------------
// Top level: dual-clock async FIFO. DEPTH must be a power of two.
// ---------------------------------------------------------------------------
module async_fifo #(
    parameter int WIDTH  = 8,
    parameter int DEPTH  = 16,
    parameter int ADDR_W = 4          // ADDR_W = log2(DEPTH); pointers are ADDR_W+1 bits
) (
    // write domain
    input  logic             wr_clk,
    input  logic             wr_rst_n,
    input  logic             wr_en,
    input  logic [WIDTH-1:0] wr_data,
    output logic             full,
    // read domain
    input  logic             rd_clk,
    input  logic             rd_rst_n,
    input  logic             rd_en,
    output logic [WIDTH-1:0] rd_data,
    output logic             empty
);
    logic [ADDR_W:0]   wr_gray, rd_gray;          // (ADDR_W+1)-bit Gray pointers
    logic [ADDR_W:0]   wr_gray_sync, rd_gray_sync; // each crossed by a 2-FF sync
    logic [ADDR_W-1:0] wr_addr, rd_addr;          // ADDR_W-bit RAM addresses

    // cross the write Gray pointer into the read domain
    sync_2ff #(.WIDTH(ADDR_W+1)) u_sync_w2r (
        .clk(rd_clk), .rst_n(rd_rst_n), .d(wr_gray), .q(wr_gray_sync));

    // cross the read Gray pointer into the write domain
    sync_2ff #(.WIDTH(ADDR_W+1)) u_sync_r2w (
        .clk(wr_clk), .rst_n(wr_rst_n), .d(rd_gray), .q(rd_gray_sync));

    // write pointer + full flag (write domain)
    wptr_full #(.ADDR_W(ADDR_W)) u_wptr (
        .wr_clk(wr_clk), .wr_rst_n(wr_rst_n), .wr_en(wr_en),
        .rd_gray_sync(rd_gray_sync),
        .wr_gray(wr_gray), .wr_addr(wr_addr), .full(full));

    // read pointer + empty flag (read domain)
    rptr_empty #(.ADDR_W(ADDR_W)) u_rptr (
        .rd_clk(rd_clk), .rd_rst_n(rd_rst_n), .rd_en(rd_en),
        .wr_gray_sync(wr_gray_sync),
        .rd_gray(rd_gray), .rd_addr(rd_addr), .empty(empty));

    // dual-port RAM: write port on wr_clk, read port on rd_clk
    fifo_mem #(.WIDTH(WIDTH), .DEPTH(DEPTH), .ADDR_W(ADDR_W)) u_mem (
        .wr_clk(wr_clk), .wr_en(wr_en & ~full), .wr_addr(wr_addr), .wr_data(wr_data),
        .rd_clk(rd_clk), .rd_en(rd_en & ~empty), .rd_addr(rd_addr), .rd_data(rd_data));
endmodule

// ---------------------------------------------------------------------------
// N-bit 2-flop synchronizer (one instance per crossed Gray pointer).
// ---------------------------------------------------------------------------
module sync_2ff #(
    parameter int WIDTH = 5
) (
    input  logic             clk,
    input  logic             rst_n,
    input  logic [WIDTH-1:0] d,     // Gray pointer from the other domain
    output logic [WIDTH-1:0] q      // synchronized into this domain
);
    logic [WIDTH-1:0] meta;         // first (sacrificial) stage
    always_ff @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            meta <= '0;
            q    <= '0;
        end else begin
            meta <= d;              // may go metastable
            q    <= meta;           // settled one clock later
        end
endmodule

// ---------------------------------------------------------------------------
// Dual-port RAM: synchronous write on wr_clk, synchronous read on rd_clk.
// Read data is registered, so a word requested when empty is low appears on
// rd_data one rd_clk edge later (standard-FIFO read latency).
// ---------------------------------------------------------------------------
module fifo_mem #(
    parameter int WIDTH  = 8,
    parameter int DEPTH  = 16,
    parameter int ADDR_W = 4
) (
    input  logic              wr_clk,
    input  logic              wr_en,       // already gated with ~full by the top
    input  logic [ADDR_W-1:0] wr_addr,
    input  logic [WIDTH-1:0]  wr_data,
    input  logic              rd_clk,
    input  logic              rd_en,        // already gated with ~empty by the top
    input  logic [ADDR_W-1:0] rd_addr,
    output logic [WIDTH-1:0]  rd_data
);
    logic [WIDTH-1:0] mem [0:DEPTH-1];       // the storage array (a reg array)
    always_ff @(posedge wr_clk)
        if (wr_en) mem[wr_addr] <= wr_data;  // write port
    always_ff @(posedge rd_clk)
        if (rd_en) rd_data <= mem[rd_addr];  // read port
endmodule

// ---------------------------------------------------------------------------
// Write pointer + full flag (write domain).
// Binary pointer indexes the RAM and does the arithmetic; Gray pointer only
// ever crosses to the read domain. full = writer exactly one lap ahead.
// ---------------------------------------------------------------------------
module wptr_full #(
    parameter int ADDR_W = 4
) (
    input  logic              wr_clk,
    input  logic              wr_rst_n,
    input  logic              wr_en,
    input  logic [ADDR_W:0]   rd_gray_sync,  // read Gray ptr synced into wr domain
    output logic [ADDR_W:0]   wr_gray,        // write Gray ptr (to reader)
    output logic [ADDR_W-1:0] wr_addr,        // RAM write address (low bits)
    output logic              full
);
    logic [ADDR_W:0] wr_bin;                  // (ADDR_W+1)-bit binary pointer
    logic [ADDR_W:0] wr_bin_next, wr_gray_next;

    always_ff @(posedge wr_clk or negedge wr_rst_n)
        if (!wr_rst_n) begin
            wr_bin  <= '0;
            wr_gray <= '0;
        end else begin
            wr_bin  <= wr_bin_next;
            wr_gray <= wr_gray_next;
        end

    assign wr_addr      = wr_bin[ADDR_W-1:0];
    assign wr_bin_next  = wr_bin + (wr_en & ~full);
    assign wr_gray_next = (wr_bin_next >> 1) ^ wr_bin_next;   // binary -> Gray

    // full when next write Gray == read Gray with top TWO bits inverted (ADDR_W>=2)
    always_ff @(posedge wr_clk or negedge wr_rst_n)
        if (!wr_rst_n) full <= 1'b0;
        else           full <= (wr_gray_next ==
                                {~rd_gray_sync[ADDR_W:ADDR_W-1], rd_gray_sync[ADDR_W-2:0]});
endmodule

// ---------------------------------------------------------------------------
// Read pointer + empty flag (read domain).
// empty = reader has caught the writer (Gray pointers equal).
// ---------------------------------------------------------------------------
module rptr_empty #(
    parameter int ADDR_W = 4
) (
    input  logic              rd_clk,
    input  logic              rd_rst_n,
    input  logic              rd_en,
    input  logic [ADDR_W:0]   wr_gray_sync,  // write Gray ptr synced into rd domain
    output logic [ADDR_W:0]   rd_gray,        // read Gray ptr (to writer)
    output logic [ADDR_W-1:0] rd_addr,        // RAM read address (low bits)
    output logic              empty
);
    logic [ADDR_W:0] rd_bin;                  // (ADDR_W+1)-bit binary pointer
    logic [ADDR_W:0] rd_bin_next, rd_gray_next;

    always_ff @(posedge rd_clk or negedge rd_rst_n)
        if (!rd_rst_n) begin
            rd_bin  <= '0;
            rd_gray <= '0;
        end else begin
            rd_bin  <= rd_bin_next;
            rd_gray <= rd_gray_next;
        end

    assign rd_addr      = rd_bin[ADDR_W-1:0];
    assign rd_bin_next  = rd_bin + (rd_en & ~empty);
    assign rd_gray_next = (rd_bin_next >> 1) ^ rd_bin_next;   // binary -> Gray

    always_ff @(posedge rd_clk or negedge rd_rst_n)
        if (!rd_rst_n) empty <= 1'b1;
        else           empty <= (rd_gray_next == wr_gray_sync);
endmodule
```

**Why `full` and `empty` are not symmetric — the one confusable pair here.** Both are Gray comparisons against a *synchronized* (therefore lagging) pointer, so both err only in the safe direction; but they are computed differently and in opposite domains. **`empty` is plain Gray equality** — `rd_gray_next == wr_gray_sync`, in the read domain: the reader has drawn level with the writer on the *same* lap. **`full` is Gray equality with the top two bits inverted** — `wr_gray_next == {~rd_gray_sync top two, rest}`, in the write domain: the writer is one lap ahead at the same slot. The inverted top two bits *are* the wrap bit expressed in Gray (the derivation above): empty is "same lap, same slot," full is "next lap, same slot." Confusing the two — using plain equality for `full` — is the classic bug that makes a FIFO report full one lap early or never.

**Read-latency note.** The read port is registered on `rd_clk`, so a word requested while `empty` is low lands on `rd_data` one read-clock edge later (standard-FIFO timing). Deleting the read register and using a combinational read — `assign rd_data = mem[rd_addr];` — instead gives first-word-fall-through (data already present when `empty` falls), trading the register for a combinational RAM read path. Either is correct; they differ only in when `rd_data` is valid relative to `rd_en`.

---

## 8. Pulse and toggle synchronizers

A 2-FF synchronizer transports a *level*. It cannot reliably transport a *pulse*: a single-cycle strobe in a fast source domain may be narrower than the destination period and fall entirely between two capture edges — sampled as a constant 0, the event silently lost. The fix is to convert the event into something a synchronizer *can* carry, a level, and regenerate the pulse on the far side:

```verilog
// src: each pulse flips a level (a toggle) that a synchronizer can carry
if (pulse_in) toggle <= ~toggle;
// dst: 2-FF sync the toggle, then edge-detect to regenerate a 1-cycle pulse
pulse_out = toggle_sync ^ toggle_sync_d;   // XOR of sync'd toggle vs its delay
```

The toggle level persists until the next event, so the destination cannot miss it; XOR-ing the synchronized toggle against a one-cycle-delayed copy emits exactly one destination-domain pulse per source event.

**Event spacing matters.** Each toggle must persist long enough for a destination sample despite phase uncertainty. Two toggles between samples can cancel. Derive a minimum interval from the source and destination clocks and margins, or wait for acknowledgment. Use a FIFO for bursts that exceed this rate.

---

## 9. Reset-domain crossing and the reset synchronizer

Reset is a CDC signal too, and it fails in a way that is invisible until silicon: an asynchronous reset release that violates a flop's recovery/removal window drives it *metastable coming out of reset*, and if different flops in a domain then leave reset on different cycles, the state machine boots into an inconsistent state and hangs. (A real 1-in-1000 boot hang traced to a reset crossing with no synchronizer — §10.) The canonical answer is **assert asynchronously, deassert synchronously**.

**What a reset synchronizer is, plainly.** It is a 2-FF synchronizer (§3) applied to the reset net, with the data input hard-wired to `1`. Both flops take the raw asynchronous reset as their *asynchronous clear*, so pulling reset low clears the whole chain **immediately, clock or no clock** (async assert); when reset releases, a `1` walks up the chain one clock edge at a time, so the output reset releases two edges later and every flop in the domain leaves reset on that **one common edge** (sync deassert). The first flop absorbs any recovery/removal metastability on the release exactly as FF1 absorbs setup/hold metastability in an ordinary data synchronizer — nothing downstream sees the unresolved node.

```systemverilog
// Reset synchronizer: a short flop chain whose data input is tied to 1 and
// whose asynchronous clear is the raw reset. Assert is async (reset low clears
// every stage immediately, clock or no clock); deassert is sync (a 1 walks up
// the chain, so the output releases STAGES edges later and every downstream
// flop leaves reset on one common edge).
module reset_sync #(
    parameter int STAGES = 2
) (
    input  logic clk,
    input  logic async_rst_n,   // active-low async reset in
    output logic sync_rst_n     // active-low reset out (async assert, sync deassert)
);
    logic [STAGES-1:0] rst_pipe;
    always_ff @(posedge clk or negedge async_rst_n)
        if (!async_rst_n) rst_pipe <= '0;                        // async assert
        else              rst_pipe <= {rst_pipe[STAGES-2:0], 1'b1}; // sync release
    assign sync_rst_n = rst_pipe[STAGES-1];
endmodule
```

- **Assert must be async** so reset takes effect even at power-on when the clock has not yet started — a synchronous-only reset could never be captured with a dead clock.
- **Deassert must be sync** so every flop in the domain exits reset on one common edge, eliminating the recovery/removal race and the metastable-exit it causes.

**Reset-domain crossing (RDC)** is then the discipline of giving *each* clock domain its own reset synchronizer off the common async source, so assertion is simultaneous but each domain's *release* is aligned to its own clock. When one domain must come out of reset before another (producer before consumer), chain the synchronizers so release order is guaranteed. The exhaustive static checking of these crossings belongs to [Lint, CDC, and RDC signoff §4](07_Lint_CDC_RDC_Signoff.md).

---

## 10. Special crossings: voltage domains and verification

**Voltage-domain crossing (level shifters).** A signal leaving a low-$V_{DD}$ island for a high-$V_{DD}$ one needs its swing translated or the receiver never sees a valid high. Low→high is the easy direction (a cross-coupled-PMOS shifter latches the boosted level); high→low needs current-limiting to protect thin-oxide devices; an *enable* level shifter doubles as an isolation cell, clamping the output to a safe value when a power-gated source is off. The one rule that interacts with CDC: **if a crossing changes both voltage and clock, shift first, then synchronize** — order is source FF → level shifter → 2-FF synchronizer → destination logic, so metastability is resolved at the correct, final voltage.

**Complementary checks.** RTL simulation can reveal missed pulses and handshake bugs, but digital flops do not model analog resolution. Check crossing structure, exercise protocol assertions, validate physical delay and skew constraints and budget the probability of metastability escaping each chain.

---

## What a crossing checker can infer

The checker groups sequential elements by clock and reset relationships, traces paths across groups and recognizes allowed structures. A structural match cannot infer the minimum spacing of events or prove the producer holds a data bus long enough.

**Try it.** Send two source toggles between destination samples. The receiving chain may see no change. Require a spacing assumption with a check, or use an acknowledged transfer. Examine the first-stage fanout and the physical timing between synchronizer stages.

## Estimates and design rules

| Quantity | Typical | Note / driver |
|---|---|---|
| MTBF law | $e^{t_r/\tau}/(f_c f_d T_0)$ | exponential in $t_r$, linear in everything else (§2) |
| Regeneration $\tau$ | 8–12 ps (N5) · ~50 ps (28 nm) | sets per-stage MTBF exponent (§3) |
| Intrinsic window $T_0$ | ~10–100 fs | technology constant, from characterization |
| MTBF multiplier | $e^{\Delta t/\tau}$ | Use the extra usable settling time, including routing and clock margins |
| Synchronizer depth | Start with two stages for a level | Size from characterized MTBF, available time and the system budget (§3) |
| Synchronizer latency | 2–3 dest cycles | the price of resolution time (§3) |
| Two-stage MTBF | Cell and workload dependent | Derive it for the characterized corner and input transition rate (§3) |
| Handshake throughput | 1 per ~8–12 cyc (4-phase) · ~4–6 (2-phase) | round-trip bound; safe, low area (§6) |
| Async FIFO throughput | ~1 word/cycle sustained | decoupled; costs a dual-port RAM (§7) |
| FIFO pointer width | $\lceil\log_2 \text{depth}\rceil + 1$ | extra MSB distinguishes full from empty (§7) |
| FIFO depth | power of two | preserves Gray wrap; sized by burst, not safety (§7) |
| Reset discipline | async assert / sync deassert | avoids recovery/removal metastable-exit (§9) |
| Level-shifter delay | 20–80 ps | must sit in the STA path; shift *before* sync (§10) |

---

## Worked problems

**1 — Choosing depth.** Using §3’s illustrative parameters and a target of $10^9$ years, the required resolution time is at least $50\,\mathrm{ps}\times\ln(3.156\times10^{16}\times2\times10^5)\approx2.51$ ns. If the first stage contributes 360 ps and each extra stage contributes 400 ps, six extra stages are needed beyond the initial pair. Recompute from the implementation’s actual timing and characterized model.

**2 — Sizing a FIFO.** A camera offers 256 pixels at 600 MHz while a receiver drains at 400 MHz. With continuous service from the start, the fluid estimate is 256 × (1 − 400/600) ≈ 85.3 queued pixels. Round up, add four illustrative entries for delayed status and choose 128 for a power-of-two implementation. A shallower buffer must stall the source or use an explicit loss policy. Verify the maximum backlog on discrete edges including start-up and service gaps.

**3 — Sustained rate.** A four-phase transfer taking 10 ns carries 100 million words per second. An 800 MHz receiver can accept up to eight times that rate at one word per cycle. A dual-clock FIFO can approach the receiver limit, but even it must eventually backpressure an uninterrupted 1 GHz producer.

---

## Design check

The pulse lasts 2 ns between destination edges 10 ns apart. It can be missed entirely. Use an acknowledged event transfer when spacing cannot be guaranteed.

**Read next**

- [Lint, CDC, and RDC signoff](07_Lint_CDC_RDC_Signoff.md) (proving every crossing in a real design is correct)
- [Clock division and switching](04_Clock_Division_and_Switching.md) (glitch-free clock muxing — a cousin problem)
- [PLL, DLL, and clock distribution](05_PLL_DLL_and_Clock_Distribution.md) (where the independent clocks come from)

## Cross-references

- **Down the stack (what CDC is built from):** [Logic building blocks](../00_Fundamentals/02_Logic_Building_Blocks.md) — the cross-coupled pair as an unstable equilibrium and the device-level MTBF law (§4.4), and Gray-code encoding (§7), both of which this page applies rather than re-derives; [CMOS fundamentals](../00_Fundamentals/01_CMOS_Fundamentals.md) — the transistor behaviour behind $\tau$ and level shifters.
- **Up the stack (what builds on it):** [Lint, CDC, and RDC signoff](07_Lint_CDC_RDC_Signoff.md) — the static/formal proof that every crossing in a design uses these structures correctly (owns verification; this page owns the design); [Clock division and switching](04_Clock_Division_and_Switching.md) — glitch-free clock muxing, the same "unrelated edges" hazard in the clock rather than the data path; [PLL, DLL, and clock distribution](05_PLL_DLL_and_Clock_Distribution.md) — the origin of the independent clocks and the skew that sets $t_r$.
- **Adjacent:** [Data types and basics](02_Data_Types_and_Basics.md) — the RTL flop/`always` semantics used in every fragment here.

---

## References

1. Ginosar, R., "Metastability and Synchronizers: A Tutorial," *IEEE Design & Test of Computers*, 28(5), 2011. The MTBF derivation and synchronizer-depth analysis of §2–§3.
2. Cummings, C.E., "Simulation and Synthesis Techniques for Asynchronous FIFO Design," *SNUG*, 2002. The Gray-pointer async FIFO and full/empty derivation of §7.
3. Cummings, C.E., "Clock Domain Crossing (CDC) Design & Verification Techniques Using SystemVerilog," *SNUG*, 2008. The bus-coherency, handshake, and MUX-recirculation techniques of §4–§6.
4. Kinniment, D.J., *Synchronization and Arbitration in Digital Systems*, Wiley, 2007. Metastability physics and multi-stage synchronizers.
5. Dally, W.J. and Poulton, J.W., *Digital Systems Engineering*, Cambridge University Press, 1998. Ch. on synchronization and the resolution-time model.

---

⬅ prev [Clock Generation and Distribution](05_PLL_DLL_and_Clock_Distribution.md) · [Section Index](00_Index.md) · [Root Index](../Index.md) · next ➡ [Lint, CDC, and RDC Signoff](07_Lint_CDC_RDC_Signoff.md)
