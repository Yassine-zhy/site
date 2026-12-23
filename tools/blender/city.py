"""Les pièces de la ville (l'accueil), modelées dans Blender : pieds et couronnements des tours, voiture, arbre, lampadaire.

    python tools/blender/city.py        # écrit static/fv3d/img/city.glb

La hauteur d'une tour dépend de la taille de l'entreprise : Blender fait le pied et le sommet, skyline.js tend la façade
entre les deux. Le nom de chaque matière (stone, frame, glass, session, plant, light…) dit à skyline.js quoi y mettre.
Les creux de l'arbre et de la voiture sont ombrés dans les couleurs des sommets (cuisson de l'occlusion par Cycles).
Repère : x à droite, y vers le fond, z en haut ; une tour a une emprise de 1 × 1 (skyline.js la met à l'échelle)."""

import math
import random
from pathlib import Path

import bpy  # d’abord : c’est lui qui rend bmesh disponible
import bmesh

OUT = Path(__file__).resolve().parents[2] / "static" / "fv3d" / "img" / "city.glb"
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def obj(name, bm, material, parent, bevel=0.0, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat(material))
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    if bevel:
        mod = ob.modifiers.new("b", "BEVEL")
        mod.width, mod.segments, mod.limit_method, mod.harden_normals = bevel, 2, "ANGLE", True
    if smooth or bevel:
        for p in me.polygons:
            p.use_smooth = True
    ob.parent = parent
    return ob


def group(name):
    ob = bpy.data.objects.new(name, None)
    scene.collection.objects.link(ob)
    return ob


