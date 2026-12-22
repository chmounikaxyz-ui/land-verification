"""
5-Class Andhra Pradesh Land-Use & Plot-Risk Benchmark (n = 1,126, 5 Spatial Folds + 6 Macro-Region LORO)
Evaluates fairly-tuned (inner-fold C selection, zero test leakage):
  - Tier 1: Handcrafted RGB/Edge baselines (ExG+Grad 6-feat, Spectral+Texture 18-feat)
  - Tier 2: Free Public Geo-Layers (ESA WorldCover 10m, Copernicus DEM 30m, WorldCover+DEM)
  - Tier 3: Frozen ImageNet Probes (ResNet-18, EfficientNet-B0, ConvNeXt-Tiny, Swin-Tiny)
  - Multimodal Fusion: Swin-Tiny / ConvNeXt-Tiny Frozen + ESA WorldCover + Copernicus DEM

Saves full OOF metrics, per-class F1, confusion matrices, 95% bootstrap CIs, and paired McNemar tests:
  eval/logs/v2_baselines_spatial_loro.json
"""

import os
import json
import time
import math
import argparse
import numpy as np
import cv2
import torch
import torch.nn as nn
from torchvision import models, transforms
from PIL import Image
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    matthews_corrcoef,
    confusion_matrix,
)

INDEX_JSON = os.path.join("eval", "logs", "ap_v2_benchmark_index.json")
EMB_CACHE = os.path.join("eval", "logs", "v2_frozen_emb_cache.npz")
OUT_JSON = os.path.join("eval", "logs", "v2_baselines_spatial_loro.json")

CLASSES = ("OPEN_AGR", "PLOTTED_LAYOUT", "SPARSE_BUILT", "DENSE_URBAN", "WATER_WETLAND")
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}
WC_KEYS = ["wc_trees", "wc_shrub", "wc_grass", "wc_crop", "wc_built", "wc_bare", "wc_water", "wc_wetland", "wc_mangrove"]


def extract_handcrafted_features(img_bgr):
    """Computes both the 6 ExG+Grad features and an extended 18-feat Spectral+Edge/Texture vector."""
    rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    exg = 2.0 * g - r - b
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad = np.sqrt(gx * gx + gy * gy)

    exg6 = [
        float(np.mean(exg)),
        float(np.std(exg)),
        float(np.mean(exg > 0.05)),
        float(np.mean(grad)),
        float(np.mean(grad > 0.15)),
        float(np.std(gray)),
    ]

    # Extended 18-feature vector: RGB means/SDs, HSV saturation/value, directional edge balance & Laplacian sharpness
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV).astype(np.float32) / 255.0
    lap = cv2.Laplacian(gray, cv2.CV_32F, ksize=3)
    ndwi_proxy = (g - r) / (g + r + 1e-4)
    hv_ratio = float(np.mean(np.abs(gx)) + np.mean(np.abs(gy))) / (float(np.mean(np.abs(np.abs(gx) - np.abs(gy)))) + 1e-4)
    ext12 = [
        float(np.mean(r)), float(np.mean(g)), float(np.mean(b)),
        float(np.mean(hsv[:, :, 0])), float(np.mean(hsv[:, :, 1])), float(np.std(hsv[:, :, 1])),
        float(np.mean(ndwi_proxy)), float(np.std(ndwi_proxy)),
        float(np.mean(np.abs(lap))), float(np.std(lap)),
        float(np.percentile(grad, 90)), hv_ratio,
    ]
    return exg6, exg6 + ext12


