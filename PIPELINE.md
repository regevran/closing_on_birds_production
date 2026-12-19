# Hebrew Podcast Production Pipeline

Agreed workflow for producing a Hebrew two-person podcast episode. Written from the
`midad_goren` episode (Dec 2026) and meant to be reused for future productions.

Each phase has a matching **stage folder** (`stage-1` … `stage-8`) in the episode's local
work folder; repeated passes of a phase go in `stage-N/pass-M/`. See `STAGES.md` for the
convention and `README.md` for the repository overview. Episode-specific files, test
results and timeline measurements are kept separately with the episode (for
`midad_goren`: `PIPELINE_REFERENCE.md` in the episode folder).

## Phase overview

| no. | phase | content | tool | comment |
|-----|-------|---------|------|---------|
| 1 | Record | Record two separated channels: host, guest | riverside.fm | To be replaced after 2026-12-27 |
| 2 | Align | Separate host and guest voices, no overlap; keep tracks in sync; remove head and tail | Audacity | Manual untangling |
| 3 | Filter | Cut filler words, studio quality, cleanup | Auphonic | Multitrack production |
| 4 | Transcript | Create a transcript of the conversation | ivrit.ai + local scripts | One pass per speaker track |
| 5 | Text edit | Edit based on text | Rescript | Rough cuts only |
| 6 | Audio edit | Gentle edits based on the rough cuts | Audacity | Final cuts and assembly |
| 7 | Finalize | Add intro, pauses, outro | Audacity | Final QA and export |
| 8 | Upload | Upload a merged WAV file | Spotify | Immediate or scheduled for the future |

```
raw per-speaker tracks                      (Phase 1: Record)
   └─ aligned, untangled tracks             (Phase 2: Align)
         └─ cleaned + filler-cut tracks     (Phase 3: Filter)
               └─ transcript JSON           (Phase 4: Transcript)
                     └─ rough cuts          (Phase 5: Text edit)
                           └─ edited audio  (Phase 6: Audio edit)
                                 └─ final mix (Phase 7: Finalize)
                                       └─ published episode (Phase 8: Upload)
```

---

## 1. Record

- Record with **riverside.fm** (the current service; to be replaced after 2026-12-27).
- Record **two separated channels**: one for the host, one for the guest.
- Download the separate per-speaker audio tracks (WAV, mono, 44.1 kHz, same length).
- Keep the raw files untouched for the whole production.

## 2. Align

Done manually in **Audacity**.

- **Untangle the speakers**: separate host and guest voices so that there is no overlap —
  each person's speech sits only on their own track (cut/move cross-talk and backchannels
  to the speaker who said them).
- **Keep the talk in sync**: both tracks must stay the same length and start at the same
  time; any move must be applied symmetrically so timestamps remain aligned.
- **Remove head and tail**: trim the pre-conversation lead-in and the ending from both
  tracks at identical sample positions.
- Export the aligned tracks as `aligned_<speaker>.wav` (identical length, e.g.
  `aligned_ran.wav`, `aligned_meidad.wav`). The rest of the pipeline refers to this
  timeline: 0 = start of the aligned tracks.
- Keep the raw and aligned files separate; never overwrite the raw recording.

## 3. Filter

Cloud service **Auphonic** (`auphonic.com`). Upload **both aligned tracks as a multitrack
production** so cuts stay in sync across speakers.

Settings that work (tune by ear; keep a note of the chosen preset):
- **Automatic Cutting → Cut Filler Words** — ON. Do not use "mark only" mode if you want
  the cuts applied; the downloaded audio must actually be cut.
- **Noise reduction** — ON, moderate. Handles rumble and room bed.
- **Filtering** — ON (high-pass ~80–100 Hz removes rumble; any de-hum/EQ).
- **Adaptive Leveler** — ON. Balances the speakers.
- **Enhancement / "Studio" quality** — ON (experimental studio setting; gives a clean,
  natural result).
- **Loudness normalization** — ON; choose a proper target (−16 LUFS stereo; −18/−19 for
  mono).
- **Remove mic bleed** — **OFF**. Tracks are already separated; bleed removal could
  suppress genuine overlapping speech.
- **Cut Silence / Cut Coughs / Cut Music** — optional; not part of the core workflow.

Download from Auphonic:
- processed audio — **split/per-speaker tracks** (preferred; keeps the two-pass ASR), and/or
  the merged mix;
- the region/cut list (if needed for reference);
- note the preset/settings used.

Caveats:
- A **monthly subscription** avoids the free-plan jingles and provides enough processing
  for full episodes (multitrack production is billed once by production length, not per
  track).
