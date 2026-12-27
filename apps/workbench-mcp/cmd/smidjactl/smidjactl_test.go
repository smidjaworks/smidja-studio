//go:build linux

// The whole way: smidjactl, built, run as a script runs it, against asset-workbench started for
// real, rendering on a stand-in for ComfyUI. In the Docker test runner only (workbenchtest).
package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"image"
	"image/png"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/workbenchtest"
)

// comfy is a ComfyUI as far as a render needs one: it takes a prompt, has it done at once and
// hands out one picture, whose bytes it answers too; the prompts in broken, as it names them, it fails
// on. It has no websocket, so the workbench asks for the history instead.
func comfy(t *testing.T, broken ...string) (*httptest.Server, []byte) {
	var asked atomic.Int64
	var picture bytes.Buffer
	png.Encode(&picture, image.NewRGBA(image.Rect(0, 0, 16, 16)))
	mux := http.NewServeMux()
	mux.HandleFunc("GET /system_stats", func(w http.ResponseWriter, _ *http.Request) {
		w.Write([]byte(`{"system": {"comfyui_version": "0.3.99"}, "devices": []}`))
	})
	mux.HandleFunc("GET /object_info", func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte(`{}`)) })
	mux.HandleFunc("POST /prompt", func(w http.ResponseWriter, _ *http.Request) {
		fmt.Fprintf(w, `{"prompt_id": "job-%d", "number": 1, "node_errors": {}}`, asked.Add(1))
	})
	mux.HandleFunc("GET /history/{id}", func(w http.ResponseWriter, r *http.Request) {
		if slices.Contains(broken, r.PathValue("id")) {
			fmt.Fprintf(w, `{%q: {"outputs": {}, "status": {"status_str": "error"}}}`, r.PathValue("id"))
			return
		}
		fmt.Fprintf(w, `{%q: {"outputs": {"9": {"images": [{"filename": "fox_00001_.png", "subfolder": "", "type": "output"}]}}, "status": {"status_str": "success"}}}`, r.PathValue("id"))
	})
	mux.HandleFunc("GET /view", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "image/png")
		w.Write(picture.Bytes())
	})
	server := httptest.NewServer(mux)
	t.Cleanup(server.Close)
	return server, picture.Bytes()
}

const pipeline = `{
 "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "x.safetensors"}},
 "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 512, "height": 512, "batch_size": 1}},
 "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "placeholder", "clip": ["4", 1]}},
 "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "bad", "clip": ["4", 1]}},
 "3": {"class_type": "KSampler", "inputs": {"seed": 0, "steps": 20, "cfg": 7.0, "sampler_name": "euler",
  "scheduler": "normal", "denoise": 1.0, "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]}},
 "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
 "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "fox", "images": ["8", 0]}}
}`

// terminal runs commands in a folder of its own, as a person or a script does.
type terminal struct {
	t      *testing.T
	wb     workbenchtest.Running
	folder string
}

func (at terminal) run(args ...string) (out, said string, code int) {
	at.t.Helper()
	cmd := exec.Command(at.wb.Bin, append([]string{"--url", at.wb.Base, "--game", "cli"}, args...)...)
	cmd.Dir = at.folder
	var stdout, stderr bytes.Buffer
	cmd.Stdout, cmd.Stderr = &stdout, &stderr
	err := cmd.Run()
	var ended *exec.ExitError
	if err != nil && !errors.As(err, &ended) {
		at.t.Fatal(err)
	}
	return stdout.String(), stderr.String(), cmd.ProcessState.ExitCode()
}

// done runs a command that must succeed, its --json answer read into answer when there is one.
func (at terminal) done(answer any, args ...string) string {
	at.t.Helper()
	if answer != nil {
		args = append(args, "--json")
	}
	out, said, code := at.run(args...)
	if code != 0 {
		at.t.Fatalf("%v: %d %s", args, code, said)
	}
	if answer != nil {
		if err := json.Unmarshal([]byte(out), answer); err != nil {
			at.t.Fatalf("%v: %v in %s", args, err, out)
		}
	}
	return out
}

