# WiGaruda: The Super Checklist (Roadmap to Excellence)

This is the definitive checklist for the **WiGaruda** system (SMA Darma Yudha). It tracks every milestone from the first packet to the final scientific validation.

---

## 🟢 Phase 0: The Foundation (ACCOMPLISHED)
*We have built the "DNA" of the system. The single-link pipeline is verified.*

- [x] **CSI Extraction Verified**: Successfully captured 192/64 subcarriers on ESP32.
- [x] **Binary Streaming**: Established the `EPSC` protocol for high-speed UART.
- [x] **Stability Test**: Completed 10-minute continuous error-free recording.
- [x] **Research Compendium**: Finalized the mathematical theory for SAGE, ST-GCN, and Mamba SSM.
- [x] **Baud Rate Optimization**: Proven stability at 921,600 baud (preparing for 2M).

---

## 🟡 Phase 1: Mesh Infrastructure (The Setup)
*Moving from 1-to-1 to a 16-Link Sensing Grid.*

- [ ] **Hardware Inventory**: Acquire 8 boards total (5x ESP32, 3x ESP-01).
- [ ] **Power Management**: Set up isolated power (Power banks) for all 4 transmitters.
- [ ] **The Hub**: Secure a **Powered USB 3.0 Hub** for the 4 receivers.
- [ ] **Deployment**: Mount Zenith node (TX) and Corner nodes (TX) in the test environment.

---

## 🟡 Phase 2: Mesh Firmware (Legacy Lock)
*Ensuring every node speaks the same "Physical Language."*

- [ ] **ESP-01 TX Code**: Program transmitters to fire custom UDP packets at 100Hz.
- [ ] **ESP32 "Legacy Lock"**: Force all transmitters into 802.11g mode (64 subcarriers).
- [ ] **Promiscuous Sniffer**: Rewrite Receiver code to listen to multiple MACs without connecting.
- [ ] **MAC Mapping**: Hardcode the 4 Transmitter MAC addresses into the receiver filters.

---

## 🟡 Phase 3: Data Pipeline (The Matrix)
*Collecting the Big Data snapshots.*

- [ ] **16-Link Parser**: Update Python script to sort 4 RX streams into one 16-link matrix.
- [ ] **Binary Storage**: Move from `.csv` to `.npy` (NumPy) logging for speed/size.
- [ ] **Pre-processing Engine**:
    - [ ] Static Baseline Subtraction (Background Removal).
    - [ ] Magnitude Normalization (Smoothing).
    - [ ] PCA (Top-3 Principal Components extraction).

---

## 🟡 Phase 4: AI Development (The Brain)
*Teaching the machine to "See" movement and breath.*

- [ ] **Dataset Acquisition**: Collect 10,000 samples of Sitting, Standing, Walking, and Falling.
- [ ] **ST-GCN Training**: Build the Spatial Graph to detect the "Shadow" of a fall.
- [ ] **Mamba SSM Integration**: Implement the Selective State Space model for breath rhythm.
- [ ] **Adversarial Tuning (GRL)**: Train the model across Room A and Room B to ensure domain independence.

---

## 🟡 Phase 5: Scientific Validation (Full Testing)
*Proving the system to the judges.*

- [ ] **F1-Score Mastery**: Achieve >95% accuracy on falling detection across 5 different environments.
- [ ] **MAE Verification**: Use ARI Timer to prove the Respiration error is less than 1 breath/min.
- [ ] **Ablation Study**: Prove that "WiGaruda Purification" (SAGE/PCA) actually makes the AI better.
- [ ] **Final Report**: Export graphs (Confusion Matrix, Loss Curves, FFT Spectrograms) for the proposal.

---

## 🏁 The Goal
**A system that detects a fall in 100ms and tracks heartbeats through walls, without ever using a camera.** 🚀
