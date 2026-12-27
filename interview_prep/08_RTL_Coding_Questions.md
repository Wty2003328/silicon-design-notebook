# RTL Coding Questions — Classic Problems with Full Solutions

[Home](../README.md) · [All chapters](../reference/Contents.md) · [Interview questions](00_Index.md) · [Glossary](../reference/Glossary.md)

**How would you test a parameterized FIFO beyond random traffic?**

> The whiteboard-RTL canon. Each problem: statement → key insight → SystemVerilog solution → follow-ups interviewers actually ask. Theory backup: [Logic Building Blocks](../00_Fundamentals/02_Logic_Building_Blocks.md), [Clock Division and Switching](../03_Frontend_RTL_and_Verification/04_Clock_Division_and_Switching.md), [Async Design and CDC](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md) (CDC, async FIFO).

---

## 0. The design problem

Hardware interviews almost always include live RTL (Register-Transfer Level). The problem set is remarkably stable — arbiters, FIFOs (first-in first-out), dividers, detectors, CDC (clock domain crossing) cells — because each one tests a specific habit: clean sequential/combinational separation, reset discipline, full-case thinking, and "what does this synthesize to." This page is the drill set: canonical solutions with the reasoning, plus the standard follow-up twists. Write every one of these from memory at least once.

**House rules assumed everywhere below:** synchronous active-low reset shown (swap trivially); `always_ff` for state, `always_comb` for logic; no latches; one driver per signal.

---

## 1. Edge detector

**Q:** Detect a rising edge on slow asynchronous-ish input `din` (already synchronized); output a 1-cycle pulse.

```verilog
module edge_det (input logic clk, rst_n, din,
                 output logic rise, fall, toggle);
  logic d_q;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) d_q <= 1'b0;
    else        d_q <= din;
  assign rise   =  din & ~d_q;
  assign fall   = ~din &  d_q;
  assign toggle =  din ^  d_q;
endmodule
```

**Follow-ups:** If `din` is truly asynchronous → 2-FF (two flip-flop) synchronizer *before* this (and the edge pulse is then 1 cycle of the local clock). Why not `posedge din` as a clock? — gated/data clocks break STA (Static Timing Analysis) and CTS (Clock Tree Synthesis); never clock on data.

---

## 2. Divide-by-2 / divide-by-3 with 50% duty

**Div-2:** `q <= ~q` — trivially 50%.

**Div-3, 50% duty (the classic trap):** counter alone gives 33/66%. Insight: **OR two waveforms offset by half an input period** — one flopped on posedge, one on negedge.

```verilog
module div3_50 (input logic clk, rst_n, output logic clk_o);
  logic [1:0] cnt;
  logic       p_q, n_q;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) cnt <= 0;
    else        cnt <= (cnt == 2) ? 0 : cnt + 1;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) p_q <= 0;
    else        p_q <= (cnt == 0);
  always_ff @(negedge clk or negedge rst_n)
    if (!rst_n) n_q <= 0;
    else        n_q <= (cnt == 0);
  assign clk_o = p_q | n_q;        // high 1.5 input periods of every 3
endmodule
```

**Follow-ups:** generalize to any odd N (same trick: two phases, OR); is `clk_o` a "real" clock? — only via CTS-aware implementation; prefer clock generators/ICG (integrated clock gating) cells in production ([Clock Division and Switching](../03_Frontend_RTL_and_Verification/04_Clock_Division_and_Switching.md) has the full zoo). Even N → counter + toggle at N/2.

---

## 3. Gray code counter

**Insight:** `gray = bin ^ (bin >> 1)`. Keep a binary counter as state; output gray. (Direct gray-state increment is also fine: `bin = gray2bin(gray); bin++; gray = bin2gray(bin)`.)

```verilog
module gray_cnt #(parameter W=4)
  (input logic clk, rst_n, en, output logic [W-1:0] gray);
  logic [W-1:0] bin;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n)  bin <= '0;
    else if (en) bin <= bin + 1'b1;
  assign gray = bin ^ (bin >> 1);
endmodule
// gray→bin:  for (i=W-1;i>=0;i--) bin[i] = ^gray[W-1:i];
```