def build_feature_cache(tiles, emb_cache_path=EMB_CACHE):
    """Extracts handcrafted features + 4 pretrained ImageNet representations once on CPU."""
    if os.path.exists(emb_cache_path):
        npz = np.load(emb_cache_path)
        if len(npz["y"]) == len(tiles):
            print(f"Loaded embedding cache from {emb_cache_path} ({len(tiles)} tiles).", flush=True)
            return {k: npz[k] for k in npz.files}

    n = len(tiles)
    y = np.array([CLASS_TO_IDX[t["label_v2"]] for t in tiles], dtype=np.int64)
    folds = np.array([int(t["spatial_fold"]) for t in tiles], dtype=np.int64)

    wc_arr = np.array([[float(t["worldcover"][k]) for k in WC_KEYS] for t in tiles], dtype=np.float32)
    dem_arr = np.array([[float(t["dem"]["elev_m"]), float(t["dem"]["relief_m"]), float(t["dem"]["elev_sd_m"])] for t in tiles], dtype=np.float32)

    exg6_list, spec18_list = [], []
    for t in tiles:
        img = cv2.imread(os.path.join("dataset", t["image_path"]))
        f6, f18 = extract_handcrafted_features(img)
        exg6_list.append(f6)
        spec18_list.append(f18)
    exg6_arr = np.array(exg6_list, dtype=np.float32)
    spec18_arr = np.array(spec18_list, dtype=np.float32)
    print(f"Handcrafted RGB/Edge + WorldCover + DEM assembled ({n} tiles).", flush=True)

    tf = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])

    imgs_t = []
    for t in tiles:
        im = Image.open(os.path.join("dataset", t["image_path"])).convert("RGB")
        imgs_t.append(tf(im))
    imgs_tensor = torch.stack(imgs_t, dim=0)

    def extract_backbone(name, loader_fn):
        t0 = time.time()
        print(f"Extracting frozen {name} embeddings for {n} tiles on CPU...", flush=True)
        feat_extractor = loader_fn().eval()
        feats = []
        with torch.no_grad():
            for i in range(0, n, 64):
                batch = imgs_tensor[i:i + 64]
                out = feat_extractor(batch)
                if out.ndim > 2:
                    out = torch.flatten(out, 1)
                feats.append(out.cpu().numpy())
        mat = np.vstack(feats).astype(np.float32)
        print(f"  -> {name}: shape={mat.shape} in {time.time()-t0:.1f}s", flush=True)
        return mat

    def load_r18():
        m = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
        return nn.Sequential(*list(m.children())[:-1])

    def load_eff():
        m = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT)
        return nn.Sequential(m.features, m.avgpool)

    def load_convnext():
        m = models.convnext_tiny(weights=models.ConvNeXt_Tiny_Weights.DEFAULT)
        return nn.Sequential(m.features, m.avgpool)

    def load_swin():
        m = models.swin_t(weights=models.Swin_T_Weights.DEFAULT)
        m.head = nn.Identity()
        return m

    emb_r18 = extract_backbone("ResNet-18", load_r18)
    emb_eff = extract_backbone("EfficientNet-B0", load_eff)
    emb_cnx = extract_backbone("ConvNeXt-Tiny", load_convnext)
    emb_swin = extract_backbone("Swin-Tiny", load_swin)

    cache = {
        "y": y,
        "folds": folds,
        "wc": wc_arr,
        "dem": dem_arr,
        "exg6": exg6_arr,
        "spec18": spec18_arr,
        "r18": emb_r18,
        "eff": emb_eff,
        "convnext": emb_cnx,
        "swin": emb_swin,
    }
    np.savez_compressed(emb_cache_path, **cache)
    print(f"Saved frozen embedding cache -> {emb_cache_path}", flush=True)
    return cache


def exact_mcnemar_p(c1, c2):
    """Two-sided exact binomial McNemar test over nominal correctness vectors c1, c2."""
    b = int(np.sum((c1 == 1) & (c2 == 0)))
    c = int(np.sum((c1 == 0) & (c2 == 1)))
    n = b + c
    if n == 0:
        return 1.0, b, c
    k = min(b, c)
    p = sum(math.comb(n, i) * (0.5 ** n) for i in range(0, k + 1)) * 2.0
    return min(1.0, p), b, c


