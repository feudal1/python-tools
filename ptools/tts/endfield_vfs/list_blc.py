"""解密终末地 .blc 索引并打印文件表，不抽出 chk 里的数据。"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# unpack.py 顶上 import Crypto，这里只复用解析器，先塞一个空模块避免装库。
import types

crypto = types.ModuleType("Crypto")
cipher = types.ModuleType("Crypto.Cipher")
crypto.Cipher = cipher
sys.modules["Crypto"] = crypto
sys.modules["Crypto.Cipher"] = cipher


class _ChaCha20:
    def __init__(self, *a, **k):
        raise RuntimeError("list_blc 不用 ChaCha20 类")


cipher.ChaCha20 = _ChaCha20

from unpack import GLOBAL_KEY, parse_blc_content  # noqa: E402


def _rotl(v, n):
    return ((v << n) | (v >> (32 - n))) & 0xFFFFFFFF


def _qr(s, a, b, c, d):
    s[a] = (s[a] + s[b]) & 0xFFFFFFFF
    s[d] ^= s[a]
    s[d] = _rotl(s[d], 16)
    s[c] = (s[c] + s[d]) & 0xFFFFFFFF
    s[b] ^= s[c]
    s[b] = _rotl(s[b], 12)
    s[a] = (s[a] + s[b]) & 0xFFFFFFFF
    s[d] ^= s[a]
    s[d] = _rotl(s[d], 8)
    s[c] = (s[c] + s[d]) & 0xFFFFFFFF
    s[b] ^= s[c]
    s[b] = _rotl(s[b], 7)


def _block(key: bytes, nonce: bytes, counter: int) -> bytes:
    state = list(struct.unpack("<4I", b"expand 32-byte k"))
    state += list(struct.unpack("<8I", key))
    state.append(counter & 0xFFFFFFFF)
    state += list(struct.unpack("<3I", nonce))
    w = state[:]
    for _ in range(10):
        _qr(w, 0, 4, 8, 12)
        _qr(w, 1, 5, 9, 13)
        _qr(w, 2, 6, 10, 14)
        _qr(w, 3, 7, 11, 15)
        _qr(w, 0, 5, 10, 15)
        _qr(w, 1, 6, 11, 12)
        _qr(w, 2, 7, 8, 13)
        _qr(w, 3, 4, 9, 14)
    out = bytearray()
    for i in range(16):
        out += struct.pack("<I", (w[i] + state[i]) & 0xFFFFFFFF)
    return bytes(out)


def chacha20(data: bytes, key: bytes, nonce: bytes, counter: int = 1) -> bytes:
    out = bytearray()
    for i in range(0, len(data), 64):
        block = _block(key, nonce, counter + i // 64)
        chunk = data[i : i + 64]
        out += bytes(a ^ b for a, b in zip(chunk, block))
    return bytes(out)


def main():
    blc = Path(sys.argv[1])
    raw = blc.read_bytes()
    plain = chacha20(raw[12:], GLOBAL_KEY, raw[:12], 1)
    version = struct.unpack_from("<i", plain, 0)[0]
    # 现行包在 version 和组名之间多了 4 字节，旧解析器会把组名长度读飞。
    if version >= 4:
        plain = plain[:4] + plain[8:]
    pkg = parse_blc_content(plain, str(blc.parent))
    print(f"group={pkg.group_name} version={pkg.version} files={len(pkg.files)}")
    for f in pkg.files:
        print(f"{f.length:12}  enc={int(f.b_use_encrypt)}  {f.chk_md5_name}  {f.file_name}")


if __name__ == "__main__":
    main()
