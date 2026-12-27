// Package ctl is smidjactl: the workbench's agent tools as commands of a terminal
// (docs/spec/ctl.md). Each command is a tool the running workbench lists, its flags the arguments
// of the tool's schema, so a tool added there is a command here without rebuilding. Beside them
// are four of its own: `tools` lists the commands, `games` the games, `api` reads any route, `help`
// explains.
//
// It answers a script as the repo's other command-line tools do: the answer on stdout, everything
// else on stderr, and 0 done, 1 refused or failed, 2 asked for wrongly, 130 stopped by ctrl+c.
package ctl

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"slices"
	"strings"
	"time"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/find"
)

// Workbench is what smidjactl needs of the workbench (api.Client).
type Workbench interface {
	Tools(ctx context.Context) ([]agenttools.Tool, error)
	Call(ctx context.Context, name string, args json.RawMessage) (agenttools.Answer, error)
	Read(ctx context.Context, path string, answer any) error
	Open(ctx context.Context, path string) (io.ReadCloser, string, error)
}

// Terminal is where smidjactl runs: what it reads and writes, and how it reaches the workbench at
// the address and game given before the command ("" for the running app's, api.New).
type Terminal struct {
	In       io.Reader
	Out, Err io.Writer
	Version  string
	Reach    func(url, game string) Workbench
	// Games is the workbench's games, and the one a command goes to there.
	Games func(ctx context.Context, url, game string) (find.Games, error)
	// Every is how often a job waited for is looked at, and Patience how long the workbench may
	// not answer meanwhile (it may be busy, or starting again).
	Every, Patience time.Duration
}

// The exit codes.
const (
	done    = 0
	failed  = 1
	misused = 2
	stopped = 130
)

// usageError is a command asked for wrongly: nothing was sent.
type usageError struct{ said string }

func (e usageError) Error() string { return e.said }

func misuse(format string, args ...any) error { return usageError{fmt.Sprintf(format, args...)} }

// The commands of its own; no tool may be named so (a test holds it).
var ownCommands = []string{"tools", "games", "api", "help"}

// Run is one command, args without the program's name; it answers the exit code.
func Run(ctx context.Context, t Terminal, args []string) int {
	t.In = stoppable{ctx, t.In}
	err := t.run(ctx, args)
	if err == nil {
		return done
	}
	fmt.Fprintf(t.Err, "error: %s\n", err)
	var wrong usageError
	switch {
	case ctx.Err() != nil:
		return stopped
	case errors.As(err, &wrong):
		return misused
	}
	return failed
}

// stoppable is stdin that ctrl+c ends the reading of: a read waits for what may never come.
type stoppable struct {
	ctx context.Context
	in  io.Reader
}

func (s stoppable) Read(into []byte) (int, error) {
	type read struct {
		n   int
		err error
	}
	own, came := make([]byte, len(into)), make(chan read, 1)
	go func() {
		n, err := s.in.Read(own)
		came <- read{n, err}
	}()
	select {
	case <-s.ctx.Done():
		return 0, s.ctx.Err()
	case got := <-came:
		return copy(into, own[:got.n]), got.err
	}
}

func (t Terminal) run(ctx context.Context, args []string) error {
	before, rest, err := leading(args)
	if err != nil {
		return err
	}
	if before.version {
		fmt.Fprintln(t.Out, "smidjactl", t.Version)
		return nil
	}
	if len(rest) == 0 && !before.help {
		return misuse("no command given; smidjactl tools lists them, smidjactl help says how they are used")
	}
	wb := t.Reach(before.url, before.game)
	command := "help"
	if len(rest) > 0 {
		command, rest = rest[0], rest[1:]
	}
	if before.help { // `smidjactl --help generate`, as `smidjactl help generate`
		if command != "help" {
			rest = []string{command}
		}
		command = "help"
	}
	switch command {
	case "tools":
		return t.tools(ctx, wb, rest)
	case "games":
		return t.games(ctx, before, rest)
	case "api":
		return t.api(ctx, wb, rest)
	case "help":
		return t.help(ctx, wb, rest)
	}
	tools, notRunning := listed(ctx, wb)
	tool, err := named(tools, command)
	if err != nil {
		return err
	}
	return t.call(ctx, wb, tools, tool, rest, notRunning)
}

// listed is the workbench's tools, or, with why it was not reached, the ones built in: a command's
// help and a wrong flag are answered with the app closed too.
func listed(ctx context.Context, wb Workbench) ([]agenttools.Tool, error) {
	asking, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	tools, err := wb.Tools(asking)
	if err == nil {
		return agenttools.Own(tools), nil
	}
	var dialled *net.OpError
	switch {
	case asking.Err() != nil && ctx.Err() == nil:
		err = errors.New("the workbench did not say its commands within 10 seconds, so nothing was sent; it may be busy: try again in a moment")
	case errors.As(err, &dialled) && dialled.Op == "dial":
		err = fmt.Errorf("no workbench answers at %s: start it, or give its address with --url", dialled.Addr)
	}
	built, broken := agenttools.Embedded()
	if broken != nil {
		return nil, broken
	}
	return built, err
}

