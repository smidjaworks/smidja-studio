//go:build linux

// The whole way: this command, built, run over stdio by an MCP client, against asset-workbench
// started for real on a game made for the test. Run in the Docker test runner (test.sh sets
// WORKBENCH_MCP_E2E=1), never on the host, whose antivirus catches the servers a run starts.
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"image"
	"image/png"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/workbenchtest"
)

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
	wb := workbenchtest.Start(t, nil)
	s := session(t, wb.Bin, nil, "--url", wb.Base, "--game", "cli")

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

	b := keptBoard(t, wb.Base, "1")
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
	b = keptBoard(t, wb.Base, "1")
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
	wb := workbenchtest.Start(t, nil)
	s := session(t, wb.Bin, nil, "--url", wb.Base, "--game", "cli")
	done, err := s.CallTool(context.Background(), &mcp.CallToolParams{Name: "add_note", Arguments: map[string]any{"text": "# x", "board": "9"}})
	if err != nil {
		t.Fatal(err)
	}
	if !done.IsError || !strings.Contains(text(done), "board.") {
		t.Fatalf("%v: %s", done.IsError, text(done))
	}
}

func TestTheDesktopAppIsFoundByItsLockAndANewBoardIsMade(t *testing.T) {
	wb := workbenchtest.Start(t, nil)
	port := strings.TrimSuffix(strings.TrimPrefix(wb.Base, "http://127.0.0.1:"), "/")
	if err := os.WriteFile(filepath.Join(wb.Home, "desktop.lock"), []byte(port), 0o644); err != nil {
		t.Fatal(err)
	}
	s := session(t, wb.Bin, []string{"ASSET_WORKBENCH_HOME=" + wb.Home, "WORKBENCH_URL=", "WORKBENCH_GAME=cli"})
	made := call(t, s, "new_board", map[string]any{"name": "the world"})
	if made["board"] != "2" || made["name"] != "the world" {
		t.Fatalf("%v", made)
	}
	call(t, s, "add_note", map[string]any{"text": "# The World", "board": "2"})
	if b := keptBoard(t, wb.Base, "2"); len(b.Items) != 1 {
		t.Fatalf("%+v", b)
	}
}

// The desktop app keeps the games it shows in a window in windows.json (ADR 0009); the one there
// is the game relayed to, under its prefix. A folder on the command line is the game "cli".
func TestTheOneGameInADesktopWindowIsRelayedToUnderItsPrefix(t *testing.T) {
	wb := workbenchtest.Start(t, nil)
	port := strings.TrimSuffix(strings.TrimPrefix(wb.Base, "http://127.0.0.1:"), "/")
	if err := os.WriteFile(filepath.Join(wb.Home, "desktop.lock"), []byte(port), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(wb.Home, "windows.json"), []byte(`{"games":["cli"]}`), 0o644); err != nil {
		t.Fatal(err)
	}
	s := session(t, wb.Bin, []string{"ASSET_WORKBENCH_HOME=" + wb.Home, "WORKBENCH_URL=", "WORKBENCH_GAME="})
	made := call(t, s, "new_board", map[string]any{"name": "the world"})
	if made["board"] != "2" {
		t.Fatalf("%v", made)
	}
}

// listedGame puts a new game on the workbench's list and answers its id.
func listedGame(t *testing.T, base, name string) string {
	t.Helper()
	body, _ := json.Marshal(map[string]string{"path": t.TempDir(), "label": name})
	res, err := http.Post(base+"projects/add", "application/json", bytes.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	defer res.Body.Close()
	var game struct {
		ID string `json:"id"`
	}
	if json.NewDecoder(res.Body).Decode(&game); game.ID == "" {
		t.Fatalf("%s was not listed: %s", name, res.Status)
	}
	return game.ID
}

func TestAnAgentChoosesAmongTheOpenGamesAndStaysWithItsOwn(t *testing.T) {
	wb := workbenchtest.Start(t, nil)
	port := strings.TrimSuffix(strings.TrimPrefix(wb.Base, "http://127.0.0.1:"), "/")
	if err := os.WriteFile(filepath.Join(wb.Home, "desktop.lock"), []byte(port), 0o644); err != nil {
		t.Fatal(err)
	}
	fox, owl := listedGame(t, wb.Base, "Fox girl"), listedGame(t, wb.Base, "Owl")
	shows := func(games ...string) {
		data, _ := json.Marshal(map[string][]string{"games": games})
		if err := os.WriteFile(filepath.Join(wb.Home, "windows.json"), data, 0o644); err != nil {
			t.Fatal(err)
		}
	}
	shows(fox, owl)
	// The two tools are there with one group picked too.
	s := session(t, wb.Bin, []string{"ASSET_WORKBENCH_HOME=" + wb.Home, "WORKBENCH_URL=", "WORKBENCH_GAME="}, "--tools", "board")
	done, err := s.CallTool(context.Background(), &mcp.CallToolParams{Name: "list_boards", Arguments: map[string]any{}})
	if err != nil || !done.IsError || !strings.Contains(text(done), "choose_game") {
		t.Fatalf("%v %s", err, text(done))
	}
	call(t, s, "choose_game", map[string]any{"game": "owl"})
	shows(fox)
	if game := call(t, s, "list_boards", map[string]any{})["game"].(map[string]any); game["id"] != owl {
		t.Fatalf("not in the game chosen: %v", game)
	}
	if listed := call(t, s, "list_games", map[string]any{}); listed["works_on"] != owl || len(listed["games"].([]any)) != 2 {
		t.Fatalf("%v", listed)
	}
}

func TestAnAgentPutsAPictureAndADrawingOnTheBoardAndLooksAtThePicture(t *testing.T) {
	wb := workbenchtest.Start(t, nil)
	s := session(t, wb.Bin, nil, "--url", wb.Base, "--game", "cli")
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
	for _, item := range keptBoard(t, wb.Base, "1").Items {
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
