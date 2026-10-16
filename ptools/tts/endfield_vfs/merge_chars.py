"""把角色 lod0 网格合成一个 obj，放进终末地模型库。"""
from pathlib import Path

SRC = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg")
ROOT = Path(r"C:\my_data\endfield_mods\models")
JOBS = (
    (SRC / "si_out" / "Mesh", ROOT / "祀·游戏模型" / "祀.obj"),
    (SRC / "typhoea_out" / "Mesh", ROOT / "提弗洛斯·游戏模型" / "提弗洛斯.obj"),
)


def keep(name: str) -> bool:
    low = name.lower()
    if not low.endswith("_lod0.obj"):
        return False
    if "vfx" in low or "hairshadow" in low:
        return False
    return True


def merge(src: Path, dest: Path) -> None:
    files = sorted(p for p in src.glob("*.obj") if keep(p.name))
    dest.parent.mkdir(parents=True, exist_ok=True)
    offset = 0
    lines = ["# endfield lod0"]
    for path in files:
        verts = 0
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if raw.startswith("v "):
                lines.append(raw)
                verts += 1
            elif raw.startswith("f "):
                parts = []
                for corner in raw.split()[1:]:
                    idx = int(corner.split("/")[0])
                    parts.append(str(idx + offset))
                lines.append("f " + " ".join(parts))
        offset += verts
        print(f"  {path.name} verts={verts}")
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", dest, "lines", len(lines))


def main() -> None:
    for src, dest in JOBS:
        print(src)
        merge(src, dest)


if __name__ == "__main__":
    main()