**Use in a FIFO.** At binary `0111 → 1000` the settled Gray values are `0100 → 1100`. Unequal delays in the binary counter can glitch the combinational encoder shown here. Register the encoded pointer before it leaves the source, synchronize it in the destination and constrain bus skew as in §6. Check one-bit changes on accepted source increments. The receiver may skip several counts.

---

## 4. Parameterized round-robin arbiter

**Q:** N requesters, grant one per cycle, rotating priority (last granted → lowest priority).

**How the pointer selects a winner.** A one-hot `ptr` marks the first request to consider. Concatenating `{req,req}` lets the search continue into a second copy when it wraps past the highest index. The subtraction below selects the first asserted request at or above the pointer. OR the two halves of the result to recover the original request index.

```verilog
module rr_arb #(parameter N=4)
 (input  logic clk, rst_n,
  input  logic [N-1:0] req,
  output logic [N-1:0] gnt);
  logic [N-1:0] ptr;                       // one-hot: highest priority position
  logic [2*N-1:0] dreq, dgnt;
  // double-vector fixed-priority-from-ptr:
  assign dreq = {req, req};
  assign dgnt = dreq & ~(dreq - {{N{1'b0}}, ptr});  // isolate first 1 at/above ptr
  assign gnt  = dgnt[N-1:0] | dgnt[2*N-1:N];
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n)      ptr <= 'b1;
    else if (|gnt)   ptr <= {gnt[N-2:0], gnt[N-1]};  // next after winner
endmodule
```

`x & ~(x-p)` isolates the least-significant 1 of `x` at or above one-hot `p` (subtract borrows through the low zeros). **Follow-ups:** fairness definition (work-conserving, bounded waiting ≤ N−1 grants); weighted RR (per-source credit counters); matrix arbiter alternative; how this becomes the SA (switch allocation) stage of a NoC (Network-on-Chip) router ([Network on Chip](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/01_Network_on_Chip.md)).

---

## 5. Synchronous FIFO + depth math

```verilog
module sfifo #(parameter W=32, D=16, A=$clog2(D))
 (input  logic clk, rst_n, push, pop,
  input  logic [W-1:0] din,
  output logic [W-1:0] dout,
  output logic full, empty);
  logic [W-1:0] mem [D];
  logic [A:0]   wp, rp;                    // extra MSB disambiguates full/empty
  assign empty = (wp == rp);
  assign full  = (wp == {~rp[A], rp[A-1:0]});
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin wp <= '0; rp <= '0; end
    else begin
      if (push && !full) begin mem[wp[A-1:0]] <= din; wp <= wp + 1'b1; end
      if (pop  && !empty) rp <= rp + 1'b1;
    end
  assign dout = mem[rp[A-1:0]];
endmodule
```

**The depth question (always asked):** writer bursts B words per T_w window at f_w; reader drains continuously at f_r. Required depth = max backlog:

$$
D \ge B - \left\lfloor B \cdot \frac{f_r \cdot t_{\text{burst}}}{B} \right\rfloor \quad\text{practically: } D \ge B\left(1 - \frac{f_r}{f_{w,\text{eff}}}\right)
$$

**Example.** A writer sends 120 words at 200 MHz over 600 ns. If a reader completes 48 transfers at 80 MHz during that interval, 120 − 48 = **72 words** remain. Each missed read opportunity adds one word to that backlog. Size storage for the maximum backlog across all edges, accounting for clock phase, initial occupancy and when data becomes visible. For repeated bursts the average arrival rate must also stay within the sustained service rate.

---

## 6. Asynchronous FIFO (the canonical CDC question)

**Which pointer controls each flag?** Each clock domain keeps a registered binary pointer and its Gray encoding. Two receiving flops synchronize the remote Gray pointer. The read side asserts `empty` when its current pointer matches the synchronized write pointer. The write side asserts `full` when its current Gray pointer matches the synchronized read pointer with the two highest bits inverted. Each flag gates the next local increment. Comparing a combinational next pointer instead would make the flag depend on itself. The slices below assume `A >= 2`.

