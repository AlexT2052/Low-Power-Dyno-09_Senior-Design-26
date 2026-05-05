"""
Generate torque-vs-speed and power-vs-speed plots from a VESC-style CSV log.

Required input columns:
  - q_axis_current  (Iq current, A)
  - erpm            (electrical RPM)

Calculations:
  torque_Nm = q_axis_current * 0.0516
  speed_RPM = erpm / 14
  power_W   = torque_Nm * speed_RPM * 2*pi/60

Usage examples:
  python plot_power_torque_vs_speed.py 2026-04-21_13-53-54.csv
  python plot_power_torque_vs_speed.py 2026-04-21_13-53-54.csv --abs-speed
  python plot_power_torque_vs_speed.py 2026-04-21_13-53-54.csv --output-dir plots --show
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


DEFAULT_KT_NM_PER_A = 0.0516
DEFAULT_ERPM_DIVIDER = 14.0


def find_column(df: pd.DataFrame, possible_names: list[str]) -> str:
    """Find a column while ignoring capitalization and extra spaces."""
    normalized = {str(col).strip().lower(): col for col in df.columns}
    for name in possible_names:
        key = name.strip().lower()
        if key in normalized:
            return normalized[key]

    raise ValueError(
        "Could not find any of these columns: "
        + ", ".join(possible_names)
        + f"\nAvailable columns are: {list(df.columns)}"
    )


def load_and_calculate(
    csv_path: Path,
    kt_nm_per_a: float,
    erpm_divider: float,
    use_abs_speed: bool,
) -> pd.DataFrame:
    """Load CSV and add speed, torque, and power columns."""
    # sep=None lets pandas auto-detect semicolon, comma, tab, etc.
    df = pd.read_csv(csv_path, sep=None, engine="python")

    iq_col = find_column(df, ["q_axis_current", "iq_current", "iq", "i_q"])
    erpm_col = find_column(df, ["erpm", "eRPM", "electrical_rpm"])

    df[iq_col] = pd.to_numeric(df[iq_col], errors="coerce")
    df[erpm_col] = pd.to_numeric(df[erpm_col], errors="coerce")
    df = df.dropna(subset=[iq_col, erpm_col]).copy()

    df["iq_current_A"] = df[iq_col]
    df["erpm"] = df[erpm_col]
    df["speed_rpm_signed"] = df["erpm"] / erpm_divider
    df["speed_rpm"] = df["speed_rpm_signed"].abs() if use_abs_speed else df["speed_rpm_signed"]
    df["torque_Nm"] = df["iq_current_A"] * kt_nm_per_a

    omega_rad_per_s = df["speed_rpm"] * (2.0 * np.pi / 60.0)
    df["power_W"] = df["torque_Nm"] * omega_rad_per_s
    df["power_kW"] = df["power_W"] / 1000.0

    return df


def save_plot(
    df: pd.DataFrame,
    y_col: str,
    y_label: str,
    title: str,
    output_path: Path,
    smooth_window: int,
) -> None:
    """Save one scatter plot with an optional rolling average line."""
    plot_df = df.sort_values("speed_rpm")

    fig, ax = plt.subplots(figsize=(8, 5), dpi=160)
    ax.scatter(plot_df["speed_rpm"], plot_df[y_col], s=14, alpha=0.55, label="Raw samples")

    if smooth_window > 1 and len(plot_df) >= smooth_window:
        smooth = plot_df[y_col].rolling(window=smooth_window, center=True).mean()
        ax.plot(plot_df["speed_rpm"], smooth, linewidth=2, label=f"Rolling mean, n={smooth_window}")

    ax.set_title(title)
    ax.set_xlabel("Speed (RPM) = eRPM / 14")
    ax.set_ylabel(y_label)
    ax.grid(True, alpha=0.3)
    if smooth_window > 1:
        ax.legend()

    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create torque-vs-speed and power-vs-speed plots from a CSV log."
    )
    parser.add_argument("csv", type=Path, help="Path to the input CSV file")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Folder for the output plots and calculated CSV. Default: same folder as input CSV.",
    )
    parser.add_argument(
        "--kt",
        type=float,
        default=DEFAULT_KT_NM_PER_A,
        help=f"Torque constant in Nm/A. Default: {DEFAULT_KT_NM_PER_A}",
    )
    parser.add_argument(
        "--erpm-divider",
        type=float,
        default=DEFAULT_ERPM_DIVIDER,
        help=f"Divide eRPM by this value to get mechanical RPM. Default: {DEFAULT_ERPM_DIVIDER}",
    )
    parser.add_argument(
        "--abs-speed",
        action="store_true",
        help="Plot against abs(eRPM / divider). Useful if the motor log is in the negative direction.",
    )
    parser.add_argument(
        "--smooth-window",
        type=int,
        default=0,
        help="Optional rolling-average window in samples. Use 0 or 1 for no smoothing.",
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="Show plots interactively after saving them.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    csv_path = args.csv.expanduser().resolve()
    if not csv_path.exists():
        raise FileNotFoundError(f"Input CSV not found: {csv_path}")

    output_dir = args.output_dir or csv_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    df = load_and_calculate(
        csv_path=csv_path,
        kt_nm_per_a=args.kt,
        erpm_divider=args.erpm_divider,
        use_abs_speed=args.abs_speed,
    )

    suffix = "abs_speed" if args.abs_speed else "signed_speed"
    torque_plot = output_dir / f"torque_vs_speed_{suffix}.png"
    power_plot = output_dir / f"power_vs_speed_{suffix}.png"
    calculated_csv = output_dir / f"{csv_path.stem}_with_torque_power_{suffix}.csv"

    save_plot(
        df=df,
        y_col="torque_Nm",
        y_label="Torque (Nm) = Iq * 0.0516",
        title="Torque vs Speed",
        output_path=torque_plot,
        smooth_window=args.smooth_window,
    )
    save_plot(
        df=df,
        y_col="power_kW",
        y_label="Power (kW) = Torque * Speed * 2π/60",
        title="Power vs Speed",
        output_path=power_plot,
        smooth_window=args.smooth_window,
    )

    df.to_csv(calculated_csv, index=False)

    print(f"Saved: {torque_plot}")
    print(f"Saved: {power_plot}")
    print(f"Saved: {calculated_csv}")
    print("\nSummary:")
    print(f"  Samples used: {len(df)}")
    print(f"  Speed range, plotted RPM: {df['speed_rpm'].min():.2f} to {df['speed_rpm'].max():.2f}")
    print(f"  Torque range, Nm: {df['torque_Nm'].min():.3f} to {df['torque_Nm'].max():.3f}")
    print(f"  Power range, kW: {df['power_kW'].min():.3f} to {df['power_kW'].max():.3f}")

    if args.show:
        # Reload saved images in an interactive matplotlib session if requested.
        for img_path in [torque_plot, power_plot]:
            img = plt.imread(img_path)
            plt.figure(figsize=(8, 5))
            plt.imshow(img)
            plt.axis("off")
            plt.title(img_path.name)
        plt.show()


if __name__ == "__main__":
    main()
