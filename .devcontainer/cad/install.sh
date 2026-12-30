#!/bin/bash
set -euo pipefail

apt-get update
apt-get install -y --no-install-recommends \
    curl ca-certificates xvfb xauth x11-utils openbox x11vnc novnc websockify scrot \
    libgl1 libgl1-mesa-dri libegl1 libopengl0 libxkbcommon-x11-0 libxcb-cursor0 libnss3 libsm6 \
    libice6 libdbus-1-3 libasound2
rm -rf /var/lib/apt/lists/*

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
cd "$scratch"

download() {
    curl -fsSL --retry 3 "$1" -o "$2"
    printf '%s  %s\n' "$3" "$2" | sha256sum -c
}

extract() {
    chmod +x "$1"
    "./$1" --appimage-extract >/dev/null
    local appdir
    appdir=$(realpath squashfs-root)
    test -x "$appdir/AppRun"
    mv "$appdir" "$2"
    rm -f squashfs-root
    chmod -R a+rX "$2"
}

case "$(dpkg --print-architecture)" in
    amd64)
        kicad=kicad-10.0.9-x86_64-lite.AppImage
        download "https://downloads.kicad.org/kicad/linux/explore/stable/download/$kicad.tar" "$kicad.tar" \
            3a6e39b5031b4a144ae78f0fa4bbccb4aa347e8cb5d568f757faa14bc3379133
        tar -xf "$kicad.tar" "$kicad"
        extract "$kicad" /opt/kicad
        for command in kicad kicad-cli pcbnew eeschema; do
            printf '#!/bin/sh\nexec /opt/kicad/AppRun %s "$@"\n' "$command" >"/usr/local/bin/$command"
            chmod 0755 "/usr/local/bin/$command"
        done
        arch=x86_64
        sha=e2028091b1e4168ce75f62f49e9a6694932f7865911a712efed1368ee96c39b2
        ;;
    arm64)
        # KiCad's release AppImage is x86-64. Use the distribution build here.
        apt-get update
        apt-get install -y --no-install-recommends kicad
        rm -rf /var/lib/apt/lists/*
        arch=aarch64
        sha=6615a77b55c613bb5b9faeff87c37ef74cd6c67458b3c2af619fa1ebdfe8c181
        ;;
    *) echo 'CAD install supports amd64 and arm64.' >&2; exit 1 ;;
esac
freecad="FreeCAD_26.3-Linux-$arch.AppImage"
download "https://github.com/FreeCAD/FreeCAD/releases/download/26.3/$freecad" "$freecad" "$sha"
extract "$freecad" /opt/freecad
ln -s /opt/freecad/AppRun /usr/local/bin/freecad
printf '#!/bin/sh\nexec /opt/freecad/AppRun freecadcmd "$@"\n' >/usr/local/bin/freecadcmd
chmod 0755 /usr/local/bin/freecadcmd
