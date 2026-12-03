import os
import re
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
REPORT_DIR = os.path.join(BASE_DIR, "reports")
WIFI_CSV = os.path.join(DATA_DIR, "wifi_data.csv")
LOC_CSV = os.path.join(DATA_DIR, "locations.csv")


def load_wifi(filepath):
    if not os.path.isfile(filepath):
        print(f"[ERROR] Wi-Fi data not found: {filepath}")
        print(">>> First run: cd /d D:\\DORMNetProject && python dorm_logger.py")
        sys.exit(1)

    df = pd.read_csv(filepath)
    if df.empty:
        print("[ERROR] wifi_data.csv is empty.")
        sys.exit(1)

    df["location"] = df["location"].astype(str).str.strip()
    df["ssid"] = df["ssid"].astype(str).str.strip()
    df["rssi"] = pd.to_numeric(df["rssi"], errors="coerce")
    df["channel"] = pd.to_numeric(df["channel"], errors="coerce")
    df = df.dropna(subset=["rssi", "channel"])
    return df


def ensure_locations_file(df):
    unique_locs = sorted(df["location"].unique().tolist())

    if not os.path.isfile(LOC_CSV):
        os.makedirs(DATA_DIR, exist_ok=True)
        template = pd.DataFrame({
            "location": unique_locs,
            "x": [i * 5 for i in range(len(unique_locs))],
            "y": [0 for _ in range(len(unique_locs))]
        })
        template.to_csv(LOC_CSV, index=False)
        print(f"\n[ACTION REQUIRED] Created template file: {LOC_CSV}")
        print("Open it in Notepad or Excel and enter approximate (x, y) meters/steps for each location:")
        print(template.to_string(index=False))
        print("\nAfter saving locations.csv, run 'python dorm_heatmap.py' again.")
        sys.exit(0)

    loc_df = pd.read_csv(LOC_CSV)
    loc_df["location"] = loc_df["location"].astype(str).str.strip()
    loc_df["x"] = pd.to_numeric(loc_df["x"], errors="coerce")
    loc_df["y"] = pd.to_numeric(loc_df["y"], errors="coerce")
    loc_df = loc_df.dropna(subset=["x", "y"])

    missing = [l for l in unique_locs if l not in set(loc_df["location"])]
    if missing:
        print(f"[WARN] These locations exist in wifi_data.csv but are missing from locations.csv: {missing}")

    return loc_df


def choose_target_ssid(df):
    valid = df[(df["ssid"] != "NONE") & (df["rssi"] < 0)]
    if valid.empty:
        print("[ERROR] No valid SSIDs found in wifi_data.csv.")
        sys.exit(1)

    summary = (
        valid.groupby("ssid")
        .agg(samples=("rssi", "count"), locs=("location", "nunique"), mean_rssi=("rssi", "mean"))
        .sort_values(by=["locs", "samples"], ascending=False)
        .reset_index()
    )

    print("\n=== Detected Wi-Fi Networks (2.4GHz) ===")
    for idx, row in summary.iterrows():
        print(f"  {idx + 1}) {row['ssid']:<20s} | Locations: {int(row['locs']):2d} | Samples: {int(row['samples']):3d} | Avg: {row['mean_rssi']:.1f} dBm")

    if len(summary) == 1:
        chosen = summary.iloc[0]["ssid"]
        print(f"[INFO] Auto-selected: {chosen}")
        return chosen

    while True:
        ans = input("\nSelect network number to plot Heatmap [1]: ").strip()
        if ans == "":
            return summary.iloc[0]["ssid"]
        if ans.isdigit() and 1 <= int(ans) <= len(summary):
            return summary.iloc[int(ans) - 1]["ssid"]
        print("Invalid number. Try again.")


def idw_interpolate(px, py, pval, gx, gy, power=2.0):
    # درون‌یابی وزنی معکوس فاصله (IDW) - پایدار برای هر چیدمان (حتی نقاط هم‌خط در راهرو)
    dx = gx[..., None] - px[None, None, :]
    dy = gy[..., None] - py[None, None, :]
    dist = np.sqrt(dx ** 2 + dy ** 2)
    weights = 1.0 / (dist ** power + 1e-6)
    return np.sum(weights * pval[None, None, :], axis=-1) / np.sum(weights, axis=-1)


