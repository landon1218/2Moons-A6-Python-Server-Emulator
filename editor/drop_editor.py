"""3D Mob Drop, Itemset, Creature & Item Stat Editor for 2Moons (Action 6).

Features:
  - Real Dekaron .mesh + .skel + .anim + .tpack + .dds loader (via dkformats.py + PIL)
  - Skinned 3D idle animation sampler for monsters (STAND action from data/share/action/monster/)
  - 3D item / weapon / armor / wing model loader (from data/script/item_shape.csv)
  - Visual editor for:
      1. Monsters: stats, Level, HP, EXP, Def, Speed, and all 15 ItemSet drop slots + rates
      2. Itemsets: edit/create drop sets in itemset.csv with visual 3D preview of every item
      3. Items (Weapons/Armor/Etc/Cash): edit Name, ReqLv, Price, Atk/Def/Options, StackNumber
  - Safe backups (*.before_drop_editor.bak) before writing any CSV.

Usage:
  python server/tools/drop_editor.py [--port 8765] [--no-browser] [--client-data <client>/data]
  (release copy: python editor/drop_editor.py ...)

Paths are found relative to this file, so the same file runs from server/tools/ (dev) and from editor/ beside
server/ (release): share/ and script/ in the root folder or root/data/.  The 3D previews need the game client's
model files (mesh, anim, skel, texture, texturepack): found in root/data/ when the client is there, else pass
--client-data, set "client_data_path" in server/config.json, or set DEKARON_CLIENT_DATA.  Without them the
editor still edits every table, it just shows no models.
"""
import argparse, base64, csv, io, json, math, os, re, shutil, sys, threading, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
try:
    from PIL import Image                 # only needed for 3D preview textures
except ImportError:
    Image = None

HERE = os.path.dirname(os.path.abspath(__file__))
# dev: <root>/server/tools/drop_editor.py; release: <root>/editor/drop_editor.py beside <root>/server/
SERVER_DIR = next((d for d in (os.path.join(HERE, ".."), os.path.join(HERE, "..", "server"))
                   if os.path.exists(os.path.join(d, "run_server.py"))), os.path.join(HERE, ".."))
SERVER_DIR = os.path.abspath(SERVER_DIR)
ROOT = os.path.dirname(SERVER_DIR)
sys.path.insert(0, HERE)                                    # release: dkformats.py beside this file
sys.path.insert(0, os.path.join(HERE, "io_scene_dekaron"))  # dev

sys.path.insert(0, SERVER_DIR)

import dkformats as DKF
from dkserver import gearrolls as GR



def _find_data_root():
    """Folder holding share/ + script/: DEKARON_DATA, the root folder, else root/data/ (client layout)."""
    for d in (os.environ.get("DEKARON_DATA"), ROOT, os.path.join(ROOT, "data")):
        if d and os.path.isdir(os.path.join(d, "share")) and os.path.isdir(os.path.join(d, "script")):
            return os.path.abspath(d)
    return None


def _find_asset_root(explicit=None):
    """Client data folder with mesh/ (+ anim, skel, texture, texturepack) for 3D previews, or None."""
    cands = [explicit, os.environ.get("DEKARON_CLIENT_DATA")]
    try:
        cfg = json.load(open(os.path.join(SERVER_DIR, "config.json"), encoding="utf-8"))
        cands.append(cfg.get("client_data_path"))
    except (OSError, ValueError):
        pass
    cands += [ROOT, os.path.join(ROOT, "data")]
    for d in cands:
        if d and os.path.isdir(os.path.join(d, "mesh")):
            return os.path.abspath(d)
    return None


DATA = _find_data_root() or os.path.join(ROOT, "data")
MON_CSV = os.path.join(DATA, "share", "creature", "monster.csv")
MON_SHAPE_CSV = os.path.join(DATA, "script", "creature", "monster_shape.csv")
ITEMSET_CSV = os.path.join(DATA, "share", "item", "itemset.csv")
ITEM_SHAPE_CSV = os.path.join(DATA, "script", "item_shape.csv")
ACT_LIST_CSV = os.path.join(DATA, "share", "action", "list.csv")
UI_HTML = os.path.join(HERE, "drop_editor_ui.html")

ITEM_CSVS = {
    "weapon": os.path.join(DATA, "share", "item", "itemweapon.csv"),
    "armor": os.path.join(DATA, "share", "item", "itemarmor.csv"),
    "etc": os.path.join(DATA, "share", "item", "itemetc.csv"),
    # The tables the client loads (exe strings Item\ItemWeapon.csv ...) and the server reads (items.ItemTable).
    # itemcostume.csv is an unused leftover whose 825 ids all collide with itemetc.csv: don't edit it.
    "cash": os.path.join(DATA, "share", "item", "itemcash.csv"),
}


