package board

import (
	"context"
	"fmt"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/place"
)

// ListBoards answers the open game's boards.
func (s *Service) ListBoards(ctx context.Context, _ contract.ListBoardsInput) (contract.BoardsAnswer, error) {
	list, err := s.wb.Boards(ctx)
	return contract.BoardsAnswer{Active: list.Active, Boards: list.Boards}, err
}

// ReadBoard answers a board as text.
func (s *Service) ReadBoard(ctx context.Context, in contract.ReadBoardInput) (contract.BoardText, error) {
	list, err := s.wb.Boards(ctx)
	if err != nil {
		return contract.BoardText{}, err
	}
	id := list.Active
	if in.Board != nil && *in.Board != "" {
		id = *in.Board
	}
	board, err := s.wb.Board(ctx, id)
	if err != nil {
		return contract.BoardText{}, err
	}
	name := ""
	for _, row := range list.Boards {
		if row.Id == id {
			name = row.Name
		}
	}
	kept := 0
	if board.Rev != nil {
		kept = *board.Rev
	}
	return contract.BoardText{Board: id, Rev: kept, Text: Text(id, name, id == list.Active, board)}, nil
}

// NewBoard makes a board and shows it.
func (s *Service) NewBoard(ctx context.Context, in contract.NewBoardInput) (contract.NewBoardAnswer, error) {
	list, err := s.wb.NewBoard(ctx, in.Name)
	if err != nil {
		return contract.NewBoardAnswer{}, err
	}
	answer := contract.NewBoardAnswer{Board: list.Active}
	for _, row := range list.Boards {
		if row.Id == list.Active {
			answer.Name = row.Name
		}
	}
	return answer, nil
}

// spot is where a w×h thing goes: inside group, beside near, or below everything; with the
// group's frame grown to hold it when it joins one.
func spot(o opened, group, near *string, w, h float64) (place.Rect, *contract.BoardItem, error) {
	if group != nil && *group != "" {
		g, err := o.groupNamed(*group)
		if err != nil {
			return place.Rect{}, nil, err
		}
		at, grown := place.Into(o.board.Items, g, w, h)
		g = withFrame(g, grown)
		return at, &g, nil
	}
	if near != nil && *near != "" {
		by, err := o.thing(*near)
		if err != nil {
			return place.Rect{}, nil, err
		}
		at := place.Beside(o.board.Items, by, w, h)
		if by.Group == nil {
			return at, nil, nil
		}
		g, _ := o.item(*by.Group)
		g = withFrame(g, place.Bounds([]place.Rect{place.Of(g), {X: at.X, Y: at.Y, W: at.W + 24, H: at.H + 24}}))
		return at, &g, nil
	}
	return place.Below(o.board.Items, w, h), nil, nil
}

// add puts item where spot says and answers its id.
func (s *Service) add(ctx context.Context, o opened, item contract.BoardItem, group, near *string) (contract.Added, error) {
	at, grown, err := spot(o, group, near, item.W, item.H)
	if err != nil {
		return contract.Added{}, err
	}
	item = withFrame(item, at)
	ops := []contract.BoardOp{}
	after := o.board.Items
	if grown != nil {
		ops = append(ops, setOp(grown.Id, frameFields(place.Of(*grown))))
		after = replaced(after, *grown)
		item.Group = &grown.Id
	}
	ops = append(ops, putOp(contract.BoardOpCollItems, item.Id, item))
	kept, err := s.send(ctx, o, replaced(after, item), ops)
	if err != nil {
		return contract.Added{}, err
	}
	// The workbench cleans what it is sent: a drawing past the board's ink, say, is left out.
	for _, there := range kept.Items {
		if there.Id == item.Id {
			return contract.Added{Board: o.id, Id: item.Id, Rev: rev(kept)}, nil
		}
	}
	return contract.Added{}, fmt.Errorf("the workbench did not keep the %s (a drawing past the board's ink limit, or a picture it cannot read)", item.Kind)
}

