# DormNet-Analyzer

An end-to-end embedded hardware and Python analytics toolkit for **Wi-Fi site surveying, 2.4GHz RF spectrum analysis, network-layer root-cause diagnostics, and 2D RSSI coverage heatmap generation**.

Designed to diagnose wireless dead zones, RF interference, and upstream vs. local AP bottlenecks in real-world indoor environments (such as university dormitories).

---

## Key Features

- **Unified Dual-Mode ESP32 Firmware (`Wi-Fi` + `RF Spectrum`)**
  - **Wi-Fi 2.4GHz Scanner:** Scans SSIDs, BSSIDs, RSSI, channel, and encryption with live 0.96" OLED readout.
  - **2.4GHz RF Spectrum Analyzer:** Sweeps all 126 channels (`2400–2525 MHz`) via `NRF24L01+PA+LNA` to detect both Wi-Fi and non-Wi-Fi interference (Bluetooth, microwaves, etc.).
  - **Instant Mode Switching:** Toggle via the onboard `BOOT` button (`GPIO 0`) or serial commands (`w` / `r`).
  - **Radio Isolation:** Powers down `NRF24L01` during Wi-Fi scans and disables ESP32 Wi-Fi during RF sweeps to prevent self-interference.
- **Automated Python Logging (`dorm_logger.py`)**
  - Captures structured CSV streams over USB Serial (`115200` baud) with real-time timestamps and custom location tags.
- **Statistical & Spectral Analytics (`dorm_analyzer.py`)**
  - Generates RSSI stability timelines (with `-67 / -75 / -85 dBm` thresholds), unique AP counts per channel, and 2.4GHz RF occupancy charts.
- **Dual-Band & Network-Layer Diagnostics (`net_diag.py`)**
  - Scans `2.4GHz` and `5GHz` BSSIDs via Windows `netsh` and compares **Default Gateway** vs. **Internet (`8.8.8.8`)** latency, packet loss, and jitter to isolate local Wi-Fi issues from upstream backhaul congestion.
- **2D RSSI Coverage Heatmap (`dorm_heatmap.py`)**
  - Uses Inverse Distance Weighting (IDW) interpolation to map signal coverage, dead zones (`-100 dBm`), and likely AP direction across a floor plan.

---

## Hardware Architecture & Wiring

### Bill of Materials (BOM)
- 1× **ESP32 DevKit** (38-pin)
- 1× **0.96" I2C OLED Display** (`SSD1306`, `128×64`)
- 1× **NRF24L01+PA+LNA** module with external SMA antenna
- 1× **100µF Electrolytic Capacitor** (`16V` or `25V`) across `3.3V` and `GND` for power rail stabilization

### Pinout Table

| Peripheral | Module Pin | ESP32 Pin | Notes |
| :--- | :--- | :--- | :--- |
| **OLED (I2C)** | `VCC` / `GND` | `3V3` / `GND` | Shared 3.3V bus |
| | `SDA` | `GPIO 21` | I2C Data |
| | `SCL` | `GPIO 22` | I2C Clock |
| **NRF24L01 (VSPI)** | `VCC` / `GND` | `3V3` / `GND` | **Never connect to 5V**; place 100µF cap across rails |
| | `CE` | `GPIO 4` | RX/TX Control |
| | `CSN` | `GPIO 5` | SPI Chip Select |
| | `SCK` | `GPIO 18` | SPI Clock |
| | `MISO` | `GPIO 19` | SPI MISO |
| | `MOSI` | `GPIO 23` | SPI MOSI |
| | `IRQ` | *Unconnected* | — |
| **Mode Button** | Onboard `BOOT` | `GPIO 0` | Active LOW interrupt |

---

## Quick Start

### 1. Flash the Firmware
1. Open `firmware/dormnet_esp32/dormnet_esp32.ino` in **Arduino IDE 2.x**.
2. Install required libraries via Library Manager:
   - `RF24` by TMRh20
   - `Adafruit SSD1306`
   - `Adafruit GFX Library`
3. Select your ESP32 board and COM port, then upload.

### 2. Install Python Dependencies
```bash
git clone [https://github.com/mogtderi/DormNet-Analyzer.git](https://github.com/mogtderi/DormNet-Analyzer.git)
cd DormNet-Analyzer
pip install -r requirements.txt
