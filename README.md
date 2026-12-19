# closing_on_birds_production

Production pipeline for a Hebrew two-person podcast, edited by editing text.

This repository holds the reusable, generic pipeline: documentation, helper scripts and
stage templates. Episode recordings and working files (audio, transcripts, Audacity
projects, etc.) are **not** part of the repository — each episode lives in its own local
folder organised with the stage convention described below.

## Repository layout

```
README.md            this file
PIPELINE.md          detailed 8-phase workflow, settings, tools and commands
STAGES.md            stage-N convention and episode work-dir layout
TODO.md              ideas / things to check in future productions
tools/               reusable command-line scripts (Python 3.12, uv)
  transcribe_pass.py            one-track ivrit.ai transcription
  insert_placeholders.py        VAD-based "..." alignment placeholders
  merge_words.py                merge passes + placeholders → Rescript JSON
  rescript_to_audacity_regions.py  Rescript cuts → Audacity region labels
  qa_final.py                   final-episode QA → report + Audacity issue labels
  new_episode.py                scaffold a new episode's stage folders
templates/
  STAGE.md           per-stage manifest template (copied into every stage folder)
  TRACK.md           episode checklist: what was eventually used
```

## Stage convention

Every episode's local work folder is organised as **`stage-1` … `stage-8`**, one per
phase, plus a `TRACK.md` at the episode root. Additional passes of the same phase go in
numbered subfolders (`stage-5/pass-1`, `stage-5/pass-2`, …). Each stage folder carries a
`STAGE.md` manifest with dates, tools, inputs, outputs and handoff notes.

See **[STAGES.md](STAGES.md)** for the full convention.

## Requirements

- `ffmpeg` / `ffprobe`
- `uv` (Python 3.12 is fetched per-run; scripts use stdlib + optional `faster-whisper`
  and Silero VAD for transcription/placeholders)
- Audacity (phases 2, 6, 7)
- Auphonic account (phase 3)
- Rescript local app — <https://getrescript.com> (phase 5; PolyForm Noncommercial
  licence — we only point to it, it is not redistributed here)
- Podcast host account, e.g. Spotify for Podcasters (phase 8)

## Quick start

```bash
# 1. Create a new episode work folder (outside this repo, e.g. in your Music folder)
python3 tools/new_episode.py --guest="<guest name>" --root ~/Music/closing_on_birds

# 2. Follow the phases in order — see PIPELINE.md
#    Work inside the corresponding stage-N folder; record what you used in TRACK.md
```

Tools:

```bash
TOOLS=~/Music/closing_on_birds/production/tools
uv run --python 3.12 --with faster-whisper python $TOOLS/transcribe_pass.py \
  --audio aligned_guest.wav --speaker Guest \
  --out-words aligned_guest.ivrit_words.json --out-txt aligned_guest.ivrit.txt
uv run --python 3.12 --with faster-whisper python $TOOLS/insert_placeholders.py \
  --track Guest aligned_guest.wav aligned_guest.ivrit_words.json --out placeholders.json
python3 -I $TOOLS/merge_words.py \
  --pass Guest aligned_guest.ivrit_words.json --placeholders placeholders.json \
  --out-prefix episode
python3 -I $TOOLS/rescript_to_audacity_regions.py \
  --json aligned_mix.json --out aligned_mix_cuts.txt --manifest aligned_mix_cuts.json
uv run --python 3.12 --with numpy python $TOOLS/qa_final.py \
  --audio stage-7/pass-1/final.wav --out-dir stage-7/pass-1
```

## Maintenance

- Update `PIPELINE.md` when the agreed workflow changes; keep it generic.
- Keep episode-specific details in the episode's own folder, not here.
- Add reusable scripts to `tools/`, templates to `templates/`.
- Never commit audio, Audacity projects, transcripts or logs — see `.gitignore`.
