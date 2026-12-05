"""PCM16 audio framing utilities (16 kHz mic input, 24 kHz Gemini Live output)."""
import math
import struct

INPUT_SAMPLE_RATE = 16000
OUTPUT_SAMPLE_RATE = 24000
BYTES_PER_SAMPLE = 2


def pcm16_rms(pcm_bytes: bytes) -> float:
    """Compute root-mean-square amplitude of mono PCM16 little-endian audio (0..32768)."""
    if len(pcm_bytes) < 2:
        return 0.0
    count = len(pcm_bytes) // 2
    samples = struct.unpack(f"<{count}h", pcm_bytes[: count * 2])
    mean_sq = sum(s * s for s in samples) / count
    return math.sqrt(mean_sq)


def chunk_pcm(pcm_bytes: bytes, *, chunk_ms: int = 100, sample_rate: int = INPUT_SAMPLE_RATE) -> list[bytes]:
    """Split raw PCM16 audio into fixed-duration chunks."""
    bytes_per_chunk = int(sample_rate * (chunk_ms / 1000.0)) * BYTES_PER_SAMPLE
    if bytes_per_chunk <= 0:
        return [pcm_bytes]
    return [pcm_bytes[i : i + bytes_per_chunk] for i in range(0, len(pcm_bytes), bytes_per_chunk)]


def generate_silence_pcm(*, duration_ms: int = 200, sample_rate: int = OUTPUT_SAMPLE_RATE) -> bytes:
    """Generate silent PCM16 mono bytes."""
    num_samples = int(sample_rate * (duration_ms / 1000.0))
    return b"\x00\x00" * num_samples


def generate_tone_pcm(
    *,
    freq_hz: float = 440.0,
    duration_ms: int = 120,
    sample_rate: int = OUTPUT_SAMPLE_RATE,
    amplitude: int = 6000,
) -> bytes:
    """Generate a synthetic sine-wave PCM16 tone for headless/test audio responses."""
    num_samples = int(sample_rate * (duration_ms / 1000.0))
    samples = [
        int(amplitude * math.sin(2.0 * math.pi * freq_hz * i / sample_rate))
        for i in range(num_samples)
    ]
    return struct.pack(f"<{num_samples}h", *samples)
