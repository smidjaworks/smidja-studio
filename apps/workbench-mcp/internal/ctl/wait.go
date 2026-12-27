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
	// renders is whether its jobs put work of their own on the render line, and wait for it there.
	renders bool
}

var lines = []line{
	{name: "render line", id: "job_id", route: "renders", tool: "list_renders", jobs: "jobs",
		args: func(id string) any { return map[string]any{"job_id": id} }},
	{name: "recipes line", id: "run_id", route: "recipe-runs", tool: "list_runs", jobs: "runs", renders: true,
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
	// Result is how an ended render went: it is "done" once every picture was tried.
	Result struct {
		Made   []string `json:"run_image_ids"`
		Failed int      `json:"failed"`
		Why    string   `json:"why"`
	} `json:"result"`
}

// went is nil for a job that ended with all it was asked for, else what went wrong with it.
func (e entry) went(id string) error {
	if e.State != "done" {
		return errors.New(strings.TrimSuffix(fmt.Sprintf("%s %s: %s", id, e.State, e.Error), ": "))
	}
	if failed := e.Result.Failed; failed > 0 {
		said := fmt.Sprintf("%s: %d of %d failed: %s", id, failed, failed+len(e.Result.Made), e.Result.Why)
		return errors.New(strings.TrimSuffix(said, ": "))
	}
	return nil
}

// pausedFor is why a line is paused, in words.
var pausedFor = map[string]string{
	"comfy":     "it is paused since ComfyUI stopped answering",
	"restarted": "it is paused since the app started again with work left",
}

// holding is whether a running job makes nothing now and has more to make: on a paused line it is
// held between two pictures. A job with no pictures of its own does not say.
func (e entry) holding() (isHeld, isSaid bool) {
	left := 0
	for _, item := range e.Items {
		switch item.Status {
		case "running":
			return false, true
		case "queued":
			left++
		}
	}
	return left > 0, len(e.Items) > 0
}

type now struct {
	Paused  bool    `json:"paused"`
	Reason  string  `json:"reason"`
	Entries []entry `json:"entries"`
}

// why is why the line is paused, in words.
func (n now) why() string {
	if why, isKnown := pausedFor[n.Reason]; isKnown {
		return why
	}
	return "it is paused"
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
	return ended.went(id)
}

// ended looks at the job until it has ended, and answers it as it is then.
func (t Terminal) ended(ctx context.Context, wb Workbench, on *line, id string, given flags) (entry, error) {
	last, answeredAt := "", time.Now()
	var was seenAs
	hold := pause{patience: t.Patience, say: func(said string) { t.note(given, "%s: %s", id, said) }}
	for {
		var seen now
		err := wb.Read(ctx, on.route, &seen)
		var refused *api.Refusal
		switch {
		case ctx.Err() != nil:
			return entry{}, fmt.Errorf("stopped waiting; %s goes on, and smidjactl %s says where it is", id, commandOf(on.tool))
		case errors.As(err, &refused) && refused.Status < 500:
			return entry{}, err
		case err != nil && time.Since(answeredAt) > t.Patience:
			return entry{}, fmt.Errorf("stopped waiting for %s: %w", id, err)
		case err == nil:
			answeredAt = time.Now()
			job, ahead, isThere := seen.find(id)
			if !isThere {
				return entry{}, was.taken(id, on)
			}
			was.look(job)
			if said := job.progress(ahead); said != last {
				t.note(given, "%s: %s", id, said)
				last = said
			}
			if isOver, err := job.over(seen, on, id); isOver || err != nil {
				return job, err
			}
			if err := hold.over(job, seen, on, id); err != nil {
				return job, err
			}
			if on.renders {
				if err := t.rendersHeld(ctx, wb, id); err != nil {
					return job, err
				}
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
		return false, nil // what a paused line does to it, pause says
	}
	if !seen.Paused {
		return false, nil
	}
	return false, held(id, on.name, seen.why())
}

func held(id, line, why string) error {
	return fmt.Errorf("%s waits on the %s: %s; resume it in jobs", id, line, why)
}

// pause follows what a paused line does to the job running on it: the job finishes the picture it
// is on, says nothing, and stays "running" until the person resumes the line.
type pause struct {
	patience time.Duration
	say      func(string)
	since    time.Time // when it was first seen paused, zero while it is not
	looks    int       // how often it was then seen holding
}

// over is why the job will not go on without the person, once that is sure: seen twice between two
// pictures (a picture may just be beginning), or, when it does not say what it is on, paused for
// as long as the workbench may be silent.
func (p *pause) over(job entry, seen now, on *line, id string) error {
	if !seen.Paused {
		p.since, p.looks = time.Time{}, 0
		return nil
	}
	if p.since.IsZero() {
		p.since = time.Now()
		p.say("the " + on.name + " is paused; what is being made is finished first")
	}
	isHeld, isSaid := job.holding()
	if isHeld {
		p.looks++
	} else {
		p.looks = 0
	}
	if p.looks > 1 || !isSaid && time.Since(p.since) > p.patience {
		return held(id, on.name, seen.why())
	}
	return nil
}

// rendersHeld is why a recipe's run will not go on: what it renders (a job named after the run)
// waits on a render line that is paused.
func (t Terminal) rendersHeld(ctx context.Context, wb Workbench, id string) error {
	var seen now
	if err := wb.Read(ctx, "renders", &seen); err != nil || !seen.Paused {
		return nil // the run's own line is asked for again, and says what is wrong
	}
	for _, each := range seen.Entries {
		isHeld, _ := each.holding()
		isWaiting := each.State == "waiting" || each.State == "interrupted" || each.State == "running" && isHeld
		if strings.HasPrefix(each.ID, id+"-") && isWaiting {
			return held(id, "render line", seen.why())
		}
	}
	return nil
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
	return gone(id, on)
}

// seenAs is how a job was last seen on its line: one gone while it waited was taken off by the
// person, which the line keeps nothing of.
type seenAs struct {
	state string
	// hasBegun is whether it had a turn, and so may have made something. One a restart cut off had.
	hasBegun bool
}

func (s *seenAs) look(job entry) {
	s.state = job.State
	s.hasBegun = s.hasBegun || job.State == "running" || job.State == "interrupted"
}

// taken is why a job is on the line no more.
func (s seenAs) taken(id string, on *line) error {
	switch {
	case s.state != "waiting" && s.state != "interrupted":
		return gone(id, on)
	case s.hasBegun:
		return fmt.Errorf("%s was taken off the %s before it was finished; look for what it had made with smidjactl list-pictures", id, on.name)
	}
	return fmt.Errorf("%s was taken off the %s before it began, so it made nothing", id, on.name)
}

// gone is a job the line lists no more: it keeps the last ones that ended, and drops the rest.
func gone(id string, on *line) error {
	return fmt.Errorf("%s ended, but so many have since that the %s no longer lists how it went; look for what it made with smidjactl list-pictures", id, on.name)
}

// wordsOf is what a list's words say of the job: its own line and the ones set in under it (a
// run's steps, with what each made), nil when it has none.
func wordsOf(text *string, id string) *string {
	if text == nil {
		return nil
	}
	lines := strings.Split(*text, "\n")
	for at, first := range lines {
		if !strings.HasPrefix(first, id+":") {
			continue
		}
		end := at + 1
		for end < len(lines) && strings.HasPrefix(lines[end], "  ") {
			end++
		}
		said := strings.Join(lines[at:end], "\n")
		return &said
	}
	return nil
}
