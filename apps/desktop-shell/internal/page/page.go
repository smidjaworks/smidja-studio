// Package page reads what the page in the window posts (lib/shell.ts): `open:<url>` for a link
// meant for a new window, `unsaved:1` / `unsaved:0` for work only the page holds, `theme:...` for
// the colours it paints (internal/look), `pick:...` for a folder or file to pick in the system's
// own window (internal/pick), and `window:...` for what its caption asks of the frame
// (internal/frame), and `game:open:<id>`, `game:here:<id>`, `game:shows:<id>` and `game:games` for which game shows in
// which window (internal/windows, ADR 0009). Only the server's own page is heard; anything else in the window (a page a
// link led to) is ignored.
//
// The shell's own pages (the splash, the failed start's page) are HTML the shell writes, whose
// source each system names its own way (origin_*.go: about:blank in WebView2, wails:// in
// WebKitGTK). From them only `failed:<ask>` is heard (Own), and only while the window shows the
// failed start (the shell asks no more then), and `window:...` (Frame), since the window has no
// caption but theirs while they show. Every message is read with the frame that sent it and the
// window's top document, which Sources makes of what the system tells.
package page

import (
	"net/url"
	"strings"
	"sync/atomic"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/frame"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/look"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/pick"
	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/windows"
)

// Reply is what the window has to do about a message: open an address in the user's browser,
// paint a theme, show the system's window for a folder or a file, or show a game in a window.
// Most messages ask none.
type Reply struct {
	Open  string
	Theme *look.Theme
	Pick  *pick.Ask
	Game  *GameAsk
}

// GameKind is which of the game messages the page posted.
type GameKind int

const (
	// OpenGame is `game:open:<id>`: show the game's window, or make one.
	OpenGame GameKind = iota + 1
	// GameHere is `game:here:<id>`: load the game in the window that posted it.
	GameHere
	// ShowGames is `game:games`: show the games window.
	ShowGames
	// GameShown is `game:shows:<id>`: the page moved to that game by itself, or, with no id, to the
	// games page.
	GameShown
)

// GameAsk is a game message: what it asks, and the game's id (none for ShowGames, windows.Games for
// a GameShown of the games page).
type GameAsk struct {
	Kind GameKind
	ID   string
}

// readGame reads a `game:...` message; nil when it is none of the four or names no usable id.
func readGame(message string) *GameAsk {
	if message == "game:games" {
		return &GameAsk{Kind: ShowGames}
	}
	if message == "game:shows:" {
		return &GameAsk{Kind: GameShown, ID: windows.Games}
	}
	prefixes := map[string]GameKind{"game:open:": OpenGame, "game:here:": GameHere, "game:shows:": GameShown}
	for prefix, kind := range prefixes {
		if id, ok := strings.CutPrefix(message, prefix); ok && windows.Valid(id) {
			return &GameAsk{Kind: kind, ID: id}
		}
	}
	return nil
}

// Page is what the window knows of the page it shows.
type Page struct {
	origin  atomic.Value // string, "http://127.0.0.1:<port>", empty until the server answers
	unsaved atomic.Bool
	spoken  atomic.Bool // the page loaded last has posted something: its scripts run
}

// Serve tells the page's origin, the server's address, as the window is sent to a page there.
func (p *Page) Serve(address string) {
	p.spoken.Store(false)
	if u, err := url.Parse(address); err == nil {
		p.origin.Store(u.Scheme + "://" + u.Host)
	}
}

// Unsaved says whether the page last said it holds work only it has.
func (p *Page) Unsaved() bool { return p.unsaved.Load() }

// Spoken says whether the page the window was last sent to has posted anything (it says its theme
// as it starts): only then can it be told something.
func (p *Page) Spoken() bool { return p.spoken.Load() }

// Leave forgets the server's page as the window leaves it (a restart, a failed start): what it
// said it held is gone with it, and nothing it still posts is heard.
func (p *Page) Leave() {
	p.origin.Store("")
	p.unsaved.Store(false)
	p.spoken.Store(false)
}

// Heard handles one message from the page, sent by a frame at origin in a window whose top
// document is at topOrigin, and answers what the window has to do. Both have to be the server's:
// a frame of another origin inside its page is not heard.
func (p *Page) Heard(message, origin, topOrigin string) Reply {
	if !p.fromServer(origin) || !p.fromServer(topOrigin) {
		return Reply{}
	}
	p.spoken.Store(true)
	switch {
	case message == "unsaved:1":
		p.unsaved.Store(true)
	case message == "unsaved:0":
		p.unsaved.Store(false)
	case strings.HasPrefix(message, "open:"):
		return Reply{Open: browserAddress(strings.TrimPrefix(message, "open:"))}
	case strings.HasPrefix(message, "theme:"):
		if theme, ok := look.Parse(strings.TrimPrefix(message, "theme:")); ok {
			return Reply{Theme: &theme}
		}
	case strings.HasPrefix(message, "game:"):
		return Reply{Game: readGame(message)}
	case strings.HasPrefix(message, pick.Prefix):
		if ask, ok := pick.Parse(message); ok {
			return Reply{Pick: &ask}
		}
	}
	return Reply{}
}

func (p *Page) fromServer(origin string) bool {
	served, _ := p.origin.Load().(string)
	u, err := url.Parse(origin)
	return served != "" && err == nil && u.Scheme+"://"+u.Host == served
}

// browserAddress keeps only an absolute http(s) address.
func browserAddress(address string) string {
	u, err := url.Parse(address)
	if err != nil || (u.Scheme != "http" && u.Scheme != "https") || u.Host == "" {
		return ""
	}
	return u.String()
}

// Frame reads a `window:...` message: heard from the server's page, or from the shell's own page
// (both the sender and the top document that page), and from nothing else in the window.
func (p *Page) Frame(message, origin, topOrigin string) frame.Ask {
	if (p.fromServer(origin) && p.fromServer(topOrigin)) || (ownPage(origin) && ownPage(topOrigin)) {
		return frame.Parse(message)
	}
	return frame.Ask{}
}

// Ask is what the failed start's page (failed.html) asks of the window.
type Ask int

const (
	NoAsk    Ask = iota
	OpenLog      // `failed:log`: the log, selected in Explorer
	Copy         // `failed:copy`: the details, on the clipboard
	QuitApp      // `failed:quit`
	TryAgain     // `failed:retry`: start the server again
)

var asks = map[string]Ask{
	"failed:log":   OpenLog,
	"failed:copy":  Copy,
	"failed:quit":  QuitApp,
	"failed:retry": TryAgain,
}

// Own reads a message from the shell's own page: both the frame that sent it and the window's top
// document have to be that page, and the message one of its four asks. Anything else is NoAsk.
func Own(message, origin, topOrigin string) Ask {
	if !ownPage(origin) || !ownPage(topOrigin) {
		return NoAsk
	}
	return asks[message]
}
