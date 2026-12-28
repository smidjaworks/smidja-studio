package ctl

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/api"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/find"
)

// fake is a workbench with the tools built in: it keeps what each call was sent, answers from a
// table, and its lines from a list of states, one a look.
type fake struct {
	gone    error // why it is not reached, when it is not
	sent    map[string]string
	answers map[string]agenttools.Answer
	rounds  []agenttools.Answer // what each call answers in turn, before the table is asked
	broken  error               // what the call after the last round answers
	refuses map[string]error
	hangs   bool     // whether a call goes on until it is taken back
	looks   []string // what the line's route answers, one a look; the last one stays
	renders string   // what the render line answers, when it is asked beside another
	route   string
	opened  string // what Open answers, and its type
	kind    string
}

// busy is a look the workbench had no answer for.
const busy = "busy"

func (f *fake) Tools(context.Context) ([]agenttools.Tool, error) {
	if f.gone != nil {
		return nil, f.gone
	}
	return agenttools.Embedded()
}

func (f *fake) Call(ctx context.Context, name string, args json.RawMessage) (agenttools.Answer, error) {
	if f.sent == nil {
		f.sent = map[string]string{}
	}
	f.sent[name] = string(args)
	if f.hangs {
		<-ctx.Done()
		return agenttools.Answer{}, ctx.Err()
	}
	if len(f.rounds) > 0 {
		answer := f.rounds[0]
		f.rounds = f.rounds[1:]
		return answer, nil
	}
	if f.broken != nil {
		return agenttools.Answer{}, f.broken
	}
	return f.answers[name], f.refuses[name]
}

func (f *fake) Read(_ context.Context, path string, answer any) error {
	if path == "renders" && f.renders != "" {
		return json.Unmarshal([]byte(f.renders), answer)
	}
	f.route = path
	if len(f.looks) == 0 {
		return errors.New("the workbench is not running")
	}
	look := f.looks[0]
	if len(f.looks) > 1 {
		f.looks = f.looks[1:]
	}
	if look == busy {
		return &api.Refusal{Status: 503, Message: "Service Unavailable"}
	}
	return json.Unmarshal([]byte(look), answer)
}

func (f *fake) Open(_ context.Context, path string) (io.ReadCloser, string, error) {
	f.route = path
	return io.NopCloser(strings.NewReader(f.opened)), f.kind, f.gone
}

// said is what a command wrote and how it ended.
type said struct {
	out, err string
	code     int
}

func run(t *testing.T, wb *fake, args ...string) said { return runWith(t, wb, "", args...) }

func runWith(t *testing.T, wb *fake, stdin string, args ...string) said {
	t.Helper()
	var out, err bytes.Buffer
	code := Run(context.Background(), Terminal{
		In: strings.NewReader(stdin), Out: &out, Err: &err, Version: "test",
		Every: time.Millisecond, Patience: 20 * time.Millisecond,
		Reach: func(url, game string) Workbench { return wb },
	}, args)
	return said{out.String(), err.String(), code}
}

func answered(result, text string) agenttools.Answer {
	answer := agenttools.Answer{Result: json.RawMessage(result)}
	if text != "" {
		answer.Text = &text
	}
	return answer
}

func TestAToolIsACommandAndItsArgumentsAreFlags(t *testing.T) {
	wb := &fake{answers: map[string]agenttools.Answer{"generate": answered(`{"job_id":"r1"}`, "queued job r1")}}
	got := run(t, wb, "generate", "--prompt", "a red fox, side view", "--count=4", "--seed", "4294967295", "--host", "cloud")
	if got.code != 0 || got.out != "queued job r1\n" || got.err != "" {
		t.Fatalf("%+v", got)
	}
	if wb.sent["generate"] != `{"count":4,"host":"cloud","prompt":"a red fox, side view","seed":4294967295}` {
		t.Fatalf("sent %s", wb.sent["generate"])
	}
}

func TestJSONAnswersTheResultAlone(t *testing.T) {
	wb := &fake{answers: map[string]agenttools.Answer{"list_boards": answered(`{"active":"1"}`, "board 1")}}
	if got := run(t, wb, "list-boards", "--json"); got.out != "{\n  \"active\": \"1\"\n}\n" {
		t.Fatalf("%+v", got)
	}
	// The name as the documents write it works too.
	if got := run(t, wb, "list_boards"); got.out != "board 1\n" {
		t.Fatalf("%+v", got)
	}
}

func TestAListTakesItsFlagOnceForEachAndNumbersTogether(t *testing.T) {
	wb := &fake{}
	run(t, wb, "add-swatch", "--colours", "#c84b2c", "--colours", "#222222", "--names", "coat, worn")
	if wb.sent["add_swatch"] != `{"colours":["#c84b2c","#222222"],"names":["coat, worn"]}` {
		t.Fatalf("sent %s", wb.sent["add_swatch"])
	}
	run(t, wb, "view-frames", "--set", "walk", "--indices", "0,4", "--indices", "8")
	if wb.sent["view_frames"] != `{"indices":[0,4,8],"set":"walk"}` {
		t.Fatalf("sent %s", wb.sent["view_frames"])
	}
}

