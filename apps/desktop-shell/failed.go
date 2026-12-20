package main

import (
	_ "embed"
	"encoding/base64"
	"strings"
	"time"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/desktop"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/failure"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/page"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/sidecar"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/trayicon"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/traystate"
)

//go:embed failed.html
var failedPage string

// version is the app's, set by the build (-ldflags "-X main.version=1.2.0").
var version = "dev"

// failedStart is a start that failed, shown in the window until the person tries again or quits.
type failedStart struct {
	report failure.Report
}

// fail shows in the window that the server could not start: what went wrong, the log's last
// lines, and the way on (open the log, copy the details, quit, try again).
func (s *shell) fail(err error, run *serverRun) {
	if run != nil && run.command.Process != nil {
		_ = run.command.Process.Kill() // one that never answered stops; one that ended stays so
	}
	log := sidecar.LogPath(s.home)
	report := failure.Report{
		Error: err.Error(), Tail: failure.Tail(log, failure.TailLines), LogPath: log,
		Versions: s.versions(), Mark: s.mark(),
	}
	s.failed.Store(&failedStart{report: report})
	s.trayView.show(traystate.CouldNotStart)
	s.showOwn(report.Page(failedPage, *s.theme.Load()))
	s.showWindow(s.main)
}

// asked does what the failed start's page asks.
func (s *shell) asked(failed *failedStart, ask page.Ask) {
	switch ask {
	case page.OpenLog:
		_ = desktop.Reveal(failed.report.LogPath) // selected in the file browser, its folder when none
	case page.Copy:
		s.app.Clipboard.SetText(failed.report.Details())
	case page.QuitApp:
		s.quit()
	case page.TryAgain:
		go s.tryAgain(failed)
	}
}

// tryAgain goes back to the splash and starts the server again, once the last one has ended.
func (s *shell) tryAgain(failed *failedStart) {
	if !s.failed.CompareAndSwap(failed, nil) {
		return
	}
	if run := s.run.Load(); run != nil {
		select {
		case <-run.exited:
		case <-time.After(5 * time.Second):
		}
	}
	s.trayView.show(traystate.Starting)
	s.showOwn(s.theme.Load().Splash(splash))
	s.serve()
}

// versions are the app's, the system's and the webview's (WebView2's on Windows), for the copied
// details.
func (s *shell) versions() []string {
	versions := []string{"Smidja Studio " + version}
	info := s.app.Env.Info()
	if system := info.OSInfo; system != nil {
		name := system.Branding
		if name == "" {
			name = system.Name
		}
		versions = append(versions, strings.TrimSpace(name+" "+system.ID+" "+system.Version))
	}
	if webview := webviewVersion(info); webview != "" {
		versions = append(versions, webview)
	}
	return versions
}

// mark is the app's icon for the failure page, as a data: URL, or "" without one.
func (s *shell) mark() string {
	picture, err := trayicon.PNG(s.icon, 64)
	if err != nil {
		return ""
	}
	return "data:image/png;base64," + base64.StdEncoding.EncodeToString(picture)
}
