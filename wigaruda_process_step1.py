"""
WiGaruda Step 1: Raw CSI -> Purified Signal
Based on Proposal Bab 3.3 (Purifikasi Sinyal Fisik)

Input:  csi_data_10min.csv (raw 192-subcarrier CSI)
Output: Visualizations + SNR measurements
"""
import csv
import math
import os
import struct

# ============================================================
# CONFIG
# ============================================================
FILE = "csi_data_10min.csv"
MAX_PACKETS = 5000  # Process first 5000 packets for speed

# ============================================================
# STEP 0: LOAD RAW CSI INTO COMPLEX ARRAYS
# ============================================================
print("=" * 60)
print("WIGARUDA SIGNAL PROCESSOR - STEP 1")
print("=" * 60)

packets = []
with open(FILE, 'r') as f:
    reader = csv.DictReader(f)
    count = 0
    for row in reader:
        if count >= MAX_PACKETS:
            break
        sc_count = int(row['SubcarrierCount'])
        timestamp = float(row['Timestamp'])
        
        # Parse I/Q pairs into complex numbers
        csi_complex = []
        for j in range(sc_count):
            try:
                real = float(row[f'SC{j}_Real'])
                imag = float(row[f'SC{j}_Imag'])
                csi_complex.append((real, imag))
            except (KeyError, ValueError):
                csi_complex.append((0.0, 0.0))
        
        packets.append({
            'time': timestamp,
            'sc_count': sc_count,
            'csi': csi_complex
        })
        count += 1

print(f"Loaded {len(packets)} packets")
print(f"Subcarriers per packet: {packets[0]['sc_count']}")
duration = packets[-1]['time'] - packets[0]['time']
print(f"Time span: {duration:.1f} seconds")
print(f"Packet rate: {len(packets)/duration:.1f} pkt/s")

SC = packets[0]['sc_count']  # 192

# ============================================================
# STEP 1: COMPUTE MAGNITUDE & PHASE (RAW)
# ============================================================
print("\n--- STEP 1: Magnitude & Phase ---")

# Build matrices: [packet_index][subcarrier_index]
mag_matrix = []
phase_matrix = []

for pkt in packets:
    mags = []
    phases = []
    for (r, i) in pkt['csi']:
        mag = math.sqrt(r*r + i*i)
        phase = math.atan2(i, r)
        mags.append(mag)
        phases.append(phase)
    mag_matrix.append(mags)
    phase_matrix.append(phases)

# Quick stats on a few subcarriers
test_scs = [10, 32, 50, 96, 150]
print(f"\n{'SC':>5} | {'Mean Mag':>10} | {'StdDev':>10} | {'Stability':>10}")
print("-" * 50)
for sc in test_scs:
    if sc >= SC:
        continue
    vals = [mag_matrix[t][sc] for t in range(len(packets))]
    mean = sum(vals) / len(vals)
    var = sum((x - mean)**2 for x in vals) / len(vals)
    std = math.sqrt(var)
    stab = (1.0 - std/mean) * 100 if mean > 0 else 0
    print(f"{sc:>5} | {mean:>10.2f} | {std:>10.2f} | {stab:>9.1f}%")

# ============================================================
# STEP 2: BASELINE SUBTRACTION (Proposal 3.3 step 2a)
# ============================================================
print("\n--- STEP 2: Baseline Subtraction ---")
print("Using first 500 packets (~5 sec) as 'empty room' baseline")

BASELINE_PKTS = 500

# Compute average complex CSI over baseline period
baseline_real = [0.0] * SC
baseline_imag = [0.0] * SC

for t in range(BASELINE_PKTS):
    for sc in range(SC):
        r, i = packets[t]['csi'][sc]
        baseline_real[sc] += r
        baseline_imag[sc] += i

for sc in range(SC):
    baseline_real[sc] /= BASELINE_PKTS
    baseline_imag[sc] /= BASELINE_PKTS

# Subtract baseline from all packets
mag_purified = []
for t in range(len(packets)):
    mags = []
    for sc in range(SC):
        r, i = packets[t]['csi'][sc]
        dr = r - baseline_real[sc]
        di = i - baseline_imag[sc]
        mag = math.sqrt(dr*dr + di*di)
        mags.append(mag)
    mag_purified.append(mags)

print("Baseline subtracted. Comparing SNR...")

# ============================================================
# STEP 3: SNR MEASUREMENT (Proposal Rumusan Masalah #1)
# ============================================================
print("\n--- STEP 3: SNR Before vs After ---")

# SNR = 10 * log10(signal_power / noise_power)
# Signal = variance of dynamic component
# Noise = variance of static baseline period

