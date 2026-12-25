package main

import (
	"context"
	"errors"
	"os"
	"os/exec"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/answer"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/desktop"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/frame"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/launch"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/look"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/page"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/sidecar"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/traystate"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/update"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/windows"
	"github.com/wailsapp/wails/v3/pkg/application"
)

// startLimit is how long the server may take to answer before the window gives up on it.
const startLimit = 90 * time.Second

// errNoAnswer says the server ran but never answered within startLimit.
var errNoAnswer = errors.New("the server did not answer within 90 seconds")

// shell is the windows and the server behind them: a window per game and the games window
// (ADR 0009), the first of them also showing the splash and a failed start.
type shell struct {
	install, home string
	options       launch.Options
	icon          []byte // icon.ico from the install folder, nil when there is none
	app           *application.App
	main          *shellWindow // the first window (window.go)
	windows       *windows.Windows
	open          map[string]*shellWindow // every window not destroyed, by name
	openMu        sync.Mutex
	made          atomic.Int64               // windows made, which names the next
	theme         atomic.Pointer[look.Theme] // what the title bar is painted in now
	trayView      *trayView
	watch         traystate.Watch

	address atomic.Value              // string: the server's page, once it answers
	run     atomic.Pointer[serverRun] // the server started last; nil when attached to one
	failed  atomic.Pointer[failedStart]
	asking  atomic.Pointer[launch.Open] // a Godot project to show once the server answers (open.go)
	opening sync.Mutex                  // one such ask at a time

	leaving  atomic.Bool // the window may close now: asked, or the server is gone
	quitOnce sync.Once

	picking      sync.Mutex    // the system's file window is open (pick.go)
	hearing      sync.Mutex    // one page message at a time: Wails hands each its own goroutine
	navigated    chan struct{} // a navigation completed (buffered, one kept)
	firstLoad    chan struct{} // closed once the first page (the splash) has loaded
	loadOnce     sync.Once
	onServerPage atomic.Bool // the first window was sent to the server's page
}

// ownPageWait is how long the window waits for a page to load before writing its own over it.
const ownPageWait = 10 * time.Second

// loaded is told of every completed navigation (main.go).
func (s *shell) loaded() {
	s.loadOnce.Do(func() { close(s.firstLoad) })
	select {
	case s.navigated <- struct{}{}:
	default:
	}
}

// showOwn shows one of the shell's own pages (the splash, the failed start). Wails' SetHTML only
// writes it into the document there, so it waits for the splash to have loaded (written before,
// the splash would load over it), and while the server's page shows the window goes to
// about:blank first: that page's scripts stop, and the asks of the page written come from
// about:blank, as page.Own wants.
func (s *shell) showOwn(html string) {
	s.main.page.Leave()
	s.splashLoaded()
	if s.onServerPage.Swap(false) {
		select {
		case <-s.navigated: // an old one, not this
		default:
		}
		s.main.window.SetURL("about:blank")
		select {
		case <-s.navigated:
		case <-time.After(ownPageWait):
		}
	}
	s.main.window.SetHTML(html)
}

// splashLoaded waits for the first page: what is sent to the window before that is lost, since the
// splash then loads over it (always so on Linux with a server that answers at once, --attach).
func (s *shell) splashLoaded() {
	select {
	case <-s.firstLoad:
	case <-time.After(ownPageWait):
	}
}

// serverRun is one start of the server.
type serverRun struct {
	command *exec.Cmd
	log     *os.File // its output, closed once it has ended
	exited  chan struct{}
	code    atomic.Int32
}

func newShell(install, home string, options launch.Options) *shell {
	return &shell{
		install: install, home: home, options: options,
		navigated: make(chan struct{}, 1), firstLoad: make(chan struct{}),
		windows: windows.New(), open: map[string]*shellWindow{},
	}
}

// serve starts the server (or takes the one to attach to) and shows its page once it answers.
func (s *shell) serve() {
	if s.options.Attach != "" {
		s.ready(s.options.Attach, nil)
		return
	}
	run, address, err := s.startServer(s.options.Server)
	if err == nil {
		ctx, cancel := context.WithTimeout(context.Background(), startLimit)
		defer cancel()
		err = sidecar.WaitReady(ctx, address, run.exited)
		if errors.Is(err, context.DeadlineExceeded) {
			err = errNoAnswer
		}
	}
	if err != nil {
		s.fail(err, run)
		return
	}
	s.ready(address, run)
}

