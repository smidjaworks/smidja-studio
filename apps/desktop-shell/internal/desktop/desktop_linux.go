package desktop

import (
	"context"
	"net/url"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"github.com/godbus/dbus/v5"
)

// answerWait is how long a program on the session bus may take to answer.
const answerWait = 2 * time.Second

// OpenFolder opens folder in the desktop's file browser.
func OpenFolder(folder string) error {
	return exec.Command("xdg-open", folder).Start()
}

// showSelected shows file selected in the file browser (Nautilus, Dolphin, Nemo and Thunar answer
// org.freedesktop.FileManager1), or its folder where none answers.
func showSelected(file string) error {
	if showItem(file) == nil {
		return nil
	}
	return OpenFolder(filepath.Dir(file))
}

func showItem(file string) error {
	address := url.URL{Scheme: "file", Path: file}
	return askBus(func(ctx context.Context, bus *dbus.Conn) error {
		browser := bus.Object("org.freedesktop.FileManager1", "/org/freedesktop/FileManager1")
		return browser.CallWithContext(ctx, "org.freedesktop.FileManager1.ShowItems", 0, []string{address.String()}, "").Err
	})
}

// MenuText keeps an _ a plain _ (a tray's menu reads one as the next letter's shortcut).
func MenuText(words string) string { return strings.ReplaceAll(words, "_", "__") }

// FilePattern is the endings as the file window's filter takes them, each in lower and upper case:
// names are compared as they are written here, and a camera writes CLIP.MP4.
func FilePattern(endings []string) string {
	var patterns []string
	for _, ending := range endings {
		patterns = append(patterns, pattern(ending))
		if upper := strings.ToUpper(ending); upper != ending {
			patterns = append(patterns, pattern(upper))
		}
	}
	return strings.Join(patterns, ";")
}

// Python is the bundled interpreter in the install folder, as a Unix Python lays it out.
func Python(install string) string {
	return filepath.Join(install, "runtime", "bin", "python3")
}

// trayWatcher is the bus name of the StatusNotifierItem host Wails' tray registers with: KDE,
// XFCE and most panels own it; GNOME only with an AppIndicator extension.
const trayWatcher = "org.kde.StatusNotifierWatcher"

// HasTray says whether the desktop shows tray icons now: something owns trayWatcher on the
// session bus. No bus, or no answer in time, is no.
func HasTray() bool {
	var owned bool
	err := askBus(func(ctx context.Context, bus *dbus.Conn) error {
		return bus.BusObject().CallWithContext(ctx, "org.freedesktop.DBus.NameHasOwner", 0, trayWatcher).Store(&owned)
	})
	return err == nil && owned
}

// askBus asks one thing of the session bus, over a connection of its own.
func askBus(ask func(context.Context, *dbus.Conn) error) error {
	bus, err := dbus.SessionBusPrivate()
	if err != nil {
		return err
	}
	defer bus.Close()
	if err := bus.Auth(nil); err != nil {
		return err
	}
	if err := bus.Hello(); err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(context.Background(), answerWait)
	defer cancel()
	return ask(ctx, bus)
}
