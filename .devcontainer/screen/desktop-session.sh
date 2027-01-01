#!/bin/bash
# Runs the noVNC desktop in either the workspace or the Open WebUI sandbox runner.
set -euo pipefail

export DISPLAY=:99
export XAUTHORITY="/tmp/ollama-lab-cad-$(id -u)/Xauthority"
export LIBGL_ALWAYS_SOFTWARE=1
export QT_X11_NO_MITSHM=1
host=${CAD_SCREEN_HOST:-127.0.0.1}
port=${CAD_SCREEN_PORT:-6081}
state=${XAUTHORITY%/*}
url="http://127.0.0.1:$port/vnc.html?autoconnect=true"

if [[ ${1:-} == serve ]]; then
    umask 077
    touch "$XAUTHORITY"
    xauth -f "$XAUTHORITY" add "$DISPLAY" . "$(mcookie)"
    pids=()
    cleanup() {
        for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
        wait || true
    }
    trap cleanup EXIT
    trap 'exit 0' TERM INT
    Xvfb "$DISPLAY" -screen 0 1600x1000x24 -nolisten tcp -auth "$XAUTHORITY" &
    pids+=("$!")
    for ((attempt=0; attempt<50; attempt++)); do
        if xdpyinfo >/dev/null 2>&1; then break; fi
        if ! kill -0 "${pids[0]}" 2>/dev/null; then exit 1; fi
        sleep 0.1
    done
    xdpyinfo >/dev/null
    openbox &
    pids+=("$!")
    x11vnc -display "$DISPLAY" -auth "$XAUTHORITY" -localhost -rfbport 5909 -forever -shared -nopw -noxdamage &
    pids+=("$!")
    websockify --web /usr/share/novnc "$host:$port" 127.0.0.1:5909 &
    pids+=("$!")
    wait -n "${pids[@]}"
    exit 1
fi

install -d -m 0700 "$state"
if ! curl -fs --max-time 1 "$url" >/dev/null; then
    nohup flock -n -F "$state/lock" bash "$0" serve </dev/null >>"$state/screen.log" 2>&1 &
    for ((attempt=0; attempt<100; attempt++)); do
        if xdpyinfo >/dev/null 2>&1 && curl -fs --max-time 1 "$url" >/dev/null; then break; fi
        sleep 0.1
    done
fi
if ! xdpyinfo >/dev/null 2>&1 || ! curl -fs --max-time 1 "$url" >/dev/null; then
    printf 'CAD desktop failed to start. See %s/screen.log\n' "$state" >&2
    exit 1
fi
app=${CAD_SCREEN_APP:-}
args=()
if [[ ${1:-} == open && $# == 2 ]]; then
    root=$(realpath -e -- "${CAD_SCREEN_ROOT:-/workspace}")
    file=$(realpath -e -- "$2")
    if [[ $file != "$root/"* || ! -f $file ]]; then
        printf 'Choose an existing CAD file inside %s.\n' "$root" >&2
        exit 1
    fi
    case ${file,,} in
        *.fcstd|*.step|*.stp|*.fcmacro) app=freecad ;;
        *.kicad_pro) app=kicad ;;
        *.kicad_pcb|*.kicad_mod) app=pcbnew ;;
        *.kicad_sch) app=eeschema ;;
        *) printf 'Unsupported CAD file type.\n' >&2; exit 1 ;;
    esac
    args=("$file")
elif (( $# != 0 )); then
    printf 'Use cad-screen or cad-screen open FILE.\n' >&2
    exit 1
elif [[ -n $app && $app != kicad && $app != freecad ]]; then
    printf 'Use make screen APP=kicad or APP=freecad.\n' >&2
    exit 1
fi
if [[ -n $app ]]; then
    nohup "$app" "${args[@]}" </dev/null >>"$state/$app.log" 2>&1 &
fi
printf 'CAD desktop: %s\n' "$url"
