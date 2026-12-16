#!/usr/bin/env python3
"""Bump versionCode / versionName inside the binary AndroidManifest.xml.

Usage: python3 bump_version.py assets/AndroidManifest.xml <versionCode> <versionName>

versionCode is the first INT attribute whose value matches the current code, found by
the 08 00 00 10 (size=8, dataType=INT) marker inside the manifest element. versionName is
a plain UTF-16 string in the string pool, so it must keep the same length ("3.4" -> "3.5").
"""
import struct, sys

path, new_code, new_name = sys.argv[1], int(sys.argv[2]), sys.argv[3]
d = bytearray(open(path, "rb").read())

i, patched = 0, False
while True:
    j = d.find(b"\x08\x00\x00\x10", i)
    if j < 0:
        break
    val = struct.unpack_from("<I", d, j + 4)[0]
    if val == new_code - 1:            # current versionCode
        struct.pack_into("<I", d, j + 4, new_code)
        patched = True
        break
    i = j + 1
if not patched:
    raise SystemExit("versionCode %d not found" % (new_code - 1))

old_name = new_name.rsplit(".", 1)[0] + "." + str(int(new_name.rsplit(".", 1)[1]) - 1)
tgt = old_name.encode("utf-16-le")
k = d.find(tgt)
if k < 0 or len(old_name) != len(new_name):
    raise SystemExit("versionName %r not found (must keep the same length)" % old_name)
d[k:k + len(tgt)] = new_name.encode("utf-16-le")

open(path, "wb").write(d)
print("versionCode ->", new_code, " versionName ->", new_name)
