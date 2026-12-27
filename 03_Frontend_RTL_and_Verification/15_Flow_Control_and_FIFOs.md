# Flow Control and FIFOs — Valid/Ready, Skid Buffers, and Queues

[Home](../README.md) · [All chapters](../reference/Contents.md) · [RTL and verification](00_Index.md) · [Glossary](../reference/Glossary.md)

**A holds the output while the receiver stalls and B arrives. Where can B go without a backward combinational path?**

> **Scope** · Single-clock ready/valid links. Section 4 introduces the separate checks needed for asynchronous FIFOs.
> **Prerequisites** · [RTL Design Patterns](14_RTL_Design_Patterns.md) (FSM and datapath patterns this composes), [Logic Building Blocks](../00_Fundamentals/02_Logic_Building_Blocks.md) (the flip-flop, register, counter, and memory array these queues are built from).

---

## 0. The design problem

A producer offers A, then B. The consumer stalls while A is waiting. If the link accepts B, it must store both words. If it refuses B, the producer must hold it. This distinction between *offered* and *accepted* data determines every buffer size in this chapter.

| Pressure | Structure | What it buys | Section |
|---|---|---|---|
| Two blocks must agree per-transfer, either may stall | valid/ready handshake | correctness under arbitrary rate mismatch | §1 |
| The `ready` (back-pressure) wire fails timing across a block | skid buffer / register slice | register `ready` **without** losing throughput | §2 |
| Producer and consumer rates differ over time (same clock) | synchronous FIFO | absorb bursts, decouple rates, hold data | §3 |
| Producer and consumer on **different** clocks | asynchronous FIFO | rate decoupling *across* a clock boundary | §4 → [06](06_Async_Design_and_CDC.md) |
| The round-trip `ready` latency over a long link is too slow | credit-based flow control | stream over a pipelined link with no per-word round trip | §5 |
| A whole pipeline must stall coherently | valid/ready + skid buffers composed | stalls ripple one stage per cycle, no drops | §6 |

A reference queue records words only when the input handshake succeeds. Each output handshake must remove exactly the oldest accepted word. This rule is independent of the buffer’s internal pointers and catches loss, duplication and reordering.

---

## 1. The valid/ready handshake

Sample the interface just before the rising edge. Count a transfer if and only if `valid && ready`. During a stall, the source holds its offer. The receiver can withhold readiness. Eventual delivery requires that it eventually accept.

![A transfers once, B waits through two stalls and transfers once.](../figures/timing/offer.svg)

