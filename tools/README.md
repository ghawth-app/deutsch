# Deutsch app - build pipeline

Everything needed to rebuild the site, the audio and the APK from scratch.
Nothing here contains secrets. The signing keystore and its password are NOT in this repo.

## What the app is

Single-page offline app: `assets/index.html` (all code + data loader), `assets/data/*.js`
(levels, vocabulary, grammar, sentences), `assets/audio/*.mp3` (28 merged files, 9,148 clips),
`assets/classes.dex`, `assets/res`, `assets/resources.arsc`, `assets/AndroidManifest.xml`.

Audio is NOT one file per clip. Each section is a few long MP3s and every item stores
`a:[fileIndex, startMs, durMs]` pointing into them. `window.AUDMAP` in index.html maps
standalone words to `[chunk, start, dur]` in `audio/15-any-*.mp3`; `D.spelling.letters`
does the same for `audio/14-spell-*.mp3`.

## Voice

- Engine: Microsoft Edge neural TTS via the `edge-tts` Python package (`pip install edge-tts`).
- Voice: `de-DE-ChristophNeural` (standard German, male). Earlier builds used
  `de-AT-JonasNeural` (Austrian) and were replaced in 3.3.
- Rate: `-10%` (calmer delivery). Bitrate: 32 kbps, 24 kHz mono.
- Merge gap: 0.3 s of silence between clips.

## Rebuild from scratch

    pip install edge-tts
    apt-get install ffmpeg zip openjdk-17-jdk        # ffmpeg/ffprobe, zip, keytool
    # Android build-tools 33+ on PATH as $BT (zipalign, apksigner)

    # 1. collect every clip that the app needs, in playback order
    python3 tools/manifest.py  assets > /tmp/regen/manifest.json

    # 2. generate one mp3 per clip (skips files that already exist, safe to re-run)
    python3 tools/gen_audio.py /tmp/regen/manifest.json /tmp/regen/items

    # 3. merge into the 28 audio files and record real timestamps
    python3 tools/build_audio.py /tmp/regen/manifest.json /tmp/regen/items assets/audio /tmp/regen/offsets.json

    # 4. write the new timestamps back into the data files, AUDMAP and spelling letters
    python3 tools/write_back.py assets /tmp/regen/manifest.json /tmp/regen/offsets.json

    # 5. bump versionCode / versionName in assets/AndroidManifest.xml (binary AXML, see tools/bump_version.py)

    # 6. build + sign
    KS=/path/to/deutsch-release.jks KS_PASS=... KS_ALIAS=deutsch bash tools/build_apk.sh assets /tmp/deutsch-<ver>.apk

    # 7. split into <23 MB parts (GitHub web upload limit is 25 MB per file)
    split -b 23000000 -d -a 1 /tmp/deutsch-<ver>.apk /tmp/p<ver>-

## Publishing (GitHub web UI, no token on the build machine)

The repo is public and the site is GitHub Pages from `main`.

1. Upload the parts one per commit into a new folder `apkN/` at
   `https://github.com/ghawth-app/deutsch/upload/main/apkN`.
   The browser upload input clears after every file, so it is one file per commit.
2. Add `.github/workflows/<n>-rel<ver>.yml` (see `tools/workflows/rel-template.yml`):
   it joins the parts, checks the md5, and creates the release.
   Pushing the workflow file is what triggers it (path filter on itself).
3. Wait for the `release<ver>` run to go green and the release to exist.
4. Add `.github/workflows/<n+1>-site<ver>.yml` (`tools/workflows/site-template.yml`):
   downloads the release asset, copies `assets/index.html` (+ `data/`, `audio/` when they changed)
   into the repo root and pushes. Pages then republishes https://ghawth-app.github.io/deutsch/.
5. Verify: download the release asset and compare md5 with the local file; fetch
   `https://ghawth-app.github.io/deutsch/index.html` and check it changed (Pages needs 1-3 min,
   and the CDN can serve the old file for a minute more - poll with a cache-busting query).

## Things that bit us

- **GitHub web upload**: 25 MB per file hard limit, and one file per commit. 117 MB APK = 6 commits.
  The 3.3 audio shrink (48 -> 32 kbps) brought the APK from 117 MB to 78 MB, i.e. 4 parts.
- **Pages latency**: the live site lags the commit by 1-3 minutes. Do not conclude failure early.
- **Subfolders do not always publish**: uploading to `apps/` on the user site repo returned 404 for
  the file while the folder itself listed; root-level files always worked.
- **Audio offsets must be recomputed** whenever clips are regenerated: they are cumulative
  `dur + 0.3s`, and a stale offset makes the app play a different sentence (it looked like
  "wrong pronunciation" once).
- **Verification**: `tools read <mp3>` returns a transcript, which is the cheapest way to prove a
  clip at a given offset really says the expected German sentence.

## Signing

Keystore: `deutsch-release.jks` (CN=Deutsch, O=Mekky, C=EG), alias `deutsch`.
It is NOT in this repo. Builds 3.0 and newer share it, so they install over each other.
Installs over 2.x need the user's progress exported and imported, because 2.x was signed
with a different (lost) key.

## Speed of a full rebuild (measured)

- 9,148 clips with edge-tts, 20 concurrent requests: ~20 minutes.
- Merge + re-encode to 32 kbps: ~2.5 minutes.
- Write-back of 9,148 timestamps: seconds.
- APK zip + zipalign + sign: ~6 seconds.
- Upload 4 parts + 2 workflows through the browser: ~4 minutes.
- Release workflow + Pages: ~4 minutes.
Total ~35-40 minutes.
