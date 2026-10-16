"""把剑的依赖 cab 名对上资源包文件名。"""
import hashlib
from pathlib import Path

import brotli

from parse_manifest import HEAD1, HEAD2, R, ustr_at

SRC = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\manifest.hgmmap")
WANT = {
    "69d29afbefc4206a4b199bc070d65bd9",
    "8fcdd9340b8e114e868574ae6c483af8",
}


def variants(name: str):
    raws = [name, name.lower(), name.replace("\\", "/")]
    base = name.replace("\\", "/")
    raws.append(base.rsplit("/", 1)[-1])
    raws.append(base.replace(".ab", ""))
    out = []
    for s in raws:
        out.append(s)
        out.append(s.encode("utf-8"))
        out.append(s.encode("utf-16-le"))
    return out


def main() -> None:
    data = brotli.decompress(SRC.read_bytes())
    r = R(data)
    r.u32()
    r.ustr_len()
    r.u32()
    r.ustr_len()
    r.ustr_len()
    asset_size = r.i32()
    r.pos += asset_size
    bundle_size = r.i32()
    r.pos += bundle_size
    bundle_array = r.pos + 4
    r.pos = bundle_array
    # data_addr is after the array; recompute the same way as scan_wpn_mesh
    r2 = R(data)
    r2.u32(); r2.ustr_len(); r2.u32(); r2.ustr_len(); r2.ustr_len()
    asset_size = r2.i32()
    r2.pos += asset_size
    r2.i32()
    bundle_size = r2.i32() if False else None
    # restart cleanly
    r = R(data)
    assert r.u32() == HEAD1
    r.ustr_len()
    assert r.u32() == HEAD2
    r.ustr_len()
    r.ustr_len()
    asset_size = r.i32()
    r.pos += asset_size
    bundle_size = r.i32()
    r.pos += bundle_size
    bundle_array_size = r.i32()
    bundle_array = r.pos
    r.pos += bundle_array_size
    data_addr = r.pos + 4
    r.pos = bundle_array
    n = r.i32()
    print("bundles", n)
    hits = []
    for i in range(n):
        r.i32()
        name_off = r.i32()
        r.i32(); r.i32(); r.i32(); r.i32()
        r.i64(); r.i64(); r.i32(); r.i32()
        name = ustr_at(data, data_addr, name_off)
        low = name.lower()
        if "69d29afb" in low or "8fcdd934" in low:
            hits.append(("substr", name))
        for blob in variants(name):
            raw = blob if isinstance(blob, bytes) else blob.encode("utf-8")
            digest = hashlib.md5(raw).hexdigest()
            if digest in WANT:
                hits.append((digest, name, blob if isinstance(blob, str) else blob[:40]))
    print("hits", len(hits))
    for h in hits[:30]:
        print(h)


if __name__ == "__main__":
    main()