func TestAnEmptyListIsNotNone(t *testing.T) {
	wb := &fake{}
	for _, args := range [][]string{{"--set", ""}, {"--set="}} {
		run(t, wb, append([]string{"tag", "--owners", `{"kind":"prompt","id":"p1"}`}, args...)...)
		if wb.sent["tag"] != `{"owners":[{"id":"p1","kind":"prompt"}],"set":[]}` {
			t.Errorf("%q sent %s", args, wb.sent["tag"])
		}
	}
	run(t, wb, "add-drawing", "--strokes", "[]")
	if wb.sent["add_drawing"] != `{"strokes":[]}` {
		t.Errorf("sent %s", wb.sent["add_drawing"])
	}
}

func TestAnObjectIsJSONFromTheFlagAFileOrStdin(t *testing.T) {
	stroke := `{"pen":"pen","points":[0,0.5,80,40]}`
	file := filepath.Join(t.TempDir(), "strokes.json")
	os.WriteFile(file, []byte("\xef\xbb\xbf["+stroke+","+stroke+"]"), 0o644)
	wb := &fake{}
	for args, want := range map[string]string{stroke: `{"strokes":[` + stroke + `]}`, "@" + file: `{"strokes":[` + stroke + `,` + stroke + `]}`, "-": `{"strokes":[` + stroke + `]}`} {
		got := runWith(t, wb, stroke, "add-drawing", "--strokes", args)
		if got.code != 0 || wb.sent["add_drawing"] != want {
			t.Errorf("%s: %+v sent %s", args, got, wb.sent["add_drawing"])
		}
	}
	for _, wrong := range []string{"{", "{} {}", "@" + file + ".gone"} {
		if got := run(t, wb, "add-drawing", "--strokes", wrong); got.code != 2 || !strings.HasPrefix(got.err, "error: add-drawing: --strokes ") {
			t.Errorf("%s: %+v", wrong, got)
		}
	}
	if got := run(t, wb, "run-recipe", "--recipe", "r", "--knobs", "[1]"); got.code != 2 || !strings.Contains(got.err, "takes a JSON object") {
		t.Errorf("%+v", got)
	}
}

func TestAPathIsMadeWholeFromTheTerminalsFolder(t *testing.T) {
	here := t.TempDir()
	t.Chdir(here)
	here, _ = os.Getwd() // as the system names it
	wb := &fake{}
	run(t, wb, "files-pack-sprites", "--input", "frames", "--output", filepath.Join("out", "fox.png"))
	var sent map[string]string
	json.Unmarshal([]byte(wb.sent["files_pack_sprites"]), &sent)
	if sent["input"] != filepath.Join(here, "frames") || sent["output"] != filepath.Join(here, "out", "fox.png") {
		t.Fatalf("%v", sent)
	}
	run(t, wb, "import-files", "--files", "a.png", "--files", "b.png")
	var files map[string][]string
	json.Unmarshal([]byte(wb.sent["import_files"]), &files)
	if !slices.Equal(files["files"], []string{filepath.Join(here, "a.png"), filepath.Join(here, "b.png")}) {
		t.Fatalf("%v", files)
	}
	home, _ := os.UserHomeDir()
	if got, _ := whole("~/art"); got != filepath.Join(home, "art") {
		t.Fatalf("%s", got)
	}
	if got, _ := whole("~art"); got != filepath.Join(here, "~art") {
		t.Fatalf("%s", got)
	}
}

func TestWhatIsAskedForWronglyIsSaidAndNothingIsSent(t *testing.T) {
	for _, wrong := range []struct{ said, args string }{
		{`no command given`, ""},
		{`there is no command "rendr"; smidjactl tools lists them`, "rendr"},
		{`there is no command "render"; there is list-renders, queue-render, stop-render, retry-render`, "render"},
		{`generate needs --prompt; smidjactl generate --help says what it takes`, "generate"},
		{`generate: --count takes a whole number, not "four"`, "generate --prompt x --count four"},
		{`generate: --prompt needs a value`, "generate --prompt"},
		{`generate: --prompt is given twice; it takes one value`, "generate --prompt x --prompt y"},
		{`generate takes no --colour; it takes --prompt, --pipeline, --count, --seed, --size, --lyrics, --settings, --backdrop, --host`, "generate --colour red"},
		{`generate: "fox" belongs to no flag`, "generate --prompt red fox"},
		{`--game goes before the command: smidjactl --game … generate`, "generate --prompt x --game cli"},
		{`there is no --prompt before the command`, "--prompt x generate"},
		{`export-game: --write is true or false, not "yes"`, "export-game --folder x --write=yes"},
		{`list-boards starts no job`, "list-boards --wait"},
		{`list-boards answers no picture`, "list-boards --out x.png"},
		{`there is no group "render"; the groups are board, catalog, files, library, recipes, renders, sprites, tags`, "tools --group render"},
		{`api takes one route`, "api"},
		{`api takes no --wait`, "api renders --wait"},
	} {
		wb := &fake{}
		got := run(t, wb, strings.Fields(wrong.args)...)
		if got.code != 2 || !strings.HasPrefix(got.err, "error: "+wrong.said) || got.out != "" || len(wb.sent) != 0 {
			t.Errorf("%q: %+v, sent %v; not %q", wrong.args, got, wb.sent, wrong.said)
		}
	}
}

