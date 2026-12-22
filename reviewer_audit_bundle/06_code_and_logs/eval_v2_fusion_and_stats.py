"""
Multimodal Fusion, Paired Significance Tests (McNemar + Bootstrap Delta CIs),
Calibration (ECE/Brier), and Matched CPU Latency on 5-Class AP Land-Use (n = 1,126).

Inputs:
  - eval/logs/ap_v2_benchmark_index.json
  - eval/logs/v2_baselines_spatial_loro.json
  - eval/logs/v2_finetuned_spatial_loro.json
  - eval/logs/v2_frozen_emb_cache.npz
  - python_ml/{efficientnet_b0,convnext_tiny,swin_t}_ap_5cls.pth

Outputs:
  - eval/logs/v2_fusion_stats_latency.json
"""

import os
import json
import time
import math
import argparse
import warnings
import numpy as np
warnings.filterwarnings("ignore", category=FutureWarning)
import torch
import torch.nn as nn
from torchvision import models
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score, matthews_corrcoef, confusion_matrix

INDEX_JSON = os.path.join("eval", "logs", "ap_v2_benchmark_index.json")
BASE_JSON = os.path.join("eval", "logs", "v2_baselines_spatial_loro.json")
FT_JSON = os.path.join("eval", "logs", "v2_finetuned_spatial_loro.json")
EMB_CACHE = os.path.join("eval", "logs", "v2_frozen_emb_cache.npz")
OUT_JSON = os.path.join("eval", "logs", "v2_fusion_stats_latency.json")

CLASSES = ("OPEN_AGR", "PLOTTED_LAYOUT", "SPARSE_BUILT", "DENSE_URBAN", "WATER_WETLAND")
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}
WC_KEYS = ["wc_trees", "wc_shrub", "wc_grass", "wc_crop", "wc_built", "wc_bare", "wc_water", "wc_wetland", "wc_mangrove"]


def exact_mcnemar_p(c1, c2):
    b = int(np.sum((c1 == 1) & (c2 == 0)))
    c = int(np.sum((c1 == 0) & (c2 == 1)))
    n = b + c
    if n == 0:
        return 1.0, b, c
    k = min(b, c)
    p = sum(math.comb(n, i) * (0.5 ** n) for i in range(0, k + 1)) * 2.0
    return min(1.0, p), b, c


def fast_macro_f1(yt, yp, n_cls=5):
    f1s = 0.0
    for c in range(n_cls):
        tp = float(np.sum((yt == c) & (yp == c)))
        fp = float(np.sum((yt != c) & (yp == c)))
        fn = float(np.sum((yt == c) & (yp != c)))
        denom = 2.0 * tp + fp + fn
        if denom > 0:
            f1s += (2.0 * tp / denom)
    return (f1s / n_cls) * 100.0


def paired_bootstrap_delta_f1(y_true, pred_a, pred_b, n_boot=2000, seed=42):
    rng = np.random.default_rng(seed)
    n = len(y_true)
    deltas_f1, deltas_acc = [], []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yt = y_true[idx]
        pa, pb = pred_a[idx], pred_b[idx]
        deltas_f1.append(fast_macro_f1(yt, pa) - fast_macro_f1(yt, pb))
        deltas_acc.append((np.mean(yt == pa) - np.mean(yt == pb)) * 100.0)
    return {
        "delta_macro_f1": round(float(np.mean(deltas_f1)), 2),
        "delta_mf1_ci95": [round(float(np.percentile(deltas_f1, 2.5)), 2), round(float(np.percentile(deltas_f1, 97.5)), 2)],
        "delta_acc_ci95": [round(float(np.percentile(deltas_acc, 2.5)), 2), round(float(np.percentile(deltas_acc, 97.5)), 2)],
    }


