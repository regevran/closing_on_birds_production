#!/usr/bin/env python3
"""Find speech in speaker tracks that the ASR did not transcribe and emit "..." placeholders.

For each (speaker, wav, words.json) track: Silero VAD finds speech; runs of speech not
covered by any word (tolerance TOL around word edges, minimum length MIN_DUR) become
placeholder tokens. Rescript shows "..." as a filler placeholder (deleting it cuts that
audio) and "Remove fillers" cuts it.

Generic version for any production:
  uv run --python 3.12 --with faster-whisper python insert_placeholders.py \
    --track Ran ran.wav ran.ivrit_words.json \
    --track Meidad meidad.wav meidad.ivrit_words.json \
    --out placeholders.json

(--track takes three arguments in this order: SPEAKER WAV WORDS_JSON.)
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from faster_whisper.vad import VadOptions, get_speech_timestamps

SR = 16000
HERE = Path.cwd()


def decode(path):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        check=True, capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32)


def uncovered(speech, words, tol):
    cover = sorted((w["start"] - tol, w["end"] + tol) for w in words)
    out = []
    for seg in speech:
        pieces = [(seg["start"], seg["end"])]
        for cs, ce in cover:
            nxt = []
            for a, b in pieces:
                if ce <= a or cs >= b:
                    nxt.append((a, b))
                else:
                    if cs > a:
                        nxt.append((a, min(cs, b)))
                    if ce < b:
                        nxt.append((max(ce, a), b))
            pieces = nxt
        out.extend((a, b) for a, b in pieces if b - a > 0)
    out.sort()
    merged = []
    for a, b in out:
        if merged and a - merged[-1][1] < 0.05:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return merged


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--track", nargs=3, action="append", required=True,
                metavar=("SPEAKER", "WAV", "WORDS_JSON"),
                help="one speaker track: speaker name, audio file, ivrit.ai raw words json")
ap.add_argument("--out", default="placeholders.json")
ap.add_argument("--min-dur", type=float, default=0.3, help="min uncovered speech seconds (default 0.3)")
ap.add_argument("--tol", type=float, default=0.12, help="tolerance around word edges (default 0.12)")
a = ap.parse_args()

placeholders = []
for speaker, wav, words_json in a.track:
    audio = decode(wav)
    speech = get_speech_timestamps(audio, VadOptions(
        threshold=0.5, min_speech_duration_ms=100, min_silence_duration_ms=500, speech_pad_ms=200,
    ))
    speech = [{"start": s["start"] / SR, "end": s["end"] / SR} for s in speech]
    words = json.loads(Path(words_json).read_text(encoding="utf-8"))["words"]
    runs = uncovered(speech, words, a.tol)
    runs = [(x, y) for x, y in runs if y - x >= a.min_dur]
    print(f"{speaker}: VAD speech {sum(s['end']-s['start'] for s in speech):.1f}s, "
          f"words {len(words)}, uncovered runs >= {a.min_dur}s: {len(runs)} "
          f"({sum(y-x for x,y in runs):.1f}s)")
    for x, y in runs:
        placeholders.append({"speaker": speaker, "start": round(x, 2), "end": round(y, 2)})

placeholders.sort(key=lambda p: (p["start"], p["end"]))
out = Path(a.out)
out.write_text(json.dumps({"min_duration_s": a.min_dur, "tolerance_s": a.tol,
                           "placeholders": placeholders}, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"wrote {out}: {len(placeholders)} placeholders "
      f"({sum(p['end']-p['start'] for p in placeholders):.1f}s)")
