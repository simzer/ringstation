"""
Export the Blender ring station scene for the three.js walkthrough (walk/index.html).

Run (from this folder):
    blender -b ../blender/ring_station.blend --factory-startup -P export_walk.py

Reads only the saved .blend (build it with ../blender/build_station.py first). Writes ./data/:
    manifest.json          sectors, materials, quantisation, camera + sun
    sec_NN.bin.gz          static geometry of ring sector NN (10 deg), one block per material
    props.bin.gz           people meshes (instanced) + their instance matrices and colours

Coordinates stay in Blender world space (Z up at the camera, ring axis parallel to X through (0, 0, R)).
Static geometry: each triangle goes to the sector of its centroid. Positions are int16, quantised per block
(centre + uniform scale), so a 450 m sector keeps ~7 mm precision. Colours are uint8 with a 1/2.2 curve.
"""
import bpy, numpy as np, json, os, gzip, math

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'data')
os.makedirs(OUT, exist_ok=True)

R = 2500.0
NSEC = 36
UVMATS = {'wall_far', 'railing', 'screen', 'curtain', 'paving', 'vault_glass', 'gaterib', 'spoke', 'metal'}
COLMATS = {'wall', 'wall_far', 'metal', 'awning', 'neon', 'poitrail', 'screen', 'curtain'}


def mesh_arrays(ob):
    """per-loop positions (world or local), uvs, colours, triangle loop indices + material per triangle"""
    me = ob.data
    me.calc_loop_triangles()
    nl = len(me.loops)
    vi = np.empty(nl, np.int32)
    me.loops.foreach_get('vertex_index', vi)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    P = co.reshape(-1, 3)[vi]
    uv = np.zeros(nl * 2, np.float32)
    if me.uv_layers:
        me.uv_layers[0].data.foreach_get('uv', uv)
    col = np.ones(nl * 4, np.float32)
    ca = me.color_attributes.get('col')
    if ca is not None and ca.domain == 'CORNER':
        ca.data.foreach_get('color', col)
    nt = len(me.loop_triangles)
    tl = np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get('loops', tl)
    tm = np.empty(nt, np.int32)
    me.loop_triangles.foreach_get('material_index', tm)
    return P, uv.reshape(-1, 2), col.reshape(-1, 4)[:, :3], tl.reshape(-1, 3), tm


