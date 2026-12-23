// Package launch reads the window's command line: the shortcuts' (nothing, or --no-browser from
// the start-at-sign-in one), a workspace folder to open, --attach for working on the window
// against a server already running from a checkout, and --open/--find, which the Godot addon starts
// it with. Any program may write them, so they are checked here and never reach the server.
package launch

import (
	"path/filepath"
	"strings"
	"unicode"
)

// Options is what the command line asks of the window.
type Options struct {
	// Hidden starts the window hidden, in the tray: the start-at-sign-in shortcut's --no-browser.
	Hidden bool
	// Attach is a running server's address to show instead of starting the bundled one.
	Attach string
	// Open is the Godot project to show, from --open and --find.
	Open Open
	// Server is what goes on to the server's command line (a workspace folder to open).
	Server []string
}

// Open is a Godot project's game to show, and the file in it to find.
type Open struct {
	// Folder is the project's folder, or "" when none is asked for.
	Folder string
	// Find is the file as Godot names it (res://...), or "".
	Find string
}

// Second reads a second start's command line, args[0] its program: only what it asks to open, its
// folder made absolute from workingDir, where that start ran. The rest was for a first start.
func Second(args []string, workingDir string) Open {
	if len(args) == 0 {
		return Open{}
	}
	return Parse(args[1:]).Open.From(workingDir)
}

// From is the ask with a relative folder read from workingDir.
func (o Open) From(workingDir string) Open {
	if o.Folder != "" && !filepath.IsAbs(o.Folder) {
		o.Folder = filepath.Join(workingDir, o.Folder)
	}
	return o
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
		case arg == "--open" || arg == "--find":
			value := ""
			if i+1 < len(args) && !strings.HasPrefix(args[i+1], "--") {
				i++
				value = args[i]
			}
			options.Open.set(arg, value)
		case strings.HasPrefix(arg, "--open=") || strings.HasPrefix(arg, "--find="):
			name, value, _ := strings.Cut(arg, "=")
			options.Open.set(name, value)
		default:
			options.Server = append(options.Server, arg)
		}
	}
	return options
}

func (o *Open) set(name, value string) {
	if name == "--open" {
		o.Folder = value
		return
	}
	o.Find = findable(value)
}

// findLimit is how long a res:// path may be: past it, it is no file's.
const findLimit = 4096

// findable is path when it names a file as Godot does (res://...), else "".
func findable(path string) string {
	inside, ok := strings.CutPrefix(path, "res://")
	if !ok || inside == "" || len(path) > findLimit || strings.ContainsFunc(path, unicode.IsControl) {
		return ""
	}
	return path
}

func withSlash(address string) string {
	if strings.HasSuffix(address, "/") {
		return address
	}
	return address + "/"
}