**Progress and timing are separate checks.** A sender that waits for readiness and a receiver that waits for an offer can deadlock, even if both use registers. A separate timing hazard arises when combinational dependencies close a loop. For a local elastic link a one-way combinational path can be useful if it is acyclic and timed. AXI interfaces additionally prohibit combinational input-to-output paths. See [ready/valid design rules](https://fpgacpu.ca/fpga/handshake.html).

The producer below loads another word when empty or when its current word transfers. The receiver toggles readiness to force a stall every other cycle. Check the accepted sequence, ignoring the idle edges.

```systemverilog
// ---------------------------------------------------------------------------
// Valid/ready producer. Presents an incrementing payload and HOLDS valid+data
// until the transfer is accepted. valid is a registered output and never
// depends combinationally on ready -> full throughput (one word/cycle) is
// possible when the consumer keeps ready high.
// ---------------------------------------------------------------------------
module vr_producer #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst_n,
    output logic             valid,
    output logic [WIDTH-1:0] data,
    input  logic             ready
);
    logic [WIDTH-1:0] count;
    wire accept = valid & ready;              // transfer happens this cycle

    always_ff @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            valid <= 1'b0;
            data  <= '0;
            count <= '0;
        end else if (!valid || accept) begin
            // load the next word only when the current one is (or was) taken;
            // otherwise hold valid+data stable -> the two-sided contract.
            valid <= 1'b1;                     // producer always has work here
            data  <= count;
            count <= count + 1'b1;
        end
endmodule

// ---------------------------------------------------------------------------
// Valid/ready consumer. Asserts ready from a registered throttle (never a
// combinational function of valid) and captures data on an accepted beat.
// ready toggling models downstream back-pressure.
// ---------------------------------------------------------------------------
module vr_consumer #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst_n,
    input  logic             valid,
    input  logic [WIDTH-1:0] data,
    output logic             ready,
    output logic [WIDTH-1:0] rx_data,
    output logic             rx_valid
);
    logic throttle;
    assign ready = throttle;                  // registered ready, no comb path

    always_ff @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            throttle <= 1'b1;
            rx_data  <= '0;
            rx_valid <= 1'b0;
        end else begin
            throttle <= ~throttle;            // 1-in-2 back-pressure
            rx_valid <= valid & ready;        // a beat occurred
            if (valid & ready) rx_data <= data;
        end
endmodule
```

**Test the boundary.** Hold the receiver stalled for three edges. Check that the producer presents an unchanged word throughout the stall. On release count that word exactly once.

## 2. Skid buffer / register slice

A one-slot stage that accepts only when empty alternates accept and emit, even with a continuously ready consumer. It is safe at half rate. A one-slot elastic stage using `s_ready = !full || m_ready` can replace a departing word immediately, but extends the backward combinational path.

To cut that path while sustaining one beat per cycle in steady flow, give the stage a second slot. When the output stalls with A present, store the newly accepted B in the spill slot. When A departs, B advances. This implementation refuses a simultaneous refill on the first drain from full.

![The output and spill slots across a stall, drain and replacement](../figures/timing/buffer.svg)

The input sees `s_ready = ~skid_valid`. Because `skid_valid` is registered, a change in downstream readiness cannot propagate through the entire stage in the same cycle.

```systemverilog
// ---------------------------------------------------------------------------
// Skid buffer / register slice (2 entries). Registers BOTH the forward path
// (m_valid/m_data) and the back-pressure (s_ready), so no combinational path
// runs from m_ready to s_ready across the block -- yet it still sustains one
// transfer per cycle. The second (skid) slot catches the word that arrives in
// the same cycle the output stalls. An empty-only one-slot design would
// have to refuse this word.
// ---------------------------------------------------------------------------
module skid_buffer #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst_n,
    // upstream (this block is the sink)
    input  logic             s_valid,
    input  logic [WIDTH-1:0] s_data,
    output logic             s_ready,
    // downstream (this block is the source)
    output logic             m_valid,
    output logic [WIDTH-1:0] m_data,
    input  logic             m_ready
);
    logic             skid_valid;             // 2nd (spill) slot occupied?
    logic [WIDTH-1:0] skid_data;
    logic             m_valid_r;              // output-register slot
    logic [WIDTH-1:0] m_data_r;

    assign s_ready = ~skid_valid;             // registered: ready iff spill empty
    assign m_valid = m_valid_r;
    assign m_data  = m_data_r;

    wire s_beat = s_valid & s_ready;          // upstream word accepted

    always_ff @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            skid_valid <= 1'b0; skid_data <= '0;
            m_valid_r  <= 1'b0; m_data_r  <= '0;
        end else begin
            // output register: reload when it is empty or draining this cycle,
            // preferring the older (skid) word over the incoming word.
            if (!m_valid_r || m_ready) begin
                if (skid_valid) begin
                    m_valid_r <= 1'b1;   m_data_r <= skid_data;
                end else begin
                    m_valid_r <= s_beat; m_data_r <= s_data;
                end
            end
            // spill slot: fill it when a word arrives into a full, stalled
            // output; free it once its content moves into the output register.
            if (s_beat && m_valid_r && !m_ready && !skid_valid) begin
                skid_valid <= 1'b1; skid_data <= s_data;
            end else if (skid_valid && (!m_valid_r || m_ready)) begin
                skid_valid <= 1'b0;
            end
        end
endmodule
```

The naive single register, shown here only as the contrast, registers `ready` the cheap way and pays for it in throughput:

```systemverilog
// ---------------------------------------------------------------------------
// Plain single-entry register slice -- the WRONG fix. It also registers ready
// (s_ready = ~m_valid_r, no comb path), but with only ONE slot it must refuse
// a new word in any cycle it still holds one. Under sustained flow it accepts
// on one cycle and emits on the next: at most one transfer every TWO cycles,
// i.e. 50% throughput. The skid buffer's second slot is exactly what removes
// this bubble.
// ---------------------------------------------------------------------------
module reg_slice #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst_n,
    input  logic             s_valid,
    input  logic [WIDTH-1:0] s_data,
    output logic             s_ready,
    output logic             m_valid,
    output logic [WIDTH-1:0] m_data,
    input  logic             m_ready
);
    logic             m_valid_r;
    logic [WIDTH-1:0] m_data_r;

    assign m_valid = m_valid_r;
    assign m_data  = m_data_r;
    assign s_ready = ~m_valid_r;              // accept only when empty

    always_ff @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            m_valid_r <= 1'b0; m_data_r <= '0;
        end else if (s_valid & s_ready) begin
            m_valid_r <= 1'b1; m_data_r <= s_data;   // fill
        end else if (m_valid_r & m_ready) begin
            m_valid_r <= 1'b0;                        // emit, go empty
        end
endmodule
```

**Expected throughput.** Starting empty with both ends continuously active, the first 100 active edges contain 99 output transfers. The steady rate approaches one per cycle. The empty-only design accepts on odd edges and emits on even edges.

---

## 3. Synchronous FIFO

**Plainly: a synchronous FIFO is a single-clock queue that decouples a producer and consumer whose instantaneous rates differ.** Both sides share one clock, so there is no metastability to manage (that is §4); the FIFO's only job is to *store* words the consumer is not yet ready for and hand them back in order, turning a rate mismatch into a depth requirement instead of a dropped word.

The structure is a memory array plus two pointers. The write side stores `wr_data` at `mem[wr_ptr]` and advances `wr_ptr`; the read side returns `mem[rd_ptr]` and advances `rd_ptr`. Correctness rests on two flags:

- **`empty`** = pointers equal (reader has caught the writer) — block reads.
- **`full`**  = writer has lapped the reader — block writes.

To distinguish full from empty (which both make the low address bits equal) each pointer carries **one extra MSB, a wrap bit**: pointer width is $\lceil\log_2 \text{DEPTH}\rceil + 1$. Equal pointers *including* the wrap bit means empty; equal low bits but *opposite* wrap bit means full. Occupancy is the pointer difference, $\text{count}=\text{wr\_ptr}-\text{rd\_ptr}$, which also drives the **almost-full / almost-empty** threshold flags that let control logic react a few entries early (deassert an upstream request before the FIFO truly fills, prefetch before it truly drains). `DEPTH` is a power of two so the pointers wrap naturally.

```mermaid
%%{init: {"flowchart":{"nodeSpacing":20,"rankSpacing":34,"padding":6,"wrappingWidth":125,"diagramPadding":12,"curve":"linear"}}}%%
flowchart TD
    subgraph WR["Write side (clk)"]
        WEN["wr_en and not full"] --> WP["wr_ptr = wrap bit plus addr"]
        WP --> WA["addr = wr_ptr low bits"]
    end
    subgraph RD["Read side (clk)"]
        REN["rd_en and not empty"] --> RP["rd_ptr = wrap bit plus addr"]
        RP --> RA["addr = rd_ptr low bits"]
    end
    MEM["mem array, dual-port"]
    WA --> MEM
    RA --> MEM
    WP --> CMP["compare pointers"]
    RP --> CMP
    CMP --> EF["empty = all bits equal"]
    CMP --> FF["full = wrap differs, low bits equal"]
    CMP --> CNT["count = wr_ptr minus rd_ptr"]
    CNT --> TH["almost_full and almost_empty"]
```

```systemverilog
// ---------------------------------------------------------------------------
// Single-clock (synchronous) FIFO. Decouples a producer and consumer that run
// on the SAME clock but at different instantaneous rates. DEPTH is a power of
// two; pointers carry one extra wrap bit so full and empty are distinguishable
// at the same address. Threshold flags almost_full / almost_empty let control
// logic react a few entries early.
//
// The FWFT parameter selects the read style -- this is the ONLY difference
// between first-word-fall-through and a standard registered-read FIFO:
//   FWFT=1 : rd_data is combinational, so the head word is already on rd_data
//            the cycle empty falls (pop = "advance", data was already valid).
//   FWFT=0 : rd_data is registered, so it appears one clock AFTER rd_en
//            (pop = "request", data valid next cycle).
// ---------------------------------------------------------------------------
module sync_fifo #(
    parameter int WIDTH     = 8,
    parameter int DEPTH     = 16,          // power of two
    parameter bit FWFT      = 1'b0,        // 1 = first-word-fall-through
    parameter int AF_THRESH = DEPTH - 2,   // almost_full  at occupancy >= this
    parameter int AE_THRESH = 2            // almost_empty at occupancy <= this
) (
    input  logic             clk,
    input  logic             rst_n,
    // write side
    input  logic             wr_en,
    input  logic [WIDTH-1:0] wr_data,
    output logic             full,
    output logic             almost_full,
    // read side
    input  logic             rd_en,
    output logic [WIDTH-1:0] rd_data,
    output logic             empty,
    output logic             almost_empty
);
    localparam int AW = $clog2(DEPTH);

    logic [WIDTH-1:0] mem [0:DEPTH-1];
    logic [AW:0]      wr_ptr, rd_ptr;      // AW+1 bits: extra MSB = wrap bit
    logic [AW:0]      count;               // live occupancy 0..DEPTH

    wire do_wr = wr_en & ~full;            // gated: never write when full
    wire do_rd = rd_en & ~empty;           // gated: never read when empty

    always_ff @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            wr_ptr <= '0;
            rd_ptr <= '0;
        end else begin
            if (do_wr) begin
                mem[wr_ptr[AW-1:0]] <= wr_data;
                wr_ptr <= wr_ptr + 1'b1;
            end
            if (do_rd)
                rd_ptr <= rd_ptr + 1'b1;
        end

    assign count = wr_ptr - rd_ptr;                        // modulo 2^(AW+1)
    assign empty = (wr_ptr == rd_ptr);                     // all bits equal
    assign full  = (wr_ptr[AW] != rd_ptr[AW]) &&           // wrap bit differs...
                   (wr_ptr[AW-1:0] == rd_ptr[AW-1:0]);     // ...low bits equal
    assign almost_full  = (count >= AF_THRESH[AW:0]);
    assign almost_empty = (count <= AE_THRESH[AW:0]);

    // ---- the read-path selector: the whole FWFT-vs-registered contrast ----
    generate
        if (FWFT) begin : g_fwft
            assign rd_data = mem[rd_ptr[AW-1:0]];          // valid the cycle empty falls
        end else begin : g_reg
            logic [WIDTH-1:0] rd_data_q;
            always_ff @(posedge clk)
                if (do_rd) rd_data_q <= mem[rd_ptr[AW-1:0]];
            assign rd_data = rd_data_q;                    // valid one cycle after rd_en
        end
    endgenerate
endmodule
```

**FWFT vs registered read — the small change, and why it matters.** The two read styles differ in *one* branch of the `generate`:

- **Registered / standard read (`FWFT=0`).** `rd_data` is a register loaded from `mem[rd_ptr]` on a pop. You assert `rd_en` this cycle; the data appears **the next** cycle. This is the natural output of an inferred single-port/registered RAM and the lowest-effort timing (no combinational RAM-read on the output). The consumer must treat `rd_en` as a *request* and use the data one cycle later.
- **First-word-fall-through (`FWFT=1`).** `rd_data` is a combinational read of `mem[rd_ptr]`, so the head word is **already present** on `rd_data` the moment `empty` falls; `rd_en` becomes an *acknowledge* ("I took the word you were already showing") rather than a request. This is exactly the valid/ready semantics of §1 — `rd_data`/`~empty` are `data`/`valid`, `rd_en` is `ready` — which is why FWFT FIFOs drop straight into a valid/ready fabric. The cost is a combinational path from the RAM through to `rd_data`.

**Scoreboard timing.** For first-word fall-through, the checker compares the head word on the accepted pop. For a registered read, the checker retains the expected word until the output register updates. Comparing a cycle too early can falsely report a repeated word even when the pointers advance correctly.

---

## 4. Asynchronous FIFO (two clocks)

**Plainly: the asynchronous FIFO is the two-clock version of §3 — write side on `wr_clk`, read side on `rd_clk` — and it is the correct structure for streaming a bus across a clock-domain crossing.** It keeps the same memory-plus-pointers skeleton, but because the pointers now cross between unrelated clocks it must **Gray-code each pointer and synchronize it with a 2-flop synchronizer**, so a pointer sampled mid-increment can only read as its old or new value (never a corrupt mixture), and `full`/`empty` err only in the safe direction.

That machinery — metastability, the MTBF law, Gray-code coherency, the full/empty pointer comparison, and the complete multi-module RTL — is developed in depth in **[Async_Design_and_CDC §7](06_Async_Design_and_CDC.md)** and is not duplicated here. Reach for the async FIFO when the producer and consumer are on different clocks and data *streams*; reach for a handshake ([06 §6](06_Async_Design_and_CDC.md)) when crossings are occasional and area matters.

---

## 5. Credit-based flow control

**What does a credit represent?** One credit gives the sender permission to reserve one receiver buffer slot. The sender consumes a credit when it accepts a word for transmission. The receiver sends a credit back when its consumer removes a word. The sender can reuse that slot only after the return signal arrives.

**Why credits help on a long link.** If the receiver deasserts `ready`, a pipelined return wire can leave the sender transmitting for several more cycles. Without storage for those words, the receiver can overflow. A credit counter limits the number of outstanding words without making the sender wait for a separate acknowledgment after each send ([06 §6](06_Async_Design_and_CDC.md)). To sustain one word per cycle with a continuously draining receiver, provide enough credits to cover the interval from a send until its credit is usable again.

The invariant is $\text{credits} + \text{outstanding} = \text{buffer depth}$. Count a word as **outstanding until the sender receives its credit back**. This includes words on the forward link, words in the receiver buffer and slots freed while the return credit is still in flight. For example, with four slots and three sends, the sender has one credit left. If the receiver drains one word, the sender still has one credit until the return arrives. Because the sender transmits only when $\text{credits}>0$, each word has a reserved slot.

```systemverilog
// ---------------------------------------------------------------------------
// Credit-based sender. Holds a running count of FREE slots in the far
// receiver's buffer. It sends only while credits>0, decrements on each send,
// and increments when the receiver returns a credit. Because no per-word
// ready travels back, the scheme tolerates an arbitrarily long / pipelined
// link: the round-trip latency only sets how much buffering (initial credit)
// you need, not whether you can stream.
// ---------------------------------------------------------------------------
module credit_sender #(
    parameter int WIDTH   = 8,
    parameter int MAX_CRD = 8                 // = depth of the receiver buffer
) (
    input  logic             clk,
    input  logic             rst_n,
    // local producer handshake
    input  logic             data_valid,
    input  logic [WIDTH-1:0] data_in,
    output logic             data_accept,
    // registered link out (no ready wire -- credits replace it)
    output logic             tx_valid,
    output logic [WIDTH-1:0] tx_data,
    // one pulse per slot the receiver has freed
    input  logic             credit_return
);
    localparam int CW = $clog2(MAX_CRD + 1);
    logic [CW-1:0] credits;

    wire can_send = data_valid & (credits != '0);
    assign data_accept = can_send;

    always_ff @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            credits  <= MAX_CRD[CW-1:0];      // start with a full credit pool
            tx_valid <= 1'b0;
            tx_data  <= '0;
        end else begin
            tx_valid <= can_send;
            if (can_send) tx_data <= data_in;
            // net credit change: -1 send only, +1 return only, 0 if both/neither
            case ({can_send, credit_return})
                2'b10:   credits <= credits - 1'b1;
                2'b01:   credits <= credits + 1'b1;
                default: credits <= credits;
            endcase
        end
endmodule

// ---------------------------------------------------------------------------
// Credit receiver. Accepts every tx beat into its buffer (the sender's credit
// accounting guarantees a slot exists) and returns exactly one credit each
// time the local consumer drains an entry -- i.e. each time a slot is freed.
// ---------------------------------------------------------------------------
module credit_receiver #(
    parameter int WIDTH = 8,
    parameter int DEPTH = 8
) (
    input  logic             clk,
    input  logic             rst_n,
    // link in
    input  logic             tx_valid,
    input  logic [WIDTH-1:0] tx_data,
    // local consumer side
    input  logic             consume,
    output logic [WIDTH-1:0] rx_data,
    output logic             rx_valid,
    // credit back to the sender
    output logic             credit_return
);
    localparam int AW = $clog2(DEPTH);
    logic [WIDTH-1:0] buff [0:DEPTH-1];
    logic [AW:0]      wptr, rptr;
    wire  buf_empty = (wptr == rptr);
    wire  do_rd     = consume & ~buf_empty;

    always_ff @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            wptr <= '0; rptr <= '0;
            rx_valid <= 1'b0; rx_data <= '0;
            credit_return <= 1'b0;
        end else begin
            if (tx_valid) begin               // sender only sends with credit
                buff[wptr[AW-1:0]] <= tx_data;
                wptr <= wptr + 1'b1;
            end
            rx_valid <= do_rd;
            if (do_rd) begin
                rx_data <= buff[rptr[AW-1:0]];
                rptr <= rptr + 1'b1;
            end
            credit_return <= do_rd;           // one freed slot -> one credit back
        end
endmodule
```

**Check credit conservation.** Include data in flight, occupied receiver slots, return credits in flight and sender credits. Their sum should equal the initial credit budget. Delay the return path and check for overflow.

---

## 6. Back-pressure through a pipeline

**Plainly: to stall a whole pipeline coherently, put a skid buffer at each stage boundary and let valid/ready compose — a downstream stall then ripples upstream one stage per cycle, and no in-flight word is dropped.** Because each stage's `ready`-out is the registered `~skid_valid` of §2, the back-pressure signal is *broken at every boundary*: no single combinational `ready` path spans the pipeline, which is exactly what lets a deep pipe close timing while still stalling correctly.

At a stalled boundary, the output register holds its current word. If another input transfer is accepted, the skid slot stores that word and the stage deasserts `ready` to its upstream neighbor. With continuous traffic, backpressure advances one stage per cycle. When `m_valid & m_ready` becomes true, the receiver takes the held word. The stage promotes the saved word to the output and clears `skid_valid`, so it can accept another input on the following cycle.

```mermaid
%%{init: {"sequence": {"actorMargin": 25, "width": 136, "height": 68, "messageMargin": 30}}}%%
sequenceDiagram
    participant S0 as Stage 0 (head)
    participant S1 as Stage 1
    participant S2 as Stage 2 (tail)
    participant DN as Downstream
    Note over S0,DN: cycle t: downstream stalls
    DN-->>S2: ready=0
    Note over S2: S2 output holds,<br/>skid catches S1 word
    S2-->>S1: ready=0 (cycle t+1)
    Note over S1: S1 output holds,<br/>skid catches S0 word
    S1-->>S0: ready=0 (cycle t+2)
    S0-->>S0: in_ready=0<br/>at t+3
    Note over S0,DN: stall has rippled head-ward,<br/>1 stage/cycle, no drops
```

```systemverilog
// ---------------------------------------------------------------------------
// Elastic pipeline: STAGES combinational stages separated by skid buffers, so
// a downstream stall RIPPLES upstream one stage per cycle (not combinationally
// across the whole pipe) and no in-flight word is ever dropped. Each stage's
// ready-out is registered (~skid_valid), so the back-pressure chain is broken
// at every stage boundary -- the composition property that lets a long
// pipeline still close timing. The per-stage "+1" stands in for real logic.
// ---------------------------------------------------------------------------
module vr_pipeline #(
    parameter int WIDTH  = 8,
    parameter int STAGES = 3
) (
    input  logic             clk,
    input  logic             rst_n,
    input  logic             in_valid,
    input  logic [WIDTH-1:0] in_data,
    output logic             in_ready,
    output logic             out_valid,
    output logic [WIDTH-1:0] out_data,
    input  logic             out_ready
);
    // handshake wires at the STAGES+1 stage boundaries
    logic             v [0:STAGES];
    logic [WIDTH-1:0] d [0:STAGES];
    logic             r [0:STAGES];

    assign v[0]      = in_valid;
    assign d[0]      = in_data;
    assign in_ready  = r[0];
    assign out_valid = v[STAGES];
    assign out_data  = d[STAGES];
    assign r[STAGES] = out_ready;

    genvar i;
    generate
        for (i = 0; i < STAGES; i++) begin : g_stage
            logic             skid_valid;
            logic [WIDTH-1:0] skid_data;
            logic             m_valid_r;
            logic [WIDTH-1:0] m_data_r;

            assign r[i]   = ~skid_valid;                 // registered ready to prev stage
            assign v[i+1] = m_valid_r;
            assign d[i+1] = m_data_r;

            wire s_beat = v[i] & r[i];
            wire [WIDTH-1:0] s_comp = d[i] + 1'b1;       // stand-in combinational stage

            always_ff @(posedge clk or negedge rst_n)
                if (!rst_n) begin
                    skid_valid <= 1'b0; skid_data <= '0;
                    m_valid_r  <= 1'b0; m_data_r  <= '0;
                end else begin
                    if (!m_valid_r || r[i+1]) begin
                        if (skid_valid) begin
                            m_valid_r <= 1'b1;   m_data_r <= skid_data;
                        end else begin
                            m_valid_r <= s_beat; m_data_r <= s_comp;
                        end
                    end
                    if (s_beat && m_valid_r && !r[i+1] && !skid_valid) begin
                        skid_valid <= 1'b1; skid_data <= s_comp;
                    end else if (skid_valid && (!m_valid_r || r[i+1])) begin
                        skid_valid <= 1'b0;
                    end
                end
        end
    endgenerate
endmodule
```

**Check the composed pipeline.** Randomize stalls, queue each accepted word plus the stage count modulo the data width and compare on every accepted output. Drain the pipeline before checking for missing words.

---

## Estimates and design rules

| Quantity | Value | Note / driver |
|---|---|---|
| Transfer condition | `valid && ready` on one edge | the entire handshake (§1) |
| Sender obligation | hold `valid`+`data` until accepted | dropping it = data loss (§1) |
| Full-throughput rule | `valid` not combinational in `ready` | else deadlock / broken timing (§1) |
| Skid buffer depth | 2 entries | registers `ready`, keeps 100% throughput (§2) |
| Two-slot vs empty-only stage | 1 vs 0.5 beats/cycle | Sustained traffic after fill, no downstream stalls (§2) |
| FIFO pointer width | $\lceil\log_2 \text{DEPTH}\rceil + 1$ | extra MSB = wrap bit, full vs empty (§3) |
| FIFO `empty` | pointers equal (all bits) | reader caught writer (§3) |
| FIFO `full` | low bits equal, wrap bit differs | writer lapped reader (§3) |
| Read latency: registered | 1 cycle after `rd_en` | pop = request (§3) |
| Read latency: FWFT | 0 cycles (data pre-shown) | pop = acknowledge; valid/ready-native (§3) |
| Async FIFO | Gray pointers + 2-FF sync | two clocks — see [06 §7](06_Async_Design_and_CDC.md) (§4) |
| Credit invariant | credits + outstanding = depth | A send remains outstanding until its credit returns (§5) |
| Initial credit | $\ge$ round-trip latency in words | Sustains one word per cycle if the receiver keeps draining (§5) |
| Pipeline stall ripple | 1 stage per cycle | skid at each boundary breaks the `ready` path (§6) |

---

## Design check

With A stalled at the output, the buffer accepts B into the spill slot. Both slots are now full, so C remains upstream. The first output handshake releases A and moves B forward. On the next cycle the stage can deliver B and accept C together. The consumer receives A, B and C exactly once, in order.

**Read next**

- [Async Design and CDC](06_Async_Design_and_CDC.md) (the *two-clock* FIFO — Gray pointers and synchronizers live there)
- [AHB AXI APB](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/03_Transaction_Protocols/01_AHB_AXI_APB.md) (the same valid/ready handshake raised to a five-channel bus protocol)

## Cross-references

- **Down the stack (what this is built from):** [Logic Building Blocks](../00_Fundamentals/02_Logic_Building_Blocks.md) — the flip-flop, register, counter, and memory array every buffer and queue here instances; [RTL Design Patterns](14_RTL_Design_Patterns.md) — the FSM/datapath and parameterization patterns these modules compose.
- **Up / across the stack (what builds on it):** [Async Design and CDC](06_Async_Design_and_CDC.md) — the two-clock FIFO, Gray-code pointer coherency, and synchronizers (§4 defers its entire mechanism here); [AHB AXI APB](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/03_Transaction_Protocols/01_AHB_AXI_APB.md) — the same valid/ready handshake elaborated into AXI's five independent, outstanding, back-pressured channels, and the credit-like flow control of on-chip fabrics.

---

## References

1. Cummings, C.E., "Simulation and Synthesis Techniques for Asynchronous FIFO Design," *SNUG* San Jose, 2002. The canonical Gray-pointer FIFO; the wrap-bit full/empty derivation this page uses for the synchronous case and defers to §4 for the asynchronous one.
2. Cummings, C.E. and Alfke, P., "Simulation and Synthesis Techniques for Asynchronous FIFO Design with Asynchronous Pointer Comparisons," *SNUG* San Jose, 2002. The companion paper on pointer comparison and thresholds.
3. ARM, *AMBA AXI and ACE Protocol Specification* (IHI 0022). The VALID/READY handshake as a bus contract, including the dependency rules that forbid combinational `VALID`-from-`READY` loops (§1).
4. Harris, D.M. and Harris, S.L., *Digital Design and Computer Architecture*, 2nd ed., Morgan Kaufmann, 2012. FIFOs, pipelining, and handshaking fundamentals underlying §§1–3, 6.
5. ARM, *AMBA 4 AXI4-Stream Protocol Specification* (IHI 0051). The minimal valid/ready streaming interface the skid buffer and FWFT FIFO here plug into directly.

---

← [Pipeline and arbitration design](14_RTL_Design_Patterns.md) · [All chapters](../reference/Contents.md) · [Fixed-point arithmetic and memory behavior](16_Arithmetic_and_Memory_RTL.md) →
