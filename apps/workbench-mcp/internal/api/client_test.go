package api

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
)

func at(server *httptest.Server) func(context.Context) (string, error) {
	return func(context.Context) (string, error) { return server.URL + "/", nil }
}

func TestARefusalIsTheWorkbenchsMessageAndCode(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusNotFound)
		w.Write([]byte(`{"code": "board.missing", "message": "there is no board 9", "params": {}, "errors": []}`))
	}))
	defer server.Close()
	_, err := New(at(server)).Board(context.Background(), "9")
	var refused *Refusal
	if !errors.As(err, &refused) || refused.Code != "board.missing" || err.Error() != "there is no board 9 (board.missing)" {
		t.Fatalf("%#v", err)
	}
}

func TestABatchIsSentWithThisWritersIdAndARisingSeq(t *testing.T) {
	var sent []contract.BoardChangeBody
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPatch || r.URL.Path != "/board/boards/2.json" {
			t.Errorf("%s %s", r.Method, r.URL.Path)
		}
		var body contract.BoardChangeBody
		json.NewDecoder(r.Body).Decode(&body)
		sent = append(sent, body)
		w.Write([]byte(`{"items": [], "edges": [], "rev": 5, "ignored": 0, "repeated": false}`))
	}))
	defer server.Close()
	client := New(at(server))
	op := contract.BoardOp{Op: contract.BoardOpOpDrop}
	for range 2 {
		done, err := client.Change(context.Background(), "2", []contract.BoardOp{op})
		if err != nil || *done.Rev != 5 {
			t.Fatal(err)
		}
	}
	if len(sent) != 2 || sent[0].V != 1 || !strings.HasPrefix(sent[0].Client, "mcp-") || sent[1].Client != sent[0].Client {
		t.Fatalf("%+v", sent)
	}
	if sent[1].Seq != sent[0].Seq+1 {
		t.Fatalf("seq %d then %d", sent[0].Seq, sent[1].Seq)
	}
}

func TestALostAnswerIsSentAgainUnchanged(t *testing.T) {
	var seqs []int
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var body contract.BoardChangeBody
		json.NewDecoder(r.Body).Decode(&body)
		seqs = append(seqs, body.Seq)
		if len(seqs) == 1 {
			// The connection drops before an answer: the batch may or may not have landed.
			conn, _, _ := w.(http.Hijacker).Hijack()
			conn.Close()
			return
		}
		w.Write([]byte(`{"items": [], "edges": [], "rev": 6, "ignored": 0, "repeated": true}`))
	}))
	defer server.Close()
	done, err := New(at(server)).Change(context.Background(), "1", []contract.BoardOp{{Op: contract.BoardOpOpDrop}})
	if err != nil || !done.Repeated {
		t.Fatalf("%+v, %v", done, err)
	}
	if len(seqs) != 2 || seqs[0] != seqs[1] {
		t.Fatalf("seqs %v", seqs)
	}
}

func TestNoWorkbenchIsSaidPlainly(t *testing.T) {
	gone := errors.New("the workbench is not running")
	_, err := New(func(context.Context) (string, error) { return "", gone }).Boards(context.Background())
	if !errors.Is(err, gone) {
		t.Fatal(err)
	}
}
