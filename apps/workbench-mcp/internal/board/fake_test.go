package board

import (
	"context"
	"encoding/json"
	"fmt"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
)

// fakeWorkbench keeps boards in memory and applies operations as workbench-sync does: put adds or
// replaces, set merges fields (a set on what is gone is ignored), drop takes an item and its
// relations away. It keeps every batch it was sent.
type fakeWorkbench struct {
	active  string
	names   map[string]string
	boards  map[string]*contract.Board
	batches [][]contract.BoardOp
	// The picture bodies asked for, the picture file answered, and whether a put is left out
	// (as the workbench's clean leaves out ink past the board's limit).
	asked    []contract.BoardPictureBody
	file     []byte
	leaveOut bool
}

func (f *fakeWorkbench) Picture(_ context.Context, body contract.BoardPictureBody) (contract.BoardPicture, error) {
	f.asked = append(f.asked, body)
	return contract.BoardPicture{W: 800, H: 400, Name: "lantern.png", File: "b1.png",
		Source: contract.BoardSource{Kind: contract.BoardSourceKindBoard, Ref: "b1.png"}}, nil
}

func (f *fakeWorkbench) PictureFile(_ context.Context, source contract.BoardSource) ([]byte, string, error) {
	if source.Ref != "b1.png" {
		return nil, "", fmt.Errorf("no picture %s (board.picture_missing)", source.Ref)
	}
	return f.file, "image/png", nil
}

func newFake(items ...contract.BoardItem) *fakeWorkbench {
	rev := 3
	return &fakeWorkbench{
		active: "1",
		names:  map[string]string{"1": "ideas"},
		boards: map[string]*contract.Board{"1": {Items: items, Edges: []contract.BoardEdge{}, Rev: &rev}},
	}
}

func (f *fakeWorkbench) Boards(context.Context) (contract.BoardList, error) {
	list := contract.BoardList{Active: f.active}
	for id, name := range f.names {
		list.Boards = append(list.Boards, contract.BoardRow{Id: id, Name: name, Things: len(f.boards[id].Items)})
	}
	return list, nil
}

func (f *fakeWorkbench) NewBoard(_ context.Context, name string) (contract.BoardList, error) {
	id := fmt.Sprint(len(f.boards) + 1)
	rev := 0
	f.boards[id] = &contract.Board{Rev: &rev}
	f.names[id], f.active = name, id
	return f.Boards(context.Background())
}

func (f *fakeWorkbench) Board(_ context.Context, id string) (contract.Board, error) {
	board, ok := f.boards[id]
	if !ok {
		return contract.Board{}, fmt.Errorf("no board %s (board.missing)", id)
	}
	return copied(*board), nil
}

func (f *fakeWorkbench) Change(_ context.Context, id string, ops []contract.BoardOp) (contract.BoardChanged, error) {
	f.batches = append(f.batches, ops)
	board := f.boards[id]
	ignored := 0
	for _, op := range ops {
		if f.leaveOut && op.Op == contract.BoardOpOpPut {
			continue
		}
		if !apply(board, op) {
			ignored++
		}
	}
	*board.Rev++
	return contract.BoardChanged{Items: board.Items, Edges: board.Edges, Rev: board.Rev, Ignored: ignored}, nil
}

func copied(board contract.Board) contract.Board {
	data, _ := json.Marshal(board)
	var out contract.Board
	json.Unmarshal(data, &out)
	return out
}

// apply is one operation on board; false when it named something gone.
func apply(board *contract.Board, op contract.BoardOp) bool {
	edges := op.Coll != nil && *op.Coll == contract.BoardOpCollEdges
	switch op.Op {
	case contract.BoardOpOpPut:
		data, _ := json.Marshal(op.Entity)
		if edges {
			var edge contract.BoardEdge
			json.Unmarshal(data, &edge)
			board.Edges = append(board.Edges, edge)
		} else {
			var item contract.BoardItem
			json.Unmarshal(data, &item)
			board.Items = append(board.Items, item)
		}
	case contract.BoardOpOpSet:
		for i, item := range board.Items {
			if item.Id != *op.Id {
				continue
			}
			fields := map[string]any{}
			data, _ := json.Marshal(item)
			json.Unmarshal(data, &fields)
			for k, v := range op.Fields {
				fields[k] = v
			}
			for _, k := range op.Unset {
				delete(fields, k)
			}
			data, _ = json.Marshal(fields)
			var next contract.BoardItem
			json.Unmarshal(data, &next)
			board.Items[i] = next
			return true
		}
		return false
	case contract.BoardOpOpDrop:
		if edges {
			board.Edges = keepEdges(board.Edges, func(e contract.BoardEdge) bool { return e.Id != *op.Id })
			return true
		}
		var left []contract.BoardItem
		for _, item := range board.Items {
			if item.Id != *op.Id {
				left = append(left, item)
			}
		}
		board.Items = left
		board.Edges = keepEdges(board.Edges, func(e contract.BoardEdge) bool { return e.From != *op.Id && e.To != *op.Id })
	}
	return true
}

func keepEdges(edges []contract.BoardEdge, keep func(contract.BoardEdge) bool) []contract.BoardEdge {
	out := []contract.BoardEdge{}
	for _, e := range edges {
		if keep(e) {
			out = append(out, e)
		}
	}
	return out
}