def compute_metrics(y_true, y_pred):
    acc = accuracy_score(y_true, y_pred)
    bal = balanced_accuracy_score(y_true, y_pred)
    mf1 = f1_score(y_true, y_pred, average="macro", zero_division=0)
    wf1 = f1_score(y_true, y_pred, average="weighted", zero_division=0)
    mcc = matthews_corrcoef(y_true, y_pred)
    per_f1 = f1_score(y_true, y_pred, average=None, labels=list(range(len(CLASSES))), zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=list(range(len(CLASSES))))
    return {
        "acc": round(float(acc) * 100, 2),
        "bal_acc": round(float(bal) * 100, 2),
        "macro_f1": round(float(mf1) * 100, 2),
        "weighted_f1": round(float(wf1) * 100, 2),
        "mcc": round(float(mcc), 4),
        "per_class_f1": {CLASSES[i]: round(float(per_f1[i]) * 100, 2) for i in range(len(CLASSES))},
        "cm": cm.tolist(),
    }


def bootstrap_ci(y_true, y_pred, n_boot=2000, seed=42):
    rng = np.random.default_rng(seed)
    n = len(y_true)
    accs, mf1s = [], []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yt, yp = y_true[idx], y_pred[idx]
        accs.append(float(np.mean(yt == yp)) * 100.0)
        mf1s.append(float(f1_score(yt, yp, average="macro", zero_division=0)) * 100.0)
    return {
        "acc_ci95": [round(float(np.percentile(accs, 2.5)), 2), round(float(np.percentile(accs, 97.5)), 2)],
        "macro_f1_ci95": [round(float(np.percentile(mf1s, 2.5)), 2), round(float(np.percentile(mf1s, 97.5)), 2)],
    }


def eval_linear_spatial_cv(X, y, folds, c_grid=(0.01, 0.05, 0.2, 1.0, 5.0, 25.0), normalize_l2=False):
    """5-fold Spatial-Block CV with strict inner validation fold (test+1)%5 C-tuning."""
    oof_pred = np.zeros_like(y)
    oof_prob = np.zeros((len(y), len(CLASSES)), dtype=np.float32)
    chosen_cs = []
    fold_metrics = []

    if normalize_l2:
        norms = np.linalg.norm(X, axis=1, keepdims=True) + 1e-8
        X = X / norms

    for test_f in range(5):
        val_f = (test_f + 1) % 5
        tr_mask = (folds != test_f) & (folds != val_f)
        va_mask = folds == val_f
        te_mask = folds == test_f

        scaler = StandardScaler()
        X_tr = scaler.fit_transform(X[tr_mask])
        X_va = scaler.transform(X[va_mask])

        best_c, best_va_f1 = c_grid[0], -1.0
        for c in c_grid:
            clf = LogisticRegression(C=c, class_weight="balanced", max_iter=1500, random_state=42)
            clf.fit(X_tr, y[tr_mask])
            va_pred = clf.predict(X_va)
            mf1 = f1_score(y[va_mask], va_pred, average="macro", zero_division=0)
            if mf1 > best_va_f1:
                best_va_f1 = mf1
                best_c = c
        chosen_cs.append(best_c)

        # Retrain on train+val (all folds != test_f) using inner-selected best_c
        trv_mask = folds != test_f
        scaler_full = StandardScaler()
        X_trv = scaler_full.fit_transform(X[trv_mask])
        X_te = scaler_full.transform(X[te_mask])
        clf_full = LogisticRegression(C=best_c, class_weight="balanced", max_iter=1500, random_state=42)
        clf_full.fit(X_trv, y[trv_mask])
        oof_pred[te_mask] = clf_full.predict(X_te)
        oof_prob[te_mask] = clf_full.predict_proba(X_te)
        fold_metrics.append(compute_metrics(y[te_mask], oof_pred[te_mask]))

    res = compute_metrics(y, oof_pred)
    res.update(bootstrap_ci(y, oof_pred))
    res["fold_macro_f1_mean_sd"] = [
        round(float(np.mean([m["macro_f1"] for m in fold_metrics])), 2),
        round(float(np.std([m["macro_f1"] for m in fold_metrics], ddof=1)), 2),
    ]
    res["chosen_cs"] = chosen_cs
    return res, oof_pred, oof_prob


