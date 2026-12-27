package ctl

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
)

// before is what stands before the command: some tools take arguments of the same names.
type before struct {
	url, game     string
	version, help bool
}

// leading reads the flags before the command and answers the rest, the command first.
func leading(args []string) (before, []string, error) {
	var said before
	for len(args) > 0 && strings.HasPrefix(args[0], "-") {
		name, value, isGiven := cutFlag(args[0])
		args = args[1:]
		switch name {
		case "help", "h":
			said.help = true
			continue
		case "version":
			said.version = true
			continue
		case "url", "game":
		default:
			return said, nil, misuse("there is no --%s before the command; only --url, --game, --version and --help go there", name)
		}
		if !isGiven {
			if len(args) == 0 {
				return said, nil, misuse("--%s needs a value", name)
			}
			value, args = args[0], args[1:]
		}
		if value == "" { // a script's variable that was never set: not whichever game is open
			return said, nil, misuse("--%s needs a value, and is empty", name)
		}
		if name == "url" {
			said.url = value
		} else {
			said.game = value
		}
	}
	return said, args, nil
}

// isShort is whether arg is one letter after one dash (-q). After two it is an argument of that
// name, as a tool may have: --q finds, --h is a height.
func isShort(arg string) bool {
	return !strings.HasPrefix(arg, "--") && len(arg) == 2
}

// cutFlag is a flag's name, and its value when it is written into it (--name=value).
func cutFlag(arg string) (name, value string, isGiven bool) {
	name, value, isGiven = strings.Cut(strings.TrimLeft(arg, "-"), "=")
	return name, value, isGiven
}

// flags is what follows a command: the tool's arguments, and what smidjactl is asked for itself.
type flags struct {
	args                         map[string]any
	json, wait, yes, quiet, help bool
	out                          string
}

// Its own flags after the command; no tool may have an argument named so (a test holds it).
var ownFlags = []string{"json", "wait", "yes", "quiet", "help", "out"}

// own sets the flag of smidjactl's own that name is, if it is one that takes no value.
func (f *flags) own(name string) bool {
	switch name {
	case "json":
		f.json = true
	case "wait":
		f.wait = true
	case "yes", "y":
		f.yes = true
	case "quiet", "q":
		f.quiet = true
	case "help", "h":
		f.help = true
	default:
		return false
	}
	return true
}

// saveTo keeps the file --out names.
func (f *flags) saveTo(path string) (err error) {
	f.out, err = whole(path)
	return err
}

// parse reads the flags after tool's command as its arguments. Only what a flag's type needs is
// checked here: the workbench checks the call whole and says what is wrong in its own words.
func parse(tool agenttools.Tool, takes schema, args []string, in io.Reader) (flags, error) {
	given := flags{args: map[string]any{}}
	command := commandOf(tool.Name)
	if len(args) > 0 && !strings.HasPrefix(args[0], "-") && takesInput(tool, takes) {
		args = append([]string{"--input=" + args[0]}, args[1:]...) // what it works on needs no flag
	}
	for len(args) > 0 {
		arg := args[0]
		args = args[1:]
		if !strings.HasPrefix(arg, "-") || arg == "-" {
			return given, misuse("%s: %q belongs to no flag; every value follows its own, and one with spaces or commas may need quotes", command, arg)
		}
		name, value, isGiven := cutFlag(arg)
		key := strings.ReplaceAll(name, "-", "_")
		argument, isKnown := takes.Properties[key]
		if !isGiven && (isShort(arg) || !isKnown) && given.own(name) {
			continue
		}
		if !isKnown && name != "out" {
			return given, unknownFlag(command, name, takes)
		}
		if !isGiven && argument.Type == "boolean" {
			value = "true"
		} else if !isGiven {
			if len(args) == 0 {
				return given, misuse("%s: --%s needs a value", command, name)
			}
			value, args = args[0], args[1:]
		}
		if !isKnown {
			if err := given.saveTo(value); err != nil {
				return given, misuse("%s: --out %s", command, err)
			}
			continue
		}
		if err := given.take(key, argument, value, slices.Contains(tool.Paths, key), in); err != nil {
			return given, misuse("%s: --%s %s", command, name, err)
		}
	}
	if given.help {
		return given, nil
	}
	for _, name := range takes.Required {
		if _, isThere := given.args[name]; !isThere {
			return given, misuse("%s needs --%s; smidjactl %s --help says what it takes", command, commandOf(name), command)
		}
	}
	return given, nil
}

// takesInput is whether a tool works on a file or folder it calls its input.
func takesInput(tool agenttools.Tool, takes schema) bool {
	return takes.has("input") && slices.Contains(tool.Paths, "input")
}

