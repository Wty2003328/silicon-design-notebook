# Interconnects and I/O

[Contents](README.md)

## On-chip networks

- A network on chip divides messages into packets and routes them across shared links. Each hop adds router and wire delay, while narrow links need more cycles to serialize a packet.
- A 256-bit channel transferring every cycle at 2 GHz carries 64 GB/s. Eight parallel channels across a mesh cut carry 512 GB/s in that direction.
- Traffic opposing the main flow uses separate capacity on a full-duplex link. Adding both directions together can hide saturation in one direction.

## Routing and deadlock prevention

- Sending consumes a credit for a downstream buffer slot, and freeing that slot returns the credit. A seven-cycle return time requires seven credits to sustain one transfer per cycle.
- Dimension-order routing in a rectangular mesh completes horizontal movement before vertical movement. Prohibiting the reverse turn removes cyclic routing dependencies.
- Protocol deadlock remains possible when requests occupy every slot needed by their responses. Reserved response capacity can break that dependency.

## Router pipelines and arbitration

- A router chooses an output, reserves downstream buffer space and arbitrates access to the switch. Multiple input queues can request the same output, leaving other outputs idle.
- Extra arbitration stages may improve matching and clock speed but increase hop latency. Pipeline registers on the link also lengthen the wait for returned credits.
- With one transfer per cycle, four credits and a ten-cycle return time, a single stream sustains at most 40% utilization. Independent queues can use the idle cycles.

## Network topology and traffic placement

- Routing a traffic matrix onto a candidate topology gives the load on each directional link. The first overloaded link limits throughput even if the network average remains low.
- Sixty cores sharing one 51.2 GB/s memory channel can receive at most 0.853 GB/s each on average. A 64 GB/s network port already exceeds that channel’s capacity.
- Interleaving addresses across four controllers spreads demand. Regular strides can still select one controller when the address bits used for interleaving never change.

## Service guarantees and device coherence

- A weighted scheduler dividing 70 GB/s among three saturated classes with weights four, two and one targets 40, 20 and 10 GB/s over time.
- Strict priority cannot interrupt a packet already transmitting on a nonpreemptive link. At 32 bytes per cycle, a 256-byte packet can block urgent traffic for eight cycles.
- A coherent device can access data held in processor caches. The producer must still order its data writes before the notification telling the consumer to read them.

## Chiplets and Compute Express Link

- A chiplet boundary converts local transfers into messages that consume link bandwidth, buffering and power. Placing heavily reused data near its consumers reduces repeated crossings.
- Compute Express Link provides distinct access directions. `CXL.cache` lets a device coherently cache host memory, while `CXL.mem` lets the host access memory attached to a device.
- Migrating data to local memory pays when the latency saved across future accesses exceeds copying, coherence and address remapping costs.

## High-speed links and peripheral buses

- A serializer sends parallel data over a high-speed lane. Channel loss spreads each symbol into neighboring symbols, so equalization compensates for the channel response before the receiver decides the data.
- Four-level pulse amplitude modulation carries two bits per symbol. It halves the symbol rate for a given bit rate but reduces voltage separation at fixed signal swing.
- On an I2C bus, devices pull shared wires low and resistors restore the high level. Bus capacitance and pull-up resistance limit rise time.

## PCIe transactions and address windows

- During enumeration, firmware assigns address ranges to endpoint base address registers. Each intervening bridge must forward the entire range, and a 32-bit register cannot map its resource above 4 GiB.
- A PCIe read request carries a tag so the requester can associate returning data with the correct operation. Split completions keep the tag occupied until the final data arrives.
- With 20 bytes of overhead per completion, 64-byte payloads deliver 76% useful bytes versus 96% for 512-byte payloads. Small completions can limit read bandwidth.

## Interrupt delivery and service

- An edge-triggered input records an arriving transition as pending. Multiple edges can merge into one pending indication, so a device queue or counter must preserve distinct events.
- A level-sensitive source stays asserted while the device needs service. If the handler ends the interrupt before clearing the device condition, the controller can deliver it again.
- A message-signaled interrupt travels as a write. The device must order its earlier result writes so that the handler sees valid data when notified.

[← System architecture and memory](09_SoC_and_Memory.md) · [Contents](README.md) · [System integration →](11_System_Integration.md)