func TestWhatACommandWorksOnNeedsNoFlag(t *testing.T) {
	wb := &fake{}
	here, _ := filepath.Abs("list.json")
	want, _ := json.Marshal(map[string]any{"input": here, "only": []string{"sacks"}})
	if got := run(t, wb, "files-cut-list", "list.json", "--only", "sacks"); got.code != 0 || wb.sent["files_cut_list"] != string(want) {
		t.Fatalf("%+v sent %s", got, wb.sent["files_cut_list"])
	}
	for _, wrong := range [][]string{{"files-cut-list", "one.json", "two.json"}, {"files-cut-list", "--input", "one.json", "two.json"}, {"list-boards", "one"}} {
		if got := run(t, wb, wrong...); got.code != 2 || !strings.Contains(got.err, "belongs to no flag") {
			t.Errorf("%v: %+v", wrong, got)
		}
	}
}

func TestAListIsAskedForAgainUntilNothingIsLeft(t *testing.T) {
	rounds := func() []agenttools.Answer {
		return []agenttools.Answer{
			answered(`{"pieces":[{"name":"a"}],"refused":[],"left":["b","c"],"written":true}`, "a cut"),
			answered(`{"pieces":[{"name":"b"}],"refused":["b"],"left":["c"],"written":true}`, "b refused"),
			answered(`{"pieces":[{"name":"c"}],"refused":[],"left":[],"written":true}`, "c cut"),
		}
	}
	wb := &fake{rounds: rounds()}
	got := run(t, wb, "files-cut-list", "list.json")
	if got.code != 1 || got.out != "a cut\nb refused\nc cut\n" || !strings.Contains(got.err, "1 of the list could not be made: b") {
		t.Fatalf("%+v", got)
	}
	if !strings.Contains(wb.sent["files_cut_list"], `"only":["c"]`) {
		t.Fatalf("sent %s", wb.sent["files_cut_list"])
	}
	wb.rounds = rounds()
	got = run(t, wb, "files-cut-list", "list.json", "--json", "--quiet")
	var whole struct {
		Pieces        []struct{ Name string }
		Refused, Left []string
	}
	if err := json.Unmarshal([]byte(got.out), &whole); err != nil || len(whole.Pieces) != 3 || len(whole.Refused) != 1 || len(whole.Left) != 0 {
		t.Fatalf("%v %+v", err, got)
	}
}

func TestAListBrokenOffSaysWhatWasDoneUntilThen(t *testing.T) {
	wb := &fake{
		rounds: []agenttools.Answer{
			answered(`{"pieces":[{"name":"a"}],"refused":["a"],"left":["b","c"],"written":true,"command":"cut-list list.json","said":"a refused\n"}`, "a refused"),
			answered(`{"pieces":[{"name":"b"}],"refused":[],"left":["c"],"written":false,"command":"cut-list list.json --only b","said":"b cut\n"}`, "b cut"),
		},
		broken: errors.New("the workbench is not running"),
	}
	got := run(t, wb, "files-cut-list", "list.json", "--json", "--quiet")
	if got.code != 1 || got.err != "error: the workbench is not running; 1 left: c; 1 of the list could not be made: a\n" {
		t.Fatalf("%+v", got)
	}
	var whole struct {
		Pieces  []struct{ Name string }
		Left    []string
		Written bool
		Command string
		Said    string
	}
	if err := json.Unmarshal([]byte(got.out), &whole); err != nil {
		t.Fatalf("%v %s", err, got.out)
	}
	if len(whole.Pieces) != 2 || len(whole.Left) != 1 || !whole.Written || whole.Command != "cut-list list.json" || whole.Said != "a refused\nb cut\n" {
		t.Fatalf("%+v", whole)
	}
}

func TestAListThatGetsNoFurtherIsNotAskedForForEver(t *testing.T) {
	stuck := answered(`{"pieces":[],"refused":[],"left":["a"]}`, "nothing cut")
	wb := &fake{answers: map[string]agenttools.Answer{"files_cut_list": stuck}}
	if got := run(t, wb, "files-cut-list", "list.json"); got.code != 1 || !strings.Contains(got.err, "got no further") {
		t.Fatalf("%+v", got)
	}
}

func TestWhatWasNotDoneIsNamedAndEndsWithOne(t *testing.T) {
	brought := answered(`{"files":[{"outcome":"new"},{"outcome":"refused"}],"kept":true,"refused":["notes.png"]}`, "1 new, 1 refused")
	wb := &fake{answers: map[string]agenttools.Answer{"import_files": brought}}
	got := run(t, wb, "import-files", "--files", "a.png", "--files", "notes.png")
	if got.code != 1 || got.out != "1 new, 1 refused\n" || got.err != "error: 1 not done: notes.png\n" {
		t.Fatalf("%+v", got)
	}
	wb.answers["import_files"] = answered(`{"files":[{"outcome":"new"}],"kept":true}`, "1 new")
	if got := run(t, wb, "import-files", "--files", "a.png"); got.code != 0 || got.err != "" {
		t.Fatalf("%+v", got)
	}
}

