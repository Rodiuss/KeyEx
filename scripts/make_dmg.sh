#!/usr/bin/env bash
set -euo pipefail
NAME=KeyEx; DIST=dist; APP="$DIST/$NAME.app"
test -f "$DIST/keyex" || { echo "сначала: pyinstaller keyex.spec"; exit 1; }

# 1. .app-обёртка: открывает Terminal и запускает наш бинарник
cat > "$DIST/launcher.applescript" <<'AS'
on run
	set bin to POSIX path of (path to me) & "Contents/Resources/keyex"
	tell application "Terminal"
		activate
		do script "printf '\\e[8;32;110t'; clear; " & quoted form of bin
	end tell
end run
AS
rm -rf "$APP"
osacompile -o "$APP" "$DIST/launcher.applescript"

# 2. кладём бинарник и иконку внутрь бандла
cp "$DIST/keyex" "$APP/Contents/Resources/keyex"
chmod +x "$APP/Contents/Resources/keyex"
[ -f assets/icon.icns ] && cp assets/icon.icns "$APP/Contents/Resources/applet.icns"

# 3. ad-hoc подпись (локальный запуск). Для раздачи нужен Developer ID + нотаризация
codesign --force --deep --sign - "$APP" || true

# 4. DMG с ярлыком Applications
mkdir -p "$DIST/dmg"; cp -R "$APP" "$DIST/dmg/"; ln -sf /Applications "$DIST/dmg/Applications"
hdiutil create -volname "$NAME" -srcfolder "$DIST/dmg" -ov -format UDZO "$DIST/$NAME.dmg"
echo "готово: $DIST/$NAME.dmg"
