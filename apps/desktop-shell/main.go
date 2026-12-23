// Smidja Studio.exe: the workbench in windows of its own.
//
// It starts the bundled Python on `asset_workbench.desktop --shell --port N` inside a job that ends
// it with the app, shows a splash until the server answers, then loads the server's games page into
// a window (WebView2 on Windows, WebKitGTK on Linux), and each game the page opens into a window of
// its own. The page stays served by Python over HTTP; this only hosts it, keeps the tray, keeps one
// copy running, and quits the server when the app quits. What it asks of the system itself is in
// the *_windows.go files, with *_linux.go beside them and stand-ins elsewhere (*_other.go,
// docs/adr/0010). See README.md, docs/adr/0008-desktop-window-wails-shell.md and
// docs/adr/0009-a-window-per-game.md.
package main

import (
	_ "embed"
	"os"
	"os/signal"
	"path/filepath"
	"runtime/debug"
	"sync"
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/home"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/launch"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/look"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/trayicon"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/windows"
	"github.com/wailsapp/wails/v3/pkg/application"
	"github.com/wailsapp/wails/v3/pkg/events"
)

//go:embed splash.html
var splash string

func main() {
	os.Exit(run(launch.Parse(os.Args[1:])))
}

func run(options launch.Options) int {
	s := newShell(installFolder(), home.Folder(os.Getenv), options)
	keepCrashes(s.home)
	if workingDir, err := os.Getwd(); err == nil {
		s.ask(options.Open.From(workingDir))
	}
	icon, _ := os.ReadFile(filepath.Join(s.install, "icon.ico"))
	s.icon = icon
	systemIcon := trayicon.System(icon) // the .ico on Windows, a PNG elsewhere
	s.app = application.New(withSystemOptions(application.Options{
		Name:        "Smidja Studio",
		Description: "Sprite and asset workbench for games",
		Icon:        systemIcon,
		SingleInstance: &application.SingleInstanceOptions{
			UniqueID:               uniqueID,
			OnSecondInstanceLaunch: s.secondStart,
		},
		RawMessageHandler: s.heard,
	}, s.home))
	s.keepWhere() // past application.New, which ends a second start: only the running one writes it
	theme := look.Remembered(s.home)
	s.theme.Store(&theme)
	s.main = &shellWindow{name: mainName, window: s.app.Window.NewWithOptions(windowOptions(theme))}
	s.windows.Add(mainName, windows.Games)
	s.listen(s.main)
	var shown sync.Once
	firstPage := func() { shown.Do(s.firstShown) }
	s.main.window.OnWindowEvent(pageLoaded, func(*application.WindowEvent) {
		s.main.ready.Store(true)
		s.loaded()
		go firstPage()
	})
	s.tray(systemIcon)
	s.app.Event.OnApplicationEvent(events.Common.ApplicationStarted, func(*application.ApplicationEvent) {
		s.paintFrame(s.main, theme)
		time.AfterFunc(placeWait, firstPage)
		go s.serve()
	})
	s.endOnSignals()
	if err := s.app.Run(); err != nil {
		return 1
	}
	return s.afterQuit()
}

// endOnSignals stops the server and quits when the system ends the window from outside
// (endSignals: a logout, a kill; none on Windows), as the tray's Quit would but asking nothing.
func (s *shell) endOnSignals() {
	signals := endSignals()
	if len(signals) == 0 {
		return // signal.Notify with none would hear every signal
	}
	heard := make(chan os.Signal, 1)
	signal.Notify(heard, signals...)
	go func() {
		<-heard
		s.stopServer()
		s.quit()
	}()
}

// windowTitle is what the system calls each window; the page draws its own caption.
const windowTitle = "Smidja Studio"

// windowOptions paints the window in the theme the page last said, until it says one again. It
// is frameless: the page's title bar is its caption (and the splash's and the failed start's
// pages draw a strip of their own), which asks for the drag, the resize at the edges and the
// buttons (internal/frame). Windows still draws its border, shadow and rounded corners.
func windowOptions(theme look.Theme) application.WebviewWindowOptions {
	return withSystemWindow(application.WebviewWindowOptions{
		Name:             mainName,
		Title:            windowTitle,
		Width:            1440,
		Height:           900,
		MinWidth:         960,
		MinHeight:        600,
		Hidden:           true, // shown once put where it last was (place.go)
		HTML:             theme.Splash(splash),
		BackgroundColour: application.NewRGB(theme.App.R, theme.App.G, theme.App.B),
		Frameless:        true,
		KeyBindings:      devKeys(),
	}, theme.Dark)
}

// keepCrashes writes what the window says when it crashes (a panic in any goroutine, a fatal
// error) to <home>/logs/desktop-shell-crash.log: a window has no console to say it on (on Windows
// the exe is built -H windowsgui).
func keepCrashes(home string) {
	folder := filepath.Join(home, "logs")
	if os.MkdirAll(folder, 0o755) != nil {
		return
	}
	crash, err := os.OpenFile(filepath.Join(folder, "desktop-shell-crash.log"), os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
	if err == nil {
		_ = debug.SetCrashOutput(crash, debug.CrashOptions{})
		crash.Close() // SetCrashOutput keeps its own copy
	}
}

// installFolder is where this exe is: the bundled Python is in its runtime folder (desktop.Python).
func installFolder() string {
	exe, err := os.Executable()
	if err != nil {
		return "."
	}
	return filepath.Dir(exe)
}
