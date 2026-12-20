//go:build !windows

package frame

// Window is what a drag or a resize needs of the window here: Wails' own message handling (its
// WebviewWindow is one), which starts GTK's move or resize from the press it last saw.
type Window interface {
	HandleMessage(message string)
}

// Start begins a drag or a resize of window through Wails (WailsMessage), as its own runtime's
// `--wails-draggable` would: GTK asks the compositor to move or size the window from the press
// held now. Any other ask does nothing.
func (a Ask) Start(window Window) {
	if message, ok := a.WailsMessage(); ok {
		window.HandleMessage(message)
	}
}
