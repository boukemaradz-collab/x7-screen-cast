#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REC="$ROOT/receiver"
OUT="$REC/out"
BT="/opt/android-sdk/build-tools/35.0.0"
AJ="/opt/android-sdk/platforms/android-34/android.jar"
KS="/home/antigravity/ScreenCast/k.jks"
KS_PASS="android"

VER="$(python3 -c 'import re, sys; print(re.search(r"APP_VERSION\s*=\s*\"([^\"]+)\"", open(sys.argv[1], encoding="utf-8").read()).group(1))' "$ROOT/sender/x7core.py")"
VCODE="$(python3 -c 'import re, sys; print(re.search(r"versionCode\s+(\d+)", open(sys.argv[1], encoding="utf-8").read()).group(1))' "$REC/app/build.gradle")"
VERSIONED_APK="$ROOT/NoursoftdzScrCast V${VER}.apk"

rm -rf "$OUT"
rm -f "$ROOT"/NoursoftdzScrCast\ V*.apk "$ROOT"/NoursoftdzScrCast_V*.apk
mkdir -p "$OUT/cls" "$OUT/gen"

echo "[1/5] Compiling resources with aapt2 (V${VER}, code ${VCODE})..."
"$BT/aapt2" compile --dir "$REC/app/src/main/res" -o "$OUT/res.zip"

echo "[2/5] Linking APK & generating R.java..."
"$BT/aapt2" link \
  -o "$OUT/base.apk" \
  -I "$AJ" \
  --manifest "$REC/app/src/main/AndroidManifest.xml" \
  --java "$OUT/gen" \
  --min-sdk-version 21 \
  --target-sdk-version 33 \
  --version-code "$VCODE" \
  --version-name "$VER" \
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
"$BT/apksigner" sign --ks "$KS" --ks-pass "pass:$KS_PASS" --out "$VERSIONED_APK" "$OUT/aligned.apk"
cp "$VERSIONED_APK" "$ROOT/NoursoftdzScrCast.apk"
cp "$VERSIONED_APK" "$ROOT/X7ScreenCast.apk"
cp "$VERSIONED_APK" "$ROOT/X7Receiver.apk"
rm -f "${VERSIONED_APK}.idsig"

ls -lh "$VERSIONED_APK" "$ROOT/NoursoftdzScrCast.apk" "$ROOT/X7ScreenCast.apk" "$ROOT/X7Receiver.apk"
echo "APK build complete: NoursoftdzScrCast V${VER}.apk"
