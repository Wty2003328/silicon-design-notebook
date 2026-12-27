# From a stalled transfer to a working chip

[Home](../README.md) · [All chapters](Contents.md) · [Glossary](Glossary.md)

**Why add a register when the arithmetic already meets timing?** A unit produces one result per cycle. The unit that consumes those results sometimes stops. The instruction to stop has to travel back across the chip, and that return path can take longer than the calculation.

## 1. Specify when a word changes hands

Both units use the same rising clock edge. The sender raises `valid` when it offers a word. The receiver raises `ready` when it has space. A transfer occurs at an edge only if both signals are high.

```mermaid
flowchart LR
    S[Sender] -->|valid and data| R[Receiver]
    R -->|ready| S
```

The decision is a two-input AND. In the gate below, let input A be `valid` and input B be `ready`. The output tells the registers whether to advance at the edge.

![An AND gate produces Y only when A and B are both high.](../figures/circuits/and-gate.png)

The [gate takes time to respond](../00_Fundamentals/01_CMOS_Fundamentals.md). The signal must settle early enough for the [receiving register](../00_Fundamentals/02_Logic_Building_Blocks.md) to sample it. That physical limit will matter when several stages pass `ready` back through a chain of gates.

### Reading the trace

Here A, B and C label successive **data words**. At edge 2 the receiver stalls. The sender must hold its offer, including the data, until the handshake succeeds.

![The receiver takes A at edge 1. B waits for two edges, transfers at edge 4 and is followed by C at edge 5.](../figures/timing/offer.svg)

B appears in three columns but transfers once. A monitor that counts every cycle with `valid` high would report five words instead of three.

## 2. Give the stop signal time to arrive

Suppose a timing report shows that the receiver’s `ready` signal arrives too late at the sender. The designer wants a local decision at the sender, without consulting the distant receiver in the same cycle. But if A is already waiting at the output, where can the next accepted word B go?

A **skid buffer** reserves a second storage slot for that word. In this implementation, input `ready` depends only on whether the second slot is occupied at the start of the cycle.

```mermaid
flowchart LR
    S[Sender] -->|word| Q["Two slots<br/>output and spare"]
    Q -->|oldest word| R[Receiver]
    Q -->|space available| S
    R -->|can accept| Q
```

The two sides now have separate handshakes. In this **second trace** the receiver stalls for one cycle. Read each column from the transfers at the edge down to the stored words after the edge.

![The buffer accepts A, stores B during the stall, holds off C while full, and delivers A, B and C in order.](../figures/timing/buffer.svg)

- **Edge 2.** The receiver cannot take A. B enters the spare slot.
- **Edge 3.** The receiver takes A and B moves forward. Both slots were full before the edge, so the sender still holds C.
- **Edge 4.** The receiver takes B while the sender transfers C. The buffer now holds only C.

The extra slot breaks the long return path. It costs storage, clock power and a cycle of forward latency compared with a direct connection. If the receiver can sustain only one word every two cycles, any finite buffer eventually fills at a continuous input rate of one word per cycle.

### Where the circuit appears in real RTL