func unknownFlag(command, name string, takes schema) error {
	if name == "url" || name == "game" {
		return misuse("--%s goes before the command: smidjactl --%s … %s", name, name, command)
	}
	taken := make([]string, len(takes.order))
	for i, each := range takes.order {
		taken[i] = "--" + commandOf(each)
	}
	if len(taken) == 0 {
		return misuse("%s takes no --%s; it takes no arguments", command, name)
	}
	return misuse("%s takes no --%s; it takes %s", command, name, strings.Join(taken, ", "))
}

// take keeps value as the argument key: a list grows with every flag, anything else is given once.
func (f *flags) take(key string, argument property, value string, isPath bool, in io.Reader) error {
	if argument.Type != "array" {
		if _, isThere := f.args[key]; isThere {
			return fmt.Errorf("is given twice; it takes one value")
		}
		read, err := scalar(argument, value, isPath, in)
		if err == nil {
			f.args[key] = read
		}
		return err
	}
	items, err := listItems(argument, value, isPath, in)
	if err != nil {
		return err
	}
	sofar, isThere := f.args[key].([]any)
	if !isThere {
		sofar = []any{} // given empty it is an empty list, which is not the same as none
	}
	f.args[key] = append(sofar, items...)
	return nil
}

// listItems is what one flag adds to a list: numbers apart by commas, one text as it is (it may
// hold commas), objects as JSON, one or a list of them. An empty value adds nothing: --set "" is
// the empty list. A path is never empty.
func listItems(argument property, value string, isPath bool, in io.Reader) ([]any, error) {
	item := property{Type: "string"}
	if argument.Items != nil {
		item = *argument.Items
	}
	if value == "" && !isPath {
		return nil, nil
	}
	switch item.Type {
	case "integer", "number":
		var items []any
		for _, one := range strings.Split(value, ",") {
			read, err := scalar(item, strings.TrimSpace(one), false, in)
			if err != nil {
				return nil, err
			}
			items = append(items, read)
		}
		return items, nil
	case "object", "array":
		read, err := readJSON(value, in)
		if err != nil {
			return nil, err
		}
		if items, isList := read.([]any); isList {
			return items, nil
		}
		return []any{read}, nil
	}
	read, err := scalar(item, value, isPath, in)
	return []any{read}, err
}

func scalar(argument property, value string, isPath bool, in io.Reader) (any, error) {
	switch argument.Type {
	case "boolean":
		if value != "true" && value != "false" {
			return nil, fmt.Errorf("is true or false, not %q", value)
		}
		return value == "true", nil
	case "integer":
		number, err := strconv.ParseInt(value, 10, 64)
		if err != nil {
			return nil, fmt.Errorf("takes a whole number, not %q", value)
		}
		return number, nil
	case "number":
		number, err := strconv.ParseFloat(value, 64)
		if err != nil || math.IsNaN(number) || math.IsInf(number, 0) {
			return nil, fmt.Errorf("takes a number, not %q", value)
		}
		return number, nil
	case "object":
		read, err := readJSON(value, in)
		if _, isObject := read.(map[string]any); err == nil && !isObject {
			return nil, fmt.Errorf("takes a JSON object, {…}")
		}
		return read, err
	}
	if isPath {
		return whole(value)
	}
	return value, nil
}

// readJSON reads JSON from value itself, from the file named after @, or from stdin for "-".
func readJSON(value string, in io.Reader) (any, error) {
	text := []byte(value)
	var err error
	if value == "-" {
		text, err = io.ReadAll(in)
	} else if file, isFile := strings.CutPrefix(value, "@"); isFile {
		if file, err = whole(file); err == nil {
			text, err = os.ReadFile(file)
		}
	}
	if err != nil {
		return nil, fmt.Errorf("could not be read: %w", err)
	}
	// A file written on Windows may start with a byte order mark.
	reader := json.NewDecoder(bytes.NewReader(bytes.TrimPrefix(text, []byte("\xef\xbb\xbf"))))
	reader.UseNumber() // an id or a seed keeps every digit
	var read any
	if err := reader.Decode(&read); err != nil {
		return nil, fmt.Errorf("takes JSON, @file.json or - for stdin: %w", err)
	}
	if reader.More() {
		return nil, fmt.Errorf("takes one JSON value, and there is more after it")
	}
	return read, nil
}

// whole is a path as the workbench, which runs in a folder of its own, takes it: from the
// terminal's folder, ~ for the person's own.
func whole(path string) (string, error) {
	if path == "" {
		return "", fmt.Errorf("takes a file or folder, and is empty")
	}
	if rest, isHome := strings.CutPrefix(path, "~"); isHome && (rest == "" || os.IsPathSeparator(rest[0])) {
		home, err := os.UserHomeDir()
		if err != nil {
			return "", err
		}
		return filepath.Join(home, rest), nil
	}
	return filepath.Abs(path)
}
