r"""
Evaluate Independent External Non-Author Audit (n = 250 Stratified Tiles):
  1. External vs. Agreed, Pass-1, Pass-2: exact agreement %, unweighted kappa (+ 95% bootstrap CI),
     per-class one-vs-rest kappa, and non-water quadratic weighted kappa_w.
  2. Model Accuracy & Macro-F1 evaluated strictly against External Ground Truth (n_ext_valid),
     and on the External == Agreed consensus subset.

Run after dataset/external_audit_250.csv is populated:
  .\python_ml\venv\Scripts\python.exe -m eval.eval_external_audit
"""

import os
import csv
import json
import numpy as np
from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score, matthews_corrcoef, confusion_matrix

CLASSES = ("OPEN_AGR", "PLOTTED_LAYOUT", "SPARSE_BUILT", "DENSE_URBAN", "WATER_WETLAND")
ORDINAL_4 = ("OPEN_AGR", "PLOTTED_LAYOUT", "SPARSE_BUILT", "DENSE_URBAN")
AUDIT_CSV = os.path.join("dataset", "external_audit_250.csv")
MANIFEST_CSV = os.path.join("dataset", "manifest.csv")
AG_INDEX = os.path.join("eval", "logs", "ap_v2_agreed_index.json")
AG_FT = os.path.join("eval", "logs", "v2_agreed_finetuned_spatial_loro.json")
AG_EMB = os.path.join("eval", "logs", "v2_agreed_frozen_emb_cache.npz")
OUT_JSON = os.path.join("eval", "logs", "v2_external_audit_results.json")


