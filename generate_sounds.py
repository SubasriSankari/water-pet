"""
generate_sounds.py — builds the app's sound effects from pure math.
No recordings, no copyright, no dependencies beyond the stdlib.

  sounds/drop.wav    soft water "bloop" (pet appears)
  sounds/splash.wav  short splash (pet clicked)

Run:  py generate_sounds.py
"""

import math
import random
import struct
import wave
from pathlib import Path

RATE = 22050          # samples per second
VOL = 0.70            # master volume (0..1) — runtime VOLUME scales it down


def write_wav(path: Path, samples: list[float]):
    path.parent.mkdir(exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)                    # 16-bit
        w.setframerate(RATE)
        frames = b"".join(
            struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32767))
            for s in samples
        )
        w.writeframes(frames)
    print("wrote", path)


def drop() -> list[float]:
    """Water droplet 'bloop': a quick upward pitch chirp with fast decay."""
    dur = 0.22
    n = int(RATE * dur)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / n
        freq = 280 + 620 * (t ** 1.6)        # 280 Hz -> 900 Hz, late rise
        phase += 2 * math.pi * freq / RATE
        env = math.exp(-6.5 * t)             # fast exponential fade
        out.append(VOL * env * math.sin(phase))
    return out


def splash() -> list[float]:
    """Splash: a noise burst, low-passed for a watery feel, fast decay,
    with a tiny initial 'slap' transient."""
    dur = 0.4
    n = int(RATE * dur)
    rng = random.Random(7)                   # deterministic output
    out, prev = [], 0.0
    for i in range(n):
        t = i / n
        noise = rng.uniform(-1, 1)
        prev = prev * 0.82 + noise * 0.18    # one-pole low-pass
        env = math.exp(-9.0 * t)
        slap = math.exp(-80.0 * t) * 0.8     # initial impact
        out.append(VOL * (prev * 3.0 * env + slap * noise * 0.4))
    return out


if __name__ == "__main__":
    base = Path(__file__).parent / "sounds"
    write_wav(base / "drop.wav", drop())
    write_wav(base / "splash.wav", splash())
