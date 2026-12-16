#!/usr/bin/env bash
# Build, align and sign the APK.
#   KS=/path/deutsch-release.jks KS_PASS=... [KS_ALIAS=deutsch] bash build_apk.sh <assets-dir> <out.apk>
# Needs: zip, $BT/zipalign, $BT/apksigner (Android build-tools 33+).
set -euo pipefail
SRC="${1:?assets dir}"; OUT="${2:?out apk}"
BT="${BT:-/opt/android/build-tools/33.0.2}"
KS="${KS:?keystore path}"; KS_PASS="${KS_PASS:?keystore password}"; KS_ALIAS="${KS_ALIAS:-deutsch}"

cd "$SRC"
rm -f /tmp/_unsigned.apk /tmp/_aligned.apk
zip -q -r -X /tmp/_unsigned.apk AndroidManifest.xml assets classes.dex res resources.arsc
"$BT/zipalign" -p -f 4 /tmp/_unsigned.apk /tmp/_aligned.apk
"$BT/apksigner" sign --ks "$KS" --ks-pass "pass:$KS_PASS" --key-pass "pass:$KS_PASS" \
  --ks-key-alias "$KS_ALIAS" --out "$OUT" /tmp/_aligned.apk
"$BT/apksigner" verify "$OUT"
ls -l "$OUT"; md5sum "$OUT"
echo "parts: split -b 23000000 -d -a 1 $OUT /tmp/parts-"
