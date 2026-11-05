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
	"time"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/relay"
)

// Refusal is the workbench saying no, in its one error shape.
type Refusal struct {
	Status  int
	Code    string
	Message string
}

func (r *Refusal) Error() string {
	if r.Code == "" {
		return fmt.Sprintf("the workbench answered %d: %s", r.Status, r.Message)
	}
	return fmt.Sprintf("%s (%s)", r.Message, r.Code)
}

// Client calls one workbench, wherever base says it is at the moment of each call.
type Client struct {
	base   func(context.Context) (string, error)
	http   *http.Client
	client string
}

// New is a client of the workbench base answers.
func New(base func(context.Context) (string, error)) *Client {
	id := make([]byte, 4)
	rand.Read(id)
	return &Client{base: base, http: &http.Client{Timeout: 60 * time.Second}, client: "mcp-" + hex.EncodeToString(id)}
}

// Tools answers the tools the workbench offers, in the order a model sees them.
func (c *Client) Tools(ctx context.Context) ([]relay.Tool, error) {
	var listed struct {
		Tools []relay.Tool `json:"tools"`
	}
	return listed.Tools, c.call(ctx, http.MethodGet, "agent/tools", nil, &listed)
}

// Call runs one tool with args (a JSON object) and answers what it answered.
func (c *Client) Call(ctx context.Context, name string, args json.RawMessage) (relay.Answer, error) {
	var answer relay.Answer
	return answer, c.call(ctx, http.MethodPost, "agent/tools/"+url.PathEscape(name), args, &answer)
}

// call sends body (JSON, when not nil) and reads the JSON answer into answer.
func (c *Client) call(ctx context.Context, method, path string, body json.RawMessage, answer any) error {
	base, err := c.base(ctx)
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
		Code    string `json:"code"`
		Message string `json:"message"`
	}
	if json.Unmarshal(data, &shaped) == nil && shaped.Message != "" {
		return &Refusal{Status: status, Code: shaped.Code, Message: shaped.Message}
	}
	return &Refusal{Status: status, Message: http.StatusText(status)}
}
