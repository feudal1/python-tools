"""试压缩，看剑的包是不是压过的 Unity 包。"""
from pathlib import Path

raw = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\wpn_sword_0003.ab").read_bytes()

import brotli

for start in (0, 4, 8, 16):
    try:
        out = brotli.decompress(raw[start:])
        print("brotli", start, len(out), out[:12])
    except Exception as e:
        print("brotli", start, type(e).__name__)

try:
    import lz4.block as lz4b
except Exception as e:
    print("no lz4", e)
else:
    for start in (0, 4, 8):
        for size in (4096, 8192, 65536, 1 << 20):
            try:
                out = lz4b.decompress(raw[start:], uncompressed_size=size)
                print("lz4", start, size, out[:12])
                break
            except Exception:
                pass
        else:
            print("lz4 fail", start)
