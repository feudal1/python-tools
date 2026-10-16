"""用这条记录上的哈希当密钥，试着把剑的包解成 UnityFS。"""
import struct
from pathlib import Path

from Crypto.Cipher import ChaCha20

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_weapon_table import decrypt_blc
from unpack import GLOBAL_KEY

BLC = Path(r"E:\Arknights Endfield\Endfield_Data\StreamingAssets\VFS\7064D8E2\7064D8E2.blc")
AB = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\wpn_sword_0003.ab").read_bytes()
NAME = b"6cf039137eb19980d98c5bcf.ab"


def main() -> None:
    plain = decrypt_blc(BLC.read_bytes())
    i = plain.find(NAME)
    print("name at", i)
    rec = plain[i + len(NAME) : i + len(NAME) + 64]
    print(rec[:48].hex())
    name_hash = rec[:8]
    md5a = rec[8:24]
    md5b = rec[24:40]
    offset = struct.unpack_from("<q", rec, 40)[0]
    length = struct.unpack_from("<q", rec, 48)[0]
    print("off", offset, "len", length)
    candidates = {
        "hash8": name_hash,
        "md5a8": md5a[:8],
        "md5a12": md5a[:12],
        "md5b8": md5b[:8],
        "md5b12": md5b[:12],
    }
    for name, nonce in candidates.items():
        for counter in (0, 1):
            try:
                c = ChaCha20.new(key=GLOBAL_KEY, nonce=nonce)
            except Exception as e:
                print(name, "bad nonce", e)
                break
            if counter:
                c.seek(64)
            out = c.decrypt(AB[:16])
            mark = "YES" if out.startswith(b"UnityFS") or out.startswith(b"Unity") else ""
            print(name, "c", counter, out[:12], mark)


if __name__ == "__main__":
    main()
