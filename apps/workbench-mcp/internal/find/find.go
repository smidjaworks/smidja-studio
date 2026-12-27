// Package find answers where the running asset-workbench is.
//
// Its address is, in order: the one given (--url, or WORKBENCH_URL; as a person writes it, address
// reads it), else the port the desktop
// app keeps in desktop.lock in the workbench home (ASSET_WORKBENCH_HOME, else ~/.asset-workbench;
// the same lookup as asset_workbench.settings.home and desktop.lock_path), if it answers.
// It is asked again for every call, so a workbench started again on another port is found.
package find

import (
	"context"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// LockFile is the file in the workbench home that holds the desktop app's port.
const LockFile = "desktop.lock"

// ErrNotRunning is answered when no workbench is found.
var ErrNotRunning = errors.New(
	"the workbench is not running: start Smidja Studio, or give its address with --url (or WORKBENCH_URL)")

// ErrBusy is answered, after the address, for a workbench that is there and did not answer in time.
var ErrBusy = errors.New("did not answer in time; it may be busy: try again in a moment")

// probeWait is how long a workbench may take to answer: a busy one takes seconds, and a port nobody
// listens on refuses at once. A test shortens it.
var probeWait = 5 * time.Second

// Home is the workbench home, as asset_workbench.settings.home answers it.
func Home() (string, error) {
	if home := os.Getenv("ASSET_WORKBENCH_HOME"); home != "" {
		return home, nil
	}
	user, err := os.UserHomeDir()
	if err != nil {
		return "", err
	}
	return filepath.Join(user, ".asset-workbench"), nil
}

// Base answers the workbench's address, ending in "/": given, when it is not "", else the
// running desktop app's.
func Base(ctx context.Context, given string) (string, error) {
	if given == "" {
		given = os.Getenv("WORKBENCH_URL")
	}
	if given != "" {
		base, _, err := address(given)
		return base, err
	}
	home, err := Home()
	if err != nil {
		return "", ErrNotRunning
	}
	return fromLock(ctx, filepath.Join(home, LockFile))
}

// address reads the workbench's address as a person gives it: http:// may be left out, and the
// whole address of a game's page, copied from the browser, names that game too ("" for none).
func address(given string) (base, game string, err error) {
	whole := given
	if !strings.Contains(whole, "://") {
		whole = "http://" + whole
	}
	at, err := url.Parse(whole)
	if err != nil || at.Host == "" || at.Scheme != "http" && at.Scheme != "https" {
		return "", "", fmt.Errorf("%q is no address of a workbench: give one such as http://127.0.0.1:31288", given)
	}
	before, named, _ := strings.Cut(at.Path, "/games/")
	game, _, _ = strings.Cut(named, "/")
	return at.Scheme + "://" + at.Host + strings.TrimRight(before, "/") + "/", game, nil
}

// fromLock is the address in the lock at path, if a workbench answers there.
func fromLock(ctx context.Context, path string) (string, error) {
	held, err := os.ReadFile(path)
	if err != nil {
		return "", ErrNotRunning
	}
	port, err := strconv.Atoi(strings.TrimSpace(string(held)))
	if err != nil || port <= 0 || port > 65535 {
		return "", ErrNotRunning
	}
	base := fmt.Sprintf("http://127.0.0.1:%d/", port)
	if err := answers(ctx, base); err != nil {
		return "", err
	}
	return base, nil
}

// answers is nil when a workbench answers at base with its settings.json: ErrBusy when it takes
// longer than probeWait, ErrNotRunning when nothing, or something else, is there.
func answers(ctx context.Context, base string) error {
	ctx, cancel := context.WithTimeout(ctx, probeWait)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, base+"settings.json", nil)
	if err != nil {
		return ErrNotRunning
	}
	res, err := http.DefaultClient.Do(req)
	if errors.Is(err, context.DeadlineExceeded) {
		return fmt.Errorf("the workbench at %s %w", base, ErrBusy)
	}
	if err != nil {
		return ErrNotRunning
	}
	res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return ErrNotRunning
	}
	return nil
}
