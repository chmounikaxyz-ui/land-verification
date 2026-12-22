"""
Reviewer Statistical & Sensitivity Audit on Pass-1 (n = 1,126) vs. Agreed (n = 1,128):
  1. Tile flow & Annotator-1 vs. Annotator-2 vs. Agreed exact agreement
  2. 2x2 Cross-Label Evaluation (Train P1/Agreed x Test P1/Agreed, shared n = 1,125)
     for BOTH Spatial-Block CV (all models) and 6-Region LORO (zero-param WC rule + Linear + Frozen Probes)
  3. Block-Clustered Bootstrap (2,000 resamples of 120 spatial blocks) + Block-level Wilcoxon tests
  4. Spatial Leakage Sensitivity: Buffered CV (1.5 km exclusion zone) & 5.0 km (0.045 deg) Blocks
  5. Pooled vs. Region-Mean LORO & Runtime Thread Spec
"""

import os
import csv
import json
import math
import time
import warnings
import numpy as np
warnings.filterwarnings("ignore", category=FutureWarning)

import torch
from scipy.stats import wilcoxon
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score, matthews_corrcoef

CLASSES = ("OPEN_AGR", "PLOTTED_LAYOUT", "SPARSE_BUILT", "DENSE_URBAN", "WATER_WETLAND")
WC_KEYS = ["wc_trees", "wc_shrub", "wc_grass", "wc_crop", "wc_built", "wc_bare", "wc_water", "wc_wetland", "wc_mangrove"]


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def worldcover_zero_param_predict(wc_mat):
    """Training-free deterministic threshold rule on raw ESA WorldCover 10m fractions."""
    # wc_keys: 0:trees, 1:shrub, 2:grass, 3:crop, 4:built, 5:bare, 6:water, 7:wetland, 8:mangrove
    preds = []
    for row in wc_mat:
        water_sum = row[6] + row[7] + row[8]
        built = row[4]
        bare = row[5]
        if water_sum >= 0.25:
            preds.append(4)  # WATER_WETLAND
        elif built >= 0.40:
            preds.append(3)  # DENSE_URBAN
        elif built >= 0.05:
            preds.append(2)  # SPARSE_BUILT
        elif bare >= 0.05 and (row[3] + row[2] + row[1] + row[0]) > 0.20:
            preds.append(1)  # PLOTTED_LAYOUT proxy (bare cuts in veg)
        else:
            preds.append(0)  # OPEN_AGR
    return np.array(preds, dtype=np.int64)


def run_loro_linear_2x2(X, y_tr_labels, y_te_labels, regs, norm_l2=False, fixed_c=1.0):
    if norm_l2:
        X = X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-8)
    reg_arr = np.array(regs)
    oof_pred = np.zeros_like(y_te_labels)
    for rg in sorted(set(regs)):
        te = reg_arr == rg
        tr = ~te
        sc = StandardScaler()
        clf = LogisticRegression(C=fixed_c, class_weight="balanced", max_iter=1500, random_state=42)
        clf.fit(sc.fit_transform(X[tr]), y_tr_labels[tr])
        oof_pred[te] = clf.predict(sc.transform(X[te]))
    return (
        round(float(accuracy_score(y_te_labels, oof_pred)) * 100, 2),
        round(float(f1_score(y_te_labels, oof_pred, average="macro", zero_division=0)) * 100, 2),
    )


def fast_mf1(yt, yp):
    f1s = 0.0
    for c in range(5):
        tp = float(np.sum((yt == c) & (yp == c)))
        fp = float(np.sum((yt != c) & (yp == c)))
        fn = float(np.sum((yt == c) & (yp != c)))
        d = 2.0 * tp + fp + fn
        if d > 0:
            f1s += 2.0 * tp / d
    return (f1s / 5.0) * 100.0


def block_bootstrap_and_wilcoxon(y, p_a, p_b, blocks, n_boot=10000, seed=42):
    uniq_blocks = sorted(set(blocks))
    blk_arr = np.array(blocks)
    blk_idx = [np.where(blk_arr == b)[0] for b in uniq_blocks]
    nb = len(blk_idx)

    # Block-level accuracy differential for secondary Wilcoxon check
    blk_diffs = []
    for idx in blk_idx:
        blk_diffs.append(float(np.mean(y[idx] == p_a[idx]) - np.mean(y[idx] == p_b[idx])))
    nz = [d for d in blk_diffs if abs(d) > 1e-12]
    p_wil = float(wilcoxon(nz).pvalue) if len(nz) >= 5 else 1.0

    rng = np.random.default_rng(seed)
    deltas = []
    for _ in range(n_boot):
        chosen = rng.integers(0, nb, size=nb)
        sel = np.concatenate([blk_idx[i] for i in chosen])
        deltas.append(fast_mf1(y[sel], p_a[sel]) - fast_mf1(y[sel], p_b[sel]))
    d_arr = np.array(deltas, dtype=np.float64)
    pt_delta = round(fast_mf1(y, p_a) - fast_mf1(y, p_b), 2)
    le0 = int(np.sum(d_arr <= 0.0))
    ge0 = int(np.sum(d_arr >= 0.0))
    p_boot = min(1.0, 2.0 * (min(le0, ge0) + 1) / (n_boot + 1))
    return {
        "point_delta_mf1": pt_delta,
        "boot_mean_delta_mf1": round(float(np.mean(d_arr)), 2),
        "block_ci95": [round(float(np.percentile(d_arr, 2.5)), 2), round(float(np.percentile(d_arr, 97.5)), 2)],
        "block_mf1_p_boot": float(p_boot),
        "le0_count": le0,
        "ge0_count": ge0,
        "n_boot": n_boot,
        "block_wilcoxon_p": p_wil,
        "n_blocks": nb,
        "n_nonzero_blocks": len(nz),
    }


def fast_4cls_mf1(yt, yp):
    f1s = 0.0
    for c in (0, 2, 3, 4):  # exclude PLOTTED_LAYOUT (1)
        tp = float(np.sum((yt == c) & (yp == c)))
        fp = float(np.sum((yt != c) & (yp == c)))
        fn = float(np.sum((yt == c) & (yp != c)))
        d = 2.0 * tp + fp + fn
        if d > 0:
            f1s += 2.0 * tp / d
    return (f1s / 4.0) * 100.0


