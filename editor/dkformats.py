"""Dekaron / 2Moons (A6, 2007 client) binary model formats.  Pure Python (no bpy), usable from tools too.

All layouts below were verified by parsing every file in the client's data/ folder to its exact end
(see tests/test_formats.py).  Coordinates are Direct3D: left-handed, Y up.  Floats little-endian.

.mesh   magic 0x20031117 (8775 files) / 0x20060303 (309) / 0x20030820 (6, effect meshes, not supported)
  header  u32 magic, u32 x3, then 4 x (u32 offset, u32 size) sections, char[64] export path
          section 0 = collision meshes, 1 = ?, 2 = ?, 3 = render meshes  (size 4 = empty, just a 0 count)
  section 3: u32 mesh_count, per mesh:
      f32[6] aabb (min xyz, max xyz)
      u32 subset_count, per subset: u32 material, u32 ?, u32 min_index, u32 vertex_span, u32 index_count,
                                    u16[index_count] TRIANGLE STRIP (degenerate tris join strips)
          ("material" is NOT the material: it is the most bone influences of the subset's vertices,
           0 unweighted / 1 rigid / 2 blended, in every stock monster and item mesh bar 34 triangles of
           jabber_stand; ? = 1, 0 in jabber_stand)
      u32 vertex_count, vertices:
          2003: 56 bytes  pos3 nrm3 uv0(2) uv1(2) bone_idx(2 floats) weight(2)
          2006: 72 bytes  pos3 nrm3 tangent3 sign1 uv0(2) uv1(2) bone_idx(2 floats) weight(2)
      u32 bone_count, bone names (u32 len + bytes)   -> bone_idx indexes this list
      u32 material: index into the mesh's .tpack (SubMesh.tail)
    (0x20060303 files: the section-3 size field is unreliable; parse to end of file instead)
  section 0 (collision): u32 count, per mesh: u32 name_len, name, f32[6] aabb, u32 nv, nv x (pos3 + 28 bytes),
                         u32 index_count, u16 triangle LIST, u32 bone_count, bone names

.skel   magic 0x20040729 (3200 files) / 0x20040303 (123, single name per bone)
  header  u32 magic, u32 root_count, u32 bone_count, u32 data_offset (0x60), u32 data_size, char[..] path
  data    root_count x Bone (recursive):
            str name, [str name2 (0729 only)], f32 pos[3], f32 quat[4] (x y z w), f32 matrix[16],
            u32 child_count, child_count x Bone
          pos/quat are LOCAL to the parent; world = parent_world @ T(pos) @ R(quat)  (column vectors).
          The mesh vertices are in this rest pose (bind pose = skeleton rest).

.anim   magic 0x20031113 (8176 files)
  header  u32 magic, u32 track_count, u32 data_offset (0x68), u32 data_size, u32 extra_offset, u32 extra_size
  data    u32 track_count, per track: str bone_name,
            u32 flags, u32 n, n x (f32 time, f32 pos[3])           local translation keys
            u32 flags, u32 n, n x (f32 time, f32 quat[4])          local rotation keys (x y z w)
            u32 flags, u32 n, n x (f32 time, f32 matrix[16])       scale / shear keys (usually identity)
          times are seconds.
"""
import struct

MESH_2003 = 0x20031117
MESH_2006 = 0x20060303
SKEL_2004 = 0x20040729
SKEL_OLD = 0x20040303
ANIM_2003 = 0x20031113


class FormatError(ValueError):
    pass


def _str(d, o, enc="cp949"):
    n = struct.unpack_from("<I", d, o)[0]
    if n > 4096:
        raise FormatError("bad string length %d at %#x" % (n, o))
    return d[o + 4:o + 4 + n].split(b"\0")[0].decode(enc, "replace"), o + 4 + n


def strip_to_triangles(idx):
    """D3D triangle strip -> list of (a, b, c) with consistent winding; degenerate triangles dropped."""
    tris = []
    for i in range(len(idx) - 2):
        a, b, c = idx[i], idx[i + 1], idx[i + 2]
        if a == b or b == c or a == c:
            continue
        tris.append((a, b, c) if i % 2 == 0 else (b, a, c))
    return tris


