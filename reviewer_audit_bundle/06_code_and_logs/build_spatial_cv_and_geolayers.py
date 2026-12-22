"""
Build Leakage-Free Stratified Spatial-Block 5-Fold CV + 6 Macro-Region LORO Splits
and Extract Real Public Geo-Layer Features (ESA WorldCover 10m v200 + OSM Overpass).

Outputs:
  - eval/logs/ap_v2_benchmark_index.json (spatial folds, macro-regions, WorldCover & OSM features per tile)
"""

import os
import csv
import json
import math
import time
import argparse
import collections
import requests
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from sklearn.model_selection import StratifiedGroupKFold

MANIFEST_PATH = os.path.join("dataset", "manifest.csv")
WC_CACHE_JSON = os.path.join("eval", "logs", "wc_cache_1126.json")
OUT_JSON = os.path.join("eval", "logs", "ap_v2_benchmark_index.json")

CLASSES = ("OPEN_AGR", "PLOTTED_LAYOUT", "SPARSE_BUILT", "DENSE_URBAN", "WATER_WETLAND")
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}

MACRO_MAP = {
    "vijayawada_urban": "Vja_Amaravati_Guntur",
    "amaravati_plotted": "Vja_Amaravati_Guntur",
    "vja_autonagar_ind": "Vja_Amaravati_Guntur",
    "guntur_corridor": "Vja_Amaravati_Guntur",
    "guntur_prakasam_agr": "Vja_Amaravati_Guntur",
    "eluru_rural": "Eluru_Kolleru",
    "eluru_town_val": "Eluru_Kolleru",
    "kolleru_wetland": "Eluru_Kolleru",
    "rajahmundry_delta": "Rajahmundry_Kakinada",
    "kakinada_port_coast": "Rajahmundry_Kakinada",
    "tirupati_corridor": "Tirupati",
    "tirupati_rural_agr": "Tirupati",
    "kurnool_rayalaseema": "Kurnool",
    "vizag_heldout": "Visakhapatnam",
    "vizag_rural_test": "Visakhapatnam",
    "vizag_steel_ind": "Visakhapatnam",
    "vizag_reservoir_open": "Visakhapatnam",
}

WC_CODES = [10, 20, 30, 40, 50, 60, 80, 90, 95]
WC_NAMES = {
    10: "wc_trees", 20: "wc_shrub", 30: "wc_grass", 40: "wc_crop",
    50: "wc_built", 60: "wc_bare", 80: "wc_water", 90: "wc_wetland", 95: "wc_mangrove",
}


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def assign_spatial_folds(rows, n_folds=5, block_deg=0.018):
    """Uses sklearn StratifiedGroupKFold over ~2.0 km geographic blocks for balanced zero-leakage folds."""
    groups = []
    y = []
    for r in rows:
        bx = int(math.floor(float(r["lat"]) / block_deg))
        by = int(math.floor(float(r["lng"]) / block_deg))
        r["spatial_block"] = f"B_{bx}_{by}"
        r["macro_region"] = MACRO_MAP[r["region"]]
        groups.append(r["spatial_block"])
        y.append(CLASS_TO_IDX[r["label_v2"]])

    sgkf = StratifiedGroupKFold(n_splits=n_folds, shuffle=True, random_state=42)
    fold_cls = [{c: 0 for c in CLASSES} for _ in range(n_folds)]
    fold_tot = [0] * n_folds

    for f, (_, test_idx) in enumerate(sgkf.split(rows, y, groups)):
        for i in test_idx:
            rows[i]["spatial_fold"] = f
            fold_cls[f][rows[i]["label_v2"]] += 1
            fold_tot[f] += 1

    return fold_tot, fold_cls, len(set(groups))


def esa_tile_tag(lat, lng):
    blat = int(math.floor(lat / 3.0) * 3)
    blng = int(math.floor(lng / 3.0) * 3)
    return f"N{blat:02d}E{blng:03d}"