- If a free/trial plan is used, it adds spoken jingles at start (≈ 6.26 s) and end
  (≈ 1 s) — **trim these identically from both tracks before transcription.**
- **Phone / notification chimes are NOT removed by Auphonic** (not stationary noise).
  Leave them for the manual pass in Phase 6 (locate and mute/cut the span).
- Keep both downloaded tracks trimmed identically so they stay aligned.

## 4. Transcript

Local **ivrit.ai Whisper turbo** + the scripts in `production/tools/`.

- Model: **`ivrit-ai/whisper-large-v3-turbo-ct2`** via `faster-whisper`, CPU int8
  (Python 3.12 through `uv`: `uv run --python 3.12 --with faster-whisper python …`).
  Do not use the full non-turbo `whisper-large-v3-ct2` (much slower, no better).
- **Run one pass per speaker track** (`transcribe_pass.py`):
  `language="he"`, `word_timestamps=True`, `beam_size=5`,
  `condition_on_previous_text=False`,
  `vad_filter=True` with `min_speech_duration_ms=100, min_silence_duration_ms=500,
  speech_pad_ms=200`.
- Output per pass: raw words JSON (text, start, end, probability) + readable
  timestamped TXT. Nothing is edited or re-timed at this stage.
- **Alignment placeholders** (`insert_placeholders.py`, Silero VAD, same VAD parameters):
  for each speaker track, speech that no word covers (tolerance 0.12 s around word
  edges, minimum uncovered speech 0.3 s) becomes a `"..."` word token with its
  `start`/`end` and speaker. The ASR model drops hesitations, repeated words and pauses;
  the placeholders restore alignment with the audio. In Rescript `"..."` shows in the
  transcript, can be deleted to cut that audio, and is treated as a filler by *Remove
  fillers*. Placeholders mark dropped speech/pauses — they do not recover the missing
  text. Review them (some are breaths/laughs).
- **Merge** (`merge_words.py`): tag every word with its speaker (track owner), merge the
  two passes and the placeholders, sort by `start`, and write:
  - `*_words.json` — **Rescript import format**: top-level `speakers`
    (`[{"id":0,"name":"Ran"},{"id":1,"name":"Meidad"}]`) and `words`
    (`[{"text","start","end","speaker":<id>}]`);
  - `*_words_labelled.json` — same with readable speaker names;
  - `*_merged_transcript.txt` and `*_merged.srt` — turns by speaker/gap.
- **Mix for the editor**: Rescript is a single-track editor, so make a mono mix of the two
  aligned/processed tracks (after Auphonic the active-speech levels are balanced, so a 1:1
  sum with a limiter works):
  `ffmpeg -i aligned_meidad.wav -i aligned_ran.wav -filter_complex "[0:a][1:a]amix=inputs=2:normalize=0,alimiter=limit=0.9:level=disabled" -ar 44100 -ac 1 -c:a pcm_s24le aligned_mix.wav`
- Validate the JSON with Rescript's `parseTranscript` (or at least check speakers/words
  shape and timing violations = 0).
- The transcript timestamps refer to the cleaned/aligned timeline; do not mix timestamps
  from the raw recording.

## 5. Text edit

**Rescript** (local, text-based audio editor) — used for **rough cuts only**.

- Local install: AppImage from `getrescript.com`. Fedora 43 has no `libfuse2`; the
  AppImage is extracted to `~/AppImages/rescript-app` and the desktop entry
  (`~/.local/share/applications/rescript.desktop`) runs
  `~/AppImages/rescript-app/AppRun --no-sandbox %U`. (Or open `app.getrescript.com` —
  processing stays on-device.)
- **License:** PolyForm Noncommercial 1.0.0 — free for non-commercial use only.
- Workflow: load the aligned mix, choose **Import transcript** and pick the merged JSON.
  Do **not** use Rescript's built-in Whisper (base/small — too weak for Hebrew).
- Edit by text: select words / `...` placeholders → Delete cuts the audio; Restore brings
  cuts back; speaker labels come from the JSON.
- **Export the cut decisions**, keeping original timestamps: the Rescript JSON export
  (words with `deleted` flags) and/or the timeline XML export.
- Known Rescript limits (by design, handled in Phase 6):
  - when speakers overlap / talk over each other, it cannot split them correctly;
  - cuts are rough — there is little control over cut edges, no gentle trimming;
  - no way to remove or add pauses;
  - no way to move parts backward or forward.
  So treat the Rescript result as a list of **rough cuts**, not the final audio.

### Optional: Hebrew filler filter patch

Rescript's bundled filler list originally had no Hebrew. The installed app
(`~/AppImages/rescript-app/resources/app.asar`, chunk
`out/_next/static/chunks/3ivegrjhs6shn.js`) was patched to add 16 Hebrew tokens to its
filler `Set`:

