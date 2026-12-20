package main

import (
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/desktop"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/placement"
	"github.com/wailsapp/wails/v3/pkg/application"
)

// A window is created hidden and shown once its first page (the splash, or its game's page) has
// loaded, moved to where its game's window last was; at the latest after placeWait, should that
// load never be heard.
const placeWait = 3 * time.Second

// placed is the first window's first page loaded (or placeWait gone by): it is put where it last
// was and shown, unless it starts hidden in the tray, where its first show does it. With no tray to
// start hidden in, it shows all the same.
func (s *shell) placed() {
	s.putOnce(s.main)
	if !s.options.Hidden || !desktop.HasTray() {
		s.showWindow(s.main)
	}
}

// putOnce moves the still hidden window to the place kept in the home for the game it shows, once:
// only while the place is on a screen now (placement.OnScreen), else Windows centres it as on a
// first start. A place that was maximised is maximised by the window's first show.
func (s *shell) putOnce(sw *shellWindow) {
	sw.putPlace.Do(func() {
		game, _ := s.windows.Game(sw.name)
		kept, ok := placement.Remembered(s.home, game)
		if !ok || sw.window.IsVisible() {
			return
		}
		put := false
		application.InvokeSync(func() { put = placement.Put(uintptr(sw.window.NativeWindow()), kept) })
		sw.maximiseOnShow.Store(put && kept.Maximised)
	})
}

// keepPlace writes where the shown window is now, under the game it shows, for the next time that
// game's window opens; a hidden one was kept when it was hidden, and one that shows no game (the
// first window, hidden until it is the games window again) has none.
func (s *shell) keepPlace(sw *shellWindow) {
	game, shown := s.windows.Game(sw.name)
	if !shown || !sw.window.IsVisible() {
		return
	}
	var place placement.Place
	var ok bool
	application.InvokeSync(func() { place, ok = placement.Of(uintptr(sw.window.NativeWindow())) })
	if ok {
		_ = placement.Remember(s.home, game, place)
	}
}
