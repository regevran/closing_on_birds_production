#!/usr/bin/env python3
"""Scaffold a new episode work folder with stage-1 .. stage-8 and TRACK.md.

Creates <root>/<guest>/ containing:
  TRACK.md                 episode checklist (from templates/TRACK.md)
  stage-1/STAGE.md ... stage-8/STAGE.md  (from templates/STAGE.md)
  stage-1/pass-1/ ... stage-8/pass-1/    (one folder per pass)

The episode folder is a local work directory, not part of this repository.

Usage:
  python3 new_episode.py --guest="<guest name>" [--root <parent dir>] [--host <host name>]
"""
import argparse
import datetime as dt
import re
import shutil
import sys
from pathlib import Path

PHASES = [
    "Record",
    "Align",
    "Filter",
    "Transcript",
    "Text edit",
    "Audio edit",
    "Finalize",
    "Upload",
]

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--guest", required=True, help="guest name (also used as folder name)")
ap.add_argument("--host", default="", help="optional host name (recorded in STAGE.md)")
ap.add_argument("--root", default=".", help="parent directory for the episode folder (default: .)")
ap.add_argument("--force", action="store_true", help="allow writing into an existing folder")
a = ap.parse_args()

slug = re.sub(r"\s+", "_", a.guest.strip())
if not slug:
    sys.exit("guest name is empty")
root = Path(a.root).expanduser()
episode_dir = root / slug
if episode_dir.exists() and not a.force:
    sys.exit(f"already exists: {episode_dir} (use --force to add missing stage files)")

templates_dir = Path(__file__).resolve().parent.parent / "templates"
stage_tpl = (templates_dir / "STAGE.md").read_text(encoding="utf-8")
track_tpl = (templates_dir / "TRACK.md").read_text(encoding="utf-8")
today = dt.date.today().isoformat()

episode_dir.mkdir(parents=True, exist_ok=True)

track_path = episode_dir / "TRACK.md"
if not track_path.exists() or a.force:
    track_path.write_text(track_tpl.replace("{{episode}}", slug), encoding="utf-8")

for n, phase in enumerate(PHASES, 1):
    sdir = episode_dir / f"stage-{n}"
    sdir.mkdir(exist_ok=True)
    (sdir / "pass-1").mkdir(exist_ok=True)
    manifest = sdir / "STAGE.md"
    if manifest.exists() and not a.force:
        continue
    text = (
        stage_tpl.replace("{{stage}}", str(n))
        .replace("{{phase}}", phase)
        .replace("{{episode}}", slug)
        .replace("{{guest}}", slug)
        .replace("{{date}}", today)
    )
    if a.host:
        text = text.replace(f"- Guest: {slug}\n", f"- Guest: {slug}\n- Host: {a.host}\n")
    manifest.write_text(text, encoding="utf-8")

print(f"episode folder: {episode_dir}")
for n, phase in enumerate(PHASES, 1):
    print(f"  stage-{n} — {phase}")
print(f"  TRACK.md")
