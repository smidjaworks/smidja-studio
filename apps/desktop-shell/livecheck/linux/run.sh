#!/bin/sh

# The Linux window check inside its container (scripts/window-check-linux.py): a virtual display
# with a window manager, a session bus with the accessibility tree on it, then checks.py.
# Nothing here reaches the host's screen.

set -e

cd "$(dirname "$0")"

export HOME=/tmp/fox DISPLAY=:7 XDG_SESSION_TYPE=x11 XDG_RUNTIME_DIR=/tmp/run GDK_BACKEND=x11
# No GPU in a container, and WebKit's sandbox needs user namespaces it may not have.
export LIBGL_ALWAYS_SOFTWARE=1 WEBKIT_DISABLE_DMABUF_RENDERER=1 WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1
export GTK_A11Y=atspi NO_AT_BRIDGE=0
mkdir -p "$HOME" "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"
xdg-user-dirs-update # Downloads and the rest, as a desktop's first login makes them

Xvfb "$DISPLAY" -screen 0 1920x1200x24 -nolisten tcp >/dev/null 2>&1 &
until xdpyinfo >/dev/null 2>&1; do sleep 0.1; done
openbox >/dev/null 2>&1 &
exec dbus-run-session -- /usr/bin/python3 "${1:-checks.py}"
