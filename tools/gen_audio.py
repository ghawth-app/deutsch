#!/usr/bin/env python3
"""Generate one mp3 per clip with edge-tts.

Usage: python3 gen_audio.py <manifest.json> <items-dir> [--voice V] [--rate R] [--concurrency N]

Layout: <items-dir>/<audio-file-without-.mp3>/00000.mp3 ...
Existing files larger than 2 kB are skipped, so re-running resumes where it stopped
(edge-tts occasionally returns a 0-byte file; those get retried).
"""
import asyncio, json, os, sys, time

VOICE = "de-DE-ChristophNeural"   # standard German, male. Austrian alternative: de-AT-JonasNeural
RATE = "-10%"                     # calmer, slightly slower delivery
CONCURRENCY = 20                  # ~1000 clips/min; 8 is safer if the service throttles

args = [a for a in sys.argv[1:] if not a.startswith("--")]
opts = {}
for a in sys.argv[1:]:
    if a.startswith("--"):
        k, _, v = a[2:].partition("=")
        opts[k] = v
MANIFEST, ITEMS = args[0], args[1]
VOICE = opts.get("voice", VOICE)
RATE = opts.get("rate", RATE)
CONCURRENCY = int(opts.get("concurrency", CONCURRENCY))

import edge_tts  # pip install edge-tts


async def main():
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    jobs = []
    for audio_file, items in manifest.items():
        d = os.path.join(ITEMS, audio_file.replace(".mp3", ""))
        os.makedirs(d, exist_ok=True)
        for i in range(len(items)):
            p = os.path.join(d, "%05d.mp3" % i)
            if os.path.exists(p) and os.path.getsize(p) > 2000:
                continue
            jobs.append((items[i]["text"], p))
    print("remaining", len(jobs), flush=True)
    if not jobs:
        return

    sem = asyncio.Semaphore(CONCURRENCY)
    done = 0
    t0 = time.time()

    async def one(text, path):
        nonlocal done
        async with sem:
            for attempt in range(4):
                try:
                    c = edge_tts.Communicate(text, VOICE, rate=RATE)
                    await c.save(path)
                    if os.path.getsize(path) > 2000:
                        break
                except Exception:
                    await asyncio.sleep(1.5 * (attempt + 1))
            done += 1
            if done % 250 == 0:
                el = time.time() - t0
                print("%d/%d  %.0fs  %.0f/min" % (done, len(jobs), el, done / el * 60), flush=True)

    await asyncio.gather(*[one(t, p) for t, p in jobs])
    print("DONE %d in %.0fs" % (done, time.time() - t0), flush=True)


asyncio.run(main())
