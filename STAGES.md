# Stage convention

## Principles

- A **stage number equals the phase number (1–8)** in `PIPELINE.md`:
  `stage-1` Record, `stage-2` Align, `stage-3` Filter, `stage-4` Transcript,
  `stage-5` Text edit, `stage-6` Audio edit, `stage-7` Finalize, `stage-8` Upload.
- A stage **reads only from earlier stages** and writes new files; never overwrite or
  delete an earlier stage's outputs.
- Every stage has a `pass-1/` folder holding that pass's outputs. When the same phase is
  repeated (another Rescript edit, another shortening round, re-filtering after a fix),
  add a numbered pass folder instead of changing the stage number:
  `stage-5/pass-2/`, `stage-5/pass-3/`, … `new_episode.py` creates `pass-1/` for all
  stages.
- Every episode lives in its own local folder **outside this repository**
  (e.g. `~/Music/closing_on_birds/<guest>/`); episode files are never committed.

## Episode layout

```
<episode>/                      episode work folder (not in repo)
├── TRACK.md                    checklist: what was eventually used in the final
├── stage-1/
│   ├── STAGE.md                manifest for this stage
│   └── pass-1/                 outputs of pass 1
├── stage-2/
│   ├── STAGE.md
│   └── pass-1/
├── ...
└── stage-8/
    ├── STAGE.md
    └── pass-1/
```

Files inside stage folders keep descriptive names (raw audio, aligned tracks, Rescript
exports, label lists, etc.). Audio, Audacity projects, logs and other mid-work files stay
local — `.gitignore` in this repo covers them in case an episode folder ever sits inside
the repo tree.

## STAGE.md manifest

Each `stage-N/STAGE.md` starts from `templates/STAGE.md` and records:

- episode, guest, stage/phase, date created;
- per pass: date, tool, input files (and which stage/pass), output files, notes;
- handoff notes for the next stage.

## TRACK.md — what was eventually used

`TRACK.md` at the episode root is a checkbox list used to mark the passes that were
actually used in the published episode. Each line uses a short detail such as:

```
- [x] stage-3, pass-4 to be used
```

Unchecked lines stay as `- [ ] …` until a decision is made. Additional passes/passes
details can be added under the relevant stage as editing evolves; tick the ones that
made it into the final cut.

Scaffolded by:

```bash
python3 production/tools/new_episode.py --guest="<guest name>" --root <parent dir>
```

This creates `<parent dir>/<guest>/` with `TRACK.md` and `stage-1` … `stage-8`, each
containing a `STAGE.md` from `templates/STAGE.md` and a `pass-1/` folder.
