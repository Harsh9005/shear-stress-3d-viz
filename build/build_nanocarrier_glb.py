"""
build_nanocarrier_glb.py — run inside Blender 5.0.1 (--background --python) to generate a
photorealistic cutaway phospholipid bilayer liposome nanocarrier (docs/assets/nanocarrier.glb)
for the 3D Nanoparticle Journey mode.

Geometry:
- 270-degree cutaway hollow outer hydrophilic headgroup leaflet (glossy clinical teal-cyan)
- 270-degree cutaway inner hydrophilic headgroup leaflet (deep ocean teal)
- 270-degree golden-amber hydrophobic acyl-chain bilayer core sandwiched cleanly between leaflets,
  with crisp cross-sectional end-caps sealing the 90-degree cutaway window
- 18 luminous encapsulated therapeutic payload nanospheres inside the aqueous lumen
- 28 delicate PEG-2000 steric corona filaments on the outer leaflet surface

License: original procedural asset generated for this repository (MIT), stored at
docs/assets/nanocarrier.glb OUTSIDE CC BY-SA docs/assets/anatomy/.
"""
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector

OUT_PATH = "/Users/harsh/shear-stress-3d-viz/docs/assets/nanocarrier.glb"


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, base_rgba, roughness=0.28, metallic=0.05, emit_rgba=None, emit_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emit_rgba is not None and emit_strength > 0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emit_rgba
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat


