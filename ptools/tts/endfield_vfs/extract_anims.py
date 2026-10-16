"""抽出几段角色动作包。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_weapon_table import decrypt_blc, parse

BLC = Path(r"E:\Arknights Endfield\Endfield_Data\StreamingAssets\VFS\7064D8E2\7064D8E2.blc")
OUT = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\anim_ab")
NAMES = {
    "0e89fba4fe1a28327bc43337.ab": "si_idle.ab",
    "a6a940b7d4afcfc5415bd31a.ab": "si_walk.ab",
    "2db3b13d29cbc07c818662e3.ab": "ty_idle.ab",
    "f628f2a5cb17d3a5e61b407f.ab": "ty_walk.ab",
    "bb9c2b4bf527e528694c0ba1.ab": "ty_attack.ab",
}


def main() -> None:
    pkg = parse(decrypt_blc(BLC.read_bytes()), str(BLC.parent))
    by_tail = {f.file_name.replace("\\", "/").lower().rsplit("/", 1)[-1]: f for f in pkg.files}
    OUT.mkdir(parents=True, exist_ok=True)
    for key, out_name in NAMES.items():
        target = by_tail.get(key)
        if target is None:
            print("missing", key)
            continue
        chk = BLC.parent / f"{target.chk_md5_name}.chk"
        if not chk.exists():
            chk = BLC.parent / f"{target.chk_md5_name.lower()}.chk"
        with chk.open("rb") as fh:
            fh.seek(target.offset)
            raw = fh.read(target.length)
        (OUT / out_name).write_bytes(raw)
        print(out_name, len(raw))


if __name__ == "__main__":
    main()
