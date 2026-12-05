"""
parts.py — curated FMA-ID -> role map for the anatomy asset pipeline.

Source: BodyParts3D 3.0 (Database Center for Life Science, Japan), CC BY-SA 2.1 Japan.
Every ID below was verified directly against the distribution's `parts_list_e.txt` and archive.

Coverage limit (verified against parts_list_e.txt, not assumed)
--------------------------------------------------------------
BodyParts3D's vascular segmentation covers the trunk, mediastinum, coronaries, splanchnic,
renal, caval, and pelvic (common/internal/external iliac) vasculature — 47 named vessels —
but contains NO limb arteries/veins (brachial, radial, femoral), NO cerebral arteries,
NO portal/hepatic veins, and NO lymphatic ducts. Those vessels remain explicitly flagged
`provenance="schematic"` and are stitched seamlessly to their anatomical parent endpoints
inside the real body surface by `limbs.py`.
"""

# ── Outer body surface, heart, rib cage, and organs ───────────────────────────
BODY = {"FMA7163": "skin"}
HEART = {"FMA7088": "heart"}
RIBCAGE = {"FMA7480": "rib cage"}

ORGANS = {
    "brain":        ("FMA50801", "Brain"),
    "right_lung":   ("FMA7309", "R. Lung"),
    "left_lung":    ("FMA7310", "L. Lung"),
    "liver":        ("FMA7197", "Liver"),
    "spleen":       ("FMA7196", "Spleen"),
    "pancreas":     ("FMA7198", "Pancreas"),
    "right_kidney": ("FMA7204", "R. Kidney"),
    "left_kidney":  ("FMA7205", "L. Kidney"),
}

# ── Real trunk vasculature ────────────────────────────────────────────────────
ARTERIES = {
    "aorta":                     "FMA3734",
    "ascending_aorta":           "FMA3736",
    "arch_of_aorta":             "FMA3768",
    "descending_aorta":          "FMA3784",
    "thoracic_aorta":            "FMA3786",
    "brachiocephalic_artery":    "FMA3932nsn",
    "r_common_carotid":          "FMA3941",
    "l_common_carotid":          "FMA4058",
    "r_subclavian":              "FMA3953",
    "l_subclavian":              "FMA4694",
    "r_coronary":                "FMA3802",
    "r_post_interventricular":   "FMA3840",
    "l_coronary":                "FMA3862nsn",
    "l_circumflex_coronary":     "FMA3895",
    "celiac":                    "FMA50737",
    "common_hepatic":            "FMA14771",
    "splenic_artery":            "FMA14773",
    "superior_mesenteric":       "FMA14749",
    "inferior_mesenteric":       "FMA14750",
    "r_renal_artery":            "FMA14752",
    "l_renal_artery":            "FMA14753",
    "r_common_iliac":            "FMA14765",
    "l_common_iliac":            "FMA14766",
    "r_external_iliac_artery":   "FMA18806",
    "l_external_iliac_artery":   "FMA18807",
    "r_internal_iliac_artery":   "FMA18809",
    "l_internal_iliac_artery":   "FMA18810",
    "pulmonary_artery":          "FMA66326",
}

VEINS = {
    "superior_vena_cava":        "FMA4720",
    "inferior_vena_cava":        "FMA10951",
    "r_brachiocephalic_vein":    "FMA4751",
    "l_brachiocephalic_vein":    "FMA4761",
    "r_internal_jugular":        "FMA4754",
    "l_internal_jugular":        "FMA4762",
    "r_subclavian_vein":         "FMA4755",
    "l_subclavian_vein":         "FMA4763",
    "r_renal_vein":              "FMA14335",
    "l_renal_vein":              "FMA14336",
    "splenic_vein":              "FMA14331",
    "superior_mesenteric_vein":  "FMA14332",
    "r_common_iliac_vein":       "FMA21387",
    "l_common_iliac_vein":       "FMA21388",
    "r_external_iliac_vein":     "FMA18885",
    "l_external_iliac_vein":     "FMA18886",
    "coronary_sinus":            "FMA4706",
    "pulmonary_vein":            "FMA66643",
}

FIT_PARTS = ["FMA3736", "FMA3768", "FMA3784", "FMA3941", "FMA4058", "FMA14765", "FMA14766"]

