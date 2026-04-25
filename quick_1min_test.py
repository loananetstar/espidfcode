import serial
import struct
import time

PORT = 'COM13'
BAUD = 921600
DURATION = 60  # 1 minute

print(f"=== QUICK 1-MIN CSI TEST ===")
print(f"Port: {PORT} @ {BAUD} baud")

try:
    ser = serial.Serial(PORT, BAUD, timeout=1)
    ser.set_buffer_size(rx_size=1024*1024)
except Exception as e:
    print(f"FAILED to open {PORT}: {e}")
    exit(1)

# Flush old data
time.sleep(0.3)
ser.reset_input_buffer()

pkt_count = 0
start = time.time()
last_print = start
sc_counts = {}

print("Listening for EPSC packets...\n")

try:
    while time.time() - start < DURATION:
        if ser.in_waiting == 0:
            time.sleep(0.005)
            continue

        b = ser.read(1)
        if b == b'E':
            rest = ser.read(3)
            if rest == b'PSC':
                hdr = ser.read(10)
                if len(hdr) < 10:
                    continue
                payload_len = struct.unpack('<H', hdr[0:2])[0]
                mac_bytes = hdr[2:8]
                mac_str = ':'.join(f'{x:02x}' for x in mac_bytes)

                payload = ser.read(payload_len)
                if len(payload) < payload_len:
                    continue

                sc = payload_len // 2
                sc_counts[sc] = sc_counts.get(sc, 0) + 1
                pkt_count += 1

                now = time.time()
                if now - last_print >= 10:
                    elapsed = now - start
                    rate = pkt_count / elapsed
                    remaining = DURATION - elapsed
                    print(f"  [{int(elapsed)}s] {pkt_count} pkts | {rate:.1f} pkt/s | MAC: {mac_str} | SCs: {sc} | {int(remaining)}s left")
                    last_print = now

except KeyboardInterrupt:
    print("\nManual stop.")

elapsed = time.time() - start
ser.close()

print(f"\n=== RESULTS ===")
print(f"Duration: {elapsed:.1f}s")
print(f"Total Packets: {pkt_count}")
if elapsed > 0:
    print(f"Average Rate: {pkt_count/elapsed:.1f} pkt/s")
print(f"Subcarrier Distribution: {sc_counts}")

if pkt_count > 0:
    print(f"\n[VERDICT: CSI PIPELINE IS ALIVE] ✅")
else:
    print(f"\n[VERDICT: NO CSI DATA RECEIVED] ❌")
    print("Check: Is the transmitter powered on? Is it on Channel 6?")
