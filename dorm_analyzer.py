import os
import sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # ذخیره مطمئن نمودارها بدون نیاز به پنجره گرافیکی معلق
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

DATA_DIR = "data"
REPORT_DIR = "reports"
WIFI_CSV = os.path.join(DATA_DIR, "wifi_data.csv")
RF_CSV = os.path.join(DATA_DIR, "rf_data.csv")


def load_wifi_data(filepath):
    if not os.path.isfile(filepath):
        print(f"[WARN] File not found: {filepath}")
        return pd.DataFrame()

    df = pd.read_csv(filepath)
    if df.empty:
        return df

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df["rssi"] = pd.to_numeric(df["rssi"], errors="coerce")
    df["channel"] = pd.to_numeric(df["channel"], errors="coerce")

    # حذف سطرهای خالی، خطا و رکوردهای NONE (0 dBm)
    df = df.dropna(subset=["timestamp", "rssi", "channel"])
    df = df[(df["ssid"] != "NONE") & (df["rssi"] < 0) & (df["channel"] > 0)]
    return df


def load_rf_data(filepath):
    if not os.path.isfile(filepath):
        print(f"[WARN] File not found: {filepath}")
        return pd.DataFrame()

    df = pd.read_csv(filepath)
    if df.empty:
        return df

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    ch_cols = [f"c{i}" for i in range(1, 14)]
    for col in ["peak_mhz", "peak_pct"] + ch_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["timestamp", "peak_mhz", "peak_pct"])
    return df


def print_wifi_summary(df):
    print("\n================ WI-FI ANALYSIS SUMMARY ================")
    if df.empty:
        print("No valid Wi-Fi records found.")
        return

    ssid_stats = (
        df.groupby("ssid")
        .agg(
            samples=("rssi", "count"),
            mean_rssi=("rssi", "mean"),
            min_rssi=("rssi", "min"),
            max_rssi=("rssi", "max"),
            std_rssi=("rssi", "std"),
            main_ch=("channel", lambda x: int(x.mode().iloc[0]))
        )
        .sort_values(by="mean_rssi", ascending=False)
    )
    ssid_stats["std_rssi"] = ssid_stats["std_rssi"].fillna(0).round(2)
    ssid_stats["mean_rssi"] = ssid_stats["mean_rssi"].round(1)
    print("\n--- By SSID ---")
    print(ssid_stats.to_string())

    loc_stats = (
        df.groupby("location")
        .agg(
            samples=("rssi", "count"),
            unique_aps=("bssid", "nunique"),
            mean_rssi=("rssi", "mean"),
            best_rssi=("rssi", "max"),
            worst_rssi=("rssi", "min")
        )
    )
    loc_stats["mean_rssi"] = loc_stats["mean_rssi"].round(1)
    print("\n--- By Location ---")
    print(loc_stats.to_string())


def print_rf_summary(df):
    print("\n============= 2.4GHz RF SPECTRUM SUMMARY ===============")
    if df.empty:
        print("No valid RF records found.")
        return

    ch_cols = [f"c{i}" for i in range(1, 14)]
    means = df[ch_cols].mean()
    maxes = df[ch_cols].max()

    print(f"Total RF Frames : {len(df)}")
    print(f"Max Observed Peak: {int(df['peak_mhz'].loc[df['peak_pct'].idxmax()])} MHz ({int(df['peak_pct'].max())}%)")
    print("\nChannel Occupancy (Wi-Fi Ch 1..13):")
    for i, col in enumerate(ch_cols, start=1):
        tag = "  <-- Non-overlapping" if i in (1, 6, 11) else ""
        print(f"  Ch {i:2d} ({2407 + i * 5} MHz): Avg = {means[col]:5.1f}% | Max = {maxes[col]:5.1f}%{tag}")

    # پیشنهاد بهترین کانال غیرمتداخل (1، 6 یا 11)
    candidates = {"Ch 1": means["c1"], "Ch 6": means["c6"], "Ch 11": means["c11"]}
    best_ch = min(candidates, key=candidates.get)
    print(f"\n>>> Cleanest Non-Overlapping Channel (RF-based): {best_ch} (Avg: {candidates[best_ch]:.1f}%)")


