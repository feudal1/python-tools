"""把韩语佩丽卡原声人声主体抬高 6 dB，峰值软限制在 -1 dBFS，供声码器重训。"""
import numpy as np
import soundfile as sf
from pathlib import Path

SRC = Path(r"E:\code\python-tools\ptools\tts\perlica_train\5-wav32k")
DST = Path(r"E:\code\python-tools\ptools\tts\perlica_loud_ft\5-wav32k")
GAIN_DB = 6.0
CEIL = 10 ** (-1 / 20)


def boost(audio: np.ndarray) -> np.ndarray:
    y = audio * (10 ** (GAIN_DB / 20))
    knee = 0.7 * CEIL
    span = CEIL - knee
    ax = np.abs(y)
    out = y.copy()
    over = ax > knee
    if np.any(over):
        sign = np.sign(y[over])
        out[over] = sign * (knee + span * np.tanh((ax[over] - knee) / span))
    return out.astype(np.float32)


def main():
    DST.mkdir(parents=True, exist_ok=True)
    rms_in = []
    rms_out = []
    for src in sorted(SRC.glob("*.wav")):
        audio, sr = sf.read(src, dtype="float32")
        if audio.ndim > 1:
            audio = audio.mean(1)
        louder = boost(audio)
        sf.write(DST / src.name, louder, sr, subtype="PCM_16")
        rms_in.append(float(np.sqrt(np.mean(audio ** 2))))
        rms_out.append(float(np.sqrt(np.mean(louder ** 2))))
    rms_in = np.array(rms_in)
    rms_out = np.array(rms_out)
    print(
        f"clips {len(rms_in)}  rms {20 * np.log10(np.median(rms_in)):.1f} -> {20 * np.log10(np.median(rms_out)):.1f} dBFS",
        flush=True,
    )


if __name__ == "__main__":
    main()