# ── App vessel id -> real source part ─────────────────────────────────────────
# flow_dir enforces physiological flow orientation AFTER transformation to scene coordinates:
#   "centrifugal_x"  : |x_start| < |x_end|  (outward from midline)
#   "centripetal_x"  : |x_start| > |x_end|  (inward toward midline)
#   "superior"       : z_start < z_end      (inferior -> superior)
#   "inferior"       : z_start > z_end      (superior -> inferior)
#   "away_heart"     : dist(start, heart) < dist(end, heart)
#   "toward_heart"   : dist(start, heart) > dist(end, heart)
# scene_box = ((xmin, xmax), (ymin, ymax), (zmin, zmax)) crops composite lung trees in scene frame.
VESSEL_SOURCES = {
    # ── Systemic arteries ──
    "ascending_aorta":            dict(fma="FMA3736",    seed_axis=2, seed_sign=-1, mode="single", flow_dir="superior"),
    "aortic_arch":                dict(fma="FMA3768",    seed_axis=1, seed_sign=-1, mode="single", smooth_passes=3),
    "descending_aorta":           dict(fma="FMA3784",    seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior"),
    "brachiocephalic_artery":     dict(fma="FMA3932nsn", seed_axis=2, seed_sign=-1, mode="single", flow_dir="superior"),
    "r_common_carotid":           dict(fma="FMA3941",    seed_axis=2, seed_sign=-1, mode="single", flow_dir="superior"),
    "l_common_carotid":           dict(fma="FMA4058",    seed_axis=2, seed_sign=-1, mode="single", flow_dir="superior"),
    "r_subclavian_artery":        dict(fma="FMA3953",    seed_axis=0, seed_sign=+1, mode="single", flow_dir="centrifugal_x"),
    "l_subclavian_artery":        dict(fma="FMA4694",    seed_axis=0, seed_sign=-1, mode="single", flow_dir="centrifugal_x"),
    "celiac_trunk":               dict(fma="FMA50737",   seed_axis=1, seed_sign=+1, mode="single", smooth_passes=2),
    "hepatic_artery":             dict(fma="FMA14771",   mode="axis", axis=0, axis_sign=-1, axis_bins=12, smooth_passes=3, flow_dir="centrifugal_x"),
    "splenic_artery":             dict(fma="FMA14773",   mode="axis", axis=0, axis_sign=+1, axis_bins=16, smooth_passes=4, flow_dir="centrifugal_x"),
    "superior_mesenteric_artery": dict(fma="FMA14749",   seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior", smooth_passes=3),
    "inferior_mesenteric_artery": dict(fma="FMA14750",   seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior", smooth_passes=3),
    "r_renal_artery":             dict(fma="FMA14752",   mode="axis", axis=0, axis_sign=-1, axis_bins=14, smooth_passes=4, flow_dir="centrifugal_x"),
    "l_renal_artery":             dict(fma="FMA14753",   mode="axis", axis=0, axis_sign=+1, axis_bins=14, smooth_passes=4, flow_dir="centrifugal_x"),
    "r_coronary_artery":          dict(fma="FMA3802",    seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior"),
    "r_post_interventricular":    dict(fma="FMA3840",    seed_axis=2, seed_sign=+1, mode="single", smooth_passes=3),
    "l_coronary_artery":          dict(fma="FMA3862nsn", seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior"),
    "l_circumflex_coronary":      dict(fma="FMA3895",    seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior", smooth_passes=3),
    "r_common_iliac":             dict(fma="FMA14765",   seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior"),
    "l_common_iliac":             dict(fma="FMA14766",   seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior"),
    "r_external_iliac_artery":    dict(fma="FMA18806",   mode="axis", axis=2, axis_sign=-1, axis_bins=14, smooth_passes=3, flow_dir="inferior"),
    "l_external_iliac_artery":    dict(fma="FMA18807",   mode="axis", axis=2, axis_sign=-1, axis_bins=14, smooth_passes=3, flow_dir="inferior"),
    "r_internal_iliac_artery":    dict(fma="FMA18809",   seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior"),
    "l_internal_iliac_artery":    dict(fma="FMA18810",   seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior"),

    # ── Pulmonary circulation (cropped strictly to mediastinal/hilar trunk to avoid lower-lobe noise) ──
    "pulmonary_trunk": dict(
        fma="FMA66326", mode="axis", axis=2, axis_sign=+1, axis_bins=14, smooth_passes=4,
        scene_box=((-6.5, 3.5), (-11.0, 2.5), (39.0, 50.0)), flow_dir="superior",
    ),
    "r_pulmonary_artery": dict(
        fma="FMA66326", mode="axis", axis=0, axis_sign=-1, axis_bins=16, smooth_passes=5,
        scene_box=((-1.5, 13.5), (-10.0, 10.0), (40.0, 51.0)), flow_dir="centrifugal_x",
    ),
    "l_pulmonary_artery": dict(
        fma="FMA66326", mode="axis", axis=0, axis_sign=+1, axis_bins=16, smooth_passes=5,
        scene_box=((-13.5, 0.0), (-10.0, 10.0), (40.0, 51.0)), flow_dir="centrifugal_x",
    ),
    "r_pulmonary_vein": dict(
        fma="FMA66643", mode="axis", axis=0, axis_sign=+1, axis_bins=16, smooth_passes=5,
        scene_box=((2.5, 14.5), (-8.0, 10.0), (35.5, 46.5)), flow_dir="centripetal_x",
    ),
    "l_pulmonary_vein": dict(
        fma="FMA66643", mode="axis", axis=0, axis_sign=-1, axis_bins=16, smooth_passes=5,
        scene_box=((-14.5, -2.5), (-8.0, 12.0), (35.5, 46.5)), flow_dir="centripetal_x",
    ),

    # ── Systemic veins (centripetal toward heart) ──
    "inferior_vena_cava":         dict(fma="FMA10951", seed_axis=2, seed_sign=-1, mode="single", flow_dir="superior"),
    "superior_vena_cava":         dict(fma="FMA4720",  seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior", smooth_passes=4),
    "r_brachiocephalic_vein":     dict(fma="FMA4751",  seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior"),
    "l_brachiocephalic_vein":     dict(fma="FMA4761",  mode="axis", axis=0, axis_sign=-1, axis_bins=14, smooth_passes=4, flow_dir="centripetal_x"),
    "r_jugular_vein":             dict(fma="FMA4754",  seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior"),
    "l_jugular_vein":             dict(fma="FMA4762",  seed_axis=2, seed_sign=+1, mode="single", flow_dir="inferior"),
    "r_subclavian_vein":          dict(fma="FMA4755",  mode="axis", axis=0, axis_sign=+1, axis_bins=14, smooth_passes=4, flow_dir="centripetal_x"),
    "l_subclavian_vein":          dict(fma="FMA4763",  mode="axis", axis=0, axis_sign=-1, axis_bins=14, smooth_passes=4, flow_dir="centripetal_x"),
    "r_renal_vein":               dict(fma="FMA14335", mode="axis", axis=0, axis_sign=+1, axis_bins=14, smooth_passes=4, flow_dir="centripetal_x"),
    "l_renal_vein":               dict(fma="FMA14336", mode="axis", axis=0, axis_sign=-1, axis_bins=14, smooth_passes=4, flow_dir="centripetal_x"),
    "splenic_vein":               dict(fma="FMA14331", mode="axis", axis=0, axis_sign=-1, axis_bins=16, smooth_passes=4, flow_dir="centripetal_x"),
    "superior_mesenteric_vein":   dict(fma="FMA14332", mode="axis", axis=2, axis_sign=+1, axis_bins=8,  smooth_passes=2, flow_dir="superior"),
    "r_common_iliac_vein":        dict(fma="FMA21387", seed_axis=2, seed_sign=-1, mode="single", flow_dir="superior"),
    "l_common_iliac_vein":        dict(fma="FMA21388", seed_axis=2, seed_sign=-1, mode="single", flow_dir="superior"),
    "r_external_iliac_vein":      dict(fma="FMA18885", seed_axis=2, seed_sign=-1, mode="single", flow_dir="superior"),
    "l_external_iliac_vein":      dict(fma="FMA18886", seed_axis=2, seed_sign=-1, mode="single", flow_dir="superior"),
    "coronary_sinus":             dict(fma="FMA4706",  seed_axis=0, seed_sign=+1, mode="single", flow_dir="centripetal_x", smooth_passes=3),
}

# Schematic vessels stitched onto anatomical parent endpoints inside the real body surface.
SCHEMATIC_VESSELS = [
    "r_brachial_artery", "l_brachial_artery",
    "r_radial_artery", "l_radial_artery",
    "r_femoral_artery", "l_femoral_artery",
    "r_femoral_vein", "l_femoral_vein",
    "r_cerebral_artery", "l_cerebral_artery",
    "hepatic_vein", "portal_vein",
    "thoracic_duct", "r_lymphatic_duct",
    "renal_arteriole", "hepatic_arteriole", "mesenteric_arteriole",
]


def all_ids():
    ids = set(BODY) | set(HEART) | set(RIBCAGE)
    ids |= {fma for fma, _ in ORGANS.values()}
    ids |= set(ARTERIES.values()) | set(VEINS.values())
    ids |= set(FIT_PARTS)
    ids |= {v["fma"] for v in VESSEL_SOURCES.values() if isinstance(v["fma"], str)}
    return sorted(ids)


ATTRIBUTION = (
    "BodyParts3D, (c) The Database Center for Life Science "
    "licensed under CC Attribution-Share Alike 2.1 Japan"
)
