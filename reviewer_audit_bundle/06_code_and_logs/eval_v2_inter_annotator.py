"""
Inter-Annotator Reliability Study (Mounika A1 vs. Prof. G. Shobana A2, n = 1,132)
and Model Stratification on Unanimous Consensus (n = 834) vs. Boundary-Contested Tiles.

Outputs:
  - eval/logs/v2_inter_annotator_kappa.json
"""

import os
import csv
import json
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    cohen_kappa_score,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
)

MANIFEST = os.path.join("dataset", "manifest.csv")
INDEX_JSON = os.path.join("eval", "logs", "ap_v2_benchmark_index.json")
FT_JSON = os.path.join("eval", "logs", "v2_finetuned_spatial_loro.json")
EMB_CACHE = os.path.join("eval", "logs", "v2_frozen_emb_cache.npz")
STATS_JSON = os.path.join("eval", "logs", "v2_fusion_stats_latency.json")
OUT_JSON = os.path.join("eval", "logs", "v2_inter_annotator_kappa.json")

CLASSES = ("OPEN_AGR", "PLOTTED_LAYOUT", "SPARSE_BUILT", "DENSE_URBAN", "WATER_WETLAND")
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}


def main():
    rows = {r["tile_id"]: r for r in csv.DictReader(open(MANIFEST, encoding="utf-8"))}
    idx = json.load(open(INDEX_JSON, encoding="utf-8"))
    ft = json.load(open(FT_JSON, encoding="utf-8"))
    emb = np.load(EMB_CACHE)
    stats = json.load(open(STATS_JSON, encoding="utf-8"))
    tiles = idx["tiles"]

    a1_list, a2_list, valid_pos = [], [], []
    ord_a1, ord_a2 = [], []
    for pos, t in enumerate(tiles):
        r = rows[t["tile_id"]]
        l1, l2 = r.get("label_a1", ""), r.get("label_a2", "")
        if l1 in CLASSES and l2 in CLASSES:
            a1_list.append(CLASS_TO_IDX[l1])
            a2_list.append(CLASS_TO_IDX[l2])
            valid_pos.append(pos)
            if l1 != "WATER_WETLAND" and l2 != "WATER_WETLAND":
                ord_a1.append(CLASS_TO_IDX[l1])
                ord_a2.append(CLASS_TO_IDX[l2])

    a1_arr = np.array(a1_list, dtype=np.int64)
    a2_arr = np.array(a2_list, dtype=np.int64)
    valid_pos = np.array(valid_pos, dtype=np.int64)

    # Also compute agreement across all 1,132 rows including SKIPPED
    all_agree_with_skip = sum(1 for r in rows.values() if r.get("label_a1") == r.get("label_a2"))
    # Include tiles where either annotated SKIPPED among valid/valid or skipped pairs
    kap_5cls = cohen_kappa_score(a1_arr, a2_arr)
    kap_4ord_quad = cohen_kappa_score(ord_a1, ord_a2, weights="quadratic")
    kap_4ord_lin = cohen_kappa_score(ord_a1, ord_a2, weights="linear")

    cm_a1_a2 = confusion_matrix(a1_arr, a2_arr, labels=list(range(len(CLASSES))))
    per_class_kappa = {}
    for i, c in enumerate(CLASSES):
        per_class_kappa[c] = {
            "a1_count": int(np.sum(a1_arr == i)),
            "a2_count": int(np.sum(a2_arr == i)),
            "agree_count": int(np.sum((a1_arr == i) & (a2_arr == i))),
            "kappa_ovr": round(float(cohen_kappa_score(a1_arr == i, a2_arr == i)), 4),
        }

    agree_mask = a1_arr == a2_arr
    disagree_mask = ~agree_mask
    consensus_pos = valid_pos[agree_mask]
    contested_pos = valid_pos[disagree_mask]

    # Reconstruct OOF predictions from fine-tuned JSON & linear baselines
    from eval.eval_v2_fusion_and_stats import reconstruct_linear_preds, eval_nested_fusion
    from sklearn.ensemble import HistGradientBoostingClassifier

    y = emb["y"]
    folds = emb["folds"]
    wc = emb["wc"]
    dem = emb["dem"]
    wc_dem = np.hstack([wc, dem])

    swin_p = np.array(ft["oof_probs"]["swin_t"], dtype=np.float32)
    cnx_p = np.array(ft["oof_probs"]["convnext_tiny"], dtype=np.float32)
    eff_p = np.array(ft["oof_probs"]["efficientnet_b0"], dtype=np.float32)
    dual_p = 0.5 * swin_p + 0.5 * cnx_p
    eps = 1e-4
    multi_p = eval_nested_fusion(np.hstack([np.log(np.clip(swin_p, eps, 1.0)), np.log(np.clip(cnx_p, eps, 1.0)), wc_dem]), y, folds)
    exg_p = reconstruct_linear_preds(emb["exg6"], y, folds, normalize_l2=False)
    wc_p = reconstruct_linear_preds(wc, y, folds, normalize_l2=False)
    fr_swin_p = reconstruct_linear_preds(emb["swin"], y, folds, normalize_l2=True)

    wcdem_p = np.zeros_like(swin_p)
    for test_f in range(5):
        val_f = (test_f + 1) % 5
        tr, va, te = (folds != test_f) & (folds != val_f), folds == val_f, folds == test_f
        best_d, best_f1 = 3, -1.0
        for d in (2, 3, 4, 6):
            clf = HistGradientBoostingClassifier(max_depth=d, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
            clf.fit(wc_dem[tr], y[tr])
            f1 = f1_score(y[va], clf.predict(wc_dem[va]), average="macro", zero_division=0)
            if f1 > best_f1:
                best_f1, best_d = f1, d
        clf_f = HistGradientBoostingClassifier(max_depth=best_d, max_iter=120, learning_rate=0.06, class_weight="balanced", random_state=42)
        clf_f.fit(wc_dem[folds != test_f], y[folds != test_f])
        wcdem_p[te] = clf_f.predict_proba(wc_dem[te])

    eval_models = {
        "ExG+Grad (6-feat)": exg_p.argmax(axis=1),
        "ESA WorldCover 10m": wc_p.argmax(axis=1),
        "WorldCover+CopDEM": wcdem_p.argmax(axis=1),
        "Frozen Swin-Tiny": fr_swin_p.argmax(axis=1),
        "EfficientNet-B0 (FT)": eff_p.argmax(axis=1),
        "ConvNeXt-Tiny (FT)": cnx_p.argmax(axis=1),
        "Swin-Tiny (FT)": swin_p.argmax(axis=1),
        "Dual-Backbone (Swin+ConvNeXt)": dual_p.argmax(axis=1),
        "Multimodal (Vision+WC+DEM)": multi_p.argmax(axis=1),
    }

    consensus_metrics = {}
    print(f"\n=== INTER-ANNOTATOR RELIABILITY (Mounika vs. Prof. G. Shobana, n_valid={len(valid_pos)}) ===")
    print(f"5-Class Agreement: {int(np.sum(agree_mask))}/{len(valid_pos)} = {np.mean(agree_mask)*100:.2f}% | Unweighted kappa = {kap_5cls:.4f}")
    print(f"4-Class Ordinal Density (n={len(ord_a1)}): linear kappa_w = {kap_4ord_lin:.4f} | quadratic kappa_w = {kap_4ord_quad:.4f}")
    print(f"Consensus Subset n={len(consensus_pos)} | Contested Boundary Subset n={len(contested_pos)}")
    print("\n--- PER-CLASS COUNT & ONE-VS-REST KAPPA (n = 1,124 dual-valid) ---")
    for c, stats_c in per_class_kappa.items():
        print(f"{c:15s}: A1={stats_c['a1_count']:3d} | A2={stats_c['a2_count']:3d} | Agree={stats_c['agree_count']:3d} | kappa_ovr={stats_c['kappa_ovr']:.4f}")
    print("Confusion Matrix A1 (rows) vs A2 (cols):")
    print(cm_a1_a2)

    print("\n--- PERFORMANCE ON UNANIMOUS DUAL-ANNOTATOR CONSENSUS (n = 834) vs FULL (n = 1,126) vs A2-ONLY ---")
    for name, yp in eval_models.items():
        acc_c = accuracy_score(y[consensus_pos], yp[consensus_pos]) * 100
        mf1_c = f1_score(y[consensus_pos], yp[consensus_pos], average="macro", zero_division=0) * 100
        mcc_c = matthews_corrcoef(y[consensus_pos], yp[consensus_pos])
        # Agreement with Annotator 2 (Shobana) directly across all 1,124 dual-valid tiles!
        acc_a2 = accuracy_score(a2_arr, yp[valid_pos]) * 100
        # On contested subset, how often model picks A1 vs A2 vs other
        pick_a1 = np.mean(yp[contested_pos] == a1_arr[disagree_mask]) * 100
        pick_a2 = np.mean(yp[contested_pos] == a2_arr[disagree_mask]) * 100
        consensus_metrics[name] = {
            "consensus_n": int(len(consensus_pos)),
            "consensus_acc": round(float(acc_c), 2),
            "consensus_macro_f1": round(float(mf1_c), 2),
            "consensus_mcc": round(float(mcc_c), 4),
            "agreement_with_a2_pct": round(float(acc_a2), 2),
            "contested_pick_a1_pct": round(float(pick_a1), 2),
            "contested_pick_a2_pct": round(float(pick_a2), 2),
        }
        print(f"{name:30s} | Consensus (834): Acc={acc_c:5.2f}% MF1={mf1_c:5.2f}% MCC={mcc_c:.4f} | Match A2={acc_a2:5.2f}% | Contested A1/A2={pick_a1:4.1f}%/{pick_a2:4.1f}%")

    out = {
        "n_total": len(rows),
        "n_dual_valid_classes": int(len(valid_pos)),
        "exact_agree_valid": int(np.sum(agree_mask)),
        "exact_agree_pct": round(float(np.mean(agree_mask) * 100), 2),
        "cohen_kappa_5cls": round(float(kap_5cls), 4),
        "n_ordinal_4cls": int(len(ord_a1)),
        "kappa_linear_4cls": round(float(kap_4ord_lin), 4),
        "kappa_quad_4cls": round(float(kap_4ord_quad), 4),
        "contested_n": int(len(contested_pos)),
        "per_class_kappa": per_class_kappa,
        "confusion_matrix_a1_rows_a2_cols": cm_a1_a2.tolist(),
        "model_consensus_metrics": consensus_metrics,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved -> {OUT_JSON}")


if __name__ == "__main__":
    main()
