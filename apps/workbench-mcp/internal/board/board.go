// Package board does each tool's work on a board: it reads the board as the workbench keeps
// it, works out what changes (where a new thing goes, which group things are in), and sends
// that as one batch of operations, so one tool call is one change, and one undo, on the page.
// It holds no copy of a board between calls, so it is never behind.
//
// What a valid board is stays the workbench's: it cleans every change (board.clean) and says
// why it refuses one; this package only says no to what it can see is wrong (an id not on the
// board, a note that is not a note) with words a model can act on.
package board

import (
	"context"
	"crypto/rand"
	"encoding/json"
	"fmt"
	"math/big"
	"sort"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/place"
)

// The size of what is added, as the page makes it (board_keys.ts knobs, kinds.tsx).
const (
	noteW, noteH = 220, 140
	pageW, pageH = 520, 420
	swatchH      = 46
	emptyGroupW  = 400
	emptyGroupH  = 260
	idAlphabet   = "abcdefghijklmnopqrstuvwxyz0123456789"
	idLength     = 8
)

// Workbench is what the service needs of the workbench's API (api.Client).
type Workbench interface {
	Boards(ctx context.Context) (contract.BoardList, error)
	NewBoard(ctx context.Context, name string) (contract.BoardList, error)
	Board(ctx context.Context, id string) (contract.Board, error)
	Change(ctx context.Context, id string, ops []contract.BoardOp) (contract.BoardChanged, error)
	Picture(ctx context.Context, body contract.BoardPictureBody) (contract.BoardPicture, error)
	PictureFile(ctx context.Context, source contract.BoardSource) ([]byte, string, error)
}

// Service answers the tools over one workbench.
type Service struct{ wb Workbench }

// New is a service over wb.
func New(wb Workbench) *Service { return &Service{wb: wb} }

// opened is a board as read for a change: its id, its things and relations.
type opened struct {
	id    string
	board contract.Board
}

func (o opened) item(id string) (contract.BoardItem, bool) {
	for _, item := range o.board.Items {
		if item.Id == id {
			return item, true
		}
	}
	return contract.BoardItem{}, false
}

// thing is the item id, or an error naming what to do.
func (o opened) thing(id string) (contract.BoardItem, error) {
	if item, ok := o.item(id); ok {
		return item, nil
	}
	return contract.BoardItem{}, fmt.Errorf("there is no thing %q on board %s; read_board names them", id, o.id)
}

func (o opened) groupNamed(id string) (contract.BoardItem, error) {
	item, err := o.thing(id)
	if err == nil && item.Kind != contract.BoardItemKindGroup {
		err = fmt.Errorf("%q is a %s, not a group", id, item.Kind)
	}
	return item, err
}

// boardID is the board asked for, else the one the workbench shows.
func (s *Service) boardID(ctx context.Context, asked *string) (string, error) {
	if asked != nil && *asked != "" {
		return *asked, nil
	}
	list, err := s.wb.Boards(ctx)
	return list.Active, err
}

func (s *Service) open(ctx context.Context, asked *string) (opened, error) {
	id, err := s.boardID(ctx, asked)
	if err != nil {
		return opened{}, err
	}
	board, err := s.wb.Board(ctx, id)
	return opened{id: id, board: board}, err
}

// send sends ops to the board, with the `group` fields the frames now call for. Each thing is
// judged against its group as the workbench has it (what was read, or what its put carries), not
// as this call has placed it, so a move into a group sends the field too.
func (s *Service) send(ctx context.Context, o opened, after []contract.BoardItem, ops []contract.BoardOp) (contract.BoardChanged, error) {
	kept := make([]contract.BoardItem, len(after))
	for i, item := range after {
		if was, ok := o.item(item.Id); ok {
			item.Group = was.Group
		}
		kept[i] = item
	}
	changed := place.Regroup(kept)
	ids := make([]string, 0, len(changed))
	for id := range changed {
		ids = append(ids, id)
	}
	sort.Strings(ids)
	for _, id := range ids {
		if changed[id] == "" {
			ops = append(ops, setOp(id, nil, "group"))
		} else {
			ops = append(ops, setOp(id, map[string]any{"group": changed[id]}))
		}
	}
	return s.wb.Change(ctx, o.id, ops)
}

func rev(kept contract.BoardChanged) int {
	if kept.Rev == nil {
		return 0
	}
	return *kept.Rev
}

// newID is an id no item or relation on the board has, as the page makes them.
func newID(o opened) string {
	taken := map[string]bool{}
	for _, item := range o.board.Items {
		taken[item.Id] = true
	}
	for _, edge := range o.board.Edges {
		taken[edge.Id] = true
	}
	for {
		id := make([]byte, idLength)
		for i := range id {
			n, _ := rand.Int(rand.Reader, big.NewInt(int64(len(idAlphabet))))
			id[i] = idAlphabet[n.Int64()]
		}
		if !taken[string(id)] {
			return string(id)
		}
	}
}

// ---- operations ----

func entity(v any) contract.BoardOpEntity {
	data, _ := json.Marshal(v)
	var fields map[string]any
	json.Unmarshal(data, &fields)
	return fields
}

func putOp(coll contract.BoardOpColl, id string, v any) contract.BoardOp {
	return contract.BoardOp{Op: contract.BoardOpOpPut, Coll: &coll, Id: &id, Entity: entity(v)}
}

func setOp(id string, fields map[string]any, unset ...string) contract.BoardOp {
	coll := contract.BoardOpCollItems
	return contract.BoardOp{Op: contract.BoardOpOpSet, Coll: &coll, Id: &id, Fields: fields, Unset: unset}
}

func dropOp(coll contract.BoardOpColl, id string) contract.BoardOp {
	return contract.BoardOp{Op: contract.BoardOpOpDrop, Coll: &coll, Id: &id}
}

func frameFields(r place.Rect) map[string]any {
	return map[string]any{"x": r.X, "y": r.Y, "w": r.W, "h": r.H}
}

func withFrame(item contract.BoardItem, r place.Rect) contract.BoardItem {
	item.X, item.Y, item.W, item.H = r.X, r.Y, r.W, r.H
	return item
}

// replaced is items with each one of next put in place of the one of its id, or added.
func replaced(items []contract.BoardItem, next ...contract.BoardItem) []contract.BoardItem {
	out := append([]contract.BoardItem(nil), items...)
	for _, item := range next {
		found := false
		for i := range out {
			if out[i].Id == item.Id {
				out[i], found = item, true
			}
		}
		if !found {
			out = append(out, item)
		}
	}
	return out
}