func (s *shell) startServer(extra []string) (*serverRun, string, error) {
	python := desktop.Python(s.install)
	port, err := sidecar.FreePort()
	if err != nil {
		return nil, "", err
	}
	run := &serverRun{command: sidecar.Command(python, port, extra), exited: make(chan struct{})}
	if log, err := sidecar.OpenLog(s.home); err == nil {
		run.log = log
		run.command.Stdout, run.command.Stderr = log, log
	}
	if err := sidecar.StartInJob(run.command); err != nil {
		if run.log != nil {
			run.log.Close()
		}
		return nil, "", errors.New("could not start the bundled Python (" + python + "): " + err.Error())
	}
	s.run.Store(run)
	go s.watchServer(run)
	return run, sidecar.Address(port), nil
}

// watchServer waits for the server to end. Ended by itself once it had answered (the page's
// quit, an update asking for its setup, a crash) the window goes with it; ended before, the start
// failed, which serve says.
func (s *shell) watchServer(run *serverRun) {
	_ = run.command.Wait()
	if run.log != nil {
		run.log.Close()
	}
	run.code.Store(int32(run.command.ProcessState.ExitCode()))
	close(run.exited)
	// Only the run shown is the window's: one a restart replaced may end after the new one answers.
	if s.serverAddress() != "" && s.run.Load() == run {
		s.quit()
	}
}

// ready shows the server's page in every window, each its own game's, and the tray starts
// following what runs in it.
func (s *shell) ready(address string, run *serverRun) {
	s.address.Store(address)
	if run != nil {
		select {
		case <-run.exited: // it ended between answering and now
			s.quit()
			return
		default:
		}
	}
	s.keepShown() // a window ended without quit (a crash, a shutdown) left its games named
	s.splashLoaded()
	for _, sw := range s.every() {
		game, shown := s.windows.Game(sw.name)
		if !shown {
			continue // the first window, hidden, until it is the games window again
		}
		sw.page.Serve(address)
		if sw == s.main {
			s.onServerPage.Store(true)
		}
		sw.window.SetURL(windows.Address(address, game))
	}
	go s.watchTray(address)
	go s.openAsked()
}

func (s *shell) serverAddress() string {
	address, _ := s.address.Load().(string)
	return address
}

// heard is what the page posts (lib/shell.ts): a link for the browser, whether it holds work,
// the theme it paints, which the frame follows and the next start begins in, a folder or file to
// pick in the system's own window, what its caption asks of the window, or which game shows in
// which window. Each is heard for the window that sent it. While the first window shows a failed
// start, only that page's own asks are heard.
func (s *shell) heard(sender application.Window, message string, origin *application.OriginInfo) {
	if origin == nil || sender == nil {
		return
	}
	sw := s.byName(sender.Name())
	if sw == nil {
		return
	}
	from, top := page.Sources(origin.Origin, origin.TopOrigin)
	if strings.HasPrefix(message, frame.Prefix) {
		s.frame(sw, sw.page.Frame(message, from, top))
		return
	}
	// The rest one at a time (a drag, which holds the main thread, is not waited on).
	s.hearing.Lock()
	defer s.hearing.Unlock()
	if failed := s.failed.Load(); failed != nil {
		if sw == s.main {
			s.asked(failed, page.Own(message, from, top))
		}
		return
	}
	reply := sw.page.Heard(message, from, top)
	if reply.Open != "" {
		_ = s.app.Browser.OpenURL(reply.Open)
	}
	if reply.Pick != nil {
		go s.pick(sw, *reply.Pick) // it stays open as long as the person looks
	}
	if reply.Game != nil {
		go s.game(sw, *reply.Game)
	}
	if reply.Theme != nil {
		s.paint(*reply.Theme)
		_ = look.Remember(s.home, *reply.Theme)
	}
}

// frame does what the page's caption asked of its window: the window has none of its own. Close
// goes through the window's close (closing).
func (s *shell) frame(sw *shellWindow, ask frame.Ask) {
	switch ask.Kind {
	case frame.Minimise:
		sw.window.Minimise()
	case frame.Maximise:
		sw.window.ToggleMaximise()
	case frame.Close:
		sw.window.Close()
	case frame.Drag, frame.Resize:
		application.InvokeSync(func() { ask.Start(sw.window) })
	}
}

// paintFrame gives a window's frame the theme's colours.
func (s *shell) paintFrame(sw *shellWindow, theme look.Theme) {
	s.theme.Store(&theme)
	application.InvokeSync(func() { theme.Paint(sw.window) })
}

