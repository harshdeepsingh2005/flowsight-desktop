#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MACOS_DIR="$ROOT_DIR/apps/macos"
BUILD_DIR="$ROOT_DIR/build"
APP_NAME="FLOWSIGHT"
APP_BUNDLE="$BUILD_DIR/$APP_NAME.app"
SCRATCH_PATH="${FLOWSIGHT_SWIFT_SCRATCH:-/tmp/flowsight-swift-build}"

cd "$MACOS_DIR"
CLANG_MODULE_CACHE_PATH=/tmp/clang-module-cache swift build \
  --disable-sandbox \
  -c release \
  --scratch-path "$SCRATCH_PATH" \
  -Xswiftc -module-cache-path -Xswiftc /tmp/swift-module-cache \
  --product FlowsightShell

BIN_PATH="$SCRATCH_PATH/release/FlowsightShell"
if [[ ! -x "$BIN_PATH" ]]; then
  echo "Expected binary not found at $BIN_PATH" >&2
  exit 1
fi

rm -rf "$APP_BUNDLE"
mkdir -p "$APP_BUNDLE/Contents/MacOS" "$APP_BUNDLE/Contents/Resources"
COPYFILE_DISABLE=1 cp "$BIN_PATH" "$APP_BUNDLE/Contents/MacOS/$APP_NAME"

cat > "$APP_BUNDLE/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>en</string>
  <key>CFBundleExecutable</key>
  <string>FLOWSIGHT</string>
  <key>CFBundleIdentifier</key>
  <string>com.flowsight.desktop</string>
  <key>CFBundleInfoDictionaryVersion</key>
  <string>6.0</string>
  <key>CFBundleName</key>
  <string>FLOWSIGHT</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>0.1.0</string>
  <key>CFBundleVersion</key>
  <string>1</string>
  <key>LSMinimumSystemVersion</key>
  <string>14.0</string>
  <key>LSUIElement</key>
  <true/>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>NSScreenCaptureUsageDescription</key>
  <string>FLOWSIGHT captures your permitted screen or window on demand to answer questions and ground UI actions.</string>
</dict>
</plist>
PLIST

find "$APP_BUNDLE" -name '._*' -delete
codesign --force --deep --sign - "$APP_BUNDLE"
echo "Packaged $APP_BUNDLE"
