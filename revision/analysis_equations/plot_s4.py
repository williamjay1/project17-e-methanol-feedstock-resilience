"""Render Figure S4 from the equations and independently checked reference rates."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
from PIL import Image

from verify_equations import reference_cases, F, C0, S0

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, required=True, help="Directory for Figure S4")
output = parser.parse_args().out
output.mkdir(parents=True, exist_ok=True)
rates = reference_cases()

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
    "xtick.labelsize": 7.8,
    "ytick.labelsize": 7.8,
    "axes.labelsize": 8.2,
    "font.size": 8.2,
    "axes.edgecolor": "#2C2C2C",
    "axes.labelcolor": "#1C1C1C",
    "xtick.color": "#1C1C1C",
    "ytick.color": "#1C1C1C",
    "axes.unicode_minus": False,
    "text.usetex": False,
    "savefig.bbox": None,
    "savefig.transparent": False,
    "mathtext.fontset": "stixsans",
})

mean_day, carbon, combined = 24 * F, C0, S0
common, fixed, flexible = "#3D4248", "#B55B00", "#006EAC"
fig, axes = plt.subplots(1, 2, sharey=True, figsize=(153 / 25.4, 74 / 25.4))
fig.subplots_adjust(left=.113, bottom=.197, right=.979, top=.757, wspace=.118)

for ax, panel, n in zip(axes, ["a", "b"], [14, 21]):
    m = 60 - n
    headroom = np.array([carbon, combined]) / (mean_day * m)
    for row in rates:
        if row["outage_days"] == n:
            expected = [row["first_threshold"], row["second_threshold"]]
            np.testing.assert_allclose(headroom, expected, rtol=0, atol=1e-12)
    lo, hi = headroom * 100
    flat = mean_day - carbon / n
    daily = mean_day - combined / n
    ax.set_xlim(0, 8)
    ax.set_ylim(218, 275)
    ax.set_xticks([0, 2, 4, 6, 8])
    ax.set_yticks([220, 230, 240, 250, 260, 270])
    ax.minorticks_off()
    ax.tick_params(direction="out", top=False, right=False, length=2.8, pad=3, width=.6)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["left", "bottom"]:
        ax.spines[side].set_linewidth(.6)
    ax.grid(axis="y", color="#E5E8EA", lw=.4, zorder=-5)
    ax.set_axisbelow(True)
    ax.set_title(panel, loc="left", fontweight="bold", fontsize=9, pad=7)
    ax.text(.068, 1.055, f"{n} days of supply loss, {m} of recovery",
            transform=ax.transAxes, ha="left", va="bottom", color="#1F2327", fontsize=8.15)
    ax.vlines([lo, hi], 218, [flat, daily], colors="#8A929A", linestyles=(0, (2.5, 2.2)), lw=.65)
    ax.plot([0, lo], [mean_day, flat], lw=1.6, color=common, solid_capstyle="butt")
    ax.plot([lo, 8], [flat, flat], linestyle=(0, (4, 2)), color=fixed, lw=1.55)
    ax.plot([lo, hi, 8], [flat, daily, daily], color=flexible, lw=1.65,
            solid_capstyle="butt", solid_joinstyle="round")
    for x, y, marker, color in [(lo, flat, "s", fixed), (hi, daily, "o", flexible)]:
        ax.plot(x, y, marker=marker, markersize=4.2, markeredgecolor=color,
                markerfacecolor="white", markeredgewidth=1.05, zorder=5)
        ax.annotate(f"{x:.2f}%", (x, y), xytext=(3.8, 5.2), textcoords="offset points",
                    ha="left", va="bottom", fontsize=7.8, color="#24282C")

axes[0].set_ylabel(r"Minimum firm backup (t CO$_{2}$/day)", labelpad=5)
fig.text(.547, .045, r"Recovery headroom above mean CO$_{2}$ demand (%)",
         va="bottom", ha="center", fontsize=8.35)
legend = [
    Line2D([], [], lw=1.6, color=common, label="Shared requirement"),
    Line2D([], [], lw=1.55, ls=(0, (4, 2)), color=fixed, label="Flat or repeating output"),
    Line2D([], [], lw=1.65, color=flexible, label="Daily or hourly adjustment"),
]
fig.legend(handles=legend, loc="upper center", bbox_to_anchor=(.51, 1.002), ncol=3,
           handlelength=2.2, handletextpad=.55, columnspacing=1.6, fontsize=8, frameon=False)

for ext, dpi in [("png", 600), ("pdf", 600), ("svg", 600)]:
    fig.savefig(output / f"Figure_S4.{ext}", dpi=dpi, facecolor="white")

fig.set_dpi(1200)
fig.canvas.draw()
Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[:, :, :3]).save(
    output / "Figure_S4.tif", dpi=(1200, 1200), compression="tiff_lzw")
plt.close(fig)
