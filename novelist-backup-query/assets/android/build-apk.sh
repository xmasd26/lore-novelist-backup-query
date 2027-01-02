#!/usr/bin/env bash
# Build an offline APK from a single-file HTML query tool, using only
# Android SDK command-line tools (aapt2 / javac / d8 / zipalign / apksigner).
# Usage:
#   HTML=index.html OUT=novelist-query.apk \
#   ANDROID_SDK=$HOME/Android/Sdk JAVA_HOME=/path/to/jdk17 \
#   KEYSTORE=/path/outside/repo/release.jks KEY_ALIAS=release \
#   bash build-apk.sh
# Without KEYSTORE a throwaway test keystore is generated next to the output;
# test-signed APKs install for personal use but cannot be updated by a
# differently-signed build. Keep a real release keystore outside any repo.
set -euo pipefail
HTML="${HTML:?set HTML to the offline single-file HTML}"
OUT="${OUT:-novelist-query.apk}"
SDK="${ANDROID_SDK:-${ANDROID_HOME:-$HOME/Android/Sdk}}"
BT="$SDK/build-tools/34.0.0"
PLATFORM="$SDK/platforms/android-34/android.jar"
APP_ID="${APP_ID:-app.novelistquery}"
VERSION_CODE="${VERSION_CODE:-1}"
VERSION_NAME="${VERSION_NAME:-1.0}"
HERE="$(cd "$(dirname "$0")" && pwd)"
[ -n "${JAVA_HOME:-}" ] && export PATH="$JAVA_HOME/bin:$PATH"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/assets" "$WORK/classes" "$WORK/compiled"
cp "$HTML" "$WORK/assets/index.html"
# manifest with package/version for aapt2 linking
sed "s|<manifest |<manifest package=\"$APP_ID\" android:versionCode=\"$VERSION_CODE\" android:versionName=\"$VERSION_NAME\" |" \
  "$HERE/app/src/main/AndroidManifest.xml" > "$WORK/AndroidManifest.xml"
"$BT/aapt2" compile --dir "$HERE/app/src/main/res" -o "$WORK/compiled/res.zip"
"$BT/aapt2" link -o "$WORK/unsigned.apk" -I "$PLATFORM" \
  --manifest "$WORK/AndroidManifest.xml" \
  --min-sdk-version 26 --target-sdk-version 34 \
  -A "$WORK/assets" "$WORK/compiled/res.zip"
"${JAVA_HOME:+$JAVA_HOME/bin/}javac" -encoding UTF-8 -source 17 -target 17 \
  -classpath "$PLATFORM" -d "$WORK/classes" \
  "$HERE/app/src/main/java/app/novelistquery/MainActivity.java"
"$BT/d8" --lib "$PLATFORM" --min-api 26 --output "$WORK" \
  $(find "$WORK/classes" -name '*.class')
cd "$WORK" && zip -q unsigned.apk classes.dex && cd - >/dev/null
"$BT/zipalign" -f 4 "$WORK/unsigned.apk" "$WORK/aligned.apk"
KEYSTORE="${KEYSTORE:-}"
if [ -z "$KEYSTORE" ]; then
  KEYSTORE="$(dirname "$OUT")/test-keystore.jks"
  if [ ! -f "$KEYSTORE" ]; then
    "${JAVA_HOME:+$JAVA_HOME/bin/}keytool" -genkeypair -keystore "$KEYSTORE" \
      -alias test -keyalg RSA -keysize 2048 -validity 3650 \
      -storepass android -keypass android \
      -dname "CN=Novelist Query Test, O=personal, C=TW" >/dev/null 2>&1
    echo "generated TEST keystore: $KEYSTORE (personal trial only)"
  fi
  KEY_ALIAS="${KEY_ALIAS:-test}"; STOREPASS="${STOREPASS:-android}"; KEYPASS="${KEYPASS:-android}"
fi
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-key-alias "${KEY_ALIAS:?set KEY_ALIAS}" \
  ${STOREPASS:+--ks-pass "pass:$STOREPASS"} ${KEYPASS:+--key-pass "pass:$KEYPASS"} \
  --out "$OUT" "$WORK/aligned.apk"
"$BT/apksigner" verify "$OUT"
"$BT/aapt" dump permissions "$OUT" || true
echo "APK built: $OUT"