def build_cutaway_shell(name, r_inner, r_outer, mat, seg_phi=28, seg_theta=40, cut_angle=math.radians(95)):
    """Build a watertight revolved 3D spherical shell spanning [cut_angle .. 2*pi] (265 deg)."""
    bm = bmesh.new()
    theta_start = cut_angle
    theta_end = 2.0 * math.pi
    phis = [math.pi * (i / seg_phi) for i in range(seg_phi + 1)]
    thetas = [theta_start + (theta_end - theta_start) * (j / seg_theta) for j in range(seg_theta + 1)]

    # Clamp poles slightly off 0 / pi so end-caps remain cleanly manifold
    eps = 0.03
    phis[0] = eps
    phis[-1] = math.pi - eps

    outer_grid = []
    inner_grid = []
    for phi in phis:
        sp, cp = math.sin(phi), math.cos(phi)
        row_o, row_i = [], []
        for th in thetas:
            ct, st = math.cos(th), math.sin(th)
            row_o.append(bm.verts.new((r_outer * sp * ct, r_outer * sp * st, r_outer * cp)))
            row_i.append(bm.verts.new((r_inner * sp * ct, r_inner * sp * st, r_inner * cp)))
        outer_grid.append(row_o)
        inner_grid.append(row_i)

    # Outer and inner curved surfaces
    for i in range(seg_phi):
        for j in range(seg_theta):
            bm.faces.new((outer_grid[i][j], outer_grid[i + 1][j], outer_grid[i + 1][j + 1], outer_grid[i][j + 1]))
            bm.faces.new((inner_grid[i][j], inner_grid[i][j + 1], inner_grid[i + 1][j + 1], inner_grid[i + 1][j]))

    # Two cutaway cross-section walls (j = 0 and j = seg_theta)
    for i in range(seg_phi):
        bm.faces.new((outer_grid[i][0], inner_grid[i][0], inner_grid[i + 1][0], outer_grid[i + 1][0]))
        bm.faces.new((outer_grid[i][seg_theta], outer_grid[i + 1][seg_theta], inner_grid[i + 1][seg_theta], inner_grid[i][seg_theta]))

    # Polar caps sealing the small pole annulus
    for j in range(seg_theta):
        bm.faces.new((outer_grid[0][j], outer_grid[0][j + 1], inner_grid[0][j + 1], inner_grid[0][j]))
        bm.faces.new((outer_grid[seg_phi][j], inner_grid[seg_phi][j], inner_grid[seg_phi][j + 1], outer_grid[seg_phi][j + 1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading on curved walls while keeping crisp cutaway cross-section edges
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    return obj


def build_headgroup_beads(name, radius, mat, n_pts=140, bead_r=0.068, cut_angle=math.radians(95)):
    """Place glossy phospholipid headgroup spheres along the outer surface (skipping cutaway)."""
    bm = bmesh.new()
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for k in range(n_pts):
        y = 1.0 - (k / float(n_pts - 1)) * 2.0
        rr = math.sqrt(max(0.0, 1.0 - y * y))
        th = (golden * k) % (2.0 * math.pi)
        if th < cut_angle + 0.08:
            continue
        x = math.cos(th) * rr * radius
        z = y * radius
        yp = math.sin(th) * rr * radius
        ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=bead_r)
        for v in ret["verts"]:
            v.co += Vector((x, yp, z))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    return obj


def build_payload_spheres(name, mat_primary, mat_secondary):
    """Encapsulated therapeutic payload spheres floating inside the aqueous lumen."""
    # Golden-spiral interior cluster inside r < 0.62
    positions = [
        (0.0, 0.0, 0.0, 0.16, 0),
        (0.28, 0.18, 0.14, 0.11, 1),
        (-0.24, 0.22, 0.18, 0.10, 0),
        (0.18, -0.26, 0.20, 0.11, 0),
        (-0.20, -0.22, -0.18, 0.10, 1),
        (0.26, 0.12, -0.24, 0.11, 1),
        (-0.12, 0.32, -0.14, 0.09, 0),
        (0.32, -0.10, -0.05, 0.10, 0),
        (-0.32, -0.04, 0.12, 0.10, 1),
        (0.05, 0.08, 0.34, 0.10, 1),
        (-0.08, -0.06, -0.34, 0.10, 0),
        (0.14, 0.28, -0.02, 0.09, 1),
        (-0.28, 0.14, -0.22, 0.09, 0),
        (0.22, -0.18, -0.24, 0.09, 1),
        (-0.14, -0.32, 0.08, 0.09, 0),
        (0.06, -0.20, 0.32, 0.085, 1),
        (-0.18, 0.04, 0.30, 0.085, 0),
        (0.30, 0.24, -0.06, 0.085, 1),
    ]
    for idx, mat in [(0, mat_primary), (1, mat_secondary)]:
        bm = bmesh.new()
        for x, y, z, rad, kind in positions:
            if kind != idx:
                continue
            ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
            for v in ret["verts"]:
                v.co += Vector((x, y, z))
        mesh = bpy.data.meshes.new(f"{name}_{idx}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        obj = bpy.data.objects.new(f"{name}_{idx}", mesh)
        obj.data.materials.append(mat)
        bpy.context.collection.objects.link(obj)


def build_peg_brushes(name, mat, r_start=1.02, r_end=1.22, n_pts=28, cut_angle=math.radians(95)):
    """Subtle PEG-2000 steric corona filaments on outer surface."""
    bm = bmesh.new()
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for k in range(n_pts):
        y = 1.0 - ((k + 0.5) / float(n_pts)) * 2.0
        rr = math.sqrt(max(0.0, 1.0 - y * y))
        th = (golden * k * 2.7) % (2.0 * math.pi)
        if th < cut_angle + 0.14:
            continue
        dir_v = Vector((math.cos(th) * rr, math.sin(th) * rr, y)).normalized()
        p0 = dir_v * r_start
        p1 = dir_v * r_end
        mid = 0.5 * (p0 + p1)
        length = (p1 - p0).length
        ret = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=6,
            radius1=0.018, radius2=0.008, depth=length,
        )
        rot = Vector((0, 0, 1)).rotation_difference(dir_v).to_matrix().to_4x4()
        for v in ret["verts"]:
            v.co = (rot @ v.co) + mid
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    return obj


def main():
    clear_scene()

    # Clinical teal outer leaflet, deeper teal inner leaflet, golden hydrophobic bilayer core,
    # luminous coral + cyan therapeutic payload spheres, and translucent silver-cyan PEG brushes.
    mat_outer = make_mat(
        "OuterLeaflet", (0.14, 0.72, 0.82, 1.0), roughness=0.22, metallic=0.06,
        emit_rgba=(0.06, 0.34, 0.42, 1.0), emit_strength=0.28,
    )
    mat_core = make_mat(
        "HydrophobicCore", (0.92, 0.64, 0.22, 1.0), roughness=0.34, metallic=0.10,
        emit_rgba=(0.55, 0.34, 0.08, 1.0), emit_strength=0.35,
    )
    mat_inner = make_mat(
        "InnerLeaflet", (0.10, 0.52, 0.66, 1.0), roughness=0.26, metallic=0.05,
        emit_rgba=(0.04, 0.24, 0.34, 1.0), emit_strength=0.22,
    )
    mat_head = make_mat(
        "Headgroups", (0.28, 0.86, 0.94, 1.0), roughness=0.18, metallic=0.08,
        emit_rgba=(0.12, 0.48, 0.56, 1.0), emit_strength=0.30,
    )
    mat_payload_a = make_mat(
        "PayloadCoral", (1.0, 0.40, 0.32, 1.0), roughness=0.20, metallic=0.05,
        emit_rgba=(1.0, 0.38, 0.26, 1.0), emit_strength=1.15,
    )
    mat_payload_b = make_mat(
        "PayloadCyan", (0.32, 0.90, 1.0, 1.0), roughness=0.20, metallic=0.05,
        emit_rgba=(0.24, 0.82, 0.98, 1.0), emit_strength=1.05,
    )
    mat_peg = make_mat(
        "PEGCorona", (0.72, 0.92, 0.98, 1.0), roughness=0.30, metallic=0.0,
        emit_rgba=(0.35, 0.65, 0.78, 1.0), emit_strength=0.35,
    )

    build_cutaway_shell("OuterHydrophilicLeaflet", 0.93, 1.00, mat_outer)
    build_cutaway_shell("HydrophobicAcylCore", 0.79, 0.93, mat_core)
    build_cutaway_shell("InnerHydrophilicLeaflet", 0.72, 0.79, mat_inner)
    build_headgroup_beads("PhospholipidHeadgroups", 1.01, mat_head, n_pts=140, bead_r=0.056)
    build_payload_spheres("TherapeuticPayload", mat_payload_a, mat_payload_b)
    build_peg_brushes("PEGCorona", mat_peg)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=OUT_PATH,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
    )
    sz = os.path.getsize(OUT_PATH) / 1024.0
    print(f"Exported {OUT_PATH} ({sz:.1f} KB)")


if __name__ == "__main__":
    main()
