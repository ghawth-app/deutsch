#!/usr/bin/env python3
"""Merge per-clip mp3s into the app's 28 audio files and compute real timestamps.

Usage: python3 build_audio.py <manifest.json> <items-dir> <audio-out-dir> <offsets.json>
       [--bitrate 32k] [--gap 0.3]

Writes offsets as {audio_file: [[chunkIndex, startMs, durMs], ...]} in manifest order,
using the ACTUAL duration of every clip plus the silence gap. Those numbers are what
write_back.py puts into the data files.
"""
import json, os, subprocess, sys, time

BITRATE = "32k"
GAP = 0.3
RATE_HZ = "24000"

argv = sys.argv[1:]
pos = [a for a in argv if not a.startswith("--")]
opts = {}
for a in argv:
    if a.startswith("--"):
        k, _, v = a[2:].partition("=")
        opts[k] = v
MANIFEST, ITEMS, OUTDIR, OFFSETS = pos[0], pos[1], pos[2], pos[3]
BITRATE = opts.get("bitrate", BITRATE)
GAP = float(opts.get("gap", GAP))


def dur(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def main():
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    os.makedirs(OUTDIR, exist_ok=True)
    work = os.path.join(os.path.dirname(OFFSETS) or ".", "work")
    os.makedirs(work, exist_ok=True)
    sil = os.path.join(work, "sil.mp3")
    if not os.path.exists(sil):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                        "-i", "anullsrc=r=%s:cl=mono" % RATE_HZ, "-t", str(GAP),
                        "-c:a", "libmp3lame", "-b:a", BITRATE, sil], check=True)
    gap = dur(sil) or GAP

    offsets = {}
    t0 = time.time()
    for audio_file, items in manifest.items():
        d = os.path.join(ITEMS, audio_file.replace(".mp3", ""))
        lst = os.path.join(work, "list_" + audio_file.replace(".mp3", "") + ".txt")
        offs = []
        t = 0.0
        with open(lst, "w") as f:
            for i in range(len(items)):
                p = os.path.join(d, "%05d.mp3" % i)
                dd = dur(p)
                offs.append([0, int(round(t * 1000)), int(round(dd * 1000))])
                f.write("file '%s'\n" % p)
                f.write("file '%s'\n" % sil)
                t += dd + gap
        out = os.path.join(OUTDIR, audio_file)
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                            "-i", lst, "-c:a", "libmp3lame", "-b:a", BITRATE,
                            "-ar", RATE_HZ, "-ac", "1", out], capture_output=True, text=True)
        if r.returncode != 0:
            print("FAIL", audio_file, r.stderr[-300:], file=sys.stderr)
            continue
        offsets[audio_file] = offs
        print("%-22s %5d clips  %.1f MB" % (audio_file, len(items), os.path.getsize(out) / 1048576), flush=True)
    json.dump(offsets, open(OFFSETS, "w"))
    print("done in %.0fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