def add_holm_adjusted(items, raw_key, out_key):
    sorted_items = sorted(items, key=lambda x: x[1][raw_key])
    prev = 0.0
    for r, (_, st) in enumerate(sorted_items):
        adj = min(1.0, max(prev, st[raw_key] * (len(sorted_items) - r)))
        prev = adj
        st[out_key] = adj


def eval_buffered_and_5km_cv(tiles, X, y, lats, lngs, dist_mat, norm_l2=False, mode="linear"):
    if norm_l2:
        X = X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-8)

    # A. Standard 2km folds + 1.5 km buffered exclusion (drop train tiles within 1500m of any test tile)
    folds_2km = np.array([int(t["spatial_fold"]) for t in tiles], dtype=np.int64)
    oof_buf = np.zeros_like(y)
    dropped_counts = []
    for test_f in range(5):
        te_mask = folds_2km == test_f
        te_idx = np.where(te_mask)[0]
        # Minimum distance from each non-test tile to any tile in test fold
        min_d_to_te = dist_mat[:, te_idx].min(axis=1)
        tr_buf = (~te_mask) & (min_d_to_te >= 1500.0)
        dropped_counts.append(int(np.sum((~te_mask) & (min_d_to_te < 1500.0))))
        if mode == "hgbt":
            clf = HistGradientBoostingClassifier(max_depth=3, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
            clf.fit(X[tr_buf], y[tr_buf])
            oof_buf[te_mask] = clf.predict(X[te_mask])
        else:
            sc = StandardScaler()
            clf = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1500, random_state=42)
            clf.fit(sc.fit_transform(X[tr_buf]), y[tr_buf])
            oof_buf[te_mask] = clf.predict(sc.transform(X[te_mask]))

    # A2. Size-matched random-drop control across 5 seeds (42..46)
    sub_accs, sub_mf1s = [], []
    for sub_seed in range(42, 47):
        rng_sub = np.random.default_rng(sub_seed)
        oof_sub = np.zeros_like(y)
        for test_f, n_drop in enumerate(dropped_counts):
            te_mask = folds_2km == test_f
            tr_idx = np.where(~te_mask)[0]
            keep_n = max(10, len(tr_idx) - n_drop)
            tr_keep = rng_sub.choice(tr_idx, size=keep_n, replace=False)
            if mode == "hgbt":
                clf = HistGradientBoostingClassifier(max_depth=3, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
                clf.fit(X[tr_keep], y[tr_keep])
                oof_sub[te_mask] = clf.predict(X[te_mask])
            else:
                sc = StandardScaler()
                clf = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1500, random_state=42)
                clf.fit(sc.fit_transform(X[tr_keep]), y[tr_keep])
                oof_sub[te_mask] = clf.predict(sc.transform(X[te_mask]))
        sub_accs.append(float(accuracy_score(y, oof_sub)) * 100.0)
        sub_mf1s.append(float(f1_score(y, oof_sub, average="macro", zero_division=0)) * 100.0)

    # B. Coarser ~5.0 km (0.045 deg) StratifiedGroupKFold
    groups_5km = [f"B5_{int(math.floor(la/0.045))}_{int(math.floor(lo/0.045))}" for la, lo in zip(lats, lngs)]
    sgkf5 = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    oof_5km = np.zeros_like(y)
    for _, te_idx in sgkf5.split(X, y, groups_5km):
        te_mask = np.zeros(len(y), dtype=bool)
        te_mask[te_idx] = True
        tr_mask = ~te_mask
        if mode == "hgbt":
            clf = HistGradientBoostingClassifier(max_depth=3, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
            clf.fit(X[tr_mask], y[tr_mask])
            oof_5km[te_mask] = clf.predict(X[te_mask])
        else:
            sc = StandardScaler()
            clf = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1500, random_state=42)
            clf.fit(sc.fit_transform(X[tr_mask]), y[tr_mask])
            oof_5km[te_mask] = clf.predict(sc.transform(X[te_mask]))

    return {
        "buffered_1500m_acc": round(float(accuracy_score(y, oof_buf)) * 100, 2),
        "buffered_1500m_mf1": round(float(f1_score(y, oof_buf, average="macro", zero_division=0)) * 100, 2),
        "subsample_matched_acc_mean": round(float(np.mean(sub_accs)), 2),
        "subsample_matched_mf1_mean": round(float(np.mean(sub_mf1s)), 2),
        "subsample_matched_mf1_sd": round(float(np.std(sub_mf1s, ddof=1)), 2),
        "avg_train_dropped": round(float(np.mean(dropped_counts)), 1),
        "blocks_5km_acc": round(float(accuracy_score(y, oof_5km)) * 100, 2),
        "blocks_5km_mf1": round(float(f1_score(y, oof_5km, average="macro", zero_division=0)) * 100, 2),
        "n_5km_blocks": len(set(groups_5km)),
    }