class SubMesh:
    __slots__ = ("aabb", "subsets", "positions", "normals", "uv0", "uv1", "bone_idx", "weights", "bones",
                 "triangles", "tangents", "tail")

    def __init__(self):
        self.subsets, self.triangles = [], []


def _read_render_meshes(d, off, stride):
    n = struct.unpack_from("<I", d, off)[0]
    off += 4
    if n > 4096:
        raise FormatError("bad mesh count %d" % n)
    out = []
    for _ in range(n):
        m = SubMesh()
        m.aabb = struct.unpack_from("<6f", d, off)
        off += 24
        ns = struct.unpack_from("<I", d, off)[0]
        off += 4
        for _ in range(ns):
            mat, unk, vmin, vspan, ni = struct.unpack_from("<5I", d, off)
            off += 20
            idx = struct.unpack_from("<%dH" % ni, d, off)
            off += 2 * ni
            m.subsets.append(dict(material=mat, unknown=unk, min_index=vmin, span=vspan, indices=idx))
            m.triangles.extend((mat,) + t for t in strip_to_triangles(idx))
        nv = struct.unpack_from("<I", d, off)[0]
        off += 4
        nf = stride // 4
        f = struct.unpack_from("<%df" % (nv * nf), d, off)
        off += nv * stride
        rows = [f[i * nf:(i + 1) * nf] for i in range(nv)]
        m.positions = [r[0:3] for r in rows]
        m.normals = [r[3:6] for r in rows]
        if stride == 72:
            m.tangents = [r[6:10] for r in rows]
            b = 10
        else:
            m.tangents = None
            b = 6
        m.uv0 = [r[b:b + 2] for r in rows]
        m.uv1 = [r[b + 2:b + 4] for r in rows]
        m.bone_idx = [(int(round(r[b + 4])), int(round(r[b + 5]))) for r in rows]
        m.weights = [r[b + 6:b + 8] for r in rows]
        nb = struct.unpack_from("<I", d, off)[0]
        off += 4
        if nb > 1024:
            raise FormatError("bad bone count %d" % nb)
        m.bones = []
        for _ in range(nb):
            s, off = _str(d, off)
            m.bones.append(s)
        m.tail = struct.unpack_from("<I", d, off)[0]     # material: index into the mesh's .tpack (0, 1, ...)
        off += 4
        out.append(m)
    return out, off


def _read_collision(d, off):
    n = struct.unpack_from("<I", d, off)[0]
    off += 4
    out = []
    for _ in range(n):
        name, off = _str(d, off)
        off += 24
        nv = struct.unpack_from("<I", d, off)[0]
        off += 4
        pos = []
        for i in range(nv):
            pos.append(struct.unpack_from("<3f", d, off))
            off += 40
        ni = struct.unpack_from("<I", d, off)[0]
        off += 4
        idx = struct.unpack_from("<%dH" % ni, d, off)
        off += 2 * ni
        nb = struct.unpack_from("<I", d, off)[0]
        off += 4
        for _ in range(nb):
            _, off = _str(d, off)
        tris = [tuple(idx[i:i + 3]) for i in range(0, ni - 2, 3)]
        out.append(dict(name=name, positions=pos, triangles=tris))
    return out, off


class MeshFile:
    def __init__(self, data):
        d = data
        if len(d) < 0x70:
            raise FormatError("file too small")
        h = struct.unpack_from("<12I", d, 0)
        self.magic = h[0]
        if self.magic not in (MESH_2003, MESH_2006):
            raise FormatError("unsupported mesh magic %#x" % self.magic)
        self.sections = [(h[4 + 2 * i], h[5 + 2 * i]) for i in range(4)]
        self.export_path = d[0x30:0x70].split(b"\0")[0].decode("cp949", "replace")
        stride = 72 if self.magic == MESH_2006 else 56
        a, s = self.sections[3]
        self.meshes, end = _read_render_meshes(d, a, stride) if s >= 4 else ([], a)
        self.collision = []
        a0, s0 = self.sections[0]
        if s0 > 4:
            try:
                self.collision, _ = _read_collision(d, a0)
            except (struct.error, FormatError):
                self.collision = []
        self.parsed_to = end

    @classmethod
    def load(cls, path):
        with open(path, "rb") as fh:
            return cls(fh.read())


