"""
Colab T4 GPU Training & Evaluation Pipeline for AP 5-Class Land-Use Benchmark (n = 1,126).

Optimized with:
  - One-time 224x224 uint8 tensor pre-decode (~169 MB RAM -> ~15-20x faster than disk PIL loops, ~8-10 min total on T4)
  - CUDA AMP mixed precision (GradScaler + autocast)
  - Incremental JSON + checkpoint saving after every architecture & LORO stage (never loses work on disconnect)
  - Per-backbone inner validation LR selection on Fold 0 (lr in {1e-4, 3e-4})
  - Full 5-Fold Spatial-Block CV across 6 architectures (ConvNeXt-Tiny, Swin-Tiny, EfficientNet-B0, DenseNet-121, ResNet-18, YOLOv8n-cls)
  - 3-Seed (42, 43, 44) 6-Region Unseen-City LORO CV with spatial-block internal validation splits

Usage on Colab T4:
  !python dataset/train_v2_spatial_cv.py --epochs 15 --seed 42
"""

import os
import json
import time
import copy
import shutil
import random
import argparse
import numpy as np
from PIL import Image

import torch
import torch.nn as nn
from torchvision import models
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    matthews_corrcoef,
    confusion_matrix,
)

INDEX_JSON = os.path.join("eval", "logs", "ap_v2_benchmark_index.json")
OUT_JSON = os.path.join("eval", "logs", "v2_finetuned_spatial_loro.json")
DEPLOY_WEIGHTS = os.path.join("python_ml", "landuse_v2_5cls.pth")

CLASSES = ("OPEN_AGR", "PLOTTED_LAYOUT", "SPARSE_BUILT", "DENSE_URBAN", "WATER_WETLAND")
NUM_CLASSES = len(CLASSES)
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}

IMAGENET_MEAN = torch.tensor([0.485, 0.456, 0.406], dtype=torch.float32).view(1, 3, 1, 1)
IMAGENET_STD = torch.tensor([0.229, 0.224, 0.225], dtype=torch.float32).view(1, 3, 1, 1)


def set_seed(seed: int):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def preload_all_images_uint8(tiles, size=224):
    """Decodes and resizes all tiles once into a compact (N, 3, 224, 224) uint8 tensor (~169 MB)."""
    t0 = time.time()
    n = len(tiles)
    arr = np.empty((n, 3, size, size), dtype=np.uint8)
    for i, t in enumerate(tiles):
        im = Image.open(os.path.join("dataset", t["image_path"])).convert("RGB").resize((size, size), Image.BILINEAR)
        arr[i] = np.transpose(np.asarray(im, dtype=np.uint8), (2, 0, 1))
    tensor = torch.from_numpy(arr)
    print(f"Preloaded {n} tiles into RAM tensor {tuple(tensor.shape)} ({tensor.numel()/1e6:.1f} MB) in {time.time()-t0:.1f}s", flush=True)
    return tensor


def augment_and_normalize(xb_u8, device, train=False):
    """Moves batch to GPU/CPU and applies fast vectorized H/V flips, 90-deg rot, mild jitter, and ImageNet norm."""
    x = xb_u8.to(device, non_blocking=True).float().div_(255.0)
    if train:
        if random.random() < 0.5:
            x = torch.flip(x, dims=[3])
        if random.random() < 0.5:
            x = torch.flip(x, dims=[2])
        k = random.randint(0, 3)
        if k > 0:
            x = torch.rot90(x, k, dims=[2, 3])
        # Mild brightness / contrast jitter per batch
        b_shift = random.uniform(-0.08, 0.08)
        c_scale = random.uniform(0.88, 1.12)
        x = ((x - 0.5) * c_scale + 0.5 + b_shift).clamp_(0.0, 1.0)
    mean = IMAGENET_MEAN.to(device)
    std = IMAGENET_STD.to(device)
    return (x - mean) / std


def build_backbone(arch: str, num_classes: int = NUM_CLASSES):
    if arch == "efficientnet_b0":
        m = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT)
        m.classifier[1] = nn.Linear(m.classifier[1].in_features, num_classes)
        return m
    if arch == "resnet18":
        m = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
        m.fc = nn.Linear(m.fc.in_features, num_classes)
        return m
    if arch == "densenet121":
        m = models.densenet121(weights=models.DenseNet121_Weights.DEFAULT)
        m.classifier = nn.Linear(m.classifier.in_features, num_classes)
        return m
    if arch == "convnext_tiny":
        m = models.convnext_tiny(weights=models.ConvNeXt_Tiny_Weights.DEFAULT)
        m.classifier[2] = nn.Linear(m.classifier[2].in_features, num_classes)
        return m
    if arch == "swin_t":
        m = models.swin_t(weights=models.Swin_T_Weights.DEFAULT)
        m.head = nn.Linear(m.head.in_features, num_classes)
        return m
    raise ValueError(f"Unknown arch: {arch}")