// paint is every window's frame and what shows behind its page, for a theme a page said. Never in
// a window before a page has loaded there: Wails crashes on a background set while WebView2 still
// starts, and a window begins in the kept theme's anyway (windowOptions).
func (s *shell) paint(theme look.Theme) {
	for _, sw := range s.every() {
		s.paintFrame(sw, theme)
		if !sw.ready.Load() {
			continue
		}
		application.InvokeSync(func() {
			sw.window.SetBackgroundColour(application.NewRGB(theme.App.R, theme.App.G, theme.App.B))
		})
	}
}

// closing is a window's close. Once the server's page shows it is closeWindow's (window.go): the
// window goes, and what follows depends on the windows left. Before that (the splash, a failed
// start) the close quits, asking first when that would lose work.
func (s *shell) closing(sw *shellWindow, event *application.WindowEvent) {
	if s.leaving.Load() || sw.letGo.Load() {
		return
	}
	event.Cancel()
	if s.serverAddress() != "" && s.failed.Load() == nil {
		go s.closeWindow(sw)
		return
	}
	s.askThenQuit()
}

// askThenQuit quits, asking first when that would lose work; the window comes back from the tray
// to ask, since the question is its dialog.
func (s *shell) askThenQuit() {
	if lost := s.whatWouldBeLost(); lost != "" {
		s.show()
		if !s.confirmQuit(lost) {
			return
		}
	}
	s.stopServer()
	s.quit()
}

// whatWouldBeLost names what quitting now would end, or "" when nothing.
func (s *shell) whatWouldBeLost() string {
	var lost []string
	for _, sw := range s.every() {
		if sw.page.Unsaved() {
			lost = append(lost, "changes a window has not saved")
			break
		}
	}
	if address := s.serverAddress(); address != "" && s.run.Load() != nil {
		if busy := sidecar.Lost(address); busy != "" {
			lost = append(lost, busy)
		}
	}
	return strings.Join(lost, ", and ")
}

// confirmQuit asks whether to quit all the same. Its buttons answer on a channel: Show returns
// once the dialog is closed on Windows, at once on Linux (internal/answer).
func (s *shell) confirmQuit(lost string) bool {
	said := answer.Ask()
	dialog := s.app.Dialog.Question().
		SetTitle("Quit Smidja Studio?").
		SetMessage("Quitting now ends what is not done: " + lost + ".")
	dialog.AddButton("Quit").OnClick(func() { answer.Say(said, true) })
	stay := dialog.AddButton("Keep working").OnClick(func() { answer.Say(said, false) })
	dialog.SetDefaultButton(stay).SetCancelButton(stay).AttachToWindow(s.front().window).Show()
	return answer.Await(said)
}

// stopServer asks the server to stop and waits a little for it; what is left is ended as the
// window quits (the job on Windows, sidecar.EndAll elsewhere).
func (s *shell) stopServer() {
	address, run := s.serverAddress(), s.run.Load()
	if run == nil || address == "" {
		return
	}
	sidecar.Quit(address)
	select {
	case <-run.exited:
	case <-time.After(10 * time.Second):
	}
}

func (s *shell) quit() {
	s.quitOnce.Do(func() {
		for _, sw := range s.every() {
			s.keepPlace(sw)
		}
		_ = windows.KeepFor(s.home, s.serverAddress(), nil)
		s.leaving.Store(true)
		s.app.Quit()
	})
}

// restartServer ends a server that stopped answering and starts it afresh, the splash meanwhile.
// Its end is not the window's (watchServer quits only while the address is the one shown).
func (s *shell) restartServer() {
	run := s.run.Load()
	if run == nil || s.leaving.Load() {
		return
	}
	s.address.Store("")
	for _, sw := range s.every() {
		sw.page.Leave() // nothing a page of the old server says is heard
	}
	if _, used := s.windows.Game(mainName); !used {
		s.windows.Add(mainName, windows.Games) // the splash shows there, then the games page
	}
	sidecar.Stop(run.command, run.exited)
	select {
	case <-run.exited:
	case <-time.After(5 * time.Second):
	}
	s.trayView.show(traystate.Starting)
	s.showOwn(s.theme.Load().Splash(splash))
	s.serve()
}

// afterQuit is the exit code, and starts the setup the server left for the window to start.
func (s *shell) afterQuit() int {
	code := 0
	if run := s.run.Load(); run != nil {
		sidecar.EndAll(run.command) // what the server left (on Windows the job does it as the window ends)
		code = int(run.code.Load())
	}
	if code == update.ExitCode {
		if err := update.Start(s.home); err != nil {
			s.app.Dialog.Error().SetTitle("Smidja Studio").SetMessage("The update could not start: " + err.Error()).Show()
			return 1
		}
		return 0
	}
	if s.failed.Load() != nil {
		return 1
	}
	return code
}
