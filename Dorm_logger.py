import csv
import os
import sys
import threading
import time
from datetime import datetime

import serial
import serial.tools.list_ports

BAUD_RATE = 115200
DATA_DIR = "data"
WIFI_CSV = os.path.join(DATA_DIR, "wifi_data.csv")
RF_CSV = os.path.join(DATA_DIR, "rf_data.csv")

WIFI_HEADER = [
    "timestamp", "location", "uptime_ms", "scan_id",
    "rssi", "channel", "security", "bssid", "ssid"
]
RF_HEADER = [
    "timestamp", "location", "uptime_ms", "frame_id",
    "peak_mhz", "peak_pct",
    "c1", "c2", "c3", "c4", "c5", "c6", "c7",
    "c8", "c9", "c10", "c11", "c12", "c13"
]

current_location = "Point_1"
running = True
wifi_rows = 0
rf_rows = 0
state_lock = threading.Lock()


def select_com_port():
    ports = list(serial.tools.list_ports.comports())
    if not ports:
        print("[ERROR] No COM ports found! Check USB cable and ESP32.")
        sys.exit(1)

    print("\n=== Available Serial Ports ===")
    for idx, p in enumerate(ports, start=1):
        print(f"  {idx}) {p.device} - {p.description}")

    if len(ports) == 1:
        print(f"[INFO] Auto-selected: {ports[0].device}")
        return ports[0].device

    while True:
        choice = input("Select port number (or type COM name like COM3): ").strip()
        if choice.upper().startswith("COM"):
            return choice.upper()
        if choice.isdigit() and 1 <= int(choice) <= len(ports):
            return ports[int(choice) - 1].device
        print("Invalid selection. Try again.")


def init_csv(filepath, header):
    os.makedirs(DATA_DIR, exist_ok=True)
    file_exists = os.path.isfile(filepath) and os.path.getsize(filepath) > 0
    f = open(filepath, mode="a", newline="", encoding="utf-8")
    writer = csv.writer(f)
    if not file_exists:
        writer.writerow(header)
        f.flush()
    return f, writer


def serial_reader(ser, wifi_f, wifi_w, rf_f, rf_w):
    global running, wifi_rows, rf_rows

    while running:
        try:
            raw = ser.readline()
            if not raw:
                continue

            line = raw.decode("utf-8", errors="ignore").strip()
            if not line:
                continue

            parts = line.split(",")
            tag = parts[0]
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            with state_lock:
                loc = current_location

            if tag == "WIFI" and len(parts) >= 8:
                row = [now_str, loc] + parts[1:8]
                wifi_w.writerow(row)
                wifi_f.flush()
                wifi_rows += 1
                print(f"[WIFI | {loc}] RSSI:{parts[3]} dBm | Ch:{parts[4]} | {parts[7]}")

            elif tag == "RF" and len(parts) >= 18:
                row = [now_str, loc] + parts[1:18]
                rf_w.writerow(row)
                rf_f.flush()
                rf_rows += 1
                print(
                    f"[RF   | {loc}] Peak:{parts[3]} MHz ({parts[4]}%) | "
                    f"C1:{parts[5]}% C6:{parts[10]}% C11:{parts[15]}%"
                )

            elif tag in ("READY", "MODE", "INFO", "ERROR"):
                print(f"[ESP32] {line}")

        except serial.SerialException as e:
            print(f"\n[ERROR] Serial disconnected: {e}")
            running = False
            break
        except Exception as e:
            print(f"[WARN] Skipped malformed line ({e})")


def main():
    global current_location, running

    port = select_com_port()
    loc_input = input("Enter initial location name (e.g. Room_101) [Point_1]: ").strip()
    if loc_input:
        current_location = loc_input.replace(",", "_")

    try:
        ser = serial.Serial(port, BAUD_RATE, timeout=1)
    except serial.SerialException as e:
        print(f"\n[ERROR] Could not open {port}: {e}")
        print(">>> Make sure Arduino IDE Serial Monitor is CLOSED! <<<")
        sys.exit(1)

    time.sleep(1.5)  # زمان کوتاه برای تثبیت ارتباط سریال
    ser.reset_input_buffer()

    wifi_f, wifi_w = init_csv(WIFI_CSV, WIFI_HEADER)
    rf_f, rf_w = init_csv(RF_CSV, RF_HEADER)

    print("\n=== DormNet Python Logger Started ===")
    print(f"Saving Wi-Fi data -> {WIFI_CSV}")
    print(f"Saving RF data    -> {RF_CSV}")
    print("Commands (type and press Enter):")
    print("  w           -> Switch ESP32 to Wi-Fi Scan mode")
    print("  r           -> Switch ESP32 to RF Spectrum mode")
    print("  loc NAME    -> Change location tag (e.g. loc Corridor_2)")
    print("  q           -> Quit safely\n")

    reader_thread = threading.Thread(
        target=serial_reader,
        args=(ser, wifi_f, wifi_w, rf_f, rf_w),
        daemon=True
    )
    reader_thread.start()

    try:
        while running:
            cmd = input().strip()
            if not cmd:
                continue

            low = cmd.lower()
            if low == "q":
                running = False
                break
            elif low == "w":
                ser.write(b"w")
                print(">>> Sent command: Switch to WIFI mode")
            elif low == "r":
                ser.write(b"r")
                print(">>> Sent command: Switch to RF mode")
            elif low.startswith("loc "):
                new_loc = cmd[4:].strip().replace(",", "_")
                if new_loc:
                    with state_lock:
                        current_location = new_loc
                    print(f">>> Location changed to: {current_location}")
            else:
                print("Unknown command. Use: w | r | loc NAME | q")
    except KeyboardInterrupt:
        running = False
    finally:
        running = False
        reader_thread.join(timeout=2)
        ser.close()
        wifi_f.close()
        rf_f.close()
        print(f"\n[DONE] Saved {wifi_rows} Wi-Fi rows and {rf_rows} RF rows.")


if __name__ == "__main__":
    main()