func TestABatchIsRenderedLookedAtAndKeptFromATerminal(t *testing.T) {
	pipelines := t.TempDir()
	if err := os.WriteFile(filepath.Join(pipelines, "fox.json"), []byte(pipeline), 0o644); err != nil {
		t.Fatal(err)
	}
	host, rendered := comfy(t)
	wb := workbenchtest.Start(t, map[string]any{"comfy_host": host.URL, "workflow_dir": pipelines})
	at := terminal{t, wb, t.TempDir()}

	var job struct {
		State string `json:"state"`
		Made  []struct {
			RenderID string `json:"render_id"`
		} `json:"made"`
	}
	at.done(&job, "generate", "--prompt", "a red fox, side view", "--pipeline", "fox", "--count", "2", "--wait")
	if job.State != "done" || len(job.Made) != 2 {
		t.Fatalf("%+v", job)
	}
	at.done(nil, "view-picture", "--render-id", job.Made[0].RenderID, "--out", "fox.png")
	file, err := os.Open(filepath.Join(at.folder, "fox.png"))
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	if _, err := png.Decode(file); err != nil {
		t.Fatal(err)
	}
	// The original, as ComfyUI rendered it, is the route's to hand out.
	at.done(nil, "api", "generate/image/"+job.Made[0].RenderID, "--out", "original.png")
	if original, _ := os.ReadFile(filepath.Join(at.folder, "original.png")); !bytes.Equal(original, rendered) {
		t.Fatalf("%d bytes saved, %d rendered", len(original), len(rendered))
	}
	var kept struct {
		New int `json:"new"`
	}
	at.done(&kept, "keep-pictures", "--render-ids", job.Made[0].RenderID, "--render-ids", job.Made[1].RenderID)
	if kept.New != 2 {
		t.Fatalf("%+v", kept)
	}

	// A file is named from the terminal's folder, which the workbench does not run in.
	var card struct {
		ID string `json:"id"`
	}
	at.done(&card, "add-picture", "--file", "fox.png")
	if board := at.done(nil, "read-board"); !strings.Contains(board, card.ID) {
		t.Fatalf("%s is not on the board:\n%s", card.ID, board)
	}
	if _, said, code := at.run("remove", "--ids", card.ID); code != 2 || !strings.Contains(said, "--yes") {
		t.Fatalf("%d %s", code, said)
	}
	at.done(nil, "remove", "--ids", card.ID, "--yes")

	if _, said, code := at.run("read-board", "--board", "99"); code != 1 || !strings.HasPrefix(said, "error: ") {
		t.Fatalf("%d %s", code, said)
	}
	at.oneSession()
}

// oneSession holds that the commands so far are one session in the log, named smidjactl, and that
// a route of the app and one of the game are both read.
func (at terminal) oneSession() {
	at.t.Helper()
	if line := at.done(nil, "api", "renders"); !strings.Contains(line, `"entries"`) {
		at.t.Fatal(line)
	}
	// The log is written behind the calls.
	for deadline := time.Now().Add(10 * time.Second); ; time.Sleep(200 * time.Millisecond) {
		var log struct {
			Sessions []struct {
				Title string `json:"title"`
				Turns int    `json:"turns"`
			} `json:"sessions"`
		}
		out := at.done(nil, "api", "agent/sessions.json")
		if err := json.Unmarshal([]byte(out), &log); err != nil {
			at.t.Fatalf("%v in %s", err, out)
		}
		if len(log.Sessions) == 1 && log.Sessions[0].Title == "smidjactl" && log.Sessions[0].Turns >= 8 {
			return
		}
		if time.Now().After(deadline) {
			at.t.Fatalf("%s", out)
		}
	}
}

func TestWhatWentWrongInPartEndsACommandWithOne(t *testing.T) {
	pipelines := t.TempDir()
	if err := os.WriteFile(filepath.Join(pipelines, "fox.json"), []byte(pipeline), 0o644); err != nil {
		t.Fatal(err)
	}
	host, rendered := comfy(t, "job-2")
	wb := workbenchtest.Start(t, map[string]any{"comfy_host": host.URL, "workflow_dir": pipelines})
	at := terminal{t, wb, t.TempDir()}

	out, said, code := at.run("generate", "--prompt", "a red fox", "--pipeline", "fox", "--count", "2", "--wait")
	if code != 1 || !strings.Contains(said, "1 of 2 failed: ") || !strings.Contains(said, "generation failed") || !strings.Contains(out, "made ") {
		t.Fatalf("%d %s\n%s", code, out, said)
	}

	os.WriteFile(filepath.Join(at.folder, "fox.png"), rendered, 0o644)
	os.WriteFile(filepath.Join(at.folder, "notes.png"), []byte("not a picture"), 0o644)
	out, said, code = at.run("import-files", "--files", "fox.png", "--files", "notes.png")
	if code != 1 || !strings.Contains(said, "1 not done: "+filepath.Join(at.folder, "notes.png")) || !strings.Contains(out, "fox.png") {
		t.Fatalf("%d %s\n%s", code, out, said)
	}

	// The page's address, as it is copied from the browser, is the workbench and the game.
	page := strings.TrimPrefix(at.wb.Base, "http://") + "games/cli/#/assets"
	found, err := exec.Command(at.wb.Bin, "--url", page, "list-pictures", "--q", "red fox", "--json").CombinedOutput()
	if err != nil || !strings.Contains(string(found), `"total": 1`) {
		t.Fatalf("%v\n%s", err, found)
	}
}

func TestTheListIsTheRunningAppsWithNoGameNamed(t *testing.T) {
	wb := workbenchtest.Start(t, nil)
	out, err := exec.Command(wb.Bin, "--url", wb.Base, "tools", "--group", "renders").CombinedOutput()
	if err != nil || !strings.HasPrefix(string(out), "renders\n") || !strings.Contains(string(out), "  generate ") {
		t.Fatalf("%v\n%s", err, out)
	}
}