```verilog
module afifo #(parameter W=32, A=4)
 (input  logic wclk, wrst_n, push, input  logic [W-1:0] din,  output logic full,
  input  logic rclk, rrst_n, pop,  output logic [W-1:0] dout, output logic empty);
  logic [W-1:0] mem [1<<A];
  logic [A:0] wb, wg, rb, rg;             // binary and Gray pointers, A+1 bits each
  logic [A:0] wg_r1, wg_r2, rg_w1, rg_w2; // synchronizers
  // write domain
  wire [A:0] wb_n = wb + (push & ~full);
  wire [A:0] wg_n = wb_n ^ (wb_n >> 1);
  always_ff @(posedge wclk or negedge wrst_n)
    if (!wrst_n) {wb,wg} <= '0;
    else begin
      if (push & ~full) mem[wb[A-1:0]] <= din;
      wb <= wb_n;  wg <= wg_n;
    end
  always_ff @(posedge wclk or negedge wrst_n)   // sync read ptr into wclk
    if (!wrst_n) {rg_w2,rg_w1} <= '0;
    else         {rg_w2,rg_w1} <= {rg_w1, rg};
  assign full = (wg == {~rg_w2[A:A-1], rg_w2[A-2:0]});
  // read domain (mirror image)
  wire [A:0] rb_n = rb + (pop & ~empty);
  wire [A:0] rg_n = rb_n ^ (rb_n >> 1);
  always_ff @(posedge rclk or negedge rrst_n)
    if (!rrst_n) {rb,rg} <= '0;
    else begin rb <= rb_n; rg <= rg_n; end
  always_ff @(posedge rclk or negedge rrst_n)
    if (!rrst_n) {wg_r2,wg_r1} <= '0;
    else         {wg_r2,wg_r1} <= {wg_r1, wg};
  assign empty = (rg == wg_r2);
  assign dout  = mem[rb[A-1:0]];
endmodule
```

**Follow-ups.** This FIFO holds $2^A$ words. Each pointer advances one step per accepted transfer, so one Gray bit changes. Constrain routing skew so transitions from successive increments cannot overlap at the synchronizer inputs. A remote read takes time to reach the writer, so `full` may stay high after a slot becomes free. Likewise, `empty` may stay high briefly after a write. Coordinate reset in both domains before accepting traffic. See [Async Design and CDC](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md).

