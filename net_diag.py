import csv
import os
import re
import statistics
import subprocess
import sys
from datetime import datetime

# ذخیره مطمئن فایل‌ها همیشه کنار خود اسکریپت (مستقل از مسیر اجرای cmd)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DUALBAND_CSV = os.path.join(DATA_DIR, "laptop_wifi_dualband.csv")
NETQUAL_CSV = os.path.join(DATA_DIR, "net_quality.csv")

PING_COUNT = 20
INTERNET_TARGET = "8.8.8.8"


def run_cmd(cmd_list, timeout=30):
    try:
        res = subprocess.run(
            cmd_list,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=timeout
        )
        return res.stdout
    except Exception as e:
        print(f"[WARN] Command failed ({' '.join(cmd_list)}): {e}")
        return ""


def check_wifi_5ghz_support():
    out = run_cmd(["netsh", "wlan", "show", "drivers"])
    m = re.search(r"Radio types supported\s*:\s*(.+)", out, re.IGNORECASE)
    if not m:
        return "Unknown", False
    radios = m.group(1).strip()
    has_5ghz = any(tag in radios.lower() for tag in ["802.11a", "802.11ac", "802.11ax", "802.11be"])
    return radios, has_5ghz


def get_current_interface():
    out = run_cmd(["netsh", "wlan", "show", "interfaces"])
    info = {}
    patterns = {
        "ssid": r"^\s*SSID\s*:\s*(.+)$",
        "bssid": r"^\s*(?:AP )?BSSID\s*:\s*([0-9a-fA-F:]+)",
        "radio": r"^\s*Radio type\s*:\s*(.+)$",
        "channel": r"^\s*Channel\s*:\s*(\d+)",
        "signal_pct": r"^\s*Signal\s*:\s*(\d+)%",
        "rx_mbps": r"^\s*Receive rate \(Mbps\)\s*:\s*([\d.]+)",
        "tx_mbps": r"^\s*Transmit rate \(Mbps\)\s*:\s*([\d.]+)",
    }
    for line in out.splitlines():
        for key, pat in patterns.items():
            if key not in info:
                m = re.search(pat, line, re.IGNORECASE)
                if m:
                    info[key] = m.group(1).strip()
    return info


def scan_dualband_networks():
    out = run_cmd(["netsh", "wlan", "show", "networks", "mode=bssid"])
    records = []
    current_ssid = ""
    current_entry = None

    for raw_line in out.splitlines():
        line = raw_line.strip()

        m_ssid = re.match(r"^SSID\s+\d+\s*:\s*(.*)$", line, re.IGNORECASE)
        if m_ssid:
            if current_entry:
                records.append(current_entry)
                current_entry = None
            ssid_val = m_ssid.group(1).strip()
            current_ssid = ssid_val if ssid_val else "<HIDDEN>"
            continue

        m_bssid = re.match(r"^BSSID\s+\d+\s*:\s*([0-9a-fA-F:]+)$", line, re.IGNORECASE)
        if m_bssid:
            if current_entry:
                records.append(current_entry)
            current_entry = {
                "ssid": current_ssid.replace(",", "_"),
                "bssid": m_bssid.group(1).upper(),
                "signal_pct": "",
                "est_rssi": "",
                "radio": "",
                "channel": "",
                "band": ""
            }
            continue

        if current_entry:
            m_sig = re.match(r"^Signal\s*:\s*(\d+)%$", line, re.IGNORECASE)
            if m_sig:
                pct = int(m_sig.group(1))
                current_entry["signal_pct"] = pct
                # تبدیل تقریبی استاندارد Windows Signal % به dBm
                current_entry["est_rssi"] = round((pct / 2.0) - 100.0, 1)
                continue

            m_rad = re.match(r"^Radio type\s*:\s*(.+)$", line, re.IGNORECASE)
            if m_rad:
                current_entry["radio"] = m_rad.group(1).strip()
                continue

            m_ch = re.match(r"^Channel\s*:\s*(\d+)$", line, re.IGNORECASE)
            if m_ch:
                ch = int(m_ch.group(1))
                current_entry["channel"] = ch
                current_entry["band"] = "2.4GHz" if ch <= 14 else "5GHz"
                continue

    if current_entry:
        records.append(current_entry)

    return records


def get_default_gateway():
    out = run_cmd(["ipconfig"])
    matches = re.findall(r"Default Gateway[\s.]*:\s*(\d+\.\d+\.\d+\.\d+)", out, re.IGNORECASE)
    for ip in matches:
        if ip != "0.0.0.0":
            return ip
    return None


def ping_target(target, count=PING_COUNT):
    print(f"  -> Pinging {target} ({count} packets)...", end="", flush=True)
    out = run_cmd(["ping", "-n", str(count), "-w", "1000", target], timeout=count * 2 + 10)
    print(" done.")

    rtts = []
    for m in re.finditer(r"time([=<])\s*(\d+)\s*ms", out, re.IGNORECASE):
        op, val = m.group(1), float(m.group(2))
        rtts.append(0.5 if op == "<" else val)

    received = len(rtts)
    loss_pct = round(((count - received) / count) * 100.0, 1)

    if not rtts:
        return {
            "target": target, "sent": count, "received": 0, "loss_pct": 100.0,
            "min_ms": -1, "avg_ms": -1, "max_ms": -1, "jitter_ms": -1
        }

    if len(rtts) >= 2:
        diffs = [abs(rtts[i] - rtts[i - 1]) for i in range(1, len(rtts))]
        jitter = round(statistics.mean(diffs), 2)
    else:
        jitter = 0.0

    return {
        "target": target,
        "sent": count,
        "received": received,
        "loss_pct": loss_pct,
        "min_ms": round(min(rtts), 1),
        "avg_ms": round(statistics.mean(rtts), 1),
        "max_ms": round(max(rtts), 1),
        "jitter_ms": jitter
    }


