# WiGaruda: Microscopic Technical Pathway

This is the "Zero-Ambiguity" instructions set for the WiGaruda Mesh. 

---

## 🏗️ Hardware Layer (The Physical Rig)
- [ ] **Receiver Array**:
    - 4x ESP32 Boards.
    - Connected to a **Powered USB 3.0 Hub** (Minimum 2A per port capacity).
    - Mounted in a rectangular grid (4 corners/walls).
- [ ] **Transmitter Array**:
    - 1x ESP32 (Master TX - Zenith/Ceiling).
    - 3x ESP-01 (Side TX - Corner placements).
    - Powered by independent 5V power sources to reduce Phase Correlation noise.

---

## 📡 Firmware Layer (The "Legacy-Lock" Protocol)

### 1. Transmitter Configuration (TX)
- [ ] **Protocol**: `WIFI_PROTOCOL_11B | WIFI_PROTOCOL_11G` (802.11g Legacy).
- [ ] **Channel**: Fixed to **Channel 6** (2437 MHz).
- [ ] **Payload**: Send a raw 32-byte UDP packet containing:
    - Bytes 0-3: `SYNC` Header.
    - Bytes 4-7: Local Microsecond Timestamp (32-bit).
    - Bytes 8-11: Rolling Sequence Number (to detect packet loss).
- [ ] **Rate**: Lock to **100 Hz** ($10ms$ delay between packets).

### 2. Receiver Configuration (RX)
- [ ] **Baud Rate**: `2,000,000` (UART0).
- [ ] **Sniffer Mode**: `esp_wifi_set_promiscuous(true)` + `WIFI_PROMIS_FILTER_MASK_MGMT | WIFI_PROMIS_FILTER_MASK_DATA`.
- [ ] **The "CSI Filter" Logic**:
    - Compare `info->mac` against a hardcoded array of the 4 TX MAC addresses.
    - **Buffer Enforcer**: Check `info->len == 64`. If not 64, discard (prevents 11n interference).
- [ ] **Binary Streaming**:
    - Format: `[EPSC_HEAD][TX_ID][TIMESTAMP_LE][CSI_BYTES]`.
    - Use `uart_write_bytes()` directly for performance; avoid `printf`.

---

## 🐍 Data Pipeline (The "Complex" Harvester)

### 1. Multi-Threaded Binary Ingestion
- [ ] **Core Architecture**: `multiprocessing.Process` pool with one dedicated listener per COM port.
- [ ] **Serial Resilience**:
    - Implement a **Ring Buffer** to prevent UART overflow at 2,000,000 baud.
    - Validate every packet with the `EPSC` (CSI) and `EPSD` (Data) magic headers.
    - Detect "Partial Frames" and auto-realign the serial pointer.

### 2. The 16-Link Time-Synchronizer
- [ ] **Temporal Windowing**:
    - Use a **$20ms$ Jitter Buffer** to wait for data from all 4 RX nodes.
    - Use the Master TX's `Sequence ID` as the primary key for alignment.
- [ ] **Link Outage Handling**:
    - Implement **Linear Interpolation** or **Zero-Order Hold** if one of the 16 links drops a packet.
    - Log "Link Health" percentage in real-time.

### 3. Physics-Based Data Purification (Preprocessing)
- [ ] **Phase Cleansing**:
    - **CFO Correction**: Remove Carrier Frequency Offset using pilot subcarriers ($\pm 7, \pm 21$).
    - **Unwrapping**: Linearize Phase across the 64 subcarriers.
- [ ] **Signal Filtering**:
    - **Hampel Filter**: Remove "Explosive" spikes caused by Wi-Fi interference.
    - **Butterworth LPF**: Lock signals to $0.3Hz - 6Hz$ (Human movement range).
- [ ] **Feature Extraction**:
    - **Static Baseline Subtraction**: Continuously update a "Background" average and subtract it.
    - **SAGE Algorithm**: Run iterative decomposition to extract the "Dynamic Multipath Component" $(L=3)$.
    - **PCA (N=3)**: Down-sample the 64 subcarriers to the 3 most informative "Principle Components."

### 4. Machine Learning Tensors
- [ ] **Final Shape**: Prepare a $(T, 16, 3, 2)$ tensor (Time, Links, PCA-Components, Real/Imag).
- [ ] **GRL Labeling**: Split datasets by room geometry for the **Domain Adversarial** training phase.

---

## 🧠 AI Layer (Sensing Engines)

### 1. The Purification Engine (Preprocessing)
- [ ] **SAGE Module**: Implement the 3-path decomposition ($L=3$).
    - Path 1: LoS (Line of Sight - Static).
    - Path 2 & 3: Multi-path (Dynamic).
- [ ] **PCA Reduction**: Extract the first 3 components to increase SNR by $12dB$.

### 2. The ST-GCN Architecture (Falling)
- [ ] **Graph Design**:
    - **Nodes**: 4 (The 4 RX positions).
    - **Features**: $(TX_1, TX_2, TX_3, TX_4)$ per node.
    - **Layer Depth**: 3 Graph-Conv Layers + 1 Global Average Pooling.

### 3. The Mamba SSM (Respiration)
- [ ] **Selectivity**: Mask out subcarriers $[0 \dots 5]$ and $[59 \dots 63]$ (Edge noise).
- [ ] **Memory Recurrence**: Focus on 1Hz – 4Hz frequency bands (Scanning for periodic breath cycles).

---

## 🧪 Experimental Validation (The Proof)

### 1. Environment Robustness (The GRL Test)
- [ ] Collect 5 minutes of data in **Room A**.
- [ ] Collect 5 minutes of data in **Room B**.
- [ ] Run the **Gradient Reversal Layer** training.
- [ ] **Success Metric**: Accuracy drop when moving from A to B must be $<5\%$.

### 2. Final "Super-Check"
- [ ] **Test**: Simulate a "Double Fall" (two people).
- [ ] **Verification**: Ensure the ST-GCN separates the spatial disturbances correctly.
- [ ] **Respiration**: Measure 10 breaths/min and verify with 10 beats/min precision.
