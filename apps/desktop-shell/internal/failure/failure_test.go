package failure

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/look"
)

func logFile(t *testing.T, text string) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), "desktop.log")
	if err := os.WriteFile(path, []byte(text), 0o644); err != nil {
		t.Fatal(err)
	}
	return path
}

func TestTheLogsLastLinesAreShown(t *testing.T) {
	var lines []string
	for i := range 40 {
		lines = append(lines, fmt.Sprintf("line %d", i))
	}
	got := Tail(logFile(t, strings.Join(lines, "\r\n")+"\r\n\r\n"), 3)
	if got != "line 37\nline 38\nline 39" {
		t.Errorf("got %q", got)
	}
}

func TestALongLogIsReadFromItsEnd(t *testing.T) {
	long := strings.Repeat("x", 100*1024) + "\nTraceback (most recent call last):\nModuleNotFoundError: no module named 'fastapi'\n"
	got := Tail(logFile(t, long), TailLines)
	if !strings.HasSuffix(got, "ModuleNotFoundError: no module named 'fastapi'") || strings.Contains(got, "xxx") {
		t.Errorf("got %q", got[:min(len(got), 120)])
	}
}

func TestNoLogIsNoTail(t *testing.T) {
	if got := Tail(filepath.Join(t.TempDir(), "missing.log"), TailLines); got != "" {
		t.Errorf("got %q", got)
	}
	if got := Tail(logFile(t, ""), TailLines); got != "" {
		t.Errorf("empty: got %q", got)
	}
}

func TestWhatIsNotTextIsMadeReadable(t *testing.T) {
	if got := Readable("ok\x00\xff\tthen\r\nend"); got != "ok\uFFFD\uFFFD\tthen\nend" {
		t.Errorf("got %q", got)
	}
}

func TestTheLeadSaysWhoseWordsTheBoxHolds(t *testing.T) {
	r := Report{Error: "the server stopped before it answered", Tail: "boom"}
	if got := r.Lead(); got != "The server stopped before it answered. Its last words:" {
		t.Errorf("got %q", got)
	}
	r = Report{Error: "could not start the bundled Python"}
	if r.Lead() != "It wrote no log. What went wrong:" || r.Shown() != r.Error {
		t.Errorf("no log: lead %q, shown %q", r.Lead(), r.Shown())
	}
}

func TestTheDetailsHoldErrorVersionsAndLog(t *testing.T) {
	r := Report{Error: "boom", Tail: "last line", LogPath: `C:\home\logs\desktop.log`, Versions: []string{"Smidja Studio 1.2.0", "WebView2 131"}}
	got := r.Details()
	for _, part := range []string{"boom", "Smidja Studio 1.2.0\nWebView2 131", `Log: C:\home\logs\desktop.log`, "last line"} {
		if !strings.Contains(got, part) {
			t.Errorf("no %q in %q", part, got)
		}
	}
}

func TestThePageIsThemedAndEscaped(t *testing.T) {
	r := Report{
		Error: "the server stopped before it answered", Tail: "<script>alert(1)</script> & __LOG__",
		LogPath: `C:\a"b\desktop.log`, Mark: "data:image/png;base64,AAAA",
	}
	got := r.Page("__APP__|__BRAND__|__MARK__|__LEAD__|__SHOWN__|__LOG__", look.Dusk)
	want := `#2a2226|#f08a4b|<img class="mark" alt="" src="data:image/png;base64,AAAA">|` +
		`The server stopped before it answered. Its last words:|` +
		`&lt;script&gt;alert(1)&lt;/script&gt; &amp; __LOG__|C:\a&#34;b\desktop.log`
	if got != want {
		t.Errorf("got  %q\nwant %q", got, want)
	}
	if got := (Report{Mark: "javascript:alert(1)"}).Page("__MARK__", look.Dusk); got != "" {
		t.Errorf("a mark that is not a PNG: %q", got)
	}
}
