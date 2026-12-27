"""Architectural maquette that rises out of its own floor plan.
usage: python scene.py OUT_DIR START END [--scale 100] [--spp 24] [--only f1,f2] [--blank]
Coordinates come from production/geometry.json so the 3D plan sits exactly on the 2D drawing."""
import bpy, json, math, os, random, sys
from mathutils import Matrix, Vector
A = sys.argv[1:]
opt = lambda k, d: A[A.index(k)+1] if k in A else d
OUT, START, END = A[0], int(A[1]), int(A[2])
G = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../production/geometry.json')))
W, H = G['frame']; S = 100.0
P = lambda x, y: ((x-W/2)/S, (H/2-y)/S)
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------- timing helpers (frame -> value, no fcurves: every frame is a pure function) ----------
clamp = lambda t: max(0.0, min(1.0, t))
prog = lambda f, a, b: clamp((f-a)/(b-a))
smooth = lambda t: t*t*t*(t*(6*t-15)+10)
def settle(t):                      # heavy mass: arrives, compresses 3 %, rests
    if t <= 0: return 0.0
    if t >= 1: return 1.0
    t = t**1.7                       # mass has to be accelerated first
    return 1 - math.exp(-6.2*t)*math.cos(7.0*t)*(1-t)
mix = lambda a, b, t: a+(b-a)*t