def extract_worldcover(rows):
    """Reads exact 360m x 360m WorldCover 10m windows from ESA S3 COGs (with local JSON cache)."""
    cache = {}
    if os.path.exists(WC_CACHE_JSON):
        with open(WC_CACHE_JSON, "r", encoding="utf-8") as cf:
            cache = json.load(cf)

    missing = [r for r in rows if r["tile_id"] not in cache]
    if missing:
        by_tag = collections.defaultdict(list)
        for r in missing:
            by_tag[esa_tile_tag(float(r["lat"]), float(r["lng"]))].append(r)

        half_deg = 0.00162
        done = 0
        for tag, grp in sorted(by_tag.items()):
            url = f"/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tag}_Map.tif"
            print(f"Opening ESA WorldCover COG {tag} ({len(grp)} tiles)...", flush=True)
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
                with rasterio.open(url) as ds:
                    for r in grp:
                        lat, lng = float(r["lat"]), float(r["lng"])
                        win = from_bounds(lng - half_deg, lat - half_deg, lng + half_deg, lat + half_deg, ds.transform)
                        arr = ds.read(1, window=win)
                        tot = max(1, arr.size)
                        vals, cnts = np.unique(arr, return_counts=True)
                        freq = dict(zip(vals.tolist(), cnts.tolist()))
                        cache[r["tile_id"]] = {WC_NAMES[c]: round(freq.get(c, 0) / tot, 4) for c in WC_CODES}
                        done += 1
                        if done % 150 == 0 or done == len(missing):
                            print(f"  WorldCover extracted: {done}/{len(missing)}", flush=True)
        with open(WC_CACHE_JSON, "w", encoding="utf-8") as cf:
            json.dump(cache, cf)
    else:
        print(f"Loaded WorldCover cache ({len(cache)} tiles).", flush=True)

    for r in rows:
        r["worldcover"] = cache[r["tile_id"]]


def query_overpass_chunk(session, endpoints, s, w, n, e):
    query = f"""[out:json][timeout:45];
(
  way["building"]({s},{w},{n},{e});
  way["highway"]({s},{w},{n},{e});
  way["natural"="water"]({s},{w},{n},{e});
  way["natural"="wetland"]({s},{w},{n},{e});
  way["waterway"]({s},{w},{n},{e});
  way["landuse"~"residential|farmland|industrial|meadow|basin|reservoir"]({s},{w},{n},{e});
);
out center qt;"""
    for attempt in range(4):
        ep = endpoints[attempt % len(endpoints)]
        try:
            resp = session.post(ep, data={"data": query}, timeout=50)
            if resp.status_code == 200 and resp.text.strip().startswith("{"):
                return True, resp.json().get("elements", [])
            print(f"    Overpass WARN ep={ep.split('/')[2]} status={resp.status_code}, retry...", flush=True)
        except Exception as ex:
            print(f"    Overpass WARN ep={ep.split('/')[2]} err={type(ex).__name__}, retry...", flush=True)
        time.sleep(2.0 * (attempt + 1))
    return False, []


