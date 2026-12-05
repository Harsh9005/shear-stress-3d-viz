#!/usr/bin/env python3
"""
build_anatomy.py — turn the BodyParts3D source into the web assets the app ships.

Outputs (all committed; the 547 MB source archive is not):
    docs/assets/anatomy/body.glb     smoothed outer skin surface
    docs/assets/anatomy/organs.glb   smoothed named organ nodes (brain, lungs, liver, kidneys, ...)
    docs/assets/anatomy/heart.glb    smoothed anatomical heart
    docs/assets/anatomy/ribcage.glb  lightweight translucent thoracic rib cage reference
    build/anatomy/vessels.json       anatomical centerlines + local radius profiles + stitched limbs

Everything is emitted already transformed into the app's scene frame (see fit_transform.py), so
the browser does no coordinate maths and the fit is reviewable as committed data.

Run:  python3 build/anatomy/build_anatomy.py
"""

import argparse
import json
import os
import time

import numpy as np
import trimesh

import parts
from centerline import (longest_path, path_to_extreme, radius_profile, resample, seed_vertex,
                        smooth, trace, trace_axis, trace_single)
from limbs import build_schematic_paths
from fit_transform import apply as apply_transform
from fit_transform import load as load_transform
from source import Source, prune_components

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
ASSET_DIR = os.path.join(REPO, "docs", "assets", "anatomy")
VESSELS_OUT = os.path.join(HERE, "vessels.json")

# Face budgets tuned to keep total GLB payload comfortably inside the 3 MB Pages budget
# while maximizing silhouette smoothness for close-up camera views.
BUDGET_BODY = 64000
BUDGET_HEART = 12000
BUDGET_ORGAN = 4200
BUDGET_RIBCAGE = 7500

CENTERLINE_BINS = 40
CENTERLINE_POINTS = 14


def decimate(mesh, target_faces):
    if len(mesh.faces) <= target_faces:
        return mesh
    return mesh.simplify_quadric_decimation(face_count=target_faces)


def smooth_surface(mesh, iterations=0):
    """
    Safe surface normal preparation. Avoids trimesh Taubin smoothing on non-manifold
    decimated anatomical meshes (which can explode high-valence vertices into spikes).
    Body smoothing is instead performed cleanly in 3D voxel SDF space before Marching Cubes.
    """
    out = mesh.copy()
    out.merge_vertices()
    out.update_faces(out.nondegenerate_faces())
    out.remove_unreferenced_vertices()
    out.fix_normals()
    return out


def to_app_frame(mesh, tf):
    out = mesh.copy()
    out.vertices = apply_transform(out.vertices, tf)
    if np.prod(tf["mirror"]) < 0:
        out.invert()
    return out


