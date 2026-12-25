package main

import (
	"strconv"
	"sync"
	"sync/atomic"
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/answer"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/desktop"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/page"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/placement"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/sidecar"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/windows"
	"github.com/wailsapp/wails/v3/pkg/application"
	"github.com/wailsapp/wails/v3/pkg/events"
)

// mainName is the first window's: the one that shows the splash and a failed start, and starts as
// the games window. It is never destroyed, only hidden, and comes back as the games window.
const mainName = "main"

// shellWindow is one of the shell's windows: a game's (ADR 0009) or the games window.
type shellWindow struct {
	name        string
	window      *application.WebviewWindow
	page        page.Page                       // what its page said: heard from the server's origin only
	ready       atomic.Bool                     // a page has loaded in it: its background may be painted
	letGo       atomic.Bool                     // its close goes through: it is being destroyed
	putPlace    sync.Once                       // put where its game's window last was (place.go)
	placeOnShow atomic.Pointer[placement.Place] // there, for its first show to finish (showWindow)
	pageReady   sync.Once                       // its page can be told something (tellPage)
}

// listen hooks the window's close and the events every window shares.
func (s *shell) listen(sw *shellWindow) {
	sw.window.RegisterHook(events.Common.WindowClosing, func(event *application.WindowEvent) { s.closing(sw, event) })
	sw.window.OnWindowEvent(events.Common.WindowShow, func(*application.WindowEvent) {
		s.paintFrame(sw, *s.theme.Load())
		nameWindow(sw.window, windowTitle)
	})
	sw.window.OnWindowEvent(events.Common.WindowFocus, func(*application.WindowEvent) {
		s.windows.Front(sw.name)
		s.seen()
	})
	s.openMu.Lock()
	s.open[sw.name] = sw
	s.openMu.Unlock()
}

// byName is the open window of that name, or nil.
func (s *shell) byName(name string) *shellWindow {
	s.openMu.Lock()
	defer s.openMu.Unlock()
	return s.open[name]
}

// every is every open window.
func (s *shell) every() []*shellWindow {
	s.openMu.Lock()
	defer s.openMu.Unlock()
	all := make([]*shellWindow, 0, len(s.open))
	for _, sw := range s.open {
		all = append(all, sw)
	}
	return all
}

// newGameWindow makes a window for game (windows.Games for the games window), loading its page,
// at hash ("" for none), and shows it once that has loaded, where that game's window last was.
func (s *shell) newGameWindow(game, hash string) {
	address := s.serverAddress()
	if address == "" {
		return
	}
	options := windowOptions(*s.theme.Load())
	options.Name = "game-" + strconv.FormatInt(s.made.Add(1), 10)
	options.HTML = ""
	options.URL = windows.Address(address, game) + hash
	sw := &shellWindow{name: options.Name}
	sw.page.Serve(address)
	s.windows.Add(sw.name, game)
	s.keepShown()
	sw.window = s.app.Window.NewWithOptions(options)
	s.listen(sw)
	var shown sync.Once
	first := func() { shown.Do(func() { s.showWindow(sw) }) }
	sw.window.OnWindowEvent(pageLoaded, func(*application.WindowEvent) {
		sw.ready.Store(true)
		go first()
	})
	time.AfterFunc(placeWait, first)
}

// game does what a game message asks (lib/shell.ts): show a game's window or make one, load a game
// in the window that asked, show the games window, or take note of a page that moved by itself.
func (s *shell) game(sender *shellWindow, ask page.GameAsk) {
	switch ask.Kind {
	case page.ShowGames:
		s.showGames()
	case page.OpenGame:
		if name, ok := s.windows.Of(ask.ID); ok {
			s.showWindow(s.byName(name))
			return
		}
		s.newGameWindow(ask.ID, "")
	case page.GameHere:
		s.here(sender, ask.ID, "")
	case page.GameShown:
		if before, changed := s.windows.Moved(sender.name, ask.ID); changed {
			s.keepShown()
			s.release(before)
		}
	}
}

// here loads game in sender, at hash ("" for none), unless another window shows it, which then shows. The game sender
// showed is let go when no other window shows it.
func (s *shell) here(sender *shellWindow, game, hash string) {
	before, _ := s.windows.Game(sender.name)
	s.keepPlace(sender)
	show, load := s.windows.Here(sender.name, game)
	if !load {
		s.showWindow(s.byName(show))
		return
	}
	s.keepShown()
	address := s.serverAddress()
	sender.page.Serve(address)
	sender.window.SetURL(windows.Address(address, game) + hash)
	s.release(before)
}