@torch.no_grad()
def predict_probs_cached(model, imgs_u8, y_all, idx, device, batch_size=64):
    model.eval()
    probs, ys = [], []
    use_amp = device.type == "cuda"
    for s in range(0, len(idx), batch_size):
        sub = idx[s:s + batch_size]
        x = augment_and_normalize(imgs_u8[sub], device, train=False)
        with torch.amp.autocast("cuda", enabled=use_amp):
            logits = model(x)
        probs.append(torch.softmax(logits.float(), dim=1).cpu().numpy())
        ys.append(y_all[sub])
    return np.vstack(probs), np.concatenate(ys)


def train_and_eval_split(arch, imgs_u8, y_all, tr_idx, va_idx, te_idx, device, lr=3e-4, epochs=15, seed=42, batch_size=32):
    set_seed(seed)
    tr_labels = y_all[tr_idx]
    counts = np.bincount(tr_labels, minlength=NUM_CLASSES).astype(np.float32)
    weights = counts.sum() / (NUM_CLASSES * np.maximum(counts, 1.0))
    criterion = nn.CrossEntropyLoss(weight=torch.tensor(weights, device=device), label_smoothing=0.05)

    model = build_backbone(arch).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-2)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs, eta_min=1e-6)
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    best_f1 = -1.0
    best_state = None
    best_epoch = 0
    tr_idx_np = np.array(tr_idx, dtype=np.int64)
    y_tr_t = torch.from_numpy(y_all)

    for ep in range(1, epochs + 1):
        model.train()
        perm = np.random.permutation(tr_idx_np)
        for s in range(0, len(perm), batch_size):
            sub = perm[s:s + batch_size]
            x = augment_and_normalize(imgs_u8[sub], device, train=True)
            yb = y_tr_t[sub].to(device, non_blocking=True)
            opt.zero_grad()
            with torch.amp.autocast("cuda", enabled=use_amp):
                loss = criterion(model(x), yb)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
        sched.step()

        va_probs, va_y = predict_probs_cached(model, imgs_u8, y_all, va_idx, device)
        va_f1 = float(f1_score(va_y, va_probs.argmax(axis=1), average="macro", zero_division=0))
        if va_f1 >= best_f1:
            best_f1 = va_f1
            best_state = copy.deepcopy(model.state_dict())
            best_epoch = ep

    model.load_state_dict(best_state)
    te_probs, _ = predict_probs_cached(model, imgs_u8, y_all, te_idx, device)
    return te_probs, best_f1, best_epoch, best_state


def eval_yolo_split(tiles, tr_idx, va_idx, te_idx, epochs=25, seed=42):
    """Unified YOLOv8n-cls split evaluation using Ultralytics cls directory layout."""
    from ultralytics import YOLO
    set_seed(seed)
    tmp_dir = os.path.join("dataset", "_tmp_yolo5cls")
    if os.path.exists(tmp_dir):
        shutil.rmtree(tmp_dir)
    for sp, idxs in (("train", tr_idx), ("val", va_idx)):
        for c in CLASSES:
            os.makedirs(os.path.join(tmp_dir, sp, c), exist_ok=True)
        for i in idxs:
            t = tiles[i]
            src = os.path.join("dataset", t["image_path"])
            dst = os.path.join(tmp_dir, sp, t["label_v2"], f"{t['tile_id']}.jpg")
            shutil.copy2(src, dst)

    model = YOLO("yolov8n-cls.pt")
    model.train(
        data=tmp_dir,
        epochs=epochs,
        imgsz=224,
        batch=32,
        seed=seed,
        lr0=1e-3,
        cos_lr=True,
        verbose=False,
        project="_tmp_runs_v2",
        name="yolo",
        exist_ok=True,
    )
    best_pt = os.path.join("_tmp_runs_v2", "yolo", "weights", "best.pt")
    best_model = YOLO(best_pt) if os.path.exists(best_pt) else model
    names_map = best_model.names
    yolo_to_cls_idx = [next(k for k, v in names_map.items() if v == cname) for cname in CLASSES]

    probs = []
    for i in te_idx:
        res = best_model.predict(os.path.join("dataset", tiles[i]["image_path"]), imgsz=224, verbose=False)[0]
        p_raw = res.probs.data.cpu().numpy()
        probs.append([float(p_raw[j]) for j in yolo_to_cls_idx])

    shutil.rmtree(tmp_dir, ignore_errors=True)
    shutil.rmtree("_tmp_runs_v2", ignore_errors=True)
    return np.array(probs, dtype=np.float32)


