package ctl

import (
	"context"
	"encoding/json"
	"fmt"
	"strings"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
)

// listDone is what a tool that works through a list answers of it: the names it could not make,
// and the ones it had no time for.
type listDone struct {
	Refused []string `json:"refused"`
	Left    []string `json:"left"`
}

// worksThroughAList is whether a tool may answer with some of its list left, to be asked for by
// name: it takes `only` and answers `left`.
func worksThroughAList(tool agenttools.Tool, takes schema) bool {
	var answers schema
	return takes.has("only") && json.Unmarshal(tool.OutputSchema, &answers) == nil && answers.has("left")
}

// finish shows answer and asks again for what the call had no time for, until nothing is left. A
// list with a refused piece is a failure, whatever else was made. Broken off part way, what was
// done until then is answered all the same: the files are there.
func (t Terminal) finish(ctx context.Context, wb Workbench, tool agenttools.Tool, answer agenttools.Answer, given flags) error {
	var whole map[string]any
	brokenOff := t.goThrough(ctx, wb, tool, answer, given, &whole)
	if whole == nil {
		return brokenOff
	}
	if given.json {
		result, err := json.Marshal(whole)
		if err != nil {
			return err
		}
		fmt.Fprintln(t.Out, spread(result))
	}
	if refused, _ := whole["refused"].([]any); len(refused) > 0 {
		couldNot := fmt.Errorf("%d of the list could not be made: %s", len(refused), joinedNames(refused))
		if brokenOff != nil {
			return fmt.Errorf("%w; %w", brokenOff, couldNot)
		}
		return couldNot
	}
	return brokenOff
}

// goThrough calls the tool until its list is done, each answer shown as it comes (its words) and
// joined to whole; an answer that is no list's is shown and leaves whole nil.
func (t Terminal) goThrough(ctx context.Context, wb Workbench, tool agenttools.Tool, answer agenttools.Answer, given flags, whole *map[string]any) error {
	for before := -1; ; {
		var done listDone
		if err := json.Unmarshal(answer.Result, &done); err != nil {
			return t.show(answer, given)
		}
		if err := joined(whole, answer.Result); err != nil {
			return err
		}
		if !given.json {
			if err := t.show(answer, given); err != nil {
				return err
			}
		}
		if len(done.Left) == 0 {
			return nil
		}
		if before >= 0 && len(done.Left) >= before {
			return fmt.Errorf("%s got no further; %d left: %s", commandOf(tool.Name), before, strings.Join(done.Left, ", "))
		}
		before = len(done.Left)
		t.note(given, "going on with the %d left", before)
		given.args["only"] = done.Left
		args, err := json.Marshal(given.args)
		if err != nil {
			return err
		}
		if answer, err = wb.Call(ctx, tool.Name, args); err != nil {
			return fmt.Errorf("%w; %d left: %s", takenBack(ctx, tool, err), before, strings.Join(done.Left, ", "))
		}
	}
}

// joined adds one call's result to whole, so that it reads as one call's: a list grows, except
// what is left; what was written once was written; what the command said goes on, line after line;
// the command itself is the first call's, whose arguments were the person's own.
func joined(whole *map[string]any, result json.RawMessage) error {
	var read map[string]any
	if err := json.Unmarshal(result, &read); err != nil {
		return err
	}
	for key, value := range *whole {
		switch sofar := value.(type) {
		case []any:
			if more, isMore := read[key].([]any); isMore && key != "left" {
				read[key] = append(sofar, more...)
			}
		case bool:
			more, _ := read[key].(bool)
			read[key] = sofar || more
		case string:
			if more, _ := read[key].(string); key == "said" && more != "" {
				read[key] = strings.TrimRight(sofar, "\n") + "\n" + more
			} else {
				read[key] = sofar
			}
		}
	}
	*whole = read
	return nil
}

func joinedNames(names []any) string {
	said := make([]string, len(names))
	for i, name := range names {
		said[i] = fmt.Sprint(name)
	}
	return strings.Join(said, ", ")
}