def bootstrap_kappa_ci(y1, y2, n_boot=2000, seed=42):
    rng = np.random.default_rng(seed)
    n = len(y1)
    vals = []
    for _ in range(n_boot):
        ix = rng.integers(0, n, size=n)
        vals.append(cohen_kappa_score(y1[ix], y2[ix]))
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def main():
    if not os.path.exists(AUDIT_CSV):
        print(f"Missing {AUDIT_CSV}. Run: .\\python_ml\\venv\\Scripts\\python.exe dataset\\external_audit_tool.py")
        return

    audit_rows = list(csv.DictReader(open(AUDIT_CSV, encoding="utf-8")))
    labeled = [r for r in audit_rows if r.get("label_external") in CLASSES + ("SKIPPED",)]
    print(f"Loaded {AUDIT_CSV}: {len(labeled)} / {len(audit_rows)} labeled.")
    if len(labeled) < 50:
        print("Waiting for external annotator labels (>=50 required; 250 recommended).")
        return

    manifest = {r["tile_id"]: r for r in csv.DictReader(open(MANIFEST_CSV, encoding="utf-8"))}
    ag_idx = json.load(open(AG_INDEX, encoding="utf-8"))
    ag_pos = {t["tile_id"]: i for i, t in enumerate(ag_idx["tiles"])}
    ag_ft = json.load(open(AG_FT, encoding="utf-8"))
    ag_emb = np.load(AG_EMB)

    # Filter dual-valid (Agreed in CLASSES and External in CLASSES)
    valid = [r for r in labeled if r["label_external"] in CLASSES and manifest[r["tile_id"]]["label_v2"] in CLASSES]
    n_skip_ext = sum(1 for r in labeled if r["label_external"] == "SKIPPED")
    print(f"External valid: {len(valid)} | External skipped: {n_skip_ext} | Annotator: {valid[0].get('external_annotator','?')}")

    y_ext = np.array([CLASSES.index(r["label_external"]) for r in valid], dtype=np.int64)
    y_ag = np.array([CLASSES.index(manifest[r["tile_id"]]["label_v2"]) for r in valid], dtype=np.int64)
    y_a1 = np.array([CLASSES.index(manifest[r["tile_id"]]["label_a1"]) if manifest[r["tile_id"]]["label_a1"] in CLASSES else -1 for r in valid])
    y_a2 = np.array([CLASSES.index(manifest[r["tile_id"]]["label_a2"]) if manifest[r["tile_id"]]["label_a2"] in CLASSES else -1 for r in valid])

    ag_acc = round(float(accuracy_score(y_ag, y_ext)) * 100, 2)
    ag_k = round(float(cohen_kappa_score(y_ag, y_ext)), 4)
    ag_k_ci = bootstrap_kappa_ci(y_ag, y_ext)

    # Per-class one-vs-rest kappa vs Agreed
    pc_k = {}
    for ci, cname in enumerate(CLASSES):
        pc_k[cname] = round(float(cohen_kappa_score((y_ag == ci).astype(int), (y_ext == ci).astype(int))), 4)

    # Non-water quadratic weighted kappa
    nw = (y_ag < 4) & (y_ext < 4)
    nw_kw = round(float(cohen_kappa_score(y_ag[nw], y_ext[nw], weights="quadratic")), 4)

    m1 = y_a1 >= 0
    m2 = y_a2 >= 0
    k_a1 = round(float(cohen_kappa_score(y_a1[m1], y_ext[m1])), 4)
    acc_a1 = round(float(accuracy_score(y_a1[m1], y_ext[m1])) * 100, 2)
    k_a2 = round(float(cohen_kappa_score(y_a2[m2], y_ext[m2])), 4)
    acc_a2 = round(float(accuracy_score(y_a2[m2], y_ext[m2])) * 100, 2)

    print("\n=== 1. EXTERNAL ANNOTATOR INTER-RATER RELIABILITY ===")
    print(f"  vs. Agreed (n={len(valid)}): Agreement={ag_acc:.2f}% | kappa={ag_k:.4f} 95%CI={ag_k_ci} | non-water kappa_w={nw_kw:.4f}")
    print(f"  vs. Pass-1 (n={int(m1.sum())}): Agreement={acc_a1:.2f}% | kappa={k_a1:.4f}")
    print(f"  vs. Pass-2 (n={int(m2.sum())}): Agreement={acc_a2:.2f}% | kappa={k_a2:.4f}")
    print(f"  Per-class kappa (vs. Agreed): {pc_k}")

    # Reconstruct Spatial-CV OOF predictions on the n=250 subset
    from eval.eval_v2_fusion_and_stats import reconstruct_linear_preds, eval_nested_fusion
    idx_sub = np.array([ag_pos[r["tile_id"]] for r in valid], dtype=np.int64)
    y_full = ag_emb["y"]
    folds_full = ag_emb["folds"]
    eps = 1e-4

    preds_full = {
        "ExG+Grad (6-feat)": reconstruct_linear_preds(ag_emb["exg6"], y_full, folds_full, False).argmax(1),
        "ESA WorldCover 10m (Linear)": reconstruct_linear_preds(ag_emb["wc"], y_full, folds_full, False).argmax(1),
        "Frozen Swin-T Probe": reconstruct_linear_preds(ag_emb["swin"], y_full, folds_full, True).argmax(1),
        "EfficientNet-B0 (FT)": np.array(ag_ft["oof_probs"]["efficientnet_b0"]).argmax(1),
        "ConvNeXt-Tiny (FT)": np.array(ag_ft["oof_probs"]["convnext_tiny"]).argmax(1),
        "Swin-Tiny (FT)": np.array(ag_ft["oof_probs"]["swin_t"]).argmax(1),
        "Dual (Swin+ConvNeXt)": (0.5 * np.array(ag_ft["oof_probs"]["swin_t"]) + 0.5 * np.array(ag_ft["oof_probs"]["convnext_tiny"])).argmax(1),
        "Swin-T+WC+DEM": eval_nested_fusion(
            np.hstack([np.log(np.clip(np.array(ag_ft["oof_probs"]["swin_t"]), eps, 1.0)), np.hstack([ag_emb["wc"], ag_emb["dem"]])]),
            y_full, folds_full
        ).argmax(1),
    }

    print("\n=== 2. MODEL EVALUATION STRICTLY ON EXTERNAL LABELS ===")
    print(f"{'Model':28s} | {'Ext Acc%':>8s} | {'Ext MF1%':>8s} | {'Ext MCC':>7s} | {'PLOT F1':>7s}")
    print("-" * 70)
    model_res = {}
    for nm, pf in preds_full.items():
        ps = pf[idx_sub]
        acc = round(float(accuracy_score(y_ext, ps)) * 100, 2)
        mf1 = round(float(f1_score(y_ext, ps, average="macro", zero_division=0)) * 100, 2)
        mcc = round(float(matthews_corrcoef(y_ext, ps)), 4)
        pl_f1 = round(float(f1_score(y_ext, ps, average=None, zero_division=0)[1]) * 100, 1)
        model_res[nm] = {"ext_acc": acc, "ext_mf1": mf1, "ext_mcc": mcc, "ext_plot_f1": pl_f1}
        print(f"{nm:28s} | {acc:8.2f} | {mf1:8.2f} | {mcc:7.4f} | {pl_f1:7.1f}")

    out = {
        "n_labeled": len(labeled),
        "n_valid_dual": len(valid),
        "n_ext_skipped": n_skip_ext,
        "external_annotator": valid[0].get("external_annotator", ""),
        "reliability": {
            "vs_agreed": {"acc": ag_acc, "kappa": ag_k, "kappa_ci95": ag_k_ci, "nonwater_kw": nw_kw, "per_class_kappa": pc_k},
            "vs_pass1": {"acc": acc_a1, "kappa": k_a1},
            "vs_pass2": {"acc": acc_a2, "kappa": k_a2},
        },
        "models_on_external": model_res,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved external audit report -> {OUT_JSON}")


if __name__ == "__main__":
    main()