def summarize_oof(y_true, oof_probs):
    y_pred = oof_probs.argmax(axis=1)
    acc = accuracy_score(y_true, y_pred)
    bal = balanced_accuracy_score(y_true, y_pred)
    mf1 = f1_score(y_true, y_pred, average="macro", zero_division=0)
    wf1 = f1_score(y_true, y_pred, average="weighted", zero_division=0)
    mcc = matthews_corrcoef(y_true, y_pred)
    per_f1 = f1_score(y_true, y_pred, average=None, labels=list(range(NUM_CLASSES)), zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=list(range(NUM_CLASSES)))

    rng = np.random.default_rng(42)
    n = len(y_true)
    accs, mf1s = [], []
    for _ in range(2000):
        idx = rng.integers(0, n, size=n)
        accs.append(float(np.mean(y_true[idx] == y_pred[idx])) * 100.0)
        mf1s.append(float(f1_score(y_true[idx], y_pred[idx], average="macro", zero_division=0)) * 100.0)

    return {
        "acc": round(float(acc) * 100, 2),
        "bal_acc": round(float(bal) * 100, 2),
        "macro_f1": round(float(mf1) * 100, 2),
        "weighted_f1": round(float(wf1) * 100, 2),
        "mcc": round(float(mcc), 4),
        "per_class_f1": {CLASSES[i]: round(float(per_f1[i]) * 100, 2) for i in range(NUM_CLASSES)},
        "cm": cm.tolist(),
        "acc_ci95": [round(float(np.percentile(accs, 2.5)), 2), round(float(np.percentile(accs, 97.5)), 2)],
        "macro_f1_ci95": [round(float(np.percentile(mf1s, 2.5)), 2), round(float(np.percentile(mf1s, 97.5)), 2)],
    }