def _backup(path):
    bak = path + ".before_drop_editor.bak"
    if not os.path.exists(bak) and os.path.exists(path):
        shutil.copy2(path, bak)


def _write_csv(path, rows):
    """Write rows as cp949 + CRLF.  Encoded in memory first and swapped in with os.replace, so a name the code page
    can't hold ('?' instead) or a crash never leaves a half-written table behind."""
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(rows)
    data = buf.getvalue().encode("cp949", errors="replace")
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _find_ci(base_dir, rel_path):
    """Case-insensitive path lookup under base_dir."""
    rel = rel_path.replace("/", os.sep).replace("\\", os.sep).lstrip(os.sep)
    p = os.path.join(base_dir, rel)
    if os.path.exists(p):
        return p
    parts = [x for x in rel.split(os.sep) if x]
    cur = base_dir
    for part in parts:
        if not os.path.isdir(cur):
            return None
        lo = part.lower()
        hit = next((e for e in os.listdir(cur) if e.lower() == lo), None)
        if hit is None:
            return None
        cur = os.path.join(cur, hit)
    return cur if os.path.exists(cur) else None


def _dds_to_data_url(dds_path, max_dim=512):
    if Image is None or not dds_path or not os.path.exists(dds_path):
        return None
    try:
        img = Image.open(dds_path).convert("RGBA")
        if max(img.size) > max_dim:
            img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return None


def _parse_tpack(tpack_path):
    """Parse a Dekaron .tpack (the mesh's material table, same rules as the Blender add-on's read_tpack):
        texpath  "monster"          folder under data/texture
        0        "event_mob01.dds"  diffuse of material 0 (= triangle subset material index)
        s0 / b0                     specular / bump map of material 0 (not used by the preview)
    Returns (texpath, {material index: diffuse file})."""
    if not tpack_path or not os.path.exists(tpack_path):
        return "", {}
    texpath, mats = "", {}
    text = open(tpack_path, "rb").read().decode("cp949", "replace")
    for line in text.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) < 2 or parts[0].startswith("//"):
            continue
        key, val = parts[0], parts[1].strip().strip('"').strip()
        if key.lower() == "texpath":
            texpath = val.replace("\\", "/")
        elif key.isdigit():
            mats[int(key)] = val
    return texpath, mats


_TEX_INDEX = {}


def _texture_by_stem(data_root, stem):
    """Any texture under data/texture with this file name (the client's own last resort is the same idea)."""
    idx = _TEX_INDEX.get(data_root)
    if idx is None:
        idx = {}
        for dp, _dn, fns in os.walk(os.path.join(data_root, "texture")):
            for fn in fns:
                if fn.lower().endswith((".dds", ".tga", ".bmp")):
                    idx.setdefault(os.path.splitext(fn)[0].lower(), os.path.join(dp, fn))
        _TEX_INDEX[data_root] = idx
    return idx.get(stem.lower())


def _mesh_rel(data_root, mesh_path):
    return os.path.relpath(os.path.abspath(mesh_path), os.path.join(data_root, "mesh"))


def resolve_materials(data_root, mesh_path, tpack_path=None):
    """{material index: texture file} for a mesh: the tpack named in the shape table, else
    data/texturepack/<same path as the mesh>.tpack (where nearly every item and monster keeps it), else
    data/texture/<same folders>/<mesh name>.dds, else any texture with the mesh's name."""
    if not tpack_path or not os.path.exists(tpack_path):
        rel = _mesh_rel(data_root, mesh_path)
        tpack_path = _find_ci(os.path.join(data_root, "texturepack"), os.path.splitext(rel)[0] + ".tpack")
    out = {}
    if tpack_path:
        texpath, mats = _parse_tpack(tpack_path)
        for mi, fn in mats.items():
            if not fn.strip():                       # '1 ""': the wearer's own skin (face under a helmet)
                out[mi] = None
                continue
            p = (_find_ci(os.path.join(data_root, "texture", texpath), fn)
                 or _texture_by_stem(data_root, os.path.splitext(os.path.basename(fn))[0]))
            if p and os.path.isfile(p):
                out[mi] = p
    if not any(out.values()):
        rel = _mesh_rel(data_root, mesh_path)
        stem = os.path.splitext(os.path.basename(rel))[0]
        p = None
        for ext in (".dds", ".tga", ".bmp"):
            p = _find_ci(os.path.join(data_root, "texture", os.path.dirname(rel)), stem + ext)
            if p:
                break
        p = p or _texture_by_stem(data_root, stem)
        if p:
            out[0] = p
    return out          # {material: texture path, or None = listed without a texture}