func TestAnArgumentOfOneLetterIsNotAFlagOfSmidjactls(t *testing.T) {
	wb := &fake{answers: map[string]agenttools.Answer{"list_pictures": answered(`{}`, "one fox"), "add_note": answered(`{}`, "noted")}}
	if got := run(t, wb, "list-pictures", "--q", "fox", "-q"); got.code != 0 || wb.sent["list_pictures"] != `{"q":"fox"}` {
		t.Fatalf("%+v sent %s", got, wb.sent["list_pictures"])
	}
	if got := run(t, wb, "list-boards", "--q"); got.code != 0 {
		t.Fatalf("a tool with no q still reads --q as --quiet: %+v", got)
	}
}

func TestARefusalIsTheWorkbenchsWordsAndCodeOne(t *testing.T) {
	wb := &fake{refuses: map[string]error{"read_board": &api.Refusal{Code: "board.missing", Message: "there is no board 9"}}}
	if got := run(t, wb, "read-board", "--board", "9"); got.code != 1 || got.err != "error: there is no board 9 (board.missing)\n" {
		t.Fatalf("%+v", got)
	}
}

func TestWhatTakesSomethingAwayNeedsYes(t *testing.T) {
	for args, needs := range map[string]bool{
		"remove --ids n1":         true,
		"stop-render --job-id r1": true,
		"unassign-animation --character fox --anim-type walk": true,
		"export-game --folder x":                              false, // the plan
		"export-game --folder x --write":                      true,
		"files-pack-sprites --input a --output b.png":         false, // it writes over nothing
		"files-pack-sprites --input a --output b.png --force": false, // told to by the flag
		"add-note --text x":                                   false,
		"list-boards":                                         false,
	} {
		wb, words := &fake{}, strings.Fields(args)
		first := run(t, wb, words...)
		if !needs {
			if first.code != 0 {
				t.Errorf("%s: %+v", args, first)
			}
			continue
		}
		if first.code != 2 || !strings.Contains(first.err, "add --yes to go on") || len(wb.sent) != 0 {
			t.Errorf("%s: %+v, sent %v", args, first, wb.sent)
		}
		if second := run(t, wb, append(words, "--yes")...); second.code != 0 || len(wb.sent) != 1 {
			t.Errorf("%s --yes: %+v", args, second)
		}
	}
}

func TestAClosedAppIsSaidOnceTheFlagsAreRight(t *testing.T) {
	wb := &fake{gone: errors.New("the workbench is not running")}
	if got := run(t, wb, "generate", "--prompt", "x"); got.code != 1 || got.err != "error: the workbench is not running\n" {
		t.Fatalf("%+v", got)
	}
	if got := run(t, wb, "generate"); got.code != 2 {
		t.Fatalf("%+v", got)
	}
	got := run(t, wb, "tools", "--group", "tags")
	if got.code != 0 || !strings.HasPrefix(got.out, "tags\n") || !strings.HasPrefix(got.err, "the list built in, since the app was not reached") {
		t.Fatalf("%+v", got)
	}
	if got := run(t, wb, "generate", "--help"); got.code != 0 || !strings.HasPrefix(got.out, "usage: smidjactl generate --prompt TEXT [flags]\n") {
		t.Fatalf("%+v", got)
	}
}

func TestAPictureIsSavedAndNeverOverAnother(t *testing.T) {
	png := base64.StdEncoding.EncodeToString([]byte("\x89PNG"))
	wb := &fake{answers: map[string]agenttools.Answer{"view_picture": {Result: json.RawMessage(`{"name":"fox"}`), Image: &agenttools.Image{Data: png, MIME: "image/png"}}}}
	file := filepath.Join(t.TempDir(), "fox.png")
	got := run(t, wb, "view-picture", "--render-id", "x", "--out", file)
	saved, _ := os.ReadFile(file)
	if got.code != 0 || string(saved) != "\x89PNG" || got.err != "saved "+file+"\n" || got.out != "{\n  \"name\": \"fox\"\n}\n" {
		t.Fatalf("%+v %q", got, saved)
	}
	wb.sent = nil
	if got := run(t, wb, "view-picture", "--render-id", "x", "--out", file); got.code != 2 || len(wb.sent) != 0 || !strings.Contains(got.err, "is there already") {
		t.Fatalf("%+v", got)
	}
	if got := run(t, wb, "view-picture", "--render-id", "x", "--out", file, "-y", "-q"); got.code != 0 || got.err != "" {
		t.Fatalf("%+v", got)
	}
	if got := run(t, wb, "view-picture", "--render-id", "x"); !strings.Contains(got.err, "--out picture.png saves it") {
		t.Fatalf("%+v", got)
	}
}

// ---- waiting ---------------------------------------------------------------------------------