def eval_hgbt_spatial_cv(X, y, folds):
    """HistGradientBoosting baseline for nonlinear tabular WorldCover / DEM rules across 5 spatial folds."""
    oof_pred = np.zeros_like(y)
    oof_prob = np.zeros((len(y), len(CLASSES)), dtype=np.float32)
    fold_metrics = []
    for test_f in range(5):
        val_f = (test_f + 1) % 5
        tr_mask = (folds != test_f) & (folds != val_f)
        va_mask = folds == val_f
        te_mask = folds == test_f

        best_d, best_f1 = 3, -1.0
        for d in (2, 3, 4, 6):
            clf = HistGradientBoostingClassifier(max_depth=d, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
            clf.fit(X[tr_mask], y[tr_mask])
            mf1 = f1_score(y[va_mask], clf.predict(X[va_mask]), average="macro", zero_division=0)
            if mf1 > best_f1:
                best_f1, best_d = mf1, d

        trv_mask = folds != test_f
        clf_full = HistGradientBoostingClassifier(max_depth=best_d, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
        clf_full.fit(X[trv_mask], y[trv_mask])
        oof_pred[te_mask] = clf_full.predict(X[te_mask])
        oof_prob[te_mask] = clf_full.predict_proba(X[te_mask])
        fold_metrics.append(compute_metrics(y[te_mask], oof_pred[te_mask]))

    res = compute_metrics(y, oof_pred)
    res.update(bootstrap_ci(y, oof_pred))
    res["fold_macro_f1_mean_sd"] = [
        round(float(np.mean([m["macro_f1"] for m in fold_metrics])), 2),
        round(float(np.std([m["macro_f1"] for m in fold_metrics], ddof=1)), 2),
    ]
    return res, oof_pred, oof_prob


def eval_loro_6regions(X, y, macro_regions, normalize_l2=False, fixed_c=1.0):
    """6-Macro-Region Leave-One-Region-Out CV (zero-shot unseen city generalization)."""
    if normalize_l2:
        X = X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-8)
    regs = sorted(set(macro_regions))
    reg_arr = np.array(macro_regions)
    oof_pred = np.zeros_like(y)
    per_reg = {}
    for rg in regs:
        te = reg_arr == rg
        tr = ~te
        scaler = StandardScaler()
        X_tr = scaler.fit_transform(X[tr])
        X_te = scaler.transform(X[te])
        clf = LogisticRegression(C=fixed_c, class_weight="balanced", max_iter=1500, random_state=42)
        clf.fit(X_tr, y[tr])
        oof_pred[te] = clf.predict(X_te)
        per_reg[rg] = {
            "n": int(np.sum(te)),
            "acc": round(float(accuracy_score(y[te], oof_pred[te])) * 100, 2),
            "bal_acc": round(float(balanced_accuracy_score(y[te], oof_pred[te])) * 100, 2),
            "macro_f1": round(float(f1_score(y[te], oof_pred[te], average="macro", zero_division=0)) * 100, 2),
        }
    return {"overall_oof": compute_metrics(y, oof_pred), "by_region": per_reg}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--agreed", action="store_true", help="Evaluate on agreed labels using ap_v2_agreed_index.json.")
    args = parser.parse_args()

    idx_path = os.path.join("eval", "logs", "ap_v2_agreed_index.json") if args.agreed else INDEX_JSON
    emb_path = os.path.join("eval", "logs", "v2_agreed_frozen_emb_cache.npz") if args.agreed else EMB_CACHE
    out_path = os.path.join("eval", "logs", "v2_agreed_baselines_spatial_loro.json") if args.agreed else OUT_JSON

    with open(idx_path, "r", encoding="utf-8") as f:
        idx_data = json.load(f)
    tiles = idx_data["tiles"]
    cache = build_feature_cache(tiles, emb_cache_path=emb_path)
    y = cache["y"]
    folds = cache["folds"]
    macro_regs = [t["macro_region"] for t in tiles]

    wc = cache["wc"]
    dem = cache["dem"]
    wc_dem = np.hstack([wc, dem])

    # L2 normalized visual embeddings fused with tabular Geo layers
    swin_l2 = cache["swin"] / (np.linalg.norm(cache["swin"], axis=1, keepdims=True) + 1e-8)
    cnx_l2 = cache["convnext"] / (np.linalg.norm(cache["convnext"], axis=1, keepdims=True) + 1e-8)
    eff_l2 = cache["eff"] / (np.linalg.norm(cache["eff"], axis=1, keepdims=True) + 1e-8)

    configs = [
        ("ExG+Grad (6-feat Linear)", cache["exg6"], False, "linear", 1.0),
        ("Spectral+Edge (18-feat Linear)", cache["spec18"], False, "linear", 1.0),
        ("ESA WorldCover 10m (Linear)", wc, False, "linear", 1.0),
        ("ESA WorldCover 10m (HGBT)", wc, False, "hgbt", 1.0),
        ("WorldCover 10m + CopDEM 30m (HGBT)", wc_dem, False, "hgbt", 1.0),
        ("Frozen ResNet-18 Probe", cache["r18"], True, "linear", 1.0),
        ("Frozen EfficientNet-B0 Probe", cache["eff"], True, "linear", 1.0),
        ("Frozen ConvNeXt-Tiny Probe", cache["convnext"], True, "linear", 1.0),
        ("Frozen Swin-Tiny Probe", cache["swin"], True, "linear", 1.0),
        ("Multimodal: Swin-T + WorldCover + DEM", np.hstack([swin_l2, wc_dem]), False, "linear", 1.0),
        ("Multimodal: ConvNeXt-T + WorldCover + DEM", np.hstack([cnx_l2, wc_dem]), False, "linear", 1.0),
    ]

    results = {"n_tiles": len(y), "classes": list(CLASSES), "models": {}, "loro_6region": {}, "mcnemar_vs_top": {}}
    preds = {}

    print("\n=== 5-FOLD SPATIAL-BLOCK CV (n = 1,126 OOF Predictions) ===", flush=True)
    print(f"{'Model':42s} | {'Acc%':>6s} | {'BalAcc%':>7s} | {'MacroF1%':>8s} | {'MCC':>6s} | Per-Class F1", flush=True)
    print("-" * 112, flush=True)
    for name, X, norm_l2, mode, loro_c in configs:
        if mode == "hgbt":
            res, oof_p, _ = eval_hgbt_spatial_cv(X, y, folds)
        else:
            res, oof_p, _ = eval_linear_spatial_cv(X, y, folds, normalize_l2=norm_l2)
            results["loro_6region"][name] = eval_loro_6regions(X, y, macro_regs, normalize_l2=norm_l2, fixed_c=float(np.median(res["chosen_cs"])))
        results["models"][name] = res
        preds[name] = oof_p
        pf1 = " ".join(f"{k[:4]}:{v:.1f}" for k, v in res["per_class_f1"].items())
        print(f"{name:42s} | {res['acc']:6.2f} | {res['bal_acc']:7.2f} | {res['macro_f1']:8.2f} | {res['mcc']:6.4f} | {pf1}", flush=True)

    # Identify top frozen/multimodal model and run exact paired McNemar vs baselines
    top_name = max(results["models"], key=lambda k: results["models"][k]["macro_f1"])
    top_correct = (preds[top_name] == y).astype(int)
    print(f"\nPaired Exact McNemar vs top baseline ({top_name}):", flush=True)
    for name, oof_p in preds.items():
        if name == top_name:
            continue
        p_val, wins_top, wins_other = exact_mcnemar_p(top_correct, (oof_p == y).astype(int))
        results["mcnemar_vs_top"][name] = {"vs": top_name, "p_value": p_val, "top_wins": wins_top, "other_wins": wins_other}
        print(f"  vs {name:42s}: wins={wins_top} vs {wins_other}, exact p={p_val:.3e}", flush=True)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved all Tier 1-3 + Geo-Layer results -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