The PULP Platform’s [AXI cut module](https://github.com/pulp-platform/axi/blob/master/src/axi_cut.sv) places a spill register on each of the five channels of an AXI bus. Each channel has its own bypass setting. On the write-data channel, follow the data from the upstream port toward the downstream port. On the write-response channel, the data flows the other way.

That distinction matters when reading a timing report. A failing write-response path calls for checking the response channel. Adding a register to the write-data channel alone leaves the failing path intact. The trace above illustrates one channel. The [AXI protocol chapter](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/03_Transaction_Protocols/01_AHB_AXI_APB.md) explains how the channels work together.

## 3. Verify the new behavior

The interface promise is that every accepted word leaves exactly once, in order, assuming the receiver continues to make progress and no reset intervenes. A testbench can keep an independent queue of the words it expects.

```mermaid
flowchart TD
    I["Input handshake"] -->|append word| Q["Expected queue"]
    Q -->|oldest word| C["Compare on output handshake"]
    O["Observed output word"] --> C
    C -->|match| D["Remove oldest word"]
    C -->|mismatch or empty| F["Report failure"]
```

If input and output transfer together, compare against the **old** head before appending the new arrival. At the end of a test, allow the receiver to drain the buffer and check that the queue empties. A count alone would miss two words delivered out of order.

An [assertion](../03_Frontend_RTL_and_Verification/09_Assertions_and_Coverage.md) checks that a stalled output remains stable. A coverage check asks whether the test ever filled both slots and then restarted the receiver. The [flow control chapter](../03_Frontend_RTL_and_Verification/15_Flow_Control_and_FIFOs.md) shows the register-transfer level (RTL) code.

## 4. Trace the change through implementation

The new RTL describes two storage slots. Synthesis maps them and their control logic to cells from a library. Physical design assigns locations, builds a clock tree and connects the pins. Extraction estimates the resistance and capacitance of the routed wires.

```mermaid
flowchart TD
    A["RTL and timing constraints"] --> B["Synthesis<br/>Connected cells"]
    B --> C["Placement and routing<br/>Cell locations and wires"]
    C --> D["Extraction<br/>Wire resistance and capacitance"]
    D --> E["Timing analysis"]
    E -->|wire delay dominates| C
    E -->|logic depth dominates| A
```

First check that the report uses the intended clocks and constraints. Then compare the original path and both new paths. Did the return path get shorter? Does a new path through the control logic miss its deadline? Did the change make a short path too fast for a hold check?

| Handoff | Evidence to inspect |
|---|---|
| Architecture to RTL | The latency budget permits the extra cycle. The interface specification defines backpressure and reset behavior. |
| RTL to verification | A trace exercises a stall, a full buffer and simultaneous input and output. The checker compares the ordered data. |
| Synthesis to physical design | The mapped netlist implements the revised RTL. The [constraints](../04_Synthesis/02_Constraints_SDC.md) cover both interfaces and the intended clocks. |
| Physical design to signoff | [Extracted parasitics](../05_Backend_Physical_Design/06_Routing_and_Parasitic_Extraction.md) and propagated clock delays feed setup and hold checks across the required modes and corners. |
| Signoff to tapeout | The release identifies the exact layout revision, matching checks and approved exceptions. The revised block still fits the [power budget](../02_Power_and_Low_Power/06_Power_Analysis_and_Signoff.md). |

The [EDA algorithms chapter](../08_Cross_Cutting_Engineering/05_EDA_Tools_and_Algorithms.md) explains how tools choose gates and routes. The [static timing chapter](../06_Signoff/01_STA.md) shows how an engineer checks the resulting deadlines.

## 5. Compare silicon with the prediction

A chip can meet its clock target and still deliver fewer results per second than predicted. If the design exposes performance counters, run the same workload used for the architecture model. Compare completed transfers and cycles stalled at each interface over the same measurement interval.

```mermaid
flowchart TD
    T["Throughput below target"] --> S{"Often valid<br/>but not ready?"}
    S -->|Yes| R["Trace the receiver and shared resources"]
    S -->|No| V{"Often ready<br/>but not valid?"}
    V -->|Yes| P["Trace the producer and its inputs"]
    V -->|No| M["Check clock rate and counting window"]
```

These observations narrow the search. They do not identify the cause by themselves. A busy shared memory controller, for example, can stall the receiver even when the local link is fast enough. A deeper queue can absorb a short burst, but a sustained deficit calls for a change in service rate or demand.

Continue with [shared memory scheduling](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/02_Shared_Memory/03_Memory_Scheduling_and_Address_Mapping.md) or [silicon bring-up](../07_Manufacturing_and_Bringup/03_Tapeout_and_Post_Silicon_Bringup.md).

← [Home](../README.md) · [All chapters](Contents.md) · [CMOS circuits and delay](../00_Fundamentals/01_CMOS_Fundamentals.md) →
