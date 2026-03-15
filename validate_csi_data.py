import csv
import math
import os

# --- VALIDATION CONFIG ---
FILE_PATH = "csi_data_10min.csv"
SAMPLE_COUNT = 1000  # Analyze the first 1000 packets

def validate_csi():
    print(f"=== CSI DATA VALIDITY CHECK (DEPENDENCY-FREE) ===")
    
    if not os.path.exists(FILE_PATH):
        print(f"Error: {FILE_PATH} not found.")
        return

    mags_by_sc = {10: [], 50: [], 100: [], 150: []}
    sc_count = 0
    mac = ""
    
    try:
        with open(FILE_PATH, 'r') as f:
            reader = csv.DictReader(f)
            count = 0
            for row in reader:
                if count >= SAMPLE_COUNT:
                    break
                
                if count == 0:
                    sc_count = int(row['SubcarrierCount'])
                    mac = row['MAC']
                
                # Calculate magnitude for test subcarriers
                for sc in mags_by_sc.keys():
                    try:
                        r = float(row[f"SC{sc}_Real"])
                        i = float(row[f"SC{sc}_Imag"])
                        mags_by_sc[sc].append(math.sqrt(r**2 + i**2))
                    except KeyError:
                        pass
                
                count += 1
            sample_actual = count
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return

    print(f"1. PHY-Layer Signature Check:")
    print(f"   - Subcarrier Count: {sc_count} (Expected 192 for 11n)")
    print(f"   - Source MAC: {mac}")
    
    if sc_count == 192:
        print("   [SUCCESS] Subcarrier count matches High-Throughput (802.11n) mode.")
    else:
        print("   [WARNING] Subcarrier count is not 192. Data might be Legacy/64.")

    print(f"\n2. Magnitude Stability Analysis (1000 Samples):")
    for sc, values in mags_by_sc.items():
        if not values:
            continue
        avg = sum(values) / len(values)
        # Calculate StdDev
        variance = sum((x - avg)**2 for x in values) / len(values)
        std_dev = math.sqrt(variance)
        
        # Heuristic: Random noise has extremely high entropy/variance. 
        # Real CSI has a consistent 'Signal Floor'.
        print(f"   - SC{sc:3}: Mean Mag={avg:6.2f} | StdDev={std_dev:6.2f} | Stability={(1 - std_dev/avg)*100:5.1f}%")

    print(f"\n3. Authenticity Verdict:")
    # Real CSI from a locked link will have high stability (>80%) in a stationary room
    avg_stability = sum((1 - (math.sqrt(sum((x - (sum(v)/len(v)))**2 for x in v)/len(v)) / (sum(v)/len(v)))) for v in mags_by_sc.values() if v) / len([v for v in mags_by_sc.values() if v])
    
    if sc_count == 192 and avg_stability > 0.7:
        print(f"   [VERDICT: VALIDATED] Current Stability: {avg_stability*100:.1f}%")
        print("   The data shows a consistent physical channel response.")
        print("   Random noise or error signals would show random fluctuations and low stability.")
    else:
        print(f"   [VERDICT: UNCERTAIN] Stability: {avg_stability*100:.1f}%. Check for movement or EMI.")

if __name__ == "__main__":
    validate_csi()