// commandOf is the command a tool is: list_renders is list-renders.
func commandOf(tool string) string { return strings.ReplaceAll(tool, "_", "-") }

// named is the tool command asks for, spelled with - or _.
func named(tools []agenttools.Tool, command string) (agenttools.Tool, error) {
	name := strings.ReplaceAll(command, "-", "_")
	at := slices.IndexFunc(tools, func(tool agenttools.Tool) bool { return tool.Name == name })
	if at >= 0 {
		return tools[at], nil
	}
	var near []string
	for _, tool := range tools {
		if len(name) > 2 && strings.Contains(tool.Name, name) {
			near = append(near, commandOf(tool.Name))
		}
	}
	if len(near) > 0 {
		return agenttools.Tool{}, misuse("there is no command %q; there is %s", command, strings.Join(near, ", "))
	}
	return agenttools.Tool{}, misuse("there is no command %q; smidjactl tools lists them", command)
}

// call runs one tool with the flags given. notRunning is why the workbench was not reached, said
// once the flags are known to be right.
func (t Terminal) call(ctx context.Context, wb Workbench, tools []agenttools.Tool, tool agenttools.Tool, flags []string, notRunning error) error {
	takes, err := schemaOf(tool)
	if err != nil {
		return err
	}
	given, err := parse(tool, takes, flags, t.In)
	if err != nil {
		return err
	}
	if given.help {
		return t.explain(tools, tool, takes)
	}
	if err := allowed(tool, takes, given); err != nil {
		return err
	}
	if notRunning != nil {
		return notRunning
	}
	args, err := json.Marshal(given.args)
	if err != nil {
		return err
	}
	answer, err := wb.Call(ctx, tool.Name, args)
	if err != nil {
		return takenBack(ctx, tool, err)
	}
	if given.wait {
		return t.follow(ctx, wb, tool, answer, given)
	}
	if worksThroughAList(tool, takes) {
		return t.finish(ctx, wb, tool, answer, given)
	}
	if err := t.show(answer, given); err != nil {
		return err
	}
	return notDone(answer.Result)
}

// notDone is a failure for an answer that names what of the call was not done (`refused`: a file
// not brought in, a picture not kept), nil when all of it was. The rest of it is done and shown.
func notDone(result json.RawMessage) error {
	var answered struct {
		Refused []string `json:"refused"`
	}
	if json.Unmarshal(result, &answered) != nil || len(answered.Refused) == 0 {
		return nil
	}
	return fmt.Errorf("%d not done: %s", len(answered.Refused), strings.Join(answered.Refused, ", "))
}

// takenBack is err, or, for a call ctrl+c ended, what becomes of the work asked for: a command on
// files is stopped by the workbench once nobody waits for it, and anything else goes on to its end.
func takenBack(ctx context.Context, tool agenttools.Tool, err error) error {
	switch {
	case ctx.Err() == nil:
		return err
	case slices.Contains(tool.Groups, "files"):
		return errors.New("stopped; the workbench stops the command too, and what it had written by then stays")
	case tool.Annotations != nil && tool.Annotations.ReadOnlyHint:
		return errors.New("stopped")
	}
	return errors.New("stopped waiting; the workbench may still finish what it was asked, so look before asking again")
}

// allowed refuses what the tool cannot do, and what takes something away without --yes.
func allowed(tool agenttools.Tool, takes schema, given flags) error {
	if given.wait && lineOf(tool) == nil {
		return misuse("%s starts no job, so there is nothing to --wait for", commandOf(tool.Name))
	}
	if given.out != "" && !tool.Picture {
		return misuse("%s answers no picture to save with --out", commandOf(tool.Name))
	}
	if err := free(given); err != nil {
		return err
	}
	if !given.yes && takesAway(tool, takes, given.args) {
		return misuse("%s can take away or write over what is there; add --yes to go on", commandOf(tool.Name))
	}
	return nil
}

// takesAway is whether this call may undo what was made. A tool that writes over a file only when
// told to (`force`) is told so by that flag, and one that only plans until `write` is asked for is
// harmless without it.
func takesAway(tool agenttools.Tool, takes schema, args map[string]any) bool {
	if tool.Annotations == nil || tool.Annotations.DestructiveHint == nil || !*tool.Annotations.DestructiveHint {
		return false
	}
	if takes.has("force") {
		return false
	}
	if takes.has("write") {
		return args["write"] == true
	}
	return true
}