- hesitations: `אה אהה אההה אהם אהמ אהממ אמ אממ אמממ המ הממ המממ ממ מממ`
- discourse fillers: `כאילו יעני`

Original asar backup and patched chunk: `~/AppImages/rescript-work/`.
`Remove fillers` then flags those tokens plus all `"..."` placeholders. The list is
conservative and whole-token only — it cannot cut a prolonged "ve-" inside a word
(Auphonic does that in Phase 3). An app update overwrites the patch; re-apply the same
insertion into the `new Set([...])` literal.

## 6. Audio edit

Final, gentle audio editing is done manually in **Audacity**, using the rough cuts from
Phase 5.

- Convert the exported Rescript cut decisions (`aligned_mix.json`: words with `deleted`
  flags and their original timestamps) into **Audacity region labels**, one per cut,
  named after the cut number (`cut-1`, `cut-2`, …) with start and end that can be
  adjusted manually. Use `rescript_to_audacity_regions.py`:
  `python3 -I production/tools/rescript_to_audacity_regions.py --json aligned_mix.json --out aligned_mix_cuts.txt --manifest aligned_mix_cuts.json`
  Consecutive deleted words, and deleted runs separated only by word gaps with no kept
  word between them, are merged into one region; a kept word always breaks a region.
  Import the labels into Audacity with File → Import → Labels. (Region labels are
  preferred over paired point labels.)
- Open the aligned per-speaker tracks in Audacity with these labels.
- For each region: listen, refine the cut edges gently (start/end can be moved), decide
  whether to remove the whole region or keep part of it; delete/cut the audio.
- Handle things Rescript cannot: splitting overlapping speech (already untangled in
  Phase 2), trimming hesitations inside words, removing or **adding pauses** (breaths)
  after cuts, and **moving parts** backward/forward.
- Keep the two tracks in sync through every cut/move (apply the same edit to both).
- Phone/notification chimes and other artifacts: locate and mute/cut here.
- When the edit is complete, export the two tracks and merge them to a single WAV (or
  keep the per-speaker tracks for the finalize step).
- Review joins by listening, especially cuts inside words and deleted placeholders.

## 7. Finalize

Done in **Audacity**, then automated QA on the exported file — **always before moving the
final WAV to stage-8**.

Authoring:
- Add the **intro**, any needed **pauses**, and the **outro**.
- Final listening pass over the whole episode; check level consistency and joins.
- Export the **final merged WAV** for delivery (e.g. 44.1 kHz mono/stereo; 16-bit or
  24-bit per uploader requirements) and keep the Audacity project files.

QA before upload (`qa_final.py`, run on the exported final WAV):
```bash
uv run --python 3.12 --with numpy python \
  ~/Music/closing_on_birds/production/tools/qa_final.py \
  --audio stage-7/pass-1/<final>.wav --out-dir stage-7/pass-1 \
  --overlap-aup3 <final Audacity project>.aup3
```
Checks performed (all written into `qa_report.md` / `qa_report.json`):
1. **Format / container** — PCM, 44.1 kHz, mono, bit depth, duration.
2. **Signal integrity** — finite samples, sample peak (dBFS), clipping count, overall
   RMS, DC offset.
3. **Head / tail** — leading silence, trailing silence, first/last audible sample.
4. **Dead air** — internal silence gaps ≥ 1.5 s below −45 dBFS (configurable
   `--silence-gap`).
5. **Level consistency** — 5 s windows deviating > 6 dB from the median active level
   (`--level-db`), e.g. a louder intro/outro or an unbalanced section. Deliberately
   mastered sections (music intro, **promo/teaser excerpt**, outro) are expected to be
   louder — do not lower them; exclude them from this check with
   `--exclude START-END` (e.g. `--exclude 0:00-0:57`; repeatable) and record the
   intentional level difference in `STAGE.md`.
6. **Abrupt transients (clicks)** — sample-to-sample jumps ≥ 0.35 (`--jump-threshold`),
   grouped within 150 ms; flagged `warn` when surrounded by quiet audio (possible
   click/splice), `info` when inside speech (possible plosive).
7. **Isolated short bursts** — ≤ 150 ms sounds surrounded by silence (possible clicks,
   coughs, artefacts).
8. **Simultaneous speech (overlap)** — checks every pair of **separated speaker tracks**
   for simultaneous activity above −45 dBFS (`--overlap-threshold`) for ≥ 0.05 s
   (`--overlap-min`); expects **zero** in an untangled conversation. Provide the tracks
   with `--overlap-aup3 <final_stage.aup3>` (all wavetracks are read directly from the
   Audacity project) or repeated `--overlap-track NAME=WAV`; the check is reported as
   SKIP if neither is given.