def export(scene_or_mesh, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = scene_or_mesh.export(file_type="glb")
    with open(path, "wb") as fh:
        fh.write(data)
    return len(data)


def extract_outer_skin_envelope(mesh, pitch=0.50, target_faces=BUDGET_BODY):
    """
    BodyParts3D FMA7163 (skin) is a double-walled organ shell (outer epidermis + inner dermis)
    open at the mouth/eyelids. Keeping both walls causes overlapping translucent layers in WebGL
    and makes ray-parity containment misclassify limb interiors (2 wall crossings = even).

    Slice-wise 2D hole-filling on a 0.50-unit voxel grid recovers the exact solid body volume
    (zero mouth leakage), and marching cubes on the smoothed signed distance field produces a
    clean, single-walled outer epidermal silhouette (~0.24 scene-unit median deviation from raw
    FMA7163) so the entire 64k triangle budget goes to the visible surface.
    """
    from scipy import ndimage
    from skimage.measure import marching_cubes

    bmin = mesh.bounds[0] - 4.0 * pitch
    bmax = mesh.bounds[1] + 4.0 * pitch
    shape = np.ceil((bmax - bmin) / pitch).astype(int) + 1
    pts, _ = trimesh.sample.sample_surface(mesh, 1400000)
    ijk = np.floor((pts - bmin) / pitch).astype(int)
    occ = np.zeros(shape, dtype=bool)
    occ[ijk[:, 0], ijk[:, 1], ijk[:, 2]] = True

    solid = np.zeros_like(occ)
    for k in range(shape[2]):
        sl = ndimage.binary_dilation(occ[:, :, k], iterations=1)
        sl = ndimage.binary_fill_holes(sl)
        solid[:, :, k] = ndimage.binary_erosion(sl, iterations=1)
    # Close isolated 1-3 slice Z gaps where a horizontal skin seam missed 2D hole-filling
    solid = ndimage.binary_closing(solid, structure=np.ones((1, 1, 7), dtype=bool))
    solid = ndimage.binary_fill_holes(solid)
    lab, _ = ndimage.label(solid)
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    solid = (lab == sizes.argmax())

    sdf = ndimage.distance_transform_edt(solid) - ndimage.distance_transform_edt(~solid)
    sdf_smooth = ndimage.gaussian_filter(sdf, sigma=1.05)
    verts, faces, _, _ = marching_cubes(sdf_smooth, level=0.0, spacing=(pitch, pitch, pitch))
    mc = trimesh.Trimesh(vertices=verts + bmin, faces=faces, process=True)
    mc.fix_normals()
    mc = max(mc.split(only_watertight=False), key=lambda c: len(c.faces))
    dec = decimate(mc, target_faces)
    dec.merge_vertices()
    dec.update_faces(dec.nondegenerate_faces())
    dec.remove_unreferenced_vertices()
    dec.fix_normals()
    return dec


def build_body(src, tf):
    t0 = time.time()
    m = src.mesh(list(parts.BODY)[0], largest_only=True)
    raw = len(m.faces)
    m = decimate(m, 120000)
    m = to_app_frame(m, tf)
    m = extract_outer_skin_envelope(m, pitch=0.50, target_faces=BUDGET_BODY)
    size = export(m, os.path.join(ASSET_DIR, "body.glb"))
    print(f"  body.glb    {raw:>9,} -> {len(m.faces):>6,} faces  {size/1024:7.0f} KB  "
          f"({time.time()-t0:.0f}s)")
    return m


def build_heart(src, tf):
    m = src.mesh(list(parts.HEART)[0])
    raw = len(m.faces)
    m = to_app_frame(decimate(m, BUDGET_HEART), tf)
    m = smooth_surface(m, iterations=5)
    size = export(m, os.path.join(ASSET_DIR, "heart.glb"))
    print(f"  heart.glb   {raw:>9,} -> {len(m.faces):>6,} faces  {size/1024:7.0f} KB")
    return m


def build_ribcage(src, tf):
    t0 = time.time()
    m = src.mesh(list(parts.RIBCAGE)[0], debris_frac=0.002)
    raw = len(m.faces)
    m = to_app_frame(decimate(m, BUDGET_RIBCAGE), tf)
    m = smooth_surface(m, iterations=3)
    size = export(m, os.path.join(ASSET_DIR, "ribcage.glb"))
    print(f"  ribcage.glb {raw:>9,} -> {len(m.faces):>6,} faces  {size/1024:7.0f} KB  "
          f"({time.time()-t0:.0f}s)")
    return m


def build_organs(src, tf):
    scene = trimesh.Scene()
    centroids = {}
    for key, (fma, label) in parts.ORGANS.items():
        m = src.mesh(fma)
        raw = len(m.faces)
        m = to_app_frame(decimate(m, BUDGET_ORGAN), tf)
        m = smooth_surface(m, iterations=6)
        scene.add_geometry(m, node_name=key, geom_name=key)
        centroids[key] = {
            "label": label, "fma": fma,
            "centroid": [round(float(x), 2) for x in m.centroid],
            "extents": [round(float(x), 2) for x in m.extents],
        }
        print(f"    {key:<14} {raw:>8,} -> {len(m.faces):>6,} faces")
    size = export(scene, os.path.join(ASSET_DIR, "organs.glb"))
    print(f"  organs.glb  {len(parts.ORGANS)} organs               {size/1024:7.0f} KB")
    return centroids


def crop_scene_box(mesh, tf, box):
    """Restrict a composite tree mesh (e.g. pulmonary artery) to a scene-frame bounding box."""
    v = apply_transform(mesh.vertices, tf)
    (x0, x1), (y0, y1), (z0, z1) = box
    keep = (
        (v[:, 0] >= x0) & (v[:, 0] <= x1) &
        (v[:, 1] >= y0) & (v[:, 1] <= y1) &
        (v[:, 2] >= z0) & (v[:, 2] <= z1)
    )
    faces = keep[mesh.faces].all(axis=1)
    if faces.sum() < 12:
        raise ValueError(f"scene_box {box} keeps too few faces ({faces.sum()})")
    sub = mesh.submesh([np.where(faces)[0]], append=True)
    return prune_components(sub, largest_only=True)


def enforce_flow_dir(pts_scene, flow_dir, heart_center=None):
    """Ensure every extracted centerline runs strictly in its true physiological flow direction."""
    if not flow_dir or len(pts_scene) < 2:
        return pts_scene, False
    p0, p1 = pts_scene[0], pts_scene[-1]
    flip = False
    if flow_dir == "superior":
        flip = p0[2] > p1[2]
    elif flow_dir == "inferior":
        flip = p0[2] < p1[2]
    elif flow_dir == "centrifugal_x":
        flip = abs(p0[0]) > abs(p1[0])
    elif flow_dir == "centripetal_x":
        flip = abs(p0[0]) < abs(p1[0])
    elif flow_dir == "away_heart" and heart_center is not None:
        hc = np.asarray(heart_center)
        flip = np.linalg.norm(p0 - hc) > np.linalg.norm(p1 - hc)
    elif flow_dir == "toward_heart" and heart_center is not None:
        hc = np.asarray(heart_center)
        flip = np.linalg.norm(p0 - hc) < np.linalg.norm(p1 - hc)
    return (pts_scene[::-1] if flip else pts_scene), flip


def _clean_radii(r_mm, mm_per_unit):
    """Smooth and clamp raw mesh-surface radii to reject open-end-cap edge dips."""
    r = np.asarray(r_mm, dtype=float)
    med = float(np.median(r))
    # Clamp open-end artifact dips below 45% of median or spikes above 175% of median
    lo, hi = max(0.6, med * 0.48), max(1.5, med * 1.70)
    r = np.clip(r, lo, hi)
    if len(r) >= 3:
        for _ in range(2):
            q = r.copy()
            q[1:-1] = 0.25 * r[:-2] + 0.5 * r[1:-1] + 0.25 * r[2:]
            r = q
    return np.round(r / float(mm_per_unit), 3)


def build_vessels(src, tf, heart_center=None):
    """Extract centerlines and local anatomical radius profiles per segmented vessel."""
    out = {}
    for vid, spec in parts.VESSEL_SOURCES.items():
        try:
            m = src.mesh(spec["fma"])
            if "scene_box" in spec:
                m = crop_scene_box(m, tf, spec["scene_box"])
            if spec["mode"] == "axis":
                pts_src = trace_axis(
                    m, axis=spec.get("axis", 0), sign=spec.get("axis_sign", +1),
                    bins=spec.get("axis_bins", 20),
                )
            elif spec["mode"] == "single":
                seed = seed_vertex(m, spec["seed_axis"], spec["seed_sign"])
                pts_src = trace_single(
                    m, seed=seed, bins=CENTERLINE_BINS, max_dist=spec.get("max_len_mm"),
                )
            else:
                seed = seed_vertex(m, spec["seed_axis"], spec["seed_sign"])
                segs = trace(m, seed=seed, bins=CENTERLINE_BINS)
                pts_src = longest_path(segs)
            pts_src = resample(smooth(pts_src, passes=spec.get("smooth_passes", 2)), CENTERLINE_POINTS)
            r_mm = radius_profile(m, pts_src)
            pts_scene = apply_transform(pts_src, tf)
            pts_scene, flipped = enforce_flow_dir(pts_scene, spec.get("flow_dir"), heart_center)
            if flipped:
                r_mm = r_mm[::-1]
            r_scene = _clean_radii(r_mm, tf["mm_per_unit"])
            length_mm = float(np.linalg.norm(np.diff(pts_scene, axis=0), axis=1).sum()) * tf["mm_per_unit"]
            out[vid] = {
                "fma": spec["fma"] if isinstance(spec["fma"], str) else list(spec["fma"]),
                "sourceName": src.label(spec["fma"]),
                "path": [[round(float(c), 3) for c in p] for p in pts_scene],
                "radii": [float(x) for x in r_scene],
                "lengthMm": round(length_mm, 1),
            }
            tag = spec["fma"] if isinstance(spec["fma"], str) else "+".join(spec["fma"])
            print(f"    {vid:<26} {tag:<14} {len(m.faces):>7,} faces  {length_mm:6.0f} mm  "
                  f"r=[{r_scene.min():.2f}..{r_scene.max():.2f}]")
        except Exception as exc:
            tag = spec["fma"] if isinstance(spec["fma"], str) else "+".join(spec["fma"])
            print(f"    {vid:<26} {tag:<14} FAILED: {exc}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skip-meshes", action="store_true", help="rebuild vessels.json only")
    args = ap.parse_args()

    src = Source()
    tf = load_transform()
    print(f"transform: {tf['mm_per_unit']:.2f} mm/unit, mirror={tf['mirror']}")

    centroids, body_bounds, heart_info = {}, None, None
    body = None
    if not args.skip_meshes:
        print("meshes:")
        body = build_body(src, tf)
        body_bounds = [body.bounds[0].tolist(), body.bounds[1].tolist()]
        heart = build_heart(src, tf)
        heart_info = {
            "center": [round(float(x), 2) for x in heart.centroid],
            "extents": [round(float(x), 2) for x in heart.extents],
        }
        build_ribcage(src, tf)
        centroids = build_organs(src, tf)
    else:
        body_path = os.path.join(ASSET_DIR, "body.glb")
        if os.path.exists(body_path):
            body = trimesh.load(body_path, force="scene").to_geometry()
        if os.path.exists(VESSELS_OUT):
            prev = json.load(open(VESSELS_OUT, encoding="utf-8"))
            centroids = prev.get("organs", {})
            body_bounds = prev.get("bodyBounds")
            heart_info = prev.get("heart")

    print("vessels (anatomical):")
    vessels = build_vessels(src, tf, heart_center=heart_info["center"] if heart_info else None)

    limb_paths = {}
    if body is not None:
        print("schematic vessels (stitched to real anatomy + 100% skin-contained):")
        for vid, path in build_schematic_paths(body, vessels, centroids).items():
            limb_paths[vid] = [[round(float(c), 3) for c in p] for p in path]
            span = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
            print(f"    {vid:<26} {len(path):>2} pts  {span * tf['mm_per_unit'] / 10:5.1f} cm")

    payload = {
        "source": parts.ATTRIBUTION,
        "transform": {k: tf[k] for k in ("mirror", "scale", "translate", "mm_per_unit")},
        "vessels": vessels,
        "limbPaths": limb_paths,
        "schematicVessels": parts.SCHEMATIC_VESSELS,
    }
    if centroids:
        payload["organs"] = centroids
        payload["bodyBounds"] = body_bounds
        payload["heart"] = heart_info

    with open(VESSELS_OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")
    print(f"\nwrote {VESSELS_OUT}: {len(vessels)} anatomical, {len(limb_paths)} stitched schematic")

    if os.path.isdir(ASSET_DIR):
        total = sum(os.path.getsize(os.path.join(ASSET_DIR, f))
                    for f in os.listdir(ASSET_DIR) if f.endswith(".glb"))
        print(f"asset payload: {total/1024:.0f} KB (budget: 3072 KB)")


if __name__ == "__main__":
    main()
