"""Photographie les objets des pages dans Blender (étape 67) : static/objects/<objet>/00.webp… et spots.json.

Des formes simples aux couleurs du site (bleu nuit, bleu FinVeille, menthe, un peu d'aluminium), mais une vraie lumière :
Cycles calcule les ombres, les reflets et la matière comme un appareil photo dans un studio. L'objet pivote d'image en
image devant un éclairage fixe ; le site montre l'image qui suit la souris (static/fv3d/photos.js). « spots.json » donne
la place de chaque point cliquable sur chaque image.

    pip install bpy pillow            # Python 3.13
    python tools/blender/fetch.py <dossier> && python tools/blender/journal.py <dossier>
    python tools/blender/photo.py <dossier> --out <images> [--kinds globe,bell] [--frames 15] [--size 1000x800]
    python tools/blender/photo.py <dossier> --out static/objects --motion     # motion.webp : après develop.py, sans photo

« motion.webp » dit, pour chaque photo, où va chaque point de l'objet quand il tourne : le navigateur dessine avec cela
les positions entre deux photos, et l'objet tourne sans à-coups avec quinze photos seulement.
"""

import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

HERE = Path(__file__).resolve()
STATIC = HERE.parents[2] / "static"
IMG = STATIC / "fv3d" / "img"
FONT = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
SWEEP = 42   # l'angle total parcouru, en degrés : une image tous les 3°
TURN = 72    # le globe, lui, fait un tour complet : une image tous les 5°
C, D = bpy.context, bpy.data
ROOT = Path()


# --- Matières --------------------------------------------------------------------------------------------------------
def material(name, color=(0.8, 0.8, 0.8), rough=0.4, metal=0.0, grain=0.0, scale=40.0, **more):
    """Une matière simple ; `grain` fait varier le poli et la surface, comme sur un objet qui a servi."""
    m = D.materials.new(name)
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    for key, value in more.items():
        b.inputs[key.replace("_", " ")].default_value = value
    if grain:
        coord, noise, ramp, bump = (n.new(f"ShaderNode{k}") for k in ("TexCoord", "TexNoise", "MapRange", "Bump"))
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = scale, 8
        links.new(coord.outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], ramp.inputs["Value"])
        ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = max(0.02, rough - grain), rough + grain
        links.new(ramp.outputs["Result"], b.inputs["Roughness"])
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = grain * 0.25, 0.002
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def image(path, data=False):
    im = D.images.load(str(path), check_existing=True)
    if data:
        im.colorspace_settings.name = "Non-Color"
    return im


def pane(m, tint=(0.97, 0.98, 0.98)):
    """Une vitre mince : on voit au travers, elle ne garde que les reflets, plus forts sur les bords."""
    n, links = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out, mix, clear, shine, edge, power, floor = (n.new(f"ShaderNode{k}") for k in
        ("OutputMaterial", "MixShader", "BsdfTransparent", "BsdfGlossy", "LayerWeight", "Math", "Math"))
    clear.inputs["Color"].default_value, shine.inputs["Roughness"].default_value = (*tint, 1), 0.02
    power.operation, power.inputs[1].default_value = "POWER", 4
    floor.operation, floor.inputs[1].default_value, floor.inputs[2].default_value = "MULTIPLY_ADD", 0.7, 0.05
    for a, b in ((edge.outputs["Facing"], power.inputs[0]), (power.outputs[0], floor.inputs[0]), (floor.outputs[0], mix.inputs[0]),
                 (clear.outputs[0], mix.inputs[1]), (shine.outputs[0], mix.inputs[2]), (mix.outputs[0], out.inputs[0])):
        links.new(a, b)


# --- Formes ----------------------------------------------------------------------------------------------------------
def smooth(ob, angle=35):
    C.view_layer.objects.active = ob
    for other in C.selected_objects:
        other.select_set(False)
    ob.select_set(True)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
    return ob


def put(ob, mat=None, loc=None, rot=None, bevel=0.0, segments=4):
    if mat:
        ob.data.materials.clear()
        ob.data.materials.append(mat)
    if loc is not None:
        ob.location = loc
    if rot is not None:
        ob.rotation_euler = [math.radians(a) for a in rot]
    if bevel:
        mod = ob.modifiers.new("b", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, segments, "ANGLE"
    return smooth(ob) if ob.type == "MESH" else ob


def cylinder(r, h, mat, loc=(0, 0, 0), rot=None, bevel=0.006, sides=128, top=None):
    if top is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=sides)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=top, depth=h, vertices=sides)
    return put(C.object, mat, loc, rot, bevel)


def box(size, mat, loc=(0, 0, 0), rot=None, bevel=0.006):
    bpy.ops.mesh.primitive_cube_add(size=1)
    C.object.scale = size
    bpy.ops.object.transform_apply(scale=True)
    return put(C.object, mat, loc, rot, bevel)


def torus(r, tube, mat, loc=(0, 0, 0), rot=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=tube, major_segments=160, minor_segments=24)
    return put(C.object, mat, loc, rot)


def ball(r, mat, loc=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=96, ring_count=48)
    return put(C.object, mat, loc)


def lathe(profile, mat, loc=(0, 0, 0)):
    """Une pièce tournée : `profile`, la liste des (rayon, hauteur) de bas en haut."""
    turns, verts, faces = 128, [], []
    for r, z in profile:
        verts += [(r * math.cos(2 * math.pi * i / turns), r * math.sin(2 * math.pi * i / turns), z) for i in range(turns)]
    for k in range(len(profile) - 1):
        faces += [(k * turns + i, k * turns + (i + 1) % turns, (k + 1) * turns + (i + 1) % turns, (k + 1) * turns + i) for i in range(turns)]
    me = D.meshes.new("tour")
    me.from_pydata(verts, [], faces)
    ob = D.objects.new("tour", me)
    C.scene.collection.objects.link(ob)
    return put(ob, mat, loc)