# BEFORE purification (raw magnitude)
for sc in test_scs:
    if sc >= SC:
        continue
    
    # Signal power: variance across ALL packets
    raw_vals = [mag_matrix[t][sc] for t in range(BASELINE_PKTS, len(packets))]
    raw_mean = sum(raw_vals) / len(raw_vals)
    raw_signal = sum((x - raw_mean)**2 for x in raw_vals) / len(raw_vals)
    
    # Noise power: variance during baseline (should be low if room is empty)
    noise_vals = [mag_matrix[t][sc] for t in range(BASELINE_PKTS)]
    noise_mean = sum(noise_vals) / len(noise_vals)
    noise_power = sum((x - noise_mean)**2 for x in noise_vals) / len(noise_vals)
    
    snr_raw = 10 * math.log10(raw_signal / noise_power) if noise_power > 0 else 0
    
    # AFTER purification
    pur_vals = [mag_purified[t][sc] for t in range(BASELINE_PKTS, len(packets))]
    pur_mean = sum(pur_vals) / len(pur_vals)
    pur_signal = sum((x - pur_mean)**2 for x in pur_vals) / len(pur_vals)
    
    pur_noise_vals = [mag_purified[t][sc] for t in range(BASELINE_PKTS)]
    pur_noise_mean = sum(pur_noise_vals) / len(pur_noise_vals)
    pur_noise = sum((x - pur_noise_mean)**2 for x in pur_noise_vals) / len(pur_noise_vals)
    
    snr_pur = 10 * math.log10(pur_signal / pur_noise) if pur_noise > 0 else 0
    
    improvement = snr_pur - snr_raw
    print(f"  SC{sc:>3}: Raw SNR = {snr_raw:>6.2f} dB | Purified SNR = {snr_pur:>6.2f} dB | Gain = {improvement:>+.2f} dB")

# ============================================================
# STEP 4: SFO CORRECTION (Proposal 3.3 step 2c)
# ============================================================
print("\n--- STEP 4: SFO Phase Correction ---")

# For each packet, compute phase slope across subcarriers via linear regression
# Then subtract the slope to get "clean" phase

def linear_regression(x_vals, y_vals):
    """Simple least-squares linear fit: y = a + b*x"""
    n = len(x_vals)
    sx = sum(x_vals)
    sy = sum(y_vals)
    sxy = sum(x * y for x, y in zip(x_vals, y_vals))
    sxx = sum(x * x for x in x_vals)
    denom = n * sxx - sx * sx
    if abs(denom) < 1e-12:
        return 0, 0
    b = (n * sxy - sx * sy) / denom
    a = (sy - b * sx) / n
    return a, b

# Show phase slope stats
slopes = []
for t in range(0, min(1000, len(packets))):
    x = list(range(SC))
    y = phase_matrix[t]
    a, b = linear_regression(x, y)
    slopes.append(b)

avg_slope = sum(slopes) / len(slopes)
max_slope = max(slopes)
min_slope = min(slopes)
print(f"  Phase slope stats (first 1000 pkts):")
print(f"  Average slope: {avg_slope:.6f} rad/subcarrier")
print(f"  Min slope:     {min_slope:.6f}")
print(f"  Max slope:     {max_slope:.6f}")
print(f"  (Non-zero slope = SFO distortion. Correction removes this.)")

# Apply SFO correction
phase_corrected = []
for t in range(len(packets)):
    x = list(range(SC))
    y = phase_matrix[t]
    a, b = linear_regression(x, y)
    corrected = [y[sc] - (a + b * sc) for sc in range(SC)]
    phase_corrected.append(corrected)

print("  SFO correction applied to all packets.")

# ============================================================
# STEP 5: SUMMARY OUTPUT
# ============================================================
print("\n" + "=" * 60)
print("PROCESSING COMPLETE")
print("=" * 60)
print(f"Total packets processed: {len(packets)}")
print(f"Subcarriers: {SC}")
print(f"Pipeline applied:")
print(f"  [x] Raw I/Q -> Magnitude + Phase")
print(f"  [x] Baseline Subtraction (first {BASELINE_PKTS} pkts as reference)")
print(f"  [x] SNR Before vs After comparison")
print(f"  [x] SFO Phase Correction (linear regression)")
print(f"\nNext steps:")
print(f"  [ ] PCA (Top-3 components)")
print(f"  [ ] SAGE multipath decomposition")
print(f"  [ ] Activity-labeled recording for ML training")

# ============================================================
# STEP 6: SAVE SUMMARY TO FILE  
# ============================================================
summary_file = "PROCESSING_RESULTS.txt"
with open(summary_file, 'w') as f:
    f.write("WIGARUDA SIGNAL PROCESSING RESULTS\n")
    f.write(f"Source: {FILE}\n")
    f.write(f"Packets: {len(packets)}\n")
    f.write(f"Subcarriers: {SC}\n")
    f.write(f"Duration: {duration:.1f}s\n")
    f.write(f"Rate: {len(packets)/duration:.1f} pkt/s\n\n")
    
    f.write("MAGNITUDE STABILITY:\n")
    for sc in test_scs:
        if sc >= SC:
            continue
        vals = [mag_matrix[t][sc] for t in range(len(packets))]
        mean = sum(vals) / len(vals)
        var = sum((x - mean)**2 for x in vals) / len(vals)
        std = math.sqrt(var)
        stab = (1.0 - std/mean) * 100 if mean > 0 else 0
        f.write(f"  SC{sc}: Mean={mean:.2f}, StdDev={std:.2f}, Stability={stab:.1f}%\n")
    
    f.write(f"\nSFO Phase Slope: avg={avg_slope:.6f} rad/sc\n")
    f.write("Pipeline: Baseline Sub -> SFO Correction -> Done\n")

print(f"\nResults saved to {summary_file}")
