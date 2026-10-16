"""在 manifest 里找剑、枪、长矛、大剑的 lod0 网格包。"""
from pathlib import Path

import brotli

from parse_manifest import HEAD1, HEAD2, R, cstr_at, ustr_at

SRC = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\manifest.hgmmap")
OUT = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\wpn_meshes.txt")
KEYS = ("s_wpn_sword", "s_wpn_lance", "s_wpn_pistol", "s_wpn_claym", "s_wpn_funnel")


def main() -> None:
    data = brotli.decompress(SRC.read_bytes())
    r = R(data)
    if r.u32() != HEAD1:
        raise SystemExit("bad head")
    r.ustr_len()
    if r.u32() != HEAD2:
        raise SystemExit("bad head2")
    r.ustr_len()
    r.ustr_len()
    asset_size = r.i32()
    asset_addr = r.pos
    r.pos += asset_size
    bundle_size = r.i32()
    r.pos += bundle_size
    bundle_array_size = r.i32()
    bundle_array = r.pos
    r.pos += bundle_array_size
    data_addr = r.pos + 4

    r.pos = bundle_array
    bundle_count = r.i32()
    names = []
    for _ in range(bundle_count):
        r.i32()
        name_off = r.i32()
        r.i32()
        r.i32()
        r.i32()
        r.i32()
        r.i64()
        r.i64()
        r.i32()
        r.i32()
        names.append(ustr_at(data, data_addr, name_off))

    r.pos = asset_addr
    cap = r.i32()
    r.pos += cap * 8
    asset_end = asset_addr + asset_size
    asset_count = (asset_end - r.pos) // 24
    lines = []
    for _ in range(asset_count):
        r.i64()
        path_off = r.i32()
        bundle_index = r.i32()
        size = r.i32()
        r.i32()
        try:
            path = cstr_at(data, data_addr, path_off)
        except Exception:
            continue
        low = path.lower()
        if "sword" not in low and "claym" not in low and "pistol" not in low and "lance" not in low:
            continue
        if any(x in low for x in ("/textures/", ".tga", ".png", ".exr", ".anim")):
            continue
        bname = names[bundle_index] if 0 <= bundle_index < len(names) else "?"
        lines.append(f"{size}\t{bname}\t{path}")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("picked", len(lines))
    for line in lines:
        print(line[:220])


if __name__ == "__main__":
    main()
