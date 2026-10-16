"""在清单里找文件头，确认是哪一种压缩。"""
from pathlib import Path

p = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\manifest.hgmmap")
data = p.read_bytes()
print("len", len(data))
for magic, name in (
    (b"\x11\xff\x11\xff", "HEAD1"),
    (b"UnityFS", "UnityFS"),
    (b"\x1f\x8b", "gzip"),
):
    print(name, data.find(magic))

import brotli

for start in (0, 4, 8, 12, 16):
    try:
        out = brotli.decompress(data[start:])
        print("brotli", start, len(out), out[:16])
        break
    except Exception as e:
        print("brotli", start, type(e).__name__)
