"""
limbs.py — derive anatomically stitched, strictly skin-contained schematic vessel paths
from the single-walled outer BodyParts3D body mesh and extracted trunk vessel endpoints.

Uses fast exact horizontal mesh cross-sections (`body_mesh.section`) at each Z slice to locate
the true geometric center of each arm and thigh cross-section loop, followed by smooth
low-degree polynomial fitting so every limb centerline runs cleanly down the anatomical core
with zero jagged bends and seamless attachment to its real anatomical parent vessel.

Scene coordinates: +X subject's right, -Y anterior, +Z superior.
"""

import numpy as np


def resample(points, n):
    p = np.asarray(points, dtype=float)
    if len(p) < 2:
        return p
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    if s[-1] <= 0:
        return p[:1].repeat(n, axis=0)
    t = np.linspace(0.0, s[-1], n)
    return np.column_stack([np.interp(t, s, p[:, k]) for k in range(3)])


def smooth(points, passes=3):
    p = np.array(points, dtype=float)
    for _ in range(passes):
        if len(p) < 3:
            break
        q = p.copy()
        q[1:-1] = 0.25 * p[:-2] + 0.5 * p[1:-1] + 0.25 * p[2:]
        p = q
    return p


def _poly_centroid_2d(xy):
    """Area-weighted centroid of a closed 2D polygon (robust to non-uniform vertex spacing)."""
    x = xy[:, 0]
    y = xy[:, 1]
    x2 = np.roll(x, -1)
    y2 = np.roll(y, -1)
    cross = x * y2 - x2 * y
    area2 = cross.sum()
    if abs(area2) < 1e-6:
        return np.array([x.mean(), y.mean()])
    cx = ((x + x2) * cross).sum() / (3.0 * area2)
    cy = ((y + y2) * cross).sum() / (3.0 * area2)
    return np.array([cx, cy])


def _slice_limb_center(body_mesh, side, z, mode="arm"):
    """
    Intersect the single-walled body mesh with horizontal plane Z and return the true
    2D cross-sectional area centroid of the arm or thigh on the requested side.
    """
    sign = 1.0 if side == "right" else -1.0
    sec = body_mesh.section(plane_origin=[0.0, 0.0, float(z)], plane_normal=[0.0, 0.0, 1.0])
    if sec is None or not sec.discrete:
        return None
    loops = [lp for lp in sec.discrete if len(lp) >= 8]
    if not loops:
        return None

    if mode == "arm":
        # Separate arm loop on this side: all points have sign*x > 18
        arm_loops = [lp for lp in loops if (lp[:, 0] * sign).min() > 18.0]
        if arm_loops:
            # Largest perimeter/vertex-count arm loop
            lp = max(arm_loops, key=lambda a: len(a))
            cxy = _poly_centroid_2d(lp[:, :2])
            return np.array([cxy[0], cxy[1], float(z)])
        # Near axilla/shoulder where arm merges with torso loop: take outermost 10-unit slice
        pts = np.vstack(loops)
        ax = pts[:, 0] * sign
        sel = pts[ax >= float(ax.max()) - 10.0]
        if len(sel) < 4:
            return None
        return np.array([sel[:, 0].mean(), sel[:, 1].mean(), float(z)])
    else:
        # Thigh loop on this side: medial cluster with mean sign*x in [4, 26]
        leg_loops = [lp for lp in loops if 4.0 <= (lp[:, 0] * sign).mean() <= 26.0 and (lp[:, 0] * sign).max() < 34.0]
        if leg_loops:
            lp = max(leg_loops, key=lambda a: len(a))
            cxy = _poly_centroid_2d(lp[:, :2])
            return np.array([cxy[0], cxy[1], float(z)])
        # Pelvis/upper thigh merged with torso: take lateral quarter of pelvis loop on this side
        pts = np.vstack(loops)
        ax = pts[:, 0] * sign
        sel = pts[(ax >= 6.0) & (ax <= 24.0)]
        if len(sel) < 4:
            return None
        return np.array([sel[:, 0].mean(), sel[:, 1].mean(), float(z)])


