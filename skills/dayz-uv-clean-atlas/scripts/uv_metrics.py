"""Shared UV scorer + renderer for the LFQuad carroceria unwrap competition.
Both attempts import this so islands / overlap / stretch and the layout+uvgrid
renders are measured identically. Call score_and_render(obj, out_dir, tag).
Headless-safe: manual layout rasterizer (export_layout needs a GPU), EEVEE uvgrid.
"""
import bpy, bmesh, math, os, random, mathutils
random.seed(42)


def count_uv_islands(obj):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(obj.data)
    uv = bm.loops.layers.uv.active
    if uv is None:
        bpy.ops.object.mode_set(mode='OBJECT')
        raise ValueError("No active UV layer")
    bm.faces.ensure_lookup_table(); bm.edges.ensure_lookup_table()
    parent = list(range(len(bm.faces)))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    EPS = 1e-5
    def uv_pair(f, v1, v2):
        a1 = a2 = None
        for lo in f.loops:
            if lo.vert == v1:
                if a1 is None:
                    a1 = lo[uv].uv
            if lo.vert == v2:
                if a2 is None:
                    a2 = lo[uv].uv
            if a1 is not None and a2 is not None:
                break
        return a1, a2
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        f1, f2 = e.link_faces; v1, v2 = e.verts
        a1, a2 = uv_pair(f1, v1, v2)
        b1, b2 = uv_pair(f2, v1, v2)
        if None in (a1, a2, b1, b2):
            continue
        if (a1 - b1).length < EPS and (a2 - b2).length < EPS:
            r1, r2 = find(f1.index), find(f2.index)
            if r1 != r2:
                parent[r1] = r2
    n = len(set(find(i) for i in range(len(bm.faces))))
    bpy.ops.object.mode_set(mode='OBJECT')
    return n


def _uv_tris(obj, need_3d=True):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(obj.data)
    uv = bm.loops.layers.uv.active
    if uv is None:
        bpy.ops.object.mode_set(mode='OBJECT')
        raise ValueError("No active UV layer")
    tris3d = []; trisuv = []
    for f in bm.faces:
        loops = f.loops[:]
        p3 = [l.vert.co.copy() for l in loops] if need_3d else None
        p2 = [l[uv].uv.copy() for l in loops]
        for i in range(1, len(loops) - 1):
            if need_3d:
                tris3d.append((p3[0], p3[i], p3[i + 1]))
            trisuv.append((p2[0], p2[i], p2[i + 1]))
    bpy.ops.object.mode_set(mode='OBJECT')
    return tris3d, trisuv


def mc_overlap(obj, spf=4):
    _, tris = _uv_tris(obj, need_3d=False)
    def area(a, b, c):
        return abs((b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1]))*0.5
    valid = [t for t in tris if area(*t) > 1e-12]
    valid = [(tuple(a), tuple(b), tuple(c)) for a, b, c in valid]
    N = 128
    from collections import defaultdict
    grid = defaultdict(list)
    for idx, (a, b, c) in enumerate(valid):
        gx0 = int(min(a[0], b[0], c[0])*(N-1)); gx1 = int(max(a[0], b[0], c[0])*(N-1))
        gy0 = int(min(a[1], b[1], c[1])*(N-1)); gy1 = int(max(a[1], b[1], c[1])*(N-1))
        for gx in range(max(0, gx0), min(N, gx1+1)):
            for gy in range(max(0, gy0), min(N, gy1+1)):
                grid[(gx, gy)].append(idx)
    def in_tri(p0, p1, a, b, c):
        d = (b[1]-a[1])*(c[0]-a[0]) - (b[0]-a[0])*(c[1]-a[1])
        if d == 0:
            return False
        w0 = (b[1]-a[1])*(p0-a[0]) - (b[0]-a[0])*(p1-a[1])
        w1 = (c[1]-b[1])*(p0-b[0]) - (c[0]-b[0])*(p1-b[1])
        w2 = (a[1]-c[1])*(p0-c[0]) - (a[0]-c[0])*(p1-c[1])
        return (w0 >= 0 and w1 >= 0 and w2 >= 0) if d > 0 else (w0 <= 0 and w1 <= 0 and w2 <= 0)
    total = over = 0
    last = N - 1
    grid_get = grid.get
    for idx, (a, b, c) in enumerate(valid):
        a0 = a[0]; a1 = a[1]
        abx = b[0] - a0
        aby = b[1] - a1
        acx = c[0] - a0
        acy = c[1] - a1
        for _ in range(spf):
            r1, r2 = random.random(), random.random()
            if r1 + r2 > 1:
                r1, r2 = 1-r1, 1-r2
            p0 = a0 + r1*abx + r2*acx
            p1 = a1 + r1*aby + r2*acy
            total += 1
            gx = min(last, max(0, int(p0*last))); gy = min(last, max(0, int(p1*last)))
            for j in grid_get((gx, gy), ()):
                if j != idx and in_tri(p0, p1, *valid[j]):
                    over += 1
                    break
    return (100.0*over/total) if total else 0.0