// queued is a workbench whose generate starts job r7, listed done with one render at the end.
func queued(looks ...string) *fake {
	return &fake{looks: looks, answers: map[string]agenttools.Answer{
		"generate":     answered(`{"job_id":"r7","paused":false}`, "queued job r7"),
		"run_recipe":   answered(`{"run_id":"c2","paused":false}`, "started run c2"),
		"list_renders": answered(`{"jobs":[{"id":"r8","made":[]},{"id":"r7","made":[{"render_id":"a1"}]}]}`, "r8: other\nr7: rendering (items, done) made a1"),
		"list_runs":    answered(`{"runs":[{"id":"c2"}]}`, "c2: sheet (r, done)"),
	}}
}

func TestWaitingFollowsAJobToItsEndAndSaysWhatItMade(t *testing.T) {
	wb := queued(
		`{"entries":[{"id":"r6","state":"running"},{"id":"r7","state":"waiting"}]}`,
		`{"entries":[{"id":"r6","state":"done"},{"id":"r7","state":"running","items":[{"status":"done"},{"status":"running"}]}]}`,
		`{"entries":[{"id":"r6","state":"done"},{"id":"r7","state":"running","items":[{"status":"done"},{"status":"running"}]}]}`,
		`{"entries":[{"id":"r7","state":"done"}]}`,
	)
	got := run(t, wb, "generate", "--prompt", "x", "--wait")
	if got.code != 0 || got.out != "r7: rendering (items, done) made a1\n" || wb.route != "renders" {
		t.Fatalf("%+v", got)
	}
	if got.err != "queued job r7\nr7: waiting, 1 ahead\nr7: running, 1 of 2\nr7: done\n" {
		t.Fatalf("each change is said once: %q", got.err)
	}
	got = run(t, queued(`{"entries":[{"id":"r7","state":"done"}]}`), "generate", "--prompt", "x", "--wait", "--json", "--quiet")
	var job struct {
		ID   string `json:"id"`
		Made []struct {
			RenderID string `json:"render_id"`
		} `json:"made"`
	}
	if json.Unmarshal([]byte(got.out), &job) != nil || job.ID != "r7" || job.Made[0].RenderID != "a1" || got.err != "" {
		t.Fatalf("%+v", got)
	}
}

func TestWaitingEndsWhenOnlyThePersonCanGoOn(t *testing.T) {
	for look, want := range map[string]string{
		`{"paused":true,"reason":"comfy","entries":[{"id":"r7","state":"waiting"}]}`: "error: r7 waits on the render line: it is paused since ComfyUI stopped answering; resume it in jobs\n",
		`{"entries":[]}`: "error: r7 ended, but so many have since that the render line no longer lists how it went; look for what it made with smidjactl list-pictures\n",
		`{"entries":[{"id":"r7","state":"failed","error":"out of memory"}]}`:                                               "error: r7 failed: out of memory\n",
		`{"entries":[{"id":"r7","state":"stopped"}]}`:                                                                      "error: r7 stopped\n",
		`{"entries":[{"id":"r7","state":"done","result":{"run_image_ids":["a1","a2"],"failed":1,"why":"out of memory"}}]}`: "error: r7: 1 of 3 failed: out of memory\n",
		`{"entries":[{"id":"r7","state":"done","result":{"run_image_ids":[],"failed":2}}]}`:                                "error: r7: 2 of 2 failed\n",
	} {
		got := run(t, queued(look), "generate", "--prompt", "x", "--wait")
		if got.code != 1 || !strings.HasSuffix(got.err, want) {
			t.Errorf("%s: %+v", look, got)
		}
	}
	got := run(t, queued(`{"entries":[{"id":"c2","state":"parked","parked":{"why":"keep what fits"}}]}`), "run-recipe", "--recipe", "r", "--wait")
	if got.code != 1 || !strings.HasSuffix(got.err, "error: c2 waits for you in recipes: keep what fits\n") {
		t.Fatalf("%+v", got)
	}
}

func TestAJobTakenOffTheLineIsNotSaidToHaveEnded(t *testing.T) {
	const waits = `{"entries":[{"id":"r7","state":"waiting"}]}`
	const runs = `{"entries":[{"id":"r7","state":"running"}]}`
	for want, looks := range map[string][]string{
		"error: r7 was taken off the render line before it began, so it made nothing\n":                                            {waits, `{"entries":[]}`},
		"error: r7 was taken off the render line before it was finished; look for what it had made with smidjactl list-pictures\n": {runs, waits, `{"entries":[]}`},
	} {
		got := run(t, queued(looks...), "generate", "--prompt", "x", "--wait")
		if got.code != 1 || !strings.HasSuffix(got.err, want) {
			t.Errorf("%v: %+v", looks, got)
		}
	}
}

func TestTheGamesAreListedWithTheOneACommandGoesTo(t *testing.T) {
	var out, said bytes.Buffer
	open, shut := true, false
	games := find.Games{WorksOn: "owl", Games: []find.Listed{{ID: "fox", Name: "Fox girl", InWindow: &open}, {ID: "owl", Name: "Owl", InWindow: &shut}}}
	code := Run(context.Background(), Terminal{
		In: strings.NewReader(""), Out: &out, Err: &said,
		Reach: func(url, game string) Workbench { return &fake{} },
		Games: func(_ context.Context, url, game string) (find.Games, error) {
			if url != "http://x" || game != "owl" {
				t.Errorf("asked of %q, %q", url, game)
			}
			return games, nil
		},
	}, []string{"--url", "http://x", "--game", "owl", "games"})
	if code != 0 || out.String() != "fox \"Fox girl\", open in a window\nowl \"Owl\", a command goes to it\n" {
		t.Fatalf("%d %q %q", code, out.String(), said.String())
	}
}

