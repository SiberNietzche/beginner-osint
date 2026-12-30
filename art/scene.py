"""Arayüz görsellerini Blender'da üretir: blender -b --factory-startup -P art/scene.py -- hero|icons ÇIKTI [örnek]
Bütün modeller bu dosyada kodla kurulur; dış varlık kullanılmaz."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

what, out = sys.argv[sys.argv.index("--") + 1:][:2]
samples = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 96
only = next((a[5:].split(",") for a in sys.argv if a.startswith("yeni=")), None)  # yeni=ad1,ad2: yalnızca bu simgeler
out = Path(out).resolve()
TEAL, AMBER, DEEP = (0.03, 0.72, 0.60), (1.0, 0.40, 0.02), (0.004, 0.018, 0.027)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = samples
scene.cycles.use_denoising = True
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in ("OPTIX", "CUDA", "HIP"):
    try:
        prefs.compute_device_type = backend
        prefs.get_devices()
        if any(d.type == backend for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == backend
            scene.cycles.device = "GPU"
            print("AYGIT", backend)
            break
    except TypeError:
        pass
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (*DEEP, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.6


def material(name, color, rough=0.4, metal=0.0, glow=0.0, sheen=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Sheen Weight"].default_value = sheen
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


DARK = material("dark", (0.012, 0.05, 0.065), 0.32, 0.75)
BODY = material("body", (0.05, 0.17, 0.20), 0.38, 0.3)
GLOW = material("teal", TEAL, 0.4, glow=0.95)
SOFT = material("tealsoft", (0.03, 0.25, 0.26), 0.45, 0.2, glow=0.35)
HOT = material("amber", AMBER, 0.4, glow=1.25)
FELT = material("felt", (0.83, 0.87, 0.86), 0.85, sheen=0.5)
BAND = material("band", (0.01, 0.035, 0.045), 0.5)


def add(mesh_op, mat, bevel=0.0, smooth=False, **kw):
    mesh_op(**kw)
    o = bpy.context.object
    o.data.materials.append(mat)
    if bevel:
        mod = o.modifiers.new("b", "BEVEL")
        mod.width, mod.segments = bevel, 4
    if smooth:
        bpy.ops.object.shade_smooth()
    return o


P = bpy.ops.mesh


def box(size, loc, mat, bevel=0.06, rot=(0, 0, 0)):
    o = add(P.primitive_cube_add, mat, size=1, location=loc, rotation=rot)
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = o.modifiers.new("b", "BEVEL")
    mod.width, mod.segments = bevel, 5
    return o


def cyl(r, d, loc, mat, rot=(0, 0, 0), bevel=0.03, v=64):
    return add(P.primitive_cylinder_add, mat, bevel, radius=r, depth=d, location=loc, rotation=rot, vertices=v)


def ball(r, loc, mat, scale=(1, 1, 1)):
    o = add(P.primitive_uv_sphere_add, mat, smooth=True, radius=r, location=loc, segments=48, ring_count=24)
    o.scale = scale
    return o


def torus(R, r, loc, mat, rot=(0, 0, 0)):
    return add(P.primitive_torus_add, mat, smooth=True, major_radius=R, minor_radius=r, location=loc, rotation=rot,
               major_segments=128, minor_segments=20)


def rod(a, b, r, mat):
    a, b = Vector(a), Vector(b)
    d = b - a
    o = cyl(r, d.length, (a + b) / 2, mat, bevel=0, v=20)
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return o


def light(loc, target, energy, size, color):
    data = bpy.data.lights.new("l", "AREA")
    data.energy, data.size, data.color = energy, size, color
    o = bpy.data.objects.new("l", data)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(o)


def camera(loc, target, lens=None, ortho=None):
    data = bpy.data.cameras.new("c")
    o = bpy.data.objects.new("c", data)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if ortho:
        data.type, data.ortho_scale = "ORTHO", ortho
    else:
        data.lens = lens
    scene.collection.objects.link(o)
    scene.camera = o
    return data


def hat():
    """Beyaz şapka: etik hacker simgesi. Yüzey, açıya göre değişen bir kesitin döndürülmesiyle kurulur."""
    profile = [(0.0, 1.10), (0.30, 1.13), (0.58, 1.16), (0.76, 1.13), (0.84, 1.02), (0.88, 0.80), (0.93, 0.50),
               (0.98, 0.22), (1.02, 0.08), (1.12, 0.02), (1.32, 0.0), (1.58, 0.02), (1.80, 0.07), (1.86, 0.10),
               (1.85, 0.05), (1.78, 0.01), (1.56, -0.04), (1.30, -0.06), (1.05, -0.05), (0.96, 0.05), (0.90, 0.4), (0.8, 0.9), (0.0, 1.02)]
    n, verts, faces = 128, [], []
    for r, z in profile:
        for i in range(n):
            a = 2 * math.pi * i / n
            x, y, zz = r * math.cos(a) * 1.0, r * math.sin(a) * 1.16, z
            if z > 0.35 and r < 1.0:  # tepe: ortada uzunlamasına oluk, önde iki yandan çimdik
                top = min(1, (z - 0.35) / 0.7)
                zz -= 0.27 * top * math.exp(-(x / 0.27) ** 2) * (0.75 + 0.25 * math.cos(a) ** 2)
                front = max(0.0, -y / 1.0)
                x *= 1 - 0.36 * top * front ** 1.4
                zz -= 0.10 * top * front
            if r > 1.05:  # kenar: yanlar yukarı, ön aşağı
                e = (r - 1.05) / 0.8
                zz += 0.30 * e ** 1.6 * math.cos(a) ** 2 - 0.16 * e ** 1.5 * max(0, -math.sin(a)) + 0.05 * e * max(0, math.sin(a))
            verts.append((x, y, zz))
    for j in range(len(profile) - 1):
        for i in range(n):
            k = (i + 1) % n
            faces.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
    mesh = bpy.data.meshes.new("hat")
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    o = bpy.data.objects.new("hat", mesh)
    scene.collection.objects.link(o)
    mesh.materials.append(FELT)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0005)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth()
    s = o.modifiers.new("s", "SUBSURF")
    s.levels = s.render_levels = 1
    band = cyl(1.0, 0.24, (0, 0, 0.215), BAND, bevel=0.02, v=128)
    band.scale = (1.012, 1.172, 1)
    for c in (band,):
        c.parent = o
    return o


def hero():
    scene.render.resolution_x, scene.render.resolution_y = 1100, 1100
    floor = add(P.primitive_plane_add, material("floor", (0.004, 0.02, 0.028), 0.22, 0.6), size=60, location=(0, 0, -0.9))
    # arayüzdeki sinyal halkasının üç boyutlu karşılığı
    hot = {23, 61, 118, 171, 240, 297, 355, 402}
    small = bpy.data.meshes.new("tile")
    ref = box((0.13, 0.13, 0.13), (0, 0, -20), BODY, 0.02)
    dg = bpy.context.evaluated_depsgraph_get()
    small = bpy.data.meshes.new_from_object(ref.evaluated_get(dg))
    variants = []
    for mat in (BODY, SOFT, GLOW, HOT):
        m = small.copy()
        m.materials.clear()
        m.materials.append(mat)
        variants.append(m)
    count = 430
    for i in range(count):
        a = i * 2.399963
        r = math.sqrt(2.75 ** 2 + (4.7 ** 2 - 2.75 ** 2) * (i + .5) / count)
        kind = 3 if i in hot else 2 if i % 17 == 0 else 1 if i % 4 == 0 else 0
        h = 1.0 + 0.9 * (0.5 + 0.5 * math.sin(a * 3 + r * 2)) + (2.2 if kind == 3 else 0)
        o = bpy.data.objects.new("t", variants[kind])
        o.location = (math.cos(a) * r, math.sin(a) * r, -0.9 + 0.065 * h)
        o.rotation_euler = (0, 0, a)
        o.scale = (1, 1, h)
        scene.collection.objects.link(o)
        if kind == 3:
            rod((math.cos(a) * r, math.sin(a) * r, -0.62), (math.cos(a) * 1.05, math.sin(a) * 1.05, -0.62), 0.011, HOT)
            ball(0.075, (math.cos(a) * 1.05, math.sin(a) * 1.05, -0.62), HOT)
    cyl(1.42, 0.16, (0, 0, -0.80), DARK, bevel=0.05, v=128)
    torus(1.42, 0.022, (0, 0, -0.70), GLOW)
    torus(1.05, 0.012, (0, 0, -0.70), GLOW)
    cyl(0.62, 0.22, (0, 0, -0.64), BODY, bevel=0.05, v=96)
    torus(0.62, 0.016, (0, 0, -0.52), GLOW)
    h = hat()
    h.location = (0, 0, 0.42)
    h.rotation_euler = (math.radians(-9), math.radians(7), math.radians(-34))
    light((-4.5, -5, 6), (0, 0, 0.6), 520, 3, (0.80, 0.95, 1.0))
    light((5, 2.5, 3.2), (0, 0, 0.6), 620, 2.2, (0.10, 0.85, 0.75))
    light((-3, 5, 2.4), (0, 0, 0.8), 420, 2, (1.0, 0.55, 0.16))
    cam = camera((0.0, -10.2, 5.7), (0, 0, 0.45), lens=55)
    cam.dof.use_dof = True
    cam.dof.focus_distance = 11.0
    cam.dof.aperture_fstop = 1.6
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out / "hero.png")
    bpy.ops.render.render(write_still=True)


R90 = math.pi / 2


def text(body, size, loc, mat, extrude=0.07):
    curve = bpy.data.curves.new("t", "FONT")
    curve.body, curve.size, curve.extrude, curve.bevel_depth = body, size, extrude, 0.006
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    curve.font = bpy.data.fonts.load("C:/Windows/Fonts/bahnschrift.ttf")
    o = bpy.data.objects.new("t", curve)
    o.location, o.rotation_euler = loc, (R90, 0, 0)
    curve.materials.append(mat)
    scene.collection.objects.link(o)


# Simgeler XZ düzleminde, yaklaşık 2 birimlik alana kurulur; ön yüz -Y yönündedir.
def i_search():
    torus(.55, .12, (-.2, 0, .22), GLOW, (R90, 0, 0)); cyl(.5, .05, (-.2, .02, .22), SOFT, (R90, 0, 0)); rod((.2, 0, -.2), (.78, 0, -.78), .14, BODY); ball(.09, (-.2, -.08, .22), HOT)
def i_case():
    box((1.75, .2, 1.15), (0, .16, .02), BODY, .08); box((.7, .2, .3), (-.5, .16, .62), BODY, .08); box((1.4, .06, .9), (.02, 0, .12), FELT, .03, (0, .05, 0))
    box((1.75, .14, .92), (0, -.14, -.14), SOFT, .08); box((.62, .06, .15), (0, -.24, -.1), HOT, .03)
def i_telegram():
    m = bpy.data.meshes.new("plane"); m.from_pydata([(-.95, 0, .1), (.95, -.1, .75), (.45, 0, -.8), (-.18, -.05, -.14), (-.1, .32, -.72), (.02, .02, -.3)], [], [(0, 1, 3), (3, 1, 2), (3, 1, 4), (4, 1, 5), (5, 1, 2)])
    for i, mat in enumerate((BODY, SOFT, GLOW, HOT, SOFT)): m.materials.append(mat); m.polygons[i].material_index = i
    o = bpy.data.objects.new("plane", m); scene.collection.objects.link(o); mod = o.modifiers.new("s", "SOLIDIFY"); mod.thickness = .06
def i_user():
    ball(.42, (0, 0, .45), GLOW); ball(.82, (0, 0, -.72), BODY, (1, .55, .75)); ball(.13, (.62, -.3, .72), HOT)
def i_phone():
    box((1.0, .2, 1.85), (0, 0, 0), BODY, .14, (0, .16, 0)); box((.82, .04, 1.42), (0, -.11, .03), GLOW, .06, (0, .16, 0)); ball(.17, (.6, -.2, .8), HOT)
def i_social():
    box((1.5, .34, 1.0), (-.12, .15, .22), BODY, .16); box((.3, .3, .3), (-.5, .15, -.36), BODY, .05, (0, .78, 0))
    for x in (-.5, -.12, .26): ball(.1, (x, -.06, .22), GLOW)
    box((.95, .3, .62), (.42, -.3, -.42), HOT, .13)
def i_message():
    box((1.7, .24, 1.15), (0, 0, 0), BODY, .1); rod((-.78, -.16, .5), (0, -.16, -.08), .045, GLOW); rod((.78, -.16, .5), (0, -.16, -.08), .045, GLOW); ball(.21, (.8, -.2, .58), HOT)
def i_code():
    box((1.9, .2, 1.35), (0, .1, 0), DARK, .1); box((1.9, .22, .2), (0, .08, .6), BODY, .06)
    text("</>", .85, (0, -.02, -.1), GLOW); ball(.05, (-.8, -.06, .6), HOT)
def i_game():
    box((1.5, .4, .75), (0, 0, 0), BODY, .25)
    for s in (-1, 1): ball(.42, (s * .68, 0, -.22), BODY, (1, .62, 1.15))
    box((.42, .1, .13), (-.45, -.24, .1), GLOW, .03); box((.13, .1, .42), (-.45, -.24, .1), GLOW, .03)
    for x, z in ((.45, .28), (.45, -.06), (.28, .11), (.62, .11)): cyl(.075, .1, (x, -.24, z), HOT, (R90, 0, 0), .02)
def i_video():
    box((1.8, .3, 1.25), (0, .05, 0), BODY, .2); o = cyl(.42, .16, (0, -.18, 0), HOT, (R90, math.radians(90), 0), .04, 3)
def i_music():
    for x in (-.42, .5): ball(.28, (x, 0, -.6), GLOW, (1.15, .7, .85))
    rod((-.17, 0, -.55), (-.17, 0, .7), .055, BODY); rod((.76, 0, -.55), (.76, 0, .85), .055, BODY); box((1.03, .16, .24), (.295, 0, .8), HOT, .04, (0, -.16, 0))
def i_art():
    cyl(.95, .22, (0, .05, 0), BODY, (R90, 0, 0), .07); cyl(.2, .3, (.42, .05, -.36), DARK, (R90, 0, 0))
    for a, m in ((150, HOT), (100, GLOW), (45, SOFT), (200, GLOW), (250, HOT)): ball(.15, (math.cos(math.radians(a)) * .6, -.1, math.sin(math.radians(a)) * .6), m, (1, .6, 1))
def i_forum():
    for k, (w, m) in enumerate(((1.8, BODY), (1.4, BODY), (1.6, BODY))):
        z = .58 - k * .58; box((w, .26, .42), ((w - 1.8) / 2, 0, z), m, .09); ball(.1, (-.68, -.15, z), HOT if k == 1 else GLOW); box((w - .75, .06, .08), ((w - 1.8) / 2 + .2, -.15, z), SOFT, .02)
def i_shop():
    box((1.35, .55, 1.15), (0, 0, -.25), BODY, .1); torus(.36, .055, (0, 0, .34), GLOW, (R90, 0, 0)); box((.5, .08, .5), (0, -.3, -.28), HOT, .06, (0, .785, 0))
def i_learn():
    for s in (-1, 1): box((.95, .2, 1.15), (s * .47, 0, -.1), BODY, .05, (0, 0, s * .28))
    for z in (.2, -.05, -.3):
        for s in (-1, 1): box((.55, .05, .06), (s * .48, -.14, z), GLOW, .02, (0, 0, s * .28))
    box((.18, .1, .7), (.62, -.2, .32), HOT, .02)
def i_finance():
    for k, h in enumerate((.5, .85, 1.25)): box((.36, .36, h), (-.62 + k * .5, 0, -.75 + h / 2), BODY if k < 2 else GLOW, .05)
    cyl(.34, .12, (.72, -.25, .55), HOT, (R90, 0, .3), .03)
def i_life():
    ball(.62, (0, 0, .3), BODY, (1, .55, 1)); o = add(P.primitive_cone_add, BODY, .02, True, radius1=.02, radius2=.55, depth=.95, location=(0, 0, -.42), vertices=64); o.scale = (1, .55, 1); ball(.25, (0, -.3, .32), HOT)
def i_adult():
    cyl(.92, .22, (0, 0, 0), BODY, (R90, 0, 0), .07); torus(.92, .06, (0, -.1, 0), HOT, (R90, 0, 0)); text("18+", .8, (0, -.14, 0), GLOW)
def i_other():
    for x in (-.52, .52):
        for z in (-.52, .52): box((.72, .32, .72), (x, 0, z), HOT if x > 0 and z > 0 else BODY, .12)
    ball(.14, (-.52, -.2, .52), GLOW)
def i_target():
    torus(.85, .07, (0, 0, 0), BODY, (R90, 0, 0)); torus(.5, .05, (0, 0, 0), GLOW, (R90, 0, 0)); ball(.2, (0, 0, 0), HOT)
    for a in range(4): rod((math.cos(a * R90) * .72, 0, math.sin(a * R90) * .72), (math.cos(a * R90) * 1.08, 0, math.sin(a * R90) * 1.08), .05, BODY)
def i_category():
    box((1.75, .3, 1.15), (0, .1, -.1), BODY, .1); box((.75, .3, .3), (-.48, .1, .52), BODY, .08)
    for k, m in enumerate((GLOW, HOT, SOFT)): box((.38, .16, .38), (-.5 + k * .5, -.12, -.12), m, .07)
def i_globe():
    ball(.82, (0, 0, 0), BODY)
    for t in (0, 60, 120): torus(.85, .022, (0, 0, 0), GLOW, (R90, 0, math.radians(t)))
    torus(.85, .022, (0, 0, 0), GLOW)
    for a, b in ((40, 30), (110, -20), (160, 40)): ball(.1, (.86 * math.cos(math.radians(b)) * math.cos(math.radians(a)), -.86 * math.cos(math.radians(b)) * math.sin(math.radians(a)), .86 * math.sin(math.radians(b))), HOT)


def icons():
    scene.render.resolution_x = scene.render.resolution_y = 192
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    light((-3, -4, 4), (0, 0, 0), 330, 2.5, (.85, .97, 1)); light((4, -1, 1.5), (0, 0, 0), 260, 1.5, (.15, .9, .8)); light((-2, 3, 3), (0, 0, 0), 260, 1.5, (1, .6, .25))
    camera((-2.3, -7, 2.5), (0, 0, 0), ortho=2.75)
    keep = set(scene.objects)
    for name, make in [(k[2:], v) for k, v in globals().items() if k.startswith("i_") and (not only or k[2:] in only)]:
        make()
        scene.render.filepath = str(out / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        for o in [o for o in scene.objects if o not in keep]:
            bpy.data.objects.remove(o, do_unlink=True)


out.mkdir(parents=True, exist_ok=True)
{"hero": hero, "icons": icons}[what]()
print("TAMAM", what)