def save_progress(all_out, out_json=OUT_JSON):
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(all_out, f, indent=2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--agreed", action="store_true", help="Train on adjudicated agreed labels (ap_v2_agreed_index.json).")
    parser.add_argument("--legacy-fold1-lr", action="store_true", help="Reproduce legacy historical LR selection on Fold 1 val instead of nested per-fold LR.")
    args = parser.parse_args()

    idx_json = os.path.join("eval", "logs", "ap_v2_agreed_index.json") if args.agreed else INDEX_JSON
    out_json = os.path.join("eval", "logs", "v2_agreed_finetuned_spatial_loro.json") if args.agreed else OUT_JSON
    deploy_weights = os.path.join("python_ml", "landuse_v2_agreed_5cls.pth") if args.agreed else DEPLOY_WEIGHTS
    wt_tag = "_agreed_5cls" if args.agreed else "_ap_5cls"

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device} | agreed={args.agreed}", flush=True)

    with open(idx_json, "r", encoding="utf-8") as f:
        idx_data = json.load(f)
    tiles = idx_data["tiles"]
    n = len(tiles)
    y_all = np.array([CLASS_TO_IDX[t["label_v2"]] for t in tiles], dtype=np.int64)
    folds = np.array([int(t["spatial_fold"]) for t in tiles], dtype=np.int64)
    macro_regs = np.array([t["macro_region"] for t in tiles])

    imgs_u8 = preload_all_images_uint8(tiles, size=224)
    torch_arches = ["convnext_tiny", "swin_t", "efficientnet_b0", "densenet121", "resnet18"]

    # Load existing partial JSON if resuming on same runtime
    if os.path.exists(out_json):
        with open(out_json, "r", encoding="utf-8") as f:
            all_out = json.load(f)
        print(f"Resuming existing progress from {out_json} (done spatial: {list(all_out.get('spatial_5fold', {}).keys())})", flush=True)
    else:
        all_out = {"n_tiles": n, "classes": list(CLASSES), "tuned_lr": {}, "spatial_5fold": {}, "loro_3seed": {}, "oof_probs": {}}

    # 1. Optional legacy LR selection on Fold-1 val (deprecated; leaks Fold 1 into outer Folds 1..4)
    if args.legacy_fold1_lr:
        tr0 = np.where((folds != 0) & (folds != 1))[0]
        va0 = np.where(folds == 1)[0]
        te0 = np.where(folds == 0)[0]
        for arch in torch_arches:
            if arch in all_out["tuned_lr"]:
                continue
            best_lr, best_vf1 = 3e-4, -1.0
            for lr_cand in (1e-4, 3e-4):
                _, vf1, ep, _ = train_and_eval_split(arch, imgs_u8, y_all, tr0, va0, te0, device, lr=lr_cand, epochs=args.epochs, seed=args.seed)
                print(f"  [Legacy LR Tune {arch:15s} lr={lr_cand:.0e}] inner val_f1={vf1:.4f} (ep={ep})", flush=True)
                if vf1 > best_vf1:
                    best_vf1, best_lr = vf1, lr_cand
            all_out["tuned_lr"][arch] = best_lr
            save_progress(all_out, out_json)

    # 2. Full 5-Fold Spatial-Block CV across 5 PyTorch models (nested per-fold LR tuning by default)
    for arch in torch_arches:
        if arch in all_out["spatial_5fold"]:
            continue
        t0 = time.time()
        oof_probs = np.zeros((n, NUM_CLASSES), dtype=np.float32)
        fold_f1s = []
        fold_lrs = []
        fold0_state = None
        for test_f in range(5):
            val_f = (test_f + 1) % 5
            tr_idx = np.where((folds != test_f) & (folds != val_f))[0]
            va_idx = np.where(folds == val_f)[0]
            te_idx = np.where(folds == test_f)[0]
            if args.legacy_fold1_lr:
                lr = all_out["tuned_lr"][arch]
                te_probs, vf1, ep, st = train_and_eval_split(arch, imgs_u8, y_all, tr_idx, va_idx, te_idx, device, lr=lr, epochs=args.epochs, seed=args.seed + test_f)
            else:
                best_lr, best_vf1, best_probs, best_ep, best_st = 1e-4, -1.0, None, 0, None
                for lr_cand in (1e-4, 3e-4):
                    cp, cvf1, cep, cst = train_and_eval_split(arch, imgs_u8, y_all, tr_idx, va_idx, te_idx, device, lr=lr_cand, epochs=args.epochs, seed=args.seed + test_f)
                    if cvf1 > best_vf1:
                        best_lr, best_vf1, best_probs, best_ep, best_st = lr_cand, cvf1, cp, cep, cst
                lr, te_probs, vf1, ep, st = best_lr, best_probs, best_vf1, best_ep, best_st
            fold_lrs.append(lr)
            oof_probs[te_idx] = te_probs
            f1_te = float(f1_score(y_all[te_idx], te_probs.argmax(axis=1), average="macro", zero_division=0)) * 100.0
            fold_f1s.append(round(f1_te, 2))
            if test_f == 0:
                fold0_state = st
            print(f"  [{arch} | fold {test_f} lr={lr:.0e}] val_f1={vf1:.4f} ep={ep} test_macroF1={f1_te:.2f}%", flush=True)

        summary = summarize_oof(y_all, oof_probs)
        summary["fold_macro_f1"] = fold_f1s
        summary["fold_lrs"] = fold_lrs
        summary["fold_macro_f1_mean_sd"] = [round(float(np.mean(fold_f1s)), 2), round(float(np.std(fold_f1s, ddof=1)), 2)]
        summary["elapsed_s"] = round(time.time() - t0, 1)
        all_out["tuned_lr"][arch] = fold_lrs[0] if not args.legacy_fold1_lr else all_out["tuned_lr"][arch]
        all_out["spatial_5fold"][arch] = summary
        all_out["oof_probs"][arch] = oof_probs.tolist()
        print(f"=== {arch}: Acc={summary['acc']}% Bal={summary['bal_acc']}% MacroF1={summary['macro_f1']}% MCC={summary['mcc']} ({summary['elapsed_s']}s) ===", flush=True)

        if arch in ("convnext_tiny", "swin_t", "efficientnet_b0") and fold0_state is not None:
            os.makedirs("python_ml", exist_ok=True)
            torch.save({"arch": arch, "classes": list(CLASSES), "state_dict": fold0_state}, os.path.join("python_ml", f"{arch}{wt_tag}.pth"))
        save_progress(all_out, out_json)

    # YOLOv8n-cls across identical 5 spatial folds
    if "yolov8n_cls" not in all_out["spatial_5fold"]:
        t0 = time.time()
        oof_yolo = np.zeros((n, NUM_CLASSES), dtype=np.float32)
        y_fold_f1s = []
        for test_f in range(5):
            val_f = (test_f + 1) % 5
            tr_idx = np.where((folds != test_f) & (folds != val_f))[0]
            va_idx = np.where(folds == val_f)[0]
            te_idx = np.where(folds == test_f)[0]
            yp = eval_yolo_split(tiles, tr_idx, va_idx, te_idx, epochs=25, seed=args.seed + test_f)
            oof_yolo[te_idx] = yp
            f1_te = float(f1_score(y_all[te_idx], yp.argmax(axis=1), average="macro", zero_division=0)) * 100.0
            y_fold_f1s.append(round(f1_te, 2))
            print(f"  [yolov8n_cls | fold {test_f}] test_macroF1={f1_te:.2f}%", flush=True)
        y_summary = summarize_oof(y_all, oof_yolo)
        y_summary["fold_macro_f1"] = y_fold_f1s
        y_summary["fold_macro_f1_mean_sd"] = [round(float(np.mean(y_fold_f1s)), 2), round(float(np.std(y_fold_f1s, ddof=1)), 2)]
        y_summary["elapsed_s"] = round(time.time() - t0, 1)
        all_out["spatial_5fold"]["yolov8n_cls"] = y_summary
        all_out["oof_probs"]["yolov8n_cls"] = oof_yolo.tolist()
        save_progress(all_out, out_json)

    # 3. 3-Seed (42, 43, 44) 6-Region Unseen-City LORO for top 3 PyTorch architectures
    loro_arches = sorted([a for a in torch_arches], key=lambda a: all_out["spatial_5fold"][a]["macro_f1"], reverse=True)[:3]
    if "efficientnet_b0" not in loro_arches:
        loro_arches.append("efficientnet_b0")
    unique_regs = sorted(set(macro_regs))
    for arch in loro_arches:
        if arch in all_out["loro_3seed"]:
            continue
        t_arch = time.time()
        lr = all_out["tuned_lr"][arch]
        seed_runs = []
        per_reg_f1 = {rg: [] for rg in unique_regs}
        for sd in (42, 43, 44):
            oof_l = np.zeros((n, NUM_CLASSES), dtype=np.float32)
            for rg in unique_regs:
                te_idx = np.where(macro_regs == rg)[0]
                pool_idx = np.where(macro_regs != rg)[0]
                pool_blocks = sorted({tiles[i]["spatial_block"] for i in pool_idx})
                rng = np.random.default_rng(sd)
                val_blocks = set(rng.choice(pool_blocks, size=max(2, int(round(0.15 * len(pool_blocks)))), replace=False))
                tr_idx = np.array([i for i in pool_idx if tiles[i]["spatial_block"] not in val_blocks])
                va_idx = np.array([i for i in pool_idx if tiles[i]["spatial_block"] in val_blocks])
                lp, _, _, _ = train_and_eval_split(arch, imgs_u8, y_all, tr_idx, va_idx, te_idx, device, lr=lr, epochs=args.epochs, seed=sd)
                oof_l[te_idx] = lp
                rf1 = float(f1_score(y_all[te_idx], lp.argmax(axis=1), average="macro", zero_division=0)) * 100.0
                per_reg_f1[rg].append(round(rf1, 2))
            sd_sum = summarize_oof(y_all, oof_l)
            seed_runs.append(sd_sum)
            print(f"  [LORO {arch} seed={sd}] OOF Acc={sd_sum['acc']}% MacroF1={sd_sum['macro_f1']}%", flush=True)
        all_out["loro_3seed"][arch] = {
            "macro_f1_mean_sd": [round(float(np.mean([s["macro_f1"] for s in seed_runs])), 2), round(float(np.std([s["macro_f1"] for s in seed_runs], ddof=1)), 2)],
            "acc_mean_sd": [round(float(np.mean([s["acc"] for s in seed_runs])), 2), round(float(np.std([s["acc"] for s in seed_runs], ddof=1)), 2)],
            "bal_acc_mean_sd": [round(float(np.mean([s["bal_acc"] for s in seed_runs])), 2), round(float(np.std([s["bal_acc"] for s in seed_runs], ddof=1)), 2)],
            "by_region_f1": {rg: [round(float(np.mean(v)), 2), round(float(np.std(v, ddof=1)), 2)] for rg, v in per_reg_f1.items()},
            "elapsed_s": round(time.time() - t_arch, 1),
        }
        save_progress(all_out, out_json)
        print(f"=== LORO 3-Seed {arch}: {all_out['loro_3seed'][arch]} ===", flush=True)

    best_arch = max([a for a in torch_arches], key=lambda a: all_out["spatial_5fold"][a]["macro_f1"])
    best_src = os.path.join("python_ml", f"{best_arch}{wt_tag}.pth")
    if os.path.exists(best_src):
        shutil.copy2(best_src, deploy_weights)
    all_out["best_deploy_arch"] = best_arch
    save_progress(all_out, out_json)
    print(f"DONE! Saved all fine-tuned spatial CV + 3-seed LORO results -> {out_json} (best_deploy_arch={best_arch})", flush=True)


if __name__ == "__main__":
    main()