def _invert_rigid_4x4(m):
    """Invert a 4x4 affine matrix in dkformats's nested-list column-vector format m[row][col]."""
    r00, r01, r02, tx = m[0][0], m[0][1], m[0][2], m[0][3]
    r10, r11, r12, ty = m[1][0], m[1][1], m[1][2], m[1][3]
    r20, r21, r22, tz = m[2][0], m[2][1], m[2][2], m[2][3]
    det = (r00 * (r11 * r22 - r12 * r21)
           - r01 * (r10 * r22 - r12 * r20)
           + r02 * (r10 * r21 - r11 * r20))
    if abs(det) < 1e-8:
        return [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    inv_d = 1.0 / det
    i00 = (r11 * r22 - r12 * r21) * inv_d
    i01 = (r02 * r21 - r01 * r22) * inv_d
    i02 = (r01 * r12 - r02 * r11) * inv_d
    i10 = (r12 * r20 - r10 * r22) * inv_d
    i11 = (r00 * r22 - r02 * r20) * inv_d
    i12 = (r02 * r10 - r00 * r12) * inv_d
    i20 = (r10 * r21 - r11 * r20) * inv_d
    i21 = (r01 * r20 - r00 * r21) * inv_d
    i22 = (r00 * r11 - r01 * r10) * inv_d
    itx = -(i00 * tx + i01 * ty + i02 * tz)
    ity = -(i10 * tx + i11 * ty + i12 * tz)
    itz = -(i20 * tx + i21 * ty + i22 * tz)
    return [
        [i00, i01, i02, itx],
        [i10, i11, i12, ity],
        [i20, i21, i22, itz],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _mul_pt(p, m):
    x, y, z = p
    return (
        m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
        m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
        m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3],
    )


def _anim_duration(anim):
    dur = 0.0
    for tr in anim.tracks:
        for keys in (tr.pos_keys, tr.rot_keys):
            if keys and keys[-1][0] > dur:
                dur = float(keys[-1][0])
    return dur


def load_3d_asset(mesh_path, tpack_path=None, skel_path=None, anim_path=None, n_frames=20, data_root=None):
    """Decode a Dekaron .mesh (plus optional .tpack, .skel, idle .anim) into JSON-ready 3D geometry.
    Triangles are grouped by material ("groups": start/count into "indices", "tex" index into "textures").
    UVs stay in D3D convention (v down), which is what WebGL samples without UNPACK_FLIP_Y.  The game is
    left-handed: z is negated so the right-handed viewer shows the model unmirrored."""
    data_root = data_root or DATA
    if not mesh_path or not os.path.exists(mesh_path):
        return {"error": f"mesh not found: {mesh_path}"}
    mf = DKF.MeshFile(open(mesh_path, "rb").read())
    if not mf.meshes:
        return {"error": "mesh has no render submeshes"}
    mat_tex = resolve_materials(data_root, mesh_path, tpack_path)
    tex_files = sorted({p for p in mat_tex.values() if p})
    textures = [_dds_to_data_url(p) for p in tex_files]
    tex_of_mat = {mi: (tex_files.index(p) if p else -1) for mi, p in mat_tex.items()}

    # Merge submeshes into unified vertex/index buffers
    positions = []
    normals = []
    uvs = []
    tris_by_mat = {}
    skin_data = []  # per-vertex (b0_name, w0, b1_name, w1)

    for sm in mf.meshes:
        base_v = len(positions)
        bones = sm.bones or []
        for i, pos in enumerate(sm.positions):
            positions.append(pos)
            normals.append(sm.normals[i] if i < len(sm.normals) else (0.0, 1.0, 0.0))
            uvs.append(tuple(sm.uv0[i]) if i < len(sm.uv0) else (0.0, 0.0))
            if bones and i < len(sm.bone_idx) and i < len(sm.weights):
                b0, b1 = sm.bone_idx[i]
                w0, w1 = sm.weights[i]
                bn0 = bones[b0] if 0 <= b0 < len(bones) else None
                bn1 = bones[b1] if 0 <= b1 < len(bones) else None
                skin_data.append((bn0, w0, bn1, w1))
            else:
                skin_data.append((None, 1.0, None, 0.0))
        # The submesh's material (tpack index) is the u32 after its bone list: dkformats calls it "tail".
        # Checked on all 2557 monster/item meshes: 2551 name a material their tpack has.  The per-subset
        # "material" field (1/2 on every monster) is something else.
        mat = getattr(sm, "tail", 0)
        for _sub, i0, i1, i2 in sm.triangles:
            tris_by_mat.setdefault(mat, []).extend((base_v + i0, base_v + i1, base_v + i2))

    indices, groups = [], []
    for mat in sorted(tris_by_mat):
        # a material the tpack doesn't list at all (6 helmet meshes) borrows the first texture; one it lists
        # with an empty name stays untextured (plain shading)
        groups.append({"start": len(indices), "count": len(tris_by_mat[mat]),
                       "tex": tex_of_mat.get(mat, 0 if textures else -1)})
        indices.extend(tris_by_mat[mat])

    # Compute rest AABB
    xs = [p[0] for p in positions]
    ys = [p[1] for p in positions]
    zs = [p[2] for p in positions]
    aabb = {
        "min": [round(min(xs), 4), round(min(ys), 4), round(-max(zs), 4)],
        "max": [round(max(xs), 4), round(max(ys), 4), round(-min(zs), 4)],
    }

    # Optional skinned idle animation frames
    frames = []
    anim_fps = 12.0
    anim_name = None
    if skel_path and anim_path and os.path.exists(skel_path) and os.path.exists(anim_path):
        try:
            skel = DKF.SkelFile(open(skel_path, "rb").read())
            anim = DKF.AnimFile(open(anim_path, "rb").read())
            dur = _anim_duration(anim)
            if dur > 0.01 and skel.bones and anim.tracks:
                w_bind = DKF.world_matrices(skel)
                inv_bind = {bn: _invert_rigid_4x4(m) for bn, m in w_bind.items()}
                tr_by_name = {tr.name: tr for tr in anim.tracks}
                # Choose frame count cleanly (cap vertex payload size)
                nf = max(8, min(n_frames, 24 if len(positions) <= 2500 else 12))
                anim_fps = max(4.0, min(24.0, nf / dur))
                anim_name = os.path.basename(anim_path)
                for fi in range(nf):
                    t = dur * fi / nf
                    overrides = {}
                    for b in skel.bones:
                        tr = tr_by_name.get(b.name)
                        if tr:
                            p_s = DKF.sample(tr.pos_keys, t) if tr.pos_keys else b.pos
                            r_s = DKF.sample(tr.rot_keys, t) if tr.rot_keys else b.quat
                            overrides[b.name] = (p_s, r_s)
                    w_pose = DKF.world_matrices(skel, overrides)
                    skin_m = {bn: DKF.mat_mul(w_pose[bn], inv_bind[bn])
                              for bn in w_pose if bn in inv_bind}
                    fpos = []
                    for pos, (bn0, w0, bn1, w1) in zip(positions, skin_data):
                        m0 = skin_m.get(bn0) if bn0 else None
                        m1 = skin_m.get(bn1) if bn1 and w1 > 1e-4 else None
                        if m0 and m1:
                            p0 = _mul_pt(pos, m0)
                            p1 = _mul_pt(pos, m1)
                            fpos.extend((
                                round(p0[0] * w0 + p1[0] * w1, 4),
                                round(p0[1] * w0 + p1[1] * w1, 4),
                                round(-(p0[2] * w0 + p1[2] * w1), 4),
                            ))
                        elif m0:
                            p0 = _mul_pt(pos, m0)
                            fpos.extend((round(p0[0], 4), round(p0[1], 4), round(-p0[2], 4)))
                        else:
                            fpos.extend((round(pos[0], 4), round(pos[1], 4), round(-pos[2], 4)))
                    frames.append(fpos)
        except Exception:
            frames = []

    if frames:
        # frame the animation, not the rest pose: flyers (Kunda) idle well above their bind pose.  The average
        # of the per-frame boxes, not their union: Tritone's tentacles sweep 3x its body size
        lo, hi = [0.0] * 3, [0.0] * 3
        for fp in frames:
            for k in range(3):
                vals = fp[k::3]
                lo[k] += min(vals) / len(frames)
                hi[k] += max(vals) / len(frames)
        aabb = {"min": [round(v, 4) for v in lo], "max": [round(v, 4) for v in hi]}

    flat_pos = [round(c, 4) for p in positions for c in (p[0], p[1], -p[2])]
    flat_nrm = [round(c, 4) for n in normals for c in (n[0], n[1], -n[2])]
    flat_uv = [round(c, 4) for uv in uvs for c in uv]
    return {
        "mesh": os.path.basename(mesh_path),
        "anim": anim_name,
        "verts": len(positions),
        "tris": len(indices) // 3,
        "aabb": aabb,
        "texture": next((t for t in textures if t), None),
        "textures": textures,
        "groups": groups,
        "positions": flat_pos,
        "normals": flat_nrm,
        "uvs": flat_uv,
        "indices": indices,
        "frames": frames,
        "fps": round(anim_fps, 2),
    }


class EditorStore:
    """In-memory indexed view of monster.csv, itemset.csv, item*.csv, shapes, and actions with safe CSV saving."""

    def __init__(self, data_root=DATA, asset_root=None):
        self.data_root = data_root
        self.mon_csv = os.path.join(data_root, "share", "creature", "monster.csv")
        self.mon_shape_csv = os.path.join(data_root, "script", "creature", "monster_shape.csv")
        self.itemset_csv = os.path.join(data_root, "share", "item", "itemset.csv")
        self.item_shape_csv = os.path.join(data_root, "script", "item_shape.csv")
        self.act_list_csv = os.path.join(data_root, "share", "action", "list.csv")
        self.item_csvs = {
            k: os.path.join(data_root, "share", "item", os.path.basename(v))
            for k, v in ITEM_CSVS.items()
        }
        # client data folder for 3D models: given, else the edited data folder when it has the models (dev), else none
        self.asset_root = asset_root or (data_root if os.path.isdir(os.path.join(data_root, "mesh")) else None)
        # option / socket chances: the server's live file, or one beside a copied data folder
        self.gear_json = GR.PATH if os.path.abspath(data_root) == os.path.abspath(DATA) else \
            os.path.join(data_root, "gear_drops.json")
        self._lock = threading.Lock()
        self.reload()

    def reload(self):
        # Monsters
        self.mon_rows = [r for r in csv.reader(open(self.mon_csv, encoding="cp949", errors="ignore")) if any(c.strip() for c in r)]
        self.mon_hdr = self.mon_rows[0]
        self.mon_col = {h.strip(): i for i, h in enumerate(self.mon_hdr)}
        self.mon_by_id = {int(r[0]): i for i, r in enumerate(self.mon_rows) if i > 0 and r and r[0].strip().isdigit()}

        # Monster shapes
        self.mon_shapes = {}
        if os.path.exists(self.mon_shape_csv):
            for r in list(csv.reader(open(self.mon_shape_csv, encoding="cp949", errors="ignore")))[1:]:
                if len(r) >= 4 and r[1].strip():
                    self.mon_shapes[r[1].strip().lower()] = (r[2].strip(), r[3].strip())

        # Monster action files -> (skel, stand_anim)
        self.mon_act = {}
        act_mon_dir = os.path.join(self.data_root, "share", "action", "monster")
        if os.path.isdir(act_mon_dir):
            for fn in os.listdir(act_mon_dir):
                m = re.search(r"\.act\.(\d+)\.csv$", fn, re.I)
                if m:
                    self.mon_act[int(m.group(1))] = os.path.join(act_mon_dir, fn)

        # Itemsets
        self.is_rows = [r for r in csv.reader(open(self.itemset_csv, encoding="cp949", errors="ignore")) if any(c.strip() for c in r)]
        self.is_hdr = self.is_rows[0]
        self.is_by_id = {int(r[0]): i for i, r in enumerate(self.is_rows) if i > 0 and r and r[0].strip().isdigit()}

        # Items (all 4 CSVs)
        self.item_tables = {}   # kind -> (hdr, rows)
        self.item_index = {}    # item_id -> (kind, row_idx)
        for kind, path in self.item_csvs.items():
            if not os.path.exists(path):
                continue
            rows = [r for r in csv.reader(open(path, encoding="cp949", errors="ignore")) if any(c.strip() for c in r)]
            self.item_tables[kind] = (rows[0], rows)
            for ri in range(1, len(rows)):
                r = rows[ri]
                if r and r[0].strip().isdigit():
                    self.item_index[int(r[0])] = (kind, ri)

        # Item shapes
        self.item_shapes = {}
        if os.path.exists(self.item_shape_csv):
            for r in list(csv.reader(open(self.item_shape_csv, encoding="cp949", errors="ignore")))[1:]:
                if len(r) >= 6 and r[0].strip().isdigit():
                    self.item_shapes[int(r[0])] = (r[1].strip(), r[2].strip(), r[4].strip(), r[5].strip())

    def item_name(self, iid):
        ref = self.item_index.get(int(iid))
        if not ref:
            return f"Item #{iid}"
        kind, ri = ref
        return self.item_tables[kind][1][ri][1]

    def _mget(self, r, col, default="0"):
        ci = self.mon_col.get(col)
        return r[ci] if ci is not None and ci < len(r) else default

    def _mset(self, r, col, val):
        ci = self.mon_col.get(col)
        if ci is not None and ci < len(r):
            r[ci] = str(val)

    def list_monsters(self, q=""):
        ql = q.strip().lower()
        out = []
        for mid in sorted(self.mon_by_id):
            r = self.mon_rows[self.mon_by_id[mid]]
            nm = r[1]
            if ql and ql not in nm.lower() and ql not in str(mid):
                continue
            out.append({
                "id": mid,
                "name": nm,
                "level": int(self._mget(r, "Level") or 0),
                "hp": int(self._mget(r, "MaxHP") or 0),
                "exp": int(self._mget(r, "Exp") or 0),
            })
        return out

    def get_monster(self, mid):
        ri = self.mon_by_id.get(mid)
        if ri is None:
            return None
        r = self.mon_rows[ri]
        drops = []
        for k in range(1, 16):
            sid = int(self._mget(r, f"ItemSetIndex_{k}") or 0)
            rat = int(self._mget(r, f"ItemSetDropRatio_{k}") or 0)
            if sid or rat:
                iset = self.get_itemset(sid) if sid else None
                drops.append({
                    "slot": k,
                    "set_id": sid,
                    "ratio": rat,
                    "pct": round(rat / 1000.0, 2),
                    "set_name": iset["name"] if iset else (f"Set #{sid}" if sid else ""),
                    "items": iset["items"][:12] if iset else [],
                })
        return {
            "id": mid,
            "name": r[1],
            "level": int(self._mget(r, "Level") or 0),
            "hp": int(self._mget(r, "MaxHP") or 0),
            "exp": int(self._mget(r, "Exp") or 0),
            "def_min": int(self._mget(r, "Defence_Min") or 0),
            "def_max": int(self._mget(r, "Defence_Max") or 0),
            "walk": float(self._mget(r, "WalkSpeed") or 0),
            "run": float(self._mget(r, "RunSpeed") or 0),
            "max_sets": int(self._mget(r, "MaxItemSet") or 0),
            "shape": self._mget(r, "ShapeInfo", ""),
            "drops": drops,
            "gear": self._gear().get("monsters", {}).get(str(mid), {}),
            "gear_default": {k: self._gear()[k] for k in GR.CHANCES},
        }

    def _gear(self):
        try:
            with open(self.gear_json, encoding="utf-8") as f:
                return GR.clean(json.load(f))
        except (OSError, ValueError):
            return GR.clean({})

    def _save_gear(self, mid, chances):
        """The monster's own option / socket chances (blank = the global ones) in gear_drops.json."""
        cfg = self._gear()
        cfg["monsters"][str(mid)] = chances
        cfg = GR.clean(cfg)
        tmp = self.gear_json + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=1)
        os.replace(tmp, self.gear_json)

    def save_monster(self, mid, payload):
        with self._lock:
            ri = self.mon_by_id.get(mid)
            if ri is None:
                return False
            if "gear" in payload:
                try:
                    self._save_gear(mid, payload["gear"])     # first: a bad chance must not leave half a save
                except ValueError:
                    return False
            r = self.mon_rows[ri]
            if "name" in payload: r[1] = str(payload["name"])
            for k, col in [("level", "Level"), ("hp", "MaxHP"), ("exp", "Exp"),
                           ("def_min", "Defence_Min"), ("def_max", "Defence_Max"),
                           ("walk", "WalkSpeed"), ("run", "RunSpeed"), ("max_sets", "MaxItemSet")]:
                if k in payload:
                    self._mset(r, col, payload[k])
            # monster.csv names carry the level ("Lv. 8 Spider Soul", the mob-level mod): keep that prefix in step
            lv = self._mget(r, "Level", "")
            if lv.strip().isdigit() and re.match(r"^Lv\. \d+ ", r[1]):
                r[1] = re.sub(r"^Lv\. \d+ ", "Lv. %d " % int(lv), r[1])
            if "drops" in payload:
                for k in range(1, 16):
                    self._mset(r, f"ItemSetIndex_{k}", 0)
                    self._mset(r, f"ItemSetDropRatio_{k}", 0)
                for idx_i, d in enumerate(payload["drops"][:15], 1):
                    self._mset(r, f"ItemSetIndex_{idx_i}", int(d.get("set_id", 0)))
                    self._mset(r, f"ItemSetDropRatio_{idx_i}", int(d.get("ratio", 0)))
            _backup(self.mon_csv)
            _write_csv(self.mon_csv, self.mon_rows)
            return True

    def list_itemsets(self, q=""):
        ql = q.strip().lower()
        out = []
        for sid in sorted(self.is_by_id):
            r = self.is_rows[self.is_by_id[sid]]
            nm = r[1] if len(r) > 1 else ""
            if ql and ql not in nm.lower() and ql not in str(sid):
                continue
            out.append({
                "id": sid,
                "name": nm,
                "total_ratio": int(r[2] or 0) if len(r) > 2 else 0,
                "count": int(r[3] or 0) if len(r) > 3 else 0,
            })
        return out

    def get_itemset(self, sid):
        ri = self.is_by_id.get(sid)
        if ri is None:
            return None
        r = self.is_rows[ri]
        cnt = int(r[3] or 0)
        total = max(1, int(r[2] or 1))
        items = []
        max_slots = (len(r) - 4) // 5
        for k in range(min(cnt, max_slots)):
            base = 4 + 5 * k
            iid = int(r[base] or 0)
            dr = int(r[base + 1] or 0)
            if iid:
                items.append({
                    "item_id": iid,
                    "name": self.item_name(iid),
                    "ratio": dr,
                    "pct": round(dr * 100.0 / total, 2),
                    "magic": int(r[base + 2] or 0),
                    "noble": int(r[base + 3] or 0),
                    "divine": int(r[base + 4] or 0),
                })
        return {"id": sid, "name": r[1], "total_ratio": int(r[2] or 0), "items": items}

    def save_itemset(self, sid, payload):
        with self._lock:
            ncols = len(self.is_hdr)
            items = payload.get("items", [])
            total = sum(max(0, int(x.get("ratio", 0))) for x in items)
            # total_ratio > sum of the item weights = a chance of dropping nothing (server items.roll_set); keep it
            if payload.get("total_ratio") is not None:
                total = max(total, int(payload["total_ratio"]))
            row = [str(sid), str(payload.get("name", f"Set {sid}")), str(total), str(len(items))]
            for it in items:
                row += [
                    str(int(it.get("item_id", 0))),
                    str(int(it.get("ratio", 1000))),
                    str(int(it.get("magic", 0))),
                    str(int(it.get("noble", 0))),
                    str(int(it.get("divine", 0))),
                ]
            if sid in self.is_by_id:
                # keep the old row's columns past the edited items (stock rows carry inactive leftovers there;
                # only the first Count entries are read), so an edit changes no more bytes than it must
                old = self.is_rows[self.is_by_id[sid]]
                row += old[len(row):ncols]
            if len(row) < ncols:
                row += ["0"] * (ncols - len(row))
            else:
                row = row[:ncols]
            if sid in self.is_by_id:
                self.is_rows[self.is_by_id[sid]] = row
            else:
                self.is_by_id[sid] = len(self.is_rows)
                self.is_rows.append(row)
            _backup(self.itemset_csv)
            _write_csv(self.itemset_csv, self.is_rows)
            return True

    def list_items(self, q="", kind="", limit=200):
        ql = q.strip().lower()
        out = []
        for iid in sorted(self.item_index):
            k, ri = self.item_index[iid]
            if kind and k != kind:
                continue
            hdr, rows = self.item_tables[k]
            r = rows[ri]
            nm = r[1] if len(r) > 1 else ""
            if ql and ql not in nm.lower() and ql not in str(iid):
                continue
            reqlv_i = next((i for i, h in enumerate(hdr) if h.strip().lower() == "reqlv"), 12)
            price_i = next((i for i, h in enumerate(hdr) if h.strip().lower() == "price"), 13)
            out.append({
                "id": iid,
                "kind": k,
                "name": nm,
                "req_lv": int(r[reqlv_i] or 0) if reqlv_i < len(r) and r[reqlv_i].strip().isdigit() else 0,
                "price": int(r[price_i] or 0) if price_i < len(r) and r[price_i].strip().isdigit() else 0,
                "has_3d": iid in self.item_shapes,
            })
            if len(out) >= limit:
                break
        return out

    def get_item(self, iid):
        ref = self.item_index.get(iid)
        if not ref:
            return None
        kind, ri = ref
        hdr, rows = self.item_tables[kind]
        r = rows[ri]
        fields = {}
        for i, h in enumerate(hdr):
            if i < len(r) and h.strip():
                fields[h.strip()] = r[i]
        return {
            "id": iid,
            "kind": kind,
            "name": r[1],
            "has_3d": iid in self.item_shapes,
            "fields": fields,
        }

    def save_item(self, iid, payload):
        with self._lock:
            ref = self.item_index.get(iid)
            if not ref:
                return False
            kind, ri = ref
            hdr, rows = self.item_tables[kind]
            r = rows[ri]
            if "name" in payload:
                r[1] = str(payload["name"])
            col_map = {h.strip(): i for i, h in enumerate(hdr)}
            for k, v in (payload.get("fields") or {}).items():
                ci = col_map.get(k)
                if ci is not None and ci > 0 and ci < len(r):
                    r[ci] = str(v)
            path = self.item_csvs[kind]
            _backup(path)
            _write_csv(path, rows)
            return True

    def get_monster_3d(self, mid):
        m = self.get_monster(mid)
        if not m:
            return {"error": f"monster {mid} not found"}
        sh = self.mon_shapes.get(m["shape"].lower())
        if not sh:
            return {"error": f"shape '{m['shape']}' not in monster_shape.csv"}
        mesh_rel, tp_rel = sh
        if not self.asset_root:
            return {"error": "3D preview needs the game client's data folder (mesh, texture, ...): set client_data_path in server/config.json"}
        mesh_p = _find_ci(os.path.join(self.asset_root, "mesh"), mesh_rel)
        tp_p = _find_ci(os.path.join(self.asset_root, "texturepack"), tp_rel) if tp_rel else None
        skel_p = anim_p = None
        act_p = self.mon_act.get(mid)
        if act_p and os.path.exists(act_p):
            for ln in open(act_p, encoding="cp949", errors="ignore"):
                parts = [x.strip() for x in ln.split(",")]
                if len(parts) >= 2 and parts[0].lower() == "skeleton" and parts[1]:
                    skel_p = _find_ci(os.path.join(self.asset_root, "skel"), parts[1])
                elif len(parts) >= 4 and parts[1].upper() in ("STAND", "SM_STAND") and parts[3] and not anim_p:
                    anim_p = _find_ci(os.path.join(self.asset_root, "anim"), parts[3])
        return load_3d_asset(mesh_p, tp_p, skel_p, anim_p, data_root=self.asset_root)

    def get_item_3d(self, iid):
        sh = self.item_shapes.get(iid)
        if not sh:
            return {"error": f"item {iid} has no 3D shape in item_shape.csv"}
        equ_m, equ_tp, inv_m, inv_tp = sh
        if not self.asset_root:
            return {"error": "3D preview needs the game client's data folder (mesh, texture, ...): set client_data_path in server/config.json"}
        mesh_p = (_find_ci(os.path.join(self.asset_root, "mesh"), equ_m) if equ_m else None) or \
                 (_find_ci(os.path.join(self.asset_root, "mesh"), inv_m) if inv_m else None)
        tp_p = (_find_ci(os.path.join(self.asset_root, "texturepack"), equ_tp) if equ_tp else None) or \
               (_find_ci(os.path.join(self.asset_root, "texturepack"), inv_tp) if inv_tp else None)
        return load_3d_asset(mesh_p, tp_p, data_root=self.asset_root)


