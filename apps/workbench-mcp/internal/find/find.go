// Package find answers where the running asset-workbench is.
//
// Its address is, in order: the one given (--url, or WORKBENCH_URL), else the port the desktop
// app keeps in desktop.lock in the workbench home (ASSET_WORKBENCH_HOME, else ~/.asset-workbench;
// the same lookup as asset_workbench.settings.home and desktop.lock_path), if it answers.
// It is asked again for every call, so a workbench started again on another port is found.
package find

import (
	"context"
	"errors"
	"fmt"
	"net/http"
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
		return strings.TrimRight(given, "/") + "/", nil
	}
	home, err := Home()
	if err != nil {
		return "", ErrNotRunning
	}
	return fromLock(ctx, filepath.Join(home, LockFile))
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
	if !answers(ctx, base) {
		return "", ErrNotRunning
	}
	return base, nil
}

// answers is whether a workbench answers at base: its settings.json within a second.
func answers(ctx context.Context, base string) bool {
	ctx, cancel := context.WithTimeout(ctx, time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, base+"settings.json", nil)
	if err != nil {
		return false
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return false
	}
	res.Body.Close()
	return res.StatusCode == http.StatusOK
}
