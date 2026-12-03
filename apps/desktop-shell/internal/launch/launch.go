// Package launch reads the window's command line: the shortcuts' (nothing, or --no-browser from
// the start-at-sign-in one), a workspace folder to open, and --attach for working on the window
// against a server already running from a checkout.
package launch

import "strings"

// Options is what the command line asks of the window.
type Options struct {
	// Hidden starts the window hidden, in the tray: the start-at-sign-in shortcut's --no-browser.
	Hidden bool
	// Attach is a running server's address to show instead of starting the bundled one.
	Attach string
	// Server is what goes on to the server's command line (a workspace folder to open).
	Server []string
}

// Parse reads args (the command line without the program's name).
func Parse(args []string) Options {
	var options Options
	for i := 0; i < len(args); i++ {
		switch arg := args[i]; {
		case arg == "--no-browser" || arg == "--hidden":
			options.Hidden = true
		case arg == "--attach" && i+1 < len(args):
			i++
			options.Attach = withSlash(args[i])
		case strings.HasPrefix(arg, "--attach="):
			options.Attach = withSlash(strings.TrimPrefix(arg, "--attach="))
		default:
			options.Server = append(options.Server, arg)
		}
	}
	return options
}

func withSlash(address string) string {
	if strings.HasSuffix(address, "/") {
		return address
	}
	return address + "/"
}
