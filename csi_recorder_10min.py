import serial
import struct
import time
import csv
import os

# --- CONFIGURATION ---
PORT = 'COM13'          # Board A (Receiver)
BAUD = 921600         # Production Baud
MAGIC = b'EPSC'
OUTPUT_FILE = "csi_data_10min.csv"
DURATION_SEC = 600      # 10 Minutes

def record_csi():
    print(f"=== 10-MINUTE CSI RECORDING STARTED ===")
    print(f"Target: {PORT} @ {BAUD} baud")
    print(f"Output: {OUTPUT_FILE}")
    
    try:
        ser = serial.Serial(PORT, BAUD, timeout=1)
        ser.set_buffer_size(rx_size=1024*1024)
    except Exception as e:
        print(f"Error: Could not open port {PORT}. {e}")
        return

    csv_file = open(OUTPUT_FILE, 'a', newline='')
    writer = csv.writer(csv_file)
    
    packet_count = 0
    start_time = time.time()
    last_status_time = start_time
    file_exists = os.path.isfile(OUTPUT_FILE) and os.path.getsize(OUTPUT_FILE) > 0

    print("Syncing...")
    
    try:
        while True:
            current_time = time.time()
            elapsed = current_time - start_time
            
            # Check for completion
            if elapsed >= DURATION_SEC:
                print(f"\n[DONE] 10 Minutes elapsed. Total Packets: {packet_count}")
                break
            
            # Minute Status Update
            if current_time - last_status_time >= 60:
                mins_left = int((DURATION_SEC - elapsed) // 60)
                secs_left = int((DURATION_SEC - elapsed) % 60)
                file_size_mb = os.path.getsize(OUTPUT_FILE) / (1024*1024)
                print(f"\n--- STATUS UPDATE ---")
                print(f"Time Remaining: {mins_left}m {secs_left}s")
                print(f"Packets Logged: {packet_count}")
                print(f"CSV File Size: {file_size_mb:.2f} MB")
                print(f"Rate: {packet_count / elapsed:.2f} pkts/s")
                last_status_time = current_time

            if ser.in_waiting == 0:
                time.sleep(0.001)
                continue
            
            # Look for Magic Word
            if ser.read(1) == b'E':
                if ser.read(3) == b'PSC':
                    header_raw = ser.read(10)
                    if len(header_raw) < 10:
                        continue
                    
                    payload_len, m0, m1, m2, m3, m4, m5, invalid, channel = struct.unpack('<HBBBBBBBB', header_raw)
                    mac_str = f"{m0:02x}:{m1:02x}:{m2:02x}:{m3:02x}:{m4:02x}:{m5:02x}"
                    
                    payload_raw = ser.read(payload_len)
                    if len(payload_raw) < payload_len:
                        continue
                    
                    csi_values = []
                    for i in range(0, len(payload_raw), 2):
                        if i + 1 < len(payload_raw):
                            real = struct.unpack('b', payload_raw[i:i+1])[0]
                            imag = struct.unpack('b', payload_raw[i+1:i+2])[0]
                            csi_values.extend([real, imag])
                    
                    row = [time.time(), mac_str, invalid, channel, payload_len // 2] + csi_values
                    
                    if not file_exists:
                        header_row = ["Timestamp", "MAC", "InvalidFlag", "Channel", "SubcarrierCount"]
                        for j in range(payload_len // 2):
                            header_row.extend([f"SC{j}_Real", f"SC{j}_Imag"])
                        writer.writerow(header_row)
                        file_exists = True

                    writer.writerow(row)
                    packet_count += 1
                    
                    if packet_count % 100 == 0:
                        print(".", end="", flush=True)

    except KeyboardInterrupt:
        print("\n[STOP] Manual interrupt detected.")
    except Exception as e:
        print(f"\n[ERROR] {e}")
    finally:
        csv_file.flush()
        csv_file.close()
        ser.close()
        print(f"\nFinalized. {packet_count} packets saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    record_csi()
