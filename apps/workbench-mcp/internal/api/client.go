// Package api calls the workbench's agent tools (GET /agent/tools, POST /agent/tools/{name}).
// Every call that changes a board is one batch the workbench sends as this process's client
// (X-Agent-Client: mcp-…), so the page shows it as another writer's change, one undo each.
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
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"
	"time"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/relay"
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
// it, so a call with three bad arguments is put right in one go.
func (r *Refusal) Error() string {
	said := fmt.Sprintf("%s (%s)", r.Message, r.Code)
	if r.Code == "" {
		said = fmt.Sprintf("the workbench answered %d: %s", r.Status, r.Message)
	}
	problems := make([]string, 0, len(r.Errors))
	for _, problem := range r.Errors {
		if problem.Field != "" {
			problems = append(problems, problem.Field+": "+problem.Message)
		} else if problem.Message != "" {
			problems = append(problems, problem.Message)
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
}

// filesTool starts the name of a tool on files and folders, which belongs to no game.
const filesTool = "files_"

// A command on files may run for ten minutes (the workbench stops it then); anything else answers
// within a minute.
const (
	filesWait = 11 * time.Minute
	callWait  = time.Minute
)

// New is a client of the workbench: base answers the address of the game it calls, root the
// workbench's own, where the tools on files are called with no game open.
func New(base, root func(context.Context) (string, error)) *Client {
	id := make([]byte, 4)
	rand.Read(id)
	return &Client{base: base, root: root, http: &http.Client{}, client: "mcp-" + hex.EncodeToString(id)}
}

// Tools answers the tools the workbench offers, in the order a model sees them.
func (c *Client) Tools(ctx context.Context) ([]relay.Tool, error) {
	var listed struct {
		Tools []relay.Tool `json:"tools"`
	}
	return listed.Tools, c.call(ctx, c.base, callWait, http.MethodGet, "agent/tools", nil, &listed)
}

// Call runs one tool with args (a JSON object) and answers what it answered.
func (c *Client) Call(ctx context.Context, name string, args json.RawMessage) (relay.Answer, error) {
	var answer relay.Answer
	if strings.HasPrefix(name, filesTool) {
		return answer, c.call(ctx, c.root, filesWait, http.MethodPost, "files/"+url.PathEscape(name), args, &answer)
	}
	return answer, c.call(ctx, c.base, callWait, http.MethodPost, "agent/tools/"+url.PathEscape(name), args, &answer)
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
		return err
	}
	defer res.Body.Close()
	data, err := io.ReadAll(res.Body)
	if err != nil {
		return err
	}
	if res.StatusCode >= 400 {
		return refusal(res.StatusCode, data)
	}
	return json.Unmarshal(data, answer)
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
