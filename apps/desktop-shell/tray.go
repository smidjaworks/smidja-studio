package main

import (
	"image/color"
	"sync"
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/desktop"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/placement"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/sidecar"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/trayicon"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/traystate"
	"github.com/wailsapp/wails/v3/pkg/application"
)

// trayEvery is how often the tray asks the server what runs.
const trayEvery = 3 * time.Second

// trayView is the tray icon and the menu items that change with the server's state.
type trayView struct {
	tray  *application.SystemTray
	menu  *application.Menu
	words *application.MenuItem // the state, in words; never clicked
	line  *application.MenuItem // pause or resume the render line, hidden when there is none
	again *application.MenuItem // restart a server that stopped answering, hidden otherwise
	icons map[traystate.Tone][]byte

	mu   sync.Mutex
	last traystate.State
}

// tray is the icon by the clock: the window, what runs, the page in the browser, the data
// folder, quit. The icon wears a dot for what runs (traystate).
func (s *shell) tray(icon []byte) {
	view := &trayView{menu: application.NewMenu(), icons: trayIcons(icon), last: traystate.Starting}
	view.menu.Add("Open Smidja Studio").OnClick(func(*application.Context) { s.show() })
	view.words = view.menu.Add(traystate.Starting.Words).SetEnabled(false)
	view.line = view.menu.Add("Pause the render line").SetHidden(true)
	view.line.OnClick(func(*application.Context) { go s.holdLine() })
	view.again = view.menu.Add("Restart the server").SetHidden(true)
	view.again.OnClick(func(*application.Context) { go s.restartServer() })
	view.menu.AddSeparator()
	view.menu.Add("Open in browser").OnClick(func(*application.Context) { s.openInBrowser() })
	view.menu.Add("Open data folder").OnClick(func(*application.Context) { s.openHome() })
	view.menu.AddSeparator()
	view.menu.Add("Quit").OnClick(func(*application.Context) { go s.askThenQuit() })

	view.tray = s.app.SystemTray.New()
	if icon != nil {
		view.tray.SetIcon(icon)
	}
	view.tray.SetTooltip("Smidja Studio")
	view.tray.SetMenu(view.menu)
	view.tray.OnClick(s.show)
	s.trayView = view
}

// trayIcons is the icon for each tone, in the form the system's tray takes (trayicon.System: the
// .ico on Windows, a PNG elsewhere): the plain one for quiet, a dotted one for the others (the
// plain one again when it cannot be drawn).
func trayIcons(icon []byte) map[traystate.Tone][]byte {
	icons := map[traystate.Tone][]byte{traystate.Quiet: icon}
	for tone, colour := range map[traystate.Tone]color.NRGBA{
		traystate.Working: trayicon.Ok, traystate.Waiting: trayicon.Warn, traystate.Failed: trayicon.Danger,
	} {
		icons[tone] = icon
		if dotted, err := trayicon.DottedSystem(icon, colour); err == nil {
			icons[tone] = dotted
		}
	}
	return icons
}

// show is a state in the tray; nothing changes when it is the one shown.
func (v *trayView) show(state traystate.State) {
	v.mu.Lock()
	defer v.mu.Unlock()
	if state == v.last {
		return
	}
	previous := v.last
	v.last = state
	application.InvokeSync(func() {
		if icon := v.icons[state.Tone]; state.Tone != previous.Tone && icon != nil {
			v.tray.SetIcon(icon)
		}
		v.words.SetLabel(desktop.MenuText(state.Words))
		v.line.SetLabel(map[traystate.Control]string{
			traystate.Pause: "Pause the render line", traystate.Resume: "Resume the render line",
		}[state.Line])
		v.line.SetHidden(state.Line == traystate.NoControl)
		v.again.SetHidden(!state.Restart)
		v.menu.Update()
	})
	v.tray.SetTooltip("Smidja Studio · " + state.Words)
}

// control is what the render line item does now.
func (v *trayView) control() traystate.Control {
	v.mu.Lock()
	defer v.mu.Unlock()
	return v.last.Line
}

// watchTray asks the server what runs every few seconds, for as long as it is the one shown; one
// that stops answering for a minute or so (hung, though it runs) is said in red, with a restart
// where the window started it.
func (s *shell) watchTray(address string) {
	var silence traystate.Silence
	for !s.leaving.Load() && s.serverAddress() == address {
		if silence.Heard(sidecar.Answers(address)) {
			s.trayView.show(traystate.NotAnswering(s.run.Load() != nil))
		} else {
			s.readTray(address)
		}
		time.Sleep(trayEvery)
	}
}

// readTray says what runs: /busy is every game's, the render line the game's of the window in
// front.
func (s *shell) readTray(address string) {
	s.trayView.show(s.watch.Read(sidecar.Busy(address), sidecar.RenderLine(s.frontGame(address))))
}

// holdLine pauses or resumes the render line, as the menu offers, then says the line's state.
func (s *shell) holdLine() {
	address := s.serverAddress()
	control := s.trayView.control()
	if address == "" || control == traystate.NoControl {
		return
	}
	sidecar.HoldLine(s.frontGame(address), control == traystate.Pause)
	s.readTray(address)
}

// seen says the person looked at the window: a failed render is no longer news.
func (s *shell) seen() {
	if !s.watch.Seen() {
		return
	}
	if address := s.serverAddress(); address != "" {
		go s.readTray(address)
	}
}

// show brings back the window last in front (the tray, a second start), the games window when
// none is recorded.
func (s *shell) show() {
	if _, ok := s.windows.Last(); !ok && s.serverAddress() != "" {
		s.showGames()
		return
	}
	s.showWindow(s.front())
}

// showWindow shows one window, put where its game's window last was the first time.
func (s *shell) showWindow(sw *shellWindow) {
	if sw == nil {
		return
	}
	s.putOnce(sw)
	place := sw.placeOnShow.Swap(nil)
	if place != nil && place.Maximised {
		sw.window.Maximise()
	}
	sw.window.Show()
	if place != nil {
		application.InvokeSync(func() { placement.Shown(placed(sw.window), *place) })
	}
	if sw.window.IsMinimised() {
		sw.window.UnMinimise()
	}
	sw.window.Focus()
	s.windows.Front(sw.name)
	s.seen()
}

// openInBrowser opens the window in front's page (its game's address) in the user's browser.
func (s *shell) openInBrowser() {
	if address := s.serverAddress(); address != "" {
		_ = s.app.Browser.OpenURL(s.frontGame(address))
	}
}

func (s *shell) openHome() {
	_ = desktop.OpenFolder(s.home)
}