def _trace_smooth_limb(body_mesh, side, zs, mode="arm", poly_deg=2):
    pts = []
    for z in zs:
        c = _slice_limb_center(body_mesh, side, z, mode=mode)
        if c is not None:
            pts.append(c)
    if len(pts) < 3:
        return np.array(pts) if len(pts) >= 2 else None
    arr = np.array(pts)
    z_vals = arr[:, 2]
    deg = min(poly_deg, len(arr) - 1)
    fx = np.poly1d(np.polyfit(z_vals, arr[:, 0], deg))
    fy = np.poly1d(np.polyfit(z_vals, arr[:, 1], deg))
    return np.column_stack([fx(zs), fy(zs), zs])


def _connect_arc(p_start, p_end, n=6, mid_bias=None):
    p0 = np.asarray(p_start, dtype=float)
    p2 = np.asarray(p_end, dtype=float)
    p1 = 0.5 * (p0 + p2)
    if mid_bias is not None:
        p1 = p1 + np.asarray(mid_bias, dtype=float)
    ts = np.linspace(0.0, 1.0, n)
    return np.array([(1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2 for t in ts])


def build_schematic_paths(body_mesh, vessels, organs):
    """
    Build all stitched, strictly skin-contained schematic vessel centerlines.
    """
    body_mesh.merge_vertices()
    out = {}

    def v_end(vid, idx=-1):
        p = vessels.get(vid, {}).get("path")
        return np.array(p[idx], dtype=float) if p else None

    def o_pos(oid, fallback):
        o = organs.get(oid)
        return np.array(o["centroid"], dtype=float) if o else np.array(fallback, dtype=float)

    # ── 1. Upper limbs: subclavian -> brachial -> radial & ulnar; cephalic vein -> subclavian vein ──
    for side, pfx in [("right", "r"), ("left", "l")]:
        sign = 1.0 if side == "right" else -1.0
        sub_end = v_end(f"{pfx}_subclavian_artery", -1)
        sub_v_start = v_end(f"{pfx}_subclavian_vein", 0)
        arm_zs = np.linspace(40.0, -18.0, 15)
        arm_curve = _trace_smooth_limb(body_mesh, side, arm_zs, mode="arm", poly_deg=2)
        if arm_curve is not None:
            brach_core = arm_curve[arm_zs >= 9.0]
            forearm_core = arm_curve[arm_zs <= 11.0]
            if sub_end is not None:
                bridge = _connect_arc(sub_end, brach_core[0], n=5, mid_bias=[4.5 * sign, 2.0, 2.5])
                brach_full = np.vstack([bridge[:-1], brach_core])
            else:
                brach_full = brach_core
            brach_full = resample(smooth(brach_full, passes=4), 12)
            out[f"{pfx}_brachial_artery"] = brach_full

            # Radial artery runs slightly lateral inside forearm core
            rad_core = forearm_core.copy()
            rad_core[1:, 0] += 0.65 * sign * np.linspace(0.2, 1.0, len(rad_core) - 1)
            rad_full = np.vstack([brach_full[-1:], rad_core[1:]])
            rad_full = resample(smooth(rad_full, passes=3), 10)
            out[f"{pfx}_radial_artery"] = rad_full

            # Ulnar artery bifurcates medially inside forearm core
            uln_core = forearm_core.copy()
            uln_core[1:, 0] -= 0.70 * sign * np.linspace(0.2, 1.0, len(uln_core) - 1)
            uln_core[1:, 1] += 0.25 * np.linspace(0.2, 1.0, len(uln_core) - 1)
            uln_full = np.vstack([brach_full[-1:], uln_core[1:]])
            uln_full = resample(smooth(uln_full, passes=3), 10)
            out[f"{pfx}_ulnar_artery"] = uln_full

            # Cephalic vein ascends laterally along forearm & upper arm into subclavian vein
            cv_desc = arm_curve.copy()
            cv_desc[:, 0] += 0.95 * sign
            cv_desc[:, 1] -= 0.55
            if sub_v_start is not None:
                bridge_cv = _connect_arc(sub_v_start, cv_desc[0], n=5, mid_bias=[3.5 * sign, -0.8, 1.8])
                cv_desc = np.vstack([bridge_cv[:-1], cv_desc])
            cv_asc = resample(smooth(cv_desc[::-1], passes=4), 14)
            out[f"{pfx}_cephalic_vein"] = cv_asc

    # ── 2. Lower limbs: external iliac -> femoral -> popliteal -> tibial; great saphenous -> femoral vein ──
    for side, pfx in [("right", "r"), ("left", "l")]:
        sign = 1.0 if side == "right" else -1.0
        eia_end = v_end(f"{pfx}_external_iliac_artery", -1)
        eiv_start = v_end(f"{pfx}_external_iliac_vein", 0)
        thigh_zs = np.linspace(-42.0, -82.0, 11)
        thigh_core = _trace_smooth_limb(body_mesh, side, thigh_zs, mode="leg", poly_deg=2)
        calf_zs = np.linspace(-82.0, -162.0, 17)
        calf_core = _trace_smooth_limb(body_mesh, side, calf_zs, mode="leg", poly_deg=3)
        if thigh_core is not None:
            fa = thigh_core.copy()
            fa[:, 1] -= 1.0  # slightly anterior within deep thigh compartment
            if eia_end is not None:
                bridge = _connect_arc(eia_end, fa[0], n=5, mid_bias=[1.2 * sign, 0.4, 0.0])
                fa = np.vstack([bridge[:-1], fa])
            fa = resample(smooth(fa, passes=4), 12)
            out[f"{pfx}_femoral_artery"] = fa

            fv_desc = thigh_core.copy()
            fv_desc[:, 0] -= 1.3 * sign  # medial to femoral artery inside thigh core
            fv_desc[:, 1] += 0.3
            if eiv_start is not None:
                bridge_v = _connect_arc(eiv_start, fv_desc[0], n=5, mid_bias=[0.6 * sign, 0.4, 0.0])
                fv_desc = np.vstack([bridge_v[:-1], fv_desc])
            fv_asc = fv_desc[::-1]
            fv_asc = resample(smooth(fv_asc, passes=4), 12)
            out[f"{pfx}_femoral_vein"] = fv_asc

            if calf_core is not None and len(calf_core) >= 6:
                # Popliteal artery: distal thigh behind knee (-82 -> -112)
                pop_mask = calf_zs >= -114.0
                pop_seg = calf_core[pop_mask].copy()
                pop_seg[:, 1] += 0.65  # posterior through popliteal fossa
                pop_full = np.vstack([fa[-1:], pop_seg[1:]])
                pop_full = resample(smooth(pop_full, passes=3), 8)
                out[f"{pfx}_popliteal_artery"] = pop_full

                # Anterior/posterior tibial artery: below knee down to ankle (-112 -> -162)
                tib_mask = calf_zs <= -110.0
                tib_seg = calf_core[tib_mask].copy()
                tib_seg[:, 1] -= 0.35
                tib_full = np.vstack([pop_full[-1:], tib_seg[1:]])
                tib_full = resample(smooth(tib_full, passes=3), 10)
                out[f"{pfx}_tibial_artery"] = tib_full

                # Great saphenous vein: medial ankle ascending smoothly up calf to femoral vein
                gsv_desc = calf_core.copy()
                gsv_desc[:, 0] -= 0.95 * sign  # medial inside calf silhouette
                gsv_desc[:, 1] -= 0.25
                gsv_desc = np.vstack([fv_asc[0:1], gsv_desc[1:]])
                gsv_asc = resample(smooth(gsv_desc[::-1], passes=4), 12)
                out[f"{pfx}_great_saphenous_vein"] = gsv_asc

    # ── 3. Cerebral arterial continuation (internal carotid -> Circle of Willis / MCA inside brain) ─
    brain_c = o_pos("brain", [0.0, 1.0, 88.0])
    for side, pfx in [("right", "r"), ("left", "l")]:
        sign = 1.0 if side == "right" else -1.0
        car_end = v_end(f"{pfx}_common_carotid", -1)
        if car_end is not None:
            pts = np.array([
                car_end,
                [car_end[0] * 0.95, car_end[1] + 0.5, car_end[2] + 6.0],
                [car_end[0] * 0.85, brain_c[1] - 1.5, brain_c[2] - 8.0],
                [brain_c[0] + 2.4 * sign, brain_c[1] - 1.5, brain_c[2] - 3.5],
                [brain_c[0] + 5.5 * sign, brain_c[1] - 0.8, brain_c[2] - 0.5],
                [brain_c[0] + 7.5 * sign, brain_c[1] + 0.5, brain_c[2] + 2.8],
            ], dtype=float)
            pts = resample(smooth(pts, passes=3), 10)
            out[f"{pfx}_cerebral_artery"] = pts

    # ── 4. Portal & hepatic venous bridge (splenic/SMV confluence -> liver -> IVC) ─
    liver_c = o_pos("liver", [10.0, -3.0, 17.0])
    sv_end = v_end("splenic_vein", -1)
    smv_end = v_end("superior_mesenteric_vein", -1)
    ivc_pts = np.array(vessels["inferior_vena_cava"]["path"]) if "inferior_vena_cava" in vessels else None

    pv_start = 0.5 * (sv_end + smv_end) if (sv_end is not None and smv_end is not None) else np.array([1.0, -3.5, 11.0])
    portal = np.array([
        pv_start,
        0.65 * pv_start + 0.35 * liver_c + np.array([0.0, -0.8, 0.4]),
        0.30 * pv_start + 0.70 * liver_c + np.array([0.0, -0.4, 0.3]),
        liver_c + np.array([-1.0, -0.4, -0.6]),
    ], dtype=float)
    out["portal_vein"] = resample(smooth(portal, passes=2), 8)

    if ivc_pts is not None:
        ivc_target = ivc_pts[int(np.argmin(np.abs(ivc_pts[:, 2] - (liver_c[2] + 5.0))))]
    else:
        ivc_target = np.array([2.5, -3.0, 24.0])
    hepatic_v = np.array([
        liver_c + np.array([-0.5, 0.0, 1.0]),
        0.6 * liver_c + 0.4 * ivc_target + np.array([0.0, 0.3, 1.0]),
        0.25 * liver_c + 0.75 * ivc_target + np.array([0.0, 0.1, 0.5]),
        ivc_target,
    ], dtype=float)
    out["hepatic_vein"] = resample(smooth(hepatic_v, passes=2), 8)

    # ── 5. Lymphatics: thoracic duct & right lymphatic duct -> venous angles ─
    l_sub_v = v_end("l_subclavian_vein", -1)
    r_sub_v = v_end("r_subclavian_vein", -1)
    td_end = l_sub_v if l_sub_v is not None else np.array([-3.0, 0.5, 56.0])
    td = np.array([
        [0.0, 3.5, 4.0],
        [-0.8, 4.0, 16.0],
        [-1.5, 4.2, 29.0],
        [-2.0, 3.6, 42.0],
        [-2.6, 2.2, 52.0],
        td_end,
    ], dtype=float)
    out["thoracic_duct"] = resample(smooth(td, passes=2), 10)

    rld_end = r_sub_v if r_sub_v is not None else np.array([4.5, -1.0, 56.0])
    rld = np.array([
        [rld_end[0] + 3.2, rld_end[1] + 1.5, rld_end[2] - 5.5],
        [rld_end[0] + 1.6, rld_end[1] + 0.8, rld_end[2] - 2.5],
        rld_end,
    ], dtype=float)
    out["r_lymphatic_duct"] = resample(smooth(rld, passes=1), 6)

    # ── 6. Microcirculatory arterioles anchored to their exact parent arteries ─
    r_ren_end = v_end("r_renal_artery", -1)
    rk_c = o_pos("right_kidney", [10.0, 2.0, 9.0])
    ra = np.array([r_ren_end, 0.5 * (r_ren_end + rk_c), rk_c + np.array([1.0, 0.0, 0.4])]) if r_ren_end is not None else np.array([[9.0, -2.0, 15.0], [10.5, -1.0, 15.5], [12.0, -0.5, 16.0]])
    out["renal_arteriole"] = resample(ra, 6)

    hep_end = v_end("hepatic_artery", -1)
    ha = np.array([hep_end, 0.5 * (hep_end + liver_c), liver_c + np.array([1.2, -0.6, 0.4])]) if hep_end is not None else np.array([[8.0, 0.0, 22.0], [9.5, 0.5, 22.5], [11.0, 1.0, 22.0]])
    out["hepatic_arteriole"] = resample(ha, 6)

    sma_end = v_end("superior_mesenteric_artery", -1)
    ma = np.array([sma_end, sma_end + np.array([1.4, -1.2, -2.0]), sma_end + np.array([2.8, -2.0, -4.2])]) if sma_end is not None else np.array([[0.0, -4.0, 6.0], [2.0, -2.0, 5.0], [4.0, -1.0, 4.0]])
    out["mesenteric_arteriole"] = resample(ma, 6)

    return out