class Bone:
    __slots__ = ("name", "name2", "parent", "pos", "quat", "matrix", "children")

    def __init__(self):
        self.children = []


class SkelFile:
    def __init__(self, d):
        h = struct.unpack_from("<5I", d, 0)
        self.magic = h[0]
        if self.magic not in (SKEL_2004, SKEL_OLD):
            raise FormatError("unsupported skel magic %#x" % self.magic)
        two_names = self.magic == SKEL_2004
        self.bones = []           # depth-first order: parents always before children

        def rec(o, parent):
            b = Bone()
            b.name, o = _str(d, o)
            b.name2, o = _str(d, o) if two_names else (b.name, o)
            f = struct.unpack_from("<23f", d, o)
            o += 92
            b.pos, b.quat, b.matrix = f[0:3], f[3:7], f[7:23]
            b.parent = parent
            self.bones.append(b)
            nc = struct.unpack_from("<I", d, o)[0]
            o += 4
            if nc > 1024:
                raise FormatError("bad child count")
            for _ in range(nc):
                c, o = rec(o, b.name)
                b.children.append(c.name)
            return b, o

        o = h[3]
        for _ in range(h[1]):
            _, o = rec(o, None)
        if len(self.bones) != h[2]:
            raise FormatError("bone count %d != header %d" % (len(self.bones), h[2]))
        self.parsed_to = o

    @classmethod
    def load(cls, path):
        with open(path, "rb") as fh:
            return cls(fh.read())


class Track:
    __slots__ = ("name", "pos_keys", "rot_keys", "mat_keys")


class AnimFile:
    def __init__(self, d):
        h = struct.unpack_from("<6I", d, 0)
        if h[0] != ANIM_2003:
            raise FormatError("unsupported anim magic %#x" % h[0])
        o = h[2]
        n = struct.unpack_from("<I", d, o)[0]
        o += 4
        self.tracks = []
        for _ in range(n):
            t = Track()
            t.name, o = _str(d, o)
            lists = []
            for nf in (4, 5, 17):
                _flags, k = struct.unpack_from("<2I", d, o)
                o += 8
                if k > 1000000:
                    raise FormatError("bad key count")
                vals = struct.unpack_from("<%df" % (k * nf), d, o)
                o += 4 * k * nf
                lists.append([(vals[i * nf], vals[i * nf + 1:(i + 1) * nf]) for i in range(k)])
            t.pos_keys, t.rot_keys, t.mat_keys = lists
            self.tracks.append(t)
        self.parsed_to = o
        self.length = max([k[-1][0] for t in self.tracks for k in (t.pos_keys, t.rot_keys) if k] or [0.0])

    @classmethod
    def load(cls, path):
        with open(path, "rb") as fh:
            return cls(fh.read())


# ---------------------------------------------------------------- math helpers (no numpy / mathutils)
def quat_to_mat3(q):
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def local_matrix(pos, quat):
    r = quat_to_mat3(quat)
    return [r[0] + [pos[0]], r[1] + [pos[1]], r[2] + [pos[2]], [0.0, 0.0, 0.0, 1.0]]


def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def world_matrices(skel, overrides=None):
    """{bone name: 4x4 world matrix (D3D space)}; overrides = {name: (pos, quat)} for posing."""
    W = {}
    for b in skel.bones:
        pos, quat = (overrides or {}).get(b.name, (b.pos, b.quat))
        L = local_matrix(pos, quat)
        W[b.name] = mat_mul(W[b.parent], L) if b.parent in W else L
    return W


def sample(keys, t):
    """Linear / nlerp sample of (time, values) keys at t (clamped)."""
    if not keys:
        return None
    if t <= keys[0][0] or len(keys) == 1:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    lo, hi = 0, len(keys) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if keys[mid][0] <= t:
            lo = mid
        else:
            hi = mid
    (t0, a), (t1, b) = keys[lo], keys[hi]
    u = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
    if len(a) == 4:      # quaternion: shortest-path nlerp
        if sum(x * y for x, y in zip(a, b)) < 0:
            b = [-x for x in b]
        v = [x + (y - x) * u for x, y in zip(a, b)]
        n = sum(x * x for x in v) ** 0.5 or 1.0
        return tuple(x / n for x in v)
    return tuple(x + (y - x) * u for x, y in zip(a, b))
