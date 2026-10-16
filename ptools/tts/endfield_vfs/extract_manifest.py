"""解开 manifest.hgmmap，找出武器 prefab 落在哪个资源包。"""
import struct
import sys
from pathlib import Path

from Crypto.Cipher import ChaCha20

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_weapon_table import decrypt_blc, parse
from unpack import GLOBAL_KEY

BLC = Path(r"E:\Arknights Endfield\Endfield_Data\StreamingAssets\VFS\1CDDBF1F\1CDDBF1F.blc")
OUT = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg")


def main() -> None:
    pkg = parse(decrypt_blc(BLC.read_bytes()), str(BLC.parent))
    f = pkg.files[0]
    raw = (BLC.parent / f"{f.chk_md5_name}.chk").read_bytes()[f.offset : f.offset + f.length]
    print("raw", len(raw), raw[:8])
    seed = f.iv_seed & 0xFFFFFFFFFFFFFFFF
    nonce = struct.pack("<I", 3) + struct.pack("<Q", seed)
    c = ChaCha20.new(key=GLOBAL_KEY, nonce=nonce)
    c.seek(64)
    data = c.decrypt(raw)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "manifest.hgmmap"
    path.write_bytes(data)
    print("dec", data[:16], "wrote", path)


if __name__ == "__main__":
    main()