def append_csv(filepath, header, rows):
    os.makedirs(DATA_DIR, exist_ok=True)
    file_exists = os.path.isfile(filepath) and os.path.getsize(filepath) > 0
    with open(filepath, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(header)
        writer.writerows(rows)


def diagnose(gw_stats, net_stats):
    print("\n================ AUTOMATED ROOT-CAUSE HINT ================")
    if gw_stats is None:
        print("[!] No Default Gateway found. Laptop is not connected to a router/AP.")
        return

    gw_bad = gw_stats["loss_pct"] >= 5.0 or gw_stats["avg_ms"] > 30.0 or gw_stats["jitter_ms"] > 15.0
    net_bad = net_stats["loss_pct"] >= 5.0 or net_stats["avg_ms"] > 120.0 or net_stats["jitter_ms"] > 30.0

    if gw_bad:
        print("[ISSUE: LOCAL WI-FI / DORM AP]")
        print("  High loss, latency, or jitter already appears at the local Gateway.")
        print("  Likely cause: Weak Wi-Fi signal, RF interference, or overloaded dorm AP.")
    elif net_bad:
        print("[ISSUE: UPSTREAM / UNIVERSITY BACKHAUL / INTERNET]")
        print("  Local Wi-Fi to Gateway is healthy, but degradation starts beyond the Gateway.")
        print("  Likely cause: Dorm-to-campus link bottleneck, core router, or ISP congestion.")
    else:
        print("[STATUS: HEALTHY AT THIS POINT & TIME]")
        print("  Both local Wi-Fi link and upstream internet are currently stable.")


def main():
    print("\n=== DormNet Dual-Band & Network Layer Diagnostic ===")
    location = input("Enter location name (e.g. Room_101) [Test_Point]: ").strip() or "Test_Point"
    location = location.replace(",", "_")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. بررسی پشتیبانی 5GHz
    radios, has_5ghz = check_wifi_5ghz_support()
    print(f"\n[1] Laptop Wi-Fi Radios : {radios}")
    print(f"    5GHz Support        : {'YES' if has_5ghz else 'NO (2.4GHz only)'}")

    # 2. وضعیت اتصال فعلی
    iface = get_current_interface()
    if iface:
        print(
            f"\n[2] Connected Wi-Fi     : {iface.get('ssid', 'N/A')} | "
            f"Ch:{iface.get('channel', '?')} | Signal:{iface.get('signal_pct', '?')}% | "
            f"Rx/Tx:{iface.get('rx_mbps', '?')}/{iface.get('tx_mbps', '?')} Mbps"
        )
    else:
        print("\n[2] Connected Wi-Fi     : Not connected (or Wi-Fi is OFF)")

    # 3. اسکن Dual-Band
    print("\n[3] Scanning Dual-Band (2.4GHz + 5GHz) networks...")
    nets = scan_dualband_networks()
    count_24 = sum(1 for n in nets if n["band"] == "2.4GHz")
    count_5 = sum(1 for n in nets if n["band"] == "5GHz")
    print(f"    Found {len(nets)} BSSIDs ({count_24} on 2.4GHz, {count_5} on 5GHz)")
    for n in nets:
        print(
            f"    - [{n['band']:6s}] Ch:{str(n['channel']):>3s} | "
            f"{str(n['signal_pct']):>3s}% (~{n['est_rssi']} dBm) | {n['bssid']} | {n['ssid']}"
        )

    if nets:
        db_header = ["timestamp", "location", "band", "channel", "signal_pct", "est_rssi", "radio", "bssid", "ssid"]
        db_rows = [
            [now_str, location, n["band"], n["channel"], n["signal_pct"], n["est_rssi"], n["radio"], n["bssid"], n["ssid"]]
            for n in nets
        ]
        append_csv(DUALBAND_CSV, db_header, db_rows)
        print(f"    [SAVED] {DUALBAND_CSV}")

    # 4. تست لایه شبکه (Gateway در برابر 8.8.8.8)
    print("\n[4] Testing Network Quality (Gateway vs Internet)...")
    gw_ip = get_default_gateway()
    gw_stats = ping_target(gw_ip) if gw_ip else None
    net_stats = ping_target(INTERNET_TARGET)

    nq_header = [
        "timestamp", "location", "connected_ssid", "connected_ch", "connected_signal_pct",
        "role", "target", "sent", "received", "loss_pct", "min_ms", "avg_ms", "max_ms", "jitter_ms"
    ]
    nq_rows = []

    for role, st in [("GATEWAY", gw_stats), ("INTERNET", net_stats)]:
        if st:
            print(
                f"    [{role:8s} -> {st['target']:15s}] Loss:{st['loss_pct']:5.1f}% | "
                f"Avg:{st['avg_ms']:5.1f}ms (Min:{st['min_ms']}/Max:{st['max_ms']}) | "
                f"Jitter:{st['jitter_ms']}ms"
            )
            nq_rows.append([
                now_str, location, iface.get("ssid", ""), iface.get("channel", ""),
                iface.get("signal_pct", ""), role, st["target"], st["sent"],
                st["received"], st["loss_pct"], st["min_ms"], st["avg_ms"],
                st["max_ms"], st["jitter_ms"]
            ])

    if nq_rows:
        append_csv(NETQUAL_CSV, nq_header, nq_rows)
        print(f"    [SAVED] {NETQUAL_CSV}")

    diagnose(gw_stats, net_stats)
    print("===========================================================\n")


if __name__ == "__main__":
    main()