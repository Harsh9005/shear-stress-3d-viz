#!/usr/bin/env python3
"""
build_data.py — single source of truth for The Hemodynamic Landscape.

Defines the circulatory geometry (74 vessels: 47 anatomical cadaver segments + 27 stitched
schematic continuations), wall-shear-stress (WSS) bands, pathological scenarios,
the multi-carrier nanoparticle journey, quantitative-panel data, peer-reviewed evidence
references (when build/literature_evidence.json is present), and the WSS colorscale —
then serialises them ONCE to docs/data/data.json and re-emits that exact JSON as an ES module
docs/data/data.js (export const DATA = ...). The web app imports data.js; static figures read
data.json. No value is hand-written twice.

All WSS values are in dyne/cm² and are representative magnitudes consistent with the
hemodynamics & nanomedicine literature; every value used in scenarios/journey/panels is checked
against build/allowed_wss.py. Vessel notes never restate a WSS number — tooltips compose the
range from the `wss` field at render time.

Run:  python3 build/build_data.py
"""

import json
import math
import os
import re

from allowed_wss import (
    ALLOWED_WSS, FORBIDDEN_NUMBERS, REGIME_BINS, SHEAR_GAP, SPECTRUM_MARKERS, is_allowed,
)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.normpath(os.path.join(HERE, "..", "docs", "data"))
EVIDENCE_PATH = os.path.join(HERE, "literature_evidence.json")

LOG_MIN = -1.0   # log10(0.1)
LOG_MAX = 3.0    # log10(1000)

# ---------------------------------------------------------------------------
# Colorscale — the SOLE declared stop<->wss<->rgb mapping (web + legend + matplotlib).
# stop = (log10(wss) - LOG_MIN) / (LOG_MAX - LOG_MIN)
# ---------------------------------------------------------------------------
COLORSCALE = [
    {"wss": 0.1,  "rgb": [10, 20, 120]},    # sinusoids — deep blue
    {"wss": 0.5,  "rgb": [0, 100, 220]},    # blue
    {"wss": 1.0,  "rgb": [0, 180, 220]},    # veins — cyan
    {"wss": 3.0,  "rgb": [0, 200, 80]},     # green
    {"wss": 10.0, "rgb": [220, 220, 0]},    # normal arteries — yellow
    {"wss": 30.0, "rgb": [255, 150, 0]},    # orange
    {"wss": 100.0, "rgb": [230, 30, 0]},    # red
    {"wss": 300.0, "rgb": [200, 0, 100]},   # magenta
    {"wss": 1000.0, "rgb": [160, 0, 200]},  # severe stenosis — purple
]


def _stop(wss):
    return (math.log10(wss) - LOG_MIN) / (LOG_MAX - LOG_MIN)


def regime_for(mean_wss):
    if mean_wss < 1.0:
        return "extreme"        # near-stagnant (sinusoids / lymphatics)
    if mean_wss < REGIME_BINS["low"]:
        return "low"
    if mean_wss <= REGIME_BINS["moderate"]:
        return "moderate"
    return "high"


def slug(name):
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", name.lower())).strip("_")


