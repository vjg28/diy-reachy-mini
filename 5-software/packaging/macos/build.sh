#!/bin/bash
# Build Reachy.app and Reachy-<version>.dmg (unsigned; see sign_and_notarize.sh).
#
#   packaging/macos/build.sh                      build; ask whether to seed ~/.reachy/calibration.json
#   packaging/macos/build.sh --seed-calibration   build and seed it without asking (if it is missing)
#   packaging/macos/build.sh --no-seed            build only (CI)
#
# Needs: macOS with the Xcode command line tools (swiftc, lipo, iconutil, hdiutil, codesign) and
# uv on PATH. Downloads the pinned uv for arm64 and x86_64 once (packaging/.cache, checksummed).
# Output: packaging/dist/Reachy.app and packaging/dist/Reachy-<version>.dmg
set -euo pipefail

seed="ask"
for arg in "$@"; do
    case "$arg" in
        --seed-calibration) seed="yes" ;;
        --no-seed) seed="no" ;;
        -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
        *) echo "unknown option: $arg" >&2; exit 2 ;;
    esac
done

HERE="$(cd "$(dirname "$0")" && pwd)"
PKG="$(dirname "$HERE")"
ROOT="$(dirname "$PKG")"
BUILD="$PKG/build/macos"
DIST="$PKG/dist"
APP="$DIST/Reachy.app"
MIN_MACOS="15.0"  # opencv-python 5.1's macOS wheels need macOS 15 (both arm64 and x86_64)
PY="uv run --no-project --python 3.13 python"

for tool in uv swiftc lipo iconutil hdiutil codesign; do
    command -v "$tool" >/dev/null || { echo "missing: $tool" >&2; exit 1; }
done

rm -rf "$BUILD" "$APP"
mkdir -p "$BUILD" "$DIST"

echo "==> payload (wheel, pinned requirements, defaults)"
$PY "$PKG/common/stage.py" "$BUILD/payload" >/dev/null
VERSION="$(cat "$BUILD/payload/version")"
BUILD_ID="$(cat "$BUILD/payload/build-id")"

echo "==> uv (pinned, checksummed), universal"
UV_ARM="$($PY "$PKG/common/fetch_uv.py" aarch64-apple-darwin)"
UV_X86="$($PY "$PKG/common/fetch_uv.py" x86_64-apple-darwin)"
mkdir -p "$BUILD/uv"
lipo -create "$UV_ARM" "$UV_X86" -output "$BUILD/uv/uv"
chmod 755 "$BUILD/uv/uv"

echo "==> icon"
uv run --no-project --python 3.13 --with pillow python "$PKG/common/make_icon.py" "$BUILD/icon" >/dev/null
iconutil -c icns "$BUILD/icon/Reachy.iconset" -o "$BUILD/icon/Reachy.icns"

echo "==> launcher (Swift, arm64 + x86_64)"
for arch in arm64 x86_64; do
    swiftc -O -swift-version 5 -target "$arch-apple-macos13.0" "$HERE/Reachy.swift" -o "$BUILD/Reachy-$arch"
    swiftc -O -swift-version 5 -target "$arch-apple-macos13.0" "$BUILD/payload/micvol.swift" -o "$BUILD/micvol-$arch" \
        2>/dev/null || swiftc -O -target "$arch-apple-macos13.0" "$BUILD/payload/micvol.swift" -o "$BUILD/micvol-$arch"
done
lipo -create "$BUILD/Reachy-arm64" "$BUILD/Reachy-x86_64" -output "$BUILD/Reachy"
lipo -create "$BUILD/micvol-arm64" "$BUILD/micvol-x86_64" -output "$BUILD/micvol"

