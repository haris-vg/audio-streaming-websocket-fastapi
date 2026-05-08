import base64
import struct


def make_silent_wav(duration_ms: int = 200, sample_rate: int = 22050) -> bytes:
    num_samples = int(sample_rate * duration_ms / 1000)
    data_size = num_samples * 2  # 16-bit = 2 bytes per sample
    byte_rate = sample_rate * 2
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,           # Subchunk1Size (PCM)
        1,            # AudioFormat (PCM = 1)
        1,            # NumChannels (mono)
        sample_rate,
        byte_rate,
        2,            # BlockAlign
        16,           # BitsPerSample
        b"data",
        data_size,
    )
    return header + b"\x00\x00" * num_samples


def make_audio_chunk(duration_ms: int = 200) -> str:
    return base64.b64encode(make_silent_wav(duration_ms)).decode("utf-8")
