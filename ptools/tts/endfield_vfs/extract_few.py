"""从 Bundle 组里按文件名抽出几把武器和两个人物包。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_weapon_table import decrypt_blc, parse

BLC = Path(r"E:\Arknights Endfield\Endfield_Data\StreamingAssets\VFS\7064D8E2\7064D8E2.blc")
OUT = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\bundles")
NAMES = {
    "6cf039137eb19980d98c5bcf.ab": "wpn_sword_0003.ab",
    "2859a4b106124689d2712ff2.ab": "wpn_lance_0003.ab",
    "06cb8c8ba03367b409a06237.ab": "wpn_claym_0003.ab",
    "fbdc5919d95a2dc3943ce34b.ab": "wpn_pistol_0001.ab",
    "9e412ddfc434a71dcf834d6e.ab": "si_body.ab",
    "9d16a8bf44730d81348ac3e2.ab": "typhoea_body.ab",
}


def main() -> None:
    pkg = parse(decrypt_blc(BLC.read_bytes()), str(BLC.parent))
    by_tail = {}
    for f in pkg.files:
        name = f.file_name.replace("\\", "/").lower()
        by_tail[name.rsplit("/", 1)[-1]] = f
    OUT.mkdir(parents=True, exist_ok=True)
    for key, out_name in NAMES.items():
        target = by_tail.get(key)
        if target is None:
            print("missing", key)
            continue
        chk = BLC.parent / f"{target.chk_md5_name}.chk"
        if not chk.exists():
            chk = BLC.parent / f"{target.chk_md5_name.lower()}.chk"
        print(f"{out_name} len={target.length} enc={int(target.b_use_encrypt)} chk={chk.name}")
        with chk.open("rb") as fh:
            fh.seek(target.offset)
            raw = fh.read(target.length)
        if len(raw) != target.length:
            raise SystemExit(f"short read {out_name}")
        (OUT / out_name).write_bytes(raw)
        print("  wrote", len(raw), "head", raw[:16].hex())


if __name__ == "__main__":
    main()
