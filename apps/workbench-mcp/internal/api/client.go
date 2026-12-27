// Package api calls the workbench's agent tools (GET /agent/tools, POST /agent/tools/{name}).
// Every call that changes a board is one batch the workbench sends as the client named
// (X-Agent-Client: mcp-… for an agent, smidjactl for a terminal), so the page shows it as another
// writer's change, one undo each, and the log keeps a client's calls as one session.
//
// A call is not sent again when its answer is lost: a tool's call is not a batch the workbench
// could know it had seen (each makes new ids), so the agent reads the board instead.
package api

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"
	"time"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/agenttools"
)

// Refusal is the workbench saying no, in its one error shape.
type Refusal struct {
	Status  int
	Code    string
	Message string
	// Errors are the problems behind it (every bad argument of agent.bad_args), when it names any.
	Errors []Problem
}

// Problem is one entry of a refusal's errors: what is wrong, and with which field when one is.
type Problem struct {
	Field   string `json:"field"`
	Message string `json:"message"`
}

// Error is the refusal as a model reads it: the message and its code, then every problem behind
// it the message does not say already, so a call with three bad arguments is put right in one go.
func (r *Refusal) Error() string {
	said := fmt.Sprintf("%s (%s)", r.Message, r.Code)
	if r.Code == "" {
		said = fmt.Sprintf("the workbench answered %d: %s", r.Status, r.Message)
	}
	problems := make([]string, 0, len(r.Errors))
	for _, problem := range r.Errors {
		said := problem.Message
		if problem.Field != "" && !strings.HasPrefix(said, problem.Field+":") {
			said = problem.Field + ": " + said
		}
		if said != "" && !strings.Contains(r.Message, said) {
			problems = append(problems, said)
		}
	}
	if len(problems) == 0 {
		return said
	}
	return said + "; " + strings.Join(problems, "; ")
}

// Client calls one workbench, wherever base says it is at the moment of each call.
type Client struct {
	base   func(context.Context) (string, error)
	root   func(context.Context) (string, error)
	http   *http.Client
	client string
	wait   time.Duration
}

// filesTool starts the name of a tool on files and folders, which belongs to no game.
const filesTool = "files_"

// A command on files may run for ten minutes (the workbench stops it then), and a tool that works
// through a long set takes minutes too: a call given up early would go on there unseen, and an
// agent that called again would do it twice. The list answers at once.
const (
	callWait = 11 * time.Minute
	listWait = time.Minute
)

// Terminal is the name every smidjactl calls by: each command is a process of its own, and one
// name makes the commands of a while one session in the log. The workbench numbers a client's
// batches itself, so two of them at once are told apart.
const Terminal = "smidjactl"

// Agent is a new name for one agent's process, as one workbench-mcp calls by.
func Agent() string {
	id := make([]byte, 4)
	rand.Read(id)
	return "mcp-" + hex.EncodeToString(id)
}

// New is a client of the workbench named client (Agent, Terminal): base answers the address of the
// game it calls, root the workbench's own, where the tools on files are called with no game open.
func New(client string, base, root func(context.Context) (string, error)) *Client {
	return &Client{base: base, root: root, http: &http.Client{}, client: client, wait: callWait}
}

// Tools answers the tools the workbench offers, in the order a model sees them. The list is the
// workbench's own, the same for every game, so it is asked for with no game open too.
func (c *Client) Tools(ctx context.Context) ([]agenttools.Tool, error) {
	var listed struct {
		Tools []agenttools.Tool `json:"tools"`
	}
	return listed.Tools, c.call(ctx, c.root, listWait, http.MethodGet, "agent/tools", nil, &listed)
}

// Call runs one tool with args (a JSON object) and answers what it answered.
func (c *Client) Call(ctx context.Context, name string, args json.RawMessage) (agenttools.Answer, error) {
	var answer agenttools.Answer
	if strings.HasPrefix(name, filesTool) {
		return answer, c.call(ctx, c.root, c.wait, http.MethodPost, "files/"+url.PathEscape(name), args, &answer)
	}
	return answer, c.call(ctx, c.base, c.wait, http.MethodPost, "agent/tools/"+url.PathEscape(name), args, &answer)
}

// Read reads the game's route path (GET) into answer.
func (c *Client) Read(ctx context.Context, path string, answer any) error {
	return c.call(ctx, c.base, listWait, http.MethodGet, path, nil, answer)
}

// unnamedGame is the code a route that needs a game refuses with when none is named.
const unnamedGame = "game.unnamed"

// Open answers what the route path answers (GET), as it comes, and its content type. It is asked
// of the workbench itself first, and of the game when the route turns out to need one. The caller
// closes it.
func (c *Client) Open(ctx context.Context, path string) (io.ReadCloser, string, error) {
	body, kind, err := c.open(ctx, c.root, path)
	var refused *Refusal
	if errors.As(err, &refused) && refused.Code == unnamedGame {
		return c.open(ctx, c.base, path)
	}
	return body, kind, err
}

func (c *Client) open(ctx context.Context, at func(context.Context) (string, error), path string) (io.ReadCloser, string, error) {
	base, err := at(ctx)
	if err != nil {
		return nil, "", err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, base+path, nil)
	if err != nil {
		return nil, "", err
	}
	req.Header.Set("X-Agent-Client", c.client)
	res, err := c.http.Do(req)
	if err != nil {
		return nil, "", err
	}
	if res.StatusCode >= 400 {
		defer res.Body.Close()
		data, _ := io.ReadAll(res.Body)
		return nil, "", refusal(res.StatusCode, data)
	}
	return res.Body, res.Header.Get("Content-Type"), nil
}

// call sends body (JSON, when not nil) to path under the address at answers, and reads the JSON
// answer into answer, waiting for it as long as wait.
func (c *Client) call(ctx context.Context, at func(context.Context) (string, error), wait time.Duration, method, path string, body json.RawMessage, answer any) error {
	ctx, cancel := context.WithTimeout(ctx, wait)
	defer cancel()
	base, err := at(ctx)
	if err != nil {
		return err
	}
	var sent io.Reader
	if body != nil {
		sent = bytes.NewReader(body)
	}
	req, err := http.NewRequestWithContext(ctx, method, base+path, sent)
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("X-Agent-Client", c.client)
	res, err := c.http.Do(req)
	if err != nil {
		return late(err, wait)
	}
	defer res.Body.Close()
	data, err := io.ReadAll(res.Body)
	if err != nil {
		return late(err, wait)
	}
	if res.StatusCode >= 400 {
		return refusal(res.StatusCode, data)
	}
	return json.Unmarshal(data, answer)
}

// late says of an answer that did not come in time that the work may go on; any other error is
// as it was.
func late(err error, wait time.Duration) error {
	if !errors.Is(err, context.DeadlineExceeded) {
		return err
	}
	return fmt.Errorf("the workbench did not answer within %s and may still be working: look at what was made before calling again (%w)", wait, err)
}

func refusal(status int, data []byte) error {
	var shaped struct {
		Code    string    `json:"code"`
		Message string    `json:"message"`
		Errors  []Problem `json:"errors"`
	}
	if json.Unmarshal(data, &shaped) == nil && shaped.Message != "" {
		return &Refusal{Status: status, Code: shaped.Code, Message: shaped.Message, Errors: shaped.Errors}
	}
	return &Refusal{Status: status, Message: http.StatusText(status)}
}
