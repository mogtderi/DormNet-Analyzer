<div align="center">

# 📡 DormNet-Analyzer

**Dual-Mode ESP32 Wi-Fi & 2.4GHz RF Spectrum Analyzer + Python Network Diagnostics Suite**

[![Hardware](https://img.shields.io/badge/Hardware-ESP32%20%2B%20NRF24L01-blue?style=for-the-badge&logo=espressif)](https://www.espressif.com/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Firmware](https://img.shields.io/badge/Firmware-Arduino%20C%2B%2B-00979D?style=for-the-badge&logo=arduino&logoColor=white)](https://www.arduino.cc/)
[![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)

*An end-to-end embedded hardware and Python analytics toolkit built to diagnose indoor Wi-Fi dead zones, 2.4GHz RF interference, channel congestion, and local vs. upstream network bottlenecks.*

</div>

---

## 🎯 Why DormNet-Analyzer?

Wireless instability in multi-room buildings (such as university dormitories) is rarely caused by a single factor. Slow or dropping connections can stem from weak RSSI, non-Wi-Fi 2.4GHz interference, overloaded access points, or upstream backhaul congestion.

**DormNet-Analyzer** combines a portable **ESP32 + NRF24L01+PA+LNA** hardware probe with a modular **Python analytics pipeline** to isolate the exact root cause across both the **Physical (RF/Wi-Fi)** and **Network (ICMP/Gateway)** layers.

---

## ✨ Key Features

- **🔄 Unified Dual-Mode ESP32 Firmware (`Wi-Fi` + `RF Spectrum`)**
  - **2.4GHz Wi-Fi Scanner:** Captures SSID, BSSID, RSSI, channel, and security mode with live 0.96" OLED readout.
  - **2.4GHz RF Spectrum Analyzer:** Sweeps all **126 channels (`2400–2525 MHz`)** via `NRF24L01+PA+LNA` to detect Wi-Fi traffic alongside non-Wi-Fi interference (Bluetooth, microwaves, etc.).
  - **Radio Isolation:** Automatically powers down `NRF24L01` during Wi-Fi scans and disables ESP32 Wi-Fi during RF sweeps to eliminate self-interference.
  - **Dual Control:** Switch modes instantly via the onboard `BOOT` button (`GPIO 0`) or serial commands (`w` / `r`).
- **📥 Crash-Safe Serial Logger (`dorm_logger.py`)**
  - Logs structured `WIFI` and `RF` CSV streams over USB Serial (`115200` baud) with real-time timestamps and live location tagging (`loc Room_101`).
- **📊 Spectral & RSSI Analytics (`dorm_analyzer.py`)**
  - Computes per-SSID and per-location statistics (Mean, Min, Max, Std Dev) and automatically identifies the cleanest non-overlapping channel (`Ch 1`, `Ch 6`, or `Ch 11`).
- **🌐 Dual-Band & Root-Cause Diagnostics (`net_diag.py`)**
  - Scans `2.4GHz` and `5GHz` BSSIDs on Windows via `netsh` and compares **Default Gateway** vs. **Internet (`8.8.8.8`)** latency, packet loss, and jitter to separate local Wi-Fi issues from upstream ISP/campus bottlenecks.
- **🗺️ 2D Coverage Heatmap Generator (`dorm_heatmap.py`)**
  - Maps surveyed `(x, y)` coordinates into a smooth 2D RSSI contour heatmap using Inverse Distance Weighting (**IDW**) interpolation, highlighting dead zones (`-100 dBm`) and likely AP direction.

---

## 📊 Sample Analytical Outputs

All charts below are generated directly from real field measurements using `dorm_analyzer.py`:

### 1. Wi-Fi Signal Stability Over Time (RSSI Timeline)
Tracks signal fluctuations against standard wireless engineering thresholds (`-67 dBm` Good, `-75 dBm` Fair, `-85 dBm` Unstable):

<p align="center">
  <img src="sample_reports/1_rssi_timeline.png" alt="Wi-Fi 2.4GHz RSSI Stability Over Time" width="90%">
</p>

### 2. Channel Congestion & 2.4GHz RF Spectrum Correlation
Comparing unique Access Points per channel (`ESP32 Wi-Fi`) with raw RF carrier activity (`NRF24L01` sweep) confirms the exact 20 MHz spectral footprint and exposes non-Wi-Fi noise:

| Unique Access Points per Channel | 2.4GHz RF Spectrum Occupancy (NRF24L01) |
| :---: | :---: |
| ![Wi-Fi Channels](sample_reports/2_wifi_channels.png) | ![RF Spectrum](sample_reports/3_rf_spectrum.png) |

---

## 🏗️ System Architecture

```text
┌──────────────────────────────┐   USB Serial (115200)   ┌──────────────────────────────────┐
│   ESP32 + OLED + NRF24L01    │ ══════════════════════> │  dorm_logger.py                  │
│  [Mode 0] Wi-Fi 2.4GHz Scan  │ <══════════════════════ │  • Timestamp & Location Tagging  │
│  [Mode 1] 126-Ch RF Sweep    │    Commands: 'w' / 'r'  │  • data/wifi_data.csv & rf.csv   │
└──────────────────────────────┘                         └────────────────┬─────────────────┘
                                                                          │
                    ┌─────────────────────────────────────────────────────┼──────────────────────┐
                    ▼                                                     ▼                      ▼
         ┌─────────────────────┐                             ┌───────────────────────┐  ┌─────────────────┐
         │  dorm_analyzer.py   │                             │   dorm_heatmap.py     │  │   net_diag.py   │
         │ • RSSI Timeline     │                             │ • IDW 2D Interpolation│  │ • 2.4G/5G Scan  │
         │ • Channel Occupancy │                             │ • Dead Zone Mapping   │  │ • GW vs 8.8.8.8 │
         │ • Cleanest Ch Hint  │                             │ • AP Direction Hint   │  │ • Loss & Jitter │
         └─────────────────────┘                             └───────────────────────┘  └─────────────────┘
```

---

## 🔧 Hardware Setup & Pinout

### Bill of Materials (BOM)
- **1×** ESP32 DevKit (38-pin)
- **1×** 0.96" I2C OLED Display (`SSD1306`, `128×64`)
- **1×** `NRF24L01+PA+LNA` transceiver module with external SMA antenna
- **1×** `100µF` Electrolytic Capacitor (`16V` or `25V`) across the `3.3V` and `GND` rails for RF power stability

### Wiring Table

| Peripheral | Module Pin | ESP32 Pin | Notes |
| :--- | :--- | :--- | :--- |
| **OLED (I2C)** | `VCC` / `GND` | `3V3` / `GND` | Shared 3.3V bus |
| | `SDA` / `SCL` | `GPIO 21` / `GPIO 22` | Auto-detects `0x3C` / `0x3D` |
| **NRF24L01 (VSPI)** | `VCC` / `GND` | `3V3` / `GND` | ⚠️ **3.3V ONLY** — add `100µF` cap across rails |
| | `CE` / `CSN` | `GPIO 4` / `GPIO 5` | Control & SPI Chip Select |
| | `SCK` / `MISO` / `MOSI` | `GPIO 18` / `GPIO 19` / `GPIO 23` | Hardware VSPI |
| | `IRQ` | *Unconnected* | Leave floating |
| **Mode Toggle** | Onboard `BOOT` | `GPIO 0` | Active-LOW hardware interrupt |

---

## 📁 Repository Structure

```text
DormNet-Analyzer/
├── firmware/
│   └── dormnet_esp32/
│       └── dormnet_esp32.ino        # Unified dual-mode ESP32 firmware
├── sample_reports/                  # Example generated diagnostic charts
│   ├── 1_rssi_timeline.png
│   ├── 2_wifi_channels.png
│   └── 3_rf_spectrum.png
├── dorm_logger.py                   # Interactive USB Serial CSV logger
├── dorm_analyzer.py                 # Statistical summary & chart generator
├── net_diag.py                      # Windows Dual-Band scan & Gateway/Internet ping diagnostics
├── dorm_heatmap.py                  # 2D IDW RSSI coverage heatmap generator
├── requirements.txt                 # Python dependencies
├── .gitignore
└── README.md
```

---

## 🚀 Quick Start

### 1. Flash the ESP32 Firmware
1. Open `firmware/dormnet_esp32/dormnet_esp32.ino` in **Arduino IDE 2.x**.
2. Install the required libraries via **Library Manager**:
   - `RF24` by TMRh20
   - `Adafruit SSD1306`
   - `Adafruit GFX Library`
3. Select your ESP32 board and COM port, then click **Upload**.

### 2. Clone & Install Python Dependencies
```bash
git clone [https://github.com/mogtderi/DormNet-Analyzer.git](https://github.com/mogtderi/DormNet-Analyzer.git)
cd DormNet-Analyzer
pip install -r requirements.txt
```

### 3. Capture Field Data
> **Note:** Close the Arduino IDE Serial Monitor before running the logger.

```bash
python dorm_logger.py
```

**Interactive terminal commands while logging:**
- `w` — Switch ESP32 to **Wi-Fi Scanner** mode
- `r` — Switch ESP32 to **RF Spectrum Analyzer** mode
- `loc <NAME>` — Change location tag on the fly (e.g., `loc Corridor_Mid`)
- `q` — Flush files and exit safely

### 4. Run Analytics & Diagnostics
```bash
# 1. Print Wi-Fi/RF statistics and generate charts in reports/
python dorm_analyzer.py

# 2. Scan 2.4GHz/5GHz BSSIDs & isolate local Wi-Fi vs. upstream latency/jitter (Windows)
python net_diag.py

# 3. Generate a 2D RSSI coverage heatmap (creates data/locations.csv template on first run)
python dorm_heatmap.py
```

---

## 📄 License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for more information.
