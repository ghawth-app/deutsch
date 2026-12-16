#!/usr/bin/env python3
"""Build the list of every audio clip the app needs, in playback order.

Usage: python3 manifest.py <assets-dir> > manifest.json

For each merged mp3 file it emits the ordered texts, plus a `ref` telling
write_back.py where that clip's [chunk,start,dur] has to be written:
  {"kind":"data","file":"data/v23/1-sent-a1.js","idx":12}
  {"kind":"audmap","key":"der Mann"}
  {"kind":"spell","idx":3}
"""
import json, os, re, sys

ASSETS = sys.argv[1] if len(sys.argv) > 1 else "assets"

# section -> audio file prefix (keep in sync with SEC_AUDIO in index.html)
AUDIO = {
    "sent-a1": "9-sent-a1-", "top-a1": "5-top-a1-", "gram-a1": "2-gram-a1-",
    "sent-a2": "10-sent-a2-", "top-a2": "5-11-top-a2-", "gram-a2": "6-9-gram-a2-",
    "sent-b1": "11-sent-b1-", "top-b1": "5-top-b1-", "gram-b1": "6-gram-b1-",
    "sent-b2": "12-sent-b2-", "top-b2": "12-top-b2-", "gram-b2": "13-gram-b2-",
    "sent-c1": "14-sent-c1-", "top-c1": "14-top-c1-", "gram-c1": "14-gram-c1-",
    "sent-c2": "14-sent-c2-", "top-c2": "14-top-c2-", "gram-c2": "14-gram-c2-",
    "spell": "14-spell-", "any": "15-any-",
}

# only the data files index.html actually loads
FILES = {
    "data/1-gram-a1.js": "gram-a1", "data/10-gram-b2.js": "gram-b2",
    "data/14-gram-c1.js": "gram-c1", "data/14-gram-c2.js": "gram-c2",
    "data/14-sent-c1.js": "sent-c1", "data/14-sent-c2.js": "sent-c2",
    "data/14-top-c1.js": "top-c1", "data/14-top-c2.js": "top-c2",
    "data/2-6-top-a2.js": "top-a2", "data/2-top-b1.js": "top-b1",
    "data/3-4-gram-a2.js": "gram-a2", "data/3-gram-b1.js": "gram-b1",
    "data/3-top-a1.js": "top-a1", "data/9-top-b2.js": "top-b2",
    "data/v23/1-sent-a1.js": "sent-a1", "data/v23/2-sent-a2.js": "sent-a2",
    "data/v23/3-sent-b1.js": "sent-b1", "data/v23/4-sent-b2.js": "sent-b2",
}


def load(path):
    s = open(path, encoding="utf-8").read()
    m = re.search(r"=\s*(\[.*\]);?\s*$", s, re.S)
    return json.loads(m.group(1).rstrip().rstrip(";"))


def collect(node, out=None):
    if out is None:
        out = []
    if isinstance(node, dict):
        if "de" in node and "a" in node:
            out.append(node)
        for v in node.values():
            collect(v, out)
    elif isinstance(node, list):
        for v in node:
            collect(v, out)
    return out


def main():
    manifest = {}

    def add(audio_file, text, ref):
        manifest.setdefault(audio_file, []).append({"text": text, "ref": ref})

    for rel, sec in FILES.items():
        items = collect(load(os.path.join(ASSETS, rel)))
        by_chunk = {}
        for idx, e in enumerate(items):
            by_chunk.setdefault(e["a"][0], []).append((e["a"][1], idx, e))
        for chunk, lst in by_chunk.items():
            lst.sort(key=lambda t: t[0])
            audio_file = AUDIO[sec] + str(chunk + 1) + ".mp3"
            for _, idx, e in lst:
                add(audio_file, e["de"], {"kind": "data", "file": rel, "idx": idx})

    html = open(os.path.join(ASSETS, "index.html"), encoding="utf-8").read()

    m = re.search(r"window\.AUDMAP=(\{.*?\});\n", html, re.S)
    audmap = json.loads(m.group(1))
    order = {}
    for key, v in audmap.items():
        order.setdefault(v[0], []).append((v[1], key))
    for chunk, lst in order.items():
        lst.sort(key=lambda t: t[0])
        audio_file = AUDIO["any"] + str(chunk + 1) + ".mp3"
        for _, key in lst:
            add(audio_file, key, {"kind": "audmap", "key": key})

    i = html.find("D.spelling = {")
    seg = html[i:i + 9000]
    letters = re.findall(r'\{ de: "([^"]+)"[^}]*?a: \[(\d+), (\d+), (\d+)\]', seg)
    for n, (de, chunk, _s, _d) in enumerate(letters):
        add(AUDIO["spell"] + str(int(chunk) + 1) + ".mp3", de, {"kind": "spell", "idx": n})

    json.dump(manifest, sys.stdout, ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main()