echo "==> Reachy.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/uv"
cp "$BUILD/Reachy" "$APP/Contents/MacOS/Reachy"
cp "$BUILD/uv/uv" "$APP/Contents/Resources/uv/uv"
cp "$BUILD/micvol" "$APP/Contents/Resources/micvol"
cp "$HERE/bootstrap.sh" "$APP/Contents/Resources/bootstrap.sh"
chmod 755 "$APP/Contents/MacOS/Reachy" "$APP/Contents/Resources/bootstrap.sh" "$APP/Contents/Resources/micvol"
cp "$BUILD/icon/Reachy.icns" "$APP/Contents/Resources/Reachy.icns"
cp -R "$BUILD/payload" "$APP/Contents/Resources/payload"
printf 'APPL????' > "$APP/Contents/PkgInfo"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key><string>en</string>
    <key>CFBundleExecutable</key><string>Reachy</string>
    <key>CFBundleIdentifier</key><string>dev.reachy-hobby.app</string>
    <key>CFBundleName</key><string>Reachy</string>
    <key>CFBundleDisplayName</key><string>Reachy</string>
    <key>CFBundleIconFile</key><string>Reachy</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
    <key>CFBundleShortVersionString</key><string>$VERSION</string>
    <key>CFBundleVersion</key><string>$BUILD_ID</string>
    <key>LSMinimumSystemVersion</key><string>$MIN_MACOS</string>
    <key>LSApplicationCategoryType</key><string>public.app-category.utilities</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>NSPrincipalClass</key><string>NSApplication</string>
    <key>NSCameraUsageDescription</key><string>Reachy sees through the camera in its head: to show you its view and to look at people.</string>
    <key>NSMicrophoneUsageDescription</key><string>Reachy listens through the microphone in its head: to hear its name, to talk with you and to check that its power is on.</string>
    <key>NSHumanReadableCopyright</key><string>Robot design CC BY-NC-SA 4.0 by Pollen Robotics; hobby build, non-commercial.</string>
</dict>
</plist>
PLIST
plutil -lint "$APP/Contents/Info.plist" >/dev/null

# Ad-hoc signature (not a Developer ID): Apple Silicon needs every binary signed, and it gives
# the app one stable identity for the camera and microphone permissions.
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"

echo "==> dmg"
DMG="$DIST/Reachy-$VERSION.dmg"
STAGE="$BUILD/dmg"
rm -rf "$STAGE" "$DMG"
mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
cat > "$STAGE/Read me first.txt" <<'TXT'
Installing Reachy

1. Drag Reachy onto the Applications folder.
2. Open Applications, then RIGHT-click Reachy and choose Open (not a double-click, the first
   time only). macOS warns that the app is from an unidentified developer: click Open.
   On recent macOS, if there is no Open button: System Settings > Privacy & Security,
   scroll down, click "Open Anyway" next to Reachy.
3. The first launch installs Reachy's software. It needs the internet and takes a few
   minutes. After that Reachy starts in a few seconds.
4. When macOS asks, allow Reachy to use the camera and the microphone.

Every day: plug the robot's USB cable into the Mac, switch the robot on, open Reachy.
Your browser shows Reachy's page. To stop, quit Reachy from the Dock (right-click > Quit):
the robot goes to sleep.
TXT
hdiutil create -quiet -volname "Reachy" -srcfolder "$STAGE" -fs HFS+ -format UDZO -ov "$DMG"
echo "built $DMG ($(du -h "$DMG" | cut -f1))"

# Offer to seed the owner's calibration: the app reads ~/.reachy/calibration.json first and only
# copies its bundled default (this repo's calibration.json at build time) when there is none.
CAL_SRC="$ROOT/calibration.json"
CAL_DST="$HOME/.reachy/calibration.json"
if [[ -f "$CAL_SRC" && ! -e "$CAL_DST" && "$seed" != "no" ]]; then
    if [[ "$seed" == "ask" && -t 0 ]]; then
        read -r -p "Copy this repo's calibration.json to $CAL_DST for the app? [y/N] " ans
        [[ "$ans" =~ ^[Yy] ]] && seed="yes"
    fi
    if [[ "$seed" == "yes" ]]; then
        mkdir -p "$(dirname "$CAL_DST")"
        cp "$CAL_SRC" "$CAL_DST"
        echo "seeded $CAL_DST"
    elif [[ "$seed" == "ask" ]]; then
        echo "note: $CAL_DST does not exist; the app will copy its bundled default (this repo's calibration.json)"
        echo "      on first launch. Seed it now with: $0 --seed-calibration"
    fi
fi