func TestTheJobAloneIsAskedForOnceItEnded(t *testing.T) {
	wb := queued(`{"entries":[{"id":"r7","state":"done"}]}`)
	if got := run(t, wb, "generate", "--prompt", "x", "--wait"); got.code != 0 || wb.sent["list_renders"] != `{"job_id":"r7"}` {
		t.Fatalf("%+v sent %s", got, wb.sent["list_renders"])
	}
}

func TestAPausedLineFinishesThePictureItIsOn(t *testing.T) {
	on := `{"paused":true,"entries":[{"id":"r7","state":"running","items":[{"status":"done"},{"status":"running"}]}]}`
	got := run(t, queued(on, on, on, on, `{"paused":true,"entries":[{"id":"r7","state":"done"}]}`), "generate", "--prompt", "x", "--wait")
	if got.code != 0 || strings.Count(got.err, "the render line is paused") != 1 {
		t.Fatalf("its last picture ends the job, and the pause is said once: %+v", got)
	}
}

func TestAJobHeldByAPausedLineIsNotWaitedForForEver(t *testing.T) {
	held := `{"paused":true,"entries":[{"id":"r7","state":"running","items":[{"status":"done"},{"status":"queued"}]}]}`
	unsaid := `{"paused":true,"entries":[{"id":"r7","state":"running"}]}`
	for _, look := range []string{held, unsaid} {
		got := run(t, queued(look), "generate", "--prompt", "x", "--wait")
		if got.code != 1 || !strings.HasSuffix(got.err, "error: r7 waits on the render line: it is paused; resume it in jobs\n") {
			t.Errorf("%s: %+v", look, got)
		}
	}
	// Seen between two pictures once, it may just be beginning the next.
	goesOn := `{"entries":[{"id":"r7","state":"running","items":[{"status":"done"},{"status":"running"}]}]}`
	if got := run(t, queued(held, goesOn, held, goesOn, `{"entries":[{"id":"r7","state":"done"}]}`), "generate", "--prompt", "x", "--wait"); got.code != 0 {
		t.Errorf("%+v", got)
	}
}

func TestARunWhoseRendersWaitOnAPausedLineIsNotWaitedForForEver(t *testing.T) {
	wb := queued(`{"entries":[{"id":"c2","state":"running"}]}`)
	wb.renders = `{"paused":true,"reason":"comfy","entries":[{"id":"r1","state":"waiting"},{"id":"c2-look-render-1","state":"waiting"}]}`
	got := run(t, wb, "run-recipe", "--recipe", "r", "--wait")
	if got.code != 1 || !strings.HasSuffix(got.err, "error: c2 waits on the render line: it is paused since ComfyUI stopped answering; resume it in jobs\n") {
		t.Fatalf("%+v", got)
	}
	wb = queued(`{"entries":[{"id":"c2","state":"running"}]}`, `{"entries":[{"id":"c2","state":"done"}]}`)
	wb.renders = `{"paused":true,"entries":[{"id":"r1","state":"waiting"}]}`
	if got := run(t, wb, "run-recipe", "--recipe", "r", "--wait"); got.code != 0 {
		t.Fatalf("another's render does not hold it: %+v", got)
	}
}

func TestARunSaysWhatItsStepsMade(t *testing.T) {
	wb := queued(`{"entries":[{"id":"c2","state":"done"}]}`)
	wb.answers["list_runs"] = answered(`{"runs":[{"id":"c2"}]}`, "the line goes on\nc2: sheet (r, done)\n  1. render: r7\n  2. sheet: s1\nc1: other (r, done)\n  1. x")
	if got := run(t, wb, "run-recipe", "--recipe", "r", "--wait"); got.out != "c2: sheet (r, done)\n  1. render: r7\n  2. sheet: s1\n" {
		t.Fatalf("%+v", got)
	}
}

func TestAWorkbenchThatStopsAnsweringIsWaitedForAWhile(t *testing.T) {
	got := run(t, queued(), "generate", "--prompt", "x", "--wait")
	if got.code != 1 || !strings.HasSuffix(got.err, "error: stopped waiting for r7: the workbench is not running\n") {
		t.Fatalf("%+v", got)
	}
}

func TestOneAnswerThatFailedDoesNotEndTheWait(t *testing.T) {
	got := run(t, queued(busy, `{"entries":[{"id":"r7","state":"done"}]}`), "generate", "--prompt", "x", "--wait")
	if got.code != 0 {
		t.Fatalf("%+v", got)
	}
}

