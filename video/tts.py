"""Voice-over for the demo video with Kokoro-82M (open-weight neural TTS, Apache-2.0, runs locally).

Reads narration.json and writes out/vo/<scene>.wav. [[slnc N]] marks in each scene's `speak`
text become N ms of silence; everything else is spoken. No network use except the one-time
model download (≈340 MB into video/.models/, gitignored).

  video/.tts/bin/python video/tts.py            # all scenes
  video/.tts/bin/python video/tts.py --sample   # one line per candidate voice → out/voices/
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

DIR = Path(__file__).resolve().parent
MODELS = DIR / ".models"
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
SR = 24000


def model() -> Kokoro:
    MODELS.mkdir(exist_ok=True)
    for f in FILES:
        if not (MODELS / f).exists():
            print(f"downloading {f} …", file=sys.stderr)
            urllib.request.urlretrieve(RELEASE + f, MODELS / f)
    return Kokoro(str(MODELS / FILES[0]), str(MODELS / FILES[1]))


def speak(k: Kokoro, text: str, voice: str, speed: float) -> np.ndarray:
    parts = re.split(r"\[\[slnc (\d+)\]\]", text)
    out = []
    for i, p in enumerate(parts):
        if i % 2:  # captured silence length
            out.append(np.zeros(int(SR * int(p) / 1000), dtype=np.float32))
        elif p.strip():
            audio, sr = k.create(p.strip(), voice=voice, speed=speed, lang="en-us")
            assert sr == SR
            out.append(audio.astype(np.float32))
    return np.concatenate(out)


def main() -> None:
    n = json.loads((DIR / "narration.json").read_text())
    k = model()
    if "--sample" in sys.argv:
        d = DIR / "out" / "voices"
        d.mkdir(parents=True, exist_ok=True)
        line = n["scenes"][3]["speak"]
        for v in ("af_heart", "af_bella", "am_michael", "am_fenrir", "bm_george", "bf_emma"):
            sf.write(d / f"{v}.wav", speak(k, line, v, n["speed"]), SR)
            print(d / f"{v}.wav")
        return
    d = DIR / "out" / "vo"
    d.mkdir(parents=True, exist_ok=True)
    for s in n["scenes"]:
        audio = speak(k, s["speak"], n["voice"], n["speed"])
        sf.write(d / f"{s['id']}.wav", audio, SR)
        print(f"{s['id']:<15} {len(audio) / SR:6.2f}s")


if __name__ == "__main__":
    main()
