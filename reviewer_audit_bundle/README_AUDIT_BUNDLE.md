# Reviewer Reproducibility & Audit Bundle

This bundle provides the label/split manifests, pre-extracted feature tables, frozen ImageNet embedding cache (`v2_agreed_frozen_emb_cache.npz`), spatial-CV/buffer/LORO prediction archives, and evaluation scripts referenced in the manuscript (note: 3-seed fine-tuned LORO per-tile prediction vectors were not archived during Colab execution, so Table VIII reports stored summaries for those three rows).

## Contents
- `01_labels_and_splits/`
  - `manifest.csv`: Original `1,132` rows with tile IDs, regions, GPS/zoom-18 coordinates, `fetch_date`, Pass-1 (`label_a1`), Pass-2 (`label_a2`), Agreed (`label_v2`), and `adjudicator`.
  - `manifest_with_spatial_blocks.csv`: Same `1,132` tiles joined with `macro_region`, `spatial_block_2km` (`0.018°`), `spatial_fold_2km_agreed` (`0..4`), `spatial_block_5km` (`0.045°`), `spatial_fold_5km_agreed`, and `spatial_fold_2km_pass1`.
  - `external_audit_250.csv`: All `250` blind non-author labels (`label_external`).
  - `ap_v2_agreed_index.json`, `ap_v2_benchmark_index.json`: Indexed valid splits (`n = 1,128` Agreed, `n = 1,126` Pass-1).
- `02_features/`
  - `tile_features_agreed_1128.csv`, `tile_features_pass1_1126.csv`: Per-tile raw ESA WorldCover 10m fractions (9 AP classes), Copernicus GLO-30 DEM features (3 features), ExG+Grad (6 features), and extended Spectral+Edge features (12 extra features).
  - `v2_agreed_frozen_emb_cache.npz` (`13.3 MB`): Pre-extracted feature and frozen ImageNet embedding cache across all `n = 1,128` Agreed valid tiles (`y`, `folds`, `wc`, `dem`, `exg6`, `spec18`, `r18`, `eff [1128x1280]`, `convnext [1128x768]`, `swin [1128x768]`), enabling direct offline reproduction of Table VI fixed-`C = 1.0` `2 km` frozen probes (`76.8`, `76.0`, `78.3`), `1.5 km` buffered CV, `5`-seed random-drop controls, `5.0 km` blocks, and Table II/IV/V/VIII/X linear and frozen-probe results.
  - `wc_cache_1126.json`: Cached WorldCover COG values.
- `03_predictions_spatial_cv/`
  - `agreed_oof_pred_classes_1128.csv` and `pass1_oof_pred_classes_1126.csv`: Wide per-tile predicted classes across all Table II models.
  - `probs_agreed/*.csv` and `probs_pass1/*.csv`: Full per-tile 5-class out-of-fold probabilities for recomputing Accuracy, Macro-F1, MCC, ECE, Brier, and per-class F1.
- `04_predictions_buffer_and_5km/`
  - `agreed_2km_cv_fixed_c1_all6_1128.csv`: Fixed-`C = 1.0` / HGBT `d = 3` unbuffered `2 km` spatial-CV per-tile predictions and probabilities for all 6 Table VI models (`66.9`, `71.5`, `76.0`, `76.8`, `76.0`, `78.3`).
  - `agreed_buffer_1500m_preds_1128.csv` (+ `probs_buffer_1500m/`), `agreed_5km_block_preds_1128.csv` (+ `probs_5km_block/`), and `agreed_random_drop_5seed_preds_1128.csv` for all 6 Table VI models.
- `05_predictions_loro/`
  - `agreed_loro_cv_tuned_preds_1128.csv` (+ `probs_loro_agreed_cvtuned/`): Per-tile LORO held-out predictions and probabilities (`held_out_region`) for all 10 non-FT Table VIII models.
  - `shared1125_loro_fixed_c1_preds.csv`: Per-tile `n = 1,125` `C = 1.0` LORO predictions matching Tables IV, IX, and X.
  - `v2_agreed_finetuned_spatial_loro.json`, `v2_finetuned_spatial_loro.json`: Original Colab fine-tuned outputs (`oof_probs` for Spatial-CV + `loro_3seed` region/macro summaries; note that per-tile prediction vectors for the 3-seed FT LORO runs were not archived during Colab execution).
- `06_code_and_logs/`
  - Training (`train_v2_spatial_cv.py`), split/geo-layer builder (`build_spatial_cv_and_geolayers.py`), block-bootstrap + Holm + buffer audit (`eval_reviewer_checks.py`), baseline/LORO evaluation (`eval_v2_baselines.py`), multimodal fusion + ECE/Brier + CPU latency benchmark (`eval_v2_fusion_and_stats.py`), kappa & external audit scripts, and reference JSON logs.

## Location
- Live GitHub path (`main` branch): `https://github.com/chmounikaxyz-ui/land-verification/tree/main/reviewer_audit_bundle`