def curve(points, tube, mat, cyclic=False):
    cu = D.curves.new("fil", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = "3D", tube, 8, 24
    sp = cu.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    for p, co in zip(sp.points, points, strict=True):
        p.co = (*co, 1)
    sp.use_endpoint_u, sp.use_cyclic_u, sp.order_u = not cyclic, cyclic, 4
    ob = D.objects.new("fil", cu)
    C.scene.collection.objects.link(ob)
    cu.materials.append(mat)
    return ob


def words(body, size, mat, loc=(0, 0, 0), rot=(0, 0, 0), depth=0.004, align="CENTER"):
    cu = D.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, align, "CENTER"
    cu.font = D.fonts.load(FONT, check_existing=True)
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.space_character = depth, depth * 0.2, 2, 1.06
    ob = D.objects.new("t", cu)
    C.scene.collection.objects.link(ob)
    return put(ob, mat, loc, rot)


def bounds(objects):
    corners = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    return Vector([min(c[i] for c in corners) for i in range(3)]), Vector([max(c[i] for c in corners) for i in range(3)])


def spot(name, place, normal=None):
    """Un point cliquable ; `normal` : sa direction, pour savoir s'il passe derrière l'objet."""
    e = D.objects.new(f"spot:{name}", None)
    e.location = place
    if normal is not None:
        e["n"] = list(normal)
    C.scene.collection.objects.link(e)


def coin(symbol, r=0.5, thick=0.075, loc=(0, 0, 0), rot=(90, 0, 0), metal_color=(1.0, 0.7, 0.28)):
    """Une pièce frappée : le relief sculpté par coins.py, une tranche cannelée."""
    face = D.materials.new(f"pièce {symbol}")
    face.use_nodes = True
    n, links = face.node_tree.nodes, face.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Metallic"].default_value = (*metal_color, 1), 1
    normal, relief, orm, split = (n.new(f"ShaderNode{k}") for k in ("NormalMap", "TexImage", "TexImage", "SeparateColor"))
    relief.image, orm.image = image(IMG / f"coin-{symbol.lower()}-n.jpg", True), image(IMG / f"coin-{symbol.lower()}-orm.jpg", True)
    normal.inputs["Strength"].default_value = 1.0
    links.new(relief.outputs["Color"], normal.inputs["Color"])
    links.new(normal.outputs["Normal"], b.inputs["Normal"])
    links.new(orm.outputs["Color"], split.inputs["Color"])
    wear, noise, coord = n.new("ShaderNodeMath"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeTexCoord")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 9, 9
    links.new(coord.outputs["Object"], noise.inputs["Vector"])
    wear.operation, wear.inputs[2].default_value = "MULTIPLY_ADD", 0.02
    wear.inputs[1].default_value = 0.16
    links.new(noise.outputs["Fac"], wear.inputs[0])
    add = n.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.55
    links.new(split.outputs["Green"], add.inputs[0])
    links.new(wear.outputs["Value"], add.inputs[2])
    links.new(add.outputs["Value"], b.inputs["Roughness"])
    dark = n.new("ShaderNodeMix")   # les creux sont plus sombres : la patine d'une pièce qui a circulé
    dark.data_type = "RGBA"
    dark.inputs["A"].default_value = (*[c * 0.28 for c in metal_color], 1)
    dark.inputs["B"].default_value = (*metal_color, 1)
    links.new(split.outputs["Red"], dark.inputs["Factor"])
    links.new(dark.outputs["Result"], b.inputs["Base Color"])

    sides, verts, faces = 720, [], []
    rings = [(r * 0.975, thick / 2), (r * 0.992, thick / 2 * 0.96), (r, thick / 2 * 0.82), (r, -thick / 2 * 0.82), (r * 0.992, -thick / 2 * 0.96), (r * 0.975, -thick / 2)]
    for k, (radius, z) in enumerate(rings):
        for i in range(sides):
            a = 2 * math.pi * i / sides
            reed = radius - (0.010 * r if k in (2, 3) and (i // 3) % 2 else 0)
            verts.append((reed * math.cos(a), reed * math.sin(a), z))
    for k in range(len(rings) - 1):
        faces += [(k * sides + i, (k + 1) * sides + i, (k + 1) * sides + (i + 1) % sides, k * sides + (i + 1) % sides) for i in range(sides)]
    faces += [tuple(range(sides)), tuple(reversed(range((len(rings) - 1) * sides, len(rings) * sides)))]
    me = D.meshes.new("pièce")
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        poly.material_index = 1 if len(poly.vertices) > 4 else 0
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            flip = -1 if poly.normal.z < -0.5 else 1
            uv.data[li].uv = (0.5 + flip * co.x / r / 2, 0.5 + co.y / r / 2)
    ob = D.objects.new("pièce", me)
    C.scene.collection.objects.link(ob)
    me.materials.append(material("tranche", metal_color, 0.24, 1, 0.08))
    me.materials.append(face)
    ob.location, ob.rotation_euler = loc, [math.radians(a) for a in rot]
    return ob


# --- Les matières du site : bleu nuit, bleu FinVeille, menthe, blanc froid, et une touche d'aluminium ----------------
def paint(name, hexa, rough=0.38, coat=0.35, **more):
    rgb = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return D.materials.get(name) or material(name, linear, rough, 0, 0, Coat_Weight=coat, Coat_Roughness=0.18, **more)


def night(): return paint("nuit", "16244a")
def blue(): return paint("bleu", "2f62ff")
def mint(): return paint("menthe", "4fdc95")
def pale(): return paint("blanc", "dfe6f5", 0.45, 0.15)
def red(): return paint("rouge", "ff4a68")
def violet(): return paint("violet", "7a5cff")
def alu(): return D.materials.get("alu") or material("alu", (0.72, 0.76, 0.84), 0.3, 1)


def rounded(w, h, r, thick, mat, bevel=0.01):
    """Une plaque aux coins ronds (carte, écran, socle), couchée sur le plan XY."""
    cu = D.curves.new("plaque", "CURVE")
    cu.dimensions, cu.fill_mode, cu.extrude, cu.bevel_depth, cu.bevel_resolution = "2D", "BOTH", thick / 2 - bevel, bevel, 5
    w, h = w - 2 * bevel, h - 2 * bevel
    r = min(r, min(w, h) / 2 * 0.98)   # un bord tout rond : jamais deux points confondus, qui feraient un pic
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        pts += [(cx + r * math.cos(math.radians(a0 + k * 6)), cy + r * math.sin(math.radians(a0 + k * 6))) for k in range(16)]
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, (x, y) in zip(sp.points, pts, strict=True):
        p.co = (x, y, 0, 1)
    sp.use_cyclic_u = True
    ob = D.objects.new("plaque", cu)
    C.scene.collection.objects.link(ob)
    cu.materials.append(mat)
    return ob


UP = Matrix.Rotation(math.pi / 2, 4, "X")   # dresse face à l'objectif ce qui est dessiné à plat


def at(ob, matrix):
    ob.matrix_world = matrix
    return ob


def shift(x=0, y=0, z=0): return Matrix.Translation((x, y, z))


def plinth(w, d, h=0.09, mat=None, z=0):
    return at(rounded(w, d, min(w, d) * 0.22, h, mat or night(), 0.018), shift(0, 0, z + h / 2))


# --- Les objets des pages --------------------------------------------------------------------------------------------
PLACES = {"^FCHI": (48.86, 2.35), "^GDAXI": (52.5, 13.4), "^FTSE": (53.5, -2.5), "^GSPC": (40.7, -74.0),
          "^N225": (35.68, 139.7), "^HSI": (22.3, 114.17), "000001.SS": (31.2, 121.5)}


def earth(r):
    """La Terre du site : océans bleu FinVeille satinés, continents clairs en léger relief."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=256, ring_count=128)
    ob = C.object
    m = D.materials.new("terre")
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    land, bump, tone = n.new("ShaderNodeTexImage"), n.new("ShaderNodeBump"), n.new("ShaderNodeValToRGB")
    land.image = image(ROOT / "terres.png", True)
    tone.color_ramp.elements[0].position, tone.color_ramp.elements[1].position = 0.44, 0.56
    tone.color_ramp.elements[0].color = (0.02, 0.09, 0.62, 1)
    tone.color_ramp.elements[1].color = (0.66, 0.77, 0.98, 1)
    links.new(land.outputs["Color"], tone.inputs["Fac"])
    links.new(tone.outputs["Color"], b.inputs["Base Color"])
    links.new(land.outputs["Color"], bump.inputs["Height"])
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.9, 0.012
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.36
    b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value = 0.4, 0.15
    return put(ob, m)


def globe():
    r, z, tilt = 0.5, 0.8, math.radians(23)
    axis = Matrix.Rotation(math.radians(14), 4, "X") @ Matrix.Rotation(tilt, 4, "Y")   # penché vers nous : on voit le nord
    turn = Matrix.Rotation(math.radians(-82), 4, "Z")   # l'Atlantique et l'Europe face à l'objectif
    ball_ = at(earth(r), shift(z=z) @ axis @ turn)
    metal = alu()
    way = [math.pi * k / 32 for k in range(33)]
    at(curve([(math.sin(a) * (r + 0.05), 0, math.cos(a) * (r + 0.05)) for a in way], 0.02, metal), shift(z=z) @ axis)
    for s in (1, -1):
        at(ball(0.034, metal), shift(z=z) @ axis @ shift(z=s * (r + 0.05)))
    # le pied se place juste sous le point le plus bas de l'arc, qui penche vers nous avec l'axe
    low = min((axis @ Vector((math.sin(a) * (r + 0.05), 0, math.cos(a) * (r + 0.05))) for a in (math.pi * k / 360 for k in range(361))), key=lambda p: p.z)
    at(lathe([(0, 0), (0.29, 0), (0.31, 0.015), (0.31, 0.045), (0.29, 0.06), (0, 0.06)], night()), shift(low.x, low.y))
    at(lathe([(0, 0.06), (0.06, 0.06), (0.05, 0.075), (0.028, 0.11), (0.024, z + low.z + 0.005), (0, z + low.z + 0.005)], metal), shift(low.x, low.y))
    for name, (lat, lon) in PLACES.items():
        la, lo = math.radians(lat), math.radians(lon)
        local = Vector((math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)))
        out = ((axis @ turn).to_3x3() @ local).normalized()
        spot(name, Vector((0, 0, z)) + out * r, out)
    marks = [o for o in D.objects if o.name.startswith("spot:")]
    # la Terre tourne sur son axe, son support ne bouge pas : un tour complet
    return [ball_, *marks], lambda deg: shift(z=z) @ axis @ Matrix.Rotation(math.radians(deg), 4, "Z") @ axis.inverted() @ shift(z=-z)


def bell():
    shell = [(0.0, 0.93), (0.07, 0.925), (0.15, 0.9), (0.22, 0.845), (0.265, 0.76), (0.285, 0.62), (0.3, 0.48), (0.33, 0.37), (0.39, 0.285), (0.445, 0.24),
             (0.46, 0.22), (0.455, 0.2), (0.43, 0.195), (0.4, 0.2), (0.0, 0.21)]
    put(lathe(shell, blue())).modifiers.new("s", "SUBSURF").render_levels = 2
    torus(0.448, 0.022, alu(), (0, 0, 0.215))
    ball(0.1, alu(), (0, 0, 0.13))
    torus(0.075, 0.024, alu(), (0, 0, 0.985), (90, 0, 0))
    ball(0.135, red(), (0.3, -0.2, 0.86))
    t = words("1", 0.17, pale(), depth=0.008)
    at(t, shift(0.3, -0.337, 0.86) @ UP)


def lens():
    for i, (h, mat) in enumerate(((0.26, blue()), (0.42, blue()), (0.62, mint()), (0.36, blue()))):
        box((0.17, 0.17, h), mat, (-0.36 + i * 0.24, 0.12, 0.07 + h / 2), None, 0.028)
    plinth(1.2, 0.46, 0.07)
    hold = shift(0.13, -0.24, 0.56) @ Matrix.Rotation(math.radians(-8), 4, "X")
    at(torus(0.3, 0.032, alu()), hold @ UP)
    glass = cylinder(0.29, 0.02, None, sides=160, bevel=0.004)
    clear = D.materials.new("glass")
    clear.use_nodes = True
    pane(clear)
    glass.data.materials.append(clear)
    at(glass, hold @ UP)
    grip = hold @ Matrix.Rotation(math.radians(38), 4, "Y")
    at(cylinder(0.028, 0.12, alu(), bevel=0.004), grip @ shift(z=-0.38))
    at(cylinder(0.05, 0.42, night(), bevel=0.03), grip @ shift(z=-0.62))


def tome(w, d, h, cover, place):
    """Un livre debout, la tranche vers l'objectif."""
    page = pale()
    parts = [box((w * 0.8, d * 0.94, h * 0.95), page, (0, 0.012, h / 2), None, 0.004)]
    for s in (1, -1):
        parts.append(box((w * 0.12, d, h), cover, (s * w * 0.44, 0, h / 2), None, 0.008))
    parts.append(box((w, 0.035, h), cover, (0, -d / 2, h / 2), None, 0.014))
    C.view_layer.update()
    for p in parts:
        p.matrix_world = place @ p.matrix_world


def books():
    x = 0
    for title, w, h, cover, ink in (("PER", 0.17, 0.8, blue(), pale()), ("Dividende", 0.15, 0.92, night(), mint()), ("Inflation", 0.19, 0.86, pale(), blue()), ("ETF", 0.16, 0.76, mint(), night())):
        lean = 11 if title == "ETF" else 0
        place = shift(x + w / 2 + (0.15 if lean else 0)) @ Matrix.Rotation(math.radians(-lean), 4, "Y")
        tome(w, 0.56, h, cover, place)
        t = words(title, 0.1, ink, depth=0.003)
        at(t, place @ shift(0, -0.3, h / 2) @ UP @ Matrix.Rotation(math.pi / 2, 4, "Z"))
        spot(title, place @ Vector((0, -0.3, h * 0.55)))
        x += w + 0.012


def bookmark():
    for lay, (z, cover, turn) in enumerate(((0, blue(), 7), (0.17, night(), -6))):
        place = shift(z=z) @ Matrix.Rotation(math.radians(turn), 4, "Z")
        at(rounded(0.86, 1.12, 0.05, 0.02, cover, 0.006), place @ shift(z=0.012))
        at(rounded(0.86, 1.12, 0.05, 0.02, cover, 0.006), place @ shift(z=0.15))
        at(box((0.8, 1.06, 0.11), pale(), bevel=0.004), place @ shift(0.012, 0, 0.081))
        at(box((0.03, 1.12, 0.155), cover, bevel=0.012), place @ shift(-0.42, 0, 0.081))
        if lay:
            at(box((0.13, 1.18, 0.006), mint(), bevel=0.002), place @ shift(0.2, -0.03, 0.166))
            tail = box((0.13, 0.006, 0.19), mint(), bevel=0.002)
            at(tail, place @ shift(0.2, -0.618, 0.075))
            for k, (h, mat) in enumerate(((0.12, blue()), (0.2, blue()), (0.31, mint()))):
                at(rounded(0.075, h, 0.02, 0.016, mat, 0.005), place @ shift(-0.27 + k * 0.11, -0.12 + h / 2, 0.168))


def quiz():
    plinth(1.5, 0.44, 0.08)
    for i, (mat, ink, sign) in enumerate(((blue(), pale(), "A"), (night(), pale(), "B"), (mint(), night(), "C"), (blue(), pale(), "D"))):
        lift = 0.2 if sign == "C" else 0
        place = shift(-0.51 + i * 0.34, -0.03, 0.42 + lift) @ Matrix.Rotation(math.radians(-9), 4, "X")
        at(rounded(0.3, 0.62, 0.045, 0.03, mat, 0.008), place @ UP)
        if sign == "C":
            tick = [(-0.075, 0.0, -0.02), (-0.02, 0, -0.08), (0.085, 0, 0.065)]
            for a, b in zip(tick, tick[1:]):
                mid, way = (Vector(a) + Vector(b)) / 2, Vector(b) - Vector(a)
                bar = box((way.length + 0.032, 0.014, 0.034), ink, bevel=0.006)
                at(bar, place @ shift(mid.x, -0.02, mid.z) @ Matrix.Rotation(-math.atan2(way.z, way.x), 4, "Y"))
        else:
            at(words(sign, 0.2, ink, depth=0.004), place @ shift(0, -0.018, 0) @ UP)


def duel():
    metal = alu()
    lathe([(0, 0), (0.27, 0), (0.29, 0.015), (0.29, 0.05), (0.27, 0.065), (0, 0.065)], night())
    lathe([(0, 0.06), (0.05, 0.06), (0.03, 0.1), (0.024, 0.86), (0, 0.86)], metal)
    ball(0.05, metal, (0, 0, 0.88))
    tilt = math.radians(5)
    at(cylinder(0.022, 1.0, metal, bevel=0.006), shift(z=0.88) @ Matrix.Rotation(math.pi / 2 + tilt, 4, "Y"))
    for s, mat in ((-1, blue()), (1, violet())):
        x, z = s * 0.48, 0.88 - s * 0.48 * math.sin(tilt)
        ball(0.032, metal, (x, 0, z))
        for a in (90, 210, 330):
            p = (x + 0.24 * math.cos(math.radians(a)), 0.24 * math.sin(math.radians(a)), z - 0.46)
            curve([(x, 0, z), ((x + p[0]) / 2, p[1] / 2, (z + p[2]) / 2), p], 0.006, metal)
        lathe([(0, 0), (0.16, 0.0), (0.24, 0.03), (0.262, 0.055), (0.25, 0.06), (0.23, 0.045), (0, 0.03)], night(), (x, 0, z - 0.51))
        for k, h in enumerate((0.13, 0.2, 0.28) if s < 0 else (0.16, 0.26, 0.38)):
            box((0.09, 0.09, h), mat, (x - 0.11 + k * 0.11, 0, z - 0.48 + h / 2), None, 0.016)


def bubble(w, h, thick, mat, place, side=1):
    at(rounded(w, h, h * 0.36, thick, mat, thick * 0.32), place @ UP)
    tail = cylinder(h * 0.16, h * 0.34, mat, sides=48, top=0.012, bevel=0.0)
    at(tail, place @ shift(side * w * 0.26, 0, -h * 0.55) @ Matrix.Rotation(math.radians(180 - side * 24), 4, "Y"))


def orb():
    front = shift(-0.14, -0.1, 0.72)
    bubble(1.06, 0.68, 0.2, blue(), front, -1)
    for k in range(3):
        ball(0.066, pale(), (-0.14 + (k - 1) * 0.21, -0.19, 0.72))
    back = shift(0.44, 0.16, 0.32)
    bubble(0.62, 0.4, 0.15, mint(), back, 1)
    for k, w in enumerate((0.36, 0.22)):
        at(rounded(w, 0.045, 0.02, 0.02, night(), 0.006), back @ shift(-0.02 - (0.36 - w) / 2, -0.078, 0.05 - k * 0.1) @ UP)


def screen_of(path):
    m = D.materials.new("ecran")
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    show, b = n.new("ShaderNodeTexImage"), n["Principled BSDF"]
    show.image = image(path)
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.004, 0.006, 0.012, 1), 0.12
    links.new(show.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 1.15
    return m


def console():
    back = shift(0, 0.06, 0.62) @ Matrix.Rotation(math.radians(-6), 4, "X")
    at(rounded(1.36, 0.9, 0.06, 0.05, night(), 0.014), back @ UP)
    bpy.ops.mesh.primitive_plane_add(size=1)
    glass = C.object
    glass.data.materials.append(screen_of(ROOT / "ecran.png"))
    at(glass, back @ shift(0, -0.027, 0) @ UP @ Matrix.Diagonal((1.27, 0.81, 1, 1)))
    at(cylinder(0.045, 0.3, alu()), shift(0, 0.12, 0.14))
    plinth(0.5, 0.3, 0.03, alu())
    at(rounded(1.06, 0.34, 0.05, 0.04, night(), 0.012), shift(0, -0.48, 0.03) @ Matrix.Rotation(math.radians(4), 4, "X"))
    for row in range(4):
        for k in range(13):
            wide = row == 3 and 4 <= k <= 8
            if row == 3 and 4 < k <= 8:
                continue
            mat = mint() if (row, k) == (0, 12) else blue() if row == 2 and k == 12 else pale()
            w = 0.34 if wide else 0.06
            x = -0.45 + k * 0.075 + (0.15 if wide else 0)
            at(rounded(w, 0.056, 0.014, 0.022, mat, 0.006), shift(x, -0.37 - row * 0.072, 0.066 - row * 0.005) @ Matrix.Rotation(math.radians(4), 4, "X"))


def setup():
    board = shift(0, 0, 0.5) @ Matrix.Rotation(math.radians(-14), 4, "X")
    at(rounded(1.16, 0.92, 0.1, 0.08, night(), 0.022), board @ UP)
    for k, (on, mat) in enumerate(((1, mint()), (1, blue()), (0, None))):
        z = 0.27 - k * 0.27
        at(rounded(0.36, 0.18, 0.085, 0.03, mat or paint("éteint", "44527a"), 0.01), board @ shift(0.32, -0.045, z) @ UP)
        at(cylinder(0.07, 0.05, pale(), bevel=0.014), board @ shift(0.32 + (0.09 if on else -0.09), -0.075, z) @ UP)
        for j, w in enumerate((0.42, 0.26)):
            at(rounded(w, 0.045, 0.02, 0.016, pale() if j == 0 else paint("gris", "7c8bb5"), 0.005), board @ shift(-0.46 + w / 2, -0.045, z + 0.035 - j * 0.08) @ UP)
    plinth(0.9, 0.36, 0.06, alu())


def economy():
    """Une banque centrale, simple comme une maquette : marches, colonnes, fronton."""
    white, deep = pale(), night()
    plinth(1.9, 1.2, 0.08)
    for k in range(3):
        box((1.62 - k * 0.12, 0.98 - k * 0.12, 0.06), blue() if k == 0 else white, (0, 0, 0.11 + k * 0.06), None, 0.01)
    top = 0.26
    box((1.08, 0.5, 0.62), deep, (0, 0.08, top + 0.31), None, 0.01)
    box((0.2, 0.03, 0.42), mint(), (0, -0.18, top + 0.21), None, 0.012)
    for x in [-0.53 + k * 0.2125 for k in range(6)]:
        for y in (-0.31, 0.31):
            cylinder(0.052, 0.6, white, (x, y, top + 0.31), bevel=0.004, top=0.045)
            box((0.14, 0.14, 0.03), white, (x, y, top + 0.015), None, 0.008)
            box((0.14, 0.14, 0.03), white, (x, y, top + 0.615), None, 0.008)
    box((1.3, 0.82, 0.09), white, (0, 0, top + 0.675), None, 0.01)
    me = D.meshes.new("fronton")
    w, y, h = 0.7, 0.44, 0.27
    me.from_pydata([(-w, -y, 0), (w, -y, 0), (0, -y, h), (-w, y, 0), (w, y, 0), (0, y, h)], [], [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
    ob = D.objects.new("fronton", me)
    C.scene.collection.objects.link(ob)
    put(ob, blue(), (0, 0, top + 0.725), None, 0.014)
    at(words("%", 0.17, white, depth=0.008), shift(0, -0.447, top + 0.815) @ UP)


def bars():
    plinth(1.42, 0.52, 0.08)
    for i, h in enumerate((0.24, 0.4, 0.33, 0.56, 0.47, 0.82)):
        box((0.155, 0.2, h), mint() if i == 5 else blue(), (-0.525 + i * 0.21, 0, 0.08 + h / 2), None, 0.03)


def ring():
    """L'anneau des parts : quatre morceaux d'un même anneau, un peu écartés."""
    place = shift(0, 0, 0.62) @ Matrix.Rotation(math.radians(-16), 4, "X")
    start = 90
    for share, mat in ((38, blue()), (27, mint()), (21, pale()), (14, violet())):
        sweep = share * 3.6 - 3
        inner, outer, h, n = 0.3, 0.53, 0.18, 90
        middle = math.radians(start - sweep / 2)
        profile = [(inner, -h / 2), (outer, -h / 2), (outer, h / 2), (inner, h / 2)]
        verts = [(r * math.cos(math.radians(start - sweep * k / n)), r * math.sin(math.radians(start - sweep * k / n)), z) for k in range(n + 1) for r, z in profile]
        faces = [(k * 4 + j, k * 4 + (j + 1) % 4, (k + 1) * 4 + (j + 1) % 4, (k + 1) * 4 + j) for k in range(n) for j in range(4)]
        faces += [(0, 3, 2, 1), (n * 4, n * 4 + 1, n * 4 + 2, n * 4 + 3)]
        me = D.meshes.new("part")
        me.from_pydata(verts, [], faces)
        ob = D.objects.new("part", me)
        C.scene.collection.objects.link(ob)
        put(ob, mat, bevel=0.022)
        out = 0.045 if share == 27 else 0
        at(ob, place @ UP @ shift(out * math.cos(middle), out * math.sin(middle)))
        start -= share * 3.6
    plinth(0.62, 0.36, 0.07, alu())
    box((0.16, 0.13, 0.09), alu(), (0, 0.02, 0.085), None, 0.02)


def stairs():
    """Les intérêts composés : en bleu l'argent versé, en menthe ce que les intérêts ajoutent."""
    for i, (put_in, gain) in enumerate(((2, 0), (4, 1), (6, 3), (8, 6), (10, 11))):
        for k in range(put_in + gain):
            cylinder(0.155, 0.045, blue() if k < put_in else mint(), (-0.74 + i * 0.37, 0, 0.08 + 0.0235 + k * 0.05), bevel=0.012, sides=96)
    plinth(1.95, 0.46, 0.08)


def gears():
    def gear(teeth, r, h, mat, loc, turn, holes=5):
        def tooth(i):
            return r + (0.075 if 0.12 < (i % 8) / 8 < 0.5 else 0)

        def loop(points):
            sp = cu.splines.new("POLY")
            sp.points.add(len(points) - 1)
            for p, (x, y) in zip(sp.points, points, strict=True):
                p.co = (x, y, 0, 1)
            sp.use_cyclic_u = True

        cu = D.curves.new("roue", "CURVE")
        cu.dimensions, cu.fill_mode, cu.extrude, cu.bevel_depth, cu.bevel_resolution = "2D", "BOTH", h / 2, 0.012, 4
        loop([(tooth(i) * math.cos(2 * math.pi * i / teeth / 8), tooth(i) * math.sin(2 * math.pi * i / teeth / 8)) for i in range(teeth * 8)])
        for x, y, size in [(0, 0, r * 0.16)] + [(r * 0.58 * math.cos(2 * math.pi * k / holes), r * 0.58 * math.sin(2 * math.pi * k / holes), r * 0.2) for k in range(holes)]:
            loop([(x + size * math.cos(2 * math.pi * k / 64), y + size * math.sin(2 * math.pi * k / 64)) for k in range(64)])
        ob = D.objects.new("roue", cu)
        C.scene.collection.objects.link(ob)
        cu.materials.append(mat)
        ob.location, ob.rotation_euler = loc, (math.pi / 2, turn, 0)
        cylinder(r * 0.155, h * 1.7, alu(), (loc[0], loc[1], loc[2]), (90, 0, 0), 0.01)

    # les dents s'emboîtent : la dent de l'une tombe dans le creux de l'autre, sur la ligne qui joint les deux axes
    def mesh(host_teeth, teeth, way):
        d = (way * host_teeth / math.tau) % 1 - 0.31
        return math.tau * (0.81 - d) / teeth - (way + math.pi)

    z = 0.93
    gear(18, 0.44, 0.15, blue(), (0, 0, z), 0, 6)
    for teeth, r, mat, way in ((12, 0.27, mint(), math.radians(28)), (10, 0.215, pale(), math.radians(-38))):
        reach = 0.44 + r + 0.09
        gear(teeth, r, 0.15, mat, (reach * math.cos(way), 0, z + reach * math.sin(way)), mesh(18, teeth, way), 5)
    at(cylinder(0.04, z, alu()), shift(0, 0.15, z / 2))   # le pied qui porte l'axe de la grande roue
    at(cylinder(0.05, 0.12, alu()), shift(0, 0.12, z) @ UP)
    at(rounded(1.7, 0.42, 0.09, 0.1, night(), 0.02), shift(0.3, 0, 0.05))


def member():
    at(rounded(0.95, 0.34, 0.07, 0.08, night(), 0.018), shift(0, 0.03, 0.04))
    w, h = 1.28, 0.81
    lean = shift(0, 0.02, 0.06) @ Matrix.Rotation(math.radians(-14), 4, "X") @ shift(0, 0, h / 2)
    at(rounded(w, h, 0.07, 0.026, paint("carte", "1a3fc4", 0.32, 0.5), 0.008), lean @ UP)
    at(rounded(0.7, h, 0.07, 0.027, blue(), 0.008), lean @ shift((w - 0.7) / 2) @ UP)
    s = pale()
    for body, size, x, y, mat, al in (("FinVeille", 0.115, -0.54, 0.26, s, "LEFT"), ("Membre", 0.06, 0.54, 0.265, mint(), "RIGHT"), ("Ton compte, tes suivis, tes alertes", 0.048, -0.54, -0.28, s, "LEFT")):
        at(words(body, size, mat, depth=0.0015, align=al), lean @ shift(x, -0.0145, y) @ UP)
    for k, bar in enumerate((0.12, 0.2, 0.31)):
        at(rounded(0.075, bar, 0.02, 0.02, mint() if k == 2 else s, 0.006), lean @ shift(0.24 + k * 0.12, -0.018, -0.2 + bar / 2) @ UP)
    at(rounded(0.17, 0.13, 0.025, 0.012, alu(), 0.003), lean @ shift(-0.455, -0.015, 0.0) @ UP)


def paper():
    """Le journal du matin plié et un café. La une : tools/blender/journal.py."""
    page = D.materials.new("journal")
    page.use_nodes = True
    n, links = page.node_tree.nodes, page.node_tree.links
    t = n.new("ShaderNodeTexImage")
    t.image = image(ROOT / "journal.png")
    links.new(t.outputs["Color"], n["Principled BSDF"].inputs["Base Color"])
    n["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    w, h, nx, ny = 1.15, 1.5, 60, 60
    for layer in range(4):   # les feuilles du cahier, un peu décalées ; la une se soulève au pli
        verts = [((i / nx - 0.5) * w, (j / ny - 0.5) * h, 0.022 * layer + 0.01 + 0.05 * math.exp(-((1 - i / nx) * 9) ** 2 / 2) * (0.4 + layer * 0.15))
                 for j in range(ny + 1) for i in range(nx + 1)]
        faces = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
        me = D.meshes.new("feuille")
        me.from_pydata(verts, [], faces)
        uv = me.uv_layers.new(name="UVMap")
        for li, loop in enumerate(me.loops):
            i, j = loop.vertex_index % (nx + 1), loop.vertex_index // (nx + 1)
            uv.data[li].uv = (i / nx, j / ny)
        ob = D.objects.new("feuille", me)
        C.scene.collection.objects.link(ob)
        put(ob, page if layer == 3 else pale(), ((3 - layer) * 0.008, (layer - 3) * 0.007, 0), (0, 0, -14))
        ob.modifiers.new("s", "SOLIDIFY").thickness = 0.012
    cup = blue()
    x, y = 0.86, 0.3
    lathe([(0, 0), (0.2, 0), (0.28, 0.025), (0.29, 0.035), (0.27, 0.038), (0.18, 0.02), (0, 0.018)], pale(), (x, y, 0))
    lathe([(0, 0.02), (0.11, 0.02), (0.135, 0.04), (0.165, 0.12), (0.175, 0.27), (0.17, 0.277), (0.162, 0.27), (0.15, 0.12), (0, 0.06)], cup, (x, y, 0))
    cylinder(0.16, 0.004, material("café", (0.05, 0.018, 0.006), 0.1), (x, y, 0.225), bevel=0)
    at(torus(0.065, 0.02, cup), shift(x + 0.2, y - 0.03, 0.155) @ Matrix.Rotation(math.radians(-10), 4, "Z") @ UP)


def logo():
    cylinder(0.54, 0.12, night(), (0, 0, 0.7), (90, 0, 0), 0.03, 200)
    torus(0.54, 0.022, alu(), (0, -0.045, 0.7), (90, 0, 0))
    for k, (h, mat) in enumerate(((0.2, blue()), (0.34, blue()), (0.52, mint()))):
        at(rounded(0.13, h, 0.04, 0.09, mat, 0.02), shift(-0.2 + k * 0.2, -0.09, 0.45 + h / 2) @ UP)
    at(rounded(0.66, 0.34, 0.09, 0.09, alu(), 0.02), shift(0, 0, 0.045))
    box((0.24, 0.12, 0.12), night(), (0, 0, 0.13), None, 0.02)


def crypto(symbol, color):
    def build():
        coin(symbol, 0.5, 0.085, (0, 0, 0.5), (90, 0, 0), color)
        torus(0.5, 0.017, blue(), (0, 0, 0.5), (90, 0, 0))
    return build


def plain():
    """La pièce des autres cryptomonnaies : le logo du site au centre."""
    cylinder(0.5, 0.085, alu(), (0, 0, 0.5), (90, 0, 0), 0.014, 200)
    torus(0.5, 0.017, blue(), (0, 0, 0.5), (90, 0, 0))
    torus(0.4, 0.008, alu(), (0, -0.043, 0.5), (90, 0, 0))
    for k, (h, mat) in enumerate(((0.14, blue()), (0.24, blue()), (0.37, mint()))):
        at(rounded(0.095, h, 0.03, 0.04, mat, 0.012), shift(-0.14 + k * 0.14, -0.05, 0.32 + h / 2) @ UP)


GOLD, SILVER = (1.0, 0.64, 0.24), (0.66, 0.72, 0.86)
CRYPTO = {"btc": GOLD, "eth": SILVER, "usdt": SILVER, "bnb": GOLD, "xrp": SILVER, "sol": SILVER, "usdc": SILVER, "doge": GOLD, "ada": SILVER, "trx": SILVER}
# Pour chaque objet : comment le construire, l'angle de départ, la hauteur de l'appareil photo (degrés) et sa focale
SCENES = {
    "globe": (globe, 0, 8, 70), "bell": (bell, 0, 8, 70), "lens": (lens, 0, 10, 70), "bookmark": (bookmark, 24, 40, 70),
    "quiz": (quiz, 0, 6, 70), "books": (books, 12, 14, 70), "duel": (duel, 0, 10, 70), "orb": (orb, 0, 6, 70),
    "setup": (setup, 0, 16, 70), "console": (console, 0, 16, 60), "ridges": (economy, 24, 14, 70), "bars": (bars, 0, 16, 70),
    "ring": (ring, 0, 8, 70), "stairs": (stairs, 0, 10, 60), "gear": (gears, 0, 12, 60), "member": (member, 0, 14, 60),
    "paper": (paper, 0, 40, 60), "logo": (logo, 0, 8, 70),
    "coin-any": (plain, 0, 4, 70), **{f"coin-{s}": (crypto(s, c), 0, 4, 70) for s, c in CRYPTO.items()},
}


# --- Le studio et la prise de vue ------------------------------------------------------------------------------------
def light(name, loc, size, power, color=(1, 1, 1)):
    data = D.lights.new(name, "AREA")
    data.shape, data.size, data.size_y, data.energy, data.color = "RECTANGLE", size[0], size[1], power, color
    ob = D.objects.new(name, data)
    C.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector((0, 0, 0.35)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def studio(power=0.55):
    world = D.worlds.new("w")
    C.scene.world = world
    world.use_nodes = True
    n, links = world.node_tree.nodes, world.node_tree.links
    env, coord, turn = n.new("ShaderNodeTexEnvironment"), n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
    env.image = image(ROOT / "studio.hdr")
    turn.inputs["Rotation"].default_value = (0, 0, math.radians(120))
    links.new(coord.outputs["Generated"], turn.inputs["Vector"])
    links.new(turn.outputs["Vector"], env.inputs["Vector"])
    links.new(env.outputs["Color"], n["Background"].inputs["Color"])
    n["Background"].inputs["Strength"].default_value = power
    light("clé", (-1.6, -1.7, 2.3), (1.3, 1.3), 62, (1, 0.96, 0.9))
    light("contre-jour", (1.7, 1.5, 1.7), (0.7, 1.7), 60, (0.86, 0.92, 1))
    light("débouchage", (2.2, -1.4, 0.8), (1.2, 1.6), 14)
    bpy.ops.mesh.primitive_plane_add(size=30)
    C.object.is_shadow_catcher, C.object.name = True, "sol"


GRID = 4    # motion.webp : un point de mesure tous les 4 pixels de la photo (1000 × 800)


def travel(cam, size, turn, moving, step):
    """Le chemin, en pixels par photo, de chaque point visible quand l'objet tourne : un lancer de rayon par case."""
    import numpy as np
    w, h = size[0] // GRID, size[1] // GRID
    out, solid = np.zeros((h, w, 2), np.float32), np.zeros((h, w), bool)
    graph, eye = C.evaluated_depsgraph_get(), cam.matrix_world.translation
    view = cam.calc_matrix_camera(graph, x=size[0], y=size[1]) @ cam.matrix_world.inverted()
    corners = [cam.matrix_world @ v for v in cam.data.view_frame(scene=C.scene)]   # haut droite, bas droite, bas gauche, haut gauche
    across, down, first = corners[0] - corners[3], corners[2] - corners[3], corners[3]
    around, back = turn(step), turn(-step)

    def pixel(p):
        q = view @ p.to_4d()
        return q.x / q.w * size[0] / 2, -q.y / q.w * size[1] / 2

    for j in range(h):
        for i in range(w):
            ray = first + across * ((i + 0.5) / w) + down * ((j + 0.5) / h) - eye
            hit, place, _, _, ob, _ = C.scene.ray_cast(graph, eye, ray.normalized())
            while hit and any(m and m.name == "glass" for m in ob.data.materials):   # ce que l'on voit à travers la loupe
                hit, place, _, _, ob, _ = C.scene.ray_cast(graph, place + ray.normalized() * 1e-4, ray.normalized())
            if not hit or ob.name == "sol":
                continue
            solid[j, i] = True
            if moving(ob):
                (x1, y1), (x0, y0) = pixel(around @ place), pixel(back @ place)
                out[j, i] = (x1 - x0) / 2, (y1 - y0) / 2
    # le vide autour de l'objet suit le bord le plus proche, pour que la silhouette se déplace d'un bloc, puis s'arrête
    known = solid.copy()
    for ring in range(9):
        total, count = np.zeros_like(out), np.zeros((h, w), np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            near = np.roll(known, (dy, dx), (0, 1))
            total += np.roll(out, (dy, dx), (0, 1)) * near[..., None]
            count += near
        fresh = ~known & (count > 0)
        out[fresh] = total[fresh] / count[fresh][:, None] * (1 if ring < 4 else 0.8)
        known |= fresh
    return out


def save_motion(maps, folder, width):
    """Les chemins de toutes les photos sur une planche carrée : rouge = vers la droite, vert = vers le bas, 128 = immobile.
    « move » : le plus long, en largeurs de photo."""
    import numpy as np
    from PIL import Image
    columns = math.ceil(math.sqrt(len(maps)))
    rows = math.ceil(len(maps) / columns)
    maps = maps + [np.zeros_like(maps[0])] * (columns * rows - len(maps))
    sheet = np.concatenate([np.concatenate(maps[i * columns:(i + 1) * columns], axis=1) for i in range(rows)])
    most = float(max(1, np.abs(sheet).max()))
    red_green = np.round(128 + sheet / most * 127).astype(np.uint8)
    Image.fromarray(np.dstack([red_green, np.zeros(sheet.shape[:2], np.uint8)]), "RGB").save(folder / "motion.webp", lossless=True, quality=100, method=6)
    path = folder / "spots.json"
    info = json.loads(path.read_text())
    path.write_text(json.dumps({**info, "move": round(most / width, 6), "sheet": [columns, rows]}, separators=(",", ":")))


def photograph(kind, frames, size, samples, out, only=None, motion=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build, start, height, focal = SCENES[kind]
    spinner = build() if kind == "globe" else (build(), None)[1]
    if spinner:
        frames, only = frames if frames == 1 else TURN, only if only is None else [0] if len(only) == 1 else None
    C.view_layer.update()
    solids = [o for o in D.objects if o.type in ("MESH", "CURVE", "FONT")]
    lo, hi = bounds(solids)
    # tout tient dans un cube d'un mètre, posé au centre : la même lumière convient à une pièce et à un globe
    pivot = D.objects.new("plateau", None)
    C.scene.collection.objects.link(pivot)
    rest = {o: o.matrix_world.copy() for o in spinner[0]} if spinner else {}
    middle, scale = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)), 1 / max(hi - lo)
    for o in [o for o in D.objects if o.parent is None and o is not pivot]:
        world = o.matrix_world.copy()
        o.parent = pivot
        o.matrix_world = Matrix.Translation(-middle) @ world
    pivot.scale = (scale,) * 3
    studio()
    s = C.scene
    s.render.engine, s.cycles.device, s.cycles.samples = "CYCLES", "CPU", samples
    s.cycles.use_denoising, s.cycles.denoiser, s.cycles.use_adaptive_sampling = True, "OPENIMAGEDENOISE", True
    s.cycles.max_bounces, s.cycles.sample_clamp_indirect = 10, 6
    s.render.film_transparent, s.cycles.film_transparent_glass = True, True
    s.render.use_persistent_data = True
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = *size, 100
    s.view_settings.view_transform, s.view_settings.look = "Khronos PBR Neutral", "None"
    s.render.image_settings.file_format, s.render.image_settings.color_mode = "PNG", "RGBA"
    cam = D.objects.new("appareil", D.cameras.new("appareil"))
    s.collection.objects.link(cam)
    s.camera, cam.data.lens = cam, focal
    a = math.radians(height)
    cam.rotation_euler = (math.pi / 2 - a, 0, 0)
    if spinner:
        angles = [360 * i / frames for i in range(frames)]
    else:
        angles = [start] if frames == 1 else [start - SWEEP / 2 + SWEEP * i / (frames - 1) for i in range(frames)]

    def pose(angle):
        pivot.rotation_euler.z = 0 if spinner else math.radians(angle)
        for o, matrix in rest.items():
            o.matrix_local = Matrix.Translation(-middle) @ spinner[1](angle) @ matrix
        C.view_layer.update()

    corners, shape = [], {}
    for o in solids:   # les vrais points de l'objet, pas la boîte autour : il remplit le cadre
        points = [v.co.copy() for v in o.data.vertices] if o.type == "MESH" else [Vector(c) for c in o.bound_box]
        shape[o] = points[::max(1, len(points) // 400)]
    # le cadre contient l'objet sur toutes les images, et ne dépend pas de leur nombre : on peut en ajouter plus tard
    for angle in [15 * i for i in range(24)] if spinner else [start - SWEEP / 2 + SWEEP * i / 14 for i in range(15)]:
        pose(angle)
        for o in solids:
            corners += [c for point in shape[o] for c in (o.matrix_world @ point)]
    where, _ = cam.camera_fit_coords(C.evaluated_depsgraph_get(), corners)
    cam.location = where + (where - Vector((0, 0, 0.4))) * 0.09
    C.view_layer.update()
    from bpy_extras.object_utils import world_to_camera_view
    marks = [o for o in D.objects if o.name.startswith("spot:")]
    spots = {o.name[5:]: [] for o in marks}
    if motion:
        step, maps = abs(angles[1] - angles[0]), []
        for angle in angles:
            pose(angle)
            if spinner:   # dans le repère du plateau, réduit et recentré
                now = spinner[1](angle)
                turn = lambda by, now=now, angle=angle: (pivot.matrix_world @ Matrix.Translation(-middle) @ spinner[1](angle + by)
                                                         @ now.inverted() @ Matrix.Translation(middle) @ pivot.matrix_world.inverted())
            else:
                turn = lambda by: Matrix.Rotation(math.radians(by), 4, "Z")
            maps.append(travel(cam, size, turn, (lambda ob: ob.original in rest) if spinner else (lambda ob: True), step))
        return save_motion(maps, out, size[0])
    out.mkdir(parents=True, exist_ok=True)
    for i, angle in enumerate(angles):
        pose(angle)
        for o in marks:
            p = world_to_camera_view(s, cam, o.matrix_world.translation)
            face = 1
            if "n" in o:
                way = ((spinner[1](angle) if spinner else pivot.matrix_world).to_3x3() @ Vector(o["n"])).normalized()
                face = way.dot((cam.location - o.matrix_world.translation).normalized())
            spots[o.name[5:]].append([round(p.x, 4), round(1 - p.y, 4), 1 if face > 0.12 else 0])
        path = out / f"{i:02d}.png"
        if (only is None or i in only) and not path.exists():
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
    (out / "spots.json").write_text(json.dumps({"frames": len(angles), "size": list(size), "loop": bool(spinner), "spots": spots}, separators=(",", ":")))


if __name__ == "__main__":
    ask = argparse.ArgumentParser()
    ask.add_argument("root", type=Path)
    ask.add_argument("--kinds", default=",".join(SCENES))
    ask.add_argument("--frames", type=int, default=15)
    ask.add_argument("--size", default="1000x800")
    ask.add_argument("--samples", type=int, default=64)
    ask.add_argument("--only", type=int, nargs="*", help="seulement ces images (celle du milieu, plus grande, sert d'affiche)")
    ask.add_argument("--motion", action="store_true", help="motion.webp seulement, à côté des photos déjà rangées")
    ask.add_argument("--out", type=Path, required=True)
    options = ask.parse_args(sys.argv[1:])
    ROOT = options.root.resolve()
    for one in options.kinds.split(","):
        photograph(one, options.frames, tuple(map(int, options.size.split("x"))), options.samples, options.out / one, options.only, options.motion)
        print("fait :", one, flush=True)
