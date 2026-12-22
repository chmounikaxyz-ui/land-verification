"""
Generate the 3 crisp IEEE 300-DPI Figures for the 5-Class AP Land-Use & Plot-Risk Paper:
  1. doc/images/fig_v2_sample_tiles.png   : 5-class AP visual taxonomy (2 representative Esri tiles per class)
  2. doc/images/fig_v2_benchmark_bars.png : 5-Fold Spatial-Block CV Acc/Macro-F1 across all 4 tiers + Per-Class F1 grouped bar
  3. doc/images/fig_v2_confusion_loro.png : Normalized 5x5 OOF Confusion Matrix (Top Multimodal) + 6-Region Unseen-City LORO (3-Seed Mean+-SD)
"""

import os
import json
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.8,
    "ytick.labelsize": 8.8,
    "legend.fontsize": 8.0,
    "figure.dpi": 300,
})

INDEX_JSON = os.path.join("eval", "logs", "ap_v2_agreed_index.json")
STATS_JSON = os.path.join("eval", "logs", "v2_agreed_fusion_stats_latency.json")
FT_JSON = os.path.join("eval", "logs", "v2_agreed_finetuned_spatial_loro.json")
P1_STATS_JSON = os.path.join("eval", "logs", "v2_fusion_stats_latency.json")
P1_FT_JSON = os.path.join("eval", "logs", "v2_finetuned_spatial_loro.json")
OUT_DIR = os.path.join("doc", "images")


