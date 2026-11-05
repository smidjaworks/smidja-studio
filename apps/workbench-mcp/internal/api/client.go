// Package api calls the slice of asset-workbench's HTTP API that workbench-mcp uses (the slice
// is schemas/workbench-mcp's; its types are the contract's). A board is changed as one more
// writer would (docs/spec/sync.md): one batch of operations per call, with this process's client
// id and a rising seq, so a batch sent again after a lost answer is not applied twice.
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
	"sync/atomic"
	"time"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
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
	seq    atomic.Int64
}

// New is a client of the workbench base answers.
func New(base func(context.Context) (string, error)) *Client {
	id := make([]byte, 4)
	rand.Read(id)
	return &Client{base: base, http: &http.Client{Timeout: 30 * time.Second}, client: "mcp-" + hex.EncodeToString(id)}
}

// Boards answers the open game's boards.
func (c *Client) Boards(ctx context.Context) (contract.BoardList, error) {
	var list contract.BoardList
	return list, c.call(ctx, http.MethodGet, "board/boards", nil, &list)
}

// NewBoard makes a board, the active one, and answers the list.
func (c *Client) NewBoard(ctx context.Context, name string) (contract.BoardList, error) {
	var list contract.BoardList
	return list, c.call(ctx, http.MethodPost, "board/boards", contract.NewBoardBody{Name: name}, &list)
}

// Board answers one board as kept, with its rev.
func (c *Client) Board(ctx context.Context, id string) (contract.Board, error) {
	var board contract.Board
	return board, c.call(ctx, http.MethodGet, "board/boards/"+url.PathEscape(id)+".json", nil, &board)
}

// Picture chooses a picture for the board (an upload, a render or a library entry): the
// workbench keeps it in the board's folder or points at the library, and answers its source and
// its own size. It places nothing.
func (c *Client) Picture(ctx context.Context, body contract.BoardPictureBody) (contract.BoardPicture, error) {
	var picture contract.BoardPicture
	return picture, c.call(ctx, http.MethodPost, "board/picture", body, &picture)
}

// PictureFile answers a picture's bytes and their media type, wherever its source says it is.
func (c *Client) PictureFile(ctx context.Context, source contract.BoardSource) ([]byte, string, error) {
	path := "board/picture/" + url.PathEscape(source.Ref)
	if source.Kind == contract.BoardSourceKindLibrary {
		path = "library/image/" + url.PathEscape(source.Ref)
	}
	var data []byte
	mime, err := c.fetch(ctx, http.MethodGet, path, nil, &data)
	return data, mime, err
}

// Change sends ops to a board as one batch and answers the board as kept. A batch whose answer
// was lost (the connection failed) is sent once more, unchanged.
func (c *Client) Change(ctx context.Context, id string, ops []contract.BoardOp) (contract.BoardChanged, error) {
	body := contract.BoardChangeBody{V: 1, Client: c.client, Seq: int(c.seq.Add(1)), Ops: ops}
	path := "board/boards/" + url.PathEscape(id) + ".json"
	var done contract.BoardChanged
	err := c.call(ctx, http.MethodPatch, path, body, &done)
	if lostAnswer(ctx, err) {
		err = c.call(ctx, http.MethodPatch, path, body, &done)
	}
	return done, err
}

func (c *Client) call(ctx context.Context, method, path string, body, answer any) error {
	_, err := c.fetch(ctx, method, path, body, answer)
	return err
}

// fetch sends body (as JSON, when not nil) and reads the answer into answer: JSON, or the bytes
// themselves when answer is a *[]byte. It answers the answer's media type.
func (c *Client) fetch(ctx context.Context, method, path string, body, answer any) (string, error) {
	base, err := c.base(ctx)
	if err != nil {
		return "", err
	}
	var sent io.Reader
	if body != nil {
		data, err := json.Marshal(body)
		if err != nil {
			return "", err
		}
		sent = bytes.NewReader(data)
	}
	req, err := http.NewRequestWithContext(ctx, method, base+path, sent)
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := c.http.Do(req)
	if err != nil {
		return "", err
	}
	defer res.Body.Close()
	data, err := io.ReadAll(res.Body)
	if err != nil {
		return "", err
	}
	if res.StatusCode >= 400 {
		return "", refusal(res.StatusCode, data)
	}
	mime := res.Header.Get("Content-Type")
	if raw, ok := answer.(*[]byte); ok {
		*raw = data
		return mime, nil
	}
	return mime, json.Unmarshal(data, answer)
}

// lostAnswer is whether err is a request that got no answer (the connection failed or dropped),
// which may or may not have landed: not a refusal, nor a call given up on.
func lostAnswer(ctx context.Context, err error) bool {
	var refused *Refusal
	var transport *url.Error
	return err != nil && ctx.Err() == nil && !errors.As(err, &refused) && errors.As(err, &transport)
}

func refusal(status int, data []byte) error {
	var shaped contract.Error
	if json.Unmarshal(data, &shaped) == nil && shaped.Message != "" {
		return &Refusal{Status: status, Code: string(shaped.Code), Message: shaped.Message}
	}
	return &Refusal{Status: status, Message: http.StatusText(status)}
}