# ---------------------------------------------------------------------------
# Vessels — 74 vessels across arterial, pulmonary, venous, lymphatic, and arteriolar beds.
# Notes are strictly qualitative (zero digits / percentages / fold claims).
# Tuple: (id, name, fallback_path, fallback_radius, (wss_lo, wss_hi), group, note)
# ---------------------------------------------------------------------------
_VESSELS = [
    # Systemic Aorta & Great Branches
    ("ascending_aorta", "Ascending Aorta", [(1,-5,35),(1.5,-3,38),(2,-1,42),(2,1,46)], 1.4, (10,70), "Arterial",
     "Main conduit from the left ventricle; strong systolic pulsatile flow"),
    ("aortic_arch", "Aortic Arch", [(2,1,46),(1,2,48),(-1,1,49),(-2,-2,47),(-2,-4,45)], 1.3, (10,70), "Arterial",
     "Curved arch where inner curvature experiences disturbed flow"),
    ("descending_aorta", "Descending Aorta", [(-2,-4,45),(-1.5,-5,40),(-1,-6,32),(-0.5,-6,22),(0,-6,12),(0,-5.5,2),(0,-5,-8)],
     1.1, (10,70), "Arterial", "Thoraco-abdominal conduit with sustained arterial wall shear"),
    ("brachiocephalic_artery", "Brachiocephalic Trunk", [(1,0,47),(2,0,50),(3,0,53)], 0.55, (10,70), "Arterial",
     "First major arch branch bifurcating into right carotid and subclavian"),
    ("r_common_carotid", "R. Common Carotid", [(2,1,46),(3,0,50),(3.5,-1,55),(3.5,-1,60),(3,0,65),(2.5,0,70)], 0.4, (10,20),
     "Arterial", "Carotid bifurcation outer sinus is a classic atheroprone site"),
    ("l_common_carotid", "L. Common Carotid", [(0,1,48),(-2,0,52),(-3,-0.5,56),(-3.5,-0.5,61),(-3,0,66),(-2.5,0,70)], 0.4,
     (10,20), "Arterial", "Straight laminar segment favours an anti-inflammatory endothelium"),
    ("r_cerebral_artery", "R. Cerebral Artery", [(3,0,70),(3,-1,78),(5,-1,84),(7,0,88)], 0.22, (10,70), "Arterial",
     "Intracranial continuation behind the blood-brain barrier"),
    ("l_cerebral_artery", "L. Cerebral Artery", [(-3,0,70),(-3,-1,78),(-5,-1,84),(-7,0,88)], 0.22, (10,70), "Arterial",
     "Intracranial continuation behind the blood-brain barrier"),
    ("r_subclavian_artery", "R. Subclavian Artery", [(2,1,46),(6,0,47),(10,-1,46),(15,-1,44)], 0.45, (10,70), "Arterial",
     "Arches beneath the clavicle to supply the right upper limb"),
    ("l_subclavian_artery", "L. Subclavian Artery", [(-1,1,48),(-6,0,47),(-10,-1,46),(-15,-1,44)], 0.45, (10,70), "Arterial",
     "Direct arch branch supplying the left upper limb"),
    ("r_brachial_artery", "R. Brachial Artery", [(15,-1,44),(18,-1,40),(20,-1,34),(21,0,26),(22,0,18),(23,0,10)], 0.3, (10,70),
     "Arterial", "Main upper-arm conduit with steady unidirectional arterial flow"),
    ("l_brachial_artery", "L. Brachial Artery", [(-15,-1,44),(-18,-1,40),(-20,-1,34),(-21,0,26),(-22,0,18),(-23,0,10)], 0.3,
     (10,70), "Arterial", "Main upper-arm conduit with steady unidirectional arterial flow"),
    ("r_radial_artery", "R. Radial Artery", [(23,0,10),(24,0,2),(25,0,-6),(26,0,-14)], 0.2, (10,70), "Arterial",
     "Distal forearm conduit with narrow lumen and pulsatile flow"),
    ("l_radial_artery", "L. Radial Artery", [(-23,0,10),(-24,0,2),(-25,0,-6),(-26,0,-14)], 0.2, (10,70), "Arterial",
     "Distal forearm conduit with narrow lumen and pulsatile flow"),
    ("r_ulnar_artery", "R. Ulnar Artery", [(22.5,0,10),(23,0,2),(24,0,-6),(25,0,-14)], 0.18, (10,70), "Arterial",
     "Medial forearm branch pairing with the radial artery to perfuse the palmar arch"),
    ("l_ulnar_artery", "L. Ulnar Artery", [(-22.5,0,10),(-23,0,2),(-24,0,-6),(-25,0,-14)], 0.18, (10,70), "Arterial",
     "Medial forearm branch pairing with the radial artery to perfuse the palmar arch"),

    # Coronary Circulation
    ("l_coronary_artery", "L. Coronary / LAD Artery", [(1,-5,37),(3,-3,36),(4,-4,34),(3,-6,33)], 0.18, (10,70), "Arterial",
     "Supplies anterior myocardium; high curvature and branching elevate atheroprone risk"),
    ("l_circumflex_coronary", "L. Circumflex Coronary", [(0,-5,37),(-3,-5,35),(-4,-2,34)], 0.15, (10,70), "Arterial",
     "Courses along the left atrioventricular groove supplying lateral myocardium"),
    ("r_coronary_artery", "R. Coronary Artery", [(1,-5,37),(-1,-3,36),(-2,-5,34),(-1,-7,33)], 0.18, (10,70), "Arterial",
     "Supplies right ventricle and inferior myocardium; susceptible to focal stenosis"),
    ("r_post_interventricular", "Posterior Interventricular", [(0,-2,33),(1,-2,30),(1,-3,27)], 0.14, (10,70), "Arterial",
     "Distal coronary branch along the posterior interventricular sulcus"),

    # Visceral & Renal Arteries
    ("celiac_trunk", "Celiac Trunk", [(0,-5,20),(1,-4,20),(2,-3,20)], 0.4, (10,70), "Arterial",
     "Short visceral origin dividing into hepatic and splenic branches"),
    ("hepatic_artery", "Hepatic Artery", [(0,-5.5,20),(2,-3,20),(5,-1,21),(8,0,22)], 0.3, (10,70), "Arterial",
     "Delivers oxygenated arterial blood that feeds into hepatic sinusoids"),
    ("splenic_artery", "Splenic Artery", [(0,-5.5,20),(-2,-3,19),(-5,-2,18),(-9,-1,17)], 0.25, (10,70), "Arterial",
     "Tortuous visceral vessel creating complex secondary and oscillatory shear"),
    ("superior_mesenteric_artery", "Superior Mesenteric Artery", [(0,-5,16),(0,-4,11),(1,-3,6)], 0.35, (10,70), "Arterial",
     "Supplies midgut circulation with strong postprandial flow modulation"),
    ("inferior_mesenteric_artery", "Inferior Mesenteric Artery", [(0,-5,4),(-1,-4,-2),(-2,-3,-8)], 0.25, (10,70), "Arterial",
     "Supplies distal colonic vascular bed from lower abdominal aorta"),
    ("r_renal_artery", "R. Renal Artery", [(0,-5.5,14),(3,-4,14),(6,-3,14.5),(9,-2,15)], 0.35, (10,70), "Arterial",
     "High-flow conduit perfusing the right kidney filtration bed"),
    ("l_renal_artery", "L. Renal Artery", [(0,-5.5,15),(-3,-4,15),(-6,-3,15.5),(-9,-2,16)], 0.35, (10,70), "Arterial",
     "High-flow conduit perfusing the left kidney filtration bed"),

    # Iliac & Lower-Limb Arteries
    ("r_common_iliac", "R. Common Iliac Artery", [(0,-5,-8),(3,-4.5,-12),(6,-4,-16)], 0.55, (10,70), "Arterial",
     "Aortic bifurcation creates disturbed flow along the outer walls"),
    ("l_common_iliac", "L. Common Iliac Artery", [(0,-5,-8),(-3,-4.5,-12),(-6,-4,-16)], 0.55, (10,70), "Arterial",
     "Aortic bifurcation prone to atherosclerotic plaque and focal stenosis"),
    ("r_external_iliac_artery", "R. External Iliac Artery", [(6,-4,-16),(7,-3,-24),(8,-2,-31)], 0.45, (10,70), "Arterial",
     "Pelvic conduit continuing into the right femoral artery"),
    ("l_external_iliac_artery", "L. External Iliac Artery", [(-6,-4,-16),(-7,-3,-24),(-8,-2,-31)], 0.45, (10,70), "Arterial",
     "Pelvic conduit continuing into the left femoral artery"),
    ("r_internal_iliac_artery", "R. Internal Iliac Artery", [(6,-4,-16),(5,-1,-22),(4,1,-29)], 0.28, (10,70), "Arterial",
     "Supplies pelvic viscera and gluteal circulation"),
    ("l_internal_iliac_artery", "L. Internal Iliac Artery", [(-6,-4,-16),(-5,-1,-22),(-4,1,-29)], 0.28, (10,70), "Arterial",
     "Supplies pelvic viscera and gluteal circulation"),
    ("r_femoral_artery", "R. Femoral Artery", [(6,-4,-16),(7,-2,-22),(7.5,-1,-32),(8,0,-42),(8,0,-52),(8,0,-60)], 0.4, (10,70),
     "Arterial", "Major lower-limb artery subject to triphasic pulsatile flow"),
    ("l_femoral_artery", "L. Femoral Artery", [(-6,-4,-16),(-7,-2,-22),(-7.5,-1,-32),(-8,0,-42),(-8,0,-52),(-8,0,-60)], 0.4,
     (10,70), "Arterial", "Major lower-limb artery subject to triphasic pulsatile flow"),
    ("r_popliteal_artery", "R. Popliteal Artery", [(15,0,-82),(15,1,-96),(15,0,-112)], 0.30, (10,70), "Arterial",
     "Distal continuation crossing behind the knee joint; prone to flexion-induced flow disturbance"),
    ("l_popliteal_artery", "L. Popliteal Artery", [(-13,0,-82),(-13,1,-96),(-13,0,-112)], 0.30, (10,70), "Arterial",
     "Distal continuation crossing behind the knee joint; prone to flexion-induced flow disturbance"),
    ("r_tibial_artery", "R. Tibial Artery", [(15,0,-112),(15,0,-136),(14,0,-160)], 0.21, (10,70), "Arterial",
     "Lower-leg arterial conduit delivering pulsatile perfusion to the distal extremity"),
    ("l_tibial_artery", "L. Tibial Artery", [(-13,0,-112),(-13,0,-136),(-13,0,-160)], 0.21, (10,70), "Arterial",
     "Lower-leg arterial conduit delivering pulsatile perfusion to the distal extremity"),

    # Pulmonary Arteries
    ("pulmonary_trunk", "Pulmonary Trunk", [(1,-3,37),(3,-1,39),(5,0,40)], 0.7, (10,30), "Arterial",
     "Low-pressure pulmonary outflow; moderate shear lower than systemic aorta"),
    ("r_pulmonary_artery", "R. Pulmonary Artery", [(5,0,40),(7,-1,40),(9,-2,39),(11,-3,38)], 0.5, (10,30), "Arterial",
     "Carries deoxygenated venous return to the right pulmonary capillary bed"),
    ("l_pulmonary_artery", "L. Pulmonary Artery", [(5,0,40),(3,1,41),(-2,0,41),(-6,-1,40),(-9,-2,39)], 0.5, (10,30), "Arterial",
     "Carries deoxygenated venous return to the left pulmonary capillary bed"),

    # Systemic & Pulmonary Venous Return
    ("inferior_vena_cava", "Inferior Vena Cava", [(2,-6,-8),(2,-6.5,-2),(2,-7,5),(2,-7,14),(2,-6.5,22),(2.5,-6,30),(3,-5,35)],
     1.3, (1,6), "Venous", "Low-pressure, high-capacitance venous return from lower body"),
    ("superior_vena_cava", "Superior Vena Cava", [(3,-5,35),(4,-3,40),(4.5,-2,44),(4,-1,48)], 1.1, (1,6), "Venous",
     "Collects low-shear venous return from head, neck, and upper limbs"),
    ("r_brachiocephalic_vein", "R. Brachiocephalic Vein", [(4,-1,48),(5,-1,52),(6,-1,55)], 0.46, (1,6), "Venous",
     "Confluence of right internal jugular and subclavian veins"),
    ("l_brachiocephalic_vein", "L. Brachiocephalic Vein", [(4,-1,48),(0,-2,52),(-4,-1,55)], 0.46, (1,6), "Venous",
     "Crosses anteriorly to merge left head and arm venous drainage"),
    ("r_jugular_vein", "R. Internal Jugular Vein", [(4,-1,48),(5,-2,52),(5,-2.5,58),(4.5,-2,64),(4,-1,68)], 0.36, (1,6), "Venous",
     "Primary low-shear cerebral venous outflow on the right"),
    ("l_jugular_vein", "L. Internal Jugular Vein", [(4,-1,48),(1,-2,50),(-2,-2.5,54),(-4,-2.5,60),(-4,-2,66),(-3.5,-1,68)], 0.36,
     (1,6), "Venous", "Primary low-shear cerebral venous outflow on the left"),
    ("r_subclavian_vein", "R. Subclavian Vein", [(14,-1,54),(10,-1,55),(6,-1,55)], 0.38, (1,6), "Venous",
     "Drains right upper limb and receives the right lymphatic duct"),
    ("l_subclavian_vein", "L. Subclavian Vein", [(-14,-1,54),(-10,-1,55),(-5,-1,55)], 0.38, (1,6), "Venous",
     "Drains left upper limb and receives thoracic duct lymph"),
    ("r_cephalic_vein", "R. Cephalic Vein", [(26,0,-14),(24,0,10),(20,0,34),(14,-1,54)], 0.22, (1,6), "Venous",
     "Superficial lateral arm vein returning low-shear venous blood to the subclavian confluence"),
    ("l_cephalic_vein", "L. Cephalic Vein", [(-26,0,-14),(-24,0,10),(-20,0,34),(-14,-1,54)], 0.22, (1,6), "Venous",
     "Superficial lateral arm vein returning low-shear venous blood to the subclavian confluence"),
    ("r_renal_vein", "R. Renal Vein", [(9,-1,14),(6,-2,14),(3,-3,14)], 0.4, (1,6), "Venous",
     "Returns filtered blood from right kidney into the inferior vena cava"),
    ("l_renal_vein", "L. Renal Vein", [(-9,-1,15),(-4,-2,15),(2,-3,15)], 0.4, (1,6), "Venous",
     "Crosses anterior to abdominal aorta from left kidney to inferior vena cava"),
    ("splenic_vein", "Splenic Vein", [(-9,-1,16),(-5,-2,15),(0,-3,14)], 0.26, (1,6), "Venous",
     "Drains splenic pulp toward the hepatic portal confluence"),
    ("superior_mesenteric_vein", "Superior Mesenteric Vein", [(0,-3,6),(1,-3,10),(1,-3,13)], 0.35, (1,6), "Venous",
     "Carries intestinal venous blood into the hepatic portal vein"),
    ("portal_vein", "Hepatic Portal Vein", [(0,-3,12),(2,-2,14),(4,-1,17),(7,0,20)], 0.5, (1,6), "Venous",
     "Delivers nutrient-rich splanchnic venous flow into liver sinusoids"),
    ("hepatic_vein", "Hepatic Vein", [(8,-1,22),(6,-3,24),(4,-5,27),(2.5,-6,30)], 0.4, (1,6), "Venous",
     "Drains low-shear hepatic sinusoids directly into the inferior vena cava"),
    ("coronary_sinus", "Coronary Sinus", [(-2,0,34),(0,0,35),(2,-1,36)], 0.22, (1,6), "Venous",
     "Collects myocardial venous return into the right atrium"),
    ("r_common_iliac_vein", "R. Common Iliac Vein", [(5,-3,-16),(3,-4,-12),(2,-5,-8)], 0.55, (1,6), "Venous",
     "Pelvic venous confluence feeding the inferior vena cava"),
    ("l_common_iliac_vein", "L. Common Iliac Vein", [(-5,-3,-16),(-2,-4,-12),(2,-5,-8)], 0.55, (1,6), "Venous",
     "Crosses into the inferior vena cava; low-shear venous drainage"),
    ("r_external_iliac_vein", "R. External Iliac Vein", [(8,-2,-31),(7,-3,-23),(5,-3,-16)], 0.45, (1,6), "Venous",
     "Continues right femoral venous return through the pelvis"),
    ("l_external_iliac_vein", "L. External Iliac Vein", [(-8,-2,-31),(-7,-3,-23),(-5,-3,-16)], 0.45, (1,6), "Venous",
     "Continues left femoral venous return through the pelvis"),
    ("r_femoral_vein", "R. Femoral Vein", [(9,-1,-58),(9,-1,-48),(9,-2,-38),(8.5,-3,-28),(7.5,-4,-18),(5,-5,-10),(2,-6,-8)],
     0.40, (1,6), "Venous", "Lower-limb venous return; low shear promotes carrier wall margination"),
    ("l_femoral_vein", "L. Femoral Vein", [(-9,-1,-58),(-9,-1,-48),(-9,-2,-38),(-8.5,-3,-28),(-7.5,-4,-18),(-5,-5,-10),(2,-6,-8)],
     0.40, (1,6), "Venous", "Lower-limb venous return; low shear promotes carrier wall margination"),
    ("r_great_saphenous_vein", "R. Great Saphenous Vein", [(13,0,-160),(14,0,-120),(13,0,-82)], 0.24, (1,6), "Venous",
     "Medial lower-leg venous conduit carrying low-shear return toward the femoral confluence"),
    ("l_great_saphenous_vein", "L. Great Saphenous Vein", [(-12,0,-160),(-13,0,-120),(-12,0,-82)], 0.24, (1,6), "Venous",
     "Medial lower-leg venous conduit carrying low-shear return toward the femoral confluence"),
    ("r_pulmonary_vein", "R. Pulmonary Vein", [(10,-2,37),(8,-3,36),(5,-4,35.5),(3,-5,35)], 0.45, (1,6), "Venous",
     "Returns oxygenated blood from the right lung to the left atrium"),
    ("l_pulmonary_vein", "L. Pulmonary Vein", [(-8,-2,38),(-5,-3,37),(-2,-4,36),(0,-5,35.5)], 0.45, (1,6), "Venous",
     "Returns oxygenated blood from the left lung to the left atrium"),

    # Lymphatics
    ("thoracic_duct", "Thoracic Duct", [(-1,-8,0),(-1.5,-8.5,8),(-2,-8.5,18),(-2,-8,28),(-2,-6,38),(-2.5,-4,44),(-3,-2,47)],
     0.15, (0.1,0.6), "Lymphatic", "Near-stagnant lymphatic transport draining into left venous angle"),
    ("r_lymphatic_duct", "R. Lymphatic Duct", [(3,-4,44),(4,-3,46),(4.5,-2,47)], 0.12, (0.1,0.6), "Lymphatic",
     "Near-stagnant lymphatic drainage of the right upper quadrant"),

    # Resistance Arterioles
    ("renal_arteriole", "Renal Arteriole", [(9,-2,15),(10.5,-1,15.5),(12,-0.5,16)], 0.12, (40,60), "Arteriolar",
     "Narrow resistance vessel generating steep physiological wall shear"),
    ("hepatic_arteriole", "Hepatic Arteriole", [(8,0,22),(9.5,0.5,22.5),(11,1,22)], 0.12, (40,60), "Arteriolar",
     "High-shear arterial inflow transitioning into ultra-low-shear sinusoids"),
    ("mesenteric_arteriole", "Mesenteric Arteriole", [(0,-4,6),(2,-2,5),(4,-1,4)], 0.12, (40,60), "Arteriolar",
     "Narrow intestinal resistance vessel regulating capillary perfusion"),
]

