//go:build windows

package main

import (
	_ "embed"
	"encoding/base64"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"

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
	s.window.SetHTML(report.Page(failedPage, *s.theme.Load()))
	s.show()
}

// asked does what the failed start's page asks.
func (s *shell) asked(failed *failedStart, ask page.Ask) {
	switch ask {
	case page.OpenLog:
		s.revealLog(failed.report.LogPath)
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
	s.window.SetHTML(s.theme.Load().Splash(splash))
	s.serve()
}

// revealLog shows the log in Explorer, selected; its folder when there is no log yet.
func (s *shell) revealLog(log string) {
	if _, err := os.Stat(log); err != nil {
		_ = exec.Command("explorer.exe", filepath.Dir(log)).Start()
		return
	}
	command := exec.Command("explorer.exe")
	// Explorer reads /select, then the path in quotes; Go's own quoting puts them around both.
	command.SysProcAttr = &syscall.SysProcAttr{CmdLine: `explorer.exe /select,"` + log + `"`}
	_ = command.Start()
}

// versions are the app's, Windows' and WebView2's, for the copied details.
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
	if webview, _ := info.PlatformInfo["WebView2"].(string); webview != "" {
		versions = append(versions, "WebView2 "+webview)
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
