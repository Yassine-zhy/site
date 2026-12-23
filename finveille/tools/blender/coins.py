"""Les faces des pièces (page Crypto), sculptées dans Blender puis photographiées en cartes de relief.

    pip install bpy            # Blender sans fenêtre (Python 3.13)
    python tools/blender/coins.py [BTC,ETH…]

Chaque face est un vrai volume : champ en creux, grènetis, légende en couronne, emblème biseauté. Deux images en sortent
dans static/fv3d/img/ : « -n » (l'orientation de la surface) et « -orm » (rouge : creux ombrés, vert : satiné ou poli,
bleu : métal), que Three.js pose sur un simple disque : le détail d'une sculpture, le poids d'une image."""

import math
import sys
from pathlib import Path

import bpy

OUT = Path(__file__).resolve().parents[2] / "static" / "fv3d" / "img"
FONT = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
HEAVY = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
COINS = {"BTC": "BITCOIN", "ETH": "ETHEREUM", "SOL": "SOLANA", "USDT": "TETHER", "BNB": "BNB CHAIN", "XRP": "RIPPLE",
         "USDC": "USD COIN", "DOGE": "DOGECOIN", "ADA": "CARDANO", "TRX": "TRON"}
GLYPHS = {"BTC": "₿", "USDT": "₮", "BNB": "B", "XRP": "X", "USDC": "$", "DOGE": "Ð", "ADA": "₳", "TRX": "T"}


def add(name, data):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def text(body, size, font, depth, bevel):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, "CENTER", "CENTER"
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.offset = depth, bevel, 4, -bevel * 0.6
    cu.resolution_u = 16
    return add("t", cu)


def ring(radius, tube, z=0.0):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=tube, major_segments=256, minor_segments=20, location=(0, 0, z))
    bpy.ops.object.shade_smooth()


def arc_text(body, radius, middle, direction):
    step = 0.14 / radius
    a = middle - direction * step * (len(body) - 1) / 2
    for ch in body:
        if ch != " ":
            t = text(ch, 0.155, FONT, 0.006, 0.007)
            t.location = (math.cos(a) * radius, math.sin(a) * radius, 0.006)
            t.rotation_euler.z = a + (math.pi / 2 if direction > 0 else -math.pi / 2)
        a += direction * step


