"""列出 BundleManifest 里的文件，并试着把清单解成能读的包名。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_weapon_table import decrypt_blc, parse

BLC = Path(r"E:\Arknights Endfield\Endfield_Data\StreamingAssets\VFS\1CDDBF1F\1CDDBF1F.blc")


def main() -> None:
    pkg = parse(decrypt_blc(BLC.read_bytes()), str(BLC.parent))
    print(pkg.group_name, len(pkg.files), "tail", pkg.tail)
    for f in pkg.files:
        print(f"{f.length:10} enc={int(f.b_use_encrypt)} {f.chk_md5_name} {f.file_name}")


if __name__ == "__main__":
    main()
