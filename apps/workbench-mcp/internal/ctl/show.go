package ctl

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"strings"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
)

// show writes a tool's answer: its words, or its result with --json (or when it has no words), and
// its picture into the file --out names.
func (t Terminal) show(answer agenttools.Answer, given flags) error {
	if given.out != "" {
		if err := t.save(answer.Image, given); err != nil {
			return err
		}
	}
	if answer.Text != nil && !given.json {
		fmt.Fprintln(t.Out, *answer.Text)
	} else {
		fmt.Fprintln(t.Out, spread(answer.Result))
	}
	if answer.Image != nil && given.out == "" {
		t.note(given, "it answered a picture too; --out picture.png saves it")
	}
	return nil
}

// spread is JSON over several lines, for a person and a script alike.
func spread(result json.RawMessage) string {
	var out bytes.Buffer
	if json.Indent(&out, result, "", "  ") != nil {
		return string(result)
	}
	return out.String()
}

// note says something beside the answer, on stderr, unless --quiet.
func (t Terminal) note(given flags, format string, args ...any) {
	if !given.quiet {
		fmt.Fprintf(t.Err, format+"\n", args...)
	}
}

// free refuses an --out that is there already, before anything is asked for.
func free(given flags) error {
	if given.out == "" || given.yes {
		return nil
	}
	if _, err := os.Stat(given.out); !errors.Is(err, fs.ErrNotExist) {
		return misuse("%s is there already; add --yes to write over it", given.out)
	}
	return nil
}

func (t Terminal) save(image *agenttools.Image, given flags) error {
	if image == nil {
		return errors.New("the workbench answered no picture, so nothing was saved")
	}
	data, err := base64.StdEncoding.DecodeString(image.Data)
	if err != nil {
		return fmt.Errorf("the workbench answered a picture that is not base64: %w", err)
	}
	if err := written(given.out, bytes.NewReader(data)); err != nil {
		return err
	}
	kind := strings.TrimPrefix(image.MIME, "image/")
	ending := strings.ToLower(strings.TrimPrefix(filepath.Ext(given.out), "."))
	if ending != kind && !(ending == "jpg" && kind == "jpeg") {
		t.note(given, "saved %s, which is a %s", given.out, strings.ToUpper(kind))
		return nil
	}
	t.note(given, "saved %s", given.out)
	return nil
}

// api writes what a route answers (GET), as it comes. It only reads: what removes, and settings
// and keys, are the app's to change.
func (t Terminal) api(ctx context.Context, wb Workbench, args []string) error {
	var given flags
	var paths []string
	for len(args) > 0 {
		arg := args[0]
		args = args[1:]
		if !strings.HasPrefix(arg, "-") {
			paths = append(paths, arg)
			continue
		}
		name, value, isGiven := cutFlag(arg)
		switch {
		case name == "out" && (isGiven || len(args) > 0):
			if !isGiven {
				value, args = args[0], args[1:]
			}
			if err := given.saveTo(value); err != nil {
				return misuse("api: --out %s", err)
			}
		case name == "out":
			return misuse("api: --out needs a file to write into")
		case !isGiven && name != "json" && name != "wait" && given.own(name):
		default:
			return misuse("api takes no --%s; it takes a route, --out, --yes and --quiet", name)
		}
	}
	if given.help {
		fmt.Fprint(t.Out, apiHelp)
		return nil
	}
	if len(paths) != 1 {
		return misuse("api takes one route, such as smidjactl api renders")
	}
	if err := free(given); err != nil {
		return err
	}
	body, kind, err := wb.Open(ctx, strings.TrimLeft(paths[0], "/"))
	if err != nil {
		return err
	}
	defer body.Close()
	if given.out != "" {
		return t.keep(body, given)
	}
	if !strings.HasPrefix(kind, "text/") && !strings.Contains(kind, "json") && !strings.Contains(kind, "xml") {
		return misuse("%s is %s, not text; save it with --out", paths[0], kind)
	}
	if strings.HasPrefix(kind, "application/json") {
		data, err := io.ReadAll(body)
		if err != nil {
			return err
		}
		fmt.Fprintln(t.Out, spread(data))
		return nil
	}
	_, err = io.Copy(t.Out, body)
	return err
}

// keep writes body into the file --out names.
func (t Terminal) keep(body io.Reader, given flags) error {
	if err := written(given.out, body); err != nil {
		return err
	}
	t.note(given, "saved %s", given.out)
	return nil
}

// written writes body into path whole or not at all: it is written beside it and takes its place
// once it is all there, so one cut short neither stays nor costs the file that was there.
func written(path string, body io.Reader) error {
	file, err := os.CreateTemp(filepath.Dir(path), ".smidjactl-*")
	if err != nil {
		return err
	}
	_, err = io.Copy(file, body)
	if err = errors.Join(err, file.Close()); err == nil {
		err = os.Chmod(file.Name(), 0o644) // a temporary file is its writer's alone
	}
	if err == nil {
		err = os.Rename(file.Name(), path)
	}
	if err != nil {
		os.Remove(file.Name())
	}
	return err
}
