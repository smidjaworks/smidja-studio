//go:build linux

// The whole way: this command, built, run over stdio by an MCP client, against asset-workbench
// started for real on a game made for the test. Run in the Docker test runner (test.sh sets
// WORKBENCH_MCP_E2E=1), never on the host, whose antivirus catches the servers a run starts.
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"image"
	"image/png"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

type running struct {
	base string
	home string
	bin  string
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

// startWorkbench starts asset-workbench on a new game and waits until it answers.
func startWorkbench(t *testing.T) running {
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
	bin := filepath.Join(dir, "workbench-mcp")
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
	return running{base: base, home: home, bin: bin}
}

// session is an MCP client talking to the built command over stdio.
func session(t *testing.T, bin string, env []string, args ...string) *mcp.ClientSession {
	t.Helper()
	cmd := exec.Command(bin, args...)
	cmd.Env = append(os.Environ(), env...)
	client := mcp.NewClient(&mcp.Implementation{Name: "test", Version: "test"}, nil)
	s, err := client.Connect(context.Background(), &mcp.CommandTransport{Command: cmd}, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { s.Close() })
	return s
}

// call runs a tool and answers its structured result; a refusal fails the test.
func call(t *testing.T, s *mcp.ClientSession, name string, args map[string]any) map[string]any {
	t.Helper()
	done, err := s.CallTool(context.Background(), &mcp.CallToolParams{Name: name, Arguments: args})
	if err != nil {
		t.Fatalf("%s: %v", name, err)
	}
	if done.IsError {
		t.Fatalf("%s refused: %s", name, text(done))
	}
	data, _ := json.Marshal(done.StructuredContent)
	var out map[string]any
	json.Unmarshal(data, &out)
	return out
}

func text(done *mcp.CallToolResult) string {
	var parts []string
	for _, content := range done.Content {
		if t, ok := content.(*mcp.TextContent); ok {
			parts = append(parts, t.Text)
		}
	}
	return strings.Join(parts, "\n")
}

type kept struct {
	Rev   int `json:"rev"`
	Items []struct {
		ID    string  `json:"id"`
		Kind  string  `json:"kind"`
		Group string  `json:"group"`
		Text  string  `json:"text"`
		X     float64 `json:"x"`
	} `json:"items"`
	Edges []struct {
		From  string `json:"from"`
		To    string `json:"to"`
		Label string `json:"label"`
	} `json:"edges"`
}

// board is the board as the workbench keeps it, read past the MCP server.
func keptBoard(t *testing.T, base, id string) kept {
	t.Helper()
	res, err := http.Get(base + "games/cli/board/boards/" + id + ".json")
	if err != nil {
		t.Fatal(err)
	}
	defer res.Body.Close()
	var b kept
	json.NewDecoder(res.Body).Decode(&b)
	return b
}

func TestAnAgentBuildsABoardThatTheWorkbenchKeeps(t *testing.T) {
	wb := startWorkbench(t)
	s := session(t, wb.bin, nil, "--url", wb.base, "--game", "cli")

	boards := call(t, s, "list_boards", map[string]any{})
	if boards["active"] != "1" {
		t.Fatalf("%v", boards)
	}
	fox := call(t, s, "add_note", map[string]any{"text": "# Fox Girl\nquick, red"})["id"].(string)
	lantern := call(t, s, "add_note", map[string]any{"text": "# Lantern", "near": fox})["id"].(string)
	heroes := call(t, s, "add_group", map[string]any{"name": "heroes", "holding": []string{fox, lantern}})["id"].(string)
	rival := call(t, s, "add_note", map[string]any{"text": "# Rival", "group": heroes})["id"].(string)
	call(t, s, "relate", map[string]any{"from": fox, "to": rival, "label": "rivals"})
	call(t, s, "add_swatch", map[string]any{"colours": []string{"#c84b2c", "#222222"}, "names": []string{"coat"}})
	call(t, s, "edit_note", map[string]any{"id": lantern, "text": "# Lantern\nlit at dusk"})

	b := keptBoard(t, wb.base, "1")
	groups := map[string]string{}
	for _, item := range b.Items {
		groups[item.ID] = item.Group
	}
	if groups[fox] != heroes || groups[lantern] != heroes || groups[rival] != heroes {
		t.Fatalf("groups: %v", groups)
	}
	if len(b.Edges) != 1 || b.Edges[0].Label != "rivals" || len(b.Items) != 5 {
		t.Fatalf("board: %+v", b)
	}
	// One change per call: seven calls, seven revs.
	if b.Rev != 7 {
		t.Fatalf("rev %d", b.Rev)
	}

	done, _ := s.CallTool(context.Background(), &mcp.CallToolParams{Name: "read_board", Arguments: map[string]any{}})
	read := text(done)
	for _, want := range []string{`group ` + heroes + ` "heroes"`, "lit at dusk", "—rivals→", "#c84b2c coat"} {
		if !strings.Contains(read, want) {
			t.Errorf("read_board lacks %q:\n%s", want, read)
		}
	}

	call(t, s, "remove", map[string]any{"ids": []string{heroes}})
	b = keptBoard(t, wb.base, "1")
	for _, item := range b.Items {
		if item.Group != "" {
			t.Fatalf("%s is still in the removed group", item.ID)
		}
	}
	if len(b.Items) != 4 {
		t.Fatalf("the group's things went with it: %+v", b.Items)
	}
}

func TestARefusalReachesTheAgentAsText(t *testing.T) {
	wb := startWorkbench(t)
	s := session(t, wb.bin, nil, "--url", wb.base, "--game", "cli")
	done, err := s.CallTool(context.Background(), &mcp.CallToolParams{Name: "add_note", Arguments: map[string]any{"text": "# x", "board": "9"}})
	if err != nil {
		t.Fatal(err)
	}
	if !done.IsError || !strings.Contains(text(done), "board.") {
		t.Fatalf("%v: %s", done.IsError, text(done))
	}
}

func TestTheDesktopAppIsFoundByItsLockAndANewBoardIsMade(t *testing.T) {
	wb := startWorkbench(t)
	port := strings.TrimSuffix(strings.TrimPrefix(wb.base, "http://127.0.0.1:"), "/")
	if err := os.WriteFile(filepath.Join(wb.home, "desktop.lock"), []byte(port), 0o644); err != nil {
		t.Fatal(err)
	}
	s := session(t, wb.bin, []string{"ASSET_WORKBENCH_HOME=" + wb.home, "WORKBENCH_URL=", "WORKBENCH_GAME=cli"})
	made := call(t, s, "new_board", map[string]any{"name": "the world"})
	if made["board"] != "2" || made["name"] != "the world" {
		t.Fatalf("%v", made)
	}
	call(t, s, "add_note", map[string]any{"text": "# The World", "board": "2"})
	if b := keptBoard(t, wb.base, "2"); len(b.Items) != 1 {
		t.Fatalf("%+v", b)
	}
}

// The desktop app keeps the games it shows in a window in windows.json (ADR 0009); the one there
// is the game relayed to, under its prefix. A folder on the command line is the game "cli".
func TestTheOneGameInADesktopWindowIsRelayedToUnderItsPrefix(t *testing.T) {
	wb := startWorkbench(t)
	port := strings.TrimSuffix(strings.TrimPrefix(wb.base, "http://127.0.0.1:"), "/")
	if err := os.WriteFile(filepath.Join(wb.home, "desktop.lock"), []byte(port), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(wb.home, "windows.json"), []byte(`{"games":["cli"]}`), 0o644); err != nil {
		t.Fatal(err)
	}
	s := session(t, wb.bin, []string{"ASSET_WORKBENCH_HOME=" + wb.home, "WORKBENCH_URL=", "WORKBENCH_GAME="})
	made := call(t, s, "new_board", map[string]any{"name": "the world"})
	if made["board"] != "2" {
		t.Fatalf("%v", made)
	}
}

func TestAnAgentPutsAPictureAndADrawingOnTheBoardAndLooksAtThePicture(t *testing.T) {
	wb := startWorkbench(t)
	s := session(t, wb.bin, nil, "--url", wb.base, "--game", "cli")
	img := image.NewNRGBA(image.Rect(0, 0, 1600, 800))
	for i := range img.Pix {
		img.Pix[i] = 200
	}
	var file bytes.Buffer
	png.Encode(&file, img)
	path := filepath.Join(t.TempDir(), "lantern.png")
	os.WriteFile(path, file.Bytes(), 0o644)

	pic := call(t, s, "add_picture", map[string]any{"file": path})["id"].(string)
	stroke := map[string]any{"pen": "pen", "colour": "#202020", "size": 4, "points": []float64{0, 0, 80, 40, 160, 0}}
	ink := call(t, s, "add_drawing", map[string]any{"strokes": []any{stroke}, "near": pic})["id"].(string)

	kinds := map[string]string{}
	for _, item := range keptBoard(t, wb.base, "1").Items {
		kinds[item.ID] = item.Kind
	}
	if kinds[pic] != "picture" || kinds[ink] != "ink" {
		t.Fatalf("kept: %v", kinds)
	}

	done, err := s.CallTool(context.Background(), &mcp.CallToolParams{Name: "view_picture", Arguments: map[string]any{"id": pic, "size": 400}})
	if err != nil || done.IsError {
		t.Fatalf("%v %s", err, text(done))
	}
	seen, ok := done.Content[0].(*mcp.ImageContent)
	if !ok {
		t.Fatalf("%+v", done.Content)
	}
	shown, _, err := image.Decode(bytes.NewReader(seen.Data))
	if err != nil || shown.Bounds().Dx() != 400 || shown.Bounds().Dy() != 200 {
		t.Fatalf("%v %v", err, shown.Bounds())
	}
}