def prism(points, height, bevel=0.018):
    """Un polygone extrudé aux arêtes biseautées."""
    cu = bpy.data.curves.new("p", "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for p, (x, y) in zip(sp.points, points):
        p.co = (x, y, 0, 1)
    sp.use_cyclic_u = True
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.offset = height, bevel, 3, -bevel * 0.5
    return add("p", cu)


def facet(points, name="f"):
    me = bpy.data.meshes.new(name)
    me.from_pydata(points, [], [tuple(range(len(points)))])
    return add(name, me)


def emblem(sym):
    if sym == "ETH":   # l'octaèdre : quatre facettes en haut, deux en bas, chacune inclinée
        w, top, mid, low = 0.27, 0.46, -0.06, -0.20
        z, e = 0.12, 0.006
        c, n = (0, mid - 0.02, z), (0, top, e)
        facet([(-w, mid + 0.02, e), c, n]); facet([c, (w, mid + 0.02, e), n])
        facet([(-w, mid + 0.02, e), (0, low + 0.03, e), c]); facet([(0, low + 0.03, e), (w, mid + 0.02, e), c])
        g = 0.055
        facet([(-w, mid + 0.02 - g * 1.6, e), (0, -0.47, e), (0, low - g * 0.7, z * 0.75)])
        facet([(0, low - g * 0.7, z * 0.75), (0, -0.47, e), (w, mid + 0.02 - g * 1.6, e)])
    elif sym == "SOL":   # trois barres obliques
        for k, lean in ((1, 1), (0, -1), (-1, 1)):
            y, h, w, s = k * 0.235, 0.078, 0.3, 0.075 * lean
            prism([(-w - s, y - h), (w - s, y - h), (w + s, y + h), (-w + s, y + h)], 0.03)
    else:
        t = text(GLYPHS.get(sym, sym[0]), 1.15 if sym != "BTC" else 1.3, HEAVY, 0.022, 0.024)
        t.rotation_euler.z = math.radians(-13) if sym == "BTC" else 0
        bpy.context.view_layer.update()   # centre l'encre, pas la boîte de la lettre
        xs = [(t.matrix_world @ v.co) for v in t.to_mesh().vertices]
        cx, cy = (min(v.x for v in xs) + max(v.x for v in xs)) / 2, (min(v.y for v in xs) + max(v.y for v in xs)) / 2
        t.location = (-cx, -cy, 0.01)


def emission(kind):
    """Un matériau qui « peint » une mesure de la surface au lieu de la lumière."""
    m = bpy.data.materials.new(kind)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new
    em, out = new("ShaderNodeEmission"), new("ShaderNodeOutputMaterial")
    link(em.outputs[0], out.inputs[0])
    geo = new("ShaderNodeNewGeometry")
    if kind == "normal":
        mul = new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY_ADD"
        mul.inputs[1].default_value = mul.inputs[2].default_value = (0.5, 0.5, 0.5)
        link(geo.outputs["Normal"], mul.inputs[0])
        link(mul.outputs[0], em.inputs[0])
    else:
        ao = new("ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value, ao.samples = 0.09, 24
        sep, ramp, mix = new("ShaderNodeSeparateXYZ"), new("ShaderNodeMapRange"), new("ShaderNodeCombineColor")
        link(geo.outputs["Position"], sep.inputs[0])
        link(sep.outputs["Z"], ramp.inputs["Value"])
        for key, v in (("From Min", 0.004), ("From Max", 0.02), ("To Min", 0.24), ("To Max", 0.44)):   # poli au fond, satiné en relief
            ramp.inputs[key].default_value = v
        link(ao.outputs["AO"], mix.inputs[0])
        link(ramp.outputs[0], mix.inputs[1])
        mix.inputs[2].default_value = 1
        link(mix.outputs[0], em.inputs[0])
    return m


def shoot(material, path, size, samples):
    scene = bpy.context.scene
    for ob in scene.objects:
        if ob.type in ("MESH", "FONT", "CURVE"):
            ob.data.materials.clear()
            ob.data.materials.append(material)
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.cycles.samples = samples
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def make(sym):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.display_settings.display_device = "sRGB"
    scene.view_settings.view_transform = "Raw"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90
    bpy.ops.mesh.primitive_plane_add(size=4)
    ring(0.945, 0.03)
    ring(0.62, 0.011)
    for k in range(108):   # le grènetis
        a = k / 108 * math.tau
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0135, segments=16, ring_count=8, location=(math.cos(a) * 0.885, math.sin(a) * 0.885, 0.002))
        bpy.ops.object.shade_smooth()
    arc_text(COINS[sym], 0.745, math.pi / 2, -1)
    arc_text(sym, 0.745, -math.pi / 2, 1)
    for a in (0, math.pi):   # deux étoiles séparent les légendes
        pts = [(math.cos(i / 10 * math.tau + a) * (0.05 if i % 2 == 0 else 0.022) + math.cos(a) * 0.745,
                math.sin(i / 10 * math.tau + a) * (0.05 if i % 2 == 0 else 0.022) + math.sin(a) * 0.745) for i in range(10)]
        prism(pts, 0.004, 0.006)
    emblem(sym)
    cam = bpy.data.cameras.new("c")
    cam.type, cam.ortho_scale = "ORTHO", 2.0
    co = add("c", cam)
    co.location.z = 5
    scene.camera = co
    shoot(emission("normal"), OUT / f"coin-{sym.lower()}-n.jpg", 1024, 16)
    shoot(emission("orm"), OUT / f"coin-{sym.lower()}-orm.jpg", 512, 12)
    print("pièce", sym)


if __name__ == "__main__":
    for s in (sys.argv[1].split(",") if len(sys.argv) > 1 else COINS):
        make(s)
