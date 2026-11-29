#!/bin/bash
# Stub: sign Reachy.app with a Developer ID and notarize the dmg, so it opens with a double-click.
# Not used yet: the app ships unsigned (ad-hoc), opened the first time with right-click > Open.
#
# When there is an Apple Developer account (99 USD/year):
#   1. Create a "Developer ID Application" certificate in Xcode or developer.apple.com; it lands
#      in the login keychain.
#   2. Store notary credentials once:
#        xcrun notarytool store-credentials reachy-notary --apple-id <id> --team-id <TEAM> --password <app-specific>
#   3. Fill in IDENTITY below and run this after packaging/macos/build.sh.
set -euo pipefail

IDENTITY="${REACHY_SIGN_IDENTITY:-}"     # e.g. "Developer ID Application: Name (TEAMID)"
PROFILE="${REACHY_NOTARY_PROFILE:-reachy-notary}"
DIST="$(cd "$(dirname "$0")/.." && pwd)/dist"
APP="$DIST/Reachy.app"
DMG="$(ls "$DIST"/Reachy-*.dmg 2>/dev/null | head -1)"

if [[ -z "$IDENTITY" ]]; then
    echo "not set up yet: set REACHY_SIGN_IDENTITY (see the comments in this file)" >&2
    exit 1
fi

# Inner binaries first, then the app, with the hardened runtime. The launcher starts Python
# from Application Support (outside the bundle); that Python is not signed by us, which the
# hardened runtime allows for child processes. Camera/mic need these entitlements:
ENT="$(mktemp)"
cat > "$ENT" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>com.apple.security.device.camera</key><true/>
  <key>com.apple.security.device.audio-input</key><true/>
</dict></plist>
PLIST
for bin in "$APP/Contents/Resources/uv/uv" "$APP/Contents/Resources/micvol"; do
    codesign --force --options runtime --timestamp --sign "$IDENTITY" "$bin"
done
codesign --force --options runtime --timestamp --entitlements "$ENT" --sign "$IDENTITY" "$APP"
codesign --verify --deep --strict "$APP"

# Rebuild the dmg around the signed app (build.sh's dmg step), then:
echo "TODO: rebuild $DMG from the signed app, then:"
echo "  xcrun notarytool submit \"$DMG\" --keychain-profile $PROFILE --wait"
echo "  xcrun stapler staple \"$DMG\""
