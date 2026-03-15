import serial
import struct
import time
import csv
import os
import sys

# --- CONFIGURATION ---
PORT = 'COM13'          
BAUD = 921600         
MAGIC = b'EPSC'         
OUTPUT_FILE = "csi_data_v2.csv"

def parse_csi():
    print("=========================")
    print(" ESP32 CSI Parser v2.0 ")
    print("=========================")
    print(f"Connecting to {PORT} at {BAUD} baud...")
    
    try:
        ser = serial.Serial(PORT, BAUD, timeout=1)
        ser.set_buffer_size(rx_size=1024*1024) 
    except Exception as e:
        print(f"Error: Could not open port {PORT}. {e}")
        return

    print(f"Connected to {PORT}")
    print(f"Looking for magic word '{MAGIC.decode()}'...")
    
    # Dump initial garbage
    time.sleep(0.5)
    if ser.in_waiting:
        ser.reset_input_buffer()
        
    last_sync_check = time.time()
    
    file_exists = os.path.isfile(OUTPUT_FILE)
    csv_file = open(OUTPUT_FILE, 'a', newline='')
    writer = csv.writer(csv_file)
    
    packet_count = 0
    start_time = time.time()

    try:
        while True:
            if ser.in_waiting == 0:
                if time.time() - last_sync_check > 5:
                    print("... still waiting for CSI data on COM port ...")
                    last_sync_check = time.time()
                time.sleep(0.01) # Short sleep
                continue

            # Look for Magic Word
            if ser.read(1) == b'E':
                if ser.read(3) == b'PSC':
                    last_sync_check = time.time()
                    
                    # Read ALIGNED Header (12 bytes remaining after 4 byte Magic)
                    # payload_len (2), mac (6), invalid (1), channel (1), reserved (2)
                    header_raw = ser.read(12)
                    if len(header_raw) < 12:
                        continue
                    
                    payload_len, m0, m1, m2, m3, m4, m5, invalid, channel, r1, r2 = struct.unpack('<HBBBBBBBBBB', header_raw)
                    mac_str = f"{m0:02x}:{m1:02x}:{m2:02x}:{m3:02x}:{m4:02x}:{m5:02x}"
                    
                    if payload_len > 2000: # Protect against bad parses
                        continue

                    # Read Payload
                    payload_raw = ser.read(payload_len)
                    if len(payload_raw) < payload_len:
                        continue
                    
                    # Parse Subcarriers
                    csi_values = []
                    for i in range(0, len(payload_raw), 2):
                        if i + 1 < len(payload_raw):
                            real = struct.unpack('b', payload_raw[i:i+1])[0]
                            imag = struct.unpack('b', payload_raw[i+1:i+2])[0]
                            csi_values.extend([real, imag])
                    
                    # Output
                    timestamp = time.time()
                    row = [timestamp, mac_str, invalid, channel, payload_len // 2] + csi_values
                    
                    subcarriers = payload_len // 2
                    
                    if packet_count == 0 and not file_exists:
                        header_row = ["Timestamp", "MAC", "InvalidFlag", "Channel", "SubcarrierCount"]
                        for j in range(subcarriers):
                            header_row.extend([f"SC{j}_Real", f"SC{j}_Imag"])
                        writer.writerow(header_row)
                        file_exists = True

                    writer.writerow(row)
                    packet_count += 1
                    
                    print(f"[PACKET #{packet_count}] MAC: {mac_str} | CH: {channel} | Subcarriers: {subcarriers} | Invalid: {invalid}")
                    
                    # Keep disk write fast
                    if packet_count % 100 == 0:
                        csv_file.flush()

    except KeyboardInterrupt:
        print("\nStopping capture...")
    finally:
        csv_file.close()
        ser.close()
        print(f"Total: {packet_count} packets saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    parse_csi()