// AddNote adds a note or a page.
func (s *Service) AddNote(ctx context.Context, in contract.AddNoteInput) (contract.Added, error) {
	o, err := s.open(ctx, in.Board)
	if err != nil {
		return contract.Added{}, err
	}
	text := in.Text
	item := contract.BoardItem{Id: newID(o), Kind: contract.BoardItemKindNote, W: noteW, H: noteH, Text: &text}
	if in.Page != nil && *in.Page {
		item.Page, item.W, item.H = in.Page, pageW, pageH
	}
	return s.add(ctx, o, item, in.Group, in.Near)
}

// AddSwatch adds a swatch of colours.
func (s *Service) AddSwatch(ctx context.Context, in contract.AddSwatchInput) (contract.Added, error) {
	if len(in.Names) > len(in.Colours) {
		return contract.Added{}, fmt.Errorf("%d names for %d colours; give one name per colour", len(in.Names), len(in.Colours))
	}
	o, err := s.open(ctx, in.Board)
	if err != nil {
		return contract.Added{}, err
	}
	// The page's swatchWidth: room for each chip.
	w := float64(max(120, len(in.Colours)*30+16))
	item := contract.BoardItem{Id: newID(o), Kind: contract.BoardItemKindSwatch, W: w, H: swatchH, Colours: in.Colours}
	if len(in.Names) > 0 {
		names := append(in.Names, make([]string, len(in.Colours)-len(in.Names))...)
		item.Names = names
	}
	return s.add(ctx, o, item, in.Group, in.Near)
}

// AddGroup adds a group, round the things it holds or empty below everything.
func (s *Service) AddGroup(ctx context.Context, in contract.AddGroupInput) (contract.Added, error) {
	o, err := s.open(ctx, in.Board)
	if err != nil {
		return contract.Added{}, err
	}
	name := in.Name
	group := contract.BoardItem{Id: newID(o), Kind: contract.BoardItemKindGroup, Name: &name}
	if len(in.Holding) == 0 {
		group = withFrame(group, place.Below(o.board.Items, emptyGroupW, emptyGroupH))
	} else {
		var held []place.Rect
		for _, id := range in.Holding {
			item, err := o.thing(id)
			if err != nil {
				return contract.Added{}, err
			}
			if item.Kind == contract.BoardItemKindGroup {
				return contract.Added{}, fmt.Errorf("%q is a group; a group is never in another", id)
			}
			held = append(held, place.Of(item))
		}
		group = withFrame(group, place.Around(place.Bounds(held)))
	}
	ops := []contract.BoardOp{putOp(contract.BoardOpCollItems, group.Id, group)}
	kept, err := s.send(ctx, o, replaced(o.board.Items, group), ops)
	return contract.Added{Board: o.id, Id: group.Id, Rev: rev(kept)}, err
}

// EditNote replaces a note's text.
func (s *Service) EditNote(ctx context.Context, in contract.EditNoteInput) (contract.Changed, error) {
	o, err := s.open(ctx, in.Board)
	if err != nil {
		return contract.Changed{}, err
	}
	item, err := o.thing(in.Id)
	if err != nil {
		return contract.Changed{}, err
	}
	if item.Kind != contract.BoardItemKindNote {
		return contract.Changed{}, fmt.Errorf("%q is a %s; only a note or a page has text", in.Id, item.Kind)
	}
	kept, err := s.wb.Change(ctx, o.id, []contract.BoardOp{setOp(in.Id, map[string]any{"text": in.Text})})
	return contract.Changed{Board: o.id, Rev: rev(kept), Ignored: kept.Ignored}, err
}