def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _json(self, obj, code=200):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            qs = parse_qs(u.query)
            q = (qs.get("q") or [""])[0]
            if u.path in ("/", "/index.html"):
                html = open(UI_HTML, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
            elif u.path == "/api/summary":
                self._json({
                    "monsters": len(store.mon_by_id),
                    "itemsets": len(store.is_by_id),
                    "items": len(store.item_index),
                })
            elif u.path == "/api/monsters":
                self._json(store.list_monsters(q))
            elif u.path.startswith("/api/monster/"):
                mid = int(u.path.split("/")[-1])
                res = store.get_monster(mid)
                self._json(res or {"error": "not found"}, 200 if res else 404)
            elif u.path == "/api/itemsets":
                self._json(store.list_itemsets(q))
            elif u.path.startswith("/api/itemset/"):
                sid = int(u.path.split("/")[-1])
                res = store.get_itemset(sid)
                self._json(res or {"error": "not found"}, 200 if res else 404)
            elif u.path == "/api/items":
                kind = (qs.get("kind") or [""])[0]
                self._json(store.list_items(q, kind=kind))
            elif u.path.startswith("/api/item/"):
                iid = int(u.path.split("/")[-1])
                res = store.get_item(iid)
                self._json(res or {"error": "not found"}, 200 if res else 404)
            elif u.path.startswith("/api/3d/monster/"):
                mid = int(u.path.split("/")[-1])
                self._json(store.get_monster_3d(mid))
            elif u.path.startswith("/api/3d/item/"):
                iid = int(u.path.split("/")[-1])
                self._json(store.get_item_3d(iid))
            else:
                self._json({"error": "not found"}, 404)

        def do_POST(self):
            u = urlparse(self.path)
            n = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
            if u.path.startswith("/api/monster/"):
                mid = int(u.path.split("/")[-1])
                ok = store.save_monster(mid, payload)
                self._json({"ok": ok})
            elif u.path.startswith("/api/itemset/"):
                sid = int(u.path.split("/")[-1])
                ok = store.save_itemset(sid, payload)
                self._json({"ok": ok})
            elif u.path.startswith("/api/item/"):
                iid = int(u.path.split("/")[-1])
                ok = store.save_item(iid, payload)
                self._json({"ok": ok})
            else:
                self._json({"error": "not found"}, 404)

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--data", default=DATA, help="folder holding share/ and script/ (default: found automatically; tests use a copy)")
    ap.add_argument("--client-data", default=None, help="game client's data folder, for 3D model previews")
    args = ap.parse_args()
    if not (os.path.isdir(os.path.join(args.data, "share")) and os.path.isdir(os.path.join(args.data, "script"))):
        print("\n  The game data folders 'share' and 'script' were not found.\n"
              "  Copy them (from the client's data folder) into the server's root directory:\n\n"
              "    %s\n    %s\n" % (os.path.join(ROOT, "share"), os.path.join(ROOT, "script")))
        sys.exit(2)
    assets = _find_asset_root(args.client_data)
    store = EditorStore(data_root=os.path.abspath(args.data), asset_root=assets)
    print(f"3D previews: {assets}" if assets else
          "3D previews off: set client_data_path in server/config.json to the client's data folder.")
    if assets and Image is None:
        print("3D preview textures off: Pillow is not installed (pip install pillow).")
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(store))
    url = f"http://127.0.0.1:{args.port}/"
    print(f"2Moons 3D Mob Drop & Itemset Editor running at {url}")
    print(f"Loaded {len(store.mon_by_id)} monsters, {len(store.is_by_id)} itemsets, {len(store.item_index)} items.")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
