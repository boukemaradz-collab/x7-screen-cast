#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REC="$ROOT/receiver"
OUT="$REC/out"
BT="/opt/android-sdk/build-tools/35.0.0"
AJ="/opt/android-sdk/platforms/android-34/android.jar"
KS="/home/antigravity/ScreenCast/k.jks"
KS_PASS="android"

rm -rf "$OUT"
mkdir -p "$OUT/cls" "$OUT/gen"

echo "[1/5] Compiling resources with aapt2..."
"$BT/aapt2" compile --dir "$REC/app/src/main/res" -o "$OUT/res.zip"

echo "[2/5] Linking APK & generating R.java..."
"$BT/aapt2" link \
  -o "$OUT/base.apk" \
  -I "$AJ" \
  --manifest "$REC/app/src/main/AndroidManifest.xml" \
  --java "$OUT/gen" \
  --min-sdk-version 21 \
  --target-sdk-version 33 \
  --version-code 4 \
  --version-name 3.0 \
  "$OUT/res.zip"

echo "[3/5] Compiling Java sources..."
JAVA_FILES=()
while IFS= read -r -d '' f; do
  JAVA_FILES+=("$f")
done < <(find "$OUT/gen" "$REC/app/src/main/java" -name '*.java' -print0)

javac -encoding UTF-8 -Xlint:-deprecation -source 8 -target 8 -cp "$AJ" -d "$OUT/cls" "${JAVA_FILES[@]}"

echo "[4/5] Converting bytecode with d8..."
CLASS_FILES=()
while IFS= read -r -d '' f; do
  CLASS_FILES+=("$f")
done < <(find "$OUT/cls" -name '*.class' -print0)

"$BT/d8" --lib "$AJ" --min-api 21 --output "$OUT" "${CLASS_FILES[@]}"

echo "[5/5] Packaging, aligning, and signing APK..."
cp "$OUT/base.apk" "$OUT/app.apk"
(cd "$OUT" && zip -qj app.apk classes.dex)
"$BT/zipalign" -f 4 "$OUT/app.apk" "$OUT/aligned.apk"
"$BT/apksigner" sign --ks "$KS" --ks-pass "pass:$KS_PASS" --out "$ROOT/NoursoftdzScrCast.apk" "$OUT/aligned.apk"
cp "$ROOT/NoursoftdzScrCast.apk" "$ROOT/X7ScreenCast.apk"
cp "$ROOT/NoursoftdzScrCast.apk" "$ROOT/X7Receiver.apk"
rm -f "$ROOT/NoursoftdzScrCast.apk.idsig"

ls -lh "$ROOT/NoursoftdzScrCast.apk" "$ROOT/X7ScreenCast.apk" "$ROOT/X7Receiver.apk"
echo "APK build complete."