func TestStoppingEndsAReadOfStdinThatNeverComes(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	time.AfterFunc(20*time.Millisecond, cancel)
	never, writer := io.Pipe()
	defer writer.Close()
	var err bytes.Buffer
	code := Run(ctx, Terminal{In: never, Out: io.Discard, Err: &err, Reach: func(string, string) Workbench { return &fake{} }},
		[]string{"add-drawing", "--strokes", "-"})
	if code != 130 {
		t.Fatalf("%d %s", code, err.String())
	}
}

func TestStoppingACallSaysWhatBecomesOfTheWork(t *testing.T) {
	for want, args := range map[string][]string{
		"stopped; the workbench stops the command too, and what it had written by then stays":            {"files-size-frames", "cut"},
		"stopped waiting; the workbench may still finish what it was asked, so look before asking again": {"new-board", "--name", "x"},
		"stopped": {"list-boards"},
	} {
		ctx, cancel := context.WithCancel(context.Background())
		time.AfterFunc(20*time.Millisecond, cancel)
		var err bytes.Buffer
		code := Run(ctx, Terminal{In: strings.NewReader(""), Out: io.Discard, Err: &err, Reach: func(string, string) Workbench { return &fake{hangs: true} }}, args)
		if code != 130 || err.String() != "error: "+want+"\n" {
			t.Errorf("%v: %d %s", args, code, err.String())
		}
	}
}

func TestStoppingTheWaitLeavesTheJobAndSaysSo(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	time.AfterFunc(20*time.Millisecond, cancel)
	var out, err bytes.Buffer
	wb := queued(`{"entries":[{"id":"r7","state":"running"}]}`)
	code := Run(ctx, Terminal{In: strings.NewReader(""), Out: &out, Err: &err, Every: time.Millisecond, Patience: time.Second,
		Reach: func(string, string) Workbench { return wb }}, []string{"generate", "--prompt", "x", "--wait"})
	if code != 130 || !strings.HasSuffix(err.String(), "error: stopped waiting; r7 goes on, and smidjactl list-renders says where it is\n") || wb.sent["stop_render"] != "" {
		t.Fatalf("%d %s", code, err.String())
	}
}

// ---- the route, the list and the help --------------------------------------------------------

func TestARouteIsReadAsItComes(t *testing.T) {
	wb := &fake{opened: `{"a":1}`, kind: "application/json"}
	if got := run(t, wb, "api", "/renders"); got.out != "{\n  \"a\": 1\n}\n" || wb.route != "renders" {
		t.Fatalf("%+v %s", got, wb.route)
	}
	if got := run(t, wb, "api", "renders", "--out"); got.code != 2 || !strings.Contains(got.err, "--out needs a file") {
		t.Fatalf("%+v", got)
	}
	wb = &fake{opened: "\x89PNG", kind: "image/png"}
	if got := run(t, wb, "api", "library/image/a1"); got.code != 2 || got.out != "" || !strings.Contains(got.err, "save it with --out") {
		t.Fatalf("%+v", got)
	}
	file := filepath.Join(t.TempDir(), "a1.png")
	got := run(t, wb, "api", "library/image/a1", "--out", file)
	if saved, _ := os.ReadFile(file); got.code != 0 || string(saved) != "\x89PNG" {
		t.Fatalf("%+v", got)
	}
}

func TestEveryToolIsACommandThatReadsAndExplainsItself(t *testing.T) {
	tools, err := agenttools.Embedded()
	if err != nil {
		t.Fatal(err)
	}
	listed := run(t, &fake{}, "tools").out
	for _, tool := range tools {
		takes, err := schemaOf(tool)
		if err != nil {
			t.Fatal(err)
		}
		if slices.Contains(ownCommands, tool.Name) {
			t.Errorf("%s is a command of smidjactl's own", tool.Name)
		}
		for name, argument := range takes.Properties {
			if slices.Contains(ownFlags, name) {
				t.Errorf("%s takes %s, a flag of smidjactl's own", tool.Name, name)
			}
			if !slices.Contains([]string{"string", "integer", "number", "boolean", "array", "object"}, argument.Type) {
				t.Errorf("%s: %s is %q, which no flag says", tool.Name, name, argument.Type)
			}
		}
		if len(takes.order) != len(takes.Properties) {
			t.Errorf("%s: %v", tool.Name, takes.order)
		}
		for _, path := range tool.Paths {
			if !takes.has(path) {
				t.Errorf("%s has no %s", tool.Name, path)
			}
		}
		help := run(t, &fake{}, commandOf(tool.Name), "--help")
		if help.code != 0 || !strings.HasPrefix(help.out, "usage: smidjactl "+commandOf(tool.Name)) {
			t.Errorf("%+v", help)
		}
		if strings.Count(listed, "  "+commandOf(tool.Name)+" ") != 1 {
			t.Errorf("%s is not listed once", tool.Name)
		}
	}
	for _, line := range strings.Split(listed, "\n") {
		if len([]rune(line)) > wide {
			t.Errorf("too wide: %s", line)
		}
	}
}

func TestTheCommandsThatStartAJobCanBeWaitedFor(t *testing.T) {
	tools, _ := agenttools.Embedded()
	var waited []string
	for _, tool := range tools {
		if lineOf(tool) != nil {
			waited = append(waited, tool.Name)
		}
	}
	slices.Sort(waited)
	if !slices.Equal(waited, []string{"design_voice", "generate", "make_sounds", "queue_render", "record_lines", "retry_render", "run_recipe"}) {
		t.Fatalf("%v", waited)
	}
}

