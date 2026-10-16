"""按文件记录末尾多出来的 4 字节重读 TableCfg，抽出武器表和人物表。"""
import struct
import sys
from pathlib import Path

from Crypto.Cipher import ChaCha20

sys.path.insert(0, str(Path(__file__).resolve().parent))
from unpack import GLOBAL_KEY, BinaryReader, VFSFile, VFSPackage, decrypt_chk_data

BLC = Path(r"E:\Arknights Endfield\Endfield_Data\StreamingAssets\VFS\42A8FCA6\42A8FCA6.blc")
OUT = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg")


def decrypt_blc(raw: bytes) -> bytes:
    c = ChaCha20.new(key=GLOBAL_KEY, nonce=raw[:12])
    c.seek(64)
    return c.decrypt(raw[12:])


def parse(data: bytes, blc_dir: str) -> VFSPackage:
    reader = BinaryReader(data)
    pkg = VFSPackage()
    pkg.base_dir = blc_dir
    pkg.version = reader.read_int32()
    if pkg.version >= 4:
        reader.read_bytes(4)
    pkg.group_name = reader.read_string()
    reader.read_bytes(4)
    reader.read_bytes(4)
    reader.read_int32()
    reader.read_int64()
    reader.read_byte()
    chunk_count = reader.read_int32()
    for _ in range(chunk_count):
        chk_md5 = reader.read_uint128_hex()
        reader.read_bytes(16)
        reader.read_int64()
        reader.read_byte()
        reader.read_int32()  # 现行包在 file_count 前多一个 int32
        file_count = reader.read_int32()
        for _ in range(file_count):
            f = VFSFile()
            f.chk_md5_name = chk_md5
            f.file_name = reader.read_string()
            reader.read_bytes(8)
            reader.read_bytes(32)
            f.offset = reader.read_int64()
            f.length = reader.read_int64()
            reader.read_byte()
            f.b_use_encrypt = reader.read_bool()
            f.iv_seed = reader.read_int64() if f.b_use_encrypt else 0
            reader.read_int32()  # 每条记录末尾多 4 字节
            pkg.files.append(f)
    pkg.tail = reader.length - reader.offset
    return pkg


def main() -> None:
    plain = decrypt_blc(BLC.read_bytes())
    pkg = parse(plain, str(BLC.parent))
    print(pkg.group_name, "files", len(pkg.files), "ver", pkg.version, "tail", pkg.tail)
    print("first", pkg.files[0].file_name)
    print("last", pkg.files[-1].file_name)
    want = [f for f in pkg.files if "WeaponBasic" in f.file_name or "Character" in f.file_name and "Table" in f.file_name]
    for f in pkg.files:
        if any(k in f.file_name for k in ("WeaponBasicTable", "CharacterTable", "CharInfoTable", "WeaponTable")):
            print(f"{f.length:8} enc={int(f.b_use_encrypt)} {f.file_name}")
            want.append(f)
    # 先只抽武器基础表，看里面有没有模型路径
    target = next(f for f in pkg.files if f.file_name.endswith("WeaponBasicTable.bytes"))
    chk = BLC.parent / f"{target.chk_md5_name}.chk"
    if not chk.exists():
        chk = BLC.parent / f"{target.chk_md5_name.lower()}.chk"
    print("chk", chk.name, chk.exists(), chk.stat().st_size if chk.exists() else 0)
    data = chk.read_bytes()[target.offset : target.offset + target.length]
    if target.b_use_encrypt:
        seed = target.iv_seed & 0xFFFFFFFFFFFFFFFF
        nonce = struct.pack("<I", pkg.version) + struct.pack("<Q", seed)
        c = ChaCha20.new(key=GLOBAL_KEY, nonce=nonce)
        c.seek(64)
        data = c.decrypt(data)
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / "WeaponBasicTable.bytes"
    out.write_bytes(data)
    print("wrote", out, len(data), data[:32])
    import re
    strs = re.findall(rb"[\x20-\x7e]{6,}", data)
    print("strings", len(strs))
    for s in strs[:30]:
        print(s.decode()[:120])


if __name__ == "__main__":
    main()
