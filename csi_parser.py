import serial
import struct
import time
import csv
import os

# --- CONFIGURATION ---
PORT = 'COM13'          # Match your ESP32 port
BAUD = 921600         # Safe maximum for Windows UART chips
MAGIC = b'EPSC'         # MAGIC_WORD 0x45505343 ("EPSC")
OUTPUT_FILE = "csi_data.csv"

def parse_csi():
    print(f"Connecting to {PORT} at {BAUD} baud...")
    try:
        # Open serial port with a large read buffer
        ser = serial.Serial(PORT, BAUD, timeout=1)
        ser.set_buffer_size(rx_size=1024*1024) # 1MB RX buffer
    except Exception as e:
        print(f"Error: Could not open port {PORT}. {e}")
        return

    print(f"Syncing... searching for magic word '{MAGIC.decode()}'")
    
    # Debug: show any initial bytes arriving (boot banner, logs, etc.)
    time.sleep(0.5)
    if ser.in_waiting:
        print("DEBUG: initial bytes:", ser.read(min(ser.in_waiting, 64)).hex(' '))
        ser.reset_input_buffer()
    else:
        print("DEBUG: no initial bytes available")
    
    last_sync_check = time.time()
    
    # Prepare CSV file
    file_exists = os.path.isfile(OUTPUT_FILE)
    csv_file = open(OUTPUT_FILE, 'a', newline='')
    writer = csv.writer(csv_file)
    
    packet_count = 0
    start_time = time.time()

    try:
        while True:
            # Check for data
            if ser.in_waiting == 0:
                if time.time() - last_sync_check > 5:
                    print("... still searching (no data on COM port).")
                    last_sync_check = time.time()
                time.sleep(0.1)
                continue
            
            # If we HAVE data but haven't synced for 5+ seconds, dump a sample
            if time.time() - last_sync_check > 5:
                raw_sample = ser.read(min(ser.in_waiting, 10))
                print(f"DEBUG: Data is arriving but no 'EPSC' found. Raw sample: {raw_sample.hex(' ')}")
                last_sync_check = time.time()

            # Look for Magic Word
            if ser.read(1) == b'E':
                if ser.read(3) == b'PSC':
                    # 1. Read Header (10 bytes) - Added 1 byte for channel
                    # uint16_t payload_len (2)
                    # uint8_t mac[6] (6)
                    # uint8_t first_word_invalid (1)
                    # uint8_t channel (1)
                    header_raw = ser.read(10)
                    if len(header_raw) < 10:
                        continue
                    
                    payload_len, m0, m1, m2, m3, m4, m5, invalid, channel = struct.unpack('<HBBBBBBBB', header_raw)
                    mac_str = f"{m0:02x}:{m1:02x}:{m2:02x}:{m3:02x}:{m4:02x}:{m5:02x}"

                    
                    # 2. Read Payload (csi_data)
                    payload_raw = ser.read(payload_len)
                    if len(payload_raw) < payload_len:
                        continue
                    
                    # 3. Parse CSI Data (int8_t pairs: Real, Imaginary)
                    # Each subcarrier has 2 bytes (I, Q)
                    csi_values = []
                    for i in range(0, len(payload_raw), 2):
                        if i + 1 < len(payload_raw):
                            # Interpret as signed 8-bit integers
                            real = struct.unpack('b', payload_raw[i:i+1])[0]
                            imag = struct.unpack('b', payload_raw[i+1:i+2])[0]
                            csi_values.extend([real, imag])
                    
                    # 4. Save to CSV
                    timestamp = time.time()
                    row = [timestamp, mac_str, invalid, channel, payload_len // 2] + csi_values
                    
                    # Write header if new file
                    if packet_count == 0 and not file_exists:
                        header_row = ["Timestamp", "MAC", "InvalidFlag", "Channel", "SubcarrierCount"]
                        for j in range(payload_len // 2):
                            header_row.extend([f"SC{j}_Real", f"SC{j}_Imag"])
                        writer.writerow(header_row)
                        file_exists = True

                    writer.writerow(row)
                    packet_count += 1
                    
                    # Print stats periodically
                    if packet_count % 50 == 0:
                        elapsed = time.time() - start_time
                        rate = packet_count / elapsed if elapsed > 0 else 0
                        print(f"[{packet_count}] Pkts | Rate: {rate:.2f} pkts/s | Last MAC: {mac_str} | SCs: {payload_len//2}")
                        csv_file.flush() # Ensure data is written to disk

    except KeyboardInterrupt:
        print("\nStopping capture...")
    finally:
        csv_file.close()
        ser.close()
        print(f"Done. {packet_count} packets saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    # Check if pyserial is installed
    try:
        import serial
    except ImportError:
        print("Error: 'pyserial' not found. Please run: pip install pyserial")
    else:
        parse_csi()
