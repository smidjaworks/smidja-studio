package page

import (
	"testing"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/frame"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/look"
)

const served = "http://127.0.0.1:8765/"

func serving() *Page {
	p := &Page{}
	p.Serve(served)
	return p
}

func TestALinkFromThePageIsOpenedInTheBrowser(t *testing.T) {
	p := serving()
	for message, want := range map[string]string{
		"open:http://127.0.0.1:8765/guide/docs/index.html": "http://127.0.0.1:8765/guide/docs/index.html",
		"open:https://huggingface.co/some/model":           "https://huggingface.co/some/model",
		"open:javascript:alert(1)":                         "",
		"open:file:///C:/Windows/system32/calc.exe":        "",
		"open:/relative":                                   "",
		"open:":                                            "",
	} {
		if got := p.Heard(message, served, served).Open; got != want {
			t.Errorf("%q: got %q, want %q", message, got, want)
		}
	}
}

func TestOnlyTheServersOwnPageIsHeard(t *testing.T) {
	p := serving()
	for _, origin := range []string{"https://example.com/", "http://127.0.0.1:9999/", "", "not a url"} {
		if got := p.Heard("open:https://example.com/", origin, origin); got != (Reply{}) {
			t.Errorf("from %q: answered %+v", origin, got)
		}
		p.Heard("unsaved:1", origin, origin)
		if got := p.Heard("theme:"+look.Dusk.String(), origin, origin); got.Theme != nil {
			t.Errorf("from %q: painted %+v", origin, got.Theme)
		}
		if got := p.Heard(`pick:{"id":"1"}`, origin, origin); got.Pick != nil {
			t.Errorf("from %q: a file window was asked for", origin)
		}
		if p.Unsaved() {
			t.Errorf("from %q: unsaved was set", origin)
		}
	}
}

func TestAFrameOfAnotherOriginInTheServersPageIsNotHeard(t *testing.T) {
	p := serving()
	if got := p.Heard("open:https://example.com/", "https://example.com/", served); got != (Reply{}) {
		t.Errorf("answered %+v", got)
	}
	p.Heard("unsaved:1", served, served)
	p.Heard("unsaved:0", "https://example.com/", served)
	if !p.Unsaved() {
		t.Error("a stranger frame cleared unsaved")
	}
	if got := p.Frame("window:close", "https://example.com/", served); got.Kind != frame.None {
		t.Errorf("a stranger frame closed the window: %+v", got)
	}
}

func TestAFolderToPickIsReadFromThePage(t *testing.T) {
	got := serving().Heard(`pick:{"id":"7","title":"open a game"}`, served, served)
	if got.Pick == nil || got.Pick.ID != "7" || !got.Pick.Folder() {
		t.Errorf("got %+v", got.Pick)
	}
	if got := serving().Heard("pick:nonsense", served, served); got != (Reply{}) {
		t.Errorf("nonsense: got %+v", got)
	}
}

func TestLeavingThePageForgetsItAndWhatItHeld(t *testing.T) {
	p := serving()
	p.Heard("unsaved:1", served, served)
	p.Leave()
	if p.Unsaved() {
		t.Error("unsaved outlived the page")
	}
	if got := p.Heard("theme:"+look.Dusk.String(), served, served); got.Theme != nil {
		t.Errorf("the page left is still heard: %+v", got)
	}
}

func TestNothingIsHeardBeforeTheServerAnswers(t *testing.T) {
	p := &Page{}
	if got := p.Heard("open:https://example.com/", served, served); got != (Reply{}) {
		t.Fatalf("answered %+v", got)
	}
}

func TestUnsavedFollowsWhatThePageLastSaid(t *testing.T) {
	p := serving()
	p.Heard("unsaved:1", served, served)
	if !p.Unsaved() {
		t.Fatal("unsaved:1 not kept")
	}
	p.Heard("unsaved:0", "http://127.0.0.1:8765/some/where", "http://127.0.0.1:8765/some/where")
	if p.Unsaved() {
		t.Fatal("unsaved:0 not kept")
	}
}

func TestTheThemeThePageSaysIsPainted(t *testing.T) {
	p := serving()

	got := p.Heard("theme:"+look.Dusk.String(), served, served)

	if got.Theme == nil || *got.Theme != look.Dusk {
		t.Fatalf("got %+v", got.Theme)
	}
	if got := p.Heard("theme:dark:nonsense", served, served); got.Theme != nil {
		t.Fatalf("nonsense painted %+v", got.Theme)
	}
}

