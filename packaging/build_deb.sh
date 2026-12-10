#!/usr/bin/env bash
# Construit dist/livechat-desktop_<version>_amd64.deb à partir du dossier dist/livechat-desktop/
# (produit par PyInstaller). Usage : packaging/build_deb.sh <version>
set -euo pipefail

VERSION="$1"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PKG="$(mktemp -d)"
trap 'rm -rf "$PKG"' EXIT

# L'appli (dossier) dans /opt : pas de décompression à chaque lancement, contrairement au binaire seul
mkdir -p "$PKG/DEBIAN" "$PKG/opt" "$PKG/usr/bin" "$PKG/usr/share/applications" "$PKG/usr/share/pixmaps"
cp -a "$ROOT/dist/livechat-desktop" "$PKG/opt/livechat-desktop"
ln -s /opt/livechat-desktop/livechat-desktop "$PKG/usr/bin/livechat-desktop"
cp "$ROOT/livechat_desktop/assets/icons/wilson_maillard.png" "$PKG/usr/share/pixmaps/livechat-desktop.png"

cat > "$PKG/usr/share/applications/livechat-desktop.desktop" <<DESKTOP
[Desktop Entry]
Name=LiveChat Desktop
Comment=A desktop overlay for LiveChat
Exec=/usr/bin/livechat-desktop %U
Icon=livechat-desktop
Terminal=false
Type=Application
Categories=Utility;
MimeType=x-scheme-handler/livechat-desktop;
DESKTOP

cat > "$PKG/DEBIAN/control" <<CONTROL
Package: livechat-desktop
Version: ${VERSION}
Architecture: amd64
Maintainer: Romain Guillon
Installed-Size: $(du -sk "$PKG" | cut -f1)
Depends: libxcb-cursor0
Section: utils
Priority: optional
Description: A desktop overlay for LiveChat built with PyQt6
CONTROL

# Enregistre le protocole livechat-desktop:// (retour de la connexion Discord) pour tout le système
cat > "$PKG/DEBIAN/postinst" <<'POSTINST'
#!/bin/sh
set -e
command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
POSTINST
chmod 755 "$PKG/DEBIAN/postinst"

# xz : le .deb est nettement plus petit qu'avec gzip (le binaire seul est déjà compressé, pas le dossier)
dpkg-deb --root-owner-group -Zxz -z9 --build "$PKG" "$ROOT/dist/livechat-desktop_${VERSION}_amd64.deb"
