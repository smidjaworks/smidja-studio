//go:build !windows

package page

import (
	"testing"

	"github.com/ppincak/smidja-studio/apps/desktop-shell/internal/frame"
)

// shellPage is the address WebKitGTK shows for a page the shell writes itself (Wails loads it as
// wails://).
const shellPage = "wails://"

func TestWebKitsOneAddressIsBothTheSenderAndTheTop(t *testing.T) {
	sender, top := Sources(served+"#/board", "")
	if sender != served+"#/board" || top != served+"#/board" {
		t.Fatalf("got %q, %q", sender, top)
	}
}

func TestTheServersPageIsHeardWithOnlyItsAddressSaid(t *testing.T) {
	p := serving()
	sender, top := Sources(served+"#/settings/about", "")
	if got := p.Heard("open:https://example.com/", sender, top); got.Open != "https://example.com/" {
		t.Errorf("open: got %+v", got)
	}
	if got := p.Frame("window:drag", sender, top); got.Kind != frame.Drag {
		t.Errorf("drag: got %+v", got)
	}
}

func TestTheShellsPageIsHeardUnderEitherFormOfItsAddress(t *testing.T) {
	for _, source := range []string{"wails://", "wails:///"} {
		sender, top := Sources(source, "")
		if got := Own("failed:retry", sender, top); got != TryAgain {
			t.Errorf("%q: got %v", source, got)
		}
	}
	for _, source := range []string{"about:blank", "wails://x/", "wails:///index.html", "wails:", ""} {
		sender, top := Sources(source, "")
		if got := Own("failed:retry", sender, top); got != NoAsk {
			t.Errorf("%q: got %v", source, got)
		}
	}
}
