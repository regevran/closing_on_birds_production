#!/usr/bin/env python3
"""QA checks for a final episode WAV (phase 7 — Finalize).

Decodes the final WAV, runs automated technical checks, writes a human-readable
report, a JSON report, and an Audacity label track with region labels around every
flagged issue (for manual listening/inspection).

Checks:
  - container/format: codec, sample rate, channels, bit depth, duration
  - signal: NaN/inf, sample peak (dBFS), clipping count, overall RMS, DC offset
  - head/tail: leading and trailing silence
  - dead air: internal silence gaps longer than --silence-gap seconds
  - level consistency: 5 s windows whose RMS deviates > --level-db from the median
    (e.g. a louder intro/outro or a quiet/loud segment), plus abrupt adjacent-window
    level changes
  - abrupt transients ("clicks"): sample-to-sample jumps above --jump-threshold,
    grouped within 150 ms
  - isolated short bursts: <= 150 ms sounds surrounded by silence (possible clicks,
    coughs, artefacts)

Usage:
  uv run --python 3.12 --with numpy python tools/qa_final.py \
      --audio final.wav --out-dir stage-7/pass-1
Outputs in --out-dir:
  qa_report.md, qa_report.json, qa_labels.txt
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 44100

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--audio", required=True, help="final episode WAV")
ap.add_argument("--out-dir", required=True, help="directory for report + labels")
ap.add_argument("--prefix", default="qa", help="output filename prefix (default: qa)")
ap.add_argument("--silence-gap", type=float, default=1.5, help="flag internal silence gaps >= this many seconds (default 1.5)")
ap.add_argument("--level-db", type=float, default=6.0, help="flag 5 s windows whose RMS deviates from median by more than this (default 6 dB)")
ap.add_argument("--exclude", action="append", default=[], metavar="START-END",
                help="time range to exclude from the level-consistency check (seconds or mm:ss), e.g. 0:00-0:57; repeatable")
ap.add_argument("--jump-threshold", type=float, default=0.35, help="sample-to-sample jump threshold for click candidates (default 0.35)")
ap.add_argument("--burst-peak", type=float, default=0.03, help="minimum 10 ms RMS for an isolated burst (default 0.03)")
ap.add_argument("--burst-max-ms", type=float, default=150, help="maximum isolated-burst duration in ms (default 150)")
ap.add_argument("--label-pad", type=float, default=0.5, help="seconds of padding around each flagged region label (default 0.5)")
a = ap.parse_args()

audio_path = Path(a.audio)
out_dir = Path(a.out_dir)
out_dir.mkdir(parents=True, exist_ok=True)


def fmt(t):
    t = max(0.0, float(t))
    return f"{int(t // 60):02d}:{t % 60:06.3f}"


def fmt_sec(t):
    return f"{fmt(t)} ({t:.3f} s)"


def parse_time(v):
    v = v.strip()
    if ":" in v:
        parts = [float(x) for x in v.split(":")]
        t = 0.0
        for x in parts:
            t = t * 60 + x
        return t
    return float(v)


excluded = []
for item in a.exclude:
    left, right = item.split("-", 1)
    excluded.append((parse_time(left), parse_time(right)))


def in_excluded(t0, t1):
    return any(not (t1 <= s or t0 >= e) for s, e in excluded)


# ---- probe + decode -------------------------------------------------------
probe = json.loads(subprocess.run(
    ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(audio_path)],
    check=True, capture_output=True).stdout)
stream = next(s for s in probe["streams"] if s.get("codec_type") == "audio")
fmt_info = probe.get("format", {})
raw = subprocess.run(
    ["ffmpeg", "-v", "error", "-i", str(audio_path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
    check=True, capture_output=True).stdout
x = np.frombuffer(raw, dtype=np.float32)
x64 = x.astype(np.float64)
dur = len(x) / SR

issues = []   # list of dicts: type, severity, start, end, note
checks = []   # list of (name, status, detail)


def add_issue(kind, severity, start, end, note):
    issues.append({"type": kind, "severity": severity,
                   "start": round(max(0.0, start), 3), "end": round(min(dur, end), 3),
                   "note": note})


def add_check(name, ok, detail):
    checks.append((name, "PASS" if ok else "WARN", detail))


# ---- 1. format ------------------------------------------------------------
codec = stream.get("codec_name", "?")
sr = int(stream.get("sample_rate", 0))
ch = int(stream.get("channels", 0))
bits = stream.get("bits_per_raw_sample") or stream.get("bits_per_sample")
fmt_detail = f"{codec}, {sr} Hz, {ch} ch, {bits}-bit, {fmt_sec(dur)}"
add_check("Format / container", codec.startswith("pcm") and sr == SR and ch == 1, fmt_detail)
if not (codec.startswith("pcm") and sr == SR and ch == 1):
    add_issue("format", "warn", 0, dur, fmt_detail)

# ---- 2. signal ------------------------------------------------------------
finite = bool(np.all(np.isfinite(x)))
peak = float(np.max(np.abs(x64))) if len(x64) else 0.0
peak_db = 20 * np.log10(peak + 1e-12)
clip_n = int(np.sum(np.abs(x64) >= 0.999))
rms = float(np.sqrt(np.mean(x64 ** 2))) if len(x64) else 0.0
rms_db = 20 * np.log10(rms + 1e-12)
dc = float(np.mean(x64)) if len(x64) else 0.0
ok_signal = finite and clip_n == 0 and peak_db <= -0.1
add_check("Signal integrity", ok_signal,
          f"finite={finite}; peak {peak_db:.2f} dBFS; clipping samples>=0.999: {clip_n}; "
          f"overall RMS {rms_db:.1f} dB; DC {dc:+.2e}")
if not finite:
    add_issue("signal", "warn", 0, dur, "non-finite samples")
if clip_n:
    add_issue("clipping", "warn", 0, dur, f"{clip_n} samples at/above 0.999 full scale")

# ---- 3. head / tail silence ----------------------------------------------
thr = 10 ** (-50 / 20)
nz = np.where(np.abs(x64) > thr)[0]
if len(nz):
    lead = nz[0] / SR
    trail = (len(x64) - 1 - nz[-1]) / SR
    ok_edges = lead <= 2.0 and trail <= 1.0
    add_check("Head / tail", ok_edges,
              f"first audio > -50 dBFS at {fmt_sec(lead)}; trailing silence {trail:.3f} s")
    if not ok_edges:
        add_issue("edge silence", "warn", 0, max(lead, 0.5), f"leading silence {lead:.2f} s")
        if trail > 1.0:
            add_issue("edge silence", "warn", dur - trail, dur, f"trailing silence {trail:.2f} s")
else:
    add_check("Head / tail", False, "file is silent")
    add_issue("silence", "warn", 0, dur, "file is silent")

# ---- 4. internal silence gaps --------------------------------------------
speech = np.abs(x64) > 10 ** (-45 / 20)
# find runs of non-speech >= silence-gap
idx = np.where(speech)[0]
if len(idx):
    d = np.diff(idx)
    big = np.where(d > a.silence_gap * SR)[0]
    gaps = [(idx[j] / SR, idx[j + 1] / SR) for j in big]
else:
    gaps = []
add_check("Dead air (internal silence gaps)", len(gaps) == 0,
          f"{len(gaps)} gaps >= {a.silence_gap:.2f} s below -45 dBFS" +
          ("" if not gaps else ": " + ", ".join(f"{fmt(s)}-{fmt(e)}" for s, e in gaps[:10])))
for s, e in gaps:
    add_issue("silence gap", "warn", s, e, f"silence {e - s:.2f} s")

# ---- 5. level consistency (5 s windows) ----------------------------------
win = 5.0
nwin = int(np.ceil(len(x64) / (win * SR)))
w_rms = []
for k in range(nwin):
    seg = x64[int(k * win * SR):int((k + 1) * win * SR)]
    w_rms.append(float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0)
w_rms = np.array(w_rms)
w_db = 20 * np.log10(w_rms + 1e-12)
# use active (non-silent) windows for the reference level
active = w_db > -45
med = float(np.median(w_db[active])) if np.any(active) else -120.0
outliers = [(k, w_db[k]) for k in range(nwin)
            if active[k] and abs(w_db[k] - med) > a.level_db
            and not in_excluded(k * win, min((k + 1) * win, dur))]
# group consecutive outlier windows
level_ranges = []
for k, v in outliers:
    if level_ranges and k <= level_ranges[-1][1] + 1:
        level_ranges[-1][1] = k
    else:
        level_ranges.append([k, k])
excl_note = ("" if not excluded else "; excluded intentional: " +
             ", ".join(f"{fmt(s)}-{fmt(e)}" for s, e in excluded))
add_check("Level consistency", len(level_ranges) == 0,
          f"median active window level {med:.1f} dB; {len(level_ranges)} runs deviating > {a.level_db:.1f} dB" + excl_note +
          ("" if not level_ranges else ": " + ", ".join(
              f"{fmt(s * win)}-{fmt((e + 1) * win)}" for s, e in level_ranges)))
for s, e in level_ranges:
    seg_db = w_db[s:e + 1]
    add_issue("level", "info", s * win, (e + 1) * win,
              f"5 s level {seg_db.min():.1f}..{seg_db.max():.1f} dB vs median {med:.1f} dB (intro/outro or edit?)")

# ---- 6. abrupt transients ("clicks") -------------------------------------
d = np.abs(np.diff(x64))
if len(d):
    jidx = np.where(d >= a.jump_threshold)[0]
    groups = []
    for i in jidx:
        t = i / SR
        if groups and t - groups[-1][-1] / SR <= 0.15:
            groups[-1].append(i)
        else:
            groups.append([i])
    jump_events = [(g[0] / SR, g[-1] / SR, float(np.max(d[g]))) for g in groups]
else:
    jump_events = []
add_check("Abrupt transients (sample jumps)", len(jump_events) == 0,
          f"{len(jump_events)} jump clusters >= {a.jump_threshold:.2f} sample step" +
          ("" if not jump_events else ": " + ", ".join(f"{fmt(t)} ({mx:.2f})" for t, _, mx in jump_events[:15])))
for t0, t1, mx in jump_events:
    # context: is it surrounded by quiet audio (excluding a 20 ms margin around the event)?
    pre = x64[max(0, int((t0 - 0.15) * SR)):max(0, int((t0 - 0.02) * SR))]
    post = x64[min(len(x64), int((t1 + 0.02) * SR)):min(len(x64), int((t1 + 0.15) * SR))]
    pre_rms = float(np.sqrt(np.mean(pre ** 2))) if len(pre) else 0.0
    post_rms = float(np.sqrt(np.mean(post ** 2))) if len(post) else 0.0
    quiet = pre_rms < 0.02 and post_rms < 0.02
    add_issue("transient/click?", "warn" if quiet else "info", t0 - 0.05, t1 + 0.05,
              f"max sample jump {mx:.2f}; pre/post RMS {pre_rms:.3f}/{post_rms:.3f} " +
              ("in quiet audio (possible click/splice)" if quiet else "(may be speech/plosive)"))

# ---- 7. isolated short bursts --------------------------------------------
hop = int(0.01 * SR)
nb = len(x64) // hop
if nb:
    env = np.sqrt(np.mean(x64[:nb * hop].reshape(nb, hop) ** 2, axis=1))
    bursts = []
    i = 0
    while i < nb:
        if env[i] >= a.burst_peak:
            j = i
            while j < nb and env[j] >= a.burst_peak * 0.5:
                j += 1
            dur_ms = (j - i) * 10.0
            pre = env[max(0, i - 10):i]     # 100 ms before
            post = env[j:min(nb, j + 10)]  # 100 ms after
            quiet_before = len(pre) == 0 or np.mean(pre) < 0.002
            quiet_after = len(post) == 0 or np.mean(post) < 0.002
            if dur_ms <= a.burst_max_ms and quiet_before and quiet_after:
                bursts.append((i * 0.01, dur_ms / 1000.0))
            i = j
        else:
            i += 1
else:
    bursts = []
add_check("Isolated short bursts", len(bursts) == 0,
          f"{len(bursts)} isolated bursts <= {a.burst_max_ms:.0f} ms surrounded by silence" +
          ("" if not bursts else ": " + ", ".join(fmt(t) for t, _ in bursts[:15])))
for t0, bd in bursts:
    add_issue("isolated burst", "warn", t0, t0 + max(bd, 0.15),
              f"short burst ({bd * 1000:.0f} ms) surrounded by silence")

# ---- write outputs --------------------------------------------------------
issues.sort(key=lambda r: r["start"])
report = {
    "audio": str(audio_path),
    "duration_s": round(dur, 3),
    "format": {"codec": codec, "sample_rate": sr, "channels": ch, "bits": bits},
    "metrics": {"peak_dbfs": round(peak_db, 2), "rms_db": round(rms_db, 2),
                "clipping_samples": clip_n, "dc_offset": dc,
                "median_window_db": round(med, 2)},
    "checks": [{"name": n, "status": st, "detail": d} for n, st, d in checks],
    "issues": issues,
    "label_pad_s": a.label_pad,
    "excluded_ranges": [{"start": round(s, 3), "end": round(e, 3)} for s, e in excluded],
}
json.dump(report, open(out_dir / f"{a.prefix}_report.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

lines = [
    f"# QA report — {audio_path.name}",
    "",
    f"- Duration: {fmt_sec(dur)}",
    f"- Format: {fmt_detail}",
    f"- Peak: {peak_db:.2f} dBFS · RMS: {rms_db:.1f} dB · DC: {dc:+.2e} · clipping samples: {clip_n}",
    "",
    "## Checks performed",
    "",
    "| check | result | details |",
    "|-------|--------|---------|",
]
for n, st, det in checks:
    det = str(det).replace("|", "\\|")
    lines.append(f"| {n} | {st} | {det} |")
lines += ["", "## Flagged issues (for manual inspection in Audacity)", ""]
if not issues:
    lines.append("None.")
else:
    lines += ["| # | type | severity | time (mm:ss.mmm) | seconds | note |",
              "|---|------|----------|------------------|---------|------|"]
    for i, r in enumerate(issues, 1):
        lines.append(f"| {i} | {r['type']} | {r['severity']} | {fmt(r['start'])}–{fmt(r['end'])} | "
                     f"{r['start']:.3f}–{r['end']:.3f} | {r['note']} |")
    lines += ["", f"Region labels around each issue (±{a.label_pad:g} s padding) are in "
                  f"`{a.prefix}_labels.txt` — import into Audacity (File → Import → Labels) "
                  "with the final WAV; click a label to select and play it."]
(out_dir / f"{a.prefix}_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

with open(out_dir / f"{a.prefix}_labels.txt", "w", encoding="utf-8") as f:
    for i, r in enumerate(issues, 1):
        s = max(0.0, r["start"] - a.label_pad)
        e = min(dur, r["end"] + a.label_pad)
        if r["type"] in ("level", "silence gap"):
            s, e = max(0.0, r["start"]), min(dur, r["end"])
        label = f"{r['type']} @ {fmt(r['start'])} ({r['severity']})"
        f.write(f"{s:.3f}\t{e:.3f}\t{label}\n")

print(f"duration {fmt_sec(dur)} · peak {peak_db:.2f} dBFS · RMS {rms_db:.1f} dB")
print("checks:", ", ".join(f"{n}: {st}" for n, st, _ in checks))
print(f"flagged issues: {len(issues)}")
for i, r in enumerate(issues, 1):
    print(f"  {i:2d}. [{r['type']}/{r['severity']}] {fmt(r['start'])} ({r['start']:.3f} s) — {r['note']}")
print("wrote:", out_dir / f"{a.prefix}_report.md", ",", out_dir / f"{a.prefix}_report.json", ",", out_dir / f"{a.prefix}_labels.txt")