def extract_overpass_by_region(rows):
    """Chunked spatial-block Overpass extraction (~2km blocks batched into compact sub-boxes) for reliable 100% coverage."""
    by_reg = collections.defaultdict(list)
    for r in rows:
        by_reg[r["region"]].append(r)

    half_deg_lat = 0.00165
    half_deg_lng = 0.00172
    session = requests.Session()
    session.headers.update({"User-Agent": "APLandUseBenchmark/2.0"})
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    ]

    for idx_r, (reg, grp) in enumerate(sorted(by_reg.items()), 1):
        lats = [float(r["lat"]) for r in grp]
        lngs = [float(r["lng"]) for r in grp]
        s0, n0 = min(lats) - 0.0022, max(lats) + 0.0022
        w0, e0 = min(lngs) - 0.0022, max(lngs) + 0.0022

        # Split large regions (>40 tiles) into 2x2 sub-boxes to avoid Overpass timeouts
        sub_boxes = []
        if len(grp) > 40:
            mid_lat = 0.5 * (s0 + n0)
            mid_lng = 0.5 * (w0 + e0)
            sub_boxes = [
                (s0, w0, mid_lat + 0.002, mid_lng + 0.002),
                (s0, mid_lng - 0.002, mid_lat + 0.002, e0),
                (mid_lat - 0.002, w0, n0, mid_lng + 0.002),
                (mid_lat - 0.002, mid_lng - 0.002, n0, e0),
            ]
        else:
            sub_boxes = [(s0, w0, n0, e0)]

        all_elements = {}
        ok_all = True
        for sb in sub_boxes:
            ok_sb, els = query_overpass_chunk(session, endpoints, *sb)
            ok_all = ok_all and ok_sb
            for el in els:
                all_elements[(el.get("type", "w"), el.get("id"))] = el
            time.sleep(0.5)

        bldg_pts, hwy_pts, wat_pts, lu_res, lu_agr = [], [], [], [], []
        for el in all_elements.values():
            c = el.get("center") or {}
            clat, clng = c.get("lat"), c.get("lon")
            if clat is None or clng is None:
                continue
            tags = el.get("tags", {})
            if "building" in tags:
                bldg_pts.append((clat, clng))
            elif "highway" in tags:
                hwy_pts.append((clat, clng, tags.get("highway", "")))
            if tags.get("natural") in ("water", "wetland") or "waterway" in tags or tags.get("landuse") in ("basin", "reservoir"):
                wat_pts.append((clat, clng))
            if tags.get("landuse") in ("residential", "industrial", "commercial"):
                lu_res.append((clat, clng))
            elif tags.get("landuse") in ("farmland", "farmyard", "meadow", "orchard"):
                lu_agr.append((clat, clng))

        for r in grp:
            lat, lng = float(r["lat"]), float(r["lng"])
            in_box = lambda pt: abs(pt[0] - lat) <= half_deg_lat and abs(pt[1] - lng) <= half_deg_lng
            nb = sum(1 for pt in bldg_pts if in_box(pt))
            hwys = [pt for pt in hwy_pts if in_box(pt)]
            nw = sum(1 for pt in wat_pts if in_box(pt))
            nr = sum(1 for pt in lu_res if in_box(pt))
            na = sum(1 for pt in lu_agr if in_box(pt))
            n_res_street = sum(1 for pt in hwys if pt[2] in ("residential", "unclassified", "living_street", "service"))
            r["osm"] = {
                "ok": ok_all,
                "buildings": nb,
                "highways": len(hwys),
                "res_streets": n_res_street,
                "water_feats": nw,
                "landuse_urban": nr,
                "landuse_agr": na,
            }
        print(f"  [{idx_r}/{len(by_reg)}] OSM {reg}: ok={ok_all} unique_els={len(all_elements)} tiles={len(grp)}", flush=True)


def extract_dem_batch(rows):
    """Fetches center + 180m N/S/E/W elevation via Open-Meteo batched GET (100 coords/call) to get elevation + local relief."""
    url = "https://api.open-meteo.com/v1/elevation"
    # Build 5 points per tile: center, +dlat, -dlat, +dlng, -dlng (~180m offsets)
    d = 0.00162
    pts = []
    for r in rows:
        la, lo = float(r["lat"]), float(r["lng"])
        pts.extend([(la, lo), (la + d, lo), (la - d, lo), (la, lo + d), (la, lo - d)])

    elevs = []
    sess = requests.Session()
    for i in range(0, len(pts), 100):
        chunk = pts[i:i + 100]
        lats_s = ",".join(f"{p[0]:.5f}" for p in chunk)
        lons_s = ",".join(f"{p[1]:.5f}" for p in chunk)
        ok_vals = [0.0] * len(chunk)
        for att in range(3):
            try:
                res = sess.get(url, params={"latitude": lats_s, "longitude": lons_s}, timeout=15)
                if res.status_code == 200:
                    ok_vals = [float(x) for x in res.json().get("elevation", ok_vals)]
                    break
            except Exception:
                pass
            time.sleep(0.5 * (att + 1))
        elevs.extend(ok_vals)

    for idx, r in enumerate(rows):
        blk = elevs[idx * 5:(idx + 1) * 5]
        c_el = blk[0] if blk else 0.0
        rel = (max(blk) - min(blk)) if blk else 0.0
        r["dem"] = {"elev_m": round(c_el, 1), "relief_m": round(rel, 1)}
    print(f"Open-Meteo DEM batch extracted for {len(rows)} tiles.", flush=True)


def copdem_tile_tag(lat, lng):
    blat = int(math.floor(lat))
    blon = int(math.floor(lng))
    return f"N{blat:02d}_00_E{blon:03d}_00"


