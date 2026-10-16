"""读 manifest，找出几把武器和几个角色所在的资源包。"""
import struct
from pathlib import Path

import brotli

SRC = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\manifest.hgmmap")
HEAD1 = 0xFF11FF11
HEAD2 = 0xF1F2F3F4


class R:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def i32(self) -> int:
        v = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return v

    def u32(self) -> int:
        v = struct.unpack_from("<I", self.data, self.pos)[0]
        self.pos += 4
        return v

    def i64(self) -> int:
        v = struct.unpack_from("<q", self.data, self.pos)[0]
        self.pos += 8
        return v

    def bytes(self, n: int) -> bytes:
        v = self.data[self.pos : self.pos + n]
        self.pos += n
        return v

    def ustr_len(self) -> str:
        n = self.i32()
        return self.bytes(n * 2).decode("utf-16-le", "replace")


def ustr_at(data: bytes, base: int, offset: int) -> str:
    pos = base + offset
    n = struct.unpack_from("<i", data, pos)[0]
    return data[pos + 4 : pos + 4 + n].decode("utf-16-le", "replace")


def cstr_at(data: bytes, base: int, offset: int) -> str:
    pos = base + offset
    n = struct.unpack_from("<i", data, pos)[0]
    raw = brotli.decompress(data[pos + 4 : pos + 4 + n])
    return raw.decode("utf-16-le", "replace")


def main() -> None:
    data = brotli.decompress(SRC.read_bytes())
    r = R(data)
    if r.u32() != HEAD1:
        raise SystemExit("bad head")
    version = r.ustr_len()
    if r.u32() != HEAD2:
        raise SystemExit("bad head2")
    file_hash = r.ustr_len()
    cl = r.ustr_len()
    print("version", version, "cl", cl, "hash", file_hash[:16])
    asset_size = r.i32()
    asset_addr = r.pos
    r.pos += asset_size
    bundle_size = r.i32()
    bundle_addr = r.pos
    r.pos += bundle_size
    bundle_array_size = r.i32()
    bundle_array = r.pos
    r.pos += bundle_array_size
    data_addr = r.pos + 4
    print("assets", asset_size, "bundlesRegion", bundle_size, "array", bundle_array_size)

    r.pos = bundle_array
    bundle_count = r.i32()
    print("bundleCount", bundle_count)
    names = []
    for _ in range(bundle_count):
        idx = r.i32()
        name_off = r.i32()
        r.i32()
        r.i32()
        r.i32()
        flags = r.i32()
        hash_name = r.i64()
        r.i64()
        r.i32()
        r.i32()
        name = ustr_at(data, data_addr, name_off)
        names.append(name)
        if len(names) <= 5:
            print(" bundle", idx, flags, hash_name, name[:80])

    r.pos = asset_addr
    cap = r.i32()
    r.pos += cap * 8
    asset_end = asset_addr + asset_size
    asset_count = (asset_end - r.pos) // 24
    print("assetCount", asset_count)
    out = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\picked.txt")
    lines = []
    keys = (
        "wpn_sword_0003",
        "wpn_lance_0003",
        "wpn_claym_0003",
        "wpn_pistol_0001",
        "sk_actor_jsspsi_01.fbx",
        "sk_actor_typhoea",
    )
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
        if "/entity/wpn/" not in low:
            continue
        if any(x in low for x in ("/textures/", "/animations/", ".tga", ".png", ".exr", ".anim")):
            continue
        bname = names[bundle_index] if 0 <= bundle_index < len(names) else "?"
        lines.append(f"{size}\t{bname}\t{path}")
    out.write_text("\n".join(lines), encoding="utf-8")
    print("picked", len(lines), out)
    for line in lines[:40]:
        print(line[:180])


if __name__ == "__main__":
    main()
