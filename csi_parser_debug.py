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

def parse_csi_debug():
    print("====================================")
    print(" ESP32 CSI Debug / Robust Parser ")
    print("====================================")
    print(f"Connecting to {PORT} at {BAUD} baud...")
    
    try:
        ser = serial.Serial(PORT, BAUD, timeout=1)
        ser.set_buffer_size(rx_size=1024*1024) 
    except Exception as e:
        print(f"Error: Could not open port {PORT}. {e}")
        return

    print(f"Connected to {PORT}")
    print(f"Looking for magic word '{MAGIC.decode()}'...")

    # Grab whatever is in buffer after opening
    time.sleep(0.2)
    rx = ser.read(ser.in_waiting or 1)
    if rx:
        print("DEBUG: initial bytes:", rx.hex(' '))
        ser.reset_input_buffer()
    else:
        print("DEBUG: no initial bytes")
        
    packet_count = 0
    start_time = time.time()
    
    file_exists = os.path.isfile(OUTPUT_FILE)
    csv_file = open(OUTPUT_FILE, 'a', newline='')
    writer = csv.writer(csv_file)

    buf = b''
    
    try:
        while True:
            # Read a block
            chunk = ser.read(1024)
            if not chunk:
                time.sleep(0.05)
                continue
            
            buf += chunk
            
            # Robust sync: search for MAGIC in the buffer
            while True:
                idx = buf.find(MAGIC)
                if idx < 0:
                    # Keep last 3 bytes in case magic spans a read boundary
                    if len(buf) > 4096:
                        buf = buf[-3:]
                    break # Go read more data
                
                # We found MAGIC, consume up to and including it
                buf = buf[idx + 4:]
                
                # We need at least 12 bytes for the header
                if len(buf) < 12:
                    break # Wait for more data
                
                # Attempt parse
                header_bytes = buf[:12]
                payload_len, m0, m1, m2, m3, m4, m5, invalid, channel, r1, r2 = struct.unpack('<HBBBBBBBBBB', header_bytes)
                
                # Very basic sanity check to avoid massive memory allocations
                if payload_len > 2000 or payload_len == 0:
                    continue # Try finding the next MAGIC word
                
                # Check if we have enough buffer for the payload
                if len(buf) < 12 + payload_len:
                    break # Wait for more data
                
                mac_str = f"{m0:02x}:{m1:02x}:{m2:02x}:{m3:02x}:{m4:02x}:{m5:02x}"
                payload_raw = buf[12 : 12 + payload_len]
                
                # Advance buffer past this packet
                buf = buf[12 + payload_len:]
                
                csi_values = []
                for i in range(0, len(payload_raw), 2):
                    if i + 1 < len(payload_raw):
                        real = struct.unpack('b', bytearray([payload_raw[i]]))[0]
                        imag = struct.unpack('b', bytearray([payload_raw[i+1]]))[0]
                        csi_values.extend([real, imag])
                
                timestamp = time.time()
                subcarriers = payload_len // 2
                row = [timestamp, mac_str, invalid, channel, subcarriers] + csi_values
                
                # Write CSV
                if packet_count == 0 and not file_exists:
                    header_row = ["Timestamp", "MAC", "InvalidFlag", "Channel", "SubcarrierCount"]
                    for j in range(subcarriers):
                        header_row.extend([f"SC{j}_Real", f"SC{j}_Imag"])
                    writer.writerow(header_row)
                    file_exists = True

                writer.writerow(row)
                packet_count += 1
                
                print(f"[{packet_count}] MAC: {mac_str} | SCs: {subcarriers} | CH: {channel} | Inv: {invalid} ")

    except KeyboardInterrupt:
        print("\nStopping capture...")
    finally:
        csv_file.close()
        ser.close()
        print(f"Total: {packet_count} packets saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    parse_csi_debug()