def plot_rssi_timeline(df):
    if df.empty:
        return

    plt.figure(figsize=(11, 5))
    top_ssids = df["ssid"].value_counts().head(6).index

    for ssid in top_ssids:
        sub = df[df["ssid"] == ssid].sort_values("timestamp")
        plt.plot(sub["timestamp"], sub["rssi"], marker="o", linewidth=1.8, markersize=4, label=ssid)

    # خطوط آستانه استاندارد مهندسی شبکه
    plt.axhline(-67, color="green", linestyle="--", linewidth=1, alpha=0.7, label="Good (-67 dBm)")
    plt.axhline(-75, color="orange", linestyle="--", linewidth=1, alpha=0.7, label="Fair (-75 dBm)")
    plt.axhline(-85, color="red", linestyle="--", linewidth=1, alpha=0.7, label="Unstable (-85 dBm)")

    plt.title("Wi-Fi 2.4GHz Signal Strength (RSSI) Over Time")
    plt.xlabel("Time")
    plt.ylabel("RSSI (dBm)")
    plt.ylim(-102, -30)
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend(loc="best", fontsize=8)
    plt.gca().xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    plt.xticks(rotation=30)
    plt.tight_layout()

    out_path = os.path.join(REPORT_DIR, "1_rssi_timeline.png")
    plt.savefig(out_path, dpi=150)
    plt.close()
    print(f"[SAVED] {out_path}")


def plot_wifi_channels(df):
    if df.empty:
        return

    # شمارش تعداد Access Pointهای یکتا (BSSID) روی هر کانال
    ap_per_ch = df.groupby("channel")["bssid"].nunique().reindex(range(1, 14), fill_value=0)

    plt.figure(figsize=(10, 4.5))
    colors = ["#2ca02c" if ch in (1, 6, 11) else "#1f77b4" for ch in ap_per_ch.index]
    bars = plt.bar(ap_per_ch.index, ap_per_ch.values, color=colors, edgecolor="black", alpha=0.85)

    for bar in bars:
        h = bar.get_height()
        if h > 0:
            plt.text(bar.get_x() + bar.get_width() / 2, h + 0.05, f"{int(h)}", ha="center", va="bottom", fontsize=9)

    plt.title("Unique Wi-Fi Access Points per Channel (Green = Ch 1, 6, 11)")
    plt.xlabel("Wi-Fi Channel (2.4GHz)")
    plt.ylabel("Number of Unique APs (BSSID)")
    plt.xticks(range(1, 14))
    plt.yticks(range(0, max(int(ap_per_ch.max()) + 2, 3)))
    plt.grid(axis="y", linestyle=":", alpha=0.6)
    plt.tight_layout()

    out_path = os.path.join(REPORT_DIR, "2_wifi_channels.png")
    plt.savefig(out_path, dpi=150)
    plt.close()
    print(f"[SAVED] {out_path}")


def plot_rf_spectrum(df):
    if df.empty:
        return

    ch_cols = [f"c{i}" for i in range(1, 14)]
    channels = list(range(1, 14))
    avg_vals = [df[c].mean() for c in ch_cols]
    max_vals = [df[c].max() for c in ch_cols]

    plt.figure(figsize=(10, 4.5))
    x = range(len(channels))
    width = 0.38

    plt.bar([i - width / 2 for i in x], avg_vals, width=width, label="Average Occupancy (%)", color="#1f77b4")
    plt.bar([i + width / 2 for i in x], max_vals, width=width, label="Peak Occupancy (%)", color="#ff7f0e", alpha=0.85)

    plt.title("2.4GHz RF Spectrum Occupancy (NRF24L01)")
    plt.xlabel("Wi-Fi Channel Equivalent (1 - 13)")
    plt.ylabel("Channel Activity (%)")
    plt.xticks(list(x), [f"Ch {c}" for c in channels])
    plt.ylim(0, max(max(max_vals) + 10, 25))
    plt.grid(axis="y", linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()

    out_path = os.path.join(REPORT_DIR, "3_rf_spectrum.png")
    plt.savefig(out_path, dpi=150)
    plt.close()
    print(f"[SAVED] {out_path}")


def main():
    os.makedirs(REPORT_DIR, exist_ok=True)
    wifi_df = load_wifi_data(WIFI_CSV)
    rf_df = load_rf_data(RF_CSV)

    if wifi_df.empty and rf_df.empty:
        print("[ERROR] No valid data found in data/wifi_data.csv or data/rf_data.csv.")
        sys.exit(1)

    print_wifi_summary(wifi_df)
    print_rf_summary(rf_df)

    print("\n================ GENERATING CHARTS =====================")
    plot_rssi_timeline(wifi_df)
    plot_wifi_channels(wifi_df)
    plot_rf_spectrum(rf_df)
    print("========================================================\n")


if __name__ == "__main__":
    main()