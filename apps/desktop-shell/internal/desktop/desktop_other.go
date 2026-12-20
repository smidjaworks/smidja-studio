//go:build !windows

package desktop

import (
	"context"
	"os/exec"
	"path/filepath"
	"time"

	"github.com/godbus/dbus/v5"
)

// Linux support comes later (docs/adr/0010): these are the plain freedesktop forms, so the window
// builds and does something sensible, not yet checked on a Linux desktop.

// OpenFolder opens folder in the desktop's file browser.
func OpenFolder(folder string) error {
	return exec.Command("xdg-open", folder).Start()
}

// showSelected opens file's folder: xdg-open cannot select a file in it.
func showSelected(file string) error {
	return OpenFolder(filepath.Dir(file))
}

// MenuText is words as they are: the tray's menu reads no shortcut letters there yet.
func MenuText(words string) string { return words }

// Python is the bundled interpreter in the install folder, as a Unix Python lays it out.
func Python(install string) string {
	return filepath.Join(install, "runtime", "bin", "python3")
}

// trayWatcher is the bus name of the StatusNotifierItem host Wails' tray registers with: KDE,
// XFCE and most panels own it; GNOME only with an AppIndicator extension.
const trayWatcher = "org.kde.StatusNotifierWatcher"

// HasTray says whether the desktop shows tray icons now: something owns trayWatcher on the
// session bus. No bus, or no answer within two seconds, is no.
func HasTray() bool {
	bus, err := dbus.SessionBusPrivate()
	if err != nil {
		return false
	}
	defer bus.Close()
	if bus.Auth(nil) != nil || bus.Hello() != nil {
		return false
	}
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	var owned bool
	err = bus.BusObject().CallWithContext(ctx, "org.freedesktop.DBus.NameHasOwner", 0, trayWatcher).Store(&owned)
	return err == nil && owned
}