// release tells the server a game no window shows any more may go.
func (s *shell) release(game string) {
	if game == windows.Games {
		return
	}
	if _, shown := s.windows.Of(game); shown {
		return
	}
	if address := s.serverAddress(); address != "" {
		go sidecar.CloseGame(address, game)
	}
}

// showGames shows the games window: the one there is, else the first window back as it, else a
// new one.
func (s *shell) showGames() {
	if name, ok := s.windows.Of(windows.Games); ok {
		s.showWindow(s.byName(name))
		return
	}
	if _, used := s.windows.Game(mainName); !used && s.serverAddress() != "" {
		s.windows.Add(mainName, windows.Games)
		s.keepShown()
		s.main.page.Serve(s.serverAddress())
		s.onServerPage.Store(true)
		s.main.window.SetURL(windows.Address(s.serverAddress(), windows.Games))
		s.showWindow(s.main)
		return
	}
	s.newGameWindow(windows.Games, "")
}

// keepShown writes the games shown in a window to the home, where workbench-mcp reads them.
func (s *shell) keepShown() {
	_ = windows.KeepFor(s.home, s.serverAddress(), s.windows.Shown())
}

// running is what still runs in the server at address, or "". A server this window started that
// does not say counts as running (sidecar.Lost): closing its last window must not end it unasked.
func (s *shell) running(address string) string {
	if s.run.Load() == nil {
		return sidecar.Busy(address)
	}
	return sidecar.Lost(address)
}

// closeWindow is a window's close once the server's page shows: asked first when its page holds
// unsaved work; its place kept; its game let go when no other window shows it; then what follows
// (internal/windows): the games window, everything in the tray while something runs, or quitting.
func (s *shell) closeWindow(sw *shellWindow) {
	if sw.page.Unsaved() && !s.confirmClose(sw) {
		return
	}
	s.keepPlace(sw)
	address := s.serverAddress()
	busy := address != "" && s.running(address) != ""
	release, after := s.windows.Closed(sw.name, busy)
	s.keepShown()
	if release != "" && address != "" {
		go sidecar.CloseGame(address, release)
	}
	s.letWindowGo(sw)
	switch after {
	case windows.ShowGames:
		s.showGames()
	case windows.HideAll:
		if !desktop.HasTray() { // no tray to come back from (GNOME without AppIndicator): quit, asking
			s.askThenQuit()
			return
		}
		s.hideAll()
	case windows.Quit:
		s.stopServer()
		s.quit()
	}
}

// letWindowGo destroys a closed window; the first one is hidden instead, its page left (its
// streams end), to come back as the games window.
func (s *shell) letWindowGo(sw *shellWindow) {
	if sw == s.main {
		sw.page.Leave()
		s.onServerPage.Store(false)
		sw.window.Hide()
		sw.window.SetURL("about:blank")
		return
	}
	s.openMu.Lock()
	delete(s.open, sw.name)
	s.openMu.Unlock()
	sw.letGo.Store(true)
	sw.window.Close()
}

// hideAll hides every window into the tray: something still runs.
func (s *shell) hideAll() {
	for _, sw := range s.every() {
		s.keepPlace(sw)
		sw.window.Hide()
	}
}

func (s *shell) confirmClose(sw *shellWindow) bool {
	said := answer.Ask()
	dialog := s.app.Dialog.Question().
		SetTitle("Close this window?").
		SetMessage("Closing it now throws away changes this window has not saved.")
	dialog.AddButton("Close").OnClick(func() { answer.Say(said, true) })
	stay := dialog.AddButton("Keep working").OnClick(func() { answer.Say(said, false) })
	dialog.SetDefaultButton(stay).SetCancelButton(stay).AttachToWindow(sw.window).Show()
	return answer.Await(said)
}

// front is the window last in front, the first one when none is recorded.
func (s *shell) front() *shellWindow {
	if name, ok := s.windows.Last(); ok {
		if sw := s.byName(name); sw != nil {
			return sw
		}
	}
	return s.main
}

// frontGame is the server's address for the game of the window in front (the tray's render line
// and Open in browser follow it), the server's own when that is the games window.
func (s *shell) frontGame(address string) string {
	game, _ := s.windows.Game(s.front().name)
	return windows.Address(address, game)
}