def enc_col(c):
    return np.round(np.clip(c, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)


class Blob:
    def __init__(s):
        s.parts, s.n = [], 0

    def add(s, arr):
        b = np.ascontiguousarray(arr).tobytes()
        off = s.n
        s.parts.append(b)
        s.n += len(b)
        pad = (-s.n) % 4
        if pad:
            s.parts.append(b'\0' * pad)
            s.n += pad
        return [off, len(b)]

    def write(s, path):
        with gzip.open(path, 'wb', compresslevel=6) as f:
            for p in s.parts:
                f.write(p)


def quant(Pw):
    lo, hi = Pw.min(0), Pw.max(0)
    c = (lo + hi) / 2
    s = max(float((hi - lo).max()) / 65530.0, 1e-6)
    q = np.round((Pw - c) / s).astype(np.int16)
    return q, c.tolist(), s


# ---------------------------------------------------------------- static geometry, by sector and material
blobs = [Blob() for _ in range(NSEC)]
blocks = [[] for _ in range(NSEC)]
stats = {}
for ob in bpy.data.objects:
    if ob.type != 'MESH' or 'props' in [c.name for c in ob.users_collection]:
        continue
    P, UV, COL, TL, TM = mesh_arrays(ob)
    M = np.array(ob.matrix_world, np.float64)
    Pw = (P @ M[:3, :3].T + M[:3, 3]).astype(np.float64)
    cen = Pw[TL].mean(1)
    th = np.arctan2(cen[:, 1], R - cen[:, 2])
    sec = (np.floor((th + math.pi) / (2 * math.pi) * NSEC).astype(int)) % NSEC
    for mi, mat in enumerate(ob.data.materials):
        name = mat.name
        for k in range(NSEC):
            sel = (sec == k) & (TM == mi)
            if not sel.any():
                continue
            T = TL[sel]
            uniq, inv = np.unique(T, return_inverse=True)
            q, c, s = quant(Pw[uniq])
            idx = inv.reshape(-1).astype(np.uint16 if len(uniq) < 65536 else np.uint32)
            b = blobs[k]
            blk = {'mat': name, 'c': c, 's': s, 'nv': int(len(uniq)), 'ni': int(idx.size),
                   'i32': idx.dtype == np.uint32, 'pos': b.add(q), 'idx': b.add(idx)}
            if name in UVMATS:
                blk['uv'] = b.add(UV[uniq].astype(np.float32))
            if name in COLMATS:
                cc = np.zeros((len(uniq), 4), np.uint8)
                cc[:, :3] = enc_col(COL[uniq])
                blk['col'] = b.add(cc)
            lo = Pw[uniq].min(0)
            hi = Pw[uniq].max(0)
            blk['r'] = float(np.linalg.norm(hi - lo) / 2)
            blocks[k].append(blk)
            stats[name] = stats.get(name, 0) + len(T)

sectors = []
for k in range(NSEC):
    fn = 'sec_%02d.bin.gz' % k
    blobs[k].write(os.path.join(OUT, fn))
    th = (k + 0.5) / NSEC * 2 * math.pi - math.pi
    sectors.append({'file': fn, 'th': th, 'blocks': blocks[k]})
print('triangles per material:', stats, 'total', sum(stats.values()))

# ---------------------------------------------------------------- props: instanced people
pb = Blob()
props = {}
for ob in bpy.data.objects:
    if ob.type != 'MESH' or 'props' not in [c.name for c in ob.users_collection]:
        continue
    me = ob.data
    if me.name not in props:
        P, UV, COL, TL, TM = mesh_arrays(ob)
        order = np.argsort(TM, kind='stable')
        TL, TM = TL[order], TM[order]
        groups = []
        for mi, mat in enumerate(me.materials):
            n = int((TM == mi).sum())
            if n:
                groups.append({'mat': mat.name, 'start': int(np.searchsorted(TM, mi)) * 3, 'count': n * 3})
        props[me.name] = {'pos': pb.add(P.astype(np.float32)), 'nv': len(P),
                          'idx': pb.add(TL.reshape(-1).astype(np.uint32)), 'ni': int(TL.size),
                          'groups': groups, 'M': [], 'C': []}
    p = props[me.name]
    p['M'].append([v for col in np.array(ob.matrix_world).T for v in col])   # column-major for three.js
    p['C'].append(list(ob.color[:3]))
for p in props.values():
    p['n'] = len(p['M'])
    p['mat16'] = pb.add(np.array(p.pop('M'), np.float32))
    p['col'] = pb.add(np.array(p.pop('C'), np.float32))
pb.write(os.path.join(OUT, 'props.bin.gz'))
print('props:', {k: v['n'] for k, v in props.items()})

# ---------------------------------------------------------------- camera + sun
cam = bpy.data.objects.get('cam')
sun = bpy.data.objects.get('sun')
view = {}
if cam:
    mw = cam.matrix_world
    view['cam_pos'] = list(mw.translation)
    view['cam_dir'] = list((mw.to_3x3() @ __import__('mathutils').Vector((0, 0, -1))).normalized())
    view['fov_h'] = math.degrees(cam.data.angle)
if sun:
    d = sun.matrix_world.to_3x3() @ __import__('mathutils').Vector((0, 0, 1))   # towards the sun
    view['sun_dir'] = list(d.normalized())
    view['sun_col'] = list(sun.data.color)
    view['sun_energy'] = sun.data.energy

with open(os.path.join(OUT, 'manifest.json'), 'w') as f:
    json.dump({'R': R, 'nsec': NSEC, 'sectors': sectors, 'props': props, 'view': view}, f)
tot = sum(os.path.getsize(os.path.join(OUT, x)) for x in os.listdir(OUT))
print('wrote %s: %.1f MB' % (OUT, tot / 1e6))
