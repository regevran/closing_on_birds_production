#!/usr/bin/env python3
"""Transcribe one speaker track with the ivrit.ai Whisper model (faster-whisper, CPU).

Outputs:
  --out-words : raw segments + word-level timings (JSON, ivrit.ai output as returned)
  --out-txt   : readable timestamped text (for human review)
Nothing is edited or re-written here: word text/timings come straight from the model.
"""
import argparse
import json
import subprocess

import numpy as np
from faster_whisper import WhisperModel


def decode_audio(path, sr=16000):
    """Decode to 16 kHz mono float32 with ffmpeg (avoids PyAV version issues)."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"],
        check=True, capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32)

ap = argparse.ArgumentParser()
ap.add_argument("--audio", required=True)
ap.add_argument("--speaker", required=True)
ap.add_argument("--model", default="ivrit-ai/whisper-large-v3-turbo-ct2")
ap.add_argument("--out-words", required=True)
ap.add_argument("--out-txt", required=True)
ap.add_argument("--threads", type=int, default=24)
ap.add_argument("--initial-prompt", default=None,
                help="optional initial_prompt passed to Whisper (e.g. a verbatim-style instruction)")
a = ap.parse_args()

model = WhisperModel(a.model, device="cpu", compute_type="int8", cpu_threads=a.threads)

audio = decode_audio(a.audio)
segments, info = model.transcribe(
    audio,
    language="he",
    word_timestamps=True,
    vad_filter=True,
    vad_parameters=dict(min_speech_duration_ms=100, min_silence_duration_ms=500, speech_pad_ms=200),
    condition_on_previous_text=False,
    beam_size=5,
    initial_prompt=a.initial_prompt,
)

words, segs = [], []
for s in segments:
    seg_words = []
    for w in (s.words or []):
        txt = w.word.strip()
        if not txt:
            continue
        words.append({
            "text": txt,
            "start": round(w.start, 3),
            "end": round(w.end, 3),
            "prob": round(w.probability, 3),
        })
        seg_words.append(txt)
    segs.append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()})
    print(f"[{s.start:7.2f}-{s.end:7.2f}] {s.text.strip()}", flush=True)


def ts(t):
    return f"{int(t // 60):02d}:{t % 60:05.2f}"


json.dump({
    "audio": a.audio,
    "speaker": a.speaker,
    "model": a.model,
    "language": info.language,
    "language_probability": round(info.language_probability, 3),
    "duration": round(info.duration, 3),
    "segments": segs,
    "words": words,
}, open(a.out_words, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

with open(a.out_txt, "w", encoding="utf-8") as f:
    for s in segs:
        f.write(f"[{ts(s['start'])} - {ts(s['end'])}] {s['text']}\n")

print(f"DONE speaker={a.speaker} words={len(words)} segments={len(segs)} lang={info.language} p={info.language_probability:.3f}")
