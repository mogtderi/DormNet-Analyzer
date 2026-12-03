# DormNet-Analyzer

An end-to-end embedded hardware and Python analytics toolkit for **Wi-Fi site surveying, 2.4GHz RF spectrum analysis, network-layer root-cause diagnostics, and 2D RSSI coverage heatmap generation**.

## Key Features
- **Unified Dual-Mode ESP32 Firmware (`Wi-Fi` + `RF Spectrum`):** Scans 2.4GHz Wi-Fi networks and sweeps all 126 channels (`2400–2525 MHz`) via `NRF24L01+PA+LNA` with live 0.96" OLED output and instant mode switching via the onboard `BOOT` button (`GPIO 0`) or serial commands (`w` / `r`).
- **Automated Serial Logger (`dorm_logger.py`):** Captures structured CSV streams over USB Serial (`115200` baud) with timestamps and location tags.
- **Spectral & RSSI Analytics (`dorm_analyzer.py`):** Generates RSSI stability timelines (`-67 / -75 / -85 dBm` thresholds), unique AP counts per channel, and 2.4GHz RF occupancy charts.
- **Dual-Band & Network-Layer Diagnostics (`net_diag.py`):** Scans `2.4GHz`/`5GHz` BSSIDs via Windows `netsh` and compares **Gateway** vs. **Internet (`8.8.8.8`)** latency, packet loss, and jitter.
- **2D RSSI Coverage Heatmap (`dorm_heatmap.py`):** Uses Inverse Distance Weighting (IDW) interpolation to map signal coverage and dead zones (`-100 dBm`).

## Hardware Pinout
| Peripheral | Module Pin | ESP32 Pin | Notes |
| :--- | :--- | :--- | :--- |
| **OLED (I2C)** | `VCC` / `GND` / `SDA` / `SCL` | `3V3` / `GND` / `GPIO 21` / `GPIO 22` | Shared 3.3V bus |
| **NRF24L01 (VSPI)** | `VCC` / `GND` | `3V3` / `GND` | Never use 5V; add 100µF cap across rails |
| | `CE` / `CSN` / `SCK` / `MISO` / `MOSI` | `GPIO 4` / `5` / `18` / `19` / `23` | `IRQ` unconnected |
| **Mode Switch** | Onboard `BOOT` | `GPIO 0` | Active LOW interrupt |

## Quick Start
1. Flash `firmware/dormnet_esp32/dormnet_esp32.ino` via Arduino IDE (Libraries: `RF24`, `Adafruit SSD1306`, `Adafruit GFX`).
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
