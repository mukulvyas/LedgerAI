"""Mix clean 16kHz PCM16 speech WAVs with realistic mandi noise at clean/15/10/5/0 dB SNR."""
import math
from pathlib import Path
import random
import struct
import wave

SAMPLE_RATE = 16000


def ensure_mandi_noise_wav(noise_path: Path, duration_s: float = 6.0) -> Path:
    """Create procedural CC0 mandi background noise (traffic + chatter + scale beep)."""
    if noise_path.exists():
        return noise_path
    noise_path.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)
    n = int(SAMPLE_RATE * duration_s)
    samples: list[int] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        rumble = 2200.0 * math.sin(2.0 * math.pi * 85.0 * t)
        chatter = 1800.0 * rng.uniform(-1.0, 1.0)
        beep = 3000.0 * math.sin(2.0 * math.pi * 1200.0 * t) if int(t * 2) % 5 == 0 else 0.0
        val = int(max(-32767, min(32767, rumble + chatter + beep)))
        samples.append(val)
    with wave.open(str(noise_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return noise_path


def _read_pcm16(path: Path) -> list[int]:
    with wave.open(str(path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    count = len(raw) // 2
    return list(struct.unpack(f"<{count}h", raw[: count * 2]))


def mix_at_snr(clean_wav: Path, noise_wav: Path, snr_db: float, out_wav: Path) -> Path:
    """Mix `clean_wav` and `noise_wav` at target SNR (dB) and write 16kHz PCM16 WAV."""
    sig = _read_pcm16(clean_wav)
    noise = _read_pcm16(noise_wav)
    if not sig or not noise:
        raise ValueError("Empty WAV input")

    sig_rms = math.sqrt(sum(s * s for s in sig) / len(sig)) or 1.0
    noise_slice = [noise[i % len(noise)] for i in range(len(sig))]
    noise_rms = math.sqrt(sum(n * n for n in noise_slice) / len(noise_slice)) or 1.0

    target_noise_rms = sig_rms / (10.0 ** (snr_db / 20.0))
    gain = target_noise_rms / noise_rms

    mixed = [
        max(-32767, min(32767, int(sig[i] + gain * noise_slice[i])))
        for i in range(len(sig))
    ]
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(struct.pack(f"<{len(mixed)}h", *mixed))
    return out_wav