def generate_heatmap(df, loc_df, target_ssid):
    surveyed_locs = set(df["location"].unique())
    loc_df = loc_df[loc_df["location"].isin(surveyed_locs)].copy()

    if len(loc_df) < 2:
        print("[ERROR] Need at least 2 measured locations in locations.csv to draw a Heatmap.")
        sys.exit(1)

    sub = df[(df["ssid"] == target_ssid) & (df["rssi"] < 0)]
    avg_by_loc = sub.groupby("location")["rssi"].mean().to_dict()

    # اگر در نقطه‌ای اسکن انجام شده ولی شبکه هدف اصلاً دیده نشده، مقدار -100 dBm (نقطه کور) ثبت می‌شود
    loc_df["mean_rssi"] = loc_df["location"].map(lambda l: avg_by_loc.get(l, -100.0))
    loc_df["detected"] = loc_df["location"].map(lambda l: l in avg_by_loc)

    print(f"\n=== Heatmap Points for '{target_ssid}' ===")
    print(loc_df[["location", "x", "y", "mean_rssi", "detected"]].to_string(index=False))

    px = loc_df["x"].to_numpy(dtype=float)
    py = loc_df["y"].to_numpy(dtype=float)
    pval = loc_df["mean_rssi"].to_numpy(dtype=float)

    x_span = max(px.max() - px.min(), 4.0)
    y_span = max(py.max() - py.min(), 4.0)
    pad_x = x_span * 0.18
    pad_y = y_span * 0.18

    grid_x = np.linspace(px.min() - pad_x, px.max() + pad_x, 220)
    grid_y = np.linspace(py.min() - pad_y, py.max() + pad_y, 220)
    GX, GY = np.meshgrid(grid_x, grid_y)
    GZ = idw_interpolate(px, py, pval, GX, GY, power=2.0)

    os.makedirs(REPORT_DIR, exist_ok=True)
    safe_ssid = re.sub(r"[^a-zA-Z0-9_-]", "_", target_ssid)
    out_path = os.path.join(REPORT_DIR, f"4_wifi_heatmap_{safe_ssid}.png")

    plt.figure(figsize=(10.5, 7))
    levels = np.linspace(-100, -45, 23)
    cf = plt.contourf(GX, GY, GZ, levels=levels, cmap="RdYlGn", extend="both")
    cbar = plt.colorbar(cf, label="Signal Strength (RSSI dBm)")
    cbar.set_ticks([-100, -90, -85, -75, -67, -55, -45])

    # رسم خطوط هم‌تراز کلیدی (-85 و -75 و -67 dBm)
    cs = plt.contour(GX, GY, GZ, levels=[-85, -75, -67], colors="black", linewidths=0.9, linestyles="--")
    plt.clabel(cs, inline=True, fontsize=8, fmt="%d dBm")

    # نمایش نقاط اندازه‌گیری‌شده
    det_df = loc_df[loc_df["detected"]]
    dead_df = loc_df[~loc_df["detected"]]

    if not det_df.empty:
        plt.scatter(det_df["x"], det_df["y"], c="black", s=65, zorder=5, label="Measured Point")
    if not dead_df.empty:
        plt.scatter(dead_df["x"], dead_df["y"], c="darkred", marker="x", s=95, linewidths=2.5, zorder=6, label="No Signal (-100 dBm)")

    for _, row in loc_df.iterrows():
        label_txt = f"{row['location']}\n({row['mean_rssi']:.0f} dBm)" if row["detected"] else f"{row['location']}\n(NO SIG)"
        plt.annotate(
            label_txt,
            (row["x"], row["y"]),
            textcoords="offset points",
            xytext=(0, 9),
            ha="center",
            fontsize=8.5,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="gray", alpha=0.82)
        )

    # مشخص کردن قوی‌ترین نقطه (سرنخ جهت Access Point فعلی)
    best_row = loc_df.loc[loc_df["mean_rssi"].idxmax()]
    if best_row["detected"]:
        plt.scatter([best_row["x"]], [best_row["y"]], facecolors="none", edgecolors="blue", s=240, linewidths=2.5, zorder=7, label="Strongest Point (AP Direction)")

    plt.title(f"Dormitory Wi-Fi Coverage Heatmap (2.4GHz) - SSID: {target_ssid}")
    plt.xlabel("X Coordinate (meters / steps)")
    plt.ylabel("Y Coordinate (meters / steps)")
    plt.grid(True, linestyle=":", alpha=0.45)
    plt.legend(loc="lower right", fontsize=8.5)
    plt.tight_layout()
    plt.savefig(out_path, dpi=160)
    plt.close()

    print(f"\n[SAVED] Heatmap generated: {out_path}")
    print(f">>> Strongest Point: {best_row['location']} ({best_row['mean_rssi']:.1f} dBm) -> Likely direction of AP.")


def main():
    df = load_wifi(WIFI_CSV)
    loc_df = ensure_locations_file(df)
    target_ssid = choose_target_ssid(df)
    generate_heatmap(df, loc_df, target_ssid)


if __name__ == "__main__":
    main()