# ---------- materials ----------
def mat(name, col, rough=.8, emis=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough
    if emis: b.inputs['Emission Color'].default_value = (*emis, 1); b.inputs['Emission Strength'].default_value = 0
    return m
PAPER = mat('paper', (.60, .655, .64), .95)
nt = PAPER.node_tree; b = nt.nodes['Principled BSDF']
n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 2.2; n.inputs['Detail'].default_value = 9
r = nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = (.565, .62, .605, 1); r.color_ramp.elements[1].color = (.635, .69, .675, 1)
tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
nt.links.new(n.outputs['Fac'], r.inputs['Fac']); nt.links.new(r.outputs['Color'], b.inputs['Base Color'])
INK = mat('ink', (.006, .031, .042), .9)
CONC = mat('concrete', (.80, .79, .755), .75)
CORE = mat('core', (.30, .33, .33), .8)
TREE = mat('tree', (.012, .075, .085), .85)
GLASS = [mat(f'glass{i}', (.035, .075, .09), .22, (1.0, .43, .11)) for i in range(7)]

# ---------- mesh helper ----------
def boxes(name, items, m, parent=None):
    v, f = [], []
    for q, (x0, y0, z0, x1, y1, z1) in enumerate(items):
        e_ = (q % 9)*.0007 if len(items) > 1 else 0      # overlapping boxes must never share a plane (renders black)
        x0 += e_; y0 += e_; x1 -= e_; y1 -= e_; z1 -= e_
        i = len(v); v += [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        f += [(i,i+3,i+2,i+1),(i+4,i+5,i+6,i+7),(i,i+1,i+5,i+4),(i+1,i+2,i+6,i+5),(i+2,i+3,i+7,i+6),(i+3,i,i+4,i+7)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update(); me.materials.append(m)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if parent: o.parent = parent
    return o
def rect(x0, y0, x1, y1, z0, z1, g=0):          # px rect -> world box, grown by g units
    a, b_ = P(x0, y1), P(x1, y0)
    return (a[0]-g, a[1]-g, z0, b_[0]+g, b_[1]+g, z1)

# ---------- paper + inked plan ----------
ground = boxes('paper', [(-900, -900, -.2, 900, 900, 0)], PAPER)
lines = []
if '--blank' not in A:
    hw, hi = G['wallOuter']/2, G['wallInner']/2
    o = G['outline']
    for (a, c, w) in [(o[i], o[(i+1) % len(o)], hw) for i in range(len(o))] + [(*G['spine'], hw)] + [(*s, hi) for s in G['partitions']]:
        x0, x1 = sorted((a[0], c[0])); y0, y1 = sorted((a[1], c[1]))
        cap = w if w == hw else 0
        gx, gy = (cap, w) if y0 == y1 else (w, cap)
        lines.append(rect(x0-gx, y0-gy, x1+gx, y1+gy, 0, .012))
    boxes('ink', lines, INK)
    # the same strokes again, as cut-away walls: the drawing itself stands up before any slab covers it
    walls = bpy.data.objects.new('walls', None); sc.collection.objects.link(walls)
    boxes('wallset', [(a, b_, 0, c, d, .96) for (a, b_, _, c, d, _) in lines], CONC, walls)

# ---------- building: 4 full floors + 2 on the west block ----------
FH = 1.1
FULL = [(230, 620, 640, 1300), (640, 760, 850, 1300)]
WEST = [(230, 620, 640, 1010)]
def edges(k):                                   # facade runs: (p, q, outward normal) in px
    if k < 4: pts = G['outline']
    else: pts = [[230,1010],[230,620],[640,620],[640,1010]]
    return [(pts[i], pts[(i+1) % len(pts)]) for i in range(len(pts))]
floors = []
for k in range(6):
    e = bpy.data.objects.new(f'floor{k}', None); sc.collection.objects.link(e)
    vol = FULL if k < 4 else WEST
    boxes(f'core{k}', [rect(*r_, .0, 1.0, -.20) for r_ in vol] + ([rect(560, 760, 720, 1300, 0, 1.0, -.20)] if k < 4 else []), CORE, e)
    boxes(f'slab{k}', [rect(*r_, .98, 1.10, .10) for r_ in vol], CONC, e)
    fins, panes = [], [[] for _ in GLASS]
    for (a, c) in edges(k):
        L = math.dist(a, c); n_ = max(2, round(L/58)); horiz = a[1] == c[1]
        for i in range(n_+1):
            t = i/n_; x, y = P(a[0]+(c[0]-a[0])*t, a[1]+(c[1]-a[1])*t)
            d, w = .13, .045
            fins.append((x-(w if horiz else d), y-(d if horiz else w), 0, x+(w if horiz else d), y+(d if horiz else w), 1.0))
            if i < n_:
                x2, y2 = P(a[0]+(c[0]-a[0])*(i+1)/n_, a[1]+(c[1]-a[1])*(i+1)/n_)
                lo, hi_ = (min(x, x2), min(y, y2)), (max(x, x2), max(y, y2))
                g = .035; bx = (lo[0]-(0 if horiz else g), lo[1]-(g if horiz else 0), .0, hi_[0]+(0 if horiz else g), hi_[1]+(g if horiz else 0), .98)
                panes[random.choice([0, 1, 2, 3, 4, 5, 6, 6, 6, 6, 6])].append(bx)
    boxes(f'fins{k}', fins, CONC, e)
    for i, p_ in enumerate(panes):
        if p_: boxes(f'pane{k}_{i}', p_, GLASS[i], e)
    # the inked plan rides up on every slab, then sinks into the roof once the mass is read
    on = [(a, b_, 0, c, d, .012) for (a, b_, _, c, d, _) in lines if k < 4 or (b_ >= P(0, 1025)[1] and c <= P(655, 0)[0])]
    if on:
        q_ = boxes(f'drawn{k}', on, INK, e); q_.location.z = 1.098; e['drawn'] = q_.name
    if k in (3, 5):                             # parapets give the roofs an edge that catches light
        par = []
        for (a, c) in edges(k):
            x0, x1 = sorted((a[0], c[0])); y0, y1 = sorted((a[1], c[1])); par.append(rect(x0-9, y0-9, x1+9, y1+9, 1.10, 1.30))
        boxes(f'parapet{k}', par, CONC, e)
    if k == 5: boxes('plant', [rect(330, 720, 470, 860, 1.10, 1.55)], CONC, e)
    floors.append(e)
def f_start(k): return 138 + k*8

# ---------- trees: discs on the plan that swell into maquette trees ----------
trees = []
for i, (x, y, rad) in enumerate([] if '--blank' in A else G['trees']):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=rad/S); s_ = bpy.context.object
    bpy.ops.object.shade_smooth(); s_.data.materials.append(TREE)
    bpy.ops.mesh.primitive_cylinder_add(radius=.035, depth=1); c_ = bpy.context.object; c_.data.materials.append(TREE)
    trees.append((s_, c_, *P(x, y), rad/S, 130+i*5))

# ---------- camera, light ----------
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.sensor_fit = 'HORIZONTAL'; cam.data.sensor_width = 36; cam.data.lens = 60; cam.data.clip_end = 3000
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.data.angle = math.radians(1.6)
rim = bpy.data.objects.new('rim', bpy.data.lights.new('rim', 'SUN')); sc.collection.objects.link(rim); rim.data.angle = math.radians(12); rim.data.color = (.45, .65, 1)
world = bpy.data.worlds.new('w'); sc.world = world; world.use_nodes = True; bg = world.node_tree.nodes['Background']
def aim(o, az, el): o.rotation_euler = Vector((-math.sin(az)*math.cos(el), math.cos(az)*math.cos(el), -math.sin(el))).to_track_quat('-Z', 'Y').to_euler()

def pose(f):
    t = smooth(prog(f, 107, 202)); drift = prog(f, 150, G['frames'])
    el = math.radians(mix(90, 31, t)); az = math.radians(mix(0, 33, t) + 5*smooth(drift)*t)
    D = mix(18.0, 25.5, t); tgt = Vector((mix(0, .2, t), 0, mix(0, 4.7, t)))
    back = Vector((math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el)))
    right = Vector((math.cos(az), math.sin(az), 0)); up = back.cross(right)
    cam.matrix_world = Matrix.Translation(tgt+back*D) @ Matrix((right, up, back)).transposed().to_4x4()
    if '--blank' not in A:
        walls.scale = (1, 1, max(settle(prog(f, 111, 141))*(1-smooth(prog(f, 156, 178))), .0005)); walls.location.z = .0045
        for ch in walls.children: ch.hide_render = f <= 111 or f >= 178
    for k, e in enumerate(floors):
        g = settle(prog(f, f_start(k), f_start(k)+30)); z = sum(FH*settle(prog(f, f_start(j), f_start(j)+30)) for j in range(k))
        e.scale = (1, 1, max(g, .0005)); e.location = (0, 0, z+.0045)
        for ch in e.children: ch.hide_render = f <= f_start(k)
        if 'drawn' in e: q_ = bpy.data.objects[e['drawn']]; q_.location.z = 1.098-.03*smooth(prog(f, 186, 204)); q_.hide_render |= f > 204
    for (s_, c_, x, y, rad, f0) in trees:
        g = settle(prog(f, f0, f0+26)); h = rad*1.9*g
        s_.location = (x, y, .004+h); s_.scale = (1, 1, max(g, .004)); c_.location = (x, y, h/2); c_.scale = (1, 1, max(h, .001))
    dusk = smooth(prog(f, 192, 240)); low = smooth(prog(f, 120, 236))
    aim(sun, math.radians(mix(-38, -84, low)), math.radians(mix(50, 13, low)))
    sun.data.energy = mix(3.1, 0.0, dusk); sun.data.color = (1, mix(.95, .62, low), mix(.88, .34, low))
    aim(rim, math.radians(150), math.radians(34)); rim.data.energy = .30*dusk
    c = [mix(a_, b_, dusk) for a_, b_ in zip((.80, .90, 1.0), (.10, .27, .42))]
    bg.inputs[0].default_value = (*c, 1); bg.inputs[1].default_value = mix(.62, .17, dusk)
    for i, m in enumerate(GLASS):
        on = 0 if i == 6 else smooth(prog(f, 206+i*6, 216+i*6))
        m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = on*[1.25, .7, 1.5, .95, .5, 1.1, 0][i]

# ---------- render ----------
import addon_utils; addon_utils.enable('cycles')
sc.render.engine = 'CYCLES'; cy = sc.cycles
cy.device = 'CPU'; cy.samples = int(opt('--spp', 24)); cy.use_adaptive_sampling = True; cy.adaptive_threshold = .04
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_quality = opt('--dq', 'BALANCED'); cy.denoising_prefilter = 'FAST'; cy.max_bounces = 5; cy.diffuse_bounces = 3; cy.glossy_bounces = 2; cy.sample_clamp_indirect = 4
sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y = W, H; sc.render.resolution_percentage = int(opt('--scale', 100))
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .35
sc.render.image_settings.file_format = 'JPEG' if '--jpg' in A else 'PNG'; sc.render.image_settings.quality = 95
if '--blend' in A: pose(230); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opt('--blend', 'x.blend'))); sys.exit()
fr = [int(x) for x in opt('--only', '').split(',') if x] or range(START, END+1)
os.makedirs(OUT, exist_ok=True)
for f in fr:
    p = os.path.join(OUT, f'{f:04d}'); ext = '.jpg' if '--jpg' in A else '.png'
    if os.path.exists(p+ext) and '--force' not in A: continue      # resumable
    pose(f); sc.render.filepath = p+ext; bpy.ops.render.render(write_still=True)
