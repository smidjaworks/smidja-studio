//go:build linux

// Package workbenchtest starts asset-workbench for real, for the tests of the two programs that
// call it. In the Docker test runner only (test.sh sets WORKBENCH_MCP_E2E=1), never on the host,
// whose antivirus catches the servers a run starts.
package workbenchtest

import (
	"encoding/json"
	"fmt"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
	"testing"
	"time"
)

// Running is a workbench that answers at Base, with its one game (cli) open and its own files in
// Home, and Bin, the command of the test's package, built.
type Running struct {
	Base, Home, Bin string
}

func freePort(t *testing.T) int {
	t.Helper()
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer listener.Close()
	return listener.Addr().(*net.TCPAddr).Port
}

// Start builds the command the test's package is, starts asset-workbench on a new game with these
// settings (settings.json's, nil for its own) and waits until it answers.
func Start(t *testing.T, settings map[string]any) Running {
	t.Helper()
	if os.Getenv("WORKBENCH_MCP_E2E") != "1" {
		t.Skip("set WORKBENCH_MCP_E2E=1 (test.sh does, in the Docker runner) to run against the workbench")
	}
	dir := t.TempDir()
	home, game := filepath.Join(dir, "home"), filepath.Join(dir, "game")
	for _, folder := range []string{home, game} {
		if err := os.MkdirAll(folder, 0o755); err != nil {
			t.Fatal(err)
		}
	}
	if settings != nil {
		data, _ := json.Marshal(settings)
		if err := os.WriteFile(filepath.Join(home, "settings.json"), data, 0o644); err != nil {
			t.Fatal(err)
		}
	}
	bin := filepath.Join(dir, "command")
	if out, err := exec.Command("go", "build", "-o", bin, ".").CombinedOutput(); err != nil {
		t.Fatalf("go build: %v\n%s", err, out)
	}
	port := freePort(t)
	app, _ := filepath.Abs("../../../asset-workbench")
	cmd := exec.Command("uv", "run", "--project", app, "asset-workbench", game, "--port", fmt.Sprint(port), "--no-browser")
	cmd.Env = append(os.Environ(), "ASSET_WORKBENCH_HOME="+home, "ASSET_WORKBENCH_RELEASES=http://127.0.0.1:9/latest")
	if venv := os.Getenv("WORKBENCH_APP_VENV"); venv != "" {
		cmd.Env = append(cmd.Env, "UV_PROJECT_ENVIRONMENT="+venv) // the runner's, kept between runs
	}
	logs, _ := os.Create(filepath.Join(dir, "workbench.log"))
	cmd.Stdout, cmd.Stderr = logs, logs
	// Its own process group, so uv and the server it starts stop together.
	cmd.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { syscall.Kill(-cmd.Process.Pid, syscall.SIGTERM); cmd.Wait() })
	base := fmt.Sprintf("http://127.0.0.1:%d/", port)
	for deadline := time.Now().Add(3 * time.Minute); ; time.Sleep(300 * time.Millisecond) {
		if res, err := http.Get(base + "settings.json"); err == nil {
			res.Body.Close()
			if res.StatusCode == http.StatusOK {
				break
			}
		}
		if time.Now().After(deadline) {
			log, _ := os.ReadFile(logs.Name())
			t.Fatalf("the workbench did not answer at %s:\n%s", base, log)
		}
	}
	return Running{Base: base, Home: home, Bin: bin}
}
