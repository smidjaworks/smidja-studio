package ctl

import (
	"context"
	"encoding/json"
	"fmt"
	"slices"
	"strings"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
)

const usage = `usage: smidjactl [--url ADDRESS] [--game ID] COMMAND [flags]

Works in the running Smidja Studio from a terminal: every tool an agent has there is a command.

commands
  tools            list the commands (--group renders for one group, --json for their schemas)
  games            list the games, and which one a command goes to
  help COMMAND     what a command does and takes, as COMMAND --help
  api ROUTE        read a route of the app (--out FILE to save it)
  COMMAND          any command that tools lists

before the command
  --url ADDRESS    the workbench's address (WORKBENCH_URL; else the running app is found)
  --game ID        the game to work in (WORKBENCH_GAME; else the one open in a window); games lists them
  --version        print the version

flags of every command
  --json           the answer as JSON, for a script
  --wait           for a command that starts a job: follow it to its end
  --out FILE       for a command that answers a picture: save it
  -y, --yes        go on with what removes or writes over something
  -q, --quiet      say nothing beside the answer
  -h, --help       what the command takes

values
  A list takes its flag once for each value; numbers may also stand together, as 1,2,3. JSON is
  given as it is, as @file.json, or as - for stdin. A file or folder may be relative.

exit codes
  0 done, 1 refused or failed, 2 asked for wrongly, 130 stopped with ctrl+c

examples
  smidjactl generate --prompt "a red fox, side view" --count 4 --wait
  smidjactl list-renders --state running
  smidjactl view-picture --render-id RENDER --out fox.png
`

const apiHelp = `usage: smidjactl [--url ADDRESS] [--game ID] api ROUTE [--out FILE]

Reads a route of the app (GET) and writes what it answers: a route of the game is read of the game,
one of the app itself of the app. Only reading: what changes something has a command, or is done in
the app.

examples
  smidjactl api renders
  smidjactl api projects.json
`

// The width help is laid out to.
const wide = 96

func (t Terminal) help(ctx context.Context, wb Workbench, args []string) error {
	switch {
	case len(args) == 0 || args[0] == "help" || args[0] == "tools" || args[0] == "games":
		fmt.Fprint(t.Out, usage)
		return nil
	case args[0] == "api":
		fmt.Fprint(t.Out, apiHelp)
		return nil
	}
	tools, _ := listed(ctx, wb)
	tool, err := named(tools, args[0])
	if err != nil {
		return err
	}
	takes, err := schemaOf(tool)
	if err != nil {
		return err
	}
	return t.explain(tools, tool, takes)
}

// typed says a tool's words with the other tools named as they are typed here: list_renders is
// list-renders.
func typed(tools []agenttools.Tool) *strings.Replacer {
	var pairs []string
	for _, tool := range tools {
		pairs = append(pairs, tool.Name, commandOf(tool.Name))
	}
	return strings.NewReplacer(pairs...)
}

// explain is a command's help: the tool's own words and its arguments', the needed ones first.
func (t Terminal) explain(tools []agenttools.Tool, tool agenttools.Tool, takes schema) error {
	command, said := commandOf(tool.Name), typed(tools)
	needed, free := []string{}, []string{}
	line := "usage: smidjactl " + command
	for _, name := range takes.order {
		if slices.Contains(takes.Required, name) {
			needed = append(needed, name)
			line += " " + flagOf(name, takes.Properties[name])
		} else {
			free = append(free, name)
		}
	}
	if len(free) > 0 {
		line += " [flags]"
	}
	fmt.Fprintf(t.Out, "%s\n\n%s\n", line, wrapped(said.Replace(tool.Description), ""))
	t.arguments("needed", needed, tool.Paths, takes, said)
	t.arguments("flags", free, tool.Paths, takes, said)
	var own []string
	if lineOf(tool) != nil {
		own = append(own, "  --wait\n      Follow the job to its end, and say what it made.")
	}
	if tool.Picture {
		own = append(own, "  --out FILE\n      Save the picture it answers.")
	}
	if takesAway(tool, takes, map[string]any{"write": true}) {
		when := "Needed"
		if takes.has("write") {
			when = "Needed with --write"
		}
		own = append(own, "  -y, --yes\n      "+when+", since it can take away or write over what is there.")
	}
	own = append(own, "  --json\n      The answer as JSON.")
	fmt.Fprintf(t.Out, "\nand\n%s\n", strings.Join(own, "\n"))
	return nil
}

func (t Terminal) arguments(title string, names, paths []string, takes schema, words *strings.Replacer) {
	if len(names) == 0 {
		return
	}
	fmt.Fprintf(t.Out, "\n%s\n", title)
	for _, name := range names {
		argument := takes.Properties[name]
		fmt.Fprintf(t.Out, "  %s\n", flagOf(name, argument))
		said := words.Replace(argument.Description)
		if slices.Contains(paths, name) {
			said += " Here it may also be named from the folder you are in."
		}
		if argument.Type == "array" {
			said = strings.TrimSpace(said + " A list: give the flag once for each.")
		}
		if said != "" {
			fmt.Fprintln(t.Out, wrapped(said, "      "))
		}
	}
}