func TestTheFailedStartsPageIsHeardFromItselfOnly(t *testing.T) {
	for message, want := range map[string]Ask{
		"failed:log": OpenLog, "failed:copy": Copy, "failed:quit": QuitApp, "failed:retry": TryAgain,
		"failed:": NoAsk, "failed:retry ": NoAsk, "open:https://example.com/": NoAsk, "": NoAsk,
	} {
		if got := Own(message, shellPage, shellPage); got != want {
			t.Errorf("%q: got %v, want %v", message, got, want)
		}
	}
	for _, from := range [][2]string{
		{served, served},    // the server's page
		{shellPage, served}, // a blank frame in the server's page
		{served, shellPage}, // cannot be, refused all the same
		{"https://example.com/", "https://example.com/"},
		{"", ""},
		{shellPage + "#x", shellPage},
	} {
		if got := Own("failed:retry", from[0], from[1]); got != NoAsk {
			t.Errorf("from %v: got %v", from, got)
		}
	}
}

func TestTheCaptionsAsksAreHeardFromTheServersPage(t *testing.T) {
	p := serving()
	if got := p.Frame("window:minimise", served, served); got.Kind != frame.Minimise {
		t.Errorf("minimise: got %+v", got)
	}
	if got := p.Frame("window:resize:se", served+"guide/", served); got.Kind != frame.Resize || got.Edge != "se" {
		t.Errorf("resize from a frame of the page: got %+v", got)
	}
	if got := p.Frame("unsaved:1", served, served); got.Kind != frame.None {
		t.Errorf("not a frame message: got %+v", got)
	}
}

func TestTheCaptionsAsksAreHeardFromTheShellsOwnPage(t *testing.T) {
	p := &Page{} // the splash shows before the server answers
	if got := p.Frame("window:drag", shellPage, shellPage); got.Kind != frame.Drag {
		t.Errorf("drag from the splash: got %+v", got)
	}
	if got := p.Frame("window:close", shellPage, served); got.Kind != frame.None {
		t.Errorf("an about:blank frame in the server's page before it answers: got %+v", got)
	}
}

func TestTheCaptionsAsksFromAnywhereElseAreIgnored(t *testing.T) {
	p := serving()
	for _, top := range []string{"https://example.com/", "http://127.0.0.1:9999/", "", shellPage} {
		if got := p.Frame("window:close", shellPage, top); top != shellPage && got.Kind != frame.None {
			t.Errorf("top %q: got %+v", top, got)
		}
		if got := p.Frame("window:close", top, top); top != shellPage && got.Kind != frame.None {
			t.Errorf("from %q: got %+v", top, got)
		}
	}
	if got := p.Frame("window:close", "https://example.com/", shellPage); got.Kind != frame.None {
		t.Errorf("a stranger in the shell's own page: got %+v", got)
	}
}

func TestTheGameMessagesAreRead(t *testing.T) {
	p := serving()
	for message, want := range map[string]*GameAsk{
		"game:open:fox":     {Kind: OpenGame, ID: "fox"},
		"game:here:3f2a-77": {Kind: GameHere, ID: "3f2a-77"},
		"game:games":        {Kind: ShowGames},
		"game:shows:fox":    {Kind: GameShown, ID: "fox"},
		"game:shows:":       {Kind: GameShown},
		"game:shows:a/b":    nil,
		"game:open:":        nil,
		"game:here:a/b":     nil,
		"game:games:fox":    nil,
		"game:close:fox":    nil,
	} {
		got := p.Heard(message, served, served).Game
		if (got == nil) != (want == nil) || (got != nil && *got != *want) {
			t.Errorf("%q: got %+v, want %+v", message, got, want)
		}
	}
}

func TestAGameMessageFromAnotherOriginIsNotHeard(t *testing.T) {
	p := serving()
	if got := p.Heard("game:open:fox", "https://example.com/", served).Game; got != nil {
		t.Errorf("answered %+v", got)
	}
}

func TestThePageHasSpokenOnceTheServersPagePosts(t *testing.T) {
	const origin = "http://127.0.0.1:8765"
	var p Page
	p.Serve(origin + "/")
	p.Heard("unsaved:0", "http://evil.example", "http://evil.example")
	if p.Spoken() {
		t.Fatal("another site's page was heard")
	}
	p.Heard("unsaved:0", origin, origin)
	if !p.Spoken() {
		t.Fatal("it posted")
	}
	p.Serve(origin + "/") // sent to another page there
	if p.Spoken() {
		t.Fatal("the next page has posted nothing yet")
	}
	p.Heard("unsaved:0", origin, origin)
	p.Leave()
	if p.Spoken() {
		t.Fatal("it was left")
	}
}