def stretch_stats(obj):
    """Per-face texel-density = uvArea/area3d, normalized to the median. p05/p95
    spread vs 1.0 = density uniformity (1.0 = perfectly uniform texel density)."""
    tris3d, trisuv = _uv_tris(obj)
    def a3(a, b, c):
        return ((b-a).cross(c-a)).length*0.5
    def a2(a, b, c):
        return abs((b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1]))*0.5
    ratios = []
    for (A, B, C), (a, b, c) in zip(tris3d, trisuv):
        ar = a3(A, B, C)
        if ar > 1e-12:
            ratios.append(a2(a, b, c)/ar)
    ratios.sort()
    if not ratios:
        return (0, 0, 0)
    def pct(p):
        k = (len(ratios)-1)*p
        lo = int(k); hi = min(lo+1, len(ratios)-1)
        return ratios[lo] + (ratios[hi]-ratios[lo])*(k-lo)
    med = pct(0.5) or 1e-9
    return (pct(0.05)/med, 1.0, pct(0.95)/med)


def draw_layout(obj, path, size=1400):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(obj.data)
    uv = bm.loops.layers.uv.active
    if uv is None:
        bpy.ops.object.mode_set(mode='OBJECT')
        raise ValueError("No active UV layer")
    segs = []
    for f in bm.faces:
        loops = f.loops[:]; n = len(loops)
        for i in range(n):
            a = loops[i][uv].uv; b = loops[(i+1) % n][uv].uv
            segs.append((a.x, a.y, b.x, b.y))
    bpy.ops.object.mode_set(mode='OBJECT')
    buf = bytearray([255]) * (size*size*4)
    def line(x0, y0, x1, y1):
        x0=int(x0*(size-1)); y0=int(y0*(size-1)); x1=int(x1*(size-1)); y1=int(y1*(size-1))
        b = buf; s = size
        dx=abs(x1-x0); dy=-abs(y1-y0); sx=1 if x0<x1 else -1; sy=1 if y0<y1 else -1; err=dx+dy
        while True:
            if 0 <= x0 < s and 0 <= y0 < s:
                o = (y0*s+x0)*4; b[o]=0; b[o+1]=0; b[o+2]=0
            if x0==x1 and y0==y1:
                break
            e2=2*err
            if e2>=dy:
                err+=dy; x0+=sx
            if e2<=dx:
                err+=dx; y0+=sy
    for (ax, ay, bx, by) in segs:
        line(ax, ay, bx, by)
    img = bpy.data.images.new("Lay", size, size, alpha=True)
    try:
        lut = [v/255.0 for v in range(256)]
        set_pixels = None
        image_type = getattr(getattr(bpy, "types", None), "Image", None)
        if isinstance(image_type, type) and type(img) is image_type:
            set_pixels = getattr(img.pixels, "foreach_set", None)
        use_packed = callable(set_pixels)
        if use_packed:
            from array import array
            use_packed = array('f').itemsize == 4
        if use_packed:
            fb = array('f', lut).tobytes()
            raw = bytearray(len(buf) * 4)
            for j in range(4):
                raw[j::4] = buf.translate(fb[j::4])
            vals = array('f')
            vals.frombytes(raw)
            set_pixels(vals)
        else:
            img.pixels = [lut[c] for c in buf]
        img.filepath_raw = path; img.file_format = 'PNG'; img.save()
    except BaseException:
        # Rollback is best effort; a second failure must not mask the original.
        try:
            bpy.data.images.remove(img)
        except BaseException:
            pass
        raise
    bpy.data.images.remove(img)


def render_uvgrid(obj, path):
    for o in list(bpy.data.objects):
        if o.type in ('CAMERA', 'LIGHT'):
            bpy.data.objects.remove(o, do_unlink=True)
    img = bpy.data.images.new("UVGrid", 2048, 2048); img.generated_type = 'UV_GRID'
    mat = bpy.data.materials.new("UVGridMat"); mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Color']); nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    obj.data.materials.clear(); obj.data.materials.append(mat)
    dist = max(obj.dimensions)*1.6
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); bpy.context.collection.objects.link(cam)
    cam.location = (obj.location.x+dist, obj.location.y-dist, obj.location.z+dist*0.55)
    bpy.context.scene.camera = cam
    cam.rotation_euler = (mathutils.Vector(obj.location)-cam.location).to_track_quat('-Z', 'Y').to_euler()
    light = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", type='SUN')); light.data.energy = 3.0
    bpy.context.collection.objects.link(light); light.rotation_euler = (0.6, 0.2, 0.6)
    sc = bpy.context.scene; sc.render.resolution_x = 1200; sc.render.resolution_y = 1200
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
    sc.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engines else 'BLENDER_EEVEE'
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)


def score_and_render(obj, out_dir, tag):
    os.makedirs(out_dir, exist_ok=True)
    islands = count_uv_islands(obj)
    overlap = mc_overlap(obj)
    p05, p50, p95 = stretch_stats(obj)
    draw_layout(obj, os.path.join(out_dir, f"{tag}_uvlayout.png"))
    render_uvgrid(obj, os.path.join(out_dir, f"{tag}_uvgrid.png"))
    print(f"METRICS[{tag}] islands={islands} overlap={overlap:.2f}% density_p05/p50/p95={p05:.2f}/{p50:.2f}/{p95:.2f}")
    return dict(islands=islands, overlap=overlap, dens=(p05, p95))
