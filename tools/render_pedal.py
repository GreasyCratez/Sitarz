"""Optional art bake: blender -b -P tools/render_pedal.py [-- --draft] [-- --desk] [-- --dry]
(Blender 5.x), after python tools/face_paint.py and python tools/desk_wood.py.

The normal MPC build uses this script's checked-in results in tools/chassis/: pedal.png (the plate, 1280 x 628, RGBA on a
transparent film with the pedal's shadow), desk.png (--desk: the butcher-block desk alone under the same lights)
and anchors.json (where every live control sits on the screen).
All geometry, materials and lighting are original. Positions are in inches (face_geom.py).
Same route as Junkz 0.2.0, Howlz 0.2.0 and Chirpz 0.2.0 (handbook references/pedal-3d-process.md). Here: a landscape
white-enamel box, five black knurled knobs, one larger white knob, two hex-nut footswitches with a lamp each.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import face_geom as G  # noqa: E402

DRAFT = "--draft" in sys.argv
DESK = "--desk" in sys.argv          # the desk alone (desk.png)
DRY = "--dry" in sys.argv            # print the framing, render nothing
OUT = TOOLS / "chassis"
OUT.mkdir(exist_ok=True)
SW, SH = 1280, 628
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24 if DRAFT else 220
scene.cycles.use_denoising = True
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        if any(dev.type == backend for dev in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type == backend
            scene.cycles.device = "GPU"
            break
    except (TypeError, RuntimeError):
        continue
scene.render.resolution_x, scene.render.resolution_y = SW, SH
scene.render.resolution_percentage = 100
scene.render.film_transparent = not DESK
scene.render.image_settings.color_mode = "RGB" if DESK else "RGBA"
scene.world = bpy.data.worlds.new("Dim studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.17, 0.18, 0.19, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.30
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"


def material(name, color, metal=0.0, rough=0.4, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.06
    return m


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


WHITE = srgb((232, 231, 224))      # the enamel: the print's ground, exactly
chrome = material("Chrome", (0.86, 0.85, 0.82), 1.0, 0.09)
nickel = material("Satin nickel", (0.62, 0.61, 0.58), 1.0, 0.30)
black = material("Black knob plastic", (0.012, 0.012, 0.013), 0.0, 0.30, 0.25)
ivory = material("White knob plastic", srgb((236, 234, 226)), 0.0, 0.32, 0.35)
rubber = material("Black plastic", (0.012, 0.012, 0.012), 0.0, 0.5)
lens = material("Lamp lens", (0.02, 0.02, 0.022), 0.0, 0.08, 0.9)

# the enamel: the painted face on the top, plain white everywhere else, one clear coat over both
enamel = material("White enamel", WHITE, 0.0, 0.34, 0.85)
nt = enamel.node_tree
bsdf = nt.nodes["Principled BSDF"]
tc = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Location"].default_value = (0.5, 0.5, 0)
mp.inputs["Scale"].default_value = (1.0 / G.PED_W, 1.0 / G.PED_L, 1)
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(str(OUT / "face.png"))
tex.extension = "EXTEND"
tex.interpolation = "Cubic"
geo = nt.nodes.new("ShaderNodeNewGeometry")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
rng_ = nt.nodes.new("ShaderNodeMapRange")
rng_.inputs["From Min"].default_value = 0.55
rng_.inputs["From Max"].default_value = 0.90
mixn = nt.nodes.new("ShaderNodeMix")
mixn.data_type = "RGBA"
mixn.inputs["A"].default_value = (*WHITE, 1)
nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
nt.links.new(sep.outputs["Z"], rng_.inputs["Value"])
nt.links.new(rng_.outputs["Result"], mixn.inputs["Factor"])
nt.links.new(tex.outputs["Color"], mixn.inputs["B"])
nt.links.new(mixn.outputs["Result"], bsdf.inputs["Base Color"])


def finish(obj, name, mat, bevel=0.0, segments=4):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Rolled edge", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        normal = obj.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return obj


def box(name, loc, dims, mat, bevel=0.035, segments=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, mat, bevel, segments)


def cyl(name, loc, r, h, mat, rot=(0, 0, 0), bevel=0.012, n=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    for f in o.data.polygons:
        f.use_smooth = len(f.vertices) == 4
    return finish(o, name, mat, bevel)


def lathe(name, x, y, z0, R, h, rings, mat, lobes=0, depth=0.0, seg=384):
    """A turned part from (height, radius, how much knurl) rings, closed at the top and bottom."""
    bm = bmesh.new()
    loops = []
    for zf, rf, fl in rings:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            flute = 1.0 - depth * fl * (0.5 - 0.5 * math.cos(lobes * a)) if lobes else 1.0
            r = R * rf * flute
            loop.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zf * h)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    top = bm.verts.new((0, 0, rings[-1][0] * h))
    for i in range(seg):
        bm.faces.new((loops[-1][i], loops[-1][(i + 1) % seg], top))
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z0)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


# the black knob: a low flared foot, straight sides with a fine straight knurl, a chamfer, a nearly flat top
KNURLED = [(0.00, 1.000, 0.0), (0.05, 1.000, 0.0), (0.09, 0.985, 0.6), (0.13, 0.975, 1.0), (0.84, 0.955, 1.0), (0.90, 0.935, 0.5),
           (0.95, 0.890, 0.0), (0.985, 0.820, 0.0), (1.000, 0.760, 0.0), (1.004, 0.500, 0.0), (1.006, 0.200, 0.0)]
# the white knob: smooth, slightly tapered, a soft shoulder
SMOOTH = [(0.00, 1.000, 0.0), (0.04, 1.000, 0.0), (0.80, 0.960, 0.0), (0.90, 0.935, 0.0), (0.96, 0.880, 0.0), (0.992, 0.790, 0.0),
          (1.000, 0.700, 0.0), (1.004, 0.450, 0.0), (1.006, 0.200, 0.0)]

H = G.PED_H
# the desk: an oiled butcher-block top (tools/desk_wood.py draws the colour and the relief, 192 px per inch).
# Under the pedal it is the shadow catcher, so the plate carries the pedal's real shadow and the wood's warm bounce;
# with --desk it is rendered by itself, as the page background.
TABLE_W, TABLE_H, TABLE_CX = 18.0, 10.0, 4.4
wood = bpy.data.materials.new("Butcher block")
wood.use_nodes = True
wn = wood.node_tree
wb = wn.nodes["Principled BSDF"]
wtc = wn.nodes.new("ShaderNodeTexCoord")
wmp = wn.nodes.new("ShaderNodeMapping")
wmp.inputs["Location"].default_value = (0.5 - TABLE_CX / TABLE_W, 0.5, 0)
wmp.inputs["Scale"].default_value = (1.0 / TABLE_W, 1.0 / TABLE_H, 1)
wcol = wn.nodes.new("ShaderNodeTexImage")
wcol.image = bpy.data.images.load(str(OUT / "desk_albedo.png"))
wcol.interpolation = "Cubic"
whgt = wn.nodes.new("ShaderNodeTexImage")
whgt.image = bpy.data.images.load(str(OUT / "desk_height.png"))
whgt.image.colorspace_settings.name = "Non-Color"
wbump = wn.nodes.new("ShaderNodeBump")
wbump.inputs["Strength"].default_value = 0.22
wbump.inputs["Distance"].default_value = 0.012
wrough = wn.nodes.new("ShaderNodeMapRange")       # pores and seams stay matt, the sanded wood takes the oil
wrough.inputs["To Min"].default_value = 0.68
wrough.inputs["To Max"].default_value = 0.50
wn.links.new(wtc.outputs["Object"], wmp.inputs["Vector"])
wn.links.new(wmp.outputs["Vector"], wcol.inputs["Vector"])
wn.links.new(wmp.outputs["Vector"], whgt.inputs["Vector"])
wn.links.new(wcol.outputs["Color"], wb.inputs["Base Color"])
wn.links.new(whgt.outputs["Color"], wbump.inputs["Height"])
wn.links.new(wbump.outputs["Normal"], wb.inputs["Normal"])
wn.links.new(whgt.outputs["Color"], wrough.inputs["Value"])
wn.links.new(wrough.outputs["Result"], wb.inputs["Roughness"])
wb.inputs["Coat Weight"].default_value = 0.10
wb.inputs["Coat Roughness"].default_value = 0.34
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
catcher = bpy.context.object
catcher.name = "Desk"
catcher.data.materials.append(wood)
catcher.is_shadow_catcher = not DESK
box("Die-cast box", (0, 0, H / 2), (G.PED_W, G.PED_L, H), enamel, 0.115, 12)
box("Base plate", (0, 0, 0.012), (G.PED_W - 0.03, G.PED_L - 0.03, 0.05), rubber, 0.01)

anchors = {}
KR = G.KNOB_R * G.UNIT
KH = 0.44
for name, (u, v) in G.KNOBS.items():
    x, y = G.model_xy(u, v)
    cyl("Pot nut", (x, y, H + 0.010), KR * 0.70, 0.020, nickel, bevel=0.004, n=6)
    lathe("Knob " + name, x, y, H + 0.022, KR, KH, KNURLED, black, lobes=44, depth=0.06)
    top = H + 0.022 + 1.006 * KH
    anchors[name] = dict(c=(x, y, top), ex=(x + KR, y, top), ey=(x, y + KR, top), ez=(x, y, top - KR))
bname, (bu, bv) = G.BIG
BR = G.BIG_R * G.UNIT
BH = 0.56
bx, by = G.model_xy(bu, bv)
cyl("Encoder nut", (bx, by, H + 0.010), BR * 0.60, 0.020, nickel, bevel=0.004, n=6)
lathe("Knob " + bname, bx, by, H + 0.022, BR, BH, SMOOTH, ivory)
top = H + 0.022 + 1.006 * BH
anchors[bname] = dict(c=(bx, by, top), ex=(bx + BR, by, top), ey=(bx, by + BR, top), ez=(bx, by, top - BR))

# footswitches: washer, hex nut, threaded bushing, the plunger
FSX = {}
for name, (u, v) in G.FS.items():
    fx, fy = G.model_xy(u, v)
    FSX[name] = (fx, fy)
    cyl("Switch washer", (fx, fy, H + 0.010), 0.34, 0.020, nickel, bevel=0.004)
    o = cyl("Switch nut", (fx, fy, H + 0.058), 0.315, 0.076, chrome, bevel=0.013, n=6)
    o.rotation_euler = (0, 0, math.radians(21))
    cyl("Switch bushing", (fx, fy, H + 0.14), 0.235, 0.11, chrome, bevel=0.012)
    cyl("Switch plunger", (fx, fy, H + 0.27), 0.190, 0.20, chrome, bevel=0.040)

# the two lamps: dark domed lenses in chrome bezels (the lit state is drawn by the skin)
LAMP = {}
for name, (u, v) in G.LEDS.items():
    lx, ly = G.model_xy(u, v)
    LAMP[name] = (lx, ly)
    cyl("Lamp bezel", (lx, ly, H + 0.012), (G.LED_R + 1.6) * G.UNIT, 0.024, chrome, bevel=0.007, n=48)
    cyl("Lamp lens", (lx, ly, H + 0.030), G.LED_R * G.UNIT, 0.040, lens, bevel=0.018, n=48)

# jacks: two on the left wall, three on the right
for side, vs in ((-1, G.JACKS_L), (1, G.JACKS_R)):
    for v in vs:
        _, jy = G.model_xy(0, v)
        px = side * G.PED_W / 2
        rot = (0, math.pi / 2, 0)
        cyl("Jack washer", (px + side * 0.008, jy, 0.72), 0.255, 0.016, rubber, rot, bevel=0.004)
        cyl("Jack nut", (px + side * 0.045, jy, 0.72), 0.225, 0.055, nickel, rot, bevel=0.012, n=6)
        cyl("Jack sleeve", (px + side * 0.105, jy, 0.72), 0.160, 0.075, nickel, rot, bevel=0.012)
        cyl("Jack bore", (px + side * 0.144, jy, 0.72), 0.105, 0.004, rubber, rot, bevel=0)


def area(name, loc, power, color, size, height, aim=(0, 0, 1.0)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.shape = "RECTANGLE"
    ob.data.size = size
    ob.data.size_y = height


area("Key softbox", (-7.5, 3.0, 11), 1700, (1.0, 0.95, 0.88), 8, 6)
area("Front fill", (1.5, -10, 7), 520, (1.0, 0.96, 0.92), 9, 3)
area("Right edge", (9.5, 1, 5), 560, (0.80, 0.88, 1.0), 4, 6)
area("Back strip", (0, 10, 6), 520, (1.0, 0.86, 0.70), 10, 1.2)

# camera: in front of and above the pedal, the pedal framed on the left of the screen
TILT = math.radians(17)
DIST = 31.2                           # the pedal at 95 %, wood round it (0.2.1)
target = Vector((0, -0.02, H * 0.60))
bpy.ops.object.camera_add(location=target + Vector((0, -math.sin(TILT) * DIST, math.cos(TILT) * DIST)))
cam = bpy.context.object
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "PERSP"
cam.data.lens = 70
cam.data.shift_x = 0.292
cam.data.shift_y = 0.0
scene.camera = cam
bpy.context.view_layer.update()


def pixel(pos):
    v = world_to_camera_view(scene, cam, Vector(pos))
    return [round(SW * v.x, 2), round(SH * (1 - v.y), 2)]


def face_px(u, v, z=0.0):
    x, y = G.model_xy(u, v)
    return pixel((x, y, H + z))


layout = {"knobs": {k: {n: pixel(p) for n, p in d.items()} for k, d in anchors.items()}}
layout["leds"] = {}
for name, (lx, ly) in LAMP.items():
    layout["leds"][name] = dict(c=pixel((lx, ly, H + 0.05)), ex=pixel((lx + G.LED_R * G.UNIT, ly, H + 0.05)),
                                ey=pixel((lx, ly + G.LED_R * G.UNIT, H + 0.05)))
layout["footswitch"] = {}
for name, (fx, fy) in FSX.items():
    layout["footswitch"][name] = dict(c=pixel((fx, fy, H + 0.23)), top=pixel((fx, fy + 0.34, H + 0.37)), bottom=pixel((fx, fy - 0.35, H)),
                                      left=pixel((fx - 0.38, fy, H + 0.1)), right=pixel((fx + 0.38, fy, H + 0.1)))
layout["digits"] = {name: dict(tl=face_px(u0, v0), tr=face_px(u1, v0), bl=face_px(u0, v1), br=face_px(u1, v1))
                    for name, (u0, v0, u1, v1) in G.DIGITS.items()}
layout["ladder"] = [dict(c=face_px(G.LADDER_LAMP_U, G.ladder_v(i)), ex=face_px(G.LADDER_LAMP_U + G.LADDER_LAMP_R, G.ladder_v(i)))
                    for i in range(len(G.SCALES))]
corners = [pixel((sx * G.PED_W / 2, sy * G.PED_L / 2, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0, H)]
layout["box"] = [min(c[0] for c in corners), min(c[1] for c in corners), max(c[0] for c in corners), max(c[1] for c in corners)]
print("BOX", layout["box"])
if DRY:
    sys.exit(0)
if DESK:
    for ob in scene.objects:
        if ob.type == "MESH" and ob is not catcher:
            ob.hide_render = True
    scene.render.filepath = str(OUT / ("desk_draft.png" if DRAFT else "desk.png"))
    bpy.ops.render.render(write_still=True)
    sys.exit(0)
if not DRAFT:
    (OUT / "anchors.json").write_text(json.dumps(layout, indent=1) + "\n")
scene.render.filepath = str(OUT / ("pedal_draft.png" if DRAFT else "pedal.png"))
bpy.ops.render.render(write_still=True)
