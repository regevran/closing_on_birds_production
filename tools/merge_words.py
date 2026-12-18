#!/usr/bin/env python3
"""Merge per-speaker ivrit.ai word JSON passes into one Rescript-import transcript.

Mechanical only: tags each pass's words with its speaker, adds "..." placeholders from
placeholders.json (optional), sorts by time. No text or timing is altered.

Generic version:
  python3 merge_words.py \
    --pass Ran 02-ran.ivrit_words.json \
    --pass Meidad 01-meidad.ivrit_words.json \
    --placeholders placeholders.json \
    --out-prefix episode

Outputs (in the out-prefix directory):
  <prefix>_words.json             Rescript import: {"speakers":[{id,name}], "words":[{text,start,end,speaker:<id>}]}
  <prefix>_words_labelled.json    same with readable speaker names (+ placeholder flag)
  <prefix>_merged_transcript.txt  readable turns by speaker/gap
  <prefix>_merged.srt             same turns as SRT
"""
import argparse
import json
from collections import Counter
from pathlib import Path

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--pass", dest="passes", nargs=2, action="append", required=True,
                metavar=("SPEAKER", "WORDS_JSON"))
ap.add_argument("--placeholders", default=None, help="placeholders.json from insert_placeholders.py")
ap.add_argument("--out-prefix", default="episode", help="path prefix for outputs (default episode)")
a = ap.parse_args()

words = []
speaker_names = []
for speaker, path in a.passes:
    if speaker not in speaker_names:
        speaker_names.append(speaker)
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    for w in data["words"]:
        words.append({"text": w["text"], "start": w["start"], "end": w["end"], "speaker": speaker})

n_ph = 0
if a.placeholders and Path(a.placeholders).exists():
    ph = json.loads(Path(a.placeholders).read_text(encoding="utf-8"))
    for p in ph["placeholders"]:
        if p["speaker"] not in speaker_names:
            speaker_names.append(p["speaker"])
        words.append({"text": "...", "start": p["start"], "end": p["end"],
                      "speaker": p["speaker"], "placeholder": True})
        n_ph += 1

speakers = [{"id": i, "name": n} for i, n in enumerate(speaker_names)]
name_to_id = {s["name"]: s["id"] for s in speakers}

words.sort(key=lambda w: (w["start"], w["end"], w["speaker"]))
for i, w in enumerate(words):
    w["id"] = i

rescript = {
    "speakers": speakers,
    "words": [{"text": w["text"], "start": w["start"], "end": w["end"],
               "speaker": name_to_id[w["speaker"]]} for w in words],
}

prefix = Path(a.out_prefix)
prefix.parent.mkdir(parents=True, exist_ok=True)


def dump(obj, p):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


dump(rescript, f"{prefix}_words.json")
dump({"speakers": speakers, "words": words}, f"{prefix}_words_labelled.json")

turns = []
cur = None
for w in words:
    if cur is None or w["speaker"] != cur["speaker"] or w["start"] - cur["end"] > 1.5:
        cur = {"speaker": w["speaker"], "start": w["start"], "end": w["end"], "words": [w["text"]]}
        turns.append(cur)
    else:
        cur["words"].append(w["text"])
        cur["end"] = max(cur["end"], w["end"])


def hms(t):
    t = max(0.0, t)
    return f"{int(t // 60):02d}:{t % 60:05.2f}"


with open(f"{prefix}_merged_transcript.txt", "w", encoding="utf-8") as f:
    f.write("# ivrit.ai two-pass merged transcript\n")
    f.write(f"# speakers: {', '.join(speaker_names)} | words: {len(words)} | turns: {len(turns)} | placeholders: {n_ph}\n")
    f.write("# '...' = speech ivrit.ai heard but did not transcribe (dropped hesitation/repeat)\n\n")
    for t in turns:
        f.write(f"[{hms(t['start'])} - {hms(t['end'])}] {t['speaker']}: {' '.join(t['words'])}\n")


def srt_ts(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms % 3600000 // 60000:02d}:{ms % 60000 // 1000:02d},{ms % 1000:03d}"


with open(f"{prefix}_merged.srt", "w", encoding="utf-8") as f:
    for i, t in enumerate(turns, 1):
        f.write(f"{i}\n{srt_ts(t['start'])} --> {srt_ts(t['end'])}\n{t['speaker']}: {' '.join(t['words'])}\n\n")

print("speaker words:", dict(Counter(w["speaker"] for w in words)))
print("total words:", len(words), "(placeholders:", n_ph, ") turns:", len(turns))
print("time range:", words[0]["start"], "->", max(w["end"] for w in words))
print("timing violations:", len([w for w in words if w["start"] > w["end"] or w["start"] < 0]))