**Combinational feedback in a FIFO revision.** The [Yosys `scc` pass](https://yosyshq.readthedocs.io/projects/yosys/en/v0.51/cmd/scc.html) identifies strongly connected components in combinational logic. The recorded Yosys 0.72 run found none in the implementation above. A variant that compared `wg_n` for `full` and `rg_n` for `empty` produced two loops.

On the write side, `full` determines whether the push advances `wb_n`. The next Gray pointer `wg_n` depends on `wb_n`. Using `wg_n` to drive `full` immediately feeds the decision back into itself. The read side has the same problem with `empty`. A registered flag can use the proposed next pointer because the register breaks this combinational dependency.

A structural regression can enforce `scc -expect 0` after process lowering and optimization. That check still leaves the last-slot and last-word behavior under independent clocks to functional verification. The reference implementation mapped the array to registers. A memory macro with a registered output would also change the read latency seen by the consumer.

---

## 7. Sequence detector FSM (e.g., detect `1011`, overlapping)

```verilog
module seq1011 (input logic clk, rst_n, din, output logic hit);
  typedef enum logic [2:0] {S0,S1,S10,S101} st_t;
  st_t st;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) st <= S0;
    else unique case (st)
      S0:   st <= din ? S1   : S0;
      S1:   st <= din ? S1   : S10;
      S10:  st <= din ? S101 : S0;
      S101: st <= din ? S1   : S10;   // overlap: ...1011|011 reuses suffix
    endcase
  assign hit = (st == S101) && din;   // Mealy: fires on the final 1
endmodule
```

**Follow-ups.** In this Mealy detector, `hit` is high when the saved prefix is `101` and the current input is 1. After the sampling edge, the state returns to `S1` because the final 1 can start a new match. A non-overlapping detector returns to `S0` instead. A Moore detector can use an additional match state, so its output depends only on the state bits. Register the output if its consumer requires a glitch-free signal.

---

## 8. Debouncer + 2-FF synchronizer

```verilog
module debounce #(parameter N=16) // ~N clk of stability required
 (input logic clk, rst_n, din_async, output logic q);
  logic s1, s2;                       // 2-FF synchronizer
  logic [$clog2(N):0] cnt;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) {s2,s1} <= '0; else {s2,s1} <= {s1, din_async};
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n)            begin cnt <= '0; q <= 1'b0; end
    else if (s2 == q)      cnt <= '0;
    else if (cnt == N-1)   begin q <= s2; cnt <= '0; end
    else                   cnt <= cnt + 1'b1;
endmodule
```

**Choose the debounce interval.** At 1 MHz, `N=16` requires 16 consecutive samples different from the current output. Replay a trace with 15 such samples followed by a return to the old level. The output should stay unchanged. Then apply 16 samples and expect one transition. Size N from measured bounce and allowed input latency. Check synchronizer reliability separately using

$$
\text{MTBF} = \frac{e^{t_r/\tau}}{T_0 \cdot f_{clk} \cdot f_{data}}
$$

Use characterized $\tau$ and $T_0$ for the receiving flop, $f_{data}$ for the asynchronous transition rate and $f_{clk}$ for the receiving clock. Budget $t_r$ from the placed synchronizer path, including setup and routing. Increasing the debounce count cannot compensate for insufficient resolution time.

---

## 9. Slow-to-fast and fast-to-slow pulse transfer

**Fast→slow pulse (toggle handshake):**

```verilog
// fast domain: convert pulse to level toggle
always_ff @(posedge fclk) if (pulse_f) tgl <= ~tgl;
// slow domain: 2FF sync + edge detect
always_ff @(posedge sclk) {t2,t1} <= {t1,tgl};
always_ff @(posedge sclk) t3 <= t2;
assign pulse_s = t2 ^ t3;
```

**Why:** a 1-cycle fast pulse can fall entirely between slow edges; a toggle *level* cannot be missed. **Constraint:** source pulses must be spaced > 2–3 slow periods, else toggles merge — add a busy/ack handshake (`req` toggle one way, `ack` toggle back) for arbitrary rates. This toggle-handshake is the universal single-event CDC primitive; multi-bit data → async FIFO or req/ack + qualifier ([Async Design and CDC](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md)).

---

## 10. Priority encoder / leading-zero count, parameterized

```verilog
module penc #(parameter W=8)
 (input logic [W-1:0] in, output logic [$clog2(W)-1:0] idx, output logic vld);
  always_comb begin
    idx = '0; vld = 1'b0;
    for (int i = W-1; i >= 0; i--)     // MSB priority
      if (in[i]) begin idx = i[$clog2(W)-1:0]; vld = 1'b1; break; end
  end
endmodule
```

**Follow-ups:** what does the loop synthesize to — a priority chain (O(W) depth from naive mapping; synthesis restructures to ~O(log W) mux tree); isolate-lowest-set-bit one-liner `in & (~in + 1)`; LZC (leading-zero count) via binary partition (check upper half nonzero → bit of result, recurse) for explicitly logarithmic depth — write it if asked for "fast."

---

## 11. Gearbox / width converter (e.g., 8→32 pack, 32→8 unpack)

```verilog
module pack8to32 (input logic clk, rst_n, in_vld, input logic [7:0] in,
                  output logic out_vld, output logic [31:0] out);
  logic [1:0]  cnt;
  logic [23:0] sh;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin cnt <= 0; out_vld <= 0; end
    else begin
      out_vld <= 1'b0;
      if (in_vld) begin
        sh <= {in, sh[23:8]};            // little-endian pack: first byte → LSB
        cnt <= cnt + 1'b1;
        if (cnt == 3) begin out <= {in, sh}; out_vld <= 1'b1; end
      end
    end
endmodule
```

**Trace the byte order.** Drive bytes `11`, `22`, `33` and `44` in hexadecimal with a gap before the third. The fourth valid edge should publish `0x44332211`. If the downstream port can stall, hold that word and its valid bit until acceptance and prevent an overwrite. Test a stall exactly as the next word fills.

---

## 12. Skid buffer (ready/valid pipeline register)

**Q:** Register a valid/ready stream for timing without losing throughput.

**Insight:** when you flop `ready`, upstream may send one more beat after you stall → need a 1-deep side buffer ("skid") to catch it.

```verilog
module skid #(parameter W=32)
 (input  logic clk, rst_n,
  input  logic         s_vld,  output logic s_rdy,  input  logic [W-1:0] s_dat,
  output logic         m_vld,  input  logic m_rdy,  output logic [W-1:0] m_dat);
  logic         skid_vld;
  logic [W-1:0] skid_dat;
  assign s_rdy = !skid_vld;                       // registered, cuts s_rdy path
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin m_vld <= 0; skid_vld <= 0; end
    else begin
      if (s_vld && s_rdy && (!m_vld || m_rdy))      // straight through
        begin m_dat <= s_dat; m_vld <= 1; end
      else if (s_vld && s_rdy)                      // downstream stalled: skid
        begin skid_dat <= s_dat; skid_vld <= 1; end
      else if (m_rdy && skid_vld)                   // drain skid
        begin m_dat <= skid_dat; m_vld <= 1; skid_vld <= 0; end
      else if (m_rdy)
        m_vld <= 0;
    end
endmodule
```

**Why it's asked:** it is the atom of every AXI (Advanced eXtensible Interface) register slice ([AHB AXI APB](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/03_Transaction_Protocols/01_AHB_AXI_APB.md)) and elastic pipeline. Follow-up: full-throughput proof (accepts every cycle downstream is ready; skid absorbs exactly the one in-flight beat) and the half-bandwidth naive alternative (deassert ready whenever output valid — 50% duty under stall).

---

## 13. Parallel CRC (concept + method)

**Q:** CRC-8/CRC-32 processing W bits per cycle.

**Method (what they want to hear):** CRC (Cyclic Redundancy Check) is linear over GF(2) (the two-element Galois field): next_state = M·state ⊕ G·data for constant 0/1 matrices. Derive each next-state bit as XOR of current-state bits and data bits — by symbolically unrolling the serial LFSR (Linear-Feedback Shift Register) W steps (script/table, not by hand at the board). Sketch the serial LFSR, state the linearity argument, write 2–3 unrolled equations, mention generator tools. Depth grows ~log(taps×W) XOR levels; wide-W CRC becomes a timing question → pipeline by splitting the message or using two interleaved CRCs combined at the end (CRC of concatenation via matrix powers).

---

## 14. Divisible-by-3 detector (serial, MSB-first)

**Q:** Bits of an unsigned integer arrive serially, **MSB (most significant bit) first**, one per cycle. Assert `out` whenever the value received *so far* is divisible by 3.

**Insight:** appending bit `b` to the low end of a binary number means `value' = 2·value + b`, so the remainder mod 3 follows `rem' = (2·rem + b) mod 3`. Only the remainder matters → 3 states `{0,1,2}`. Moore output `out = (rem == 0)`. (General rule: **divisible-by-N** needs exactly N states; this is unrelated to the divide-by-3 *clock* problem in §2, which is about waveforms, not arithmetic.)

Transition table (derive each entry from `(2·rem + b) mod 3`):

| state (rem) | b=0 → | b=1 → |
|-------------|-------|-------|
| S0 (0)      | S0    | S1    |
| S1 (1)      | S2    | S0    |
| S2 (2)      | S1    | S2    |

```verilog
module div3_detect (input logic clk, rst_n, vld, b, output logic out);
  typedef enum logic [1:0] {S0, S1, S2} state_t;
  state_t st, nxt;
  always_comb unique case (st)
    S0:      nxt = b ? S1 : S0;
    S1:      nxt = b ? S0 : S2;
    S2:      nxt = b ? S2 : S1;
    default: nxt = S0;
  endcase
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n)    st <= S0;          // empty string ≡ 0, divisible by 3
    else if (vld)  st <= nxt;
  assign out = (st == S0);            // Moore: value-so-far ≡ 0 (mod 3)
endmodule
```

**Follow-ups.** For divisibility by N, store one of N remainders and update it with $rem' = (2\cdot rem+b) \bmod N$ for each most-significant-bit-first input. In least-significant-bit-first order, track each bit’s weight `2^k mod N`. This Moore output depends only on the registered state, but the `st == S0` comparison is combinational. If several state bits change at slightly different times, the comparison can briefly assert. Register the result if a glitch-free output is required.

---

## 15. Pipeline operand-alignment pitfall (chained comparators)

**Q:** Build `min3(A,B,C)` from two pipelined `min(x,y)` units, each with **1-cycle latency**. Naive: stage-1 `m = min(A,B)`, stage-2 `min(m, C)`. What's wrong?

**The bug — data misalignment:** `m` emerges from stage-1 one cycle *after* `A,B` were presented, but `C` is wired straight into stage-2 **undelayed**. So in any given cycle stage-2 compares `m = min(A,B)` computed from the inputs of cycle *t−1* against `C` from cycle *t* — two operands from **different** input vectors → wrong `min3`.

```verilog
cycle:        t          t+1
stage-1 in:   A,B(t)     A,B(t+1)
stage-1 out:  --         m=min(A,B(t))      <- m is 1 cycle late
stage-2 in:               m(from t),  C(t+1)   <- MISMATCH: C should be C(t)
```

**Fix:** delay `C` by one register stage so it lines up with `m` (balance the two paths to equal latency):

```verilog
// stage 1
always_ff @(posedge clk) begin
  m_q <= min(A, B);     // 1-cycle latency
  c_q <= C;             // <-- matching delay line keeps C aligned with m
end
// stage 2
always_ff @(posedge clk) min3_q <= min(m_q, c_q);   // both from the SAME input cycle
```

**General rule:** every operand entering a pipeline stage must originate from the **same source cycle**. Whenever one path through a pipe is deeper than another, insert matching FF delays (a delay line / "skid") on the shorter path so latencies balance. This "comparator data-alignment" point generalizes to any multi-operand pipelined datapath (a tree of adders, MAC (multiply-accumulate) arrays, sorting networks).

---

## 16. The grading rubric behind all of these

What senior interviewers actually score:

1. **Reset and init discipline** — every flop known after reset; no `x` leakage.
2. **Comb/seq separation** — no accidental latches (`always_comb` with complete assignments / default-first idiom).
3. **CDC instincts** — anything crossing domains gets a named technique (2FF / toggle / gray / FIFO), not vibes.
4. **Synthesis awareness** — "this loop is a priority chain," "this compare is W-bit XOR tree," "this divider won't close at 2 GHz."
5. **Stated assumptions** — burst alignment, endianness, backpressure policy, overflow behavior — said out loud before coding.
6. **Verification reflex** — after writing, volunteer the 3 worst-case tests (full+push, empty+pop, simultaneous, wrap, reset-mid-burst).

---

## Design check

Drive empty and full boundaries, wrap both pointers, combine simultaneous operations and reset with pending data. Compare every accepted item with a reference queue.

## Cross-references

- Building blocks: [Logic Building Blocks](../00_Fundamentals/02_Logic_Building_Blocks.md), [Adders and Multipliers](../00_Fundamentals/03_Adders_and_Multipliers.md).
- Deep dives behind problems: [CPU PPA and Physical Implementation](../01_Architecture_and_PPA/01_CPU_Architecture/00_Design_Methodology/02_CPU_PPA_and_Physical_Implementation.md) (SRAM/CAM cells, arrays, ports, and ECC), [Clock Division and Switching](../03_Frontend_RTL_and_Verification/04_Clock_Division_and_Switching.md), [Async Design and CDC](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md) (CDC and FIFOs), [Network on Chip](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/01_Network_on_Chip.md) (arbiter in context).
- Companion: [Hardware Interview Questions](09_Hardware_Interview_Questions.md) (concept Q&A + timing/power math); the AI-systems counterpart (*System Design Interview*) lives in the companion AI-infra notebook.

---

← [Manufacturing and bring-up](07_Manufacturing_and_Bringup_Questions.md) · [All chapters](../reference/Contents.md) · [Hardware problems](09_Hardware_Interview_Questions.md) →