def box(parent, material, x, y, z, w, d, h, bevel=0.0, taper=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1
        v.co = (v.co.x * w * k + x, v.co.y * d * k + y, (v.co.z + 0.5) * h + z)
    return obj("box", bm, material, parent, bevel)


def cyl(parent, material, x, y, z, r, h, seg=24, r2=None, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    for v in bm.verts:
        v.co = (v.co.x + x, v.co.y + y, v.co.z + z + h / 2)
    ob = obj("cyl", bm, material, parent, bevel, smooth=True)
    ob.data.set_sharp_from_angle(angle=math.radians(40))
    return ob


def outline(kind, r=0.5):
    """Le contour d'une tour, vu de dessus ; les mêmes que dans skyline.js (OUTLINES)."""
    if kind == "square":
        return [(-r, -r), (r, -r), (r, r), (-r, r)]
    if kind == "chamfer":
        c = 0.17 * r * 2
        return [(-r + c, -r), (r - c, -r), (r, -r + c), (r, r - c), (r - c, r), (-r + c, r), (-r, r - c), (-r, -r + c)]
    if kind == "round":
        c, pts = 0.3 * r * 2, []
        for q, (sx, sy) in enumerate([(1, -1), (1, 1), (-1, 1), (-1, -1)]):
            for i in range(7):
                a = -math.pi / 2 + q * math.pi / 2 + i / 6 * math.pi / 2
                pts.append((sx * (r - c) + math.cos(a) * c, sy * (r - c) + math.sin(a) * c))
        return pts
    return [(math.cos(i / 48 * math.tau) * r, math.sin(i / 48 * math.tau) * r) for i in range(48)]   # circle


def slab(parent, material, kind, z, h, scale=1.0, bevel=0.0, top=None):
    pts, bm = outline(kind), bmesh.new()
    lo = [bm.verts.new((x * scale, y * scale, z)) for x, y in pts]
    hi = [bm.verts.new((x * (top or scale), y * (top or scale), z + h)) for x, y in pts]
    bm.faces.new(lo[::-1])
    bm.faces.new(hi)
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    ob = obj("slab", bm, material, parent, bevel, smooth=kind in ("round", "circle"))
    if kind in ("round", "circle"):
        ob.data.set_sharp_from_angle(angle=math.radians(40))
    return ob


def parapet(parent, kind, z, material="session", h=0.13, wall=0.93):
    """L'acrotère : la couleur de la séance fait le tour du sommet, visible d'en bas comme d'en haut ; le toit est en creux."""
    pts, bm = outline(kind), bmesh.new()
    s0, s1 = 1.035, wall
    rings = [[bm.verts.new((x * s, y * s, zz)) for x, y in pts] for s, zz in ((s0, z), (s0, z + h), (s1, z + h), (s1, z + 0.03))]
    n = len(pts)
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rings[0][::-1])
    ob = obj("parapet", bm, material, parent, smooth=kind in ("round", "circle"))
    if kind in ("round", "circle"):
        ob.data.set_sharp_from_angle(angle=math.radians(40))
    slab(parent, "deck", kind, z, 0.035, wall)


def machines(parent, z, seed, spread=0.26):
    rnd = random.Random(seed)
    for k in range(3):
        x, y = (k - 1) * spread, rnd.uniform(-0.18, 0.18)
        w, d = rnd.uniform(0.15, 0.21), rnd.uniform(0.14, 0.24)
        box(parent, "plant", x, y, z, w, d, 0.09, 0.008)
        cyl(parent, "frame", x, y, z + 0.09, 0.05, 0.015, 20)


def lobby(parent, kind, h=0.3):
    """Le pied : un hall vitré en retrait, des poteaux, un auvent."""
    slab(parent, "stone", kind, 0, 0.035, 1.2, 0.006)
    slab(parent, "lobby", kind, 0.035, h - 0.035, 0.9)
    pts = outline(kind, 0.485)
    keep = pts if len(pts) < 9 else pts[:: max(1, len(pts) // 12)]
    if kind == "square":
        keep = [(x, s * 0.485) for x in (-0.485, -0.16, 0.16, 0.485) for s in (-1, 1)] + [(s * 0.485, y) for y in (-0.16, 0.16) for s in (-1, 1)]
    for x, y in keep:
        cyl(parent, "frame", x, y, 0.035, 0.022, h - 0.035, 12)
    slab(parent, "stone", kind, h, 0.045, 1.03, 0.006)
    box(parent, "frame", 0, -0.6, h * 0.62, 0.42, 0.24, 0.022, 0.005)   # la marquise de l'entrée (vers l'avenue)


STYLES = ["setback", "round", "fins", "taper", "circle", "slant"]
KIND = {"setback": "square", "round": "round", "fins": "chamfer", "taper": "square", "circle": "circle", "slant": "square"}
for style in STYLES:
    kind = KIND[style]
    lobby(group(f"{style}_base"), kind)
    top = group(f"{style}_top")
    if style == "setback":      # trois gradins et une flèche
        parapet(top, kind, 0)
        slab(top, "facade", kind, 0.035, 0.42, 0.7)
        slab(top, "session", kind, 0.455, 0.05, 0.73, 0.006)
        slab(top, "facade", kind, 0.505, 0.24, 0.44)
        slab(top, "session", kind, 0.745, 0.04, 0.47, 0.006)
        cyl(top, "frame", 0, 0, 0.785, 0.045, 0.16, 20, 0.02)
        cyl(top, "frame", 0, 0, 0.945, 0.014, 0.6, 12, 0.004)
        cyl(top, "beacon", 0, 0, 1.54, 0.016, 0.03, 12)
    elif style == "round":      # une terrasse plantée sous une pergola
        parapet(top, kind, 0)
        rnd = random.Random(3)
        for k in range(9):
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rnd.uniform(0.05, 0.085))
            a = k / 9 * math.tau
            for v in bm.verts:
                v.co = v.co * rnd.uniform(0.92, 1.08)
                v.co.x += math.cos(a) * 0.34
                v.co.y += math.sin(a) * 0.34
                v.co.z += 0.09
            obj("bush", bm, "leaf", top, smooth=True)
        slab(top, "lobby", kind, 0.035, 0.16, 0.42)
        slab(top, "stone", kind, 0.195, 0.03, 0.52, 0.005)
    elif style == "fins":       # une couronne de lames verticales
        parapet(top, kind, 0)
        pts = outline(kind, 0.47)
        for i in range(len(pts)):
            (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % len(pts)]
            n = 6 if math.hypot(x1 - x0, y1 - y0) > 0.4 else 2
            for k in range(n):
                u = (k + 0.5) / n
                box(top, "frame", x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, 0.1, 0.024, 0.024, 0.3)
        slab(top, "frame", kind, 0.4, 0.03, 0.98, 0.005)
        machines(top, 0.035, 4, 0.22)
    elif style == "taper":      # un sommet facetté qui se referme
        slab(top, "session", kind, 0, 0.07, 1.035, 0.006)
        slab(top, "facade", kind, 0.07, 0.5, 0.98, top=0.52)
        slab(top, "session", kind, 0.57, 0.05, 0.55, 0.006)
        cyl(top, "frame", 0, 0, 0.62, 0.012, 0.34, 12, 0.005)
    elif style == "circle":     # une piste d'hélicoptère
        parapet(top, kind, 0)
        cyl(top, "stone", 0, 0, 0.035, 0.3, 0.1, 48)
        cyl(top, "frame", 0, 0, 0.135, 0.38, 0.022, 48, bevel=0.004)
        for x in (-0.09, 0.09):
            box(top, "paint", x, 0, 0.157, 0.035, 0.26, 0.004)
        box(top, "paint", 0, 0, 0.157, 0.18, 0.035, 0.004)
    else:                       # un toit en biseau : une grande verrière inclinée
        bm = bmesh.new()
        a, b, h0, h1 = 0.5, 0.5, 0.06, 0.62
        v = [bm.verts.new(p) for p in ((-a, -b, h0), (a, -b, h0), (a, b, h0), (-a, b, h0), (a, b, h1), (-a, b, h1))]
        for f in ((0, 1, 4, 5), (1, 2, 4), (3, 0, 5), (2, 3, 5, 4), (3, 2, 1, 0)):
            bm.faces.new([v[i] for i in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        obj("wedge", bm, "facade", top)
        slab(top, "session", kind, 0, 0.07, 1.035, 0.006)
        slope = math.atan2(h1 - h0, 1.0)
        for x in (-0.5, 0.5):
            rail = box(top, "session", 0, 0, 0, 0.05, 1 / math.cos(slope) + 0.02, 0.04)
            rail.location, rail.rotation_euler.x = (x, 0, (h0 + h1) / 2 - 0.01), slope
        box(top, "session", 0, 0.5, h1 - 0.02, 1.05, 0.05, 0.05)

# les autres immeubles, au second plan : un acrotère et des machines
parapet(group("plain_top"), "square", 0)
machines(bpy.data.objects["plain_top"], 0.035, 9)


# --- La voiture (longueur 1), l'arbre (hauteur 1), le lampadaire --------------------------------------------------------
def car():
    g = group("car")
    bm = bmesh.new()   # une berline : la carrosserie en sections, puis lissée
    ribs = [(-0.5, 0.13, 0.24, 0.36), (-0.46, 0.09, 0.30, 0.41), (-0.3, 0.08, 0.335, 0.43), (0.12, 0.08, 0.33, 0.43), (0.38, 0.08, 0.29, 0.42),
            (0.47, 0.1, 0.24, 0.38), (0.5, 0.13, 0.2, 0.33)]
    rows = []
    for x, lo, hi, w in ribs:
        w /= 2
        rows.append([bm.verts.new((x, y, z)) for y, z in ((-w * 0.92, lo), (-w, lo + 0.05), (-w, hi - 0.06), (-w * 0.86, hi), (w * 0.86, hi), (w, hi - 0.06), (w, lo + 0.05), (w * 0.92, lo))])
    for a, b in zip(rows, rows[1:]):
        for i in range(8):
            bm.faces.new((a[i], b[i], b[(i + 1) % 8], a[(i + 1) % 8]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    body = obj("body", bm, "paint_car", g, smooth=True)
    body.data.set_sharp_from_angle(angle=math.radians(50))

    def cabin(name, material, z0, z1, grow):
        bm = bmesh.new()
        lo = [(-0.34, -0.185), (0.2, -0.185), (0.2, 0.185), (-0.34, 0.185)]
        hi = [(-0.2, -0.145), (0.04, -0.145), (0.04, 0.145), (-0.2, 0.145)]
        pick = lambda k: [((a + (c - a) * k) * grow, (b + (d - b) * k) * grow, 0) for (a, b), (c, d) in zip(lo, hi)]
        k0, k1 = (z0 - 0.32) / 0.15, (z1 - 0.32) / 0.15
        a = [bm.verts.new((x, y, z0)) for x, y, _ in pick(k0)]
        b = [bm.verts.new((x, y, z1)) for x, y, _ in pick(k1)]
        bm.faces.new(b)
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
        obj(name, bm, material, g, 0.012)
    cabin("windows", "glass_car", 0.32, 0.455, 1.0)
    cabin("roof", "paint_car", 0.45, 0.475, 1.03)
    for x in (-0.3, 0.3):
        for y in (-0.19, 0.19):
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.09, radius2=0.09, depth=0.06)
            for v in bm.verts:
                v.co = (v.co.x + x, v.co.z + y, v.co.y + 0.09)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            obj("wheel", bm, "tyre", g)
    for y in (-0.13, 0.13):
        box(g, "head", 0.49, y, 0.2, 0.03, 0.075, 0.045)
        box(g, "tail", -0.492, y, 0.23, 0.03, 0.08, 0.045)


def tree(name, seed, tall):
    g, rnd = group(name), random.Random(seed)
    cyl(g, "bark", 0, 0, 0, 0.035, 0.42, 8, 0.02)
    bm = bmesh.new()
    blobs = 9
    for k in range(blobs):   # une couronne faite de touffes, creusée et irrégulière
        a, r = k * 2.4, 0.17 * math.sqrt(k / blobs)
        size = rnd.uniform(0.13, 0.2) * (1 - 0.25 * k / blobs)
        z = 0.5 + rnd.uniform(0, 0.3) * tall
        made = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=size)["verts"]
        for v in made:
            bump = 1 + 0.16 * math.sin(v.co.x * 41 + k) * math.sin(v.co.y * 37 + k * 2) + rnd.uniform(-0.07, 0.07)
            v.co = (v.co.x * bump + math.cos(a) * r, v.co.y * bump + math.sin(a) * r, v.co.z * bump * 0.95 + z)
    obj("crown", bm, "leaf_tree", g, smooth=True)


car()
tree("tree_a", 1, 0.8)
tree("tree_b", 8, 1.2)
lamp = group("lamp")
cyl(lamp, "frame", 0, 0, 0, 0.016, 0.9, 8, 0.01)
box(lamp, "frame", 0, -0.1, 0.89, 0.02, 0.24, 0.016)
box(lamp, "bulb", 0, -0.17, 0.88, 0.04, 0.09, 0.012)

# --- Tout figer, réunir les pièces d'une même matière, puis cuire l'occlusion de l'arbre et de la voiture --------------
bpy.context.view_layer.update()
for g in [o for o in scene.objects if o.type == "EMPTY"]:
    by = {}
    for ob in [c for c in g.children if c.type == "MESH"]:
        by.setdefault(ob.data.materials[0].name, []).append(ob)
    for name, parts in by.items():
        for ob in parts:
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            for m in list(ob.modifiers):
                bpy.ops.object.modifier_apply(modifier=m.name)
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.object.select_all(action="DESELECT")
        for ob in parts:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        if len(parts) > 1:
            bpy.ops.object.join()
        parts[0].name = f"{g.name}__{name}"

scene.render.engine = "CYCLES"
scene.cycles.samples = 48
scene.world = bpy.data.worlds.new("w")
scene.render.bake.target = "VERTEX_COLORS"
groups = [o for o in scene.objects if o.type == "EMPTY"]
for g in groups:
    if g.name not in ("car", "tree_a", "tree_b"):
        continue
    for ob in scene.objects:   # seul, pour que les autres objets ne l'ombrent pas
        ob.hide_render = ob.parent is not g
    for ob in g.children:
        ob.data.color_attributes.new("AO", "BYTE_COLOR", "CORNER")
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="AO")
for ob in scene.objects:
    ob.hide_render = False
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", export_vertex_color="ACTIVE", export_all_vertex_colors=False,
                          export_active_vertex_color_when_no_material=True, export_texcoords=False, export_animations=False, export_yup=True)
tris = sum(len(p.vertices) - 2 for o in scene.objects if o.type == "MESH" for p in o.data.polygons)
print("ville :", tris, "triangles,", OUT.stat().st_size // 1024, "Ko")
