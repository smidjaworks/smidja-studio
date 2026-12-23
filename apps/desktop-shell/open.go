package main

import (
	"os"
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/appfile"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/godot"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/launch"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/sidecar"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/windows"
	"github.com/wailsapp/wails/v3/pkg/application"
)

// Opening a Godot project's game from outside: `--open <folder> --find <res:// path>`, on the
// command line that starts the app or on a second start's, which the running one hears.

// keepWhere writes where this program is to the home, for the Godot addon to start it by. A window
// attached to a checkout's server cannot start on its own, so it leaves an installed app's word.
func (s *shell) keepWhere() {
	if s.options.Attach != "" && appfile.Stands(s.home) {
		return
	}
	if exe, err := os.Executable(); err == nil {
		_ = appfile.Write(s.home, appfile.App{Exe: exe, Version: version})
	}
}

// secondStart is the app started again while it runs: it shows the project that start names, or
// the window last in front.
func (s *shell) secondStart(data application.SecondInstanceData) {
	asked := launch.Second(data.Args, data.WorkingDir)
	if asked.Folder == "" || s.serverAddress() == "" {
		s.show()
	}
	s.ask(asked)
	go s.openAsked()
}

// ask keeps a project to show, the last one asked for; openAsked shows it.
func (s *shell) ask(asked launch.Open) {
	if asked.Folder != "" {
		s.asking.Store(&asked)
	}
}

// openAsked shows the game of the project asked for, once the server answers (ready calls it
// then); just a window when there is no such game.
func (s *shell) openAsked() {
	s.opening.Lock()
	defer s.opening.Unlock()
	address := s.serverAddress()
	if address == "" {
		return
	}
	asked := s.asking.Swap(nil)
	if asked == nil {
		return
	}
	select { // the first window is shown only once its splash has loaded
	case <-s.firstLoad:
	case <-time.After(placeWait):
	}
	game := gameIn(address, asked.Folder)
	if game == "" {
		s.show()
		return
	}
	s.showGame(address, game, godot.Hash(asked.Find))
}

// gameIn is the game listed in folder, listed now when folder is a Godot project; "" when there is
// none to show.
func gameIn(address, folder string) string {
	if !godot.IsFolder(folder) {
		return ""
	}
	game, err := sidecar.GameAt(address, folder)
	if err == nil && game == "" && godot.IsProject(folder) {
		game, err = sidecar.AddGame(address, folder)
	}
	if err != nil || !windows.Valid(game) {
		return ""
	}
	return game
}

// showGame shows game at hash ("" leaves its window where it is): in its window, else in the games
// window, as a card there opens it, else in a new one.
func (s *shell) showGame(address, game, hash string) {
	if sw := s.showing(game); sw != nil {
		s.moveTo(sw, windows.Address(address, game), hash)
		s.showWindow(sw)
		return
	}
	if sw := s.showing(windows.Games); sw != nil && !sw.page.Unsaved() {
		s.here(sw, game, hash)
		s.showWindow(sw)
		return
	}
	s.newGameWindow(game, hash)
}

// showing is the window that shows game, or nil.
func (s *shell) showing(game string) *shellWindow {
	name, ok := s.windows.Of(game)
	if !ok {
		return nil
	}
	return s.byName(name)
}

// moveTo moves the page a window shows, at address, to hash. A page that runs is told, never
// loaded again: it may hold unsaved work. One still loading holds none and is loaded at hash.
func (s *shell) moveTo(sw *shellWindow, address, hash string) {
	if hash == "" {
		return
	}
	if sw.page.Spoken() {
		s.tellPage(sw, godot.Script(address, hash))
		return
	}
	sw.window.SetURL(address + hash)
}
