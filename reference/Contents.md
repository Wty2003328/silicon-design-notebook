# Chapters

[Home](../README.md) · [Design flow](Design_Flow.md) · [Glossary](Glossary.md) · [Interview questions](../interview_prep/00_Index.md)

[Fundamentals](#fundamentals) · [CPU](#cpu) · [GPU](#gpu) · [NPU](#npu) · [SoC and chiplets](#soc) · [Power](#power) · [RTL and verification](#rtl)

[Synthesis](#synthesis) · [Physical design](#layout) · [Signoff](#signoff) · [Manufacturing and bring-up](#manufacturing) · [Engineering practice](#engineering)

## Fundamentals

Start with how a transistor drives a load, then see how gates hold and transform data.

- [CMOS circuits and delay](../00_Fundamentals/01_CMOS_Fundamentals.md) · [How a circuit simulator advances time](../00_Fundamentals/01_CMOS_Fundamentals.md#how-a-circuit-simulator-advances-time)
- [Logic and storage elements](../00_Fundamentals/02_Logic_Building_Blocks.md)
- [Adders and multipliers](../00_Fundamentals/03_Adders_and_Multipliers.md) · [Why a synthesizer compresses partial products](../00_Fundamentals/03_Adders_and_Multipliers.md#why-a-synthesizer-compresses-partial-products)
- [Floating-point arithmetic](../00_Fundamentals/04_Floating_Point.md)
- [SystemC and transaction-level modeling](../00_Fundamentals/05_SystemC_and_TLM.md) · [What a discrete-event kernel schedules](../00_Fundamentals/05_SystemC_and_TLM.md#what-a-discrete-event-kernel-schedules)
- [Memory cells and arrays](../00_Fundamentals/06_Memory_Circuits_and_Technologies.md)
- [Fixed-point signal processing](../00_Fundamentals/07_DSP_and_Fixed_Point_Hardware.md)

## CPU

Follow an instruction through prediction, execution, retirement and memory. For the storage behind a cache, see [memory cells](../00_Fundamentals/06_Memory_Circuits_and_Technologies.md).

### Workloads and performance

- [CPU workload analysis and design trade-offs](../01_Architecture_and_PPA/01_CPU_Architecture/00_Design_Methodology/01_CPU_Workloads_Performance_and_DSE.md) · [How to prune an architecture search](../01_Architecture_and_PPA/01_CPU_Architecture/00_Design_Methodology/01_CPU_Workloads_Performance_and_DSE.md#how-to-prune-an-architecture-search)
- [CPU implementation costs](../01_Architecture_and_PPA/01_CPU_Architecture/00_Design_Methodology/02_CPU_PPA_and_Physical_Implementation.md)
- [CPU simulation and evidence](../01_Architecture_and_PPA/01_CPU_Architecture/00_Design_Methodology/03_CPU_Simulation_Methodology_and_Evidence.md)

### Core foundations

- [CPU pipelines and hazards](../01_Architecture_and_PPA/01_CPU_Architecture/01_Core_Foundations/01_CPU_Architecture.md)
- [The RISC-V instruction set](../01_Architecture_and_PPA/01_CPU_Architecture/01_Core_Foundations/02_RISC_V_ISA.md)
- [Threads and vector lanes](../01_Architecture_and_PPA/01_CPU_Architecture/01_Core_Foundations/03_SMT_SIMD_and_Vector_Execution.md)
- [Privileged execution and traps](../01_Architecture_and_PPA/01_CPU_Architecture/01_Core_Foundations/04_Privileged_Architecture_CSRs_and_Traps.md)

### Fetch and prediction

- [Branch prediction](../01_Architecture_and_PPA/01_CPU_Architecture/02_Frontend_and_Prediction/01_Branch_Prediction_Deep_Dive.md) · [How a predictor learns from a trace](../01_Architecture_and_PPA/01_CPU_Architecture/02_Frontend_and_Prediction/01_Branch_Prediction_Deep_Dive.md#how-a-predictor-learns-from-a-trace)
- [Fetch and decode bandwidth](../01_Architecture_and_PPA/01_CPU_Architecture/02_Frontend_and_Prediction/02_Fetch_Decode_and_Uop_Delivery.md)
- [Speculative execution](../01_Architecture_and_PPA/01_CPU_Architecture/02_Frontend_and_Prediction/03_Speculative_Execution.md)

### Out-of-order execution

- [Out-of-order execution](../01_Architecture_and_PPA/01_CPU_Architecture/03_Out_of_Order_Backend/01_OoO_Execution.md)
- [Load and store execution](../01_Architecture_and_PPA/01_CPU_Architecture/03_Out_of_Order_Backend/02_Load_Store_Unit_and_Memory_Ordering.md)
- [Retirement and precise recovery](../01_Architecture_and_PPA/01_CPU_Architecture/03_Out_of_Order_Backend/03_Retirement_Recovery_and_Precise_State.md)
- [Scheduling and replay](../01_Architecture_and_PPA/01_CPU_Architecture/03_Out_of_Order_Backend/04_Advanced_Scheduling_Wakeup_and_Replay.md)

### Caches

- [Cache organization and miss handling](../01_Architecture_and_PPA/01_CPU_Architecture/04_Cache_Hierarchy/01_Cache_Microarchitecture.md) · [How a cache model classifies misses](../01_Architecture_and_PPA/01_CPU_Architecture/04_Cache_Hierarchy/01_Cache_Microarchitecture.md#how-a-cache-model-classifies-misses)
- [Prefetching, replacement and cache sharing](../01_Architecture_and_PPA/01_CPU_Architecture/04_Cache_Hierarchy/02_Prefetching_Replacement_and_QoS.md)
- [Cache indexing and address translation](../01_Architecture_and_PPA/01_CPU_Architecture/04_Cache_Hierarchy/03_Address_Translation_and_Cache_Indexing.md)

### Virtual memory

- [Translation buffers and page sizes](../01_Architecture_and_PPA/01_CPU_Architecture/05_Virtual_Memory/01_TLB_and_Virtual_Memory.md)
- [Page walks and device address translation](../01_Architecture_and_PPA/01_CPU_Architecture/05_Virtual_Memory/02_Page_Walkers_IOMMUs_and_Virtualization.md)

### Coherence and consistency

- [Cache coherence and ownership](../01_Architecture_and_PPA/01_CPU_Architecture/06_Coherence_and_Consistency/01_Cache_Coherence.md)
- [Memory ordering and consistency](../01_Architecture_and_PPA/01_CPU_Architecture/06_Coherence_and_Consistency/02_Memory_Consistency_and_Atomics.md)
- [AMBA ACE and CHI coherence](../01_Architecture_and_PPA/01_CPU_Architecture/06_Coherence_and_Consistency/03_ACE_and_CHI.md)
- [Atomic operations and contention](../01_Architecture_and_PPA/01_CPU_Architecture/06_Coherence_and_Consistency/04_Atomic_Operations.md)

### Core design example

- [XiangShan Kunminghu architecture](../01_Architecture_and_PPA/01_CPU_Architecture/07_Core_Case_Studies/01_Xiangshan_CPU_Design.md)

### Simulation

- [CPU simulation with gem5](../01_Architecture_and_PPA/01_CPU_Architecture/08_Simulation/01_gem5.md) · [Where simulated cycles come from](../01_Architecture_and_PPA/01_CPU_Architecture/08_Simulation/01_gem5.md#where-simulated-cycles-come-from)
- [On-chip network and coherence simulation](../01_Architecture_and_PPA/01_CPU_Architecture/08_Simulation/02_NoC_and_Coherence_Simulation.md)

### AI workloads and serving

- [AI inference serving on CPUs](../01_Architecture_and_PPA/01_CPU_Architecture/09_AI_Workloads_and_Serving/01_End_to_End_AI_Serving_on_CPUs.md)
- [AI operators on CPU hardware](../01_Architecture_and_PPA/01_CPU_Architecture/09_AI_Workloads_and_Serving/02_AI_Operators_on_CPU_Microarchitecture.md)
- [Profiling AI workloads](../01_Architecture_and_PPA/01_CPU_Architecture/09_AI_Workloads_and_Serving/03_Performance_Analysis_Profiling_and_Research_Frontiers.md)
- [AI execution plans and kernels](../01_Architecture_and_PPA/01_CPU_Architecture/09_AI_Workloads_and_Serving/04_CPU_AI_Software_Stack_Implementation_Blueprint.md)
- [Inference scheduling and request state](../01_Architecture_and_PPA/01_CPU_Architecture/09_AI_Workloads_and_Serving/05_CPU_Serving_Runtime_Scheduler_and_State_Implementation_Blueprint.md)
- [Inference verification and deployment](../01_Architecture_and_PPA/01_CPU_Architecture/09_AI_Workloads_and_Serving/06_CPU_AI_Stack_Verification_Operations_and_Deployment_Blueprint.md)

### Implementation and bring-up

- [Implementing a CPU execution core](../01_Architecture_and_PPA/01_CPU_Architecture/10_Implementation_Blueprints/01_Frontend_and_Execution_Core_Implementation_Blueprint.md)
- [Implementing a CPU memory subsystem](../01_Architecture_and_PPA/01_CPU_Architecture/10_Implementation_Blueprints/02_Memory_Translation_and_Coherence_Implementation_Blueprint.md)
- [CPU integration and bring-up](../01_Architecture_and_PPA/01_CPU_Architecture/10_Implementation_Blueprints/03_CPU_Integration_Verification_and_Bringup_Blueprint.md)

## GPU

Relate active warps to useful work. Review [floating-point arithmetic](../00_Fundamentals/04_Floating_Point.md) for the formats and rounding rules.

### Workloads and performance

- [GPU workload limits and design trade-offs](../01_Architecture_and_PPA/02_GPU_Architecture/00_Design_Methodology/01_GPU_Workloads_Performance_and_DSE.md)
- [GPU power, area and timing](../01_Architecture_and_PPA/02_GPU_Architecture/00_Design_Methodology/02_GPU_PPA_and_Physical_Implementation.md)
- [GPU simulation and validation](../01_Architecture_and_PPA/02_GPU_Architecture/00_Design_Methodology/03_GPU_Simulation_Methodology_and_Evidence.md)

### Execution

- [GPU execution architecture](../01_Architecture_and_PPA/02_GPU_Architecture/01_Core_Architecture/01_GPU_Architecture.md)
- [Warp scheduling and occupancy](../01_Architecture_and_PPA/02_GPU_Architecture/01_Core_Architecture/02_SIMT_Scheduling_and_Occupancy.md) · [How an occupancy calculator finds a limit](../01_Architecture_and_PPA/02_GPU_Architecture/01_Core_Architecture/02_SIMT_Scheduling_and_Occupancy.md#how-an-occupancy-calculator-finds-a-limit)
- [Register banks and operand collectors](../01_Architecture_and_PPA/02_GPU_Architecture/01_Core_Architecture/03_Operand_Collectors_Register_Files_and_Scoreboards.md)
- [Thread synchronization and asynchronous pipelines](../01_Architecture_and_PPA/02_GPU_Architecture/01_Core_Architecture/04_Independent_Thread_Scheduling_and_Asynchronous_Pipelines.md)

### Memory

- [GPU memory transactions and shared memory](../01_Architecture_and_PPA/02_GPU_Architecture/02_Memory_System/01_Coalescing_Caches_and_Shared_Memory.md)
- [High-bandwidth memory](../01_Architecture_and_PPA/02_GPU_Architecture/02_Memory_System/02_HBM_and_Advanced_Memory_Systems.md)
- [GPU atomics and synchronization](../01_Architecture_and_PPA/02_GPU_Architecture/02_Memory_System/03_GPU_Atomics_and_Synchronization.md)

### Scaling across devices

- [Multi-GPU communication and scaling](../01_Architecture_and_PPA/02_GPU_Architecture/03_Scale_Up/01_Multi_GPU_Interconnect_and_Execution.md)

### Simulation

- [GPU simulator timing models](../01_Architecture_and_PPA/02_GPU_Architecture/04_Simulation/01_GPU_Simulators.md) · [What a GPU trace can predict](../01_Architecture_and_PPA/02_GPU_Architecture/04_Simulation/01_GPU_Simulators.md#what-a-gpu-trace-can-predict)

### AI workloads and serving

- [Mapping AI operators to GPUs](../01_Architecture_and_PPA/02_GPU_Architecture/05_AI_Workloads_and_Serving/01_AI_Workload_and_Operator_Mapping.md)
- [GPU inference and serving](../01_Architecture_and_PPA/02_GPU_Architecture/05_AI_Workloads_and_Serving/02_End_to_End_GPU_AI_Inference_and_Serving.md)
- [GPU performance diagnosis](../01_Architecture_and_PPA/02_GPU_Architecture/05_AI_Workloads_and_Serving/03_GPU_AI_Performance_Analysis_and_Research_Methods.md)
- [GPU compilation and runtime execution](../01_Architecture_and_PPA/02_GPU_Architecture/05_AI_Workloads_and_Serving/04_GPU_Framework_Compiler_Kernel_and_Runtime_Implementation_Blueprint.md)
- [GPU serving schedules and cache ownership](../01_Architecture_and_PPA/02_GPU_Architecture/05_AI_Workloads_and_Serving/05_GPU_Serving_Engine_Scheduler_and_KV_Implementation_Blueprint.md)
- [GPU serving verification and deployment](../01_Architecture_and_PPA/02_GPU_Architecture/05_AI_Workloads_and_Serving/06_GPU_AI_Stack_Verification_Operations_and_Deployment_Blueprint.md)

### Implementation and bring-up

- [GPU core and tensor pipeline implementation](../01_Architecture_and_PPA/02_GPU_Architecture/06_Implementation_Blueprints/01_SIMT_Core_and_Tensor_Pipeline_Implementation_Blueprint.md)
- [GPU memory and peer access implementation](../01_Architecture_and_PPA/02_GPU_Architecture/06_Implementation_Blueprints/02_GPU_Memory_and_Scale_Up_Implementation_Blueprint.md)
- [GPU verification and hardware bring-up](../01_Architecture_and_PPA/02_GPU_Architecture/06_Implementation_Blueprints/03_GPU_Software_Simulator_Verification_and_Bringup_Blueprint.md)

## NPU

Follow tensors through an accelerator. [Fixed-point arithmetic](../00_Fundamentals/07_DSP_and_Fixed_Point_Hardware.md) explains what changes when the datapath uses fewer bits.

### Workloads and performance

- [NPU workload mapping and design trade-offs](../01_Architecture_and_PPA/03_NPU_Architecture/00_Design_Methodology/01_NPU_Workloads_Performance_and_DSE.md)
- [NPU power, area and timing](../01_Architecture_and_PPA/03_NPU_Architecture/00_Design_Methodology/02_NPU_PPA_and_Physical_Implementation.md)
- [NPU simulation and cycle accounting](../01_Architecture_and_PPA/03_NPU_Architecture/00_Design_Methodology/03_NPU_Simulation_Methodology_and_Evidence.md)

### Compute dataflows

- [NPU accelerator architecture](../01_Architecture_and_PPA/03_NPU_Architecture/01_Compute_Dataflows/01_NPU_Accelerators.md)
- [Systolic arrays and vector dataflows](../01_Architecture_and_PPA/03_NPU_Architecture/01_Compute_Dataflows/02_Systolic_Spatial_and_Vector_Dataflows.md)
- [Transformer and attention engines](../01_Architecture_and_PPA/03_NPU_Architecture/01_Compute_Dataflows/03_Transformer_and_Attention_Engine_Microarchitecture.md)
- [Dynamic sparsity and mixture of experts](../01_Architecture_and_PPA/03_NPU_Architecture/01_Compute_Dataflows/04_Dynamic_Sparsity_MoE_and_Irregular_Execution.md)

### Mapping and memory

- [Tensor tiling and data movement](../01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/01_Tensor_Tiling_and_Data_Movement.md) · [How a compiler chooses a tile](../01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/01_Tensor_Tiling_and_Data_Movement.md#how-a-compiler-chooses-a-tile)
- [Quantization and sparse compression](../01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/02_Sparsity_Quantization_and_Compression.md)
- [Decoupled memory access and execution](../01_Architecture_and_PPA/03_NPU_Architecture/02_Mapping_and_Memory/03_Decoupled_Access_Execute_and_Scratchpad_Scheduling.md)

### System integration

- [NPU host interface and memory visibility](../01_Architecture_and_PPA/03_NPU_Architecture/03_System_Integration/01_Host_Interface_Memory_Visibility_and_Scheduling.md)

### Simulation

- [Accelerator simulators and energy models](../01_Architecture_and_PPA/03_NPU_Architecture/04_Simulation/01_Accelerator_and_NPU_Simulators.md) · [How an array simulator exposes bubbles](../01_Architecture_and_PPA/03_NPU_Architecture/04_Simulation/01_Accelerator_and_NPU_Simulators.md#how-an-array-simulator-exposes-bubbles)

### AI workloads and serving

- [Mapping AI graphs to NPUs](../01_Architecture_and_PPA/03_NPU_Architecture/05_AI_Workloads_and_Serving/01_AI_Workload_and_Graph_Mapping_to_NPUs.md)
- [NPU inference and serving](../01_Architecture_and_PPA/03_NPU_Architecture/05_AI_Workloads_and_Serving/02_End_to_End_AI_Inference_and_Serving_on_NPUs.md)
- [NPU profiling and performance limits](../01_Architecture_and_PPA/03_NPU_Architecture/05_AI_Workloads_and_Serving/03_Performance_Compiler_Profiling_and_Research_Methodology.md)
- [NPU compiler and executable format](../01_Architecture_and_PPA/03_NPU_Architecture/05_AI_Workloads_and_Serving/04_NPU_Compiler_Runtime_and_Executable_Implementation_Blueprint.md)
- [NPU serving schedules and persistent state](../01_Architecture_and_PPA/03_NPU_Architecture/05_AI_Workloads_and_Serving/05_NPU_Serving_Engine_Scheduler_and_State_Implementation_Blueprint.md)
- [NPU serving verification and deployment](../01_Architecture_and_PPA/03_NPU_Architecture/05_AI_Workloads_and_Serving/06_NPU_AI_Stack_Verification_Operations_and_Deployment_Blueprint.md)

### Implementation and bring-up

- [NPU command and arithmetic implementation](../01_Architecture_and_PPA/03_NPU_Architecture/06_Implementation_Blueprints/01_Graph_Compiler_and_Execution_Array_Implementation_Blueprint.md)
- [NPU scratchpad and transfer control](../01_Architecture_and_PPA/03_NPU_Architecture/06_Implementation_Blueprints/02_Scratchpad_DMA_Runtime_and_Serving_Implementation_Blueprint.md)
- [NPU verification and hardware bring-up](../01_Architecture_and_PPA/03_NPU_Architecture/06_Implementation_Blueprints/03_NPU_Verification_Performance_and_Bringup_Blueprint.md)

## SoC

Trace traffic between compute blocks, memory and peripherals. [Flow control](../03_Frontend_RTL_and_Verification/15_Flow_Control_and_FIFOs.md) explains how backpressure travels.

### Workloads and performance

- [Shared resources and system performance](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/00_Design_Methodology/01_SoC_Chiplet_Workloads_Performance_and_DSE.md)
- [Chiplet yield and physical cost](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/00_Design_Methodology/02_SoC_Chiplet_PPA_and_Physical_Implementation.md)
- [Coupled system simulation](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/00_Design_Methodology/03_SoC_Chiplet_Simulation_Methodology_and_Evidence.md)

### System modeling

- [Full-chip performance and thermal modeling](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/01_System_Modeling/01_Full_Chip_Modeling.md)

### Shared memory

- [DDR memory controllers](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/02_Shared_Memory/01_DDR_Controller.md) · [How a controller chooses the next DRAM command](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/02_Shared_Memory/01_DDR_Controller.md#how-a-controller-chooses-the-next-dram-command)
- [DRAM signaling and training](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/02_Shared_Memory/02_DRAM_Device_Protocol_and_Training.md)
- [Memory scheduling and address mapping](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/02_Shared_Memory/03_Memory_Scheduling_and_Address_Mapping.md)
- [System atomics and exclusive access](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/02_Shared_Memory/04_System_Atomics_and_Exclusive_Access.md)

### Bus protocols

- [AMBA bus protocols](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/03_Transaction_Protocols/01_AHB_AXI_APB.md)
- [AXI transfers and low-power handshakes](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/03_Transaction_Protocols/02_AMBA_Family_Signals_and_Low_Power_Interfaces.md)

### On-chip networks

- [On-chip networks](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/01_Network_on_Chip.md)
- [Routing and deadlock prevention](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/02_Routing_Flow_Control_and_Deadlock.md) · [How a deadlock checker turns routes into a graph](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/02_Routing_Flow_Control_and_Deadlock.md#how-a-deadlock-checker-turns-routes-into-a-graph)
- [Router pipelines and arbitration](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/03_Router_Microarchitecture.md)
- [Network topology and traffic placement](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/04_On_Chip_Networks/04_Topology_Selection_and_Performance_Analysis.md)

### I/O and chiplets

- [Service guarantees and device coherence](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/05_IO_and_Chiplets/01_QoS_Ordering_and_IO_Coherence.md)
- [Chiplets and Compute Express Link](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/05_IO_and_Chiplets/02_Chiplets_CXL_and_Die_to_Die.md)
- [High-speed links and peripheral buses](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/05_IO_and_Chiplets/03_High_Speed_IO_and_Peripheral_Protocols.md)
- [PCIe transactions and address windows](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/05_IO_and_Chiplets/04_PCIe_Protocol_Deep_Dive.md)
- [Interrupt delivery and service](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/05_IO_and_Chiplets/05_Interrupt_Architecture.md)

### Simulation

- [DRAM simulation and measurement](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/06_Simulation/01_DRAM_Simulators.md) · [Why trace replay and a live model disagree](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/06_Simulation/01_DRAM_Simulators.md#why-trace-replay-and-a-live-model-disagree)

### AI workloads and serving

- [AI serving across heterogeneous chips](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/07_AI_Workloads_and_Serving/01_End_to_End_AI_Serving_on_SoCs_and_Chiplets.md)
- [Tensor traffic and chiplet placement](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/07_AI_Workloads_and_Serving/02_AI_Workload_Mapping_to_SoC_Memory_NoC_and_Chiplets.md)
- [Serving capacity and queueing delay](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/07_AI_Workloads_and_Serving/03_AI_Serving_Performance_Analysis_and_Research_Methodology.md)
- [AI platform control and placement](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/07_AI_Workloads_and_Serving/04_Heterogeneous_AI_Platform_and_Control_Plane_Implementation_Blueprint.md)
- [Distributed inference state transfer](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/07_AI_Workloads_and_Serving/05_Distributed_AI_Serving_Data_Plane_and_State_Implementation_Blueprint.md)
- [AI platform reliability and deployment](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/07_AI_Workloads_and_Serving/06_AI_Platform_Verification_Operations_and_Deployment_Blueprint.md)

### Implementation and bring-up

- [System address maps and memory integration](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/08_Implementation_Blueprints/01_Address_Map_Protocols_and_Memory_Integration_Blueprint.md)
- [Device and chiplet integration](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/08_Implementation_Blueprints/02_NoC_QoS_IO_and_Chiplet_Integration_Blueprint.md)
- [Full-chip integration and bring-up](../01_Architecture_and_PPA/04_SoC_and_Chiplet_Architecture/08_Implementation_Blueprints/03_Full_Chip_Integration_Verification_and_Bringup_Blueprint.md)

## Power

Connect device switching to the measured power of a complete chip. [CMOS fundamentals](../00_Fundamentals/01_CMOS_Fundamentals.md) covers the load that each transition charges.

### Energy and power domains

- [Switching energy and leakage](../02_Power_and_Low_Power/01_Power_Fundamentals.md)
- [Activity and workload phases](../02_Power_and_Low_Power/02_Block_Activity_and_Power.md) · [How an activity engine propagates probability](../02_Power_and_Low_Power/02_Block_Activity_and_Power.md#how-an-activity-engine-propagates-probability)
- [Power domains and shared supplies](../02_Power_and_Low_Power/03_Low_Power_Architecture_and_Domain_Partitioning.md)
- [Choosing a power reduction technique](../02_Power_and_Low_Power/04_Power_Reduction_Techniques.md)
- [Power intent and boundary cells](../02_Power_and_Low_Power/05_UPF_and_CPF_Power_Intent.md) · [How power intent changes the design graph](../02_Power_and_Low_Power/05_UPF_and_CPF_Power_Intent.md#how-power-intent-changes-the-design-graph)
- [Power and supply integrity signoff](../02_Power_and_Low_Power/06_Power_Analysis_and_Signoff.md)

### Power management

- [Power switches and retained state](../02_Power_and_Low_Power/07_Power_Gating_Retention_and_Wake_Sequencing.md)
- [Runtime voltage and frequency control](../02_Power_and_Low_Power/08_Runtime_Power_Management_and_Adaptive_Voltage_Frequency.md)
- [Clock gating and operand isolation](../02_Power_and_Low_Power/09_RTL_Low_Power_Design_and_Coding.md)
- [Power-aware verification](../02_Power_and_Low_Power/10_Power_Aware_Verification_and_UPF_Checking.md)
- [Processor and accelerator power](../02_Power_and_Low_Power/11_Low_Power_in_CPU_GPU_and_NPU.md)

### Modeling and measurement

- [Event-based power models](../02_Power_and_Low_Power/12_Architectural_and_RTL_Power_Modeling.md) · [How a power estimator fits coefficients](../02_Power_and_Low_Power/12_Architectural_and_RTL_Power_Modeling.md#how-a-power-estimator-fits-coefficients)
- [Characterizing cells and memories](../02_Power_and_Low_Power/13_Cell_Macro_and_IP_Power_Characterization.md)
- [Pre-silicon power analysis](../02_Power_and_Low_Power/14_Pre_Silicon_Power_Analysis_Workflow.md) · [How an analysis tool turns activity into watts](../02_Power_and_Low_Power/14_Pre_Silicon_Power_Analysis_Workflow.md#how-an-analysis-tool-turns-activity-into-watts)
- [Voltage drop and transient demand](../02_Power_and_Low_Power/15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md) · [How the static rail solver builds its matrix](../02_Power_and_Low_Power/15_PDN_Static_and_Dynamic_IR_Drop_Analysis.md#how-the-static-rail-solver-builds-its-matrix)
- [Electromigration and self-heating](../02_Power_and_Low_Power/16_EM_Electrothermal_and_Reliability_Signoff.md) · [How temperature and resistance couple](../02_Power_and_Low_Power/16_EM_Electrothermal_and_Reliability_Signoff.md#how-temperature-and-resistance-couple)
- [Correlating power models with silicon](../02_Power_and_Low_Power/17_Post_Silicon_Power_Characterization_and_Correlation.md) · [How to align measurements with a model](../02_Power_and_Low_Power/17_Post_Silicon_Power_Characterization_and_Correlation.md#how-to-align-measurements-with-a-model)
- [Closing a product power budget](../02_Power_and_Low_Power/18_Chip_Power_Engineering_Closure_and_Case_Studies.md)

## RTL

Define the state a circuit stores, then check its behavior under stalls, resets and clock crossings. Review [storage elements](../00_Fundamentals/02_Logic_Building_Blocks.md) for the sampling rules.

### RTL and clocks

- [Register-transfer level design](../03_Frontend_RTL_and_Verification/01_RTL_Design_Methodology.md)
- [SystemVerilog types and arithmetic widths](../03_Frontend_RTL_and_Verification/02_Data_Types_and_Basics.md)
- [Simulation scheduling and process communication](../03_Frontend_RTL_and_Verification/03_Procedural_Processes_and_IPC.md)
- [Clock division and switching](../03_Frontend_RTL_and_Verification/04_Clock_Division_and_Switching.md)
- [Clock generation and distribution](../03_Frontend_RTL_and_Verification/05_PLL_DLL_and_Clock_Distribution.md)
- [Clock-domain crossings](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md) · [What a crossing checker can infer](../03_Frontend_RTL_and_Verification/06_Async_Design_and_CDC.md#what-a-crossing-checker-can-infer)
- [Lint and crossing signoff](../03_Frontend_RTL_and_Verification/07_Lint_CDC_RDC_Signoff.md) · [Why a waiver needs a functional argument](../03_Frontend_RTL_and_Verification/07_Lint_CDC_RDC_Signoff.md#why-a-waiver-needs-a-functional-argument)

### Verification methods

- [Constrained random verification](../03_Frontend_RTL_and_Verification/08_OOP_and_Randomization.md) · [What a constraint solver samples](../03_Frontend_RTL_and_Verification/08_OOP_and_Randomization.md#what-a-constraint-solver-samples)
- [Assertions and coverage](../03_Frontend_RTL_and_Verification/09_Assertions_and_Coverage.md) · [How a temporal assertion runs](../03_Frontend_RTL_and_Verification/09_Assertions_and_Coverage.md#how-a-temporal-assertion-runs)
- [UVM testbench architecture](../03_Frontend_RTL_and_Verification/10_UVM_Methodology.md)
- [Verification planning and closure](../03_Frontend_RTL_and_Verification/11_Verification_Planning_and_Coverage_Closure.md)
- [Formal verification and equivalence](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md) · [What a bounded model checker asks](../03_Frontend_RTL_and_Verification/12_Formal_Verification.md#what-a-bounded-model-checker-asks)
- [Gate-level simulation and emulation](../03_Frontend_RTL_and_Verification/13_Gate_Level_Sim_and_Emulation.md)

### Reusable circuits

- [Pipeline and arbitration design](../03_Frontend_RTL_and_Verification/14_RTL_Design_Patterns.md)
- [Flow control and queues](../03_Frontend_RTL_and_Verification/15_Flow_Control_and_FIFOs.md)
- [Fixed-point arithmetic and memory behavior](../03_Frontend_RTL_and_Verification/16_Arithmetic_and_Memory_RTL.md)

## Synthesis

Follow an [RTL description](../03_Frontend_RTL_and_Verification/01_RTL_Design_Methodology.md) into a netlist of library cells under timing constraints.

- [Logic synthesis and technology mapping](../04_Synthesis/01_Synthesis_and_Optimization.md) · [How Boolean rewriting and mapping interact](../04_Synthesis/01_Synthesis_and_Optimization.md#3-how-the-search-changes-structure)
- [Timing constraints and exceptions](../04_Synthesis/02_Constraints_SDC.md) · [How constraints choose edge pairs](../04_Synthesis/02_Constraints_SDC.md#how-constraints-choose-edge-pairs)
- [Standard cells and library characterization](../04_Synthesis/03_Standard_Cell_Libraries_and_Characterization.md) · [How characterization finds a constraint](../04_Synthesis/03_Standard_Cell_Libraries_and_Characterization.md#how-characterization-finds-a-constraint)
- [Synthesis flow and timing closure](../04_Synthesis/04_Synthesis_Flow_and_QoR_Closure.md) · [How incremental optimization ranks a repair](../04_Synthesis/04_Synthesis_Flow_and_QoR_Closure.md#how-incremental-optimization-ranks-a-repair)
- [Physical synthesis and partition planning](../04_Synthesis/05_Physical_Synthesis_and_Design_Planning.md) · [How estimated wire delay enters synthesis](../04_Synthesis/05_Physical_Synthesis_and_Design_Planning.md#how-estimated-wire-delay-enters-synthesis)

## Layout

Turn a netlist into a layout. The [cell library](../04_Synthesis/03_Standard_Cell_Libraries_and_Characterization.md) and [timing constraints](../04_Synthesis/02_Constraints_SDC.md) define the starting assumptions.

- [Physical implementation](../05_Backend_Physical_Design/01_Physical_Design.md)
- [Signal integrity and reliability](../05_Backend_Physical_Design/02_Signal_Integrity_Reliability.md) · [How a noise engine filters aggressors](../05_Backend_Physical_Design/02_Signal_Integrity_Reliability.md#how-a-noise-engine-filters-aggressors)
- [Floorplanning and power delivery](../05_Backend_Physical_Design/03_Floorplanning_and_Power_Planning.md)
- [Placement and legalization](../05_Backend_Physical_Design/04_Placement_Legalization_and_Optimization.md) · [How an analytical placer moves cells](../05_Backend_Physical_Design/04_Placement_Legalization_and_Optimization.md#how-an-analytical-placer-moves-cells)
- [Clock tree synthesis](../05_Backend_Physical_Design/05_Clock_Tree_Synthesis.md) · [How a clock-tree builder selects branches](../05_Backend_Physical_Design/05_Clock_Tree_Synthesis.md#how-a-clock-tree-builder-selects-branches)
- [Routing and parasitic extraction](../05_Backend_Physical_Design/06_Routing_and_Parasitic_Extraction.md) · [How congestion changes a route](../05_Backend_Physical_Design/06_Routing_and_Parasitic_Extraction.md#how-congestion-changes-a-route)

## Signoff

Check the implemented chip against timing, test and manufacturing requirements. [Clock trees](../05_Backend_Physical_Design/05_Clock_Tree_Synthesis.md) and [extraction](../05_Backend_Physical_Design/06_Routing_and_Parasitic_Extraction.md) supply the delays.

- [Static timing analysis](../06_Signoff/01_STA.md) · [How a timer propagates arrival and required times](../06_Signoff/01_STA.md#2-how-a-timer-evaluates-a-network)
- [Scan and automatic test pattern generation](../06_Signoff/02_DFT_and_ATPG.md) · [How automatic test pattern generation finds a vector](../06_Signoff/02_DFT_and_ATPG.md#how-automatic-test-pattern-generation-finds-a-vector)
- [Physical verification](../06_Signoff/03_Physical_Verification_DRC_LVS.md) · [Why two layout checks see different errors](../06_Signoff/03_Physical_Verification_DRC_LVS.md#why-two-layout-checks-see-different-errors)
- [Signoff and engineering changes](../06_Signoff/04_Signoff_Orchestration_ECO_and_Tapeout_Readiness.md)

## Manufacturing

Connect the [tapeout review](../06_Signoff/04_Signoff_Orchestration_ECO_and_Tapeout_Readiness.md) to fabrication, packaging and measurements on the first devices.

- [Fabrication and yield](../07_Manufacturing_and_Bringup/01_Fabrication_Process.md) · [Why mask preparation moves drawn edges](../07_Manufacturing_and_Bringup/01_Fabrication_Process.md#why-mask-preparation-moves-drawn-edges)
- [Packaging and thermal design](../07_Manufacturing_and_Bringup/02_IC_Packaging.md) · [How a package model predicts rail noise](../07_Manufacturing_and_Bringup/02_IC_Packaging.md#how-a-package-model-predicts-rail-noise)
- [Tapeout and silicon bring-up](../07_Manufacturing_and_Bringup/03_Tapeout_and_Post_Silicon_Bringup.md) · [How a tester searches a voltage boundary](../07_Manufacturing_and_Bringup/03_Tapeout_and_Post_Silicon_Bringup.md#how-a-tester-searches-a-voltage-boundary)

## Engineering

Examine the assumptions, tools and checks shared by design teams throughout the [design flow](Design_Flow.md).

- [Hardware security architecture](../08_Cross_Cutting_Engineering/01_Hardware_Security_Architecture.md) · [What an access-policy checker proves](../08_Cross_Cutting_Engineering/01_Hardware_Security_Architecture.md#what-an-access-policy-checker-proves)
- [Functional safety and reliability](../08_Cross_Cutting_Engineering/02_Functional_Safety_and_Reliability_Engineering.md) · [How a fault campaign earns a coverage claim](../08_Cross_Cutting_Engineering/02_Functional_Safety_and_Reliability_Engineering.md#how-a-fault-campaign-earns-a-coverage-claim)
- [Design automation and reproducibility](../08_Cross_Cutting_Engineering/03_Design_Methodology_and_EDA_Infrastructure.md) · [How a build system decides what to rerun](../08_Cross_Cutting_Engineering/03_Design_Methodology_and_EDA_Infrastructure.md#how-a-build-system-decides-what-to-rerun)
- [Reusable block integration and register generation](../08_Cross_Cutting_Engineering/04_IP_Reuse_Integration_and_Register_Automation.md) · [How a register generator resolves simultaneous updates](../08_Cross_Cutting_Engineering/04_IP_Reuse_Integration_and_Register_Automation.md#how-a-register-generator-resolves-simultaneous-updates)
- [How EDA tools search for an implementation](../08_Cross_Cutting_Engineering/05_EDA_Tools_and_Algorithms.md)

[Back to the chapter list](#chapters) · [Interview questions by subject](../interview_prep/00_Index.md)
