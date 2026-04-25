# WiGaruda 16-Link Mesh Strategy: The "Legacy Unified" Approach

## 1. The Core Philosophy: **Consistency Over Complexity**

To achieve high-accuracy Sensing (Falling & Respiration), your AI needs **Stable Input Dimensions**. 
- **Legacy Baseline**: We will lock every Transmitter (ESP-01 and ESP32) to **802.11g (OFDM)**.
- **The Result**: Every packet on the mesh will trigger a 64-entry CSI buffer on the ESP32 receivers.

## 2. Updated Implementation Logic (Mesh Node Tracking)

The ESP32 Receivers will use **MAC Filtering** to identify which of the 16 links the data belongs to.

```c
// Inside csi_cb
for (int i=0; i < 4; i++) {
    if (memcmp(info->mac, MESH_TX_MACS[i], 6) == 0) {
        // Tag packet with TX_ID [0-3] and stream
        send_binary_with_tag(info, i); 
    }
}
```

## 3. Data Flow & Machine Learning (16-Node Grid)

1.  **Preprocessing**: The Python parser will collect snapshots from 4 RX boards.
2.  **Tensor Shape**: Each sensing frame will be shaped $(16, 64, 2)$ — representing 16 links, 64 subcarriers, and Complex values.
3.  **Adaptive Engines**:
    - **Falling (Macro)**: ST-GCN detects spatial surges across the 16 links.
    - **Respiration (Micro)**: Mamba SSM tracks periodic phase rotations in the center subcarriers $(32 \pm 5)$.

## 4. Hardware Calibration Checklist

- [ ] **Baud Rate**: Increase all 4 Receivers to **2,000,000 baud** for throughput.
- [ ] **Channel Lock**: All 8 boards MUST be on **Channel 6**.
- [ ] **Protocol Lock**: ESP32 TX must be set to `WIFI_PROTOCOL_11B | WIFI_PROTOCOL_11G`.
- [ ] **Power**: Use isolated power for Transmitters to avoid cross-link phase noise.
