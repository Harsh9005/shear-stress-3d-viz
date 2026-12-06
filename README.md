# The Hemodynamic Landscape

[![License: MIT](https://img.shields.io/badge/code-MIT-blue.svg)](LICENSE)
[![Anatomy: CC BY-SA](https://img.shields.io/badge/anatomy-CC_BY--SA_2.1_JP-lightgrey.svg)](docs/assets/anatomy/LICENSE)
[![WebGL](https://img.shields.io/badge/WebGL-Three.js-orange.svg)](https://threejs.org)
[![Literature: 45 Verified DOIs](https://img.shields.io/badge/literature-45_verified_DOIs-22d3ee.svg)](build/literature_evidence.json)
[![Live demo](https://img.shields.io/badge/demo-GitHub_Pages-36d0e0.svg)](https://harsh9005.github.io/shear-stress-3d-viz/)

> **An interactive 3D map of wall shear stress (WSS) across the human circulatory system — and the mechanical forces a circulating nanocarrier must survive.**

A nanomedicine traveling through the bloodstream encounters wall shear stress spanning **four orders of magnitude**, from near-stagnant hepatic sinusoids (`0.1–0.6 dyne/cm²`) to focal stenotic throats exceeding `1000 dyne/cm²` (`>28,000 s⁻¹` at nominal blood viscosity `3.5 cP`). This project turns that biomechanical landscape into a quantitative, explorable WebGL experience backed by 45 peer-reviewed studies.

**▶ [Open the live experience](https://harsh9005.github.io/shear-stress-3d-viz/)**

![The Hemodynamic Landscape](media/demo-v3.gif)

---

## What it does

The circulatory tree renders **74 WSS-colored vessels** inside a segmented human cadaver body shell containing the brain, lungs, liver, spleen, pancreas, kidneys, an optional thoracic rib cage, and a beating anatomical heart opened by a torso cutaway. **47 of the 74 vessel centerlines and local lumen radii come directly from named BodyParts3D anatomical meshes** (with **928 / 928 = 100%** strict containment inside the 64,000-face body surface), paired with 27 schematic distal continuations labeled explicitly in tooltips.

| Feature | Details |
|---|---|
| **Scenario explorer** | Switch across healthy baseline, atherosclerosis, arterial stenosis, and combined pathology. Affected vessels re-color with focal stenotic pinching, hotspots ignite, and inline citation pills link directly to the underlying literature. |
| **Multi-site tumors** | Toggle combinable tumors across **seven anatomical sites** (brain, right lung, left lung, liver, kidney, pancreas, breast). Each site flags abnormal low and oscillatory tumor microvascular shear alongside elevated interstitial fluid pressure. |
| **Three-carrier nanoparticle journey** | Follow a custom 3D PEGylated nanocarrier (`docs/assets/nanocarrier.glb`) across six vascular waypoints while comparing **Soft liposome**, **Cholesterol-rigidified**, and **Shear-activated** architectures in real time as carrier integrity drops through the `>1000 dyne/cm²` stenosis. |
| **High-resolution flow simulation** | GPU blood-flow particles stream along every vessel with a pulsatile parabolic velocity profile and shear-driven wall margination, adapting particle count automatically to hold framerate. |
| **Simulation lab** | Zoom into five focal vascular landmarks (carotid bifurcation, carotid stenosis throat, aortic arch, coronary LAD, iliac bifurcation) or any active tumor. Surrounding vessels dim automatically while a live cross-section canvas displays the constricted velocity profile, recirculation wake, and wall shear rate. |
| **Verified literature library** | Click **`References (45)`** or any inline citation pill to search all 45 DOI-verified peer-reviewed studies with direct DOI links and quantitative takeaways. |
| **Inspection and accessibility tools** | Five camera presets (`Full body`, `Cardiac`, `Carotid`, `Abdomen`, `Lateral`), a live `dyne/cm² ↔ Pa` unit toggle, high-resolution PNG snapshot export, a colorblind-safe cividis palette, keyboard shortcuts, reduced-motion support, and responsive mobile controls. |

> Particle motion (parabolic/constricted profile and shear-driven margination) is physically motivated and **illustrative idealized flow**, labeled in-app as schematic alongside the quantitative peer-reviewed WSS intervals.

| Healthy baseline (`74` vessels · `45` references) | Arterial stenosis scenario |
|:---:|:---:|
| ![Healthy baseline](media/hero.png) | ![Scenario: arterial stenosis](media/scenario-stenosis.png) |

| Multi-site tumors (brain, right lung, liver) | Nanoparticle journey — burst rupture at stenosis |
|:---:|:---:|
| ![Multi-site tumors](media/tumors.png) | ![Nanoparticle journey — rupture at the stenosis](media/journey.png) |

| Simulation lab — carotid stenosis throat & recirculation wake |
|:---:|
| ![Simulation lab: carotid stenosis throat](media/simlab.png) |

---

## The wall shear stress landscape

Representative WSS intervals across physiological, pathological, and benchtop regimes from the verified 45-paper corpus in [`build/literature_evidence.json`](build/literature_evidence.json):

| Vascular or assay regime | WSS (`dyne/cm²`) | Nominal shear rate (`s⁻¹`) | Hemodynamic and nanomedicine significance | Key peer-reviewed sources |
|:---|:---:|:---:|:---|:---|
| **Benchtop release assays** (orbital shaking, stirring, dialysis) | `0.001–0.3` | `<10` | Sit 10²–10⁴-fold below physiological arterial shear (the **Shear Gap**), masking flow-induced payload leakage | [Bai 2007](https://doi.org/10.1002/jps.20818), [Martinez 2020](https://doi.org/10.1016/j.xphs.2019.11.008), [Färber 2022](https://doi.org/10.1016/j.bbagen.2022.130199) |
| **Hepatic sinusoids & lymphatics** | `0.1–0.6` | `3–17` | Near-stagnant flow across fenestrated sinusoidal endothelium promotes hepatic clearance and macrophage uptake | [Malek 1999](https://doi.org/10.1001/jama.282.21.2035), [Bhowmick 2012](https://doi.org/10.1016/j.jconrel.2011.09.067) |
| **Systemic venous circulation** | `1–6` | `29–170` | Low-pressure capacitance return; slow wall velocities allow gradual carrier margination | [Malek 1999](https://doi.org/10.1001/jama.282.21.2035), [Reneman 2009](https://doi.org/10.1016/j.artres.2009.02.005) |
| **Atherosclerosis-prone sites** | `<4` (oscillatory) | `<115` | Low and reversing shear at outer bifurcation walls upregulates VCAM-1/ICAM-1 and accelerates plaque growth | [Ku 1985](https://doi.org/10.1161/01.atv.5.3.293), [Chappell 1998](https://doi.org/10.1161/01.res.82.5.532), [Stone 2012](https://doi.org/10.1161/circulationaha.112.096438) |
| **Hepatic portal vein** | `10.1–19.1` | `290–545` | Elevated pre-sinusoidal splanchnic inflow before the steep drop into liver sinusoids | [Wei 2017](https://doi.org/10.3748/wjg.v23.i18.3279) |
| **Common carotid & aortic arch** | `10–20` (`4.7–40` aorta) | `290–1,140` | Unidirectional laminar shear maintains a quiescent, atheroprotective endothelium | [Samijo 1998](https://doi.org/10.1016/s0008-6363(98)00074-1), [Cheng 2003](https://doi.org/10.1152/ajpheart.00641.2002), [Harloff 2010](https://doi.org/10.1002/mrm.22383) |
| **Coronary & limb arteries** | `10–70` | `290–2,000` | High-flow pulsatile systemic delivery conduits | [Malek 1999](https://doi.org/10.1001/jama.282.21.2035), [De Nisco 2024](https://doi.org/10.1161/atvbaha.123.320337) |
| **Resistance arterioles** | `20–100` (typ. `~55`) | `570–2,860` | Highest physiological microvascular wall shear stress | [Koutsiaris 2007](https://doi.org/10.1177/0006355x2007044005006008), [Reneman 2009](https://doi.org/10.1016/j.artres.2009.02.005) |
| **Tumor microvasculature** | Low & oscillatory | Erratic | Tortuous angiogenic vessels, compressed lumens, and elevated interstitial fluid pressure impair penetration | [Hassid 2006](https://doi.org/10.1158/0008-5472.can-05-3289), [Stylianopoulos 2013](https://doi.org/10.1158/0008-5472.can-12-4521), [Kingston 2021](https://doi.org/10.1021/acsnano.1c04510) |
| **Focal severe stenosis** | `100–>1000` | `2,860–>28,000` | Extreme throat shear strips hydration shells, ruptures soft lipid bilayers, and activates shear-responsive carriers | [Bark 2010](https://doi.org/10.1016/j.jbiomech.2010.07.011), [Holme 2012](https://doi.org/10.1038/nnano.2012.84), [Korin 2012](https://doi.org/10.1126/science.1217815), [Westein 2013](https://doi.org/10.1073/pnas.1209905110) |

All values rendered by the WebGL app and the static figures come from one single source of truth (`build/build_data.py` + `build/literature_evidence.json` → `docs/data/data.{json,js}`), checked continuously by **31 automated pytest invariants** covering schema validity, WSS allowlist bounds, citation integrity, anatomical containment, and asset license boundaries.

---

## Static figures

Four dark-theme (`#0B0E16`) publication plates generated from `docs/data/data.json` with 3D Blender Cycles anatomical and biophysical studio renders (`300 dpi` PNG and vector PDF in `figures/`):

| Anatomical WSS atlas & 4-decade spectrum | Pathological vascular remodeling |
|:---:|:---:|
| ![Anatomical WSS map](figures/wss_map.png) | ![Pathological scenarios](figures/scenarios.png) |

| Benchtop hardware & the 6-decade Shear Gap | Nanocarrier mechanobiology & survival trajectories |
|:---:|:---:|
| ![The Shear Gap](figures/shear_gap.png) | ![Nanocarrier WSS spectrum](figures/spectrum.png) |

*Static figure note: The four static plates were composed with Antigravity (Gemini), Blender Cycles, and Matplotlib using quantitative values drawn from the 45 DOI-verified studies in `build/literature_evidence.json`; all outputs were audited for numerical accuracy, colorblind legibility, and visual quality before release.*

---

## Run it locally

The interactive app is a zero-build static Three.js site using ES modules from a pinned CDN, so serve `docs/` over local HTTP:

```bash
cd docs
python3 -m http.server 8000
# Open http://localhost:8000/
```

Rebuild the single source of truth, run the 31-test verification suite, and regenerate the static figures:

```bash
# Rebuild docs/data/data.{json,js} from build/build_data.py + build/literature_evidence.json
python3 build/build_data.py
python3 -m pytest build/ -q       # 31 invariants covering schema, WSS bounds, citations, and anatomy

# Regenerate static figures (standalone vector fallback without external 3D renders)
pip install -r requirements.txt
python3 figures/generate_static_figures.py
```

---

## How it is built

```text
docs/                             # GitHub Pages site (interactive WebGL app)
  index.html                      #   layout + pinned Three.js import map + References modal
  css/style.css                   #   dark obsidian glassmorphic UI (responsive, reduced-motion)
  js/                             #   main · anatomy · colorscale · vessels · flow · panels
                                  #   · scenarios · tumors · journey · simlab · ui
  data/data.{json,js}             #   generated single source of truth (74 vessels, 45 refs)
  assets/nanocarrier.glb          #   custom 3D PEGylated nanocarrier (MIT)
  assets/anatomy/*.glb            #   BodyParts3D body, organs, heart, rib cage (CC BY-SA 2.1 JP)
build/
  build_data.py                   # canonical WSS, scenarios, tumors, journey, and lab targets
  literature_evidence.json        # 45 DOI-verified peer-reviewed references & claim mappings
  allowed_wss.py                  # defensible physiological/pathological WSS allowlist
  build_nanocarrier_glb.py        # reproducible generator for docs/assets/nanocarrier.glb
  test_build_data.py              # schema, WSS allowlist, and citation-integrity tests
  test_anatomy_fit.py             # provenance, anchor-integrity, containment, and license guards
  anatomy/                        # offline BodyParts3D extraction pipeline (trimesh)
    fetch_source.py               #   downloads the 547 MB BodyParts3D archive into gitignored cache
    parts.py                      #   curated FMA-id → vessel/organ role map
    source.py                     #   archive reader resolving composite meshes and pruning debris
    fit_transform.py              #   solves source → scene transform from aortic landmarks
    centerline.py                 #   geodesic centerline + local radius extraction
    limbs.py                      #   anatomical limb-axis seating for distal schematic vessels
    build_anatomy.py              #   builds docs/assets/anatomy/*.glb + vessels.json
    check_containment.py          #   verifies 928/928 = 1.000 strict vessel containment
figures/
  generate_static_figures.py      # dark-theme publication plates (PNG + PDF) from data.json
tools/
  capture.mjs                     # headless Chrome capture for stills and orbit GIF
  capture-hero-reel.mjs           # 3-act 2x Retina Metal hero reel capture (media/demo-v3.gif)
  color-probe.mjs                 # WebGL colorscale perceptual fidelity audit (median ΔE)
```

Rebuilding the BodyParts3D anatomy meshes is optional because the decimated `.glb` assets and extracted centerlines are committed:

```bash
pip install trimesh fast-simplification rtree
python3 build/anatomy/fetch_source.py        # 547 MB, cached and gitignored
python3 build/anatomy/fit_transform.py       # solve and record the coordinate fit
python3 build/anatomy/build_anatomy.py       # extract meshes, centerlines, and local radii
python3 build/anatomy/check_containment.py --write
python3 build/build_data.py                  # fold centerlines + literature into data.{json,js}
```

- **Rendering** — `WebGLRenderer` with calibrated `UnrealBloomPass` (audited with `tools/color-probe.mjs` for `median ΔE = 3.04`), `OrbitControls`, a custom Fresnel/emissive vessel shader with vertex-level stenotic lumen pinching, a Fresnel-lit tissue shader, and instanced GPU flow particles.
- **Anatomy and provenance** — Every vessel carries explicit `provenance` (`anatomical` with its named BodyParts3D FMA source, or `schematic`). Decimated meshes ship in scene coordinates so the browser performs zero runtime alignment math, while the body renders front-faces before interior vessels so translucent skin preserves internal color fidelity.
- **Single source of truth** — `build_data.py` merges `build/anatomy/vessels.json` and `build/literature_evidence.json`, validates every numerical interval against `allowed_wss.py`, and emits `data.json` plus ES module `data.js` so the web app and static figures share identical verified data.
- **Color scale** — Logarithmic WSS mapping (`0.1 → 1000 dyne/cm²`) owned by `colorscale.js`, paired with a cividis colorblind-safe alternative.

---

## License and provenance

Source code, custom nanocarrier asset (`docs/assets/nanocarrier.glb`), and static figures: MIT — see [LICENSE](LICENSE).

**Anatomy assets are under separate terms.** `docs/assets/anatomy/*.glb` and `build/anatomy/vessels.json` are derived from BodyParts3D and are licensed under **Creative Commons Attribution-Share Alike 2.1 Japan**:

> BodyParts3D, © The Database Center for Life Science
> licensed under [CC Attribution-Share Alike 2.1 Japan](https://creativecommons.org/licenses/by-sa/2.1/jp/deed.en)

See [docs/assets/anatomy/LICENSE](docs/assets/anatomy/LICENSE) for the full attribution notice and processing record.

WSS magnitudes shown here are representative intervals synthesized from peer-reviewed hemodynamics and nanomedicine literature for visualization and educational exploration.