Outputs in the same folder: `qa_report.md` (human-readable), `qa_report.json`,
`qa_labels.txt` — Audacity **region labels** around every flagged issue (padded ±0.5 s,
or the exact span for level/silence flags).

Manual inspection:
- Open the final WAV in Audacity, **File → Import → Labels** → `qa_labels.txt`; click a
  label to select that region and play it.
- Fix real issues (short fades at joins, trim/crossfade, level fix), re-export and
  **re-run** the QA until clean or every remaining flag is reviewed and accepted.
- Record the checks done and the outcome in the stage's `STAGE.md`.
- Quote times to the editor as `mm:ss.mmm (seconds)`; seconds are what Audacity's label
  files and the QA reports use.
- Only after QA passes: move the final WAV to `stage-8`.

## 8. Upload

- **Upload the merged WAV file** to the podcast host (Spotify for Podcasters).
- Publish **immediately** or schedule it for a future date.
- Archive the published file and the corresponding sources/projects.

---

## Tools

Generic CLI scripts live in `production/tools/` (reusable for any episode):

- `transcribe_pass.py` — one-track ivrit.ai transcription (↦ raw words JSON + TXT)
- `insert_placeholders.py` — VAD-based `"..."` placeholders (↦ `placeholders.json`)
- `merge_words.py` — merge per-speaker passes (+ placeholders) ↦ Rescript JSON, labelled
  JSON, readable transcript, SRT
- `rescript_to_audacity_regions.py` — Rescript JSON export (deleted flags) ↦ Audacity
  region labels `cut-N` (+ optional JSON manifest)
- `qa_final.py` — QA checks on the final episode WAV ↦ `qa_report.md`,
  `qa_report.json`, `qa_labels.txt` (Audacity region labels for flagged issues)

Re-run commands (from the episode working directory holding the aligned audio and raw
words JSONs):
```bash
TOOLS=../production/tools
uv run --python 3.12 --with faster-whisper python $TOOLS/transcribe_pass.py \
  --audio aligned_ran.wav --speaker Ran --out-words aligned_ran.ivrit_words.json --out-txt aligned_ran.ivrit.txt
uv run --python 3.12 --with faster-whisper python $TOOLS/transcribe_pass.py \
  --audio aligned_meidad.wav --speaker Meidad --out-words aligned_meidad.ivrit_words.json --out-txt aligned_meidad.ivrit.txt
uv run --python 3.12 --with faster-whisper python $TOOLS/insert_placeholders.py \
  --track Ran aligned_ran.wav aligned_ran.ivrit_words.json \
  --track Meidad aligned_meidad.wav aligned_meidad.ivrit_words.json --out placeholders.json
python3 -I $TOOLS/merge_words.py \
  --pass Ran aligned_ran.ivrit_words.json --pass Meidad aligned_meidad.ivrit_words.json \
  --placeholders placeholders.json --out-prefix episode
```
Outputs: `episode_words.json` (Rescript import), `episode_words_labelled.json`,
`episode_merged_transcript.txt`, `episode_merged.srt`.

## Known dead ends (do not repeat)

| Tool / idea | Result on Hebrew |
|---|---|
| Descript | No Hebrew transcription (Latin alphabet only); filler detection English-only |
| Podcastle | Filler detection only EN/FR/ES/DE/IT |
| Adobe Premiere Pro / DaVinci Resolve native transcription | No Hebrew support (Resolve: paid Studio + beta extended package) |
| Cleanvoice AI | Phonetic filler/stutter remover; flagged 7 regions on the Hebrew test but cut only 6 micro-edits, 0.725 s — rejected |
| ivrit.ai `initial_prompt` "keep repetitions" | No effect (repeats not recovered) |
| ivrit.ai `whisper-large-v3-ct2` (non-turbo) | ~7× slower, no better on disfluencies, worse on names — keep turbo |
| Rescript built-in Whisper | base/small — too weak for Hebrew; use imported transcript |

## Open items

- Pause placeholders are currently one `"..."` token per uncovered speech/silence run.
  Splitting long pauses into smaller tokens (e.g. every 0.2 s) would allow cutting part of
  a pause from the text editor; not yet implemented in `insert_placeholders.py`.
- **Phase 1** recording source (riverside.fm) is to be replaced after 2026-12-27.
- Phone / notification chimes are not removed by Auphonic — handle manually in Phase 6.

## Episode reference

Episode-specific details, test results and timeline measurements for `midad_goren` are in
`midad_goren/PIPELINE_REFERENCE.md`.
