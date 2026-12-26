package ctl

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/api"
)

// line is one of the workbench's lines of long work, and how a job on it is followed: by the
// line's plain route, which the log keeps no call of, then read once with its tool at the end.
type line struct {
	name  string // as it is said
	id    string // what a tool that starts a job answers its id as
	route string
	tool  string // the tool that lists the jobs, and where in its result they are
	jobs  string
	args  func(id string) any
}

var lines = []line{
	{name: "render line", id: "job_id", route: "renders", tool: "list_renders", jobs: "jobs",
		args: func(string) any { return map[string]any{"limit": 100} }},
	{name: "recipes line", id: "run_id", route: "recipe-runs", tool: "list_runs", jobs: "runs",
		args: func(id string) any { return map[string]any{"run": id} }},
}

// lineOf is the line tool puts a job on, nil when it starts none: it answers the job's id, and
// whether the line is paused.
func lineOf(tool agenttools.Tool) *line {
	var answers schema
	if json.Unmarshal(tool.OutputSchema, &answers) != nil || !answers.has("paused") {
		return nil
	}
	for i := range lines {
		if answers.has(lines[i].id) {
			return &lines[i]
		}
	}
	return nil
}

// entry is a job as its line's route lists it.
type entry struct {
	ID     string `json:"id"`
	State  string `json:"state"`
	Error  string `json:"error"`
	Parked *struct {
		Why string `json:"why"`
	} `json:"parked"`
	Items []struct {
		Status string `json:"status"`
	} `json:"items"`
}

// pausedFor is why a line is paused, in words.
var pausedFor = map[string]string{
	"comfy":     "it is paused since ComfyUI stopped answering",
	"restarted": "it is paused since the app started again with work left",
}

type now struct {
	Paused  bool    `json:"paused"`
	Reason  string  `json:"reason"`
	Entries []entry `json:"entries"`
}

// find is the job id, and how many go before it.
func (n now) find(id string) (found entry, ahead int, isThere bool) {
	for _, each := range n.Entries {
		if each.ID == id {
			return each, ahead, true
		}
		if each.State == "running" || each.State == "waiting" || each.State == "interrupted" {
			ahead++
		}
	}
	return entry{}, 0, false
}

// progress is where the job is, in words.
func (e entry) progress(ahead int) string {
	switch {
	case e.State == "waiting" && ahead > 0:
		return fmt.Sprintf("waiting, %d ahead", ahead)
	case e.State == "running" && len(e.Items) > 1:
		made := 0
		for _, item := range e.Items {
			if item.Status == "done" {
				made++
			}
		}
		return fmt.Sprintf("running, %d of %d", made, len(e.Items))
	}
	return e.State
}

// follow waits for the job a tool started to end, saying where it is on stderr, then shows it. What
// keeps a job from ending without the person (a paused line, a run that waits for them) ends the
// wait, not the job, and so does ctrl+c.
func (t Terminal) follow(ctx context.Context, wb Workbench, tool agenttools.Tool, started agenttools.Answer, given flags) error {
	on := lineOf(tool)
	var answered map[string]any
	if err := json.Unmarshal(started.Result, &answered); err != nil {
		return err
	}
	id, _ := answered[on.id].(string)
	if id == "" {
		return fmt.Errorf("the workbench did not say which job it started, so it cannot be waited for")
	}
	if started.Text != nil {
		t.note(given, "%s", *started.Text)
	}
	ended, err := t.ended(ctx, wb, on, id, given)
	if err != nil {
		return err
	}
	if err := t.made(ctx, wb, on, id, given); err != nil {
		return err
	}
	if ended.State != "done" {
		return errors.New(strings.TrimSuffix(fmt.Sprintf("%s %s: %s", id, ended.State, ended.Error), ": "))
	}
	return nil
}

// ended looks at the job until it has ended, and answers it as it is then.
func (t Terminal) ended(ctx context.Context, wb Workbench, on *line, id string, given flags) (entry, error) {
	last, answeredAt := "", time.Now()
	for {
		var seen now
		err := wb.Read(ctx, on.route, &seen)
		var refused *api.Refusal
		switch {
		case ctx.Err() != nil:
			return entry{}, fmt.Errorf("stopped waiting; %s goes on, and smidjactl %s says where it is", id, commandOf(on.tool))
		case errors.As(err, &refused):
			return entry{}, err
		case err != nil && time.Since(answeredAt) > t.Patience:
			return entry{}, fmt.Errorf("stopped waiting for %s: %w", id, err)
		case err == nil:
			answeredAt = time.Now()
			job, ahead, isThere := seen.find(id)
			if !isThere {
				return entry{}, fmt.Errorf("%s is no longer on the %s", id, on.name)
			}
			if said := job.progress(ahead); said != last {
				t.note(given, "%s: %s", id, said)
				last = said
			}
			if isOver, err := job.over(seen, on, id); isOver || err != nil {
				return job, err
			}
		}
		select {
		case <-ctx.Done():
		case <-time.After(t.Every):
		}
	}
}

// over is whether the job has ended, or why it will not without the person.
func (e entry) over(seen now, on *line, id string) (bool, error) {
	switch e.State {
	case "done", "failed", "stopped":
		return true, nil
	case "parked":
		why := ""
		if e.Parked != nil {
			why = e.Parked.Why
		}
		return false, errors.New(strings.TrimSuffix(fmt.Sprintf("%s waits for you in recipes: %s", id, why), ": "))
	case "running":
		return false, nil // a paused line finishes what it is on
	}
	if !seen.Paused {
		return false, nil
	}
	why, isKnown := pausedFor[seen.Reason]
	if !isKnown {
		why = "it is paused"
	}
	return false, fmt.Errorf("%s waits on the %s: %s; resume it in jobs", id, on.name, why)
}

// made shows the ended job as its tool lists it: what it made, with the ids other commands take.
func (t Terminal) made(ctx context.Context, wb Workbench, on *line, id string, given flags) error {
	args, _ := json.Marshal(on.args(id))
	answer, err := wb.Call(ctx, on.tool, args)
	if err != nil {
		return err
	}
	var result map[string]json.RawMessage
	var jobs []json.RawMessage
	if err := errors.Join(json.Unmarshal(answer.Result, &result), json.Unmarshal(result[on.jobs], &jobs)); err != nil {
		return err
	}
	for _, job := range jobs {
		var row struct {
			ID string `json:"id"`
		}
		if json.Unmarshal(job, &row) != nil || row.ID != id {
			continue
		}
		answer.Result = job
		answer.Text = wordsOf(answer.Text, id)
		return t.show(answer, given)
	}
	return fmt.Errorf("%s ended, and is no longer on the %s", id, on.name)
}

// wordsOf is the job's own line of a list's words, nil when it has none.
func wordsOf(text *string, id string) *string {
	if text == nil {
		return nil
	}
	for _, said := range strings.Split(*text, "\n") {
		if strings.HasPrefix(said, id+":") {
			return &said
		}
	}
	return nil
}