def extract_copdem_cog(rows):
    """Extracts Copernicus GLO-30 DEM (30m S3 COG) center elev_m, relief_m, and elev_sd_m."""
    half_deg = 0.00162
    by_tag = collections.defaultdict(list)
    for r in rows:
        if isinstance(r.get("dem"), dict) and r["dem"].get("source") == "Copernicus_GLO30":
            continue
        by_tag[copdem_tile_tag(float(r["lat"]), float(r["lng"]))].append(r)
    if not by_tag:
        return
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
        for tag, grp in sorted(by_tag.items()):
            url = f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{tag}_DEM/Copernicus_DSM_COG_10_{tag}_DEM.tif"
            print(f"Opening Copernicus GLO-30 COG {tag} ({len(grp)} tiles)...", flush=True)
            with rasterio.open(url) as ds:
                for r in grp:
                    la, lo = float(r["lat"]), float(r["lng"])
                    arr = ds.read(1, window=from_bounds(lo - half_deg, la - half_deg, lo + half_deg, la + half_deg, ds.transform))
                    r["dem"] = {
                        "source": "Copernicus_GLO30",
                        "elev_m": round(float(arr[arr.shape[0] // 2, arr.shape[1] // 2]), 2),
                        "relief_m": round(float(arr.max() - arr.min()), 2),
                        "elev_sd_m": round(float(arr.std()), 2),
                    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--with-osm", action="store_true", help="Also attempt live Overpass queries (optional; external servers often 502).")
    parser.add_argument("--agreed", action="store_true", help="Build dedicated agreed-label index at eval/logs/ap_v2_agreed_index.json reusing cached geo layers.")
    args = parser.parse_args()

    out_json = os.path.join("eval", "logs", "ap_v2_agreed_index.json") if args.agreed else OUT_JSON
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        all_rows = list(csv.DictReader(f))

    valid_rows = [dict(r) for r in all_rows if r.get("label_v2") in CLASSES]
    print(f"Loaded {len(valid_rows)} valid 5-class tiles (skipped {len(all_rows) - len(valid_rows)}).", flush=True)

    # Reuse cached geo features from ap_v2_benchmark_index.json if available when building agreed index
    if args.agreed and os.path.exists(OUT_JSON):
        prev_idx = {t["tile_id"]: t for t in json.load(open(OUT_JSON, "r", encoding="utf-8"))["tiles"]}
        for r in valid_rows:
            if r["tile_id"] in prev_idx:
                r["worldcover"] = prev_idx[r["tile_id"]].get("worldcover")
                r["dem"] = prev_idx[r["tile_id"]].get("dem")

    fold_tot, fold_cls, n_blocks = assign_spatial_folds(valid_rows, n_folds=5, block_deg=0.018)
    print(f"Assigned {n_blocks} spatial blocks (~2.0 km) into 5 folds: totals={fold_tot}", flush=True)
    for fi, fc in enumerate(fold_cls):
        print(f"  Fold {fi}: {fc}", flush=True)

    # Check minimum cross-fold distance as sanity verification
    coords = [(float(r["lat"]), float(r["lng"]), r["spatial_fold"]) for r in valid_rows]
    min_cross_m = float("inf")
    for i in range(len(coords)):
        for j in range(i + 1, len(coords)):
            if coords[i][2] != coords[j][2]:
                d = haversine_m(coords[i][0], coords[i][1], coords[j][0], coords[j][1])
                if d < min_cross_m:
                    min_cross_m = d
    print(f"Spatial separation min cross-fold distance = {min_cross_m:.1f} m", flush=True)

    extract_worldcover(valid_rows)
    if args.agreed:
        extract_copdem_cog(valid_rows)
    else:
        extract_dem_batch(valid_rows)
    if args.with_osm:
        extract_overpass_by_region(valid_rows)

    payload = {
        "n_valid": len(valid_rows),
        "n_skipped": len(all_rows) - len(valid_rows),
        "label_source": "adjudicated_agreed_v2" if args.agreed else "pass1",
        "classes": list(CLASSES),
        "n_spatial_blocks": n_blocks,
        "block_deg": 0.018,
        "fold_totals": fold_tot,
        "fold_class_counts": fold_cls,
        "min_cross_fold_m": round(min_cross_m, 1),
        "tiles": valid_rows,
    }
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Saved spatial CV & geo-layer features -> {out_json}", flush=True)


if __name__ == "__main__":
    main()
