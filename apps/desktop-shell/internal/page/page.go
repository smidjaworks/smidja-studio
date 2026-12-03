// Package page reads what the page in the window posts (lib/shell.ts): `open:<url>` for a link
// meant for a new window, `unsaved:1` / `unsaved:0` for work only the page holds, and
// `theme:...` for the colours it paints (internal/look). Only the server's own page is heard;
// anything else in the window (a page a link led to) is ignored.
package page

import (
	"net/url"
	"strings"
	"sync/atomic"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/look"
)

// Reply is what the window has to do about a message: open an address in the user's browser,
// or paint a theme. Most messages ask neither.
type Reply struct {
	Open  string
	Theme *look.Theme
}

// Page is what the window knows of the page it shows.
type Page struct {
	origin  atomic.Value // string, "http://127.0.0.1:<port>", empty until the server answers
	unsaved atomic.Bool
}

// Serve tells the page's origin: the server's address, once it answers.
func (p *Page) Serve(address string) {
	if u, err := url.Parse(address); err == nil {
		p.origin.Store(u.Scheme + "://" + u.Host)
	}
}

// Unsaved says whether the page last said it holds work only it has.
func (p *Page) Unsaved() bool { return p.unsaved.Load() }

// Heard handles one message from the page at origin, and answers what the window has to do.
func (p *Page) Heard(message, origin string) Reply {
	if !p.fromServer(origin) {
		return Reply{}
	}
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