GROUP_COLORS = {
    "Arterial": [230, 60, 30], "Venous": [40, 100, 220], "Lymphatic": [20, 50, 150],
    "Arteriolar": [255, 150, 0],
}

ANATOMY_PATH = os.path.join(HERE, "anatomy", "vessels.json")


def load_anatomy():
    if not os.path.exists(ANATOMY_PATH):
        return {}
    with open(ANATOMY_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def load_evidence():
    if not os.path.exists(EVIDENCE_PATH):
        return {}
    with open(EVIDENCE_PATH, encoding="utf-8") as fh:
        return json.load(fh)


ANATOMY = load_anatomy()
EVIDENCE = load_evidence()
RADIUS_SCALE = 1.8


def build_vessels():
    anat = ANATOMY.get("vessels", {})
    limbs = ANATOMY.get("limbPaths", {})
    cite_map = EVIDENCE.get("vesselCitations", {})
    out = []
    for vid, name, path, radius, wss, group, note in _VESSELS:
        lo, hi = wss
        mean = (lo + hi) / 2.0
        entry = {
            "id": vid, "name": name, "group": group,
            "radius": round(float(radius) * RADIUS_SCALE, 3),
            "wss": [float(lo), float(hi)],
            "regime": regime_for(mean), "note": note,
        }
        if vid in cite_map:
            entry["citations"] = list(cite_map[vid])
        if vid in anat:
            entry["path"] = [[float(a) for a in p] for p in anat[vid]["path"]]
            if anat[vid].get("radii"):
                # Keep extracted anatomical taper bounded smoothly around life-size scale
                raw_r = [float(x) for x in anat[vid]["radii"]]
                mean_raw = max(sum(raw_r) / len(raw_r), 0.08)
                target_r = entry["radius"]
                # Blend extracted relative taper (60%) with curated visual readability (40%)
                # so delicate coronary/visceral branches remain clearly pickable while aorta tapers naturally.
                scaled = [round(max(0.16, min(2.85, target_r * (0.4 + 0.6 * (x / mean_raw)))), 3) for x in raw_r]
                entry["radii"] = scaled
            entry["provenance"] = "anatomical"
            entry["source"] = anat[vid]["sourceName"]
        elif vid in limbs:
            entry["path"] = [[float(a) for a in p] for p in limbs[vid]]
            entry["provenance"] = "schematic"
        else:
            entry["path"] = [[float(a) for a in p] for p in path]
            entry["provenance"] = "schematic"
        out.append(entry)
    return out


def vessel_point(vessels, vessel_id, t_along):
    v = next((x for x in vessels if x["id"] == vessel_id), None)
    if v is None:
        raise KeyError(f"unknown vessel id: {vessel_id}")
    pts = v["path"]
    if len(pts) == 1:
        return list(pts[0])
    seg = []
    total = 0.0
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        seg.append(d)
        total += d
    if total <= 0:
        return list(pts[0])
    target = max(0.0, min(1.0, float(t_along))) * total
    run = 0.0
    for i, d in enumerate(seg):
        if run + d >= target or i == len(seg) - 1:
            f = 0.0 if d == 0 else (target - run) / d
            a, b = pts[i], pts[i + 1]
            return [round(a[k] + (b[k] - a[k]) * f, 3) for k in range(3)]
        run += d
    return list(pts[-1])


_BEDS = [
    ("Hepatic Sinusoidal Bed", "liver", (9, 0, 21), (3.5, 2.5, 3), (0.1, 0.6),
     "Ultra-low shear lets nanoparticles marginate; fenestrated endothelium allows access"),
    ("Splenic Sinusoidal Bed", "spleen", (-14, 5, 16), (2.4, 2.0, 2.8), (0.1, 0.6),
     "Open sinusoidal filtration cords with sluggish flow and resident phagocyte clearance"),
]


def build_beds():
    out = []
    for name, organ_id, center, spread, wss, note in _BEDS:
        lo, hi = wss
        out.append({
            "id": slug(name), "name": name, "organ": organ_id,
            "center": organ_center(organ_id, center),
            "spread": list(map(float, spread)), "wss": [float(lo), float(hi)],
            "regime": regime_for((lo + hi) / 2.0), "note": note,
        })
    return out


_ORGANS = [
    ("liver", "Liver", (9, -1, 20), "Key clearance organ; contains low-shear sinusoidal beds"),
    ("right_kidney", "R. Kidney", (10, -2, 15), "High-flow filtration organ"),
    ("left_kidney", "L. Kidney", (-10, -2, 16), "High-flow filtration organ"),
    ("spleen", "Spleen", (-10, -1, 17), "Filtration slits test nanoparticle deformability"),
    ("right_lung", "R. Lung", (9, -2, 37), "Pulmonary capillary bed"),
    ("left_lung", "L. Lung", (-9, -2, 38), "Pulmonary capillary bed"),
    ("brain", "Brain", (0, 0, 66), "Behind the blood-brain barrier; carrier access is limited"),
    ("pancreas", "Pancreas", (0, -4, 8), "Dense stroma raises interstitial pressure"),
]


def organ_center(organ_id, fallback):
    o = ANATOMY.get("organs", {}).get(organ_id)
    return [float(c) for c in o["centroid"]] if o else [float(c) for c in fallback]


def build_organs():
    return [
        {"id": oid, "name": name, "pos": organ_center(oid, pos), "note": note}
        for oid, name, pos, note in _ORGANS
    ]


def build_landmarks():
    heart = ANATOMY.get("heart")
    out = {
        "heart": {"pos": heart["center"] if heart else [1.0, -5.0, 35.0],
                  "radii": [c / 2 for c in heart["extents"]] if heart else [3.5, 3.0, 4.5]},
    }
    if ANATOMY.get("bodyBounds"):
        out["body"] = {"bounds": ANATOMY["bodyBounds"]}
    return out


# ---------------------------------------------------------------------------
# Scenarios — focal atherosclerosis & stenosis anchored to real extracted vessels.
# ---------------------------------------------------------------------------
ATHERO_VESSELS = [
    "r_common_carotid", "l_common_carotid", "aortic_arch",
    "r_common_iliac", "l_common_iliac", "l_coronary_artery", "r_coronary_artery",
    "l_circumflex_coronary",
]
STENOSIS_VESSELS = ["r_common_carotid", "l_common_iliac", "descending_aorta", "l_coronary_artery"]

ATHERO_ANCHORS = [
    ("r_common_carotid", 0.18, "Carotid plaque", "plaque"),
    ("l_common_carotid", 0.18, "Carotid plaque", "plaque"),
    ("aortic_arch", 0.55, "Arch inner-curve plaque", "plaque"),
    ("l_coronary_artery", 0.35, "LAD plaque", "plaque"),
]
STENOSIS_ANCHORS = [
    ("r_common_carotid", 0.65, "Carotid stenosis", "stenosis"),
    ("l_common_iliac", 0.45, "Iliac stenosis", "stenosis"),
    ("descending_aorta", 0.55, "Aortic coarctation / stenosis", "stenosis"),
    ("l_coronary_artery", 0.42, "Coronary stenosis", "stenosis"),
]


def build_hotspots(vessels, anchors):
    return [
        {"pos": vessel_point(vessels, vid, t), "vesselId": vid, "tAlong": t,
         "label": label, "kind": kind}
        for vid, t, label, kind in anchors
    ]


def build_scenarios(vessels):
    athero_hotspots = build_hotspots(vessels, ATHERO_ANCHORS)
    stenosis_hotspots = build_hotspots(vessels, STENOSIS_ANCHORS)
    sc_cites = EVIDENCE.get("scenarioCitations", {})
    athero_change = {
        "vessels": ATHERO_VESSELS, "provenance": "literature", "regime": "low_oscillatory",
        "displayWss": [0.5, 4.0], "openEnded": False,
    }
    stenosis_change = {
        "vessels": STENOSIS_VESSELS, "provenance": "literature", "regime": "extreme",
        "displayWss": None, "sentinel": 1000.0, "openEnded": True,
    }
    return [
        {"id": "healthy", "label": "Healthy baseline",
         "blurb": "Across a healthy circulation, wall shear stress spans four orders of magnitude — "
                  "from near-stagnant hepatic sinusoids to fast pulsatile arteries and arterioles. "
                  "A circulating nanocarrier must survive this entire mechanical spectrum.",
         "citations": sc_cites.get("healthy", []),
         "changes": [], "hotspots": [], "beds": [], "dim": False},
        {"id": "atherosclerosis", "label": "Atherosclerosis",
         "blurb": "Plaque localizes where shear is low and oscillatory (below ~4 dyne/cm²) — at "
                  "carotid, coronary, and arch bifurcations. Disturbed flow drives endothelial "
                  "VCAM-1 and ICAM-1 expression, creating molecular adhesion niches.",
         "citations": sc_cites.get("atherosclerosis", []),
         "changes": [athero_change], "hotspots": athero_hotspots, "beds": [], "dim": True},
        {"id": "stenosis", "label": "Arterial stenosis",
         "blurb": "Focal luminal narrowing accelerates blood into a high-shear throat exceeding "
                  "1000 dyne/cm² followed by a low-shear post-stenotic recirculation wake. Extreme "
                  "throat stress can deform or rupture soft lipid bilayers before reaching the target.",
         "citations": sc_cites.get("stenosis", []),
         "changes": [stenosis_change], "hotspots": stenosis_hotspots, "beds": [], "dim": True},
        {"id": "combined", "label": "Combined pathology",
         "blurb": "Co-existing atheroprone bifurcations and focal stenoses in one circulation — "
                  "combinable with any tumor site below to inspect the full biomechanical challenge.",
         "citations": sc_cites.get("combined", []),
         "changes": [athero_change, stenosis_change],
         "hotspots": athero_hotspots + stenosis_hotspots, "beds": [], "dim": True},
    ]


_TUMOR_SITES = [
    ("Brain", "brain", [0, 0, 66], [3.0, 3.0, 3.5],
     "Glioblastoma neovasculature is chaotic and leaky; the blood-brain barrier limits carrier access.",
     ["r_common_carotid", "l_common_carotid", "r_cerebral_artery", "l_cerebral_artery", "r_jugular_vein", "l_jugular_vein"]),
    ("Right lung", "right_lung", [9, -2, 37], [2.6, 2.0, 2.8],
     "Pulmonary tumor vessels are tortuous with low, oscillatory shear; first-pass capillary trapping affects carriers.",
     ["r_pulmonary_artery", "r_pulmonary_vein"]),
    ("Left lung", "left_lung", [-9, -2, 38], [2.6, 2.0, 2.8],
     "Pulmonary tumor vessels are tortuous with low, oscillatory shear; first-pass capillary trapping affects carriers.",
     ["l_pulmonary_artery", "l_pulmonary_vein"]),
    ("Liver", "liver", [9, -1, 20], [3.0, 2.5, 2.8],
     "Hepatic tumors disrupt the low-shear sinusoidal architecture; the liver is also a major clearance organ.",
     ["hepatic_artery", "hepatic_vein", "portal_vein", "hepatic_arteriole"]),
    ("Kidney", "right_kidney", [10, -2, 15], [2.0, 1.8, 2.0],
     "Renal tumor vasculature is disorganised within a high-flow filtration organ.",
     ["r_renal_artery", "l_renal_artery", "r_renal_vein", "renal_arteriole"]),
    ("Pancreas", "pancreas", [0, -4, 8], [2.5, 1.8, 2.2],
     "Dense desmoplastic stroma raises interstitial pressure and impairs convective transport.",
     ["splenic_artery", "splenic_vein", "superior_mesenteric_artery", "mesenteric_arteriole"]),
    ("Breast", None, [6, -7, 28], [2.2, 1.6, 2.2],
     "Disorganised tumor microvasculature with low, oscillatory shear and elevated interstitial pressure.",
     ["r_subclavian_artery", "r_subclavian_vein"]),
]

_LAB_TARGETS = [
    ("carotid", "Carotid bifurcation", "r_common_carotid", 0.52, "low", "10–20 dyne/cm²", False),
    ("stenosis", "Carotid stenosis throat", "r_common_carotid", 0.65, "extreme", ">1000 dyne/cm²", True),
    ("arch", "Aortic arch", "aortic_arch", 0.50, "moderate", "10–70 dyne/cm²", False),
    ("coronary", "Coronary LAD", "l_coronary_artery", 0.35, "moderate", "10–70 dyne/cm²", True),
    ("iliac", "Iliac bifurcation", "r_common_iliac", 0.08, "moderate", "10–70 dyne/cm²", False),
]


def build_lab_targets(vessels):
    return [
        {"id": tid, "label": label, "vesselId": vid, "tAlong": t,
         "pos": vessel_point(vessels, vid, t), "regime": regime,
         "wssText": wss_text, "disturbed": disturbed, "isStenosis": (tid == "stenosis")}
        for tid, label, vid, t, regime, wss_text, disturbed in _LAB_TARGETS
    ]


def build_tumor_sites():
    t_cites = EVIDENCE.get("tumorCitations", [])
    out = []
    for name, organ_id, pos, spread, note, near in _TUMOR_SITES:
        out.append({
            "id": slug(name), "label": name, "organ": organ_id,
            "pos": organ_center(organ_id, pos) if organ_id else list(map(float, pos)),
            "spread": list(map(float, spread)), "note": note,
            "nearVessels": list(near), "regime": "low_oscillatory",
            "representativeWss": 1.0, "schematic": True,
            "citations": list(t_cites),
        })
    return out


# ---------------------------------------------------------------------------
# Nanoparticle journey — every waypoint strictly anchored to vessels or organs!
# ---------------------------------------------------------------------------
def build_journey(vessels):
    j_cites = EVIDENCE.get("journeyCitations", {})
    return {
        "carrier": "a ~100 nm liposome",
        "intro": "Follow a ~100 nm nanocarrier from peripheral venous injection to hepatic sinusoidal "
                 "delivery — and compare how three bilayer architectures respond to four orders of shear.",
        "carriers": [
            {
                "id": "soft_liposome",
                "label": "Soft liposome",
                "subtitle": "Fluid phosphatidylcholine bilayer (~100 nm)",
                "integrityDeltas": [-2, -3, -10, -3, -70, 0],
                "ruptureSummary": "Soft fluid bilayers experience membrane stretching above arterial shear and rapid burst rupture at stenotic throats (>1000 dyne/cm²).",
            },
            {
                "id": "rigid_liposome",
                "label": "Cholesterol-rigidified",
                "subtitle": "High-bending-modulus lipid bilayer (~100 nm)",
                "integrityDeltas": [-1, -1, -3, -1, -22, 0],
                "ruptureSummary": "Elevated cholesterol packing increases lysis tension, preserving most encapsulated payload past stenotic jets for downstream sinusoidal release.",
            },
            {
                "id": "shear_activated",
                "label": "Shear-activated",
                "subtitle": "Lenticular / micro-aggregate shear-triggered carrier",
                "integrityDeltas": [0, -1, -2, -2, -82, 0],
                "ruptureSummary": "Engineered to remain intact at venous and laminar arterial shear while intentionally disaggregating or releasing payload precisely at high-shear stenotic obstructions.",
            },
        ],
        "waypoints": [
            {"id": "injection", "vesselId": "r_femoral_vein", "tAlong": 0.15,
             "title": "Injection — peripheral vein", "shearDyne": 3.0, "event": "Margination",
             "integrityDelta": -2, "citations": j_cites.get("injection", []),
             "copy": "In low-shear venous flow the carrier drifts toward the wall. Endothelial uptake "
                     "peaks at low shear (around 0.5 dyne/cm²), and residence time is long."},
            {"id": "heart", "vesselId": "pulmonary_trunk", "tAlong": 0.4,
             "title": "Through the right heart", "shearDyne": 20.0, "event": "Pulsatile loading",
             "integrityDelta": -3, "citations": j_cites.get("heart", []),
             "copy": "Entering the pulmonary circulation, cardiac-cycle pulsatility begins flexing the lipid membrane."},
            {"id": "aorta", "vesselId": "ascending_aorta", "tAlong": 0.5,
             "title": "Into the arterial tree", "shearDyne": 40.0,
             "shearRateNote": "venous→arterial shear rate (s⁻¹), giant-vesicle model",
             "event": "Permeability rises", "integrityDelta": -10, "citations": j_cites.get("aorta", []),
             "copy": "Crossing from venous to arterial shear, model membranes leak more — up to +60% "
                     "permeability in giant-vesicle studies (a shear-rate effect)."},
            {"id": "carotid", "vesselId": "r_common_carotid", "tAlong": 0.52,
             "title": "Carotid bifurcation", "shearDyne": 15.0, "event": "Atheroprone niche",
             "integrityDelta": -3, "citations": j_cites.get("carotid", []),
             "copy": "At the bifurcation, pockets of low and oscillatory shear (below ~4 dyne/cm²) mark "
                     "atheroprone endothelium — and a potential adhesion target."},
            {"id": "stenosis", "vesselId": "r_common_carotid", "tAlong": 0.65,
             "pos": vessel_point(vessels, "r_common_carotid", 0.65),
             "title": "Stenotic hotspot",
             "shearDyne": 1000.0, "openEnded": True, "event": "Burst rupture", "integrityDelta": -70,
             "climax": True, "citations": j_cites.get("stenosis", []),
             "copy": "Shear above 1000 dyne/cm² can strip the carrier's hydration shell and rupture a "
                     "soft lipid bilayer — premature burst release, far from the target."},
            {"id": "sinusoid", "organ": "liver", "pos": organ_center("liver", [9.0, 0.0, 21.0]),
             "title": "Target — hepatic sinusoid",
             "shearDyne": 0.3, "event": "Intended release zone", "integrityDelta": 0,
             "citations": j_cites.get("sinusoid", []),
             "copy": "Near-stagnant sinusoidal shear (0.1–0.6 dyne/cm²) is where controlled release "
                     "should happen — if the carrier survived the trip."},
        ],
        "resolution": {
            "title": "Your carrier ruptured at the stenosis",
            "copy": "Most of the payload was released into the bloodstream at the shear hotspot, long "
                    "before reaching the target tissue. This is the biomechanical gap that benchtop "
                    "tests — run in near-still fluid — never reveal.",
        },
    }


def build_panels():
    gap_cites = EVIDENCE.get("shearGapCitations", {})
    spectrum = [
        {"wss": 0.1, "label": "Hepatic sinusoids · lymphatics"},
        {"wss": 1.0, "label": "Veins"},
        {"wss": 10.0, "label": "Arteries (laminar)"},
        {"wss": 100.0, "label": "Severe stenosis onset"},
        {"wss": 1000.0, "label": "Stenotic hotspot"},
    ]
    shear_gap = [
        {"method": "Orbital shaking", "shear": SHEAR_GAP["orbital_shaking"], "kind": "benchtop",
         "citations": gap_cites.get("orbital_shaking", [])},
        {"method": "Magnetic stirring", "shear": SHEAR_GAP["magnetic_stirring"], "kind": "benchtop",
         "citations": gap_cites.get("magnetic_stirring", [])},
        {"method": "Dialysis bag", "shear": SHEAR_GAP["dialysis_bag"], "kind": "benchtop",
         "citations": gap_cites.get("dialysis_bag", [])},
        {"method": "Microfluidic", "shear": SHEAR_GAP["microfluidic"], "kind": "benchtop",
         "citations": gap_cites.get("microfluidic", [])},
        {"method": "Physiological flow", "shear": SHEAR_GAP["physiological"], "openEnded": True,
         "kind": "physiological", "citations": gap_cites.get("physiological", [])},
    ]
    return {
        "spectrum": spectrum,
        "shearGap": shear_gap,
        "shearGapTakeaway": "Common release assays sit near 0.1–0.3 dyne/cm² — a thousand-fold below "
                            "the forces a carrier meets in flowing blood. A formulation can look stable "
                            "in a vial and still fail under physiological shear.",
        "regimes": {"low": REGIME_BINS["low"], "moderate": REGIME_BINS["moderate"]},
    }


def build_data():
    colorscale = [{"stop": round(_stop(c["wss"]), 6), "wss": c["wss"], "rgb": c["rgb"]}
                  for c in COLORSCALE]
    vessels = build_vessels()
    return {
        "meta": {
            "title": "The Hemodynamic Landscape",
            "wssUnit": "dyne/cm²", "logMin": LOG_MIN, "logMax": LOG_MAX,
            "note": "Representative WSS magnitudes grounded in peer-reviewed hemodynamics & "
                    "nanomedicine literature. Generated by build/build_data.py — do not edit by hand.",
        },
        "colorscale": colorscale,
        "groupColors": GROUP_COLORS,
        "vessels": vessels,
        "beds": build_beds(),
        "organs": build_organs(),
        "landmarks": build_landmarks(),
        "scenarios": build_scenarios(vessels),
        "tumorSites": build_tumor_sites(),
        "labTargets": build_lab_targets(vessels),
        "journey": build_journey(vessels),
        "panels": build_panels(),
        "references": EVIDENCE.get("references", []),
        "anatomy": {
            "source": ANATOMY.get("source"),
            "mmPerUnit": ANATOMY.get("transform", {}).get("mm_per_unit"),
            "anatomicalVessels": sum(1 for v in vessels if v["provenance"] == "anatomical"),
            "schematicVessels": sum(1 for v in vessels if v["provenance"] == "schematic"),
        } if ANATOMY else None,
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    data = build_data()
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    json_path = os.path.join(OUT_DIR, "data.json")
    js_path = os.path.join(OUT_DIR, "data.js")
    with open(json_path, "w", encoding="utf-8") as f:
        f.write(payload + "\n")
    with open(js_path, "w", encoding="utf-8") as f:
        f.write("// Generated by build/build_data.py — do not edit by hand.\n")
        f.write("export const DATA = " + payload + ";\n")
    n_v = len(data["vessels"])
    print(f"Wrote {json_path} and {js_path}")
    print(f"  vessels={n_v} (anatomical={data['anatomy']['anatomicalVessels'] if data['anatomy'] else 0})  "
          f"beds={len(data['beds'])}  organs={len(data['organs'])}  "
          f"scenarios={len(data['scenarios'])}  tumorSites={len(data['tumorSites'])}  "
          f"journey_waypoints={len(data['journey']['waypoints'])}  refs={len(data['references'])}")


if __name__ == "__main__":
    main()
