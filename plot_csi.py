import csv
import math
import numpy as np
import matplotlib.pyplot as plt
import os

# Create artifact directory if it doesn't exist
out_dir = r"C:\Users\ASUS\.gemini\antigravity\brain\c4b9c25f-dde2-4a07-9f90-e51c6e962880\artifacts"
os.makedirs(out_dir, exist_ok=True)
out_file = os.path.join(out_dir, "csi_waterfall.png")

print("Loading CSI data...")
with open("csi_data_10min.csv", "r") as f:
    reader = csv.DictReader(f)
    rows = []
    # Only load first 30 seconds for a clear graph (~3000 packets)
    for i, row in enumerate(reader):
        if i >= 3000:
            break
        rows.append(row)

# Extract active subcarriers
sc_count = int(rows[0]['SubcarrierCount'])
active_scs = [sc for sc in range(sc_count) if sum(abs(int(rows[t][f'SC{sc}_Real'])) for t in range(10)) > 0]

# Build Magnitude Matrix [Time x Subcarrier]
matrix = np.zeros((len(active_scs), len(rows)))
time_axis = []
start_time = float(rows[0]['Timestamp'])

for t in range(len(rows)):
    time_axis.append(float(rows[t]['Timestamp']) - start_time)
    for index, sc in enumerate(active_scs):
        r = int(rows[t][f'SC{sc}_Real'])
        im = int(rows[t][f'SC{sc}_Imag'])
        mag = math.sqrt(r*r + im*im)
        matrix[index, t] = mag

# Plotting the Waterfall (Heatmap)
print("Generating Heatmap...")
plt.figure(figsize=(12, 6))
# Using pcolormesh for a nice heatmap
plt.pcolormesh(time_axis, active_scs, matrix, shading='auto', cmap='jet')

plt.colorbar(label='CSI Magnitude (Signal Strength)')
plt.title("RAW CSI WATERFALL PLOT (First 30 seconds)")
plt.xlabel("Time (Seconds)")
plt.ylabel("Subcarrier Index")
plt.tight_layout()

plt.savefig(out_file, dpi=150)
print(f"Saved to: {out_file}")