def make_taxonomy_fig(tiles):
    """2 representative Esri tiles per class across diverse AP regions."""
    classes = ("OPEN_AGR", "PLOTTED_LAYOUT", "SPARSE_BUILT", "DENSE_URBAN", "WATER_WETLAND")
    short_names = {
        "OPEN_AGR": "OPEN_AGR\n(Fields / Hills)",
        "PLOTTED_LAYOUT": "PLOTTED_LAYOUT\n(Grid Roads / Plots)",
        "SPARSE_BUILT": "SPARSE_BUILT\n(Mixed Clusters)",
        "DENSE_URBAN": "DENSE_URBAN\n(>=40% Roofs)",
        "WATER_WETLAND": "WATER_WETLAND\n(Lakes / Ponds / Rivers)",
    }
    preferred_tile_ids = {
        "PLOTTED_LAYOUT": ["AP_vijayawada_urban_0091", "AP_guntur_corridor_0109"],
        "WATER_WETLAND": ["AP_vizag_heldout_0211", "AP_rajahmundry_delta_0746"],
    }
    preferred_regions = {
        "OPEN_AGR": ["eluru_rural", "tirupati_rural_agr"],
        "PLOTTED_LAYOUT": ["amaravati_plotted", "tirupati_corridor"],
        "SPARSE_BUILT": ["guntur_corridor", "tirupati_corridor"],
        "DENSE_URBAN": ["vijayawada_urban", "kurnool_rayalaseema"],
        "WATER_WETLAND": ["kolleru_wetland", "rajahmundry_delta"],
    }
    by_id = {t["tile_id"]: t for t in tiles}
    picks = {}
    for c in classes:
        sel = [by_id[tid] for tid in preferred_tile_ids.get(c, []) if tid in by_id]
        if len(sel) < 2:
            for pref_reg in preferred_regions[c]:
                match = [t for t in tiles if t["label_v2"] == c and t["region"] == pref_reg]
                if match:
                    sel.append(match[len(match) // 2])
        if len(sel) < 2:
            sel = [t for t in tiles if t["label_v2"] == c][:2]
        picks[c] = sel[:2]

    fig, axes = plt.subplots(2, 5, figsize=(10.5, 4.65), constrained_layout=True)
    for col, c in enumerate(classes):
        for row in range(2):
            ax = axes[row, col]
            t = picks[c][row]
            im = Image.open(os.path.join("dataset", t["image_path"])).convert("RGB")
            ax.imshow(im)
            ax.set_xticks([])
            ax.set_yticks([])
            if row == 0:
                ax.set_title(short_names[c], fontweight="bold", fontsize=9.8, pad=5)
            reg_lbl = t["macro_region"].replace("Vja_Amaravati_Guntur", "Vja/Amr/Gnt").replace("Rajahmundry_Kakinada", "Rjy/Kak").replace("Eluru_Kolleru", "Elr/Kol")
            ax.set_xlabel(f"{reg_lbl} (n={sum(1 for x in tiles if x['label_v2']==c)})" if row == 1 else reg_lbl, fontsize=8.4, labelpad=3)

    out_path = os.path.join(OUT_DIR, "fig_v2_sample_tiles.png")
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved", out_path)


def make_benchmark_fig(stats, p1_stats):
    s = stats["summaries"]
    sp1 = p1_stats["summaries"]
    ordered = [
        ("ExG+Grad (6-feat)", "ExG+Grad (6-feat)", "#94a3b8"),
        ("ESA WorldCover 10m", "ESA WorldCover 10m", "#64748b"),
        ("WorldCover 10m + CopDEM 30m", "WorldCover + CopDEM", "#0ea5e9"),
        ("Frozen EffNet-B0 Probe", "Frozen EffNet-B0", "#f59e0b"),
        ("Frozen Swin-Tiny Probe", "Frozen Swin-Tiny", "#d97706"),
        ("YOLOv8n-cls (FT)", "YOLOv8n-cls (FT)", "#ef4444"),
        ("ResNet-18 (FT)", "ResNet-18 (FT)", "#ec4899"),
        ("DenseNet-121 (FT)", "DenseNet-121 (FT)", "#8b5cf6"),
        ("ConvNeXt-Tiny (FT)", "ConvNeXt-Tiny (FT)", "#10b981"),
        ("Swin-Tiny (FT)", "Swin-Tiny (FT)", "#059669"),
        ("EfficientNet-B0 (FT)", "EfficientNet-B0 (FT)", "#3b82f6"),
        ("Dual-Backbone (Swin+ConvNeXt)", "Dual (Swin+ConvNeXt)", "#334155"),
        ("Swin-T (FT) + WC + DEM", "Swin-T + WC + DEM", "#0f172a"),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.8, 4.45), gridspec_kw={"width_ratios": [1.22, 1.0]}, constrained_layout=True)

    # Panel (a): Agreed Macro-F1 ± 95% CI with Pass-1 Macro-F1 diamond markers
    labels = [x[1] for x in ordered]
    mf1 = [s[x[0]]["macro_f1"] for x in ordered]
    p1_mf1 = [sp1[x[0]]["macro_f1"] for x in ordered]
    lo = [s[x[0]]["macro_f1"] - s[x[0]]["macro_f1_ci95"][0] for x in ordered]
    hi = [s[x[0]]["macro_f1_ci95"][1] - s[x[0]]["macro_f1"] for x in ordered]
    cols = [x[2] for x in ordered]

    y_pos = np.arange(len(ordered))
    bars = ax1.barh(y_pos, mf1, xerr=[lo, hi], color=cols, alpha=0.92, error_kw={"elinewidth": 1.1, "capsize": 2.4, "ecolor": "#1e293b"}, label="Agreed (n=1,128)")
    ax1.scatter(p1_mf1, y_pos, marker="D", s=26, color="#f8fafc", edgecolor="#0f172a", zorder=5, label="Pass-1 (n=1,126)")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(labels, fontsize=8.8)
    ax1.set_xlim(0, 96.5)
    ax1.set_ylim(-0.65, len(ordered) + 1.05)
    ax1.set_xlabel("5-Fold Spatial-CV Macro-F1 (%) ± 95% Bootstrap CI", fontsize=9.2)
    ax1.set_title("(a) Agreed (Bars) vs. Pass-1 (Diamonds) Macro-F1", fontweight="bold", fontsize=10.2)
    ax1.grid(axis="x", linestyle="--", alpha=0.4)
    ax1.legend(loc="upper center", ncol=2, framealpha=0.95, fontsize=8.0)
    for bar, val, hi_err, p1_v in zip(bars, mf1, hi, p1_mf1):
        x_txt = max(val + hi_err, p1_v) + 0.65
        ax1.text(x_txt, bar.get_y() + bar.get_height() / 2, f"{val + 1e-6:.1f}%", va="center", fontsize=7.8, fontweight="bold")

    # Panel (b): Per-Class F1 comparison on Agreed Ground Truth
    comp_models = [
        ("ExG+Grad (6-feat)", "ExG+Grad", "#94a3b8"),
        ("ESA WorldCover 10m", "WorldCover 10m", "#64748b"),
        ("WorldCover 10m + CopDEM 30m", "WC + CopDEM", "#0ea5e9"),
        ("EfficientNet-B0 (FT)", "EffNet-B0 (FT)", "#3b82f6"),
        ("Swin-T (FT) + WC + DEM", "Swin-T + WC + DEM", "#0f172a"),
    ]
    cls_keys = ["OPEN_AGR", "PLOTTED_LAYOUT", "SPARSE_BUILT", "DENSE_URBAN", "WATER_WETLAND"]
    cls_short = ["OPEN\nAGR", "PLOTTED\nLAYOUT", "SPARSE\nBUILT", "DENSE\nURBAN", "WATER\nWETLAND"]
    x = np.arange(len(cls_keys))
    w = 0.16
    for idx_m, (m_key, m_lbl, m_col) in enumerate(comp_models):
        vals = [s[m_key]["per_class_f1"][ck] for ck in cls_keys]
        ax2.bar(x + (idx_m - 2) * w, vals, width=w, label=m_lbl, color=m_col, alpha=0.92)
    ax2.set_xticks(x)
    ax2.set_xticklabels(cls_short, fontsize=8.6)
    ax2.set_ylim(0, 118.0)
    ax2.set_ylabel("Per-Class F1 (% on Agreed n = 1,128)", fontsize=9.2)
    ax2.set_title("(b) Per-Class F1 by Modality (Agreed)", fontweight="bold", fontsize=10.2)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(loc="upper center", ncol=2, framealpha=0.95, fontsize=7.8)

    out_path = os.path.join(OUT_DIR, "fig_v2_benchmark_bars.png")
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved", out_path)


def make_confusion_and_loro_fig(stats, ft):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.35), gridspec_kw={"width_ratios": [1.0, 1.08]}, constrained_layout=True)

    # Panel (a): Top Agreed model row-normalized confusion matrix
    top_name = "Swin-T (FT) + WC + DEM"
    cm = np.array(stats["summaries"][top_name]["cm"], dtype=np.float32)
    cm_norm = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1.0) * 100.0
    cls_short = ["OPEN", "PLOT", "SPARSE", "DENSE", "WATER"]

    im = ax1.imshow(cm_norm, cmap="Blues", vmin=0, vmax=100)
    ax1.set_xticks(np.arange(5))
    ax1.set_yticks(np.arange(5))
    ax1.set_xticklabels(cls_short, fontsize=8.8)
    ax1.set_yticklabels(cls_short, fontsize=8.8)
    ax1.set_xlabel("Predicted Class", fontsize=9.2)
    ax1.set_ylabel("Agreed True Class (n = 1,128)", fontsize=9.2)
    ax1.set_title("(a) Swin-T+WC+DEM Row-Norm CM (%)", fontweight="bold", fontsize=10.0)
    for i in range(5):
        for j in range(5):
            pct = cm_norm[i, j]
            cnt = int(cm[i, j])
            txt_col = "white" if pct > 52 else "#0f172a"
            ax1.text(j, i, f"{pct:.1f}%\n({cnt})", ha="center", va="center", color=txt_col, fontsize=8.2, fontweight="bold" if i == j else "normal")

    # Panel (b): 6-Region Unseen-City LORO Macro-F1 on Agreed Ground Truth
    loro = ft["loro_3seed"]
    regs = ["Vja_Amaravati_Guntur", "Eluru_Kolleru", "Rajahmundry_Kakinada", "Tirupati", "Kurnool", "Visakhapatnam"]
    reg_short = ["Vja/Amr\n/Gnt", "Eluru/\nKolleru", "Rjy/\nKakinada", "Tirupati", "Kurnool", "Vizag"]
    arches = [("convnext_tiny", "ConvNeXt-T (Reg. 69.6%)", "#10b981"),
              ("efficientnet_b0", "EffNet-B0 (Reg. 68.2%)", "#3b82f6"),
              ("swin_t", "Swin-Tiny (Reg. 69.2%)", "#059669")]
    x = np.arange(len(regs))
    w = 0.25
    for i_a, (ak, albl, acol) in enumerate(arches):
        if ak not in loro:
            continue
        means = [loro[ak]["by_region_f1"][r][0] for r in regs]
        sds = [loro[ak]["by_region_f1"][r][1] for r in regs]
        ax2.bar(x + (i_a - 1) * w, means, width=w, yerr=sds, capsize=2.5, label=albl, color=acol, alpha=0.92, error_kw={"elinewidth": 1.1})
    ax2.axhline(64.30, color="#64748b", linestyle="--", linewidth=1.3, label="WorldCover Mean (64.3%)")
    ax2.axhline(69.59, color="#047857", linestyle=":", linewidth=1.4, label="ConvNeXt-T Mean (69.6%)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(reg_short, fontsize=8.6)
    ax2.set_ylim(0, 108.0)
    ax2.set_ylabel("Held-Out Region Macro-F1 (%)", fontsize=9.2)
    ax2.set_title("(b) 6-Region Agreed LORO (3-Seed Mean ± SD)", fontweight="bold", fontsize=10.0)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(loc="upper center", ncol=2, framealpha=0.95, fontsize=7.2)

    out_path = os.path.join(OUT_DIR, "fig_v2_confusion_loro.png")
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved", out_path)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    tiles = json.load(open(INDEX_JSON, "r", encoding="utf-8"))["tiles"]
    stats = json.load(open(STATS_JSON, "r", encoding="utf-8"))
    ft = json.load(open(FT_JSON, "r", encoding="utf-8"))
    p1_stats = json.load(open(P1_STATS_JSON, "r", encoding="utf-8"))
    make_taxonomy_fig(tiles)
    make_benchmark_fig(stats, p1_stats)
    make_confusion_and_loro_fig(stats, ft)


if __name__ == "__main__":
    main()
