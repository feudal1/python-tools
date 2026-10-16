"""看剑的资源包是不是用固定乱序盖住的 UnityFS。"""
from pathlib import Path

raw = Path(r"E:\code\python-tools\ptools\tts\endfield_vfs\tablecfg\wpn_sword_0003.ab").read_bytes()
print("len", len(raw))
magic = b"UnityFS\x00"
ks = bytes(a ^ b for a, b in zip(raw, magic))
print("xor key", ks.hex())
# 如果密钥很短，用它解出后面会冒出可读字
for keylen in (4, 8, 16):
    key = ks[:keylen]
    out = bytes(b ^ key[i % keylen] for i, b in enumerate(raw[:64]))
    print(keylen, out[:32])

key = b"Assets/Beyond/DynamicAssets/Gameplay/UI/Fonts/"
out = bytes((b - key[i % len(key)]) & 0xFF for i, b in enumerate(raw[:48]))
print("sub", out)
out = bytes((b ^ key[i % len(key)]) for i, b in enumerate(raw[:48]))
print("xorpath", out)
