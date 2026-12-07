#!/usr/bin/env bash
# Build the local LiveBridge Alpha .app around the existing Python engine.
#
# Usage:
#   scripts/build_app.sh                 # release build into ./dist/LiveBridge.app
#   LIVEBRIDGE_BUILD_CONFIG=debug scripts/build_app.sh
#   LIVEBRIDGE_DIST_DIR=/tmp/out scripts/build_app.sh
#
# The bundle is ad-hoc signed for local use only. It is not notarized and
# must not be distributed as-is.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PACKAGE="$ROOT/apps/LiveBridgeMac"
DIST="${LIVEBRIDGE_DIST_DIR:-$ROOT/dist}"
CONFIG="${LIVEBRIDGE_BUILD_CONFIG:-release}"
APP="$DIST/LiveBridge.app"

if ! command -v swift >/dev/null 2>&1; then
  echo "swift is required to build the macOS app (install the Xcode command line tools)." >&2
  exit 1
fi

swift build --package-path "$PACKAGE" -c "$CONFIG"
BIN_DIR="$(swift build --package-path "$PACKAGE" -c "$CONFIG" --show-bin-path)"
BIN="$BIN_DIR/LiveBridgeMac"
if [[ ! -x "$BIN" ]]; then
  echo "Build produced no executable at $BIN" >&2
  exit 1
fi

rm -rf "$APP"
install -d "$APP/Contents/MacOS" "$APP/Contents/Resources"
install -m 0755 "$BIN" "$APP/Contents/MacOS/LiveBridgeMac"

cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleDevelopmentRegion</key>
	<string>en</string>
	<key>CFBundleDisplayName</key>
	<string>LiveBridge Alpha</string>
	<key>CFBundleExecutable</key>
	<string>LiveBridgeMac</string>
	<key>CFBundleIdentifier</key>
	<string>local.livebridge.alpha</string>
	<key>CFBundleInfoDictionaryVersion</key>
	<string>6.0</string>
	<key>CFBundleName</key>
	<string>LiveBridge</string>
	<key>CFBundlePackageType</key>
	<string>APPL</string>
	<key>CFBundleShortVersionString</key>
	<string>0.1.0-alpha</string>
	<key>CFBundleVersion</key>
	<string>1</string>
	<key>LSApplicationCategoryType</key>
	<string>public.app-category.music</string>
	<key>LSMinimumSystemVersion</key>
	<string>13.0</string>
	<key>NSHighResolutionCapable</key>
	<true/>
	<key>NSHumanReadableCopyright</key>
	<string>Local alpha build. Not a compatibility guarantee.</string>
</dict>
</plist>
PLIST

if command -v codesign >/dev/null 2>&1; then
  codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || {
    echo "warning: ad-hoc codesign failed; the app may still run locally." >&2
  }
fi

if "$APP/Contents/MacOS/LiveBridgeMac" --self-test >/dev/null 2>&1; then
  echo "Engine check: OK"
else
  echo "Engine check: FAILED (run the app from the repository checkout or set LIVEBRIDGE_ENGINE)" >&2
fi

echo "$APP"