def main():
    rows = list(csv.DictReader(open(os.path.join("dataset", "manifest.csv"), encoding="utf-8")))
    row_by_id = {r["tile_id"]: r for r in rows}

    # 1. Exact tile flow & annotator asymmetry
    total = len(rows)
    a1_val = sum(1 for r in rows if r["label_a1"] in CLASSES)
    a2_val = sum(1 for r in rows if r["label_a2"] in CLASSES)
    dual_val = sum(1 for r in rows if r["label_a1"] in CLASSES and r["label_a2"] in CLASSES)
    ag_val = sum(1 for r in rows if r["label_v2"] in CLASSES)
    ag_vs_a1 = sum(1 for r in rows if r["label_v2"] == r["label_a1"])
    ag_vs_a2 = sum(1 for r in rows if r["label_v2"] == r["label_a2"])
    ag_vs_a1_val = sum(1 for r in rows if r["label_v2"] in CLASSES and r["label_a1"] in CLASSES and r["label_v2"] == r["label_a1"])
    ag_vs_a2_val = sum(1 for r in rows if r["label_v2"] in CLASSES and r["label_a2"] in CLASSES and r["label_v2"] == r["label_a2"])
    print(f"=== 1. TILE ACCOUNTING & ASYMMETRY (n={total}) ===")
    print(f"A1 valid={a1_val} (skip={total-a1_val}) | A2 valid={a2_val} (skip={total-a2_val}) | Dual-valid={dual_val} | Agreed valid={ag_val} (skip={total-ag_val})")
    print(f"Agreed==A1 (all 1132): {ag_vs_a1}/{total} ({ag_vs_a1/total*100:.2f}%) | Agreed==A2 (all 1132): {ag_vs_a2}/{total} ({ag_vs_a2/total*100:.2f}%)")
    print(f"Agreed==A1 (agreed valid 1128): {ag_vs_a1_val}/{ag_val} ({ag_vs_a1_val/ag_val*100:.2f}%) | Agreed==A2 (1128): {ag_vs_a2_val}/{ag_val} ({ag_vs_a2_val/ag_val*100:.2f}%)")

    print(f"\n=== 1B. EXTERNAL AUDIT EXACT DENOMINATORS & PER-REGION COUNTS ===")
    ext_rows = list(csv.DictReader(open(os.path.join("dataset", "external_audit_250.csv"), encoding="utf-8")))
    ext_vs_ag = sum(1 for r in ext_rows if r["label_external"] == row_by_id[r["tile_id"]]["label_v2"])
    ext_p1_val = [r for r in ext_rows if row_by_id[r["tile_id"]]["label_a1"] in CLASSES]
    ext_vs_p1 = sum(1 for r in ext_p1_val if r["label_external"] == row_by_id[r["tile_id"]]["label_a1"])
    ext_p2_val = [r for r in ext_rows if row_by_id[r["tile_id"]]["label_a2"] in CLASSES]
    ext_vs_p2 = sum(1 for r in ext_p2_val if r["label_external"] == row_by_id[r["tile_id"]]["label_a2"])
    print(f"Ext==Agreed: {ext_vs_ag}/{len(ext_rows)} ({ext_vs_ag/len(ext_rows)*100:.2f}%) | Ext==Pass1: {ext_vs_p1}/{len(ext_p1_val)} ({ext_vs_p1/len(ext_p1_val)*100:.2f}%) | Ext==Pass2: {ext_vs_p2}/{len(ext_p2_val)} ({ext_vs_p2/len(ext_p2_val)*100:.2f}%)")

    from dataset.build_spatial_cv_and_geolayers import MACRO_MAP
    reg_cls = {}
    for rg in sorted(set(MACRO_MAP.values())):
        sub = [r for r in rows if MACRO_MAP[r["region"]] == rg]
        reg_cls[rg] = {
            "total": len(sub),
            "P1": {c: sum(1 for r in sub if r["label_a1"] == c) for c in CLASSES + ("SKIPPED",)},
            "P2": {c: sum(1 for r in sub if r["label_a2"] == c) for c in CLASSES + ("SKIPPED",)},
            "Ag": {c: sum(1 for r in sub if r["label_v2"] == c) for c in CLASSES + ("SKIPPED",)},
        }
        print(f"  Region {rg:22s} (n={len(sub):3d}) | WATER P1/P2/Ag={reg_cls[rg]['P1']['WATER_WETLAND']:2d}/{reg_cls[rg]['P2']['WATER_WETLAND']:2d}/{reg_cls[rg]['Ag']['WATER_WETLAND']:2d} | PLOT P1/P2/Ag={reg_cls[rg]['P1']['PLOTTED_LAYOUT']:3d}/{reg_cls[rg]['P2']['PLOTTED_LAYOUT']:3d}/{reg_cls[rg]['Ag']['PLOTTED_LAYOUT']:3d}")

    # 2. Shared n = 1,125 tiles 2x2 Spatial-CV & LORO cross-evaluation (+ Pass-2 evaluation)
    p1_idx = json.load(open(os.path.join("eval", "logs", "ap_v2_benchmark_index.json"), encoding="utf-8"))
    ag_idx = json.load(open(os.path.join("eval", "logs", "ap_v2_agreed_index.json"), encoding="utf-8"))
    p1_ft = json.load(open(os.path.join("eval", "logs", "v2_finetuned_spatial_loro.json"), encoding="utf-8"))
    ag_ft = json.load(open(os.path.join("eval", "logs", "v2_agreed_finetuned_spatial_loro.json"), encoding="utf-8"))
    ag_emb = np.load(os.path.join("eval", "logs", "v2_agreed_frozen_emb_cache.npz"))

    p1_pos = {t["tile_id"]: i for i, t in enumerate(p1_idx["tiles"])}
    ag_pos = {t["tile_id"]: i for i, t in enumerate(ag_idx["tiles"])}
    shared_ids = [t["tile_id"] for t in ag_idx["tiles"] if t["tile_id"] in p1_pos]
    idx_in_p1 = [p1_pos[tid] for tid in shared_ids]
    idx_in_ag = [ag_pos[tid] for tid in shared_ids]
    y_p1_shared = np.array([CLASSES.index(row_by_id[tid]["label_a1"]) for tid in shared_ids], dtype=np.int64)
    y_ag_shared = np.array([CLASSES.index(row_by_id[tid]["label_v2"]) for tid in shared_ids], dtype=np.int64)

    print(f"\n=== 2A. SPATIAL-CV 2x2 CROSS-EVALUATION + 120-BLOCK DIRECT TESTS (shared n={len(shared_ids)} tiles, n_boot=10000; MF1 %) ===")
    print(f"{'Architecture':16s} | {'P1->P1':>6s} | {'P1->Ag':>6s} | {'Ag->P2':>6s} | {'Ag->Ag':>6s} | {'SameRule (Ag-P1) [CI], p_h':>30s} | {'TrainAlign (Ag-P1Tr) [CI], p_h':>32s}")
    print("-" * 134)
    blk_s = np.array([ag_idx["tiles"][i]["spatial_block"] for i in idx_in_ag])
    blk_idx_s = [np.where(blk_s == b)[0] for b in sorted(set(blk_s))]
    rng_s = np.random.default_rng(42)
    sels_s = [np.concatenate([blk_idx_s[i] for i in rng_s.integers(0, len(blk_idx_s), size=len(blk_idx_s))]) for _ in range(10000)]

    dual_val_mask = np.array([row_by_id[tid]["label_a2"] in CLASSES for tid in shared_ids])
    y_p2_dv = np.array([CLASSES.index(row_by_id[tid]["label_a2"]) for tid in np.array(shared_ids)[dual_val_mask]], dtype=np.int64)

    cv_2x2 = {}
    for ak in ("efficientnet_b0", "convnext_tiny", "swin_t", "densenet121", "resnet18", "yolov8n_cls"):
        pr_p1 = np.array(p1_ft["oof_probs"][ak])[idx_in_p1].argmax(axis=1)
        pr_ag = np.array(ag_ft["oof_probs"][ak])[idx_in_ag].argmax(axis=1)
        m11 = round(float(f1_score(y_p1_shared, pr_p1, average="macro")) * 100, 2)
        m12 = round(float(f1_score(y_ag_shared, pr_p1, average="macro")) * 100, 2)
        m21 = round(float(f1_score(y_p1_shared, pr_ag, average="macro")) * 100, 2)
        m22 = round(float(f1_score(y_ag_shared, pr_ag, average="macro")) * 100, 2)
        m2p2 = round(float(f1_score(y_p2_dv, pr_ag[dual_val_mask], average="macro")) * 100, 2)

        d_same = np.array([fast_mf1(y_ag_shared[s], pr_ag[s]) - fast_mf1(y_p1_shared[s], pr_p1[s]) for s in sels_s])
        p_same = min(1.0, 2.0 * (min(int(np.sum(d_same <= 0)), int(np.sum(d_same >= 0))) + 1) / (len(sels_s) + 1))
        ci_same = [round(float(np.percentile(d_same, 2.5)), 2), round(float(np.percentile(d_same, 97.5)), 2)]

        d_trn = np.array([fast_mf1(y_ag_shared[s], pr_ag[s]) - fast_mf1(y_ag_shared[s], pr_p1[s]) for s in sels_s])
        p_trn = min(1.0, 2.0 * (min(int(np.sum(d_trn <= 0)), int(np.sum(d_trn >= 0))) + 1) / (len(sels_s) + 1))
        ci_trn = [round(float(np.percentile(d_trn, 2.5)), 2), round(float(np.percentile(d_trn, 97.5)), 2)]

        cv_2x2[ak] = {
            "trP1_teP1": m11, "trP1_teAg": m12, "trAg_teP1": m21, "trAg_teP2": m2p2, "trAg_teAg": m22,
            "same_rule_diff": round(m22 - m11, 2), "same_rule_ci95": ci_same, "same_rule_p_raw": float(p_same),
            "train_align_diff": round(m22 - m12, 2), "train_align_ci95": ci_trn, "train_align_p_raw": float(p_trn),
        }
    add_holm_adjusted(list(cv_2x2.items()), "same_rule_p_raw", "same_rule_p_holm")
    add_holm_adjusted(list(cv_2x2.items()), "train_align_p_raw", "train_align_p_holm")
    for ak, d in cv_2x2.items():
        print(f"{ak:16s} | {d['trP1_teP1']:6.2f} | {d['trP1_teAg']:6.2f} | {d['trAg_teP2']:6.2f} | {d['trAg_teAg']:6.2f} | {d['same_rule_diff']:+5.2f} [{d['same_rule_ci95'][0]:+5.2f},{d['same_rule_ci95'][1]:+5.2f}] pH={d['same_rule_p_holm']:.4f} | {d['train_align_diff']:+5.2f} [{d['train_align_ci95'][0]:+5.2f},{d['train_align_ci95'][1]:+5.2f}] pH={d['train_align_p_holm']:.4f}")

    # 2B. LORO 2x2 across Zero-Param WC Rule, Linear WC, Frozen Probes, ExG+Grad (shared n = 1,125)
    regs_shared = [ag_idx["tiles"][i]["macro_region"] for i in idx_in_ag]
    wc_shared = ag_emb["wc"][idx_in_ag]
    dem_shared = ag_emb["dem"][idx_in_ag]
    wc_dem_shared = np.hstack([wc_shared, dem_shared])

    zp_wc_pred = worldcover_zero_param_predict(wc_shared)
    zp_p1 = round(float(f1_score(y_p1_shared, zp_wc_pred, average="macro")) * 100, 2)
    zp_ag = round(float(f1_score(y_ag_shared, zp_wc_pred, average="macro")) * 100, 2)

    print(f"\n=== 2B. 6-REGION LORO 2x2 (shared n={len(shared_ids)}; MF1 %) ===")
    print(f"Zero-Param WC Rule : TeP1={zp_p1:.2f} | TeAg={zp_ag:.2f} (pure eval-set shift = {zp_ag-zp_p1:+.2f})")
    loro_2x2 = {"ZeroParam_WC_Rule": {"teP1": zp_p1, "teAg": zp_ag}}
    loro_feats = [
        ("ExG+Grad (Linear)", ag_emb["exg6"][idx_in_ag], False),
        ("ESA WorldCover (Linear)", wc_shared, False),
        ("WorldCover+CopDEM (Linear)", wc_dem_shared, False),
        ("Frozen ResNet-18 Probe", ag_emb["r18"][idx_in_ag], True),
        ("Frozen EffNet-B0 Probe", ag_emb["eff"][idx_in_ag], True),
        ("Frozen ConvNeXt-T Probe", ag_emb["convnext"][idx_in_ag], True),
        ("Frozen Swin-Tiny Probe", ag_emb["swin"][idx_in_ag], True),
    ]
    for nm, Xm, nl2 in loro_feats:
        _, m11 = run_loro_linear_2x2(Xm, y_p1_shared, y_p1_shared, regs_shared, norm_l2=nl2)
        _, m12 = run_loro_linear_2x2(Xm, y_p1_shared, y_ag_shared, regs_shared, norm_l2=nl2)
        _, m21 = run_loro_linear_2x2(Xm, y_ag_shared, y_p1_shared, regs_shared, norm_l2=nl2)
        _, m22 = run_loro_linear_2x2(Xm, y_ag_shared, y_ag_shared, regs_shared, norm_l2=nl2)
        loro_2x2[nm] = {"trP1_teP1": m11, "trP1_teAg": m12, "trAg_teP1": m21, "trAg_teAg": m22}
        print(f"{nm:28s}: P1->P1={m11:5.2f} | P1->Ag={m12:5.2f} | Ag->P1={m21:5.2f} | Ag->Ag={m22:5.2f} | Train-noise gain (Ag->Ag - P1->Ag)={m22-m12:+.2f}")

    # Add Pass-2->Pass-2 & Pass-2->Agreed on shared n=1,123 dual-valid Agreed tiles to separate convention shift vs adjudication cleanliness
    dv_mask_s = np.array([row_by_id[tid]["label_a2"] in CLASSES for tid in shared_ids])
    idx_ag_dv = np.array(idx_in_ag)[dv_mask_s]
    y_p1_dv = y_p1_shared[dv_mask_s]
    y_ag_dv = y_ag_shared[dv_mask_s]
    regs_dv = np.array(regs_shared)[dv_mask_s]
    folds_dv = np.array([int(ag_idx["tiles"][i]["spatial_fold"]) for i in idx_ag_dv])
    print(f"\n=== 2C. 3-WAY P1 / P2 / AGREED ISOLATION (shared dual-valid n={len(idx_ag_dv)}; Frozen Swin-T & WC Linear) ===")
    three_way = {}
    for nm, Xraw, nl2 in [
        ("ESA WorldCover (Linear)", ag_emb["wc"][idx_ag_dv], False),
        ("Frozen Swin-Tiny Probe", ag_emb["swin"][idx_ag_dv], True),
    ]:
        X_u = Xraw / (np.linalg.norm(Xraw, axis=1, keepdims=True) + 1e-8) if nl2 else Xraw
        # Spatial CV 5-fold (C=1.0)
        def eval_scv(yt_tr, yt_te):
            pr = np.zeros_like(yt_te)
            for f in range(5):
                sc = StandardScaler(); m = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1500, random_state=42)
                m.fit(sc.fit_transform(X_u[folds_dv != f]), yt_tr[folds_dv != f]); pr[folds_dv == f] = m.predict(sc.transform(X_u[folds_dv == f]))
            return round(float(f1_score(yt_te, pr, average="macro")) * 100, 2)
        p1_p1, p1_ag = eval_scv(y_p1_dv, y_p1_dv), eval_scv(y_p1_dv, y_ag_dv)
        p2_p2, p2_ag = eval_scv(y_p2_dv, y_p2_dv), eval_scv(y_p2_dv, y_ag_dv)
        ag_p2, ag_ag = eval_scv(y_ag_dv, y_p2_dv), eval_scv(y_ag_dv, y_ag_dv)
        _, lp1_ag = run_loro_linear_2x2(Xraw, y_p1_dv, y_ag_dv, regs_dv, norm_l2=nl2)
        _, lp2_p2 = run_loro_linear_2x2(Xraw, y_p2_dv, y_p2_dv, regs_dv, norm_l2=nl2)
        _, lp2_ag = run_loro_linear_2x2(Xraw, y_p2_dv, y_ag_dv, regs_dv, norm_l2=nl2)
        _, lag_ag = run_loro_linear_2x2(Xraw, y_ag_dv, y_ag_dv, regs_dv, norm_l2=nl2)
        three_way[nm] = {
            "scv_P1_P1": p1_p1, "scv_P1_Ag": p1_ag, "scv_P2_P2": p2_p2, "scv_P2_Ag": p2_ag, "scv_Ag_P2": ag_p2, "scv_Ag_Ag": ag_ag,
            "loro_P1_Ag": lp1_ag, "loro_P2_P2": lp2_p2, "loro_P2_Ag": lp2_ag, "loro_Ag_Ag": lag_ag,
        }
        print(f"  {nm:26s} | SCV: P1->P1={p1_p1:.2f} P1->Ag={p1_ag:.2f} P2->P2={p2_p2:.2f} P2->Ag={p2_ag:.2f} Ag->P2={ag_p2:.2f} Ag->Ag={ag_ag:.2f} | LORO: P1->Ag={lp1_ag:.2f} P2->P2={lp2_p2:.2f} P2->Ag={lp2_ag:.2f} Ag->Ag={lag_ag:.2f}")

    # 3. Block-Clustered Bootstrap (n_boot=10,000) & Block Wilcoxon over 120 Spatial Blocks (Agreed n=1,128)
    from eval.eval_v2_fusion_and_stats import reconstruct_linear_preds, eval_nested_fusion
    ag_tiles = ag_idx["tiles"]
    y_ag = ag_emb["y"]
    folds_ag = ag_emb["folds"]
    blocks_ag = [t["spatial_block"] for t in ag_tiles]

    swin_p = np.array(ag_ft["oof_probs"]["swin_t"]).argmax(axis=1)
    eff_p = np.array(ag_ft["oof_probs"]["efficientnet_b0"]).argmax(axis=1)
    r18_p = np.array(ag_ft["oof_probs"]["resnet18"]).argmax(axis=1)
    cnx_p = np.array(ag_ft["oof_probs"]["convnext_tiny"]).argmax(axis=1)
    yolo_p = np.array(ag_ft["oof_probs"]["yolov8n_cls"]).argmax(axis=1)
    dual_p = (0.5 * np.array(ag_ft["oof_probs"]["swin_t"]) + 0.5 * np.array(ag_ft["oof_probs"]["convnext_tiny"])).argmax(axis=1)

    eps = 1e-4
    swin_geo_p = eval_nested_fusion(
        np.hstack([np.log(np.clip(np.array(ag_ft["oof_probs"]["swin_t"]), eps, 1.0)), np.hstack([ag_emb["wc"], ag_emb["dem"]])]),
        y_ag, folds_ag
    ).argmax(axis=1)
    exg_p = reconstruct_linear_preds(ag_emb["exg6"], y_ag, folds_ag, normalize_l2=False).argmax(axis=1)
    wc_p = reconstruct_linear_preds(ag_emb["wc"], y_ag, folds_ag, normalize_l2=False).argmax(axis=1)
    fr_swin_p = reconstruct_linear_preds(ag_emb["swin"], y_ag, folds_ag, normalize_l2=True).argmax(axis=1)
    # Reconstruct WC+CopDEM (HGBT) exactly as in eval_v2_fusion_and_stats.py
    wc_dem_all = np.hstack([ag_emb["wc"], ag_emb["dem"]])
    wcdem_hgbt_p = np.zeros_like(y_ag)
    for test_f in range(5):
        val_f = (test_f + 1) % 5
        tr_m = (folds_ag != test_f) & (folds_ag != val_f)
        va_m = folds_ag == val_f
        te_m = folds_ag == test_f
        best_d, best_f1 = 3, -1.0
        for d in (2, 3, 4, 6):
            clf = HistGradientBoostingClassifier(max_depth=d, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
            clf.fit(wc_dem_all[tr_m], y_ag[tr_m])
            f1v = f1_score(y_ag[va_m], clf.predict(wc_dem_all[va_m]), average="macro", zero_division=0)
            if f1v > best_f1:
                best_f1, best_d = f1v, d
        clf_f = HistGradientBoostingClassifier(max_depth=best_d, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
        clf_f.fit(wc_dem_all[folds_ag != test_f], y_ag[folds_ag != test_f])
        wcdem_hgbt_p[te_m] = clf_f.predict(wc_dem_all[te_m])

    pairs = [
        ("Swin-T FT vs ExG+Grad", swin_p, exg_p),
        ("Swin-T FT vs WorldCover Linear", swin_p, wc_p),
        ("Swin-T FT vs WC+CopDEM (HGBT)", swin_p, wcdem_hgbt_p),
        ("Swin-T FT vs YOLOv8n-cls FT", swin_p, yolo_p),
        ("Swin-T FT vs Frozen Swin-T", swin_p, fr_swin_p),
        ("EffNet-B0 FT vs Swin-T FT", eff_p, swin_p),
        ("Dual (Swin+Cnx) vs Swin-T FT", dual_p, swin_p),
        ("Swin-T+WC+DEM vs Swin-T FT", swin_geo_p, swin_p),
        ("ResNet-18 FT vs WC+CopDEM (HGBT)", r18_p, wcdem_hgbt_p),
    ]
    print("\n=== 3. BLOCK-CLUSTERED BOOTSTRAP (120 blocks, n_boot=10000) & SAME-METRIC P-VALUES (Agreed n=1,128) ===")
    block_stats = {}
    for label, pa, pb in pairs:
        block_stats[label] = block_bootstrap_and_wilcoxon(y_ag, pa, pb, blocks_ag, n_boot=10000)
    add_holm_adjusted(list(block_stats.items()), "block_wilcoxon_p", "block_p_holm")
    add_holm_adjusted(list(block_stats.items()), "block_mf1_p_boot", "block_mf1_p_holm")
    for lbl in [p[0] for p in pairs]:
        st = block_stats[lbl]
        print(f"  {lbl:34s}: pt_dMF1={st['point_delta_mf1']:+5.2f} Block-CI={st['block_ci95']} | le0={st['le0_count']} ge0={st['ge0_count']} | p_boot={st['block_mf1_p_boot']:.5f} (p_holm={st['block_mf1_p_holm']:.5f}) | AccWil_pH={st['block_p_holm']:.3e}")

    # 3B. Temporal/10m Decomposition of Swin-T FT vs 2021 ESA WorldCover Linear (Agreed n=1,128)
    uniq_ag = sorted(set(blocks_ag))
    blk_ag_arr = np.array(blocks_ag)
    blk_ag_idx = [np.where(blk_ag_arr == b)[0] for b in uniq_ag]
    rng_wc = np.random.default_rng(42)
    sels_wc = [np.concatenate([blk_ag_idx[i] for i in rng_wc.integers(0, len(blk_ag_idx), size=len(blk_ag_idx))]) for _ in range(3000)]
    sw_nopl = fast_4cls_mf1(y_ag, swin_p)
    wc_nopl = fast_4cls_mf1(y_ag, wc_p)
    d4 = np.array([fast_4cls_mf1(y_ag[s], swin_p[s]) - fast_4cls_mf1(y_ag[s], wc_p[s]) for s in sels_wc])
    p_d4 = min(1.0, 2.0 * (min(int(np.sum(d4 <= 0)), int(np.sum(d4 >= 0))) + 1) / (len(sels_wc) + 1))
    sw_pl = round(float(f1_score(y_ag, swin_p, average=None, labels=[0,1,2,3,4])[1]) * 100, 2)
    wc_pl = round(float(f1_score(y_ag, wc_p, average=None, labels=[0,1,2,3,4])[1]) * 100, 2)
    total_5cls_gap = round(fast_mf1(y_ag, swin_p) - fast_mf1(y_ag, wc_p), 2)
    pl_contrib_share = round(((sw_pl - wc_pl) / 5.0) / total_5cls_gap * 100, 1)
    wc_decomp = {
        "full_5cls_delta_mf1": total_5cls_gap,
        "static_4cls_swin_mf1": round(sw_nopl, 2),
        "static_4cls_wc_mf1": round(wc_nopl, 2),
        "static_4cls_delta_mf1": round(sw_nopl - wc_nopl, 2),
        "static_4cls_ci95": [round(float(np.percentile(d4, 2.5)), 2), round(float(np.percentile(d4, 97.5)), 2)],
        "static_4cls_p_boot": round(float(p_d4), 4),
        "plotted_swin_f1": sw_pl,
        "plotted_wc_f1": wc_pl,
        "plotted_delta_f1": round(sw_pl - wc_pl, 2),
        "plotted_share_of_5cls_gap_pct": pl_contrib_share,
    }
    print(f"\n=== 3B. 2021-vs-2026 WORLDCOVER DECOMPOSITION ===")
    print(f"  Full 5-cls gap: {total_5cls_gap:+.2f} | PLOTTED_LAYOUT gap: {sw_pl:.2f}% vs {wc_pl:.2f}% ({sw_pl-wc_pl:+.2f} -> {pl_contrib_share:.1f}% of 5-cls gap)")
    print(f"  4-cls (OP/SP/DE/WA only) gap: {sw_nopl:.2f}% vs {wc_nopl:.2f}% ({sw_nopl-wc_nopl:+.2f}, CI95={wc_decomp['static_4cls_ci95']}, p_boot={p_d4:.4f})")

    # 4. Buffered 1.5km & 5.0km Block Spatial-CV Sensitivity on Agreed (n = 1,128)
    lats = [float(t["lat"]) for t in ag_tiles]
    lngs = [float(t["lng"]) for t in ag_tiles]
    n_ag = len(ag_tiles)
    dist_mat = np.zeros((n_ag, n_ag), dtype=np.float32)
    for i in range(n_ag):
        for j in range(i + 1, n_ag):
            d = haversine_m(lats[i], lngs[i], lats[j], lngs[j])
            dist_mat[i, j] = dist_mat[j, i] = d

    print("\n=== 4. SPATIAL BUFFER (1.5 km drop) & 5.0 km BLOCK SENSITIVITY (Agreed n=1,128) ===")
    sens_res = {}
    for nm, Xm, nl2, md in [
        ("ExG+Grad (Linear)", ag_emb["exg6"], False, "linear"),
        ("ESA WorldCover (Linear)", ag_emb["wc"], False, "linear"),
        ("WorldCover+CopDEM (HGBT)", np.hstack([ag_emb["wc"], ag_emb["dem"]]), False, "hgbt"),
        ("Frozen EffNet-B0 Probe", ag_emb["eff"], True, "linear"),
        ("Frozen ConvNeXt-T Probe", ag_emb["convnext"], True, "linear"),
        ("Frozen Swin-Tiny Probe", ag_emb["swin"], True, "linear"),
    ]:
        sr = eval_buffered_and_5km_cv(ag_tiles, Xm, y_ag, lats, lngs, dist_mat, norm_l2=nl2, mode=md)
        sens_res[nm] = sr
        print(f"  {nm:26s}: 1.5km-Buf={sr['buffered_1500m_mf1']:5.2f}% | SizeMatchedSub(5s)={sr['subsample_matched_mf1_mean']:5.2f}+-{sr['subsample_matched_mf1_sd']:4.2f}% (drop {sr['avg_train_dropped']}/902) | 5km-Blocks({sr['n_5km_blocks']})={sr['blocks_5km_mf1']:5.2f}%")

    # Also evaluate Fine-Tuned Agreed OOF predictions strictly on INTERIOR test tiles (>=1.0 km from nearest train tile)
    folds_ag_arr = np.array([int(t["spatial_fold"]) for t in ag_tiles])
    interior_mask = np.array([dist_mat[i, folds_ag_arr != folds_ag_arr[i]].min() >= 1000.0 for i in range(n_ag)])
    edge_mask = ~interior_mask
    print(f"  FT OOF Interior (>1.0km from train, n={int(interior_mask.sum())}) vs Straddling Edge (<1.0km, n={int(edge_mask.sum())}) with 95% bootstrap CIs:")
    interior_vs_edge = {}
    rng_ie = np.random.default_rng(42)
    int_idx = np.where(interior_mask)[0]
    edg_idx = np.where(edge_mask)[0]
    for lbl, pred in [("EffNet-B0 FT", eff_p), ("Swin-Tiny FT", swin_p), ("Swin-T+WC+DEM", swin_geo_p)]:
        m_int = round(fast_mf1(y_ag[int_idx], pred[int_idx]), 2)
        m_edg = round(fast_mf1(y_ag[edg_idx], pred[edg_idx]), 2)
        bi = [fast_mf1(y_ag[s], pred[s]) for s in (rng_ie.choice(int_idx, len(int_idx), replace=True) for _ in range(1000))]
        be = [fast_mf1(y_ag[s], pred[s]) for s in (rng_ie.choice(edg_idx, len(edg_idx), replace=True) for _ in range(1000))]
        ci_i = [round(float(np.percentile(bi, 2.5)), 2), round(float(np.percentile(bi, 97.5)), 2)]
        ci_e = [round(float(np.percentile(be, 2.5)), 2), round(float(np.percentile(be, 97.5)), 2)]
        interior_vs_edge[lbl] = {"interior_mf1": m_int, "interior_ci95": ci_i, "edge_mf1": m_edg, "edge_ci95": ci_e}
        print(f"    {lbl:16s}: Interior={m_int:.2f}% {ci_i} | Border(<1km)={m_edg:.2f}% {ci_e}")
    int_dist = {CLASSES[c]: int(np.sum(y_ag[int_idx] == c)) for c in range(5)}
    edg_dist = {CLASSES[c]: int(np.sum(y_ag[edg_idx] == c)) for c in range(5)}
    print(f"  Class mix Interior (n={len(int_idx)}): {int_dist} | Border (n={len(edg_idx)}): {edg_dist}")

    # 5. Pooled vs. Unweighted Region-Mean LORO across BOTH FT and ALL baselines (Agreed n=1,128)
    print("\n=== 5. POOLED OOF vs. UNWEIGHTED 6-REGION MEAN LORO MF1 (%) (ALL MODELS) ===")
    loro_agg = {}
    for ak in ("convnext_tiny", "efficientnet_b0", "swin_t"):
        pooled = ag_ft["loro_3seed"][ak]["macro_f1_mean_sd"]
        by_r = ag_ft["loro_3seed"][ak]["by_region_f1"]
        reg_means = [v[0] for v in by_r.values()]
        unw_mean = round(float(np.mean(reg_means)), 2)
        unw_sd = round(float(np.std(reg_means, ddof=1)), 2)
        loro_agg[ak] = {"pooled": pooled, "unweighted_reg_mean": unw_mean, "across_region_sd": unw_sd}
        print(f"  {ak:32s}: Pooled OOF={pooled[0]:.2f}+-{pooled[1]:.2f}% | Unweighted 6-reg mean={unw_mean:.2f} (SD={unw_sd:.2f}%)")

    # Compute exact pooled, unweighted 6-region LORO means, and per-class LORO F1s for ALL baselines using C from v2_agreed_baselines_spatial_loro.json
    ag_bl = json.load(open(os.path.join("eval", "logs", "v2_agreed_baselines_spatial_loro.json"), encoding="utf-8"))
    regs_all = np.array([t["macro_region"] for t in ag_tiles])
    sw_l2 = ag_emb["swin"] / (np.linalg.norm(ag_emb["swin"], axis=1, keepdims=True) + 1e-8)
    cx_l2 = ag_emb["convnext"] / (np.linalg.norm(ag_emb["convnext"], axis=1, keepdims=True) + 1e-8)
    wc_dm = np.hstack([ag_emb["wc"], ag_emb["dem"]])
    bl_loro_specs = [
        ("Zero-Param WC Rule", None, False, True, 1.0),
        ("ExG+Grad (6-feat Linear)", ag_emb["exg6"], False, False, float(np.median(ag_bl["models"]["ExG+Grad (6-feat Linear)"]["chosen_cs"]))),
        ("ESA WorldCover (Linear)", ag_emb["wc"], False, False, float(np.median(ag_bl["models"]["ESA WorldCover 10m (Linear)"]["chosen_cs"]))),
        ("Frozen ResNet-18 Probe", ag_emb["r18"], True, False, float(np.median(ag_bl["models"]["Frozen ResNet-18 Probe"]["chosen_cs"]))),
        ("Frozen EffNet-B0 Probe", ag_emb["eff"], True, False, float(np.median(ag_bl["models"]["Frozen EfficientNet-B0 Probe"]["chosen_cs"]))),
        ("Frozen ConvNeXt-T Probe", ag_emb["convnext"], True, False, float(np.median(ag_bl["models"]["Frozen ConvNeXt-Tiny Probe"]["chosen_cs"]))),
        ("Frozen Swin-Tiny Probe", ag_emb["swin"], True, False, float(np.median(ag_bl["models"]["Frozen Swin-Tiny Probe"]["chosen_cs"]))),
        ("Swin-T Frozen + WC + DEM", np.hstack([sw_l2, wc_dm]), False, False, float(np.median(ag_bl["models"]["Multimodal: Swin-T + WorldCover + DEM"]["chosen_cs"]))),
        ("ConvNeXt-T Frozen + WC + DEM", np.hstack([cx_l2, wc_dm]), False, False, float(np.median(ag_bl["models"]["Multimodal: ConvNeXt-T + WorldCover + DEM"]["chosen_cs"]))),
    ]
    for nm, Xm, nl2, is_zp, c_val in bl_loro_specs:
        if is_zp:
            oof_p = worldcover_zero_param_predict(ag_emb["wc"])
        else:
            Xm_u = Xm / (np.linalg.norm(Xm, axis=1, keepdims=True) + 1e-8) if nl2 else Xm
            oof_p = np.zeros_like(y_ag)
            for rg in sorted(set(regs_all)):
                te = regs_all == rg
                sc = StandardScaler()
                clf = LogisticRegression(C=c_val, class_weight="balanced", max_iter=1500, random_state=42)
                clf.fit(sc.fit_transform(Xm_u[~te]), y_ag[~te])
                oof_p[te] = clf.predict(sc.transform(Xm_u[te]))
        pool_mf1 = round(float(f1_score(y_ag, oof_p, average="macro", zero_division=0)) * 100, 2)
        pool_acc = round(float(accuracy_score(y_ag, oof_p)) * 100, 2)
        pcf1_all = [round(float(v) * 100, 1) for v in f1_score(y_ag, oof_p, average=None, zero_division=0)]
        per_reg_mf1 = []
        for rg in sorted(set(regs_all)):
            te = regs_all == rg
            per_reg_mf1.append(round(float(f1_score(y_ag[te], oof_p[te], average="macro", zero_division=0)) * 100, 2))
        um = round(float(np.mean(per_reg_mf1)), 2)
        usd = round(float(np.std(per_reg_mf1, ddof=1)), 2)
        loro_agg[nm] = {"pooled_mf1": pool_mf1, "pooled_acc": pool_acc, "unweighted_reg_mean": um, "across_region_sd": usd, "c_used": c_val, "per_class_f1": dict(zip(CLASSES, pcf1_all))}
        print(f"  {nm:32s} (C={c_val:<4}): Pooled={pool_mf1:.2f}% (Acc {pool_acc:.2f}%) | RegMean={um:.2f}+-{usd:.2f}% | PerCls={pcf1_all}")

    # Also print Frozen Swin-T per-class LORO F1 for P1->P1 vs Ag->Ag to verify why LORO jumped 56.4 -> 71.6
    fr_swin_u = ag_emb["swin"][idx_in_ag] / (np.linalg.norm(ag_emb["swin"][idx_in_ag], axis=1, keepdims=True) + 1e-8)
    for tag, yt_u in [("P1->P1", y_p1_shared), ("Ag->Ag", y_ag_shared)]:
        oof_t = np.zeros_like(yt_u)
        reg_u = np.array(regs_shared)
        for rg in sorted(set(regs_shared)):
            te = reg_u == rg
            sc = StandardScaler()
            clf = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1500, random_state=42)
            clf.fit(sc.fit_transform(fr_swin_u[~te]), yt_u[~te])
            oof_t[te] = clf.predict(sc.transform(fr_swin_u[te]))
        pcf1 = [round(float(v)*100, 1) for v in f1_score(yt_u, oof_t, average=None, zero_division=0)]
        print(f"  Frozen Swin LORO {tag} per-class F1 {CLASSES}: {pcf1}")

    print(f"\nRuntime CPU spec: torch_threads={torch.get_num_threads()}")

    out = {
        "tile_flow": {
            "total": total, "a1_valid": a1_val, "a2_valid": a2_val,
            "dual_valid": dual_val, "agreed_valid": ag_val,
            "agreed_eq_a1_all": ag_vs_a1, "agreed_eq_a2_all": ag_vs_a2,
            "agreed_eq_a1_valid": ag_vs_a1_val, "agreed_eq_a2_valid": ag_vs_a2_val,
        },
        "cv_2x2_shared_1125": cv_2x2,
        "three_way_p1_p2_ag": three_way,
        "loro_2x2_shared_1125": loro_2x2,
        "block_cluster_stats": block_stats,
        "wc_temporal_decomposition": wc_decomp,
        "spatial_sensitivity": sens_res,
        "interior_vs_edge_oof": interior_vs_edge,
        "interior_class_mix": int_dist,
        "border_class_mix": edg_dist,
        "region_class_counts": reg_cls,
        "loro_pooled_vs_unweighted": loro_agg,
        "torch_num_threads": torch.get_num_threads(),
    }
    out_p = os.path.join("eval", "logs", "v2_reviewer_audit_checks.json")
    with open(out_p, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved -> {out_p}")


if __name__ == "__main__":
    main()
