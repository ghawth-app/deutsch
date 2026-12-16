#!/usr/bin/env python3
"""Write freshly computed timestamps back into the app.

Usage: python3 write_back.py <assets-dir> <manifest.json> <offsets.json>

Touches three places:
  * every data/*.js entry's "a": [chunk, start, dur]
  * window.AUDMAP in index.html (standalone words -> audio/15-any-*)
  * D.spelling.letters[].a in index.html (alphabet -> audio/14-spell-*)

Run build_audio.py first; running this with stale offsets makes the app play the
wrong sentence.
"""
import json, os, re, sys

ASSETS, MANIFEST, OFFSETS = sys.argv[1], sys.argv[2], sys.argv[3]
manifest = json.load(open(MANIFEST, encoding="utf-8"))
offsets = json.load(open(OFFSETS, encoding="utf-8"))


def chunk_of(audio_file):
    """'10-sent-a2-2.mp3' -> 1 (the index inside the section's audio list)."""
    stem = audio_file.rsplit(".", 1)[0]
    return int(stem.rsplit("-", 1)[1]) - 1


def main():
    per_file = {}
    for audio_file, items in manifest.items():
        ch = chunk_of(audio_file)
        for i, it in enumerate(items):
            ref = it["ref"]
            if ref["kind"] == "data":
                o = offsets[audio_file][i]
                per_file.setdefault(ref["file"], {})[ref["idx"]] = [ch, o[1], o[2]]

    for rel, upd in per_file.items():
        path = os.path.join(ASSETS, rel)
        s = open(path, encoding="utf-8").read()
        m = re.search(r"=\s*(\[.*\]);?\s*$", s, re.S)
        data = json.loads(m.group(1).rstrip().rstrip(";"))
        out = []

        def collect(node):
            if isinstance(node, dict):
                if "de" in node and "a" in node:
                    out.append(node)
                for v in node.values():
                    collect(v)
            elif isinstance(node, list):
                for v in node:
                    collect(v)

        collect(data)
        if len(out) != len(upd):
            raise SystemExit("%s: %d entries but %d offsets" % (rel, len(out), len(upd)))
        for idx, e in enumerate(out):
            e["a"] = upd[idx]
        open(path, "w", encoding="utf-8").write(
            s[:m.start(1)] + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";")
        print("wrote", rel, len(out))

    path = os.path.join(ASSETS, "index.html")
    s = open(path, encoding="utf-8").read()

    m = re.search(r"window\.AUDMAP=(\{.*?\});\n", s, re.S)
    audmap = json.loads(m.group(1))
    for audio_file, items in manifest.items():
        for i, it in enumerate(items):
            if it["ref"]["kind"] == "audmap":
                o = offsets[audio_file][i]
                audmap[it["ref"]["key"]] = [chunk_of(audio_file), o[1], o[2]]
    s = s[:m.start(1)] + json.dumps(audmap, ensure_ascii=False, separators=(",", ":")) + s[m.end(1):]

    spell = {}
    for audio_file, items in manifest.items():
        for i, it in enumerate(items):
            if it["ref"]["kind"] == "spell":
                o = offsets[audio_file][i]
                spell[it["ref"]["idx"]] = [chunk_of(audio_file), o[1], o[2]]
    i0 = s.find("D.spelling = {")
    seg = s[i0:i0 + 9000]
    counter = [0]

    def repl(mo):
        k = counter[0]
        counter[0] += 1
        a = spell.get(k)
        return "a: [%d, %d, %d]" % (a[0], a[1], a[2]) if a else mo.group(0)

    s = s[:i0] + re.sub(r"a: \[\d+, \d+, \d+\]", repl, seg) + s[i0 + 9000:]
    open(path, "w", encoding="utf-8").write(s)
    print("AUDMAP", len(audmap), "spelling", len(spell))


if __name__ == "__main__":
    main()
