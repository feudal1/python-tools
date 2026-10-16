"""抽出一把剑的 prefab 包，看里面是不是能读的模型。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_weapon_table import decrypt_blc, parse

BLC = Path(r"E:\Arknights Endfield\Endfield_Data\StreamingAssets\VFS\7064D8E2\7064D8E2.blc")
NAME = "Data/Bundles/Windows/main/6cf039137eb19980d98c5bcf.ab"
OUT = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\wpn_sword_0003.ab")


def main() -> None:
    pkg = parse(decrypt_blc(BLC.read_bytes()), str(BLC.parent))
    print("files", len(pkg.files), "group", pkg.group_name)
    target = next(f for f in pkg.files if f.file_name.replace("\\", "/").lower().endswith("6cf039137eb19980d98c5bcf.ab"))
    print("len", target.length, "enc", target.b_use_encrypt, "off", target.offset)
    chk = BLC.parent / f"{target.chk_md5_name}.chk"
    print("chk", chk.name, chk.stat().st_size)
    with chk.open("rb") as fh:
        fh.seek(target.offset)
        raw = fh.read(target.length)
    OUT.write_bytes(raw)
    print("head", raw[:32])
    print("unity", raw.find(b"UnityFS"), "fbx", raw.find(b"Kaydara"))


if __name__ == "__main__":
    main()