def summarize_probs(y_true, probs):
    y_pred = probs.argmax(axis=1)
    acc = accuracy_score(y_true, y_pred) * 100.0
    bal = balanced_accuracy_score(y_true, y_pred) * 100.0
    mf1 = f1_score(y_true, y_pred, average="macro", zero_division=0) * 100.0
    mcc = matthews_corrcoef(y_true, y_pred)
    per_f1 = f1_score(y_true, y_pred, average=None, labels=list(range(len(CLASSES))), zero_division=0) * 100.0
    cm = confusion_matrix(y_true, y_pred, labels=list(range(len(CLASSES))))

    # Multiclass ECE (10 bins on max predicted probability) and multi-class Brier score
    conf = probs.max(axis=1)
    corr = (y_pred == y_true).astype(np.float32)
    bins = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    for i in range(10):
        m = (conf > bins[i]) & (conf <= bins[i + 1]) if i > 0 else (conf >= bins[i]) & (conf <= bins[i + 1])
        if np.any(m):
            ece += (np.sum(m) / len(y_true)) * abs(float(np.mean(corr[m])) - float(np.mean(conf[m])))
    y_onehot = np.eye(len(CLASSES))[y_true]
    brier = float(np.mean(np.sum((probs - y_onehot) ** 2, axis=1)))

    rng = np.random.default_rng(42)
    n = len(y_true)
    accs, mf1s = [], []
    for _ in range(2000):
        idx = rng.integers(0, n, size=n)
        accs.append(float(np.mean(y_true[idx] == y_pred[idx])) * 100.0)
        mf1s.append(fast_macro_f1(y_true[idx], y_pred[idx]))

    return {
        "acc": round(float(acc), 2),
        "bal_acc": round(float(bal), 2),
        "macro_f1": round(float(mf1), 2),
        "mcc": round(float(mcc), 4),
        "ece": round(float(ece), 4),
        "brier": round(float(brier), 4),
        "per_class_f1": {CLASSES[i]: round(float(per_f1[i]), 2) for i in range(len(CLASSES))},
        "cm": cm.tolist(),
        "acc_ci95": [round(float(np.percentile(accs, 2.5)), 2), round(float(np.percentile(accs, 97.5)), 2)],
        "macro_f1_ci95": [round(float(np.percentile(mf1s, 2.5)), 2), round(float(np.percentile(mf1s, 97.5)), 2)],
    }


def eval_nested_fusion(X, y, folds):
    oof_probs = np.zeros((len(y), len(CLASSES)), dtype=np.float32)
    for test_f in range(5):
        val_f = (test_f + 1) % 5
        tr = (folds != test_f) & (folds != val_f)
        va = folds == val_f
        te = folds == test_f
        best_c, best_f1 = 0.5, -1.0
        sc = StandardScaler()
        Xtr, Xva = sc.fit_transform(X[tr]), sc.transform(X[va])
        for c in (0.05, 0.2, 0.5, 1.0, 3.0, 10.0):
            clf = LogisticRegression(C=c, max_iter=1500, random_state=42)
            clf.fit(Xtr, y[tr])
            f1 = f1_score(y[va], clf.predict(Xva), average="macro", zero_division=0)
            if f1 > best_f1:
                best_f1, best_c = f1, c
        trv = folds != test_f
        scf = StandardScaler()
        Xtrv, Xte = scf.fit_transform(X[trv]), scf.transform(X[te])
        clf_f = LogisticRegression(C=best_c, max_iter=1500, random_state=42)
        clf_f.fit(Xtrv, y[trv])
        oof_probs[te] = clf_f.predict_proba(Xte)
    return oof_probs


def reconstruct_linear_preds(X, y, folds, normalize_l2=False):
    if normalize_l2:
        X = X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-8)
    oof_probs = np.zeros((len(y), len(CLASSES)), dtype=np.float32)
    for test_f in range(5):
        val_f = (test_f + 1) % 5
        tr = (folds != test_f) & (folds != val_f)
        va = folds == val_f
        te = folds == test_f
        sc = StandardScaler()
        Xtr, Xva = sc.fit_transform(X[tr]), sc.transform(X[va])
        best_c, best_f1 = 1.0, -1.0
        for c in (0.01, 0.05, 0.2, 1.0, 5.0, 25.0):
            clf = LogisticRegression(C=c, class_weight="balanced", max_iter=1500, random_state=42)
            clf.fit(Xtr, y[tr])
            f1 = f1_score(y[va], clf.predict(Xva), average="macro", zero_division=0)
            if f1 > best_f1:
                best_f1, best_c = f1, c
        trv = folds != test_f
        scf = StandardScaler()
        clf_f = LogisticRegression(C=best_c, class_weight="balanced", max_iter=1500, random_state=42)
        clf_f.fit(scf.fit_transform(X[trv]), y[trv])
        oof_probs[te] = clf_f.predict_proba(scf.transform(X[te]))
    return oof_probs


