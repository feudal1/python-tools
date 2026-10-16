"""抽出体积够大的武器 prefab 包（里面带着网格），导出 lod0。"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_weapon_table import decrypt_blc, parse

BLC = Path(r"E:\Arknights Endfield\Endfield_Data\StreamingAssets\VFS\7064D8E2\7064D8E2.blc")
SCAN = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\wpn_meshes.txt")
OUT = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\bundles")
CLI = Path(r"C:\Users\Administrator\.cache\EndfieldStudio-main\AnimeStudio.CLI\bin\Release\net9.0-windows\AnimeStudio.CLI.exe")
MESH_OUT = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\weapon_mesh")


def main() -> None:
    bundles = []
    for line in SCAN.read_text(encoding="utf-8").splitlines():
        size, bname, path = line.split("\t", 2)
        if "/prefabs/weapons/wpn_" not in path or not path.endswith(".prefab"):
            continue
        bundles.append((path, bname))
    print("prefabs", len(bundles))
    pkg = parse(decrypt_blc(BLC.read_bytes()), str(BLC.parent))
    by_tail = {}
    for f in pkg.files:
        by_tail[f.file_name.replace("\\", "/").lower().rsplit("/", 1)[-1]] = f
    OUT.mkdir(parents=True, exist_ok=True)
    picked = []
    for path, bname in bundles:
        tail = bname.rsplit("/", 1)[-1].lower()
        target = by_tail.get(tail)
        if target is None or target.length < 80_000:
            continue
        stem = path.rsplit("/", 1)[-1].replace(".prefab", "")
        picked.append((stem, target, tail))
    picked.sort(key=lambda x: -x[1].length)
    print("large", len(picked))
    for stem, target, tail in picked[:12]:
        print(f"{target.length:8} {stem} {tail}")
        chk = BLC.parent / f"{target.chk_md5_name}.chk"
        if not chk.exists():
            chk = BLC.parent / f"{target.chk_md5_name.lower()}.chk"
        raw_path = OUT / f"{stem}.ab"
        if not raw_path.exists() or raw_path.stat().st_size != target.length:
            with chk.open("rb") as fh:
                fh.seek(target.offset)
                raw_path.write_bytes(fh.read(target.length))
        dest = MESH_OUT / stem
        dest.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [str(CLI), "--game", "ArknightsEndfield", "--types", "Mesh", "--names", "lod0",
             "--unity_version", "2021.3.34f5", str(raw_path), str(dest)],
            check=False,
        )


if __name__ == "__main__":
    main()