// Relate draws a relation between two things.
func (s *Service) Relate(ctx context.Context, in contract.RelateInput) (contract.Added, error) {
	o, err := s.open(ctx, in.Board)
	if err != nil {
		return contract.Added{}, err
	}
	for _, id := range []string{in.From, in.To} {
		if _, err := o.thing(id); err != nil {
			return contract.Added{}, err
		}
	}
	if in.From == in.To {
		return contract.Added{}, fmt.Errorf("a relation goes between two things; %q is both ends", in.From)
	}
	for _, edge := range o.board.Edges {
		if edge.From == in.From && edge.To == in.To {
			return contract.Added{}, fmt.Errorf("%s is already related to %s (relation %s); remove it first to draw another", in.From, in.To, edge.Id)
		}
	}
	edge := contract.BoardEdge{Id: newID(o), From: in.From, To: in.To, Label: in.Label, Note: in.Note}
	if in.Loose != nil && *in.Loose {
		edge.Loose = in.Loose
	}
	kept, err := s.wb.Change(ctx, o.id, []contract.BoardOp{putOp(contract.BoardOpCollEdges, edge.Id, edge)})
	return contract.Added{Board: o.id, Id: edge.Id, Rev: rev(kept)}, err
}

// MoveIntoGroup moves things into a group, or out of their groups.
func (s *Service) MoveIntoGroup(ctx context.Context, in contract.MoveIntoGroupInput) (contract.Changed, error) {
	o, err := s.open(ctx, in.Board)
	if err != nil {
		return contract.Changed{}, err
	}
	items := o.board.Items
	var group *contract.BoardItem
	if in.Group != nil && *in.Group != "" {
		g, err := o.groupNamed(*in.Group)
		if err != nil {
			return contract.Changed{}, err
		}
		group = &g
	}
	var ops []contract.BoardOp
	for _, id := range in.Ids {
		item, err := o.thing(id)
		if err != nil {
			return contract.Changed{}, err
		}
		if item.Kind == contract.BoardItemKindGroup {
			return contract.Changed{}, fmt.Errorf("%q is a group; a group is never in another", id)
		}
		// Taken out of where it is, then placed: so it never counts itself in the way.
		var others []contract.BoardItem
		for _, other := range items {
			if other.Id != id {
				others = append(others, other)
			}
		}
		var at place.Rect
		if group != nil {
			var grown place.Rect
			at, grown = place.Into(others, *group, item.W, item.H)
			*group = withFrame(*group, grown)
			others = replaced(others, *group)
			item.Group = &group.Id
		} else {
			at = place.Below(others, item.W, item.H)
			item.Group = nil
		}
		item = withFrame(item, at)
		items = replaced(others, item)
		ops = append(ops, setOp(id, frameFields(at)))
	}
	if group != nil {
		ops = append([]contract.BoardOp{setOp(group.Id, frameFields(place.Of(*group)))}, ops...)
	}
	kept, err := s.send(ctx, o, items, ops)
	return contract.Changed{Board: o.id, Rev: rev(kept), Ignored: kept.Ignored}, err
}

// Remove takes things and relations off; a group's things stay, out of it.
func (s *Service) Remove(ctx context.Context, in contract.RemoveInput) (contract.Changed, error) {
	o, err := s.open(ctx, in.Board)
	if err != nil {
		return contract.Changed{}, err
	}
	edges := map[string]bool{}
	for _, edge := range o.board.Edges {
		edges[edge.Id] = true
	}
	gone := map[string]bool{}
	var ops []contract.BoardOp
	for _, id := range in.Ids {
		switch {
		case edges[id]:
			ops = append(ops, dropOp(contract.BoardOpCollEdges, id))
		default:
			if _, err := o.thing(id); err != nil {
				return contract.Changed{}, fmt.Errorf("there is no thing or relation %q on board %s; read_board names them", id, o.id)
			}
			gone[id] = true
			ops = append(ops, dropOp(contract.BoardOpCollItems, id))
		}
	}
	var left []contract.BoardItem
	for _, item := range o.board.Items {
		if !gone[item.Id] {
			left = append(left, item)
		}
	}
	kept, err := s.send(ctx, o, left, ops)
	return contract.Changed{Board: o.id, Rev: rev(kept), Ignored: kept.Ignored}, err
}