def benchmark_cpu_latency(n_runs=20, suffix="_ap_5cls.pth"):
    arches = [("efficientnet_b0", os.path.join("python_ml", f"efficientnet_b0{suffix}")),
              ("convnext_tiny", os.path.join("python_ml", f"convnext_tiny{suffix}")),
              ("swin_t", os.path.join("python_ml", f"swin_t{suffix}"))]
    x = torch.randn(1, 3, 224, 224)
    out = {}
    for arch, pth in arches:
        if not os.path.exists(pth):
            continue
        if arch == "efficientnet_b0":
            m = models.efficientnet_b0(weights=None)
            m.classifier[1] = nn.Linear(m.classifier[1].in_features, len(CLASSES))
        elif arch == "convnext_tiny":
            m = models.convnext_tiny(weights=None)
            m.classifier[2] = nn.Linear(m.classifier[2].in_features, len(CLASSES))
        else:
            m = models.swin_t(weights=None)
            m.head = nn.Linear(m.head.in_features, len(CLASSES))
        ck = torch.load(pth, map_location="cpu", weights_only=True)
        m.load_state_dict(ck["state_dict"])
        m.eval()
        with torch.no_grad():
            for _ in range(3):
                _ = m(x)
            times = []
            for _ in range(n_runs):
                t0 = time.perf_counter()
                _ = m(x)
                times.append((time.perf_counter() - t0) * 1000.0)
        out[arch] = {
            "mean_ms": round(float(np.mean(times)), 1),
            "sd_ms": round(float(np.std(times, ddof=1)), 1),
            "range_ms": [round(min(times), 1), round(max(times), 1)],
        }
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--agreed", action="store_true")
    args = parser.parse_args()

    idx_path = os.path.join("eval", "logs", "ap_v2_agreed_index.json") if args.agreed else INDEX_JSON
    ft_path = os.path.join("eval", "logs", "v2_agreed_finetuned_spatial_loro.json") if args.agreed else FT_JSON
    emb_path = os.path.join("eval", "logs", "v2_agreed_frozen_emb_cache.npz") if args.agreed else EMB_CACHE
    out_path = os.path.join("eval", "logs", "v2_agreed_fusion_stats_latency.json") if args.agreed else OUT_JSON
    wt_suffix = "_agreed_5cls.pth" if args.agreed else "_ap_5cls.pth"

    idx = json.load(open(idx_path, "r", encoding="utf-8"))
    ft = json.load(open(ft_path, "r", encoding="utf-8"))
    emb = np.load(emb_path)
    tiles = idx["tiles"]
    y = emb["y"]
    folds = emb["folds"]
    wc = emb["wc"]
    dem = emb["dem"]
    wc_dem = np.hstack([wc, dem])

    # Fine-tuned OOF probabilities (5-fold spatial CV)
    swin_p = np.array(ft["oof_probs"]["swin_t"], dtype=np.float32)
    cnx_p = np.array(ft["oof_probs"]["convnext_tiny"], dtype=np.float32)
    eff_p = np.array(ft["oof_probs"]["efficientnet_b0"], dtype=np.float32)
    dns_p = np.array(ft["oof_probs"]["densenet121"], dtype=np.float32)
    r18_p = np.array(ft["oof_probs"]["resnet18"], dtype=np.float32)
    yolo_p = np.array(ft["oof_probs"]["yolov8n_cls"], dtype=np.float32)

    # Multimodal late fusion inside identical 5 spatial folds (nested C-tuning)
    # Use log-probabilities + standardized WorldCover 10m + Copernicus DEM 30m
    eps = 1e-4
    fus_swin_geo = eval_nested_fusion(np.hstack([np.log(np.clip(swin_p, eps, 1.0)), wc_dem]), y, folds)
    fus_cnx_geo = eval_nested_fusion(np.hstack([np.log(np.clip(cnx_p, eps, 1.0)), wc_dem]), y, folds)
    fus_eff_geo = eval_nested_fusion(np.hstack([np.log(np.clip(eff_p, eps, 1.0)), wc_dem]), y, folds)
    fus_ens_vision = 0.5 * swin_p + 0.5 * cnx_p
    fus_ens_geo = eval_nested_fusion(
        np.hstack([np.log(np.clip(swin_p, eps, 1.0)), np.log(np.clip(cnx_p, eps, 1.0)), wc_dem]), y, folds
    )

    # Reconstruct baseline OOF probabilities cleanly for exact paired comparisons
    exg_p = reconstruct_linear_preds(emb["exg6"], y, folds, normalize_l2=False)
    spec_p = reconstruct_linear_preds(emb["spec18"], y, folds, normalize_l2=False)
    wc_lin_p = reconstruct_linear_preds(wc, y, folds, normalize_l2=False)
    fr_swin_p = reconstruct_linear_preds(emb["swin"], y, folds, normalize_l2=True)
    fr_eff_p = reconstruct_linear_preds(emb["eff"], y, folds, normalize_l2=True)

    # WorldCover + CopDEM HGBT OOF probs
    wcdem_p = np.zeros_like(swin_p)
    for test_f in range(5):
        val_f = (test_f + 1) % 5
        tr = (folds != test_f) & (folds != val_f)
        va = folds == val_f
        te = folds == test_f
        best_d, best_f1 = 3, -1.0
        for d in (2, 3, 4, 6):
            clf = HistGradientBoostingClassifier(max_depth=d, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
            clf.fit(wc_dem[tr], y[tr])
            mf1 = f1_score(y[va], clf.predict(wc_dem[va]), average="macro", zero_division=0)
            if mf1 > best_f1:
                best_f1, best_d = mf1, d
        trv = folds != test_f
        clf_f = HistGradientBoostingClassifier(max_depth=best_d, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
        clf_f.fit(wc_dem[trv], y[trv])
        wcdem_p[te] = clf_f.predict_proba(wc_dem[te])

    model_probs = {
        "ExG+Grad (6-feat)": exg_p,
        "Spectral+Edge (18-feat)": spec_p,
        "ESA WorldCover 10m": wc_lin_p,
        "WorldCover 10m + CopDEM 30m": wcdem_p,
        "Frozen EffNet-B0 Probe": fr_eff_p,
        "Frozen Swin-Tiny Probe": fr_swin_p,
        "YOLOv8n-cls (FT)": yolo_p,
        "ResNet-18 (FT)": r18_p,
        "DenseNet-121 (FT)": dns_p,
        "EfficientNet-B0 (FT)": eff_p,
        "ConvNeXt-Tiny (FT)": cnx_p,
        "Swin-Tiny (FT)": swin_p,
        "EffNet-B0 (FT) + WC + DEM": fus_eff_geo,
        "ConvNeXt-T (FT) + WC + DEM": fus_cnx_geo,
        "Swin-T (FT) + WC + DEM": fus_swin_geo,
        "Dual-Backbone (Swin+ConvNeXt)": fus_ens_vision,
        "Multimodal (Swin+ConvNeXt+WC+DEM)": fus_ens_geo,
    }

    summaries = {}
    print("\n=== FULL UNIFIED 5-FOLD SPATIAL-CV COMPARISON (n = 1,126) ===")
    print(f"{'Model':36s} | {'Acc%':>5s} | {'Bal%':>5s} | {'MF1%':>5s} | {'MCC':>6s} | {'ECE':>6s} | {'Brier':>5s} | OPEN  PLOT  SPAR  DENS  WATE")
    print("-" * 122)
    for name, p in model_probs.items():
        s = summarize_probs(y, p)
        summaries[name] = s
        pf = s["per_class_f1"]
        print(f"{name:36s} | {s['acc']:5.2f} | {s['bal_acc']:5.2f} | {s['macro_f1']:5.2f} | {s['mcc']:6.4f} | {s['ece']:6.4f} | {s['brier']:5.4f} | {pf['OPEN_AGR']:4.1f}  {pf['PLOTTED_LAYOUT']:4.1f}  {pf['SPARSE_BUILT']:4.1f}  {pf['DENSE_URBAN']:4.1f}  {pf['WATER_WETLAND']:4.1f}")

    # Exact paired comparisons vs Swin-Tiny (FT) and Multimodal Ensemble
    refs = ["Swin-Tiny (FT)", "Multimodal (Swin+ConvNeXt+WC+DEM)"]
    paired_tests = {}
    for ref in refs:
        p_ref = model_probs[ref].argmax(axis=1)
        c_ref = (p_ref == y).astype(int)
        paired_tests[ref] = {}
        raw_ps = []
        comp_names = [m for m in model_probs if m != ref]
        for m in comp_names:
            pm = model_probs[m].argmax(axis=1)
            cm = (pm == y).astype(int)
            pv, w_ref, w_m = exact_mcnemar_p(c_ref, cm)
            bci = paired_bootstrap_delta_f1(y, p_ref, pm)
            paired_tests[ref][m] = {"p_raw": pv, "wins_ref": w_ref, "wins_other": w_m, **bci}
            raw_ps.append((m, pv))
        # Holm-Bonferroni correction
        sorted_ps = sorted(raw_ps, key=lambda x: x[1])
        k = len(sorted_ps)
        prev_adj = 0.0
        for rank, (m, pv) in enumerate(sorted_ps):
            adj = min(1.0, max(prev_adj, pv * (k - rank)))
            prev_adj = adj
            paired_tests[ref][m]["p_holm"] = adj

        print(f"\n--- Paired Tests vs {ref} ---")
        for m in ("ExG+Grad (6-feat)", "ESA WorldCover 10m", "WorldCover 10m + CopDEM 30m", "Frozen Swin-Tiny Probe", "YOLOv8n-cls (FT)", "Swin-Tiny (FT)"):
            if m in paired_tests[ref]:
                t = paired_tests[ref][m]
                print(f"  vs {m:30s}: dMF1={t['delta_macro_f1']:+5.2f} {t['delta_mf1_ci95']} | wins={t['wins_ref']} vs {t['wins_other']} | p={t['p_raw']:.3e} (p_holm={t['p_holm']:.3e})")

    # Error breakdown by macro-region for best fusion vs Swin-Tiny (FT)
    reg_breakdown = {}
    best_p = fus_ens_geo.argmax(axis=1)
    swin_pred = swin_p.argmax(axis=1)
    regs = np.array([t["macro_region"] for t in tiles])
    for rg in sorted(set(regs)):
        mask = regs == rg
        reg_breakdown[rg] = {
            "n": int(np.sum(mask)),
            "swin_acc": round(float(accuracy_score(y[mask], swin_pred[mask])) * 100, 2),
            "swin_mf1": round(float(f1_score(y[mask], swin_pred[mask], average="macro", zero_division=0)) * 100, 2),
            "multimodal_acc": round(float(accuracy_score(y[mask], best_p[mask])) * 100, 2),
            "multimodal_mf1": round(float(f1_score(y[mask], best_p[mask], average="macro", zero_division=0)) * 100, 2),
        }

    lat = benchmark_cpu_latency(n_runs=20, suffix=wt_suffix)
    print("\nCPU Latency (20 runs, batch=1, 224x224):", lat)

    out_payload = {
        "n_tiles": int(len(y)),
        "classes": list(CLASSES),
        "summaries": summaries,
        "paired_tests": paired_tests,
        "region_oof_breakdown": reg_breakdown,
        "cpu_latency": lat,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out_payload, f, indent=2)
    print(f"\nSaved unified comparison + stats -> {out_path}")


if __name__ == "__main__":
    main()
