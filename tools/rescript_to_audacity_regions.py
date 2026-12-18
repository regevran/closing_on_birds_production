#!/usr/bin/env python3
"""Convert a Rescript transcript JSON export (words with `deleted` flags) into
Audacity region labels - one region per cut, named cut-1, cut-2, ...

Consecutive deleted words are merged into one cut region; deleted runs separated
only by inter-word gaps (no kept word between them) are merged as well. A kept
word always breaks a region.

Usage:
  python3 -I rescript_to_audacity_regions.py --json aligned_mix.json \
      --out aligned_mix_cuts.txt [--manifest aligned_mix_cuts.json] [--prefix cut]

Output (Audacity label track, tab-separated, seconds):
  <start>\t<end>\t<cut-N>
Import in Audacity: File > Import > Labels.
"""
import argparse
import json

ap = argparse.ArgumentParser()
ap.add_argument("--json", required=True, help="Rescript JSON export with deleted flags")
ap.add_argument("--out", required=True, help="Audacity labels .txt to write")
ap.add_argument("--manifest", default=None, help="optional JSON manifest of regions")
ap.add_argument("--prefix", default="cut", help="region label prefix (default: cut)")
a = ap.parse_args()

data = json.load(open(a.json, encoding="utf-8"))
words = sorted(data["words"], key=lambda x: (x["start"], x["end"]))
kept = [w for w in words if not w.get("deleted")]

# 1) merge deleted spans that touch/overlap
runs = []
for w in words:
    if not w.get("deleted"):
        continue
    if runs and w["start"] <= runs[-1]["end"] + 1e-9:
        runs[-1]["end"] = max(runs[-1]["end"], w["end"])
        runs[-1]["texts"].append(w["text"])
    else:
        runs.append({"start": w["start"], "end": w["end"], "texts": [w["text"]]})

# 2) merge runs whose gap contains no kept word
regions = []
for r in runs:
    if regions:
        prev = regions[-1]
        between = [k for k in kept if k["end"] > prev["end"] + 1e-6 and k["start"] < r["start"] - 1e-6]
        if not between:
            prev["end"] = max(prev["end"], r["end"])
            prev["texts"].extend(r["texts"])
            continue
    regions.append({"start": r["start"], "end": r["end"], "texts": list(r["texts"])})

with open(a.out, "w", encoding="utf-8") as f:
    for i, r in enumerate(regions, 1):
        f.write(f"{r['start']:.3f}\t{r['end']:.3f}\t{a.prefix}-{i}\n")

if a.manifest:
    json.dump({
        "source": a.json,
        "regions": [
            {
                "label": f"{a.prefix}-{i}",
                "start": round(r["start"], 3),
                "end": round(r["end"], 3),
                "duration": round(r["end"] - r["start"], 3),
                "words": r["texts"],
                "text": " ".join(r["texts"]),
            }
            for i, r in enumerate(regions, 1)
        ],
    }, open(a.manifest, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

total = sum(r["end"] - r["start"] for r in regions)
print(f"deleted words: {sum(1 for w in words if w.get('deleted'))}; "
      f"cut regions: {len(regions)}; total {total:.2f} s")
for i, r in enumerate(regions, 1):
    print(f"{a.prefix}-{i}\t{r['start']:8.2f}\t{r['end']:8.2f}\t({r['end']-r['start']:6.2f}s)\t{' '.join(r['texts'])[:60]}")