// flagOf is a flag and what it takes: `--state waiting|running`, `--count NUMBER`, `--write`.
func flagOf(name string, argument property) string {
	flag, kind := "--"+commandOf(name), argument
	if argument.Type == "array" && argument.Items != nil {
		kind = *argument.Items
	}
	if len(kind.Enum) > 0 {
		values := make([]string, len(kind.Enum))
		for i, value := range kind.Enum {
			values[i] = fmt.Sprint(value)
		}
		return flag + " " + strings.Join(values, "|")
	}
	switch kind.Type {
	case "boolean":
		return flag
	case "integer", "number":
		return flag + " NUMBER"
	case "object", "array":
		return flag + " JSON"
	}
	return flag + " TEXT"
}

// wrapped is text over lines of the help's width, each after indent.
func wrapped(text, indent string) string {
	var out []string
	for _, paragraph := range strings.Split(text, "\n") {
		line := ""
		for _, word := range strings.Fields(paragraph) {
			if line != "" && len([]rune(indent+line+" "+word)) > wide {
				out = append(out, indent+line)
				line = ""
			}
			line = strings.TrimSpace(line + " " + word)
		}
		out = append(out, strings.TrimRight(indent+line, " "))
	}
	return strings.Join(out, "\n")
}

// tools lists the commands by group, each once, under the first group it is in, or those of one
// group.
func (t Terminal) tools(ctx context.Context, wb Workbench, args []string) error {
	takes := schema{Properties: map[string]property{"group": {Type: "string"}}, order: []string{"group"}}
	given, err := parse(agenttools.Tool{Name: "tools"}, takes, args, t.In)
	if err != nil {
		return err
	}
	if given.help {
		fmt.Fprint(t.Out, usage)
		return nil
	}
	tools, notRunning := listed(ctx, wb)
	groups := agenttools.Groups(tools)
	if group, isGiven := given.args["group"].(string); isGiven {
		if !slices.Contains(groups, group) {
			return misuse("there is no group %q; the groups are %s", group, strings.Join(groups, ", "))
		}
		groups = []string{group}
		tools = agenttools.Pick{group}.Offered(tools)
	}
	if notRunning != nil {
		t.note(given, "the list built in, since the app was not reached: %s", notRunning)
	}
	if given.json {
		data, err := json.Marshal(tools)
		if err != nil {
			return err
		}
		fmt.Fprintln(t.Out, spread(data))
		return nil
	}
	fmt.Fprint(t.Out, table(tools, groups))
	return nil
}

// games lists the workbench's games, saying which one a command goes to.
func (t Terminal) games(ctx context.Context, at before, args []string) error {
	given, err := parse(agenttools.Tool{Name: "games"}, schema{}, args, t.In)
	if err != nil {
		return err
	}
	if given.help {
		fmt.Fprint(t.Out, usage)
		return nil
	}
	listed, err := t.Games(ctx, at.url, at.game)
	if err != nil {
		return err
	}
	if given.json {
		data, err := json.Marshal(listed)
		if err != nil {
			return err
		}
		fmt.Fprintln(t.Out, spread(data))
		return nil
	}
	if len(listed.Games) == 0 {
		t.note(given, "the workbench has no games yet")
		return nil
	}
	fmt.Fprintln(t.Out, listed.Lines("a command goes to it", "a command goes to it"))
	return nil
}

func table(tools []agenttools.Tool, groups []string) string {
	width := 0
	for _, tool := range tools {
		width = max(width, len(tool.Name))
	}
	var parts []string
	for _, group := range groups {
		part := ""
		for _, tool := range tools {
			if len(groups) == 1 || (len(tool.Groups) > 0 && tool.Groups[0] == group) {
				part += fmt.Sprintf("  %-*s  %s\n", width, commandOf(tool.Name), brief(tool.Description, wide-width-4))
			}
		}
		if part != "" {
			parts = append(parts, group+"\n"+part)
		}
	}
	return strings.Join(parts, "\n")
}

// brief is what a tool does in a few words: its first sentence as far as a stop in it, cut at a
// word where that is still longer than most letters.
func brief(text string, most int) string {
	said := strings.Join(strings.Fields(text), " ")
	for _, stop := range []string{". ", ": ", "; ", " ("} {
		said, _, _ = strings.Cut(said, stop)
	}
	said = strings.TrimSuffix(said, ".")
	if len([]rune(said)) <= most {
		return said
	}
	said = string([]rune(said)[:most-1])
	if end := strings.LastIndex(said, " "); end > 0 {
		said = said[:end]
	}
	return strings.TrimRight(said, " ,") + "…"
}
