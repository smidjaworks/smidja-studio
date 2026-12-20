package page

import "testing"

// shellPage is the source WebView2 names for a page the shell writes itself.
const shellPage = "about:blank"

func TestWebView2NamesTheSenderAndTheTopApart(t *testing.T) {
	sender, top := Sources("https://example.com/", served)
	if sender != "https://example.com/" || top != served {
		t.Fatalf("got %q, %q", sender, top)
	}
}

func TestWebKitsNameForTheShellsPageIsNotItHere(t *testing.T) {
	if got := Own("failed:retry", "wails://", "wails://"); got != NoAsk {
		t.Fatalf("got %v", got)
	}
}
