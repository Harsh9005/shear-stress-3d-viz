#!/usr/bin/env python3
"""Dark-theme publication figure generator for The Hemodynamic Landscape.

Reads the canonical single-source-of-truth dataset ``docs/data/data.json`` and
renders four cohesive obsidian-slate (#0B0E16) publication plates (PNG @ 300 dpi
+ vector PDF) into ``figures/``:

  1. wss_map.{png,pdf}   — 74-vessel anatomical WSS atlas + 4-decade S47 spectrum
  2. scenarios.{png,pdf} — pathological vascular remodeling (bifurcation, stenosis, tumor) + S47 shift
  3. shear_gap.{png,pdf} — benchtop release hardware + honest 6-decade S47 Shear Gap
  4. spectrum.{png,pdf}  — nanocarrier mechanobiology + S12 multi-architecture trajectories

When ``--renders-dir`` and ``--lib-dir`` point to transparent RGBA 3D studio renders,
each plate composites those 3D assets cleanly onto dark glassmorphic studio frames.
Without external 3D renders, the script falls back gracefully to vector coronal
vasculature and quantitative panels derived solely from ``docs/data/data.json``.

Run:
  python3 figures/generate_static_figures.py [--renders-dir DIR] [--lib-dir DIR]
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.gridspec as gridspec
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
from matplotlib import font_manager
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA_PATH = ROOT / "docs" / "data" / "data.json"
OUT_DIR = HERE

# Dark obsidian-slate theme matching the interactive WebGL application
BG = "#0B0E16"
CARD_BG = "#111726"
CARD_BORDER = "#22304A"
TEXT = "#EAF0FA"
MUTED = "#98A9C4"
GRID = "#1E283D"

# Bright high-contrast dark-background counterparts of the CVD-safe ordinal + carrier palette
PAL = {
    "sinusoid": "#60A5FA",        # luminous cobalt-indigo on dark bg
    "venous": "#22D3EE",          # crisp cyan
    "arterial": "#FBBF24",        # warm amber-gold
    "arteriolar": "#F87171",      # bright crimson-coral
    "stenosis": "#E879F9",        # luminous magenta-violet
    "benchtop": "#94A3B8",        # cool slate grey
    "soft_liposome": "#FB923C",   # vivid orange
    "rigid_liposome": "#60A5FA",  # bright sapphire
    "shear_carrier": "#34D399",   # crisp emerald
}

MARKERS = {
    "sinusoid": "o",
    "venous": "s",
    "arterial": "^",
    "arteriolar": "D",
    "stenosis": "v",
    "benchtop": "o",
    "soft_liposome": "s",
    "rigid_liposome": "^",
    "shear_carrier": "D",
}

DASHES = {
    "soft_liposome": [5, 2],
    "rigid_liposome": [1.5, 2],
    "shear_carrier": [5, 2, 1.5, 2],
}


def apply_dark_theme() -> None:
    preferred = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
    avail = {f.name for f in font_manager.fontManager.ttflist}
    chosen = [n for n in preferred if n in avail] or ["DejaVu Sans"]
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": chosen,
        "pdf.fonttype": 42,
        "figure.facecolor": BG,
        "savefig.facecolor": BG,
        "axes.facecolor": BG,
        "axes.edgecolor": CARD_BORDER,
        "axes.labelcolor": TEXT,
        "text.color": TEXT,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.titlecolor": TEXT,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.dpi": 120,
        "savefig.dpi": 300,
    })


def load_data() -> dict:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def build_cmap(colorscale: list[dict]) -> LinearSegmentedColormap:
    stops = sorted(colorscale, key=lambda c: c["stop"])
    colors = [(c["stop"], tuple(v / 255.0 for v in c["rgb"])) for c in stops]
    return LinearSegmentedColormap.from_list("wss", colors, N=512)


def load_dark_studio_rgba(path: Path | None, target_aspect: float | None = None,
                          pad_frac: float = 0.05, spotlight: bool = True) -> np.ndarray | None:
    """Crop transparent RGBA 3D render and composite onto dark obsidian studio card with subtle radial halo."""
    if path is None or not path.is_file():
        return None
    im = Image.open(path).convert("RGBA")
    arr = np.asarray(im)
    ys, xs = np.where(arr[:, :, 3] > 12)
    if len(xs) > 0:
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        px = int(round((x1 - x0) * pad_frac))
        py = int(round((y1 - y0) * pad_frac))
        im = im.crop((max(0, x0 - px), max(0, y0 - py),
                      min(arr.shape[1], x1 + px), min(arr.shape[0], y1 + py)))
    w, h = im.size
    if target_aspect is not None:
        cur = w / float(max(1, h))
        if cur > target_aspect:
            nw, nh = w, int(round(w / target_aspect))
        else:
            nw, nh = int(round(h * target_aspect)), h
    else:
        nw, nh = w, h

    # Build subtle dark-obsidian studio card background with gentle cool center illumination
    yy, xx = np.mgrid[0:nh, 0:nw]
    rx = (xx - nw * 0.5) / max(1.0, nw * 0.55)
    ry = (yy - nh * 0.5) / max(1.0, nh * 0.55)
    rad2 = rx * rx + ry * ry
    glow = np.exp(-rad2 * 1.45) if spotlight else np.zeros_like(rad2)
    # Dark card #111726 lifting softly to #23304A behind translucent glass / 3D subjects
    bg_r = np.clip(17.0 + 28.0 * glow, 0, 255)
    bg_g = np.clip(23.0 + 36.0 * glow, 0, 255)
    bg_b = np.clip(38.0 + 52.0 * glow, 0, 255)
    bg_arr = np.stack([bg_r, bg_g, bg_b, np.full_like(bg_r, 255.0)], axis=-1).astype(np.uint8)
    canvas = Image.fromarray(bg_arr, mode="RGBA")
    canvas.alpha_composite(im, ((nw - w) // 2, (nh - h) // 2))
    return np.asarray(canvas.convert("RGB"))


def style_card_axes(ax, title: str, badge: str | None = None) -> None:
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor(CARD_BORDER)
        sp.set_linewidth(0.9)
    ax.set_title(title, fontsize=10.0, fontweight="semibold", color=TEXT, pad=7.0)
    if badge:
        ax.text(-0.02, 1.05, badge, transform=ax.transAxes,
                fontsize=12.0, fontweight="bold", color=TEXT, ha="left", va="bottom")


def draw_coronal_fallback(ax, data: dict, cmap) -> None:
    """Fallback coronal vessel plot when external 3D renders are absent."""
    meta = data["meta"]
    log_min, log_max = meta["logMin"], meta["logMax"]
    norm = Normalize(0.0, 1.0)
    ax.set_facecolor(CARD_BG)
    xs_all, zs_all = [], []
    for v in data["vessels"]:
        pts = np.asarray(v["path"], dtype=float)
        xs, zs = -pts[:, 0], pts[:, 2]  # true situs solitus anterior view
        xs_all.extend(xs.tolist())
        zs_all.extend(zs.tolist())
        lo, hi = v["wss"]
        w = math.sqrt(max(lo, 1e-6) * max(hi, 1e-6))
        pos = min(1.0, max(0.0, (math.log10(w) - log_min) / (log_max - log_min)))
        col = cmap(norm(pos))
        segs = np.stack([np.column_stack([xs[:-1], zs[:-1]]),
                         np.column_stack([xs[1:], zs[1:]])], axis=1)
        lw = max(1.0, min(4.8, v["radius"] * 1.6))
        ax.add_collection(LineCollection(segs, colors=[col], linewidths=lw, capstyle="round"))
    ax.set_xlim(min(xs_all) - 8, max(xs_all) + 8)
    ax.set_ylim(min(zs_all) - 8, max(zs_all) + 8)
    ax.set_aspect("equal")


def fmt_interval(lo: float, hi: float, open_ended: bool = False) -> str:
    def f(v: float) -> str:
        if v < 0.05:
            return f"{v:.3f}"
        if v < 1.0:
            return f"{v:.2f}".rstrip("0").rstrip(".")
        return f"{v:g}"
    return f"{f(lo)}–>1000" if open_ended else f"{f(lo)}–{f(hi)}"


def save_both(fig, stem: str) -> list[Path]:
    written = []
    for ext in ("png", "pdf"):
        out = OUT_DIR / f"{stem}.{ext}"
        fig.savefig(out, facecolor=BG, bbox_inches="tight", pad_inches=0.18,
                    metadata=({"CreationDate": None} if ext == "pdf" else {"Software": None}))
        written.append(out)
    plt.close(fig)
    return written


# ---------------------------------------------------------------------------
# Figure 1: wss_map — 74-vessel anatomical WSS atlas + 4-decade S47 spectrum
# ---------------------------------------------------------------------------
def build_wss_map(data: dict, cmap, renders_dir: Path | None) -> list[Path]:
    fig = plt.figure(figsize=(12.4, 8.6), facecolor=BG)
    gs_a = gridspec.GridSpec(1, 1, left=0.04, right=0.39, top=0.835, bottom=0.12)
    gs_b = gridspec.GridSpec(1, 1, left=0.525, right=0.96, top=0.770, bottom=0.12)
    fig.suptitle("The anatomical hemodynamic landscape across four orders of shear",
                 fontsize=14.5, fontweight="bold", color=TEXT, y=0.968)
    fig.text(0.5, 0.926,
             "True situs solitus 74-vessel atlas (47 BodyParts3D anatomical segments) paired with peer-reviewed WSS intervals",
             ha="center", fontsize=9.5, color=MUTED)

    ax_a = fig.add_subplot(gs_a[0, 0])
    img = load_dark_studio_rgba(renders_dir / "f1a_body_atlas.png" if renders_dir else None,
                                target_aspect=0.70, pad_frac=0.04)
    if img is not None:
        ax_a.imshow(img)
    else:
        draw_coronal_fallback(ax_a, data, cmap)
    style_card_axes(ax_a, "Human anatomical WSS atlas (74 vessels)", badge=None)
    ax_a.text(-0.02, 1.028, "a", transform=ax_a.transAxes,
              fontsize=12.5, fontweight="bold", color=TEXT, ha="left", va="bottom")

    ax_b = fig.add_subplot(gs_b[0, 0])
    ax_b.set_facecolor(CARD_BG)
    rows = [
        ("Hepatic sinusoids", 0.1, 0.3, 0.6, False, "sinusoid"),
        ("Lymphatic ducts", 0.1, 0.3, 0.6, False, "sinusoid"),
        ("Systemic veins", 1.0, 2.5, 6.0, False, "venous"),
        ("Hepatic portal vein", 10.1, 14.5, 19.1, False, "arterial"),
        ("Common carotid", 11.0, 12.5, 15.0, False, "arterial"),
        ("Thoracic aorta", 4.7, 15.0, 40.0, False, "arterial"),
        ("Coronary & limb arteries", 10.0, 22.0, 70.0, False, "arterial"),
        ("Resistance arterioles", 20.0, 55.0, 100.0, False, "arteriolar"),
        ("Focal severe stenosis", 100.0, 316.0, 1000.0, True, "stenosis"),
    ]
    ax_b.set_xscale("log")
    ax_b.set_xlim(0.055, 18000.0)
    ax_b.set_ylim(-0.75, len(rows) - 0.15)
    ax_b.xaxis.grid(True, which="major", color=GRID, linewidth=0.8)
    ax_b.set_axisbelow(True)
    ax_b.axvline(4.0, color="#64748B", linewidth=0.9, linestyle=":")
    ax_b.axvline(1000.0, color="#94A3B8", linewidth=0.9, linestyle="--")

    halo = [pe.withStroke(linewidth=2.5, foreground=CARD_BG)]
    for y, (lbl, lo, mid, hi, op, key) in enumerate(rows):
        col = PAL[key]
        ax_b.plot([lo, hi], [y, y], color=col, linewidth=3.2, solid_capstyle="round", zorder=3)
        ax_b.plot([lo, hi], [y, y], linestyle="None", marker="|", markersize=6.5,
                  markeredgewidth=1.4, color=col, zorder=4)
        ax_b.plot([mid], [y], linestyle="None", marker=MARKERS[key], markersize=6.5,
                  markerfacecolor=col, markeredgecolor=BG, markeredgewidth=0.8, zorder=5)
        if op:
            ax_b.annotate("", xy=(1850.0, y), xytext=(hi, y),
                          arrowprops=dict(arrowstyle="-|>", color=col, lw=1.8, shrinkA=0, shrinkB=0))
            tx = 2200.0
        else:
            tx = hi * 1.32
        ax_b.text(tx, y, fmt_interval(lo, hi, op), va="center", ha="left",
                  fontsize=8.8, fontweight="semibold", color=col, path_effects=halo, zorder=6)

    ax_b.text(2.8, 8.05, "Atheroprone <4", ha="right", va="center", fontsize=8.5, color=MUTED, path_effects=halo)
    ax_b.text(720.0, 0.05, "Rupture >1000", ha="right", va="center", fontsize=8.5, color=MUTED, path_effects=halo)
    ax_b.set_yticks(range(len(rows)))
    ax_b.set_yticklabels([r[0] for r in rows], fontsize=9.0, color=TEXT)
    ax_b.set_xticks([0.1, 1.0, 10.0, 100.0, 1000.0])
    ax_b.set_xticklabels(["0.1", "1", "10", "100", "1000"], fontsize=9.0, color=MUTED)
    ax_b.xaxis.set_minor_locator(mticker.NullLocator())
    ax_b.set_xlabel("Wall shear stress (dyne/cm²)", fontsize=10.0, color=TEXT, labelpad=6)
    ax_b.set_title("Physiological and stenotic WSS spectrum", fontsize=10.0, fontweight="semibold", color=TEXT, pad=44)
    ax_b.text(-0.24, 1.132, "b", transform=ax_b.transAxes,
              fontsize=12.5, fontweight="bold", color=TEXT, ha="left", va="bottom")

    ax_top = ax_b.secondary_xaxis("top", functions=(lambda w: w / 0.035, lambda sr: sr * 0.035))
    ax_top.set_xticks([3.0, 30.0, 300.0, 3000.0, 30000.0])
    ax_top.set_xticklabels(["3", "30", "300", "3k", "30k"], fontsize=8.5, color=MUTED)
    ax_top.xaxis.set_minor_locator(mticker.NullLocator())
    ax_top.set_xlabel("Nominal wall shear rate (s⁻¹)", fontsize=9.0, color=MUTED, labelpad=5)
    ax_top.spines["top"].set_color(CARD_BORDER)

    leg_items = [
        ("Sinusoids & lymphatics", "sinusoid"), ("Venous flow", "venous"),
        ("Laminar arterial", "arterial"), ("Arteriolar high shear", "arteriolar"),
        ("Severe stenosis (>1000)", "stenosis"),
    ]
    handles = [Line2D([0], [0], color=PAL[k], marker=MARKERS[k], lw=2.6, markersize=6, label=nm)
               for nm, k in leg_items]
    fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False,
               fontsize=8.5, labelcolor=TEXT, bbox_to_anchor=(0.5, 0.015))
    return save_both(fig, "wss_map")


# ---------------------------------------------------------------------------
# Figure 2: scenarios — Pathological vascular remodeling + S47 divergence
# ---------------------------------------------------------------------------
def build_scenarios(data: dict, renders_dir: Path | None, lib_dir: Path | None) -> list[Path]:
    fig = plt.figure(figsize=(12.4, 9.0), facecolor=BG)
    outer = gridspec.GridSpec(2, 1, height_ratios=[0.95, 1.25], hspace=0.30,
                              left=0.22, right=0.96, top=0.88, bottom=0.12)
    top_gs = gridspec.GridSpecFromSubplotSpec(1, 3, subplot_spec=outer[0], wspace=0.12)

    fig.suptitle("Pathological vascular remodeling and focal shear gradients",
                 fontsize=14.5, fontweight="bold", color=TEXT, y=0.96)
    fig.text(0.5, 0.915,
             "Bifurcation low-oscillatory recirculation, focal >1000 dyne/cm² stenotic jets, and leaky tumor microvasculature",
             ha="center", fontsize=9.5, color=MUTED)

    top_specs = [
        ("a", "Atherosclerotic bifurcation", renders_dir / "f2a_bifurcation_cutaway.png" if renders_dir else None),
        ("b", "Focal severe stenosis", renders_dir / "f2b_stenosis_cutaway.png" if renders_dir else None),
        ("c", "Tumor microvasculature",
         lib_dir / "Biomechanics_PBPK/Fenestrated_Tumor_Capillary_EPR_3D/Fenestrated_Tumor_Capillary_EPR_3D_preview.png"
         if lib_dir else None),
    ]
    # Shift top row across full width cleanly
    top_outer = gridspec.GridSpec(1, 3, left=0.05, right=0.96, top=0.85, bottom=0.53, wspace=0.10)
    for col_i, (badge, title, pth) in enumerate(top_specs):
        ax = fig.add_subplot(top_outer[0, col_i])
        img = load_dark_studio_rgba(pth, target_aspect=1.32, pad_frac=0.05)
        if img is not None:
            ax.imshow(img)
        else:
            ax.set_facecolor(CARD_BG)
            ax.text(0.5, 0.5, title, ha="center", va="center", color=MUTED, fontsize=10)
        style_card_axes(ax, title, badge=badge)

    bot_outer = gridspec.GridSpec(1, 1, left=0.23, right=0.96, top=0.44, bottom=0.12)
    ax_d = fig.add_subplot(bot_outer[0, 0])
    ax_d.set_facecolor(CARD_BG)
    rows = [
        ("Tumor neovasculature", 0.1, 0.5, 2.0, False, "sinusoid"),
        ("Atheroprone outer sinus", 0.5, 1.5, 4.0, False, "venous"),
        ("Post-stenotic wake", 0.4, 1.4, 4.0, False, "venous"),
        ("Cirrhotic portal vein", 8.8, 10.1, 11.5, False, "arterial"),
        ("Healthy laminar arterial", 10.0, 26.5, 70.0, False, "arterial"),
        ("Moderate stenosis (50–75%)", 40.0, 69.0, 120.0, False, "stenosis"),
        ("Severe stenotic throat (>80%)", 100.0, 316.0, 1000.0, True, "stenosis"),
    ]
    ax_d.set_xscale("log")
    ax_d.set_xlim(0.055, 13000.0)
    ax_d.set_ylim(-0.75, len(rows) - 0.05)
    ax_d.xaxis.grid(True, which="major", color=GRID, linewidth=0.8)
    ax_d.set_axisbelow(True)
    ax_d.axvspan(10.0, 70.0, color=PAL["arterial"], alpha=0.10, zorder=1)
    ax_d.axvline(4.0, ymin=0.16, ymax=0.98, color="#64748B", linewidth=0.9, linestyle=":")
    ax_d.axvline(1000.0, color="#94A3B8", linewidth=0.9, linestyle="--")

    halo = [pe.withStroke(linewidth=2.5, foreground=CARD_BG)]
    for y, (lbl, lo, mid, hi, op, key) in enumerate(rows):
        col = PAL[key]
        ax_d.plot([lo, hi], [y, y], color=col, linewidth=3.2, solid_capstyle="round", zorder=3)
        ax_d.plot([lo, hi], [y, y], linestyle="None", marker="|", markersize=6.5,
                  markeredgewidth=1.4, color=col, zorder=4)
        ax_d.plot([mid], [y], linestyle="None", marker=MARKERS[key], markersize=6.5,
                  markerfacecolor=col, markeredgecolor=BG, markeredgewidth=0.8, zorder=5)
        if op:
            ax_d.annotate("", xy=(1750.0, y), xytext=(hi, y),
                          arrowprops=dict(arrowstyle="-|>", color=col, lw=1.8, shrinkA=0, shrinkB=0))
            tx = 2050.0
        else:
            tx = hi * 1.30
        ax_d.text(tx, y, fmt_interval(lo, hi, op), va="center", ha="left",
                  fontsize=8.8, fontweight="semibold", color=col, path_effects=halo, zorder=6)

    ax_d.text(2.8, 6.05, "Atheroprone (<4)", ha="right", va="center", fontsize=8.5, color=MUTED, path_effects=halo)
    ax_d.text(26.5, 0.05, "Laminar (10–70)", ha="center", va="center", fontsize=8.5, color=PAL["arterial"], path_effects=halo)
    ax_d.text(720.0, 0.05, "Rupture (>1000)", ha="right", va="center", fontsize=8.5, color=MUTED, path_effects=halo)

    ax_d.set_yticks(range(len(rows)))
    ax_d.set_yticklabels([r[0] for r in rows], fontsize=9.0, color=TEXT)
    ax_d.set_xticks([0.1, 1.0, 10.0, 100.0, 1000.0])
    ax_d.set_xticklabels(["0.1", "1", "10", "100", "1000"], fontsize=9.0, color=MUTED)
    ax_d.xaxis.set_minor_locator(mticker.NullLocator())
    ax_d.set_xlabel("Wall shear stress (dyne/cm²)", fontsize=10.0, color=TEXT, labelpad=6)
    ax_d.set_title("Pathological wall shear stress divergence from healthy laminar arteries",
                   fontsize=10.0, fontweight="semibold", color=TEXT, pad=8)
    ax_d.text(-0.24, 1.05, "d", transform=ax_d.transAxes, fontsize=12.0, fontweight="bold", color=TEXT)

    handles = [Line2D([0], [0], color=PAL[k], marker=MARKERS[k], lw=2.6, markersize=6, label=nm)
               for nm, k in [("Sinusoids & tumor", "sinusoid"), ("Low / oscillatory", "venous"),
                             ("Laminar arterial", "arterial"), ("Severe stenosis (>1000)", "stenosis")]]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False,
               fontsize=8.5, labelcolor=TEXT, bbox_to_anchor=(0.5, 0.015))
    return save_both(fig, "scenarios")


# ---------------------------------------------------------------------------
# Figure 3: shear_gap — Benchtop hardware + honest 6-decade S47 Shear Gap
# ---------------------------------------------------------------------------
def build_shear_gap(renders_dir: Path | None, lib_dir: Path | None) -> list[Path]:
    fig = plt.figure(figsize=(12.4, 9.0), facecolor=BG)
    fig.suptitle("The shear gap between benchtop release assays and in vivo circulation",
                 fontsize=14.5, fontweight="bold", color=TEXT, y=0.96)
    fig.text(0.5, 0.915,
             "Honest six-decade log-scale comparison contrasting compendial assays, optimized orbital shakers, microfluidics, and flowing blood",
             ha="center", fontsize=9.5, color=MUTED)

    top_outer = gridspec.GridSpec(1, 3, left=0.05, right=0.96, top=0.85, bottom=0.55, wspace=0.10)
    top_specs = [
        ("a", "Dialysis bag",
         lib_dir / "Lab_Release_Manufacturing/Dialysis_Beaker_Setup_360/Dialysis_Beaker_Setup_360_preview.png"
         if lib_dir else None),
        (None, "USP II paddle",
         lib_dir / "Lab_Release_Manufacturing/USP_Apparatus_II_Paddle_Dissolution_Vessel/USP_Apparatus_II_Paddle_Dissolution_Vessel_preview.png"
         if lib_dir else None),
        (None, "Microfluidic channel", renders_dir / "f3a_microfluidic_chip.png" if renders_dir else None),
    ]
    for col_i, (badge, title, pth) in enumerate(top_specs):
        ax = fig.add_subplot(top_outer[0, col_i])
        img = load_dark_studio_rgba(pth, target_aspect=1.24, pad_frac=0.05)
        if img is not None:
            ax.imshow(img)
        else:
            ax.set_facecolor(CARD_BG)
            ax.text(0.5, 0.5, title, ha="center", va="center", color=MUTED, fontsize=10)
        style_card_axes(ax, title, badge=badge)

    bot_outer = gridspec.GridSpec(1, 1, left=0.25, right=0.96, top=0.47, bottom=0.12)
    ax_b = fig.add_subplot(bot_outer[0, 0])
    ax_b.set_facecolor(CARD_BG)
    rows = [
        ("USP III cylinder (5–25 dpm)", 0.004, 0.011, 0.030, False, "benchtop"),
        ("Dialysis bag / USP I basket", 0.05, 0.30, 0.50, False, "benchtop"),
        ("Standard shaker / stir bar", 0.10, 0.25, 0.60, False, "benchtop"),
        ("Optimized orbital (170–210 rpm)", 3.8, 10.0, 14.3, False, "benchtop"),
        ("Microfluidic channel", 1.0, 10.0, 100.0, False, "benchtop"),
        ("Systemic veins", 1.0, 2.5, 6.0, False, "venous"),
        ("Laminar arteries", 10.0, 26.5, 70.0, False, "arterial"),
        ("Resistance arterioles", 20.0, 55.0, 100.0, False, "arteriolar"),
        ("Focal severe stenosis", 100.0, 316.0, 1000.0, True, "stenosis"),
    ]
    ax_b.set_xscale("log")
    ax_b.set_xlim(0.002, 20000.0)
    ax_b.set_ylim(-0.75, len(rows) - 0.05)
    ax_b.xaxis.grid(True, which="major", color=GRID, linewidth=0.8)
    ax_b.set_axisbelow(True)
    ax_b.axvspan(0.5, 70.0, color="#334155", alpha=0.26, zorder=1)
    ax_b.axhline(4.5, color="#475569", linewidth=1.0, linestyle="--")

    halo = [pe.withStroke(linewidth=2.5, foreground=CARD_BG)]
    for y, (lbl, lo, mid, hi, op, key) in enumerate(rows):
        col = PAL[key]
        ax_b.plot([lo, hi], [y, y], color=col, linewidth=3.0, solid_capstyle="round", zorder=3)
        ax_b.plot([lo, hi], [y, y], linestyle="None", marker="|", markersize=6.0,
                  markeredgewidth=1.4, color=col, zorder=4)
        ax_b.plot([mid], [y], linestyle="None", marker=MARKERS[key], markersize=6.2,
                  markerfacecolor=col, markeredgecolor=BG, markeredgewidth=0.8, zorder=5)
        if op:
            ax_b.annotate("", xy=(1750.0, y), xytext=(hi, y),
                          arrowprops=dict(arrowstyle="-|>", color=col, lw=1.8, shrinkA=0, shrinkB=0))
            tx = 2150.0
        else:
            tx = hi * 1.32
        ax_b.text(tx, y, fmt_interval(lo, hi, op), va="center", ha="left",
                  fontsize=8.6, fontweight="semibold", color=col, path_effects=halo, zorder=6)

    ax_b.text(0.0026, 8.05, "In vivo circulation", ha="left", va="center",
              fontsize=9.0, fontweight="bold", color=TEXT, path_effects=halo)
    ax_b.text(0.0026, 3.65, "Benchtop assays", ha="left", va="center",
              fontsize=9.0, fontweight="bold", color=MUTED, path_effects=halo)
    ax_b.text(6.0, 0.05, "Shear gap (2–3 decades)", ha="center", va="center",
              fontsize=8.6, color="#CBD5E1", path_effects=halo)

    ax_b.set_yticks(range(len(rows)))
    ax_b.set_yticklabels([r[0] for r in rows], fontsize=8.8, color=TEXT)
    ax_b.set_xticks([0.01, 0.1, 1.0, 10.0, 100.0, 1000.0])
    ax_b.set_xticklabels(["0.01", "0.1", "1", "10", "100", "1000"], fontsize=9.0, color=MUTED)
    ax_b.xaxis.set_minor_locator(mticker.NullLocator())
    ax_b.set_xlabel("Wall shear stress (dyne/cm²)", fontsize=10.0, color=TEXT, labelpad=6)
    ax_b.set_title("Benchtop release assays versus in vivo vascular shear regimes",
                   fontsize=10.0, fontweight="semibold", color=TEXT, pad=8)
    ax_b.text(-0.27, 1.05, "b", transform=ax_b.transAxes, fontsize=12.0, fontweight="bold", color=TEXT)

    handles = [Line2D([0], [0], color=PAL[k], marker=MARKERS[k], lw=2.6, markersize=6, label=nm)
               for nm, k in [("Benchtop assays", "benchtop"), ("Venous flow", "venous"),
                             ("Laminar arterial", "arterial"), ("Arteriolar high shear", "arteriolar"),
                             ("Severe stenosis (>1000)", "stenosis")]]
    fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False,
               fontsize=8.4, labelcolor=TEXT, bbox_to_anchor=(0.5, 0.015))
    return save_both(fig, "shear_gap")


# ---------------------------------------------------------------------------
# Figure 4: spectrum — Nanocarrier mechanobiology + S12 carrier trajectories
# ---------------------------------------------------------------------------
def build_spectrum_mechanobiology(data: dict, renders_dir: Path | None, lib_dir: Path | None) -> list[Path]:
    fig = plt.figure(figsize=(12.4, 9.0), facecolor=BG)
    fig.suptitle("Nanocarrier mechanobiology across physiological and stenotic shear",
                 fontsize=14.5, fontweight="bold", color=TEXT, y=0.96)
    fig.text(0.5, 0.915,
             "Bilayer shear rupture, dynamic protein corona remodeling, hepatic sinusoidal clearance, and three-architecture integrity trajectories",
             ha="center", fontsize=9.5, color=MUTED)

    top_outer = gridspec.GridSpec(1, 3, left=0.05, right=0.96, top=0.85, bottom=0.54,
                                  wspace=0.10, width_ratios=[1.22, 0.89, 0.89])
    top_specs = [
        ("a", "Lipid bilayer rupture", renders_dir / "f4a_bilayer_rupture.png" if renders_dir else None, 1.50),
        (None, "Protein corona",
         lib_dir / "Nanocarriers/Shear_Stress_Protein_Corona_LNP/Shear_Stress_Protein_Corona_LNP_preview.png"
         if lib_dir else None, 1.08),
        (None, "Hepatic sinusoid",
         lib_dir / "Biomechanics_PBPK/Hepatic_Liver_Sinusoid_LNP_Uptake/Hepatic_Liver_Sinusoid_LNP_Uptake_preview.png"
         if lib_dir else None, 1.08),
    ]
    for col_i, (badge, title, pth, asp) in enumerate(top_specs):
        ax = fig.add_subplot(top_outer[0, col_i])
        img = load_dark_studio_rgba(pth, target_aspect=asp, pad_frac=0.04)
        if img is not None:
            ax.imshow(img)
        else:
            ax.set_facecolor(CARD_BG)
            ax.text(0.5, 0.5, title, ha="center", va="center", color=MUTED, fontsize=10)
        style_card_axes(ax, title, badge=badge)

    bot_outer = gridspec.GridSpec(1, 1, left=0.09, right=0.96, top=0.46, bottom=0.14)
    ax_b = fig.add_subplot(bot_outer[0, 0])
    ax_b.set_facecolor(CARD_BG)
    ax_b.set_xlim(-0.35, 6.70)
    ax_b.set_ylim(0.0, 114.0)
    ax_b.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax_b.set_axisbelow(True)

    halo = [pe.withStroke(linewidth=2.5, foreground=CARD_BG)]
    ax_b.axvspan(3.62, 4.38, color=PAL["stenosis"], alpha=0.12, zorder=1)
    ax_b.axvspan(4.62, 5.38, color=PAL["sinusoid"], alpha=0.12, zorder=1)
    ax_b.plot([3.62, 4.38], [112.5, 112.5], color=PAL["stenosis"], lw=2.8, solid_capstyle="butt", zorder=3)
    ax_b.plot([4.62, 5.38], [112.5, 112.5], color=PAL["sinusoid"], lw=2.8, solid_capstyle="butt", zorder=3)
    ax_b.text(4.0, 108.0, "Stenotic peak\n(>1000 dyne/cm²)", ha="center", va="top",
              fontsize=8.5, color=PAL["stenosis"], path_effects=halo)
    ax_b.text(5.0, 108.0, "Target zone\n(0.1–0.6 dyne/cm²)", ha="center", va="top",
              fontsize=8.5, color=PAL["sinusoid"], path_effects=halo)

    key_map = {
        "rigid_liposome": ("Cholesterol-rigidified liposome", "Cholesterol-rigidified (72%)", 72.0),
        "soft_liposome": ("Soft liposome", "Soft liposome (12% left)", 7.5),
        "shear_activated": ("Shear-activated carrier", "Shear-activated (13% left)", 23.0),
    }
    pal_key = {"rigid_liposome": "rigid_liposome", "soft_liposome": "soft_liposome", "shear_activated": "shear_carrier"}
    handles = []
    for c in data["journey"]["carriers"]:
        cid = c["id"]
        pk = pal_key[cid]
        full_nm, short_nm, ly = key_map[cid]
        rem = 100.0
        ys = []
        for dlt in c["integrityDeltas"]:
            rem = max(0.0, rem + float(dlt))
            ys.append(rem)
        xs = list(range(len(ys)))
        col = PAL[pk]
        ax_b.plot(xs, ys, color=col, marker=MARKERS[pk], dashes=DASHES[pk],
                  linewidth=2.5, markersize=6.8, markerfacecolor=col,
                  markeredgecolor=BG, markeredgewidth=0.8, zorder=4)
        ax_b.text(5.18, ly, short_nm, va="center", ha="left",
                  fontsize=8.8, fontweight="semibold", color=col, path_effects=halo)
        handles.append(Line2D([0], [0], color=col, marker=MARKERS[pk], dashes=DASHES[pk],
                              lw=2.5, markersize=6, label=full_nm))

    ax_b.set_xticks([0, 1, 2, 3, 4, 5])
    ax_b.set_xticklabels([
        "Venous\ninjection\n(3)", "Pulmonary\ntree\n(20)", "Thoracic\naorta\n(40)",
        "Carotid\nbifurcation\n(15)", "Focal\nstenosis\n(>1000)", "Hepatic\nsinusoid\n(0.3)"
    ], fontsize=8.8, color=TEXT)
    ax_b.set_yticks([0, 25, 50, 75, 100])
    ax_b.set_yticklabels(["0", "25", "50", "75", "100"], fontsize=9.0, color=MUTED)
    ax_b.set_ylabel("Retained integrity (%)", fontsize=10.0, color=TEXT)
    ax_b.set_xlabel("Circulatory station (representative WSS in dyne/cm²)", fontsize=9.5, color=TEXT, labelpad=6)
    ax_b.set_title("Modelled carrier integrity across sequential circulatory shear stations",
                   fontsize=10.0, fontweight="semibold", color=TEXT, pad=8)
    ax_b.text(-0.06, 1.05, "b", transform=ax_b.transAxes, fontsize=12.0, fontweight="bold", color=TEXT)

    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False,
               fontsize=8.8, labelcolor=TEXT, bbox_to_anchor=(0.5, 0.015))
    return save_both(fig, "spectrum")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--renders-dir", type=Path, default=None,
                    help="Optional directory with transparent RGBA Blender renders (f1a..f4a).")
    ap.add_argument("--lib-dir", type=Path, default=None,
                    help="Optional 3D studio library root directory.")
    args = ap.parse_args()

    apply_dark_theme()
    data = load_data()
    cmap = build_cmap(data["colorscale"])
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    written += build_wss_map(data, cmap, args.renders_dir)
    written += build_scenarios(data, args.renders_dir, args.lib_dir)
    written += build_shear_gap(args.renders_dir, args.lib_dir)
    written += build_spectrum_mechanobiology(data, args.renders_dir, args.lib_dir)
    print(f"Wrote {len(written)} dark-theme publication files into {OUT_DIR}:")
    for p in written:
        print(f"  {p.name:20s} {p.stat().st_size:10,d} B")


if __name__ == "__main__":
    main()
