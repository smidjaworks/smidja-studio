// Package failure is what the window shows when the server could not start: the error, the last
// lines of the server's log, where the whole log is, and the details copied for a bug report. The
// page itself is the shell's own (failed.html, embedded), drawn in the theme the window keeps;
// its buttons post `failed:<ask>`, heard only from that page (internal/page).
package failure

import (
	"bytes"
	"html"
	"io"
	"os"
	"strings"
	"unicode"
	"unicode/utf8"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/look"
)

// TailLines is how many of the log's last lines the page shows.
const TailLines = 16

// tailBytes is how far from its end the log is read for them.
const tailBytes = 64 * 1024

// Report is one failed start.
type Report struct {
	Error    string
	Tail     string // the log's last lines, "" when there is no log
	LogPath  string
	Versions []string // "Smidja Studio 1.2.0", "Windows 11 ...", "WebView2 ..."
	Mark     string   // a data: URL of the app's icon, or ""
}

// Tail is the last lines of the file at path (at most lines of them), readable; "" when it cannot
// be read or is empty.
func Tail(path string, lines int) string {
	file, err := os.Open(path)
	if err != nil {
		return ""
	}
	defer file.Close()
	info, err := file.Stat()
	if err != nil {
		return ""
	}
	start := max(0, info.Size()-tailBytes)
	if _, err := file.Seek(start, io.SeekStart); err != nil {
		return ""
	}
	raw, err := io.ReadAll(file)
	if err != nil {
		return ""
	}
	if start > 0 { // the first line read is cut: drop it
		if cut := bytes.IndexByte(raw, '\n'); cut >= 0 {
			raw = raw[cut+1:]
		}
	}
	all := strings.Split(strings.TrimRight(Readable(string(raw)), "\n"), "\n")
	if len(all) > lines {
		all = all[len(all)-lines:]
	}
	return strings.TrimSpace(strings.Join(all, "\n"))
}

// Readable is text with \r\n as \n, and anything not valid UTF-8 or not printable (but a newline
// or a tab) as U+FFFD: a log a crash cut off can hold anything.
func Readable(text string) string {
	text = strings.ReplaceAll(text, "\r\n", "\n")
	var out strings.Builder
	for len(text) > 0 {
		r, size := utf8.DecodeRuneInString(text)
		text = text[size:]
		switch {
		case r == '\n' || r == '\t':
			out.WriteRune(r)
		case r == utf8.RuneError || !unicode.IsPrint(r):
			out.WriteRune('�')
		default:
			out.WriteRune(r)
		}
	}
	return out.String()
}

// Shown is what the page shows in its mono box: the log's last lines, or the error when there is
// no log.
func (r Report) Shown() string {
	if r.Tail != "" {
		return r.Tail
	}
	return r.Error
}

// Lead is the sentence over the mono box: what went wrong, then whose words the box holds.
func (r Report) Lead() string {
	if r.Tail != "" {
		return sentence(r.Error) + " Its last words:"
	}
	return "It wrote no log. What went wrong:"
}

// sentence is text with a capital first letter and a full stop.
func sentence(text string) string {
	text = strings.TrimSpace(text)
	if text == "" {
		return "Something went wrong."
	}
	first, size := utf8.DecodeRuneInString(text)
	text = string(unicode.ToUpper(first)) + text[size:]
	if !strings.HasSuffix(text, ".") {
		text += "."
	}
	return text
}

// Details is what *copy details* puts on the clipboard: the error, the versions, the log's tail.
func (r Report) Details() string {
	parts := []string{"Smidja Studio could not start", r.Error}
	if len(r.Versions) > 0 {
		parts = append(parts, strings.Join(r.Versions, "\n"))
	}
	parts = append(parts, "Log: "+r.LogPath)
	if r.Tail != "" {
		parts = append(parts, r.Tail)
	}
	return strings.Join(parts, "\n\n") + "\n"
}

// Page is the failure page (failed.html) with the theme's colours and the report in place of its
// placeholders, every text escaped.
func (r Report) Page(page string, theme look.Theme) string {
	brand, onBrand := theme.Brand()
	mark := ""
	if strings.HasPrefix(r.Mark, "data:image/png;base64,") {
		mark = `<img class="mark" alt="" src="` + html.EscapeString(r.Mark) + `">`
	}
	return strings.NewReplacer(
		"__APP__", theme.App.Hex(),
		"__BAR__", theme.Caption.Hex(),
		"__TEXT__", theme.Text.Hex(),
		"__MUTED__", theme.Muted().Hex(),
		"__BORDER__", theme.Border.Hex(),
		"__BRAND__", brand.Hex(),
		"__ON_BRAND__", onBrand.Hex(),
		"__MARK__", mark,
		"__LEAD__", html.EscapeString(Readable(r.Lead())),
		"__SHOWN__", html.EscapeString(Readable(r.Shown())),
		"__LOG__", html.EscapeString(Readable(r.LogPath)),
	).Replace(page)
}
