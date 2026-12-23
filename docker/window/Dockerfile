# The Linux window's own image: the test runner (docker/tests) with what builds the window (Go
# with cgo, GTK 4, WebKitGTK 6.0) and what shows it with no screen of its own: a virtual display,
# a window manager, a session bus and the accessibility tree the check reads and presses.
# scripts/window-check-linux.py builds it; nothing it draws reaches the host's desktop.
ARG TESTS
FROM ${TESTS}

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential pkg-config libgtk-4-dev libwebkitgtk-6.0-dev \
        gstreamer1.0-plugins-good gstreamer1.0-libav \
        xvfb openbox xdotool x11-utils imagemagick dbus-x11 xdg-utils xdg-user-dirs \
        at-spi2-core gir1.2-atspi-2.0 python3-gi \
        fonts-dejavu-core adwaita-icon-theme \
    && rm -rf /var/lib/apt/lists/*