func TestHelpIsAnsweredWhicheverWayItIsAskedFor(t *testing.T) {
	want := run(t, &fake{}, "generate", "--help").out
	for _, args := range []string{"help generate", "--help generate", "generate -h", "generate --count 2 --help"} {
		if got := run(t, &fake{}, strings.Fields(args)...); got.out != want || got.code != 0 {
			t.Errorf("%s: %+v", args, got)
		}
	}
	for _, args := range []string{"help", "--help", "-h", "help tools", "tools --help"} {
		if got := run(t, &fake{}, strings.Fields(args)...); got.out != usage || got.code != 0 {
			t.Errorf("%s: %+v", args, got)
		}
	}
	if got := run(t, &fake{}, "--version"); got.out != "smidjactl test\n" {
		t.Fatalf("%+v", got)
	}
}

func TestTheAddressAndTheGameAreGivenBeforeTheCommand(t *testing.T) {
	var reached [][2]string
	reach := func(url, game string) Workbench {
		reached = append(reached, [2]string{url, game})
		return &fake{}
	}
	for _, args := range []string{"--url http://x --game cli list-boards", "--game=cli --url=http://x list-boards"} {
		Run(context.Background(), Terminal{Out: io.Discard, Err: io.Discard, Reach: reach}, strings.Fields(args))
	}
	if len(reached) != 2 || reached[0] != [2]string{"http://x", "cli"} || reached[1] != reached[0] {
		t.Fatalf("%v", reached)
	}
}

func TestAnEmptyValueBeforeTheCommandIsRefused(t *testing.T) {
	for _, flag := range []string{"--game", "--url"} {
		for _, args := range [][]string{{flag, "", "list-boards"}, {flag + "=", "list-boards"}} {
			wb := &fake{}
			if got := run(t, wb, args...); got.code != 2 || !strings.Contains(got.err, flag+" needs a value") || len(wb.sent) != 0 {
				t.Errorf("%q: %+v", args, got)
			}
		}
	}
}

func TestWhatIsSavedIsWholeOrNotThere(t *testing.T) {
	folder := t.TempDir()
	file := filepath.Join(folder, "a.png")
	os.WriteFile(file, []byte("before"), 0o644)
	cut := io.MultiReader(strings.NewReader("half"), stoppable{cancelled(), strings.NewReader("")})
	if err := written(file, cut); err == nil {
		t.Fatal("a body cut short is an error")
	}
	if kept, _ := os.ReadFile(file); string(kept) != "before" {
		t.Fatalf("the file that was there is %q", kept)
	}
	if err := written(file, strings.NewReader("after")); err != nil {
		t.Fatal(err)
	}
	kept, _ := os.ReadFile(file)
	there, _ := os.ReadDir(folder)
	if string(kept) != "after" || len(there) != 1 {
		t.Fatalf("%q, %d files", kept, len(there))
	}
}

func cancelled() context.Context {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	return ctx
}

func TestAFileIsNamedAsAShellWouldNameIt(t *testing.T) {
	home := t.TempDir()
	t.Setenv("HOME", home)
	t.Setenv("USERPROFILE", home)
	stroke := `{"pen":"pen","points":[0,0,8,4]}`
	os.WriteFile(filepath.Join(home, "strokes.json"), []byte(stroke), 0o644)
	wb := &fake{opened: "\x89PNG", kind: "image/png"}
	if got := run(t, wb, "add-drawing", "--strokes", "@~/strokes.json"); got.code != 0 || wb.sent["add_drawing"] != `{"strokes":[`+stroke+`]}` {
		t.Errorf("%+v sent %s", got, wb.sent["add_drawing"])
	}
	if got := run(t, wb, "api", "library/image/a1", "--out", "~/a1.png"); got.code != 0 {
		t.Errorf("%+v", got)
	}
	if _, err := os.Stat(filepath.Join(home, "a1.png")); err != nil {
		t.Error(err)
	}
	if got := run(t, wb, "api", "library/image/a1", "--out", ""); got.code != 2 {
		t.Errorf("%+v", got)
	}
}

func TestAWorkbenchThatIsNotThereIsSaidInWords(t *testing.T) {
	refused := &net.OpError{Op: "dial", Net: "tcp", Addr: &net.TCPAddr{IP: net.IPv4(127, 0, 0, 1), Port: 9}, Err: errors.New("connectex: no connection")}
	got := run(t, &fake{gone: fmt.Errorf("Get: %w", refused)}, "generate", "--prompt", "x")
	if got.code != 1 || got.err != "error: no workbench answers at 127.0.0.1:9: start it, or give its address with --url\n" {
		t.Fatalf("%+v", got)
	}
	got = run(t, &fake{gone: errors.New("the workbench is not running")}, "tools", "--json")
	if got.code != 0 || !json.Valid([]byte(got.out)) || !strings.HasPrefix(got.err, "the list built in") {
		t.Fatalf("%s", got.err)
	}
